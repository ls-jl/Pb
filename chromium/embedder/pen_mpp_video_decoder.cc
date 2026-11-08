// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "pen_browser/pen_mpp_video_decoder.h"
#include <algorithm>
#include <fcntl.h>
#include <sys/mman.h>
#include <utility>
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/logging.h"
#include "base/memory/ptr_util.h"
#include "base/memory/read_only_shared_memory_region.h"
#include "base/native_library.h"
#include "base/scoped_native_library.h"
#include "base/task/bind_post_task.h"
#include "base/task/sequenced_task_runner.h"
#include "media/base/decoder_buffer.h"
#include "media/base/media_log.h"
#include "media/base/video_color_space.h"
#include "media/base/video_frame_layout.h"
#include "media/gpu/chromeos/native_pixmap_frame_resource.h"
#include "media/gpu/chromeos/video_frame_resource.h"
#include "media/parsers/h264_parser.h"
#include "media/parsers/h265_nalu_parser.h"
#include "pen_browser/DMABufCPUAccess.h"
#include "pen_browser/pen_mpp_cpu_copy.h"
#include "pen_browser/pen_mpp_output.h"

namespace media {
namespace {
SupportedVideoDecoderConfigs CodecConfigs(bool h264, bool hevc) {
  SupportedVideoDecoderConfigs result;
  if (h264) {
    // Ultra-wide cloud streams can exceed 1920 columns at 720 lines. Keep
    // the height/stride/allocation guards instead of forcing software decode.
    result.emplace_back(H264PROFILE_BASELINE, H264PROFILE_MAIN,
        gfx::Size(16, 16), gfx::Size(3840, 1088), false, false);
    result.emplace_back(H264PROFILE_HIGH, H264PROFILE_HIGH,
        gfx::Size(16, 16), gfx::Size(3840, 1088), false, false);
  }
  if (hevc) result.emplace_back(HEVCPROFILE_MAIN, HEVCPROFILE_MAIN,
      gfx::Size(16, 16), gfx::Size(1920, 1088), false, false);
  return result;
}
}  // namespace
struct PenMppVideoDecoder::Library {
  base::ScopedNativeLibrary handle;
  decltype(&pen_mpp_set_output_cacheable) set_output_cacheable = nullptr;
  decltype(&pen_mpp_create_codec) create_codec = nullptr;
#define PEN_API(name) decltype(&pen_mpp_##name) name = nullptr;
  PEN_API(abi_version) PEN_API(create) PEN_API(submit) PEN_API(receive)
  PEN_API(frame_info) PEN_API(release) PEN_API(reset) PEN_API(error) PEN_API(destroy) PEN_API(set_low_delay)
#undef PEN_API
  bool Open() {
    auto path = base::CommandLine::ForCurrentProcess()->GetSwitchValuePath("pen-direct-mpp");
    if (!path.IsAbsolute() || path.ReferencesParent()) return false;
    base::NativeLibraryLoadError load_error;
    handle = base::ScopedNativeLibrary(base::LoadNativeLibrary(path, &load_error));
    if (!handle.is_valid()) return false;
#define PEN_API(name) name = reinterpret_cast<decltype(name)>(handle.GetFunctionPointer("pen_mpp_" #name)); if (!name) return false;
    PEN_API(abi_version) PEN_API(create) PEN_API(submit) PEN_API(receive)
    PEN_API(frame_info) PEN_API(release) PEN_API(reset) PEN_API(error) PEN_API(destroy) PEN_API(set_low_delay)
#undef PEN_API
    set_output_cacheable = reinterpret_cast<decltype(set_output_cacheable)>(
        handle.GetFunctionPointer("pen_mpp_set_output_cacheable"));
    create_codec = reinterpret_cast<decltype(create_codec)>(
        handle.GetFunctionPointer("pen_mpp_create_codec"));
    return abi_version() == 1;
  }
};
struct PenMppVideoDecoder::Lease {
  std::shared_ptr<Library> library;
  std::unique_ptr<PenMppFrame, decltype(&pen_mpp_release)> frame;
  Lease(std::shared_ptr<Library> input, PenMppFrame* raw)
      : library(std::move(input)), frame(raw, library->release) {}
};

bool PenMppVideoDecoder::Enabled() {
  const auto* command = base::CommandLine::ForCurrentProcess();
  return command->GetSwitchValueASCII("type") == "gpu-process" && command->HasSwitch("pen-direct-mpp");
}
bool PenMppVideoDecoder::CpuOutput() { return Enabled() && pen::MppSharedMemoryOutput(); }
SupportedVideoDecoderConfigs PenMppVideoDecoder::GetSupportedConfigs() {
  if (!Enabled()) return {};
  Library library;
  if (!library.Open()) return {};
  const PenMppConfig probe{sizeof(probe), 0};
  bool h264 = false, hevc = false;
  // Probe codecs independently and release each context before opening the next.
  // A packaged adapter alone does not establish a usable kernel decoder.
  {
    std::unique_ptr<PenMppDecoder, decltype(&pen_mpp_destroy)> context(
        library.create(&probe), library.destroy);
    h264 = context != nullptr;
  }
  if (base::CommandLine::ForCurrentProcess()->HasSwitch("pen-mpp-hevc") && library.create_codec) {
    std::unique_ptr<PenMppDecoder, decltype(&pen_mpp_destroy)> context(
        library.create_codec(&probe, PEN_MPP_CODEC_HEVC_MAIN), library.destroy);
    hevc = context != nullptr;
  }
  return CodecConfigs(h264, hevc);
}
std::unique_ptr<VideoDecoderMixin> PenMppVideoDecoder::Create(
    std::unique_ptr<MediaLog> log, scoped_refptr<base::SequencedTaskRunner> runner,
    base::WeakPtr<VideoDecoderMixin::Client> client) {
  return base::WrapUnique(new PenMppVideoDecoder(std::move(log), std::move(runner), std::move(client)));
}
PenMppVideoDecoder::PenMppVideoDecoder(std::unique_ptr<MediaLog> log,
    scoped_refptr<base::SequencedTaskRunner> runner, base::WeakPtr<VideoDecoderMixin::Client> client)
    : VideoDecoderMixin(std::move(log), std::move(runner), std::move(client)) {}
PenMppVideoDecoder::~PenMppVideoDecoder() {
  poll_.Stop();
  weak_factory_.InvalidateWeakPtrs();
  Abort(DecoderStatus::Codes::kAborted);
  pending_.reset();
  decoder_.reset();
}
void PenMppVideoDecoder::Initialize(const VideoDecoderConfig& config, bool low_delay,
    CdmContext*, InitCB callback, const PipelineOutputCB& output, const WaitingCB&) {
  CHECK(decoder_task_runner_->RunsTasksInCurrentSequence());
  poll_.Stop(); Abort(DecoderStatus::Codes::kAborted);
  if (pending_) { pending_.reset(); --leased_; }
  decoder_.reset(); failed_ = false; expected_ = 0;
  resolution_pending_ = false; coded_ = {}; visible_ = {};
  const bool hevc = config.codec() == VideoCodec::kHEVC;
  // Validate format limits without opening throwaway hardware contexts. The
  // actual selected context below must still initialize successfully; this
  // context-free list is never used alone to advertise hardware capabilities.
  if (!Enabled() || !IsVideoDecoderConfigSupported(CodecConfigs(
      config.codec() == VideoCodec::kH264,
      hevc && base::CommandLine::ForCurrentProcess()->HasSwitch("pen-mpp-hevc")), config)) {
    std::move(callback).Run(DecoderStatus::Codes::kUnsupportedConfig); return;
  }
  library_ = std::make_shared<Library>();
  PenMppConfig native{sizeof(native), 0};
  if (!library_->Open()) {
    LOG(ERROR) << "Pen MPP native decoder initialization failed";
    std::move(callback).Run(DecoderStatus::Codes::kFailedToCreateDecoder); return;
  }
  if (hevc && !library_->create_codec) {
    std::move(callback).Run(DecoderStatus::Codes::kUnsupportedConfig); return;
  }
  decoder_ = {hevc ?
      library_->create_codec(&native, PEN_MPP_CODEC_HEVC_MAIN) :
      library_->create(&native), library_->destroy};
  if (!decoder_) {
    std::move(callback).Run(DecoderStatus::Codes::kFailedToCreateDecoder); return;
  }
  const bool cached = CpuOutput() && base::CommandLine::ForCurrentProcess()->HasSwitch("pen-mpp-cpu-cacheable");
  if (cached && (!library_->set_output_cacheable || library_->set_output_cacheable(decoder_.get(), 1) != PEN_MPP_OK)) {
    LOG(ERROR) << "Pen MPP requested cacheable CPU output unavailable";
    decoder_.reset();
    std::move(callback).Run(DecoderStatus::Codes::kUnsupportedConfig); return;
  }
  if (library_->set_low_delay(decoder_.get(), low_delay) != PEN_MPP_OK) {
    LOG(ERROR) << "Pen MPP low-delay request unsupported";
    decoder_.reset();
    std::move(callback).Run(DecoderStatus::Codes::kUnsupportedConfig); return;
  }
  config_ = config; output_ = output; low_delay_ = low_delay;
  cpu_samples_ = cpu_total_us_ = cpu_copy_us_ = cpu_sync_us_ = cpu_max_us_ = 0;
  progress_ = base::TimeTicks::Now();
  if (client_) client_->NotifyEstimatedMaxDecodeRequests(4);
  LOG(WARNING) << "PenMppVideoDecoder initialized codec=" << (hevc ? "HEVC" : "H264")
               << " format=NV12 consumer_limit=4 dpb_limit=24 low_delay=" << low_delay_
               << " output=" << (CpuOutput() ? "shm" : "dmabuf") << " cacheable_requested=" << cached;
  std::move(callback).Run(DecoderStatus::Codes::kOk);
}
VideoDecoderType PenMppVideoDecoder::GetDecoderType() const { return VideoDecoderType::kPenMpp; }
bool PenMppVideoDecoder::NeedsBitstreamConversion() const { return true; }
int PenMppVideoDecoder::GetMaxDecodeRequests() const { return 4; }
bool PenMppVideoDecoder::IsPlatformDecoder() const { return true; }
size_t PenMppVideoDecoder::GetMaxOutputFramePoolSize() const { return 24; }
bool PenMppVideoDecoder::CanReadWithoutStalling() const { return decoder_ && !failed_ && leased_ < 4; }
void PenMppVideoDecoder::Complete(DecodeCB callback, DecoderStatus status) {
  if (callback) decoder_task_runner_->PostTask(FROM_HERE, base::BindOnce(std::move(callback), std::move(status)));
}
void PenMppVideoDecoder::Decode(scoped_refptr<DecoderBuffer> buffer, DecodeCB callback) {
  CHECK(decoder_task_runner_->RunsTasksInCurrentSequence());
  if (!decoder_ || failed_ || requests_.size() >= 4 || flush_) {
    Complete(std::move(callback), DecoderStatus::Codes::kPlatformDecodeFailure); return;
  }
  if (requests_.empty() && !flush_) progress_ = base::TimeTicks::Now();
  requests_.push_back({std::move(buffer), std::move(callback)});
  Pump();
}
void PenMppVideoDecoder::Abort(DecoderStatus status) {
  while (!requests_.empty()) {
    auto callback = std::move(requests_.front().callback); requests_.pop_front();
    Complete(std::move(callback), status);
  }
  Complete(std::move(flush_), status);
}
void PenMppVideoDecoder::Fail(const char* reason) {
  LOG(ERROR) << "PenMppVideoDecoder failed stage=" << reason << " native=" << (decoder_ ? library_->error(decoder_.get()) : "uninitialized");
  failed_ = true; poll_.Stop();
  Abort(DecoderStatus::Codes::kPlatformDecodeFailure);
  if (pending_) { pending_.reset(); --leased_; }
  resolution_pending_ = false;
}
void PenMppVideoDecoder::Schedule() {
  const auto plan = WorkPlan();
  if (!plan.poll) { poll_.Stop(); return; }
  const auto delay = base::Milliseconds(plan.delay_ms);
  // Fresh input must not inherit a previously scheduled reorder-tail backoff.
  if (!poll_.IsRunning() || poll_.GetCurrentDelay() > delay)
    poll_.Start(FROM_HERE, delay, this, &PenMppVideoDecoder::Pump);
}
pen::MppWorkPlan PenMppVideoDecoder::WorkPlan() const {
  return pen::PlanMppWork({.stopped = failed_ || !decoder_, .geometry_pending = resolution_pending_,
      .leases = leased_, .input_queued = !requests_.empty(), .draining = bool(flush_), .expected = expected_,
      .low_delay = low_delay_, .reorder_possible = config_.codec() == VideoCodec::kHEVC,
      .quiet_ms = (base::TimeTicks::Now() - progress_).InMilliseconds()});
}
void PenMppVideoDecoder::Pump() {
  if (!decoder_ || failed_ || pumping_ || resolution_pending_) return;
  pumping_ = true;
  auto self = weak_factory_.GetWeakPtr();
  for (unsigned budget = 0; budget < 8 && !failed_ && !resolution_pending_ && leased_ < 4; ++budget) {
    bool progress = false;
    if (!requests_.empty() && !flush_) {
      auto& request = requests_.front(); const bool eos = request.buffer->end_of_stream();
      const base::span<const uint8_t> bytes = eos ? base::span<const uint8_t>() : base::span<const uint8_t>(*request.buffer);
      const auto result = library_->submit(decoder_.get(), bytes.data(), bytes.size(),
          eos ? 0 : request.buffer->timestamp().InMicroseconds(), eos);
      if (result == PEN_MPP_OK) {
        if (!eos) {
          if (config_.codec() == VideoCodec::kHEVC) {
            H265NaluParser parser; parser.SetStream(*request.buffer); H265NALU nalu;
            while (parser.AdvanceToNextNALU(&nalu) == H265NaluParser::kOk)
              if (nalu.nal_unit_type <= H265NALU::CRA_NUT) { ++expected_; break; }
          } else {
            H264Parser parser; parser.SetStream(*request.buffer); H264NALU nalu;
            while (parser.AdvanceToNextNALU(&nalu) == H264Parser::kOk)
              if (nalu.nal_unit_type == H264NALU::kIDRSlice || nalu.nal_unit_type == H264NALU::kNonIDRSlice) { ++expected_; break; }
          }
        }
        auto callback = std::move(request.callback); requests_.pop_front();
        if (eos) flush_ = std::move(callback); else Complete(std::move(callback), DecoderStatus::Codes::kOk);
        progress = true; progress_ = base::TimeTicks::Now();
      } else if (result != PEN_MPP_AGAIN) { Fail("submit"); break; }
    }
    PenMppFrame* raw = nullptr;
    const auto result = library_->receive(decoder_.get(), &raw);
    if (result == PEN_MPP_OK) {
      ++leased_; if (expected_) --expected_;
      pending_ = std::make_unique<Lease>(library_, raw);
      pending_info_ = {}; pending_info_.size = sizeof(pending_info_);
      if (!library_->frame_info(raw, &pending_info_)) { Fail("frame_info"); break; }
      const gfx::Size coded(pending_info_.stride, pending_info_.vertical_stride);
      const gfx::Rect visible(pending_info_.offset_x, pending_info_.offset_y, pending_info_.width, pending_info_.height);
      progress_ = base::TimeTicks::Now(); progress = true;
      if (coded != coded_ || visible != visible_) {
        coded_ = coded; visible_ = visible; resolution_pending_ = true;
        if (!client_) { Fail("client_gone"); break; }
        client_->PrepareChangeResolution();
      } else Publish();
      if (!self) return;
    } else if (result == PEN_MPP_END) {
      expected_ = 0;
      if (library_->reset(decoder_.get()) != PEN_MPP_OK) { Fail("flush_reset"); break; }
      LOG(WARNING) << "PenMppVideoDecoder flushed frames=" << output_frames_;
      Complete(std::move(flush_), DecoderStatus::Codes::kOk);
    } else if (result == PEN_MPP_DROPPED) {
      if (expected_) --expected_; progress = true;
      ++dropped_frames_;
      if (dropped_frames_ <= 3 || dropped_frames_ % 120 == 0)
        LOG(WARNING) << "PenMppVideoDecoder discarded=" << dropped_frames_;
    } else if (result != PEN_MPP_AGAIN) { Fail("receive"); break; }
    if (!progress) break;
  }
  if (WorkPlan().timeout) Fail("output_timeout");
  pumping_ = false; Schedule();
}
void PenMppVideoDecoder::ApplyResolutionChange() {
  CHECK(decoder_task_runner_->RunsTasksInCurrentSequence());
  if (!resolution_pending_ || !pending_ || failed_) return;
  auto self = weak_factory_.GetWeakPtr();
  if (!client_) { Fail("resolution_client_gone"); return; }
  auto chosen = client_->PickDecoderOutputFormat(
      {{Fourcc(Fourcc::NV12), coded_, 0}}, visible_, config_.aspect_ratio().GetNaturalSize(visible_),
      std::nullopt, 16, false, false, std::nullopt);
  if (!self) return;
  if (!chosen.has_value()) { Fail("output_format"); return; }
  const auto candidate = std::move(chosen).value();
  if (candidate.fourcc != Fourcc(Fourcc::NV12) || candidate.size != coded_) {
    Fail("output_format"); return;
  }
  resolution_pending_ = false; Publish(); if (self) Schedule();
}
scoped_refptr<FrameResource> PenMppVideoDecoder::CopyCpuFrame() {
  const auto started = base::TimeTicks::Now();
  const auto& info = pending_info_;
  if (!pen::MppCpuLayoutValid(info)) return nullptr;
  auto layout = VideoFrameLayout::CreateWithPlanes(PIXEL_FORMAT_NV12, coded_,
      {{info.stride, 0, info.uv_offset}, {info.stride, info.uv_offset, info.buffer_size - info.uv_offset}});
  auto memory = base::ReadOnlySharedMemoryRegion::Create(info.buffer_size);
  if (!layout || !memory.IsValid()) return nullptr;
  void* address = mmap(nullptr, info.buffer_size, PROT_READ, MAP_SHARED, info.fd, 0);
  if (address == MAP_FAILED) return nullptr;
  Pen::DRM::DMABufCPUAccess access;
  bool copied = false;
  const auto sync_started = base::TimeTicks::Now();
  auto copy_started = sync_started, copy_finished = sync_started;
  if (access.begin(info.fd, DMA_BUF_SYNC_READ)) {
    copy_started = base::TimeTicks::Now();
    // The native adapter verifies the bounded allocation and its linear layout.
    copied = pen::CopyMppVisibleNV12(info,
        UNSAFE_BUFFERS(std::span(static_cast<const uint8_t*>(address), info.buffer_size)),
        std::span<uint8_t>(memory.mapping.GetMemoryAsSpan<uint8_t>()));
    copy_finished = base::TimeTicks::Now();
    if (!access.finish()) copied = false;
  }
  const auto sync_finished = base::TimeTicks::Now();
  munmap(address, info.buffer_size);
  if (!copied) return nullptr;
  auto mapping = memory.region.Map();
  if (!mapping.IsValid()) return nullptr;
  auto frame = VideoFrame::WrapExternalYuvDataWithLayout(*layout, visible_,
      config_.aspect_ratio().GetNaturalSize(visible_),
      mapping.GetMemoryAsSpan<uint8_t>().subspan(size_t{0}, info.uv_offset),
      mapping.GetMemoryAsSpan<uint8_t>().subspan(info.uv_offset, info.buffer_size - info.uv_offset),
      {}, base::Microseconds(info.pts_us));
  if (!frame) return nullptr;
  frame->BackWithOwnedSharedMemory(std::move(memory.region), std::move(mapping));
  const auto duration = static_cast<uint64_t>((base::TimeTicks::Now() - started).InMicroseconds());
  cpu_total_us_ += duration;
  cpu_copy_us_ += (copy_finished - copy_started).InMicroseconds();
  cpu_sync_us_ += ((copy_started - sync_started) + (sync_finished - copy_finished)).InMicroseconds();
  cpu_max_us_ = std::max(cpu_max_us_, duration);
  if (++cpu_samples_ == 120) {
    LOG(WARNING) << "PenMppVideoDecoder cpu_copy samples=" << cpu_samples_
        << " total_avg_ms=" << cpu_total_us_ / 120000.0
        << " copy_avg_ms=" << cpu_copy_us_ / 120000.0
        << " sync_avg_ms=" << cpu_sync_us_ / 120000.0
        << " other_avg_ms=" << (cpu_total_us_ - cpu_copy_us_ - cpu_sync_us_) / 120000.0
        << " max_ms=" << cpu_max_us_ / 1000.0;
    cpu_samples_ = cpu_total_us_ = cpu_copy_us_ = cpu_sync_us_ = cpu_max_us_ = 0;
  }
  return VideoFrameResource::Create(std::move(frame));
}
void PenMppVideoDecoder::Publish() {
  const auto& info = pending_info_;
  auto layout = VideoFrameLayout::CreateWithPlanes(PIXEL_FORMAT_NV12, coded_,
      {{info.stride, 0, info.uv_offset}, {info.stride, info.uv_offset, info.buffer_size - info.uv_offset}},
      VideoFrameLayout::kBufferAddressAlignment, 0);
  std::vector<base::ScopedFD> fds;
  // NativePixmapFrameResource requires one FD per color plane, even when NV12
  // stores Y and UV in the same allocation. Both duplicates share this lease.
  for (unsigned plane = 0; !CpuOutput() && plane < 2; ++plane) {
    base::ScopedFD fd(fcntl(info.fd, F_DUPFD_CLOEXEC, 3));
    if (!fd.is_valid()) { Fail("plane_fd"); return; }
    fds.push_back(std::move(fd));
  }
  scoped_refptr<FrameResource> frame = CpuOutput() ? CopyCpuFrame() : layout ? NativePixmapFrameResource::Create(*layout, visible_,
      config_.aspect_ratio().GetNaturalSize(visible_), std::move(fds), base::Microseconds(info.pts_us)) : nullptr;
  if (!frame) { Fail(CpuOutput() ? "cpu_frame" : "native_pixmap"); return; }
  const auto range = info.color_range == 2 ? gfx::ColorSpace::RangeID::FULL :
                     info.color_range == 1 ? gfx::ColorSpace::RangeID::LIMITED : gfx::ColorSpace::RangeID::INVALID;
  VideoColorSpace color(info.color_primaries, info.color_transfer, info.color_matrix, range);
  frame->set_color_space(color.IsSpecified() ? color.ToGfxColorSpace() : config_.color_space_info().ToGfxColorSpace());
  frame->AddDestructionObserver(base::BindPostTask(decoder_task_runner_, base::BindOnce(
      [](std::unique_ptr<Lease> lease, base::WeakPtr<PenMppVideoDecoder> decoder) {
        lease.reset(); if (decoder) decoder->Released();
      }, std::move(pending_), weak_factory_.GetWeakPtr())));
  ++output_frames_;
  if (output_frames_ % 120 == 0) LOG(WARNING) << "PenMppVideoDecoder frames=" << output_frames_ << " held=" << leased_;
  output_.Run(std::move(frame));
}
void PenMppVideoDecoder::Released() {
  // A consumer can retain all frames for an arbitrarily long pause. That time
  // must not spend the hardware deadline once backpressure is relieved.
  if (leased_ == 4) progress_ = base::TimeTicks::Now();
  --leased_; Pump();
}
void PenMppVideoDecoder::Reset(base::OnceClosure callback) {
  CHECK(decoder_task_runner_->RunsTasksInCurrentSequence());
  LOG(WARNING) << "PenMppVideoDecoder reset held=" << leased_;
  poll_.Stop(); Abort(DecoderStatus::Codes::kAborted);
  if (pending_) { pending_.reset(); --leased_; }
  resolution_pending_ = false; expected_ = 0;
  progress_ = base::TimeTicks::Now();
  coded_ = {}; visible_ = {};
  if (decoder_ && !failed_ && library_->reset(decoder_.get()) != PEN_MPP_OK) Fail("reset");
  decoder_task_runner_->PostTask(FROM_HERE, std::move(callback));
}
}
