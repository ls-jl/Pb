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
// Compiles exact Chromium method bodies; only ALSA, tasks, clock and sinks are
// instrumented. This is control-flow evidence, not a sound-driver timing test.
#include <cassert>
#include <array>
#include <cerrno>
#include <cstdint>
#include <cstring>
#include <deque>
#include <functional>
#include <iostream>
#include <limits>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

static int64_t now_us = 100000;
static std::vector<std::string> messages;
struct Log {
  std::ostringstream text;
  template<typename T> Log& operator<<(const T& value) { text << value; return *this; }
  ~Log() { messages.push_back(text.str()); }
};
#define LOG(...) Log()
#define DVLOG(...) Log()
#define DCHECK(value) assert(value)
#define CHECK(value) assert(value)
#define FROM_HERE 0
namespace base {
enum class ThreadType {kRealtimeAudio};
struct Thread {struct Options {explicit Options(ThreadType) {}};};
template<typename T> struct HeapArray {
  static std::vector<T> Uninit(size_t count) {return std::vector<T>(count);}
};
struct TimeDelta {
  int64_t us;
  int64_t InMicroseconds() const { return us; }
  TimeDelta operator/(int n) const { return {us/n}; }
  TimeDelta operator+(TimeDelta other) const { return {us+other.us}; }
};
struct TimeTicks {
  int64_t us = now_us;
  static TimeTicks Now() { return {now_us}; }
  TimeTicks operator+(TimeDelta other) const { return {us+other.us}; }
  TimeTicks operator-(TimeDelta other) const { return {us-other.us}; }
  TimeDelta operator-(TimeTicks other) const { return {us-other.us}; }
  TimeTicks& operator+=(TimeDelta other) { us += other.us; return *this; }
  bool operator<(TimeTicks other) const { return us < other.us; }
};
namespace subtle { struct PostDelayedTaskPassKey {}; enum class DelayPolicy { kPrecise }; }
template<typename T> T* Unretained(T* value) { return value; }
template<typename T> auto BindOnce(void (T::*method)(),T* object) {
  return [object,method] { (object->*method)(); };
}
}
struct TaskRunner {
  struct Task {std::function<void()> call; base::TimeTicks deadline;};
  std::deque<Task> tasks;
  bool BelongsToCurrentThread() const { return true; }
  void PostDelayedTaskAt(base::subtle::PostDelayedTaskPassKey,int,std::function<void()> task,
                        base::TimeTicks deadline,base::subtle::DelayPolicy) {
    assert(tasks.size()<8);tasks.push_back({std::move(task),deadline});
  }
  void RunOne() {
    assert(!tasks.empty());auto task=std::move(tasks.front());tasks.pop_front();
    now_us=task.deadline.us;task.call();
  }
};
struct Thread {
  TaskRunner runner;
  TaskRunner* task_runner() { return &runner; }
  bool StartWithOptions(base::Thread::Options) {return true;}
};
using snd_pcm_sframes_t = long;
using snd_pcm_format_t = int;
static constexpr snd_pcm_format_t SND_PCM_FORMAT_S16=0;
struct Wrapper {
  std::deque<int> available,reads,resumes;
  std::vector<int> recovery_errors;
  int read_calls=0,resume_calls=0,prepare_calls=0,start_calls=0;
  int prepare_error=0,start_error=0,recover_error=std::numeric_limits<int>::max();
  int PcmAvailUpdate(void*) {
    if(available.empty())return 0;
    int value=available.front();available.pop_front();return value;
  }
  int PcmReadi(void*,int16_t* output,int frames) {
    ++read_calls;int value=-EAGAIN;
    if(!reads.empty()){value=reads.front();reads.pop_front();}
    assert(value<=frames);
    if(value>0)for(int i=0;i<value*2;++i)output[i]=static_cast<int16_t>(100+i);
    return value;
  }
  int PcmRecover(void*,int error,int) {
    recovery_errors.push_back(error);
    return recover_error!=std::numeric_limits<int>::max()?recover_error:(error==-EPIPE?0:error);
  }
  int PcmResume(void*) {
    ++resume_calls;if(resumes.empty())return 0;
    int value=resumes.front();resumes.pop_front();return value;
  }
  int PcmPrepare(void*) {++prepare_calls;return prepare_error;}
  int PcmStart(void*) {++start_calls;return start_error;}
  const char* StrError(int value) {return std::strerror(value<0?-value:value);}
};
struct Parameters {
  int frames=4,rate=1000,channel_count=2;
  int frames_per_buffer() const {return frames;}
  int sample_rate() const {return rate;}
  int channels() const {return channel_count;}
};
struct AudioInputStream {enum class OpenOutcome {kAlreadyOpen,kSuccess,kFailed};};
struct AlsaPcmOutputStream {static constexpr uint32_t kMinLatencyMicros=40000;};
static int requested_ring_us=0,requested_packet_us=0;
namespace alsa_util {
void* OpenCaptureDevice(Wrapper*,const char*,int channels,int rate,snd_pcm_format_t,int ring,int packet) {
  assert(channels==2&&rate==48000);requested_ring_us=ring;requested_packet_us=packet;
  return &requested_ring_us;
}
void* OpenMixer(Wrapper*,const std::string&) {return nullptr;}
void* LoadCaptureMixerElement(Wrapper*,void*) {return nullptr;}
}
struct SignedInt16SampleTypeTraits {};
struct AudioBus {
  std::vector<int16_t> data;
  template<typename T> void FromInterleaved(const std::vector<int16_t>& input) {data=input;}
};
struct Callback {
  int delivered=0,errors=0;std::function<void()> on_error;
  void OnData(AudioBus* bus,base::TimeTicks,double volume,int) {
    assert(volume==.5&&bus->data.size()==8&&bus->data[0]==100);++delivered;
  }
  void OnError() {++errors;if(on_error)on_error();}
};
struct AudioTimestampHelper {
  static base::TimeDelta FramesToTime(long frames,int rate) {return {frames*1000000/rate};}
};
class AlsaPcmInputStream {
 public:
  using AudioInputCallback=Callback;
  using OpenOutcome=AudioInputStream::OpenOutcome;
  static constexpr char kAutoSelectDevice[]="";
  std::string device_name_="plughw:0,1";
  size_t total_samples_per_buffer_=8;
  void* mixer_handle_=nullptr;
  void* mixer_element_handle_=nullptr;
  Wrapper device;Callback callback;Parameters params_;Thread capture_thread_;
  Wrapper* wrapper_=&device;Callback* callback_=&callback;void* device_handle_=nullptr;
  base::TimeDelta buffer_duration_{4000};base::TimeTicks next_read_time_;
  std::vector<int16_t> audio_buffer_=std::vector<int16_t>(8);
  std::unique_ptr<AudioBus> audio_bus_=std::make_unique<AudioBus>();
  bool running_=true,read_callback_behind_schedule_=false;
  void GetAgcVolume(double* value) {*value=.5;}
  void StartAgc() {}
  void HandleError(const char*,int) {callback_->OnError();}
#include "alsa_declarations.inc"
};
#include "alsa_methods.inc"

static void FutureRetry(AlsaPcmInputStream& source) {
  auto& tasks=source.capture_thread_.runner.tasks;
  assert(tasks.size()==1&&tasks.front().deadline.us==now_us+2000);
  assert(source.next_read_time_.us==tasks.front().deadline.us);
  assert(!source.read_callback_behind_schedule_&&source.running_);
}
int main(int argc,char** argv) {
  assert(argc==2);const std::string mode=argv[1];
  if(mode=="control") {
    AlsaPcmInputStream source;source.device.available={12};source.device.reads={-EPIPE,-EAGAIN,-EAGAIN};
    source.ReadAudio();assert(source.device.read_calls==3);
    assert(source.device.recovery_errors==std::vector<int>({-EPIPE,-EAGAIN,-EAGAIN}));
    std::cout<<"{\"old_stale_batch_reads\":3,\"old_transient_recoveries\":2}\n";return 0;
  }
  assert(mode=="fixed");int cases=0;
  {
    AlsaPcmInputStream source;source.device.available={12};source.device.reads={-EPIPE,-EAGAIN,-EAGAIN};
    source.next_read_time_.us=now_us-1000000;source.read_callback_behind_schedule_=true;
    source.ReadAudio();assert(source.device.read_calls==1);
    assert(source.device.recovery_errors==std::vector<int>({-EPIPE}));assert(source.device.start_calls==1);
    FutureRetry(source);source.device.available={4,0};source.device.reads={4};
    source.capture_thread_.runner.RunOne();assert(source.callback.delivered==1);++cases;
  }
  {
    AlsaPcmInputStream source;source.params_.frames=480;source.params_.rate=48000;
    source.total_samples_per_buffer_=960;source.buffer_duration_.us=10000;
    assert(source.Open()==AlsaPcmInputStream::OpenOutcome::kSuccess);
    assert(requested_ring_us==80000&&requested_packet_us==10000);
    assert(source.audio_buffer_.size()==960);
    source.callback_=nullptr;source.running_=false;source.Start(&source.callback);
    assert(source.running_&&source.device.start_calls==1);
    assert(source.capture_thread_.runner.tasks.size()==1);
    assert(source.capture_thread_.runner.tasks.front().deadline.us==now_us+15000);++cases;
  }
  for(int error:{-EAGAIN,-EINTR})for(bool availability:{false,true}) {
    AlsaPcmInputStream source;source.next_read_time_.us=now_us-1000000;source.read_callback_behind_schedule_=true;
    source.device.available={availability?error:12};source.device.reads={error};source.ReadAudio();
    assert(source.device.recovery_errors.empty()&&source.device.start_calls==0&&source.callback.errors==0);
    assert(source.device.read_calls==(availability?0:1));FutureRetry(source);++cases;
  }
  {
    AlsaPcmInputStream source;source.device.available={-ESTRPIPE,-ESTRPIPE};source.device.resumes={-EAGAIN,0};
    source.ReadAudio();FutureRetry(source);source.capture_thread_.runner.RunOne();FutureRetry(source);
    assert(source.device.resume_calls==2&&source.device.recovery_errors.empty()&&source.device.prepare_calls==0);
    assert(source.device.start_calls==0&&source.callback.errors==0);++cases;
  }
  for(int failure:{0,1,2}) {
    AlsaPcmInputStream source;source.device.available={-ESTRPIPE};source.device.resumes={-ENOSYS};
    if(failure==1)source.device.prepare_error=-ENODEV;
    if(failure==2)source.device.start_error=-EBADFD;
    source.callback.on_error=[&]{assert(!source.running_);};
    source.ReadAudio();assert(source.device.resume_calls==1&&source.device.prepare_calls==1);
    assert(source.device.recovery_errors.empty()&&source.device.start_calls==(failure==1?0:1));
    if(failure){assert(!source.running_&&source.callback.errors==1&&source.capture_thread_.runner.tasks.empty());}
    else FutureRetry(source);
    ++cases;
  }
  for(bool availability:{false,true}) {
    AlsaPcmInputStream source;source.device.available={availability?-ENODEV:12};source.device.reads={-ENODEV};
    source.callback.on_error=[&]{assert(!source.running_);};source.ReadAudio();
    assert(source.callback.errors==1&&!source.running_&&source.capture_thread_.runner.tasks.empty());
    assert(source.device.recovery_errors.empty());source.ReadAudio();assert(source.callback.errors==1);++cases;
  }
  {
    AlsaPcmInputStream source;source.device.available={12};source.device.reads={-EPIPE};source.device.recover_error=-EIO;
    source.callback.on_error=[&]{assert(!source.running_);};source.ReadAudio();
    assert(source.callback.errors==1&&!source.running_&&source.capture_thread_.runner.tasks.empty());++cases;
  }
  for(int count:{0,2}) {
    AlsaPcmInputStream source;source.device.available={12};source.device.reads={count};source.ReadAudio();
    assert(source.device.read_calls==1&&source.callback.delivered==0);FutureRetry(source);++cases;
  }
  for(int error:{-EPIPE,-EAGAIN,-EIO}) {
    AlsaPcmInputStream source;source.device.available={12,error};source.device.reads={4};
    source.next_read_time_.us=now_us-1000000;source.ReadAudio();
    assert(source.callback.delivered==1&&source.device.read_calls==1);
    if(error==-EIO){assert(source.callback.errors==1&&!source.running_&&source.capture_thread_.runner.tasks.empty());}
    else FutureRetry(source);
    if(error==-EPIPE)assert(source.device.recovery_errors==std::vector<int>({-EPIPE}));
    else assert(source.device.recovery_errors.empty());
    ++cases;
  }
  {
    AlsaPcmInputStream source;source.device.available={12,0,0,0};source.device.reads={4,4,4};source.ReadAudio();
    assert(source.callback.delivered==3&&source.device.read_calls==3&&source.callback.errors==0);++cases;
  }
  {
    AlsaPcmInputStream source;source.device.available={0};source.ReadAudio();FutureRetry(source);
    source.running_=false;source.capture_thread_.runner.RunOne();
    assert(source.device.read_calls==0&&source.callback.delivered==0&&source.capture_thread_.runner.tasks.empty());++cases;
  }
  std::cout<<"{\"actual_method_cases\":"<<cases<<",\"mock_boundaries\":true,\"hardware_accepted\":false}\n";
}
