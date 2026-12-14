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
// Actual ConfigureHwParams body; instrumented ALSA hardware boundary.
#include <cassert>
#include <cerrno>
#include <cstring>
#include <functional>
#include <iostream>
#include <memory>
#include <string>
#include <vector>
struct Log {template<typename T> Log& operator<<(const T&) {return *this;}};
#define LOG(...) Log()
using snd_pcm_uframes_t=unsigned long;
using snd_pcm_format_t=int;
using snd_pcm_access_t=int;
struct snd_pcm_t {};
struct snd_pcm_hw_params_t {};
namespace media {
struct AlsaWrapper {
  snd_pcm_hw_params_t params;
  bool period_set=false,require_period_first=true,wrong_rate=false,huge_period=false;
  int allocated=0,freed=0,alloc_error=0,commit_error=0,commits=0;
  std::vector<std::string> order;
  int PcmHwParamsMalloc(snd_pcm_hw_params_t** p) {
    if(alloc_error)return alloc_error;
    *p=&params;++allocated;return 0;
  }
  void PcmHwParamsFree(snd_pcm_hw_params_t* p) {assert(p==&params);++freed;}
  int PcmHwParamsAny(snd_pcm_t*,snd_pcm_hw_params_t*) {return 0;}
  int PcmHwParamsSetRateResample(snd_pcm_t*,snd_pcm_hw_params_t*,int) {return 0;}
  int PcmHwParamsSetAccess(snd_pcm_t*,snd_pcm_hw_params_t*,int) {return 0;}
  int PcmHwParamsSetFormat(snd_pcm_t*,snd_pcm_hw_params_t*,int) {return 0;}
  int PcmHwParamsSetChannels(snd_pcm_t*,snd_pcm_hw_params_t*,unsigned int) {return 0;}
  int PcmHwParamsSetRateNear(snd_pcm_t*,snd_pcm_hw_params_t*,unsigned int* rate,int*) {
    if(wrong_rate)*rate=44100;
    return 0;
  }
  int PcmHwParamsSetBufferSizeNear(snd_pcm_t*,snd_pcm_hw_params_t*,snd_pcm_uframes_t* frames) {
    order.push_back("buffer");if(require_period_first&&!period_set)return -EINVAL;
    *frames=8192;return 0;
  }
  int PcmHwParamsSetPeriodSizeNear(snd_pcm_t*,snd_pcm_hw_params_t*,snd_pcm_uframes_t* frames,int*) {
    order.push_back("period");period_set=true;*frames=huge_period?8192:1024;return 0;
  }
  int PcmHwParams(snd_pcm_t*,snd_pcm_hw_params_t*) {++commits;return commit_error;}
  const char* StrError(int error) {return std::strerror(-error);}
};
}
#include "alsa_hwparams.inc"
int main(int argc,char** argv) {
  assert(argc==2);const std::string mode=argv[1];
  snd_pcm_t pcm;
  if(mode=="control") {
    media::AlsaWrapper wrapper;unsigned long buffer=8191,period=1023;
    assert(ConfigureHwParams(&wrapper,&pcm,0,0,2,48000,1,buffer,period)==-EINVAL);
    assert(wrapper.allocated==wrapper.freed&&wrapper.commits==0);
    std::cout<<"{\"original_buffer_first_rejected\":true}\n";return 0;
  }
  assert(mode=="fixed");int cases=0;
  {
    media::AlsaWrapper wrapper;unsigned long buffer=8191,period=1023;
    assert(ConfigureHwParams(&wrapper,&pcm,0,0,2,48000,1,buffer,period)==0);
    assert(wrapper.order==std::vector<std::string>({"period","buffer"}));
    assert(buffer==8192&&period==1024&&wrapper.commits==1&&wrapper.freed==1);++cases;
  }
  {
    media::AlsaWrapper wrapper;wrapper.wrong_rate=true;unsigned long buffer=8191,period=1023;
    assert(ConfigureHwParams(&wrapper,&pcm,0,0,2,48000,1,buffer,period)==-EINVAL);
    assert(wrapper.order.empty()&&wrapper.commits==0&&wrapper.freed==1);++cases;
  }
  {
    media::AlsaWrapper wrapper;wrapper.huge_period=true;unsigned long buffer=8191,period=1023;
    assert(ConfigureHwParams(&wrapper,&pcm,0,0,2,48000,1,buffer,period)==-EINVAL);
    assert(wrapper.commits==0&&wrapper.freed==1);++cases;
  }
  {
    media::AlsaWrapper wrapper;wrapper.commit_error=-EIO;unsigned long buffer=8191,period=1023;
    assert(ConfigureHwParams(&wrapper,&pcm,0,0,2,48000,1,buffer,period)==-EIO);
    assert(wrapper.commits==1&&wrapper.freed==1);++cases;
  }
  {
    media::AlsaWrapper wrapper;wrapper.alloc_error=-ENOMEM;unsigned long buffer=8191,period=1023;
    assert(ConfigureHwParams(&wrapper,&pcm,0,0,2,48000,1,buffer,period)==-ENOMEM);
    assert(!wrapper.allocated&&!wrapper.freed&&!wrapper.commits);++cases;
  }
  std::cout<<"{\"actual_hw_cases\":"<<cases<<",\"mock_driver\":true}\n";
}
