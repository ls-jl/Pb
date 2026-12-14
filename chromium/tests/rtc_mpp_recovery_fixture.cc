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
// Boundary fakes for the actual production patch methods injected below.
#include <cassert>
#include <cstdint>
#include <functional>
#include <memory>
#include <optional>
#include <sstream>
#include <tuple>
#include <type_traits>
#include <utility>
#include <vector>

static int sequence=2;
static int64_t clock_ms=100;
struct Job {int sequence;int64_t due;std::function<void()> run;};
static std::vector<Job> jobs;
static bool refuse_main=false,refuse_media=false;
static std::ostringstream test_log;
template<class Signature> struct Callback;
template<class...Args> struct Callback<void(Args...)> {
  std::function<void(Args...)> callback;
  template<class F> Callback(F f):callback(f){}
  void Run(Args...args){callback(args...);}
};
#define DCHECK(x) assert(x)
#define DCHECK_CALLED_ON_VALID_SEQUENCE(x) assert(sequence==2)
#define LOG(x) test_log
#define FROM_HERE 0
template<class T> using scoped_refptr=std::shared_ptr<T>;
template<class T> using raw_ptr=T*;
void RunReady(){
  for(int count=0;;++count){
    assert(count<200);auto selected=jobs.end();
    for(auto it=jobs.begin();it!=jobs.end();++it)
      if(it->due<=clock_ms&&(selected==jobs.end()||it->due<selected->due))selected=it;
    if(selected==jobs.end())return;
    Job job=std::move(*selected);jobs.erase(selected);
    int old=sequence;sequence=job.sequence;job.run();sequence=old;
  }
}
namespace base {
struct TimeTicks {int64_t value=0;static TimeTicks Now(){return {clock_ms};}bool is_null()const{return value==0;}};
int64_t operator-(TimeTicks a,TimeTicks b){return a.value-b.value;}
int64_t Seconds(int n){return n*1000;}int64_t Milliseconds(int n){return n;}
template<class T> struct WeakPtr {
  T* pointer=nullptr;std::weak_ptr<int> token;
  T* get()const{return token.expired()?nullptr:pointer;}explicit operator bool()const{return get();}
};
template<class T> struct WeakPtrFactory {
  T* pointer;std::shared_ptr<int> token=std::make_shared<int>(1);
  explicit WeakPtrFactory(T* p):pointer(p){}
  WeakPtr<T> GetWeakPtr(){return {pointer,token};}
  void InvalidateWeakPtrs(){token=std::make_shared<int>(1);}
};
template<class F,class...Args> auto BindOnce(F function,Args...args){
  return [function,bound=std::make_tuple(args...)](auto...extra)mutable -> decltype(auto){
    return std::apply([&](auto...values) -> decltype(auto){
      if constexpr(std::is_member_function_pointer_v<F>){
        auto invoke=[&](auto weak,auto...tail){if(weak)std::invoke(function,weak.get(),tail...,extra...);};
        invoke(values...);
      }else return std::invoke(function,values...,extra...);
    },bound);
  };
}
struct SequencedTaskRunner {
  int id;explicit SequencedTaskRunner(int n):id(n){}
  template<class F> bool PostDelayedTask(int,F function,int64_t delay){
    if((id==1&&refuse_main)||(id==2&&refuse_media))return false;
    jobs.push_back({id,clock_ms+delay,std::move(function)});return true;
  }
};
struct SingleThreadTaskRunner:SequencedTaskRunner {
  explicit SingleThreadTaskRunner(int n):SequencedTaskRunner(n){}
  template<class F,class R> bool PostTaskAndReplyWithResult(int,F task,R reply){
    if(refuse_main)return false;int caller=sequence;
    jobs.push_back({id,clock_ms,[task,reply,caller]()mutable{
      auto value=task();jobs.push_back({caller,clock_ms,[reply,value]()mutable{reply(value);}});
    }});return true;
  }
};
}
template<class F,class...Args> auto CrossThreadBindOnce(F f,Args...args){return base::BindOnce(f,args...);}
template<class F> auto ConvertToBaseOnceCallback(F f){return f;}
static auto media_runner=std::make_shared<base::SequencedTaskRunner>(2);
static auto main_runner=std::make_shared<base::SingleThreadTaskRunner>(1);
struct MainThreadTaskRunnerRestricted {};
struct FakeMainThread {auto GetTaskRunner(MainThreadTaskRunnerRestricted){return main_runner;}};
struct Thread {static inline FakeMainThread main;static inline bool available=true;
  static FakeMainThread* MainThread(){return available?&main:nullptr;}};
bool IsMainThread(){return sequence==1;}
namespace media {
enum class VideoDecoderType {kUnknown,kPenMpp,kOther};
struct VideoDecoderConfig {int value=7;};
struct DecoderStatus {enum class Codes{kOk,kDisconnected,kBad};Codes value;
  Codes code()const{return value;}bool is_ok()const{return value==Codes::kOk;}};
struct Decoder {VideoDecoderType type=kPenMpp;VideoDecoderType GetDecoderType(){return type;}
  static constexpr auto kPenMpp=VideoDecoderType::kPenMpp;};
struct GpuVideoAcceleratorFactories {
  enum class Supported{kFalse,kTrue};bool known=true,enabled=true,supported=true;
  std::vector<std::function<void()>> pending;
  scoped_refptr<base::SequencedTaskRunner> runner=media_runner;
  auto GetTaskRunner(){return runner;}bool IsGpuVideoDecodeAcceleratorEnabled(){return enabled;}
  bool IsDecoderSupportKnown(){return known;}
  Supported IsDecoderConfigSupported(VideoDecoderConfig){return supported?Supported::kTrue:Supported::kFalse;}
  template<class F> void NotifyDecoderSupportKnown(F callback){pending.push_back(callback);}
  void SignalSupport(){known=true;for(auto& f:pending)runner->PostDelayedTask(0,f,0);pending.clear();}
};
}
struct Platform {media::GpuVideoAcceleratorFactories* factories=nullptr;static inline Platform* current=nullptr;
  static Platform* Current(){return current;}auto GetGpuFactories(){assert(IsMainThread());return factories;}};
struct WebRtcVideoFrameAdapter {struct SharedResources {
  media::GpuVideoAcceleratorFactories* factories;
  static auto Create(media::GpuVideoAcceleratorFactories* f){return std::make_shared<SharedResources>(SharedResources{f});}
};};
struct Waiter{int signals=0;void Signal(){++signals;}};
struct Frame {bool shared;bool HasSharedImage(){return shared;}};
class RTCVideoDecoderAdapter {
 public:
  enum class Status{kOk,kNeedKeyFrame,kError,kRecovering};
  enum class DecodeResult{kOk,kErrorRequestKeyFrame};
  static scoped_refptr<base::SingleThreadTaskRunner> PenMainTaskRunner();
  struct Impl {
    using Type=media::VideoDecoderType;
    const raw_ptr<media::GpuVideoAcceleratorFactories> gpu_factories_;
    scoped_refptr<WebRtcVideoFrameAdapter::SharedResources> frame_adapter_shared_resources_;
    std::unique_ptr<media::Decoder> video_decoder_=std::make_unique<media::Decoder>();
    std::vector<int> pending_buffers_{1},decode_timestamps_{1};int outstanding_decode_requests_=1;
    bool require_key_frame_=false;int consecutive_error_count_=3;uint64_t decoder_generation_=0;
    std::vector<Status> statuses;
    Callback<void(Status)> change_status_callback_=[this](Status s){statuses.push_back(s);};
    media::VideoDecoderConfig pen_config_;
    raw_ptr<media::GpuVideoAcceleratorFactories> pen_factories_=nullptr,pen_failed_factories_=nullptr;
    Type pen_recovery_type_=Type::kUnknown;base::TimeTicks last_pen_recovery_;
    uint64_t pen_epoch_=0;bool pen_recovering_=false,pen_gpu_output_seen_=true;
    std::function<void(bool)> pending_init;int inits=0,normal_decodes=0;
    base::WeakPtrFactory<Impl> weak_decoder_this_factory_{this};
    base::WeakPtr<Impl> weak_decoder_this_=weak_decoder_this_factory_.GetWeakPtr();
    base::WeakPtrFactory<Impl> decoder_callback_factory_{this};
    explicit Impl(media::GpuVideoAcceleratorFactories* f):gpu_factories_(f),
      frame_adapter_shared_resources_(WebRtcVideoFrameAdapter::SharedResources::Create(f)){}
    bool BeginPenRecovery(media::DecoderStatus);
    void RequestPenFactories(uint64_t);
    void OnPenFactories(uint64_t,media::GpuVideoAcceleratorFactories*);
    void OnPenSupport(uint64_t,media::GpuVideoAcceleratorFactories*);
    void OnPenInitialized(uint64_t,bool);void FailPenRecovery(uint64_t);
    template<class F> void Initialize(media::VideoDecoderConfig,F callback,base::TimeTicks,Type* type){
      ++inits;video_decoder_=std::make_unique<media::Decoder>();*type=Type::kPenMpp;pending_init=callback;
    }
    void OnInitializeDone(uint64_t decoder_generation,Callback<void(bool)> init_cb,
        Type* decoder_type,media::DecoderStatus status){
      INIT_GUARD
      *decoder_type=video_decoder_->GetDecoderType();init_cb.Run(status.is_ok());
    }
    void DecodeDrop(Waiter* waiter,std::optional<DecodeResult>* result){DROP_GUARD;++normal_decodes;}
    void ObserveFrame(Frame* frame){OBSERVE_GPU_OUTPUT}
  };
  static std::optional<DecodeResult> Gate(Status status_){
    if(status_==Status::kError)return std::nullopt;
    OUTER_GUARD
    return DecodeResult::kErrorRequestKeyFrame;
  }
};
PRODUCTION_METHODS
using Impl=RTCVideoDecoderAdapter::Impl;
using Status=RTCVideoDecoderAdapter::Status;
constexpr media::DecoderStatus disconnected{media::DecoderStatus::Codes::kDisconnected};
void Fresh(){jobs.clear();clock_ms=100;sequence=2;refuse_main=refuse_media=false;Thread::available=true;}
int main(){
  media::GpuVideoAcceleratorFactories old,fresh;Platform platform{&fresh};Platform::current=&platform;
  for(int kind=0;kind<3;++kind){Fresh();Impl x(&old);
    if(kind==0)x.video_decoder_->type=media::VideoDecoderType::kOther;
    if(kind==1)x.pen_gpu_output_seen_=false;
    assert(!x.BeginPenRecovery(kind==2?media::DecoderStatus{media::DecoderStatus::Codes::kBad}:disconnected));
    assert(x.video_decoder_&&x.statuses.empty());
  }
  Fresh();{
    Impl x(&old);x.pen_gpu_output_seen_=false;Frame cpu{false},gpu{true};
    x.ObserveFrame(&cpu);assert(!x.pen_gpu_output_seen_);
    x.video_decoder_->type=media::VideoDecoderType::kOther;x.ObserveFrame(&gpu);assert(!x.pen_gpu_output_seen_);
    x.video_decoder_->type=media::VideoDecoderType::kPenMpp;x.ObserveFrame(&gpu);assert(x.pen_gpu_output_seen_);
  }
  Fresh();{
    Impl x(&old);auto previous=x.frame_adapter_shared_resources_;
    auto old_decode=base::BindOnce(&Impl::FailPenRecovery,x.decoder_callback_factory_.GetWeakPtr(),uint64_t(1));
    assert(x.BeginPenRecovery(disconnected));assert(!x.video_decoder_&&x.pen_recovering_);
    assert(x.pending_buffers_.empty()&&x.decode_timestamps_.empty()&&x.outstanding_decode_requests_==0);
    std::optional<RTCVideoDecoderAdapter::DecodeResult> result;Waiter waiter;
    x.DecodeDrop(nullptr,nullptr);x.DecodeDrop(&waiter,&result);
    assert(x.normal_decodes==0&&waiter.signals==1&&result==RTCVideoDecoderAdapter::DecodeResult::kErrorRequestKeyFrame);
    old_decode();assert(x.pen_recovering_);
    RunReady();assert(x.inits==1&&x.pen_factories_==&fresh&&x.pen_recovering_);
    assert(x.frame_adapter_shared_resources_!=previous&&previous->factories==&old);
    x.pending_init(true);assert(!x.pen_recovering_&&x.require_key_frame_&&x.statuses.back()==Status::kNeedKeyFrame);
    x.DecodeDrop(nullptr,nullptr);assert(x.normal_decodes==1);
    clock_ms+=5000;RunReady();assert(x.statuses.back()==Status::kNeedKeyFrame);
    assert(!x.BeginPenRecovery(disconnected));
    clock_ms=50;assert(!x.BeginPenRecovery(disconnected));
    clock_ms=30100;assert(x.BeginPenRecovery(disconnected));
    x.OnPenInitialized(1,true);assert(x.pen_recovering_);
  }
  Fresh();{
    platform.factories=&old;Impl x(&old);assert(x.BeginPenRecovery(disconnected));RunReady();assert(!x.inits);
    platform.factories=&fresh;clock_ms+=100;RunReady();assert(x.inits==1);x.pending_init(true);
  }
  Fresh();{
    platform.factories=&fresh;fresh.known=false;Impl x(&old);assert(x.BeginPenRecovery(disconnected));RunReady();
    assert(x.inits==0);fresh.SignalSupport();RunReady();assert(x.inits==1);x.pending_init(true);
  }
  for(int kind=0;kind<6;++kind){Fresh();fresh.known=true;fresh.supported=true;fresh.enabled=true;fresh.runner=media_runner;platform.factories=&fresh;
    if(kind==0)refuse_main=true;if(kind==1)refuse_media=true;if(kind==2)fresh.supported=false;
    if(kind==3)fresh.enabled=false;if(kind==4)Thread::available=false;
    if(kind==5)fresh.runner=std::make_shared<base::SequencedTaskRunner>(3);
    Impl x(&old);assert(x.BeginPenRecovery(disconnected));RunReady();
    assert(!x.pen_recovering_&&!x.video_decoder_&&x.statuses.back()==Status::kError);
  }
  Fresh();fresh.enabled=true;fresh.supported=true;fresh.runner=media_runner;{
    Impl x(&old);assert(x.BeginPenRecovery(disconnected));RunReady();auto init=x.pending_init;
    bool settled=true;media::VideoDecoderType target=media::VideoDecoderType::kUnknown;
    x.OnInitializeDone(0,[&](bool ok){settled=ok;},&target,{media::DecoderStatus::Codes::kOk});
    assert(!settled&&target==media::VideoDecoderType::kUnknown);
    x.OnInitializeDone(x.decoder_generation_,[&](bool ok){settled=ok;},&target,{media::DecoderStatus::Codes::kOk});
    assert(settled&&target==media::VideoDecoderType::kPenMpp);
    clock_ms+=5000;RunReady();assert(x.statuses.back()==Status::kError&&!x.video_decoder_);
    init(true);assert(x.statuses.back()==Status::kError&&!x.pen_recovering_);
  }
  Fresh();{
    fresh.known=false;Impl x(&old);assert(x.BeginPenRecovery(disconnected));RunReady();
    clock_ms+=5000;RunReady();assert(x.statuses.back()==Status::kError&&!x.inits);
    fresh.SignalSupport();RunReady();assert(!x.inits&&!x.pen_recovering_);
  }
  Fresh();{
    fresh.known=false;auto x=std::make_unique<Impl>(&old);
    assert(x->BeginPenRecovery(disconnected));RunReady();assert(!fresh.pending.empty());
    x.reset();fresh.SignalSupport();RunReady();clock_ms+=5000;RunReady();
  }
  Fresh();{
    auto x=std::make_unique<Impl>(&old);assert(x->BeginPenRecovery(disconnected));x.reset();RunReady();
    clock_ms+=5000;RunReady();
  }
  Fresh();{
    Impl x(&old);assert(x.BeginPenRecovery(disconnected));RunReady();x.pen_recovery_type_=media::VideoDecoderType::kOther;
    x.pending_init(true);assert(x.statuses.back()==Status::kError&&!x.video_decoder_);
  }
  Fresh();{
    Impl x(&old);assert(x.BeginPenRecovery(disconnected));RunReady();x.pending_init(false);
    assert(x.statuses.back()==Status::kError&&!x.video_decoder_);
  }
  assert(RTCVideoDecoderAdapter::Gate(Status::kRecovering)==RTCVideoDecoderAdapter::DecodeResult::kOk);
  assert(!RTCVideoDecoderAdapter::Gate(Status::kError));
}
