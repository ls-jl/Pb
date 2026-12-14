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
// Actual GetSupportedConfigs body; loader, flags and native codec boundaries are fake.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <string_view>
#include <vector>
#include "pen_mpp.h"

struct PenMppDecoder { uint32_t codec; };
struct Controls {
  bool enabled=true,open=true,h264=true,hevc=true,hevc_flag=true,codec_api=true;
  unsigned opens=0,h264_calls=0,hevc_calls=0,active=0,peak=0,destroyed=0,closes=0;
} state;
extern "C" void pen_mpp_destroy(PenMppDecoder* value) {
  assert(value && state.active);--state.active;++state.destroyed;delete value;
}
PenMppDecoder* Create(const PenMppConfig* config,uint32_t codec) {
  assert(config && config->size==sizeof(*config) && !config->split_annex_b);
  assert(codec==PEN_MPP_CODEC_H264 || codec==PEN_MPP_CODEC_HEVC_MAIN);
  if (codec==PEN_MPP_CODEC_H264) ++state.h264_calls;else ++state.hevc_calls;
  if (!(codec==PEN_MPP_CODEC_H264?state.h264:state.hevc)) return nullptr;
  ++state.active;if(state.active>state.peak)state.peak=state.active;
  return new PenMppDecoder{codec};
}
PenMppDecoder* CreateH264(const PenMppConfig* config) { return Create(config,PEN_MPP_CODEC_H264); }
namespace pen::platform {
struct MppDecodeCapabilities { bool h264 = false, hevc = false; };
template <class Library>
PRODUCTION_PROBE
}
namespace base {
struct CommandLine {
  static CommandLine* ForCurrentProcess() { static CommandLine value;return &value; }
  bool HasSwitch(std::string_view name) { assert(name=="pen-mpp-hevc");return state.hevc_flag; }
};
}
namespace gfx {
struct Size {
  int width,height;
  Size(int w,int h):width(w),height(h) {}
  bool operator==(const Size&) const = default;
};
}
namespace media {
int MppDecoderPath() { return 0; }
enum Profile { H264PROFILE_BASELINE,H264PROFILE_MAIN,H264PROFILE_HIGH,HEVCPROFILE_MAIN };
struct SupportedVideoDecoderConfig {
  Profile low,high;
  gfx::Size minimum,maximum;
  bool encrypted,required;
  SupportedVideoDecoderConfig(Profile a,Profile b,gfx::Size c,gfx::Size d,bool e,bool f)
      :low(a),high(b),minimum(c),maximum(d),encrypted(e),required(f) {}
};
using SupportedVideoDecoderConfigs=std::vector<SupportedVideoDecoderConfig>;
class PenMppVideoDecoder {
 public:
  struct Library {
    bool opened=false;
    decltype(&pen_mpp_create) create=CreateH264;
    decltype(&pen_mpp_create_codec) create_codec=state.codec_api?Create:nullptr;
    decltype(&pen_mpp_destroy) destroy=pen_mpp_destroy;
    bool Open(int) { ++state.opens;opened=state.open;return opened; }
    ~Library() { assert(!state.active);if(opened)++state.closes; }
  };
  static bool Enabled() { return state.enabled; }
  static SupportedVideoDecoderConfigs GetSupportedConfigs();
};
PRODUCTION_CONFIGS
}
int main() {
  using media::PenMppVideoDecoder;
  unsigned cases=0;
  for (bool enabled:{true,false}) for(bool opened:{false,true})
    for(bool h264:{false,true}) for(bool hevc:{false,true})
      for(bool flag:{false,true}) for(bool api:{false,true}) {
        state={};state.enabled=enabled;state.open=opened;state.h264=h264;
        state.hevc=hevc;state.hevc_flag=flag;state.codec_api=api;
        const auto result=PenMppVideoDecoder::GetSupportedConfigs();
        const bool native=enabled&&opened;
        const bool avc=native&&h264,hvc=native&&hevc&&flag&&api;
        const unsigned expected=unsigned(avc?2:0)+unsigned(hvc);
        if(result.size()!=expected)std::fprintf(stderr,
            "MPP_CAP_CASE enabled=%d load_ok=%d h264_ok=%d hevc_ok=%d hevc_flag=%d codec_api=%d expected=%u observed=%zu\n",
            enabled,opened,h264,hevc,flag,api,expected,result.size());
        assert(result.size()==expected);
        assert(state.opens==unsigned(enabled));
        assert(state.h264_calls==unsigned(native));
        assert(state.hevc_calls==unsigned(native&&flag&&api));
        assert(!state.active && state.peak<=1 && state.destroyed==unsigned(avc)+unsigned(hvc));
        assert(state.closes==unsigned(native));
        size_t index=0;
        if (avc) {
          assert(result[index].low==media::H264PROFILE_BASELINE && result[index++].high==media::H264PROFILE_MAIN);
          assert(result[index].low==media::H264PROFILE_HIGH && result[index++].high==media::H264PROFILE_HIGH);
        }
        if (hvc) assert(result[index].low==media::HEVCPROFILE_MAIN && result[index].high==media::HEVCPROFILE_MAIN);
        for(const auto& row:result) {
          const int width = row.low==media::HEVCPROFILE_MAIN ? 1920 : 3840;
          assert((row.minimum==gfx::Size(16,16)) && (row.maximum==gfx::Size(width,1088)));
          assert(!row.encrypted && !row.required);
        }
        ++cases;
      }
  // A failed query is not cached as permanent absence; a later query probes again.
  state={};state.h264=false;state.hevc=false;
  assert(PenMppVideoDecoder::GetSupportedConfigs().empty());
  state.h264=true;
  assert(PenMppVideoDecoder::GetSupportedConfigs().size()==2 && state.opens==2);
  std::printf("Actual MPP decoder capabilities: %u loader/flag/codec cases and transient retry passed\n",cases);
}
