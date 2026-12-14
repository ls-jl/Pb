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
// Actual OpenDevice/SetParams bodies; PCM hardware/software calls are mocked.
#include <cassert>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>
#include <cerrno>
struct Log {template<typename T> Log& operator<<(const T&) {return *this;}};
#define LOG(...) Log()
struct snd_pcm_t {};
using snd_pcm_format_t=int;
using snd_pcm_stream_t=int;
using snd_pcm_access_t=int;
using snd_pcm_uframes_t=unsigned long;
static constexpr int SND_PCM_NONBLOCK=1,SND_PCM_ACCESS_RW_INTERLEAVED=2;
namespace base {struct Time {static constexpr int64_t kMicrosecondsPerSecond=1000000;};}
namespace media {
struct AlsaWrapper {
  snd_pcm_t pcm;
  int open_error=0,default_error=0,custom_error=0,default_calls=0,custom_calls=0,closes=0;
  unsigned long sw_buffer=0,sw_period=0;
  unsigned long requested_buffer=0,requested_period=0;
  std::vector<std::string> order;
  int PcmOpen(snd_pcm_t** handle,const char*,int,int flags) {
    assert(flags==SND_PCM_NONBLOCK);if(open_error)return open_error;*handle=&pcm;return 0;
  }
  int PcmSetParams(snd_pcm_t*,int,int,int,unsigned int,int,int) {
    ++default_calls;order.push_back("default");return default_error;
  }
  const char* StrError(int error) {return std::strerror(-error);}
};
}
#include "alsa_hw_mock.inc"
int ConfigureSwParams(media::AlsaWrapper* wrapper,snd_pcm_t*,snd_pcm_uframes_t buffer,snd_pcm_uframes_t period) {
  wrapper->sw_buffer=buffer;wrapper->sw_period=period;return 0;
}
namespace alsa_util {int CloseDevice(media::AlsaWrapper* wrapper,snd_pcm_t*) {++wrapper->closes;return 0;}}
#include "alsa_setparams.inc"
#include "alsa_opendevice.inc"
int main(int argc,char** argv) {
  assert(argc==2);const std::string mode=argv[1];
  if(mode=="control") {
    media::AlsaWrapper wrapper;
    assert(OpenDevice(&wrapper,"plughw:0,1",1,2,48000,0,170664,21333));
    assert(wrapper.default_calls==1&&wrapper.custom_calls==0);
    assert(SetParams(&wrapper,&wrapper.pcm,0,2,48000,8191,1023)==0);
    assert(wrapper.sw_buffer==8191&&wrapper.sw_period==1023);
    std::cout<<"{\"original_ignored_capture_period\":true,\"original_sw_values_not_negotiated\":true}\n";return 0;
  }
  assert(mode=="fixed");int cases=0;
  {
    media::AlsaWrapper wrapper;assert(OpenDevice(&wrapper,"plughw:0,1",1,2,48000,0,170664,21333));
    assert(wrapper.custom_calls==1&&wrapper.default_calls==0);
    assert(wrapper.requested_buffer==8192&&wrapper.requested_period==1024);
    assert(wrapper.sw_buffer==8192&&wrapper.sw_period==1024);++cases;
  }
  {
    media::AlsaWrapper wrapper;assert(OpenDevice(&wrapper,"output",0,2,48000,0,40000));
    assert(wrapper.custom_calls==0&&wrapper.default_calls==1);++cases;
  }
  {
    media::AlsaWrapper wrapper;wrapper.custom_error=-EINVAL;
    assert(OpenDevice(&wrapper,"legacy-input",1,2,48000,0,170664,21333));
    assert(wrapper.order==std::vector<std::string>({"custom","default"}));++cases;
  }
  {
    media::AlsaWrapper wrapper;wrapper.custom_error=-EIO;wrapper.default_error=-ENODEV;
    assert(!OpenDevice(&wrapper,"lost-input",1,2,48000,0,170664,21333));
    assert(wrapper.custom_calls==1&&wrapper.default_calls==1&&wrapper.closes==1);++cases;
  }
  {
    media::AlsaWrapper wrapper;wrapper.open_error=-ENODEV;
    assert(!OpenDevice(&wrapper,"missing",1,2,48000,0,170664,21333));
    assert(wrapper.custom_calls==0&&wrapper.default_calls==0&&wrapper.closes==0);++cases;
  }
  std::cout<<"{\"actual_open_cases\":"<<cases<<",\"mock_hardware\":true}\n";
}
