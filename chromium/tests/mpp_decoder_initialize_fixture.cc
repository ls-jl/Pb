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
// Execute the production initializer/profile enumeration, with explicit fake
// Chromium scheduling, config matching, library and native MPP boundaries.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <memory>
#include <string_view>
#include <vector>
#include "pen_mpp.h"

struct PenMppDecoder { uint32_t codec; };
struct Controls {
  bool enabled=true,open=true,h264=true,hevc=true,hevc_flag=true,codec_api=true;
  bool cpu=false,cache=false,cache_api=true,cache_ok=true,delay_ok=true;
  unsigned opens=0,h264_calls=0,hevc_calls=0,active=0,peak=0,destroyed=0,closes=0;
  unsigned cache_calls=0,delay_calls=0,notified=0;
} state;
extern "C" void pen_mpp_destroy(PenMppDecoder* value) {
  assert(value && state.active);--state.active;++state.destroyed;delete value;
}
PenMppDecoder* Create(const PenMppConfig* config,uint32_t codec) {
  assert(config && config->size==sizeof(*config) && !config->split_annex_b);
  assert(codec==PEN_MPP_CODEC_H264 || codec==PEN_MPP_CODEC_HEVC_MAIN);
  if(codec==PEN_MPP_CODEC_H264)++state.h264_calls;else ++state.hevc_calls;
  if(!(codec==PEN_MPP_CODEC_H264?state.h264:state.hevc))return nullptr;
  ++state.active;state.peak=std::max(state.active,state.peak);
  return new PenMppDecoder{codec};
}
PenMppDecoder* CreateH264(const PenMppConfig* c){return Create(c,PEN_MPP_CODEC_H264);}
namespace pen::platform {
struct MppDecodeCapabilities { bool h264 = false, hevc = false; };
template <class Library>
PRODUCTION_PROBE
}
PenMppResult SetCache(PenMppDecoder* d,int value){assert(d&&value==1);++state.cache_calls;return state.cache_ok?PEN_MPP_OK:PEN_MPP_ERROR;}
PenMppResult SetDelay(PenMppDecoder* d,int){assert(d);++state.delay_calls;return state.delay_ok?PEN_MPP_OK:PEN_MPP_ERROR;}
struct NullLog { template<class T> NullLog& operator<<(const T&){return *this;} };
#define LOG(unused) NullLog()
#define CHECK(value) assert(value)
namespace base {
struct CommandLine {
  static CommandLine* ForCurrentProcess(){static CommandLine c;return &c;}
  bool HasSwitch(std::string_view name){
    if(name=="pen-mpp-hevc")return state.hevc_flag;
    assert(name=="pen-mpp-cpu-cacheable");return state.cache;
  }
};
struct TimeTicks { static int Now(){return 42;} };
}
namespace gfx { struct Size {int w=0,h=0;Size()=default;Size(int a,int b):w(a),h(b){}}; }
namespace media {
int MppDecoderPath() { return 0; }
enum Profile {H264PROFILE_BASELINE,H264PROFILE_MAIN,H264PROFILE_HIGH,H264PROFILE_HIGH10PROFILE,HEVCPROFILE_MAIN,HEVCPROFILE_MAIN10};
enum class VideoCodec {kH264,kHEVC,kVP9};
struct VideoDecoderConfig {
  VideoCodec type=VideoCodec::kH264;
  Profile profile=H264PROFILE_BASELINE;
  gfx::Size size{64,64};bool encrypted=false;
  VideoCodec codec() const{return type;}
};
struct SupportedVideoDecoderConfig {
  Profile low,high;gfx::Size minimum,maximum;bool encrypted,required;
  SupportedVideoDecoderConfig(Profile a,Profile b,gfx::Size c,gfx::Size d,bool e,bool f)
      :low(a),high(b),minimum(c),maximum(d),encrypted(e),required(f){}
};
using SupportedVideoDecoderConfigs=std::vector<SupportedVideoDecoderConfig>;
bool IsVideoDecoderConfigSupported(const SupportedVideoDecoderConfigs& rows,const VideoDecoderConfig& c){
  for(const auto& row:rows)if(c.profile>=row.low&&c.profile<=row.high&&
      (!c.encrypted||row.encrypted)&&(c.encrypted||!row.required)&&
      c.size.w>=row.minimum.w&&c.size.h>=row.minimum.h&&c.size.w<=row.maximum.w&&c.size.h<=row.maximum.h)return true;
  return false;
}
struct DecoderStatus {enum Codes{kOk,kAborted,kUnsupportedConfig,kFailedToCreateDecoder};};
struct InitCB {std::function<void(DecoderStatus::Codes)> callback;void Run(DecoderStatus::Codes value){callback(value);}};
struct CdmContext {};
using PipelineOutputCB=std::function<void()>;
using WaitingCB=std::function<void()>;
class PenMppVideoDecoder {
 public:
  struct Library {
    bool opened=false;
    decltype(&pen_mpp_create) create=CreateH264;
    decltype(&pen_mpp_create_codec) create_codec=state.codec_api?Create:nullptr;
    decltype(&pen_mpp_destroy) destroy=pen_mpp_destroy;
    decltype(&pen_mpp_set_output_cacheable) set_output_cacheable=state.cache_api?SetCache:nullptr;
    decltype(&pen_mpp_set_low_delay) set_low_delay=SetDelay;
    bool Open(int){++state.opens;opened=state.open;return opened;}
    ~Library(){if(opened)++state.closes;}
  };
  struct Runner {bool RunsTasksInCurrentSequence(){return true;}} runner;
  Runner* decoder_task_runner_=&runner;
  struct Timer {void Stop(){}} poll_;
  struct Client {void NotifyEstimatedMaxDecodeRequests(int count){assert(count==4);++state.notified;}} client;
  Client* client_=&client;
  std::unique_ptr<int> pending_;
  unsigned leased_=0,expected_=0;
  bool failed_=false,resolution_pending_=false,low_delay_=false;
  gfx::Size coded_,visible_;
  uint64_t cpu_samples_=0,cpu_total_us_=0,cpu_copy_us_=0,cpu_sync_us_=0,cpu_max_us_=0;
  int progress_=0;
  VideoDecoderConfig config_;
  PipelineOutputCB output_;
  std::shared_ptr<Library> library_;
  std::unique_ptr<PenMppDecoder,decltype(&pen_mpp_destroy)> decoder_{nullptr,nullptr};
  void Abort(DecoderStatus::Codes value){assert(value==DecoderStatus::Codes::kAborted);}
  static bool Enabled(){return state.enabled;}
  static bool CpuOutput(){return state.cpu;}
  static SupportedVideoDecoderConfigs GetSupportedConfigs();
  void Initialize(const VideoDecoderConfig&,bool,CdmContext*,InitCB,const PipelineOutputCB&,const WaitingCB&);
};
PRODUCTION_CODEC_CONFIGS
PRODUCTION_GET_CONFIGS
PRODUCTION_INITIALIZE
}
int main(){
  using namespace media;
  unsigned cases=0;
  for(bool hevc:{false,true})for(bool cpu:{false,true})for(bool delay:{false,true}){
    state={};state.cpu=cpu;state.cache=true;
    {
      PenMppVideoDecoder decoder;VideoDecoderConfig config;
      config.type=hevc?VideoCodec::kHEVC:VideoCodec::kH264;config.profile=hevc?HEVCPROFILE_MAIN:H264PROFILE_HIGH;
      unsigned callbacks=0;
      decoder.Initialize(config,delay,nullptr,{[&](DecoderStatus::Codes result){assert(result==DecoderStatus::Codes::kOk);++callbacks;}},{},{});
      if(state.opens!=1||state.h264_calls!=unsigned(!hevc)||state.hevc_calls!=unsigned(hevc)){
        std::printf("REDUNDANT_NATIVE_PROBES opens=%u h264=%u hevc=%u\n",state.opens,state.h264_calls,state.hevc_calls);return 5;
      }
      assert(callbacks==1&&state.active==1&&state.peak==1&&decoder.low_delay_==delay);
      assert(state.notified==1&&state.delay_calls==1&&state.cache_calls==unsigned(cpu));
      decoder.pending_=std::make_unique<int>(1);decoder.leased_=1;
      decoder.Initialize(config,delay,nullptr,{[&](DecoderStatus::Codes result){assert(result==DecoderStatus::Codes::kOk);++callbacks;}},{},{});
      assert(callbacks==2&&state.active==1&&state.peak==1&&state.destroyed==1&&!decoder.pending_&&!decoder.leased_);
    }
    assert(!state.active&&state.destroyed==2&&state.opens==state.closes);++cases;
  }
  for(int invalid=0;invalid<9;++invalid){
    state={};PenMppVideoDecoder decoder;VideoDecoderConfig config;
    if(invalid==0)config.size={15,64};
    if(invalid==1)config.size={3841,64};
    if(invalid==2)config.size={64,1089};
    if(invalid==3)config.encrypted=true;
    if(invalid==4)config.profile=H264PROFILE_HIGH10PROFILE;
    if(invalid==5){config.type=VideoCodec::kHEVC;config.profile=HEVCPROFILE_MAIN10;}
    if(invalid==6){config.type=VideoCodec::kHEVC;config.profile=HEVCPROFILE_MAIN;state.hevc_flag=false;}
    if(invalid==7)state.enabled=false;
    if(invalid==8)config.type=VideoCodec::kVP9;
    unsigned callbacks=0;
    decoder.Initialize(config,false,nullptr,{[&](DecoderStatus::Codes result){assert(result==DecoderStatus::Codes::kUnsupportedConfig);++callbacks;}},{},{});
    assert(callbacks==1&&!state.active&&!state.opens&&!state.h264_calls&&!state.hevc_calls);++cases;
  }
  for (int width : {1920, 2856, 3840}) {
    state={};PenMppVideoDecoder decoder;VideoDecoderConfig config;
    config.size={width,720};config.profile=H264PROFILE_HIGH;
    unsigned callbacks=0;
    decoder.Initialize(config,true,nullptr,{[&](DecoderStatus::Codes result){assert(result==DecoderStatus::Codes::kOk);++callbacks;}},{},{});
    assert(callbacks==1 && state.active==1);
  }
  {
    state={};PenMppVideoDecoder decoder;VideoDecoderConfig config;
    config.type=VideoCodec::kHEVC;config.profile=HEVCPROFILE_MAIN;config.size={2856,720};
    unsigned callbacks=0;
    decoder.Initialize(config,true,nullptr,{[&](DecoderStatus::Codes result){assert(result==DecoderStatus::Codes::kUnsupportedConfig);++callbacks;}},{},{});
    assert(callbacks==1 && !state.active && !state.opens);
  }
  for(int fault=0;fault<6;++fault){
    state={};state.cpu=true;state.cache=true;
    if(fault==0)state.open=false;
    if(fault==1)state.h264=false;
    if(fault==2)state.codec_api=false;
    if(fault==3)state.cache_api=false;
    if(fault==4)state.cache_ok=false;
    if(fault==5)state.delay_ok=false;
    {
      PenMppVideoDecoder decoder;VideoDecoderConfig config;
      if(fault==2){config.type=VideoCodec::kHEVC;config.profile=HEVCPROFILE_MAIN;}
      unsigned callbacks=0;
      decoder.Initialize(config,false,nullptr,{[&](DecoderStatus::Codes result){
        assert(result==(fault<=1?DecoderStatus::Codes::kFailedToCreateDecoder:DecoderStatus::Codes::kUnsupportedConfig));++callbacks;
      }},{},{});
      assert(callbacks==1&&!state.active&&!decoder.decoder_&&state.opens==1);
      assert(state.h264_calls+state.hevc_calls==unsigned(fault!=0&&fault!=2));
    }
    assert(!state.active);++cases;
  }
  // A late native failure is not permanently cached; actual create is retried.
  state={};state.h264=false;
  {
    PenMppVideoDecoder decoder;VideoDecoderConfig config;unsigned callbacks=0;
    decoder.Initialize(config,false,nullptr,{[&](DecoderStatus::Codes code){assert(code==DecoderStatus::Codes::kFailedToCreateDecoder);++callbacks;}},{},{});
    state.h264=true;
    decoder.Initialize(config,false,nullptr,{[&](DecoderStatus::Codes code){assert(code==DecoderStatus::Codes::kOk);++callbacks;}},{},{});
    assert(callbacks==2&&state.h264_calls==2&&state.active==1&&state.hevc_calls==0);
  }
  assert(!state.active);
  std::printf("Actual decoder initialize: %u admission/reinit/fault cases and transient retry passed; no extra probes\n",++cases);
}
