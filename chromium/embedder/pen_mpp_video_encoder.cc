// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "pen_browser/pen_mpp_video_encoder.h"
#include <algorithm>
#include <mutex>
#include <utility>
#include <vector>
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/logging.h"
#include "base/native_library.h"
#include "base/scoped_native_library.h"
#include "base/task/sequenced_task_runner.h"
#include "base/task/thread_pool.h"
#include "media/base/bitstream_buffer.h"
#include "media/base/video_color_space.h"
#include "media/base/video_frame.h"
#include "media/parsers/h264_level_limits.h"
#include "pen_browser/pen_mpp_encoder_limits.h"
#include "third_party/libyuv/include/libyuv/planar_functions.h"
#include "third_party/libyuv/include/libyuv/convert_from.h"

namespace media {
namespace {
constexpr size_t kQueueLimit=8;
struct Library {
  base::ScopedNativeLibrary handle;
#define PEN_API(name) decltype(&pen_mpp_encoder_##name) name=nullptr;
  PEN_API(abi_version) PEN_API(create) PEN_API(capacity) PEN_API(encode)
  PEN_API(rates) PEN_API(error) PEN_API(destroy)
#undef PEN_API
  bool Open(const base::FilePath& path) {
    if (!path.IsAbsolute() || path.ReferencesParent()) return false;
    base::NativeLibraryLoadError load_error;
    handle=base::ScopedNativeLibrary(base::LoadNativeLibrary(path,&load_error));
    if (!handle.is_valid()) return false;
#define PEN_API(name) name=reinterpret_cast<decltype(name)>(handle.GetFunctionPointer("pen_mpp_encoder_" #name)); if (!name) return false;
    PEN_API(abi_version) PEN_API(create) PEN_API(capacity) PEN_API(encode)
    PEN_API(rates) PEN_API(error) PEN_API(destroy)
#undef PEN_API
    return abi_version()==2;
  }
};
base::FilePath LibraryPath() {
  return base::CommandLine::ForCurrentProcess()->GetSwitchValuePath("pen-direct-mpp-encoder");
}
bool RateMode(const Bitrate& bitrate) {
  return bitrate.mode()==Bitrate::Mode::kConstant || bitrate.mode()==Bitrate::Mode::kVariable;
}
}

struct PenMppVideoEncoder::Gate { std::mutex mutex; bool live=true; };
class PenMppVideoEncoder::Worker {
 public:
  Worker(base::FilePath path,std::shared_ptr<Gate> gate) : path_(std::move(path)),gate_(std::move(gate)) {}
  Initialization Initialize(PenEncodeConfig config) {
    encoder_.reset();
    if (!library_.handle.is_valid() && !library_.Open(path_)) return {0,"load"};
    encoder_={library_.create(&config),library_.destroy};
    if (!encoder_) return {0,"create"};
    const size_t capacity=library_.capacity(encoder_.get());
    if (capacity<256*1024 || capacity>4*1024*1024) {
      encoder_.reset();
      return {0,"capacity"};
    }
    config_=config;
    encoded_.resize(capacity);
    return {capacity,{}};
  }
  Result Encode(scoped_refptr<VideoFrame> frame,bool keyframe,Buffer buffer) {
    Result result; result.buffer=std::move(buffer); result.color=frame->ColorSpace();
    PenEncodeInput input{};
    {
    // Destroy waits only for this bounded CPU copy, never for hardware. Once
    // it returns, queued work may not read/rewrite any client-owned backing.
    std::lock_guard lock(gate_->mutex);
    if (!gate_->live) { result.error="cancelled"; return result; }
    if (!encoder_ || !frame->HasDirectCpuAccess() ||
        frame->visible_rect().size()!=gfx::Size(config_.width,config_.height) ||
        (frame->format()!=PIXEL_FORMAT_I420 && frame->format()!=PIXEL_FORMAT_NV12)) {
      result.error="input-format"; return result;
    }
    const auto width=config_.width,height=config_.height;
    pixels_.resize(size_t{width}*height*3/2);
    if (frame->stride(0)>16384 || frame->stride(1)>16384 ||
        (frame->format()==PIXEL_FORMAT_I420 && frame->stride(2)>16384)) {
      result.error="input-stride"; return result;
    }
    const auto uv=base::span(pixels_).subspan(size_t{width}*height);
    int copied=0;
    if (frame->format()==PIXEL_FORMAT_I420) {
      copied=libyuv::I420ToNV12(frame->visible_data(0),frame->stride(0),
          frame->visible_data(1),frame->stride(1),frame->visible_data(2),frame->stride(2),
          pixels_.data(),width,uv.data(),width,width,height);
    } else {
      copied=libyuv::NV12Copy(frame->visible_data(0),frame->stride(0),
          frame->visible_data(1),frame->stride(1),pixels_.data(),width,
          uv.data(),width,width,height);
    }
    if (copied) { result.error="input-copy"; return result; }
    const auto cs=VideoColorSpace::FromGfxColorSpace(frame->ColorSpace());
    const auto primaries=cs.primaries()==VideoColorSpace::PrimaryID::INVALID ? VideoColorSpace::PrimaryID::UNSPECIFIED : cs.primaries();
    const auto transfer=cs.transfer()==VideoColorSpace::TransferID::INVALID ? VideoColorSpace::TransferID::UNSPECIFIED : cs.transfer();
    const auto matrix=cs.matrix()==VideoColorSpace::MatrixID::INVALID ? VideoColorSpace::MatrixID::UNSPECIFIED : cs.matrix();
    input={sizeof(input),pixels_.data(),size_t{width}*height,width,
        uv.data(),size_t{width}*height/2,width,
        static_cast<int64_t>(sequence_++)*33333,keyframe ? 1u : 0u,
        cs.range()==gfx::ColorSpace::RangeID::FULL ? 2u : cs.range()==gfx::ColorSpace::RangeID::LIMITED ? 1u : 0u,
        static_cast<uint32_t>(primaries),static_cast<uint32_t>(transfer),static_cast<uint32_t>(matrix)};
    }
    const auto timestamp=frame->timestamp().InMicroseconds(); frame.reset();
    const auto status=library_.encode(encoder_.get(),&input,encoded_.data(),encoded_.size(),&result.output);
    if (status!=PEN_ENCODE_OK)
      result.error=status==PEN_ENCODE_INVALID ? "invalid-native-input" : library_.error(encoder_.get());
    // Hardware gets a unique nonnegative tag. Preserve the caller's signed or
    // repeated media timestamp only after that exact task has been verified.
    result.output.pts_us=timestamp;
    if (!result.output.bytes && result.error.empty()) result.error="empty-output";
    if (result.error.empty() && (result.output.bytes>encoded_.size() ||
        result.output.size!=sizeof(result.output) || result.output.keyframe>1))
      result.error="output-bounds";
    if (result.error.empty()) result.bytes.assign(encoded_.begin(),encoded_.begin()+result.output.bytes);
    return result;
  }
  bool Rates(PenEncodeConfig next) {
    if (!encoder_ || library_.rates(encoder_.get(),&next)!=PEN_ENCODE_OK) return false;
    config_=next;
    return true;
  }
 private:
  base::FilePath path_;
  Library library_;
  std::unique_ptr<PenMppEncoder,decltype(&pen_mpp_encoder_destroy)> encoder_{nullptr,nullptr};
  PenEncodeConfig config_{};
  std::vector<uint8_t> pixels_,encoded_;
  std::shared_ptr<Gate> gate_;
  uint64_t sequence_=0;
};

PenMppVideoEncoder::PenMppVideoEncoder()=default;
PenMppVideoEncoder::~PenMppVideoEncoder() {
  if (client_) LOG(WARNING)<<"PenMppVideoEncoder destroyed frames="<<encoded_;
  CancelWorkerAccess();
  weak_.InvalidateWeakPtrs();
  worker_.Reset();
  if (flush_) std::move(flush_).Run(false);
}
bool PenMppVideoEncoder::Enabled() {
  const auto* c=base::CommandLine::ForCurrentProcess();
  return c->HasSwitch("pen-runtime") && c->GetSwitchValueASCII("type")=="gpu-process" &&
      c->HasSwitch("pen-direct-mpp-encoder") && !c->HasSwitch("disable-accelerated-video-encode");
}
VideoEncodeAccelerator::SupportedProfiles PenMppVideoEncoder::GetSupportedProfiles() {
  if (!Enabled()) return {};
  Library library;
  if (!library.Open(LibraryPath())) return {};
  const PenEncodeConfig probe{sizeof(probe),64,64,200000,30,30,31,0};
  std::unique_ptr<PenMppEncoder,decltype(&pen_mpp_encoder_destroy)> context(library.create(&probe),library.destroy);
  if (!context) return {};
  SupportedProfile profile(H264PROFILE_BASELINE,gfx::Size(1920,1080),30,1,
      kConstantMode|kVariableMode,{SVCScalabilityMode::kL1T1});
  profile.min_resolution=gfx::Size(16,16);
  return {profile};
}
std::optional<PenEncodeConfig> PenMppVideoEncoder::NativeConfig(const Config& c) {
  if (c.output_profile!=H264PROFILE_BASELINE || !RateMode(c.bitrate) ||
      c.storage_type!=Config::StorageType::kShmem || c.manual_reference_buffer_control ||
      c.HasSpatialLayer() || c.HasTemporalLayer() ||
      c.required_encoder_type==Config::EncoderType::kSoftware ||
      (c.input_format!=PIXEL_FORMAT_I420 && c.input_format!=PIXEL_FORMAT_NV12) ||
      c.input_visible_size.IsEmpty() || c.framerate>60) return std::nullopt;
  const auto width=c.input_visible_size.width(),height=c.input_visible_size.height();
  if (width<16 || width>1920 || height<16 || height>1080 || ((width|height)&1)) return std::nullopt;
  const uint32_t rate=c.bitrate.target_bps(),peak=c.bitrate.peak_bps();
  const uint32_t mbs=((width+15)/16)*((height+15)/16);
  // RTC may initialize a small camera stream with a provisional 60fps ceiling.
  // Admit the requested rate only within the 1080p-class work budget; never
  // silently clamp it or extrapolate that to full-HD 60fps support.
  if (mbs*c.framerate>H264LevelToMaxMBPS(40)) return std::nullopt;
  auto level=c.h264_output_level;
  if (!level) level=FindValidH264Level(H264PROFILE_BASELINE,peak ? peak : rate,c.framerate,mbs);
  if (!level || !CheckH264LevelLimits(H264PROFILE_BASELINE,*level,peak ? peak : rate,c.framerate,mbs)) return std::nullopt;
  PenEncodeConfig native{sizeof(native),static_cast<uint32_t>(width),static_cast<uint32_t>(height),
      rate,c.framerate,c.gop_length.value_or(c.framerate*2),*level,peak};
  return pen::EncoderConfig(&native) ? std::optional(native) : std::nullopt;
}
EncoderStatus PenMppVideoEncoder::Initialize(const Config& config,Client* client,std::unique_ptr<MediaLog>) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  auto native=NativeConfig(config);
  if (!Enabled() || client_ || !client || !native) {
    LOG(WARNING)<<"PenMppVideoEncoder unsupported config="<<config.AsHumanReadableString();
    return {EncoderStatus::Codes::kEncoderUnsupportedConfig};
  }
  client_=client; config_=config;
  gate_=std::make_shared<Gate>();
  worker_.emplace(base::ThreadPool::CreateSequencedTaskRunner(
      {base::MayBlock(),base::TaskPriority::USER_BLOCKING,base::TaskShutdownBehavior::BLOCK_SHUTDOWN}),LibraryPath(),gate_);
  worker_.AsyncCall(&Worker::Initialize).WithArgs(*native)
      .Then(base::BindOnce(&PenMppVideoEncoder::Initialized,weak_.GetWeakPtr()));
  return EncoderStatus::Codes::kOk;
}
void PenMppVideoEncoder::Initialized(Initialization result) {
  if (failed_) return;
  if (!result.error.empty() || result.capacity<256*1024 || result.capacity>4*1024*1024) { Fail("initialize"); return; }
  if (initializing_config_) { config_=std::move(*initializing_config_); initializing_config_.reset(); }
  buffers_.clear(); capacity_=result.capacity; ready_=true;
  if (pending_rates_) {
    Config latest=std::move(*pending_rates_); pending_rates_.reset();
    ApplyRates(latest);
  }
  VideoEncoderInfo info; info.implementation_name="PenMppVideoEncoder";
  info.supports_native_handle=false; info.is_hardware_accelerated=true;
  info.reports_average_qp=false; info.input_capacity=4; info.frame_delay=0;
  info.requested_resolution_alignment=2; info.supports_frame_size_change=true;
  auto self=weak_.GetWeakPtr();
  client_->NotifyEncoderInfoChange(info);
  if (!self) return;
  LOG(WARNING)<<"PenMppVideoEncoder ready codec=H264 format=NV12 queue_limit="<<kQueueLimit;
  client_->RequireBitstreamBuffers(4,config_.input_visible_size,capacity_);
  if (self) Pump();
}
void PenMppVideoEncoder::Encode(scoped_refptr<VideoFrame> frame,bool keyframe) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  if (failed_) return;
  if (!client_ || !frame || flush_ || requests_.size()+unsigned(busy_)>=kQueueLimit) { Fail("input-queue"); return; }
  requests_.push_back({std::move(frame),keyframe}); Pump();
}
void PenMppVideoEncoder::UseOutputBitstreamBuffer(BitstreamBuffer buffer) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  if (failed_) return;
  if (!capacity_ || buffer.id()<0 || buffer.size()<capacity_ || buffer.id()==active_buffer_ ||
      buffers_.size()>=kQueueLimit || std::ranges::any_of(buffers_,[&](const auto& b){return b.id==buffer.id();}) ||
      buffer.offset()>buffer.region().GetSize() || capacity_>buffer.region().GetSize()-buffer.offset()) {
    Fail("output-buffer"); return;
  }
  auto mapping=buffer.region().MapAt(buffer.offset(),capacity_);
  if (!mapping.IsValid()) { Fail("output-map"); return; }
  buffers_.push_back({buffer.id(),std::move(mapping)}); Pump();
}
void PenMppVideoEncoder::Pump() {
  if (failed_ || !ready_ || busy_ || controls_) return;
  if (requests_.empty()) { MaybeFlush(); return; }
  if (buffers_.empty()) return;
  auto request=std::move(requests_.front()); requests_.pop_front();
  auto buffer=std::move(buffers_.front()); buffers_.pop_front();
  active_buffer_=buffer.id; busy_=true;
  worker_.AsyncCall(&Worker::Encode).WithArgs(std::move(request.frame),request.keyframe,std::move(buffer))
      .Then(base::BindOnce(&PenMppVideoEncoder::Encoded,weak_.GetWeakPtr()));
}
void PenMppVideoEncoder::Encoded(Result result) {
  if (failed_) return;
  if (!result.error.empty() || !result.output.bytes || result.buffer.id!=active_buffer_ ||
      result.bytes.size()!=result.output.bytes || result.bytes.size()>result.buffer.mapping.size()) {
    LOG(ERROR)<<"PenMppVideoEncoder failed stage="<<result.error;
    Fail("encode"); return;
  }
  busy_=false; active_buffer_=-1; ++encoded_;
  BitstreamBufferMetadata metadata(result.output.bytes,result.output.keyframe,
      base::Microseconds(result.output.pts_us));
  metadata.h264=H264Metadata{}; metadata.encoded_size=config_.input_visible_size;
  if (result.color.IsValid()) metadata.encoded_color_space=result.color;
  if (encoded_%120==1) LOG(WARNING)<<"PenMppVideoEncoder output frames="<<encoded_<<" bytes="<<result.output.bytes;
  const auto id=result.buffer.id;
  result.buffer.mapping.GetMemoryAsSpan<uint8_t>().first(result.bytes.size()).copy_from(result.bytes);
  result.buffer.mapping=base::WritableSharedMemoryMapping();
  auto self=weak_.GetWeakPtr();
  client_->BitstreamBufferReady(id,metadata);
  if (self) Pump();
}
void PenMppVideoEncoder::RequestEncodingParametersChange(const Bitrate& rate,uint32_t fps,const std::optional<gfx::Size>& size) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  if (failed_) return;
  Config next=initializing_config_.value_or(config_); next.bitrate=rate; next.framerate=fps;
  if (size) next.input_visible_size=*size;
  auto native=NativeConfig(next);
  if (flush_ || !native || rate.mode()!=config_.bitrate.mode()) {
    LOG(ERROR)<<"PenMppVideoEncoder rejected rate update ready="<<ready_
        <<" flushing="<<bool(flush_)<<" native_valid="<<bool(native)
        <<" current="<<config_.AsHumanReadableString()
        <<" requested="<<next.AsHumanReadableString();
    Fail("rate-config"); return;
  }
  if (!ready_) {
    // Initialize() is asynchronous but has already accepted this session.
    // Coalesce rate-only updates until its worker reply; never re-create the
    // encoder or enqueue an unbounded control list before it exists.
    if (size && *size!=initializing_config_.value_or(config_).input_visible_size) { Fail("resize-in-flight"); return; }
    pending_rates_=next;
    return;
  }
  if (size && *size!=config_.input_visible_size) {
    if (busy_ || controls_ || !requests_.empty()) { Fail("resize-in-flight"); return; }
    initializing_config_=next; ready_=false;
    worker_.AsyncCall(&Worker::Initialize).WithArgs(*native)
        .Then(base::BindOnce(&PenMppVideoEncoder::Initialized,weak_.GetWeakPtr()));
  } else {
    ApplyRates(next);
  }
}
void PenMppVideoEncoder::ApplyRates(const Config& next) {
  if (controls_) { pending_rates_=next; return; }
  auto native=NativeConfig(next);
  if (!native) { Fail("rate-config"); return; }
  applying_rates_=next;
  ++controls_;
  worker_.AsyncCall(&Worker::Rates).WithArgs(*native)
      .Then(base::BindOnce(&PenMppVideoEncoder::RateChanged,weak_.GetWeakPtr()));
}
void PenMppVideoEncoder::RateChanged(bool success) {
  if (failed_) return;
  CHECK(controls_); --controls_;
  if (!success) { Fail("rate-change"); return; }
  CHECK(applying_rates_);
  config_=std::move(*applying_rates_); applying_rates_.reset();
  if (pending_rates_) {
    Config latest=std::move(*pending_rates_); pending_rates_.reset();
    ApplyRates(latest);
  }
  auto self=weak_.GetWeakPtr();
  MaybeFlush();
  if (self) Pump();
}
void PenMppVideoEncoder::Flush(FlushCallback callback) {
  if (failed_ || !client_ || flush_) { std::move(callback).Run(false); return; }
  flush_=std::move(callback); MaybeFlush();
}
bool PenMppVideoEncoder::IsFlushSupported() { return true; }
void PenMppVideoEncoder::MaybeFlush() {
  if (flush_ && ready_ && !busy_ && !controls_ && requests_.empty()) {
    LOG(WARNING)<<"PenMppVideoEncoder flushed frames="<<encoded_;
    std::move(flush_).Run(true);
  }
}
void PenMppVideoEncoder::Fail(const char* reason) {
  if (failed_) return;
  LOG(ERROR)<<"PenMppVideoEncoder failed stage="<<reason;
  failed_=true; CancelWorkerAccess(); weak_.InvalidateWeakPtrs(); worker_.Reset();
  pending_rates_.reset();
  applying_rates_.reset(); initializing_config_.reset();
  requests_.clear(); buffers_.clear();
  auto callback=std::move(flush_);
  if (client_) client_->NotifyErrorStatus({EncoderStatus::Codes::kEncoderFailedEncode,reason});
  if (callback) std::move(callback).Run(false);
}
void PenMppVideoEncoder::CancelWorkerAccess() {
  if (gate_) { std::lock_guard lock(gate_->mutex); gate_->live=false; }
}
void PenMppVideoEncoder::Destroy() {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_); delete this;
}
}
