// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Production control methods are injected; codec/task/client boundaries are fake.
#include <array>
#include <cassert>
#include <cstdint>
#include <deque>
#include <functional>
#include <optional>
#include <sstream>
#include <string>
#include <type_traits>
#include <vector>
#include "pen_mpp_encoder_limits.h"

static std::ostringstream messages;
#define DCHECK_CALLED_ON_VALID_SEQUENCE(x) ((void)0)
#define CHECK(x) assert(x)
#define LOG(x) messages
namespace base { template<class... Args> int BindOnce(Args...) { return 0; } }
namespace gfx {
struct Size {
  int w=640,h=480;
  int width() const { return w; }
  int height() const { return h; }
  bool IsEmpty() const { return w<=0 || h<=0; }
  bool operator==(const Size&) const = default;
};
}
namespace media {
constexpr size_t kQueueLimit=8;
enum { H264PROFILE_BASELINE, PIXEL_FORMAT_I420, PIXEL_FORMAT_NV12 };
struct VideoEncoderInfo {
  std::string implementation_name;
  bool supports_native_handle,is_hardware_accelerated,reports_average_qp,supports_frame_size_change;
  unsigned input_capacity,frame_delay,requested_resolution_alignment;
};
class Bitrate {
 public:
  enum class Mode { kConstant,kVariable,kExternal };
  static Bitrate ConstantBitrate(uint32_t b) { return {Mode::kConstant,b,0}; }
  static Bitrate VariableBitrate(uint32_t b,uint32_t p) { return {Mode::kVariable,b,p}; }
  Mode mode() const { return mode_; }
  uint32_t target_bps() const { return target_; }
  uint32_t peak_bps() const { return peak_; }
 private:
  Bitrate(Mode m,uint32_t b,uint32_t p):mode_(m),target_(b),peak_(p) {}
  Mode mode_;uint32_t target_,peak_;
};
struct Config {
  enum class StorageType { kShmem,kOther };
  enum class EncoderType { kHardware,kSoftware };
  int output_profile=H264PROFILE_BASELINE,input_format=PIXEL_FORMAT_I420;
  StorageType storage_type=StorageType::kShmem;
  EncoderType required_encoder_type=EncoderType::kHardware;
  bool manual_reference_buffer_control=false;
  bool HasSpatialLayer() const { return false; }
  bool HasTemporalLayer() const { return false; }
  Bitrate bitrate=Bitrate::ConstantBitrate(500000);
  gfx::Size input_visible_size;
  uint32_t framerate=30;
  std::optional<uint8_t> h264_output_level=31;
  std::optional<uint32_t> gop_length;
  std::string AsHumanReadableString() const { return "fixture-config"; }
};
// Codec boundary delegates to the production native Baseline limits.
uint32_t H264LevelToMaxMBPS(int) { return 245760; }
bool CheckH264LevelLimits(int,uint8_t level,uint32_t rate,uint32_t fps,uint32_t mbs) {
  return pen::EncoderLevelFits(level,rate,fps,mbs);
}
std::optional<uint8_t> FindValidH264Level(int profile,uint32_t rate,uint32_t fps,uint32_t mbs) {
  for(uint8_t level:{10,11,12,13,20,21,22,30,31,32,40,41,42})
    if(CheckH264LevelLimits(profile,level,rate,fps,mbs))return level;
  return std::nullopt;
}
PRODUCTION_RATE_MODE
class PenMppVideoEncoder {
 public:
  struct Worker {
    int Initialize(PenEncodeConfig) { return 0; }
    bool Rates(PenEncodeConfig) { return true; }
  };
  struct Sequence {
    std::vector<PenEncodeConfig> initializations;
    std::vector<PenEncodeConfig> rates;
    bool rate_call=false;
    Sequence& AsyncCall(int(Worker::*)(PenEncodeConfig)) { rate_call=false;return *this; }
    Sequence& AsyncCall(bool(Worker::*)(PenEncodeConfig)) { rate_call=true;return *this; }
    Sequence& WithArgs(PenEncodeConfig c) { (rate_call?rates:initializations).push_back(c);return *this; }
    void Then(int) {}
  } worker_;
  struct Weak { bool live=true;bool GetWeakPtr() { return live; } } weak_;
  struct Client {
    std::function<void()> info,buffers;
    unsigned info_calls=0,buffer_calls=0;
    void NotifyEncoderInfoChange(const VideoEncoderInfo&) { ++info_calls;if(info)info(); }
    void RequireBitstreamBuffers(unsigned,gfx::Size,size_t) { ++buffer_calls;if(buffers)buffers(); }
  } client;
  Client* client_=&client;
  struct Initialization { size_t capacity=256*1024;std::string error; };
  struct FlushCallback {
    bool active=false;
    std::function<void(bool)> done;
    FlushCallback() = default;
    FlushCallback(bool value):active(value) {}
    FlushCallback(std::function<void(bool)> callback):active(true),done(std::move(callback)) {}
    explicit operator bool() const { return active; }
    void Run(bool success) { active=false;auto callback=std::move(done);if(callback)callback(success); }
  };
  size_t capacity_=0;
  std::vector<int> buffers_;
  unsigned pump_checks_=0;
  bool ready_=true,failed_=false,busy_=false;
  unsigned controls_=0;
  uint64_t encoded_=0;
  FlushCallback flush_;
  Config config_;
  std::optional<Config> pending_rates_;
  std::optional<Config> applying_rates_,initializing_config_;
  std::deque<int> requests_;
  std::string error;
  static std::optional<PenEncodeConfig> NativeConfig(const Config&);
  void RequestEncodingParametersChange(const Bitrate&,uint32_t,const std::optional<gfx::Size>&);
  void RateChanged(bool);
  void Initialized(Initialization);
  void ApplyRates(const Config&);
  void Flush(FlushCallback);
  void Pump() { ++pump_checks_; }
  void Fail(const char* why) { failed_=true;error=why;pending_rates_.reset(); }
  void MaybeFlush();
};
PRODUCTION_NATIVE_CONFIG
PRODUCTION_REQUEST
PRODUCTION_RATE_CHANGED
PRODUCTION_APPLY_RATES
PRODUCTION_INITIALIZED
PRODUCTION_MAYBE_FLUSH
PRODUCTION_FLUSH
}
int main() {
  using namespace media;
  using B=Bitrate;
  assert(!pen::EncoderRates(1,30));
  {
    PenMppVideoEncoder e;e.config_.h264_output_level.reset();e.config_.framerate=15;
    assert(e.NativeConfig(e.config_)->level==22);
    e.RequestEncodingParametersChange(B::ConstantBitrate(500000),30,std::nullopt);
    assert(!e.failed_ && e.config_.framerate==15 && e.worker_.rates.size()==1);
    assert(e.worker_.rates[0].level==30 && e.worker_.rates[0].framerate==30 && e.worker_.rates[0].gop==60);
    for(unsigned n=0;n<1000;++n)e.RequestEncodingParametersChange(B::ConstantBitrate(600000+n),45,std::nullopt);
    assert(e.controls_==1 && e.worker_.rates.size()==1 && e.pending_rates_);
    e.RateChanged(true);
    assert(e.config_.framerate==30 && e.worker_.rates.size()==2 && e.worker_.rates[1].level==31);
    e.RateChanged(false);
    assert(e.failed_ && e.config_.framerate==30 && e.config_.bitrate.target_bps()==500000);
  }
  {
    PenMppVideoEncoder e;e.config_.h264_output_level=22;e.config_.framerate=15;
    e.RequestEncodingParametersChange(B::ConstantBitrate(500000),30,std::nullopt);
    assert(e.failed_ && e.error=="rate-config" && e.worker_.rates.empty() && e.config_.framerate==15);
  }
  for(bool success:{false,true}) {
    PenMppVideoEncoder e;
    e.RequestEncodingParametersChange(B::ConstantBitrate(400000),15,gfx::Size{320,240});
    assert(e.config_.input_visible_size==gfx::Size(640,480) && e.initializing_config_);
    if(success) {
      e.RequestEncodingParametersChange(B::ConstantBitrate(300000),30,std::nullopt);
      e.Initialized({});
      assert(e.config_.input_visible_size==gfx::Size(320,240));
      assert(e.worker_.rates[0].width==320 && e.worker_.rates[0].height==240);
      e.RateChanged(true);
    } else {
      e.Initialized({0,"failed-resize"});
      assert(e.failed_ && e.config_.input_visible_size==gfx::Size(640,480));
    }
  }
  for (uint32_t value : {16000u,500000u}) {
    PenMppVideoEncoder encoder;
    encoder.RequestEncodingParametersChange(B::ConstantBitrate(value),15,std::nullopt);
    assert(!encoder.failed_);
    const uint32_t expected=value;
    assert(encoder.config_.bitrate.target_bps()==500000 && encoder.config_.framerate==30);
    assert(encoder.controls_==1 && encoder.worker_.rates.size()==1);
    assert(encoder.worker_.rates[0].bitrate==expected && encoder.worker_.rates[0].framerate==15);
    encoder.RateChanged(true);assert(!encoder.failed_ && !encoder.controls_);
    assert(encoder.config_.bitrate.target_bps()==expected && encoder.config_.framerate==15);
  }
  for (uint32_t value : {0u,1u,1000u,15999u}) {
    PenMppVideoEncoder e;
    e.RequestEncodingParametersChange(B::ConstantBitrate(value),30,std::nullopt);
    assert(e.failed_ && e.error=="rate-config" && e.worker_.rates.empty());
    assert(messages.str().find("native_valid=0")!=std::string::npos);
    messages.str("");messages.clear();
  }
  {
    PenMppVideoEncoder e;e.config_.bitrate=B::VariableBitrate(500000,600000);
    e.RequestEncodingParametersChange(B::VariableBitrate(300000,400000),30,std::nullopt);
    assert(!e.failed_ && e.worker_.rates[0].bitrate==300000 && e.worker_.rates[0].peak_bitrate==400000);
    e.RateChanged(false);assert(e.failed_ && e.error=="rate-change");
    assert(e.config_.bitrate.target_bps()==500000);
  }
  {
    PenMppVideoEncoder e;e.ready_=false;
    // Initialize() has already accepted the configuration. An early valid
    // rate request must not poison the still-initializing hardware session.
    e.RequestEncodingParametersChange(B::ConstantBitrate(300000),15,std::nullopt);
    assert(!e.failed_ && e.worker_.rates.empty());
    assert(e.pending_rates_ && e.pending_rates_->framerate==15);
    // Arbitrarily many valid updates consume one slot, not native queue jobs.
    for (uint32_t i=0;i<1000;++i)
      e.RequestEncodingParametersChange(B::ConstantBitrate(400000+i),30,std::nullopt);
    assert(e.worker_.rates.empty() && e.pending_rates_->bitrate.target_bps()==400999);
    assert(e.config_.bitrate.target_bps()==500000 && "active config changes only after initialization");
    e.client.info=[&] {
      assert(!e.pending_rates_ && e.controls_==1 && e.worker_.rates.size()==1);
      e.RequestEncodingParametersChange(B::ConstantBitrate(600000),15,std::nullopt);
    };
    e.Initialized({});
    assert(!e.failed_ && e.ready_ && e.pending_rates_ && e.controls_==1);
    assert(e.client.buffer_calls==1 && e.pump_checks_==1 && e.worker_.rates.size()==1);
    assert(e.worker_.rates[0].bitrate==400999);
    e.RateChanged(true);
    assert(e.worker_.rates.size()==2 && e.worker_.rates[1].bitrate==600000 && e.worker_.rates[1].framerate==15);
    e.RateChanged(true);
    assert(!e.controls_ && !e.failed_);
  }
  for (unsigned mode=0;mode<5;++mode) {
    PenMppVideoEncoder e;e.ready_=false;
    if(mode==0)e.config_.bitrate=B::VariableBitrate(300000,400000);
    e.RequestEncodingParametersChange(mode==0?B::VariableBitrate(500000,600000):
        B::ConstantBitrate(300000),15,std::nullopt);
    assert(e.pending_rates_ && !e.failed_);
    if(mode==1) {
      e.Initialized({0,"native initialization failed"});
      assert(e.failed_ && !e.pending_rates_ && e.worker_.rates.empty());
      e.Initialized({});
      assert(!e.ready_ && e.client.info_calls==0 && e.client.buffer_calls==0 && e.worker_.rates.empty());
    } else if(mode==2) {
      e.RequestEncodingParametersChange(B::ConstantBitrate(300000),30,gfx::Size{960,720});
      assert(e.failed_ && e.error=="resize-in-flight" && !e.pending_rates_);
    } else if(mode==3) {
      e.RequestEncodingParametersChange(B::ConstantBitrate(1),30,std::nullopt);
      assert(e.failed_ && e.error=="rate-config" && !e.pending_rates_);
    } else {
      e.Initialized({});
      assert(!e.failed_ && !e.pending_rates_ && e.worker_.rates.size()==1);
      if(mode==0)assert(e.worker_.rates[0].bitrate==500000 && e.worker_.rates[0].peak_bitrate==600000);
      if(mode==4) {
        e.RateChanged(false);
        assert(e.failed_ && e.error=="rate-change");
      }
    }
  }
  {
    PenMppVideoEncoder e;e.ready_=false;
    e.RequestEncodingParametersChange(B::ConstantBitrate(300000),15,std::nullopt);
    unsigned completions=0;
    e.Flush(PenMppVideoEncoder::FlushCallback(std::function<void(bool)>([&](bool success) {
      assert(success);++completions;
    })));
    assert(e.flush_ && completions==0);
    e.Initialized({});
    e.MaybeFlush();
    assert(!e.failed_ && e.controls_==1 && completions==0);
    e.RateChanged(true);
    assert(!e.failed_ && !e.controls_ && !e.flush_ && completions==1);
    e.MaybeFlush();assert(completions==1);
  }
  for (unsigned scenario=1;scenario<5;++scenario) {
    PenMppVideoEncoder e;
    e.ready_=scenario!=0;e.flush_=scenario==1;
    e.RequestEncodingParametersChange(scenario==2?B::VariableBitrate(200000,300000):
        B::ConstantBitrate(scenario==3?20000001:200000),scenario==4?61:30,std::nullopt);
    assert(e.failed_ && e.error=="rate-config" && e.worker_.rates.empty());
  }
  for (unsigned scenario=0;scenario<4;++scenario) {
    PenMppVideoEncoder e;
    e.busy_=scenario==1;e.controls_=scenario==2;
    if (scenario==3)e.requests_.push_back(1);
    e.RequestEncodingParametersChange(B::ConstantBitrate(300000),30,gfx::Size{320,240});
    if (scenario)assert(e.failed_ && e.error=="resize-in-flight" && e.worker_.initializations.empty());
    else assert(!e.failed_ && !e.ready_ && e.worker_.initializations.size()==1 &&
        e.worker_.initializations[0].bitrate==300000 && e.worker_.rates.empty());
  }
  PenMppVideoEncoder failed;failed.failed_=true;
  failed.RequestEncodingParametersChange(B::ConstantBitrate(1),30,std::nullopt);
  assert(failed.worker_.rates.empty() && failed.worker_.initializations.empty());
}
