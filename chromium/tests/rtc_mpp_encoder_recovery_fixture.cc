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
// Boundary fakes for production patch methods injected by the host test.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <functional>
#include <limits>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <tuple>
#include <type_traits>
#include <utility>
#include <vector>

static int sequence = 2;
static int64_t clock_ms = 100;
struct Job { int sequence; int64_t due; std::function<void()> run; };
static std::vector<Job> jobs;
static bool refuse_main = false, refuse_media = false;
static std::ostringstream test_log;
#define DCHECK(x) assert(x)
#define DCHECK_CALLED_ON_VALID_SEQUENCE(x) assert(sequence == 2)
#define LOG(x) test_log
#define FROM_HERE 0
#define BUILDFLAG(x) 1
constexpr int WEBRTC_VIDEO_CODEC_OK = 0;
constexpr int WEBRTC_VIDEO_CODEC_UNINITIALIZED = -1;
constexpr int WEBRTC_VIDEO_CODEC_FALLBACK_SOFTWARE = -13;
template<class T> using scoped_refptr = std::shared_ptr<T>;
template<class T> using raw_ptr = T*;

void RunReady() {
  for (int count = 0;; ++count) {
    assert(count < 300);
    auto selected = jobs.end();
    for (auto it = jobs.begin(); it != jobs.end(); ++it)
      if (it->due <= clock_ms && (selected == jobs.end() || it->due < selected->due)) selected = it;
    if (selected == jobs.end()) return;
    Job job = std::move(*selected); jobs.erase(selected);
    const int previous = sequence; sequence = job.sequence; job.run(); sequence = previous;
  }
}
namespace base {
struct TimeTicks {
  int64_t value = 0;
  static TimeTicks Now() { return {clock_ms}; }
  bool is_null() const { return value == 0; }
};
int64_t operator-(TimeTicks a, TimeTicks b) { return a.value - b.value; }
int64_t Seconds(int value) { return value * 1000; }
int64_t Milliseconds(int value) { return value; }
template<class T> struct WeakPtr {
  T* pointer = nullptr; std::weak_ptr<int> token;
  T* get() const { return token.expired() ? nullptr : pointer; }
  T* operator->() const { return get(); }
  explicit operator bool() const { return get(); }
};
template<class T> struct WeakPtrFactory {
  T* pointer; std::shared_ptr<int> token = std::make_shared<int>(1);
  explicit WeakPtrFactory(T* value) : pointer(value) {}
  WeakPtr<T> GetWeakPtr() { return {pointer, token}; }
  void InvalidateWeakPtrs() { token = std::make_shared<int>(1); }
};
template<class F, class... Args> auto BindOnce(F function, Args... args) {
  return [function, bound = std::make_tuple(args...)](auto... extra) mutable -> decltype(auto) {
    return std::apply([&](auto... values) -> decltype(auto) {
      if constexpr (std::is_member_function_pointer_v<F>) {
        auto invoke = [&](auto weak, auto... tail) { if (weak) std::invoke(function, weak.get(), tail..., extra...); };
        invoke(values...);
      } else return std::invoke(function, values..., extra...);
    }, bound);
  };
}
struct SequencedTaskRunner {
  int id; explicit SequencedTaskRunner(int value) : id(value) {}
  template<class F> bool PostDelayedTask(int, F function, int64_t delay) {
    if ((id == 1 && refuse_main) || (id == 2 && refuse_media)) return false;
    jobs.push_back({id, clock_ms + delay, std::move(function)}); return true;
  }
};
struct SingleThreadTaskRunner : SequencedTaskRunner {
  explicit SingleThreadTaskRunner(int value) : SequencedTaskRunner(value) {}
  template<class F, class R> bool PostTaskAndReplyWithResult(int, F task, R reply) {
    if (refuse_main) return false;
    const int caller = sequence;
    jobs.push_back({id, clock_ms, [task, reply, caller]() mutable {
      auto value = task(); jobs.push_back({caller, clock_ms, [reply, value]() mutable { reply(value); }});
    }}); return true;
  }
};
struct AutoLock { explicit AutoLock(int&) {} };
struct MappedReadOnlyRegion {
  static inline int alive = 0;
  std::unique_ptr<int> bytes = std::make_unique<int>(42);
  MappedReadOnlyRegion() { ++alive; }
  ~MappedReadOnlyRegion() { --alive; }
};
template<class T> struct RefCountedData { T data; };
}
template<class F, class... Args> auto CrossThreadBindOnce(F f, Args... args) { return base::BindOnce(f, args...); }
template<class F> auto ConvertToBaseOnceCallback(F f) { return f; }
static auto media_runner = std::make_shared<base::SequencedTaskRunner>(2);
static auto main_runner = std::make_shared<base::SingleThreadTaskRunner>(1);
struct MainThreadTaskRunnerRestricted {};
struct FakeMainThread { auto GetTaskRunner(MainThreadTaskRunnerRestricted) { return main_runner; } };
struct Thread {
  static inline FakeMainThread main; static inline bool available = true;
  static FakeMainThread* MainThread() { return available ? &main : nullptr; }
};
bool IsMainThread() { return sequence == 1; }
struct Size { int w = 640, h = 480; int width() const { return w; } int height() const { return h; } };
struct SignaledValue {
  int* result = nullptr; int* signals = nullptr;
  void Set(int value) { if (result) *result = value; }
  void Signal() { if (signals) ++*signals; }
};
struct AsyncEvent {
  struct Value { bool valid = false; bool IsValid() { return valid; } } sv;
  int* result = nullptr; int signals = 0;
  EVENT_VALIDITY
  void SetAndReset(int value) { if (sv.valid) { if (result) *result = value; ++signals; sv.valid = false; } }
};
namespace media {
enum { PIXEL_FORMAT_I420, PIXEL_FORMAT_NV12 };
struct EncoderStatus {
  enum class Codes { kEncoderMojoConnectionError, kEncoderInitializationError, kOther };
  Codes value; std::string message;
  Codes code() const { return value; }
};
struct VideoEncoderInfo { std::string implementation_name = "PenMppVideoEncoder"; bool is_hardware_accelerated = true; };
struct VideoEncodeAccelerator {
  struct Config {
    enum class StorageType { kShmem, kGpuMemoryBuffer };
    int input_format = PIXEL_FORMAT_I420, output_profile = 1, inter_layer_pred = 0;
    StorageType storage_type = StorageType::kShmem;
    Size input_visible_size; std::vector<int> spatial_layers;
  };
};
struct Profile { bool is_software_codec = false; int profile = 1; Size min_resolution{64,64}, max_resolution{1920,1080}; };
struct GpuVideoAcceleratorFactories {
  bool enabled = true, known = true; std::optional<std::vector<Profile>> profiles = std::vector<Profile>{{}};
  scoped_refptr<base::SequencedTaskRunner> runner = media_runner;
  std::vector<std::function<void()>> pending;
  auto GetTaskRunner() { return runner; }
  bool IsGpuVideoEncodeAcceleratorEnabled() { return enabled; }
  bool IsEncoderSupportKnown() { return known; }
  auto GetVideoEncodeAcceleratorSupportedProfiles() { return profiles; }
  template<class F> void NotifyEncoderSupportKnown(F f) { pending.push_back(f); }
  void SignalSupport() { known = true; for (auto& f : pending) runner->PostDelayedTask(0, f, 0); pending.clear(); }
};
}
namespace webrtc { struct VideoEncoder { struct RateControlParameters { int value = 7; }; }; }
struct Platform {
  media::GpuVideoAcceleratorFactories* factories = nullptr; static inline Platform* current = nullptr;
  static auto Current() { return current; }
  auto GetGpuFactories() { assert(IsMainThread()); return factories; }
};
struct DropCounter { int count = 0; void OnFrameDropped(int, int, bool) { ++count; } };
class RTCVideoEncoder {
 public:
  static scoped_refptr<base::SingleThreadTaskRunner> PenMainTaskRunner();
  struct Impl {
    using Mapping = base::RefCountedData<base::MappedReadOnlyRegion>;
    media::GpuVideoAcceleratorFactories* gpu_factories_;
    media::GpuVideoAcceleratorFactories* pen_failed_factories_ = nullptr;
    std::unique_ptr<int> video_encoder_ = std::make_unique<int>(1);
    std::unique_ptr<int> encoded_buffer_reference_holder_ = std::make_unique<int>(1);
    std::unique_ptr<int> black_frame_ = std::make_unique<int>(1), accelerated_frame_pool_ = std::make_unique<int>(1);
    media::VideoEncoderInfo encoder_info_;
    std::optional<media::VideoEncodeAccelerator::Config> pen_config_ = media::VideoEncodeAccelerator::Config{};
    std::optional<webrtc::VideoEncoder::RateControlParameters> pen_rates_;
    std::optional<int> simulcast_to_svc_converter_;
    AsyncEvent async_init_event_;
    int status_ = WEBRTC_VIDEO_CODEC_OK;
    base::TimeTicks last_pen_recovery_;
    uint64_t pen_epoch_ = 0;
    bool pen_recovering_ = false, pen_output_seen_ = true, pen_recovery_info_seen_ = false, pen_require_keyframe_ = false;
    std::vector<int> pending_frames_{1}, submitted_frames_{1}, input_buffers_free_{0}, pending_output_buffers_{0}, output_buffers_{1};
    std::vector<scoped_refptr<Mapping>> input_buffers_{std::make_shared<Mapping>()};
    size_t frames_in_encoder_count_ = 3, output_buffers_in_encoder_count_ = 2;
    bool failed_timestamp_match_ = true;
    int lock_ = 0; DropCounter drops; DropCounter* encoded_image_callback_ = &drops;
    int inits = 0, fallbacks = 0, releases = 0, applied_rate = 0; bool fail_init = false, fail_rates = false;
    media::VideoEncodeAccelerator::Config initialized_config;
    base::WeakPtrFactory<Impl> buffer_callback_factory_{this}, weak_this_factory_{this};
    base::WeakPtr<Impl> weak_this_ = weak_this_factory_.GetWeakPtr();
    explicit Impl(media::GpuVideoAcceleratorFactories* value) : gpu_factories_(value) {}
    bool BeginPenRecovery(const media::EncoderStatus&);
    void RequestPenFactories(uint64_t);
    void OnPenFactories(uint64_t, media::GpuVideoAcceleratorFactories*);
    void OnPenSupport(uint64_t, media::GpuVideoAcceleratorFactories*);
    void FailPenRecovery(uint64_t);
    void NotifyErrorStatus(const media::EncoderStatus& status) {
      ERROR_GATE
      ++fallbacks; status_ = WEBRTC_VIDEO_CODEC_FALLBACK_SOFTWARE; video_encoder_.reset();
      async_init_event_.SetAndReset(status_);
    }
    void CreateAndInitializeVEA(const media::VideoEncodeAccelerator::Config& config, std::optional<int>, SignaledValue) {
      ++inits; initialized_config = config; video_encoder_ = std::make_unique<int>(1);
      status_ = WEBRTC_VIDEO_CODEC_UNINITIALIZED;
      if (fail_init) NotifyErrorStatus({media::EncoderStatus::Codes::kEncoderInitializationError, "failed"});
    }
    void RequestEncodingParametersChangeInternal(const webrtc::VideoEncoder::RateControlParameters& rates, std::optional<Size>) {
      applied_rate = rates.value;
      if (fail_rates) NotifyErrorStatus({media::EncoderStatus::Codes::kOther, "rate failure"});
    }
    void Info(const media::VideoEncoderInfo& info) { INFO_GATE; encoder_info_ = info; }
    void Ready() {
      if (!video_encoder_) return;
      READY_GATE
      status_ = WEBRTC_VIDEO_CODEC_OK;
      READY_RESULT
    }
    void Enqueue(int timestamp) { struct { int timestamp; } frame_chunk{timestamp}; DROP_GATE; pending_frames_.push_back(timestamp); }
    void Rate(webrtc::VideoEncoder::RateControlParameters parameters) { RATE_CACHE; if (status_ == WEBRTC_VIDEO_CODEC_OK) RequestEncodingParametersChangeInternal(parameters, std::nullopt); }
    void ChangeCachedConfig(Size input_visible_size, int profile, int inter_layer_pred,
        const std::vector<int>& spatial_layers, webrtc::VideoEncoder::RateControlParameters parameters) {
      CONFIG_CACHE
    }
    void SizeDuringRecovery(SignaledValue event) { SIZE_GATE; event.Set(0); event.Signal(); }
    void SuspendOrDrain(SignaledValue event) { ABORT_GATE; event.Set(status_); event.Signal(); }
    bool Keyframe(bool requested) {
      struct { bool force_keyframe; } frame_chunk{requested};
      KEYFRAME_GATE
      return force_keyframe;
    }
    void InputBufferReleased(int index) { assert(index == 0); ++releases; }
    auto RetainedRelease() {
      auto callback = RETAINED_CALLBACK;
      return [callback, buffer = input_buffers_[0], owner = buffer_callback_factory_.GetWeakPtr()]() mutable {
        callback(std::move(buffer), owner, 0);
      };
    }
  };
};
PRODUCTION_METHODS
using Impl = RTCVideoEncoder::Impl;
const media::EncoderStatus disconnected{media::EncoderStatus::Codes::kEncoderMojoConnectionError, "lost"};
void Fresh() { jobs.clear(); clock_ms = 100; sequence = 2; refuse_main = refuse_media = false; Thread::available = true; }

int main() {
  media::GpuVideoAcceleratorFactories old, fresh; Platform platform{&fresh}; Platform::current = &platform;
  for (int fault = 0; fault < 12; ++fault) {
    Fresh(); Impl x(&old); media::EncoderStatus status = disconnected;
    if (fault == 0) status.value = media::EncoderStatus::Codes::kOther;
    if (fault == 1) x.encoder_info_.implementation_name = "other";
    if (fault == 2) x.encoder_info_.is_hardware_accelerated = false;
    if (fault == 3) x.pen_output_seen_ = false;
    if (fault == 4) x.pen_config_.reset();
    if (fault == 5) x.pen_config_->input_format = media::PIXEL_FORMAT_NV12;
    if (fault == 6) x.pen_config_->storage_type = media::VideoEncodeAccelerator::Config::StorageType::kGpuMemoryBuffer;
    if (fault == 7) x.pen_config_->spatial_layers = {1,2};
    if (fault == 8) x.simulcast_to_svc_converter_ = 1;
    if (fault == 9) x.async_init_event_.sv.valid = true;
    if (fault == 10) x.status_ = WEBRTC_VIDEO_CODEC_UNINITIALIZED;
    if (fault == 11) x.pen_epoch_ = std::numeric_limits<uint64_t>::max();
    assert(!x.BeginPenRecovery(status)); assert(jobs.empty() && x.video_encoder_ && x.pending_frames_.size() == 1);
  }
  {
    Fresh(); Impl x(&old); auto held = x.RetainedRelease();
    x.ChangeCachedConfig({320,240}, 1, 7, {1}, {88});
    int* bytes = x.input_buffers_[0]->data.bytes.get(); assert(*bytes == 42);
    assert(x.BeginPenRecovery(disconnected));
    assert(!x.video_encoder_ && x.pending_frames_.empty() && x.submitted_frames_.empty() && x.input_buffers_.empty());
    assert(x.frames_in_encoder_count_ == 0 && x.output_buffers_in_encoder_count_ == 0 && !x.black_frame_ && !x.accelerated_frame_pool_);
    for (int n = 0; n < 100; ++n) x.Enqueue(n);
    assert(x.drops.count == 100 && x.pending_frames_.empty());
    x.Rate({91}); assert(x.applied_rate == 0);
    RunReady(); assert(x.inits == 1 && x.gpu_factories_ == &fresh);
    assert(x.initialized_config.input_visible_size.w == 320 && x.initialized_config.input_visible_size.h == 240);
    assert(x.initialized_config.inter_layer_pred == 7 && x.initialized_config.spatial_layers == std::vector<int>{1});
    x.Info({}); x.Ready(); assert(!x.pen_recovering_ && x.status_ == WEBRTC_VIDEO_CODEC_OK && x.applied_rate == 91);
    assert(x.Keyframe(false) && !x.Keyframe(false) && x.Keyframe(true));
    assert(*bytes == 42);
    x.input_buffers_.push_back(std::make_shared<Impl::Mapping>());
    auto fresh_release = x.RetainedRelease();
    held(); assert(x.releases == 0); fresh_release(); assert(x.releases == 1);
    clock_ms += 6000; RunReady(); assert(x.fallbacks == 0);
  }
  assert(base::MappedReadOnlyRegion::alive == 0);
  for (int fault = 0; fault < 10; ++fault) {
    Fresh(); media::GpuVideoAcceleratorFactories candidate; platform.factories = &candidate;
    Impl x(&old);
    if (fault == 0) refuse_main = true;
    if (fault == 1) refuse_media = true;
    if (fault == 2) Thread::available = false;
    if (fault == 3) candidate.enabled = false;
    if (fault == 4) candidate.runner = std::make_shared<base::SequencedTaskRunner>(3);
    if (fault == 5) candidate.profiles.reset();
    if (fault == 6) candidate.profiles->front().is_software_codec = true;
    if (fault == 7) candidate.profiles->clear();
    if (fault == 8) candidate.profiles->front().profile = 2;
    if (fault == 9) candidate.profiles->front().max_resolution = {320,240};
    assert(x.BeginPenRecovery(disconnected)); RunReady(); assert(x.fallbacks == 1 && !x.pen_recovering_);
    x.OnPenFactories(x.pen_epoch_, &fresh); assert(x.inits == 0);
  }
  {
    Fresh(); platform.factories = &old; Impl x(&old);
    assert(x.BeginPenRecovery(disconnected)); RunReady(); assert(x.inits == 0);
    clock_ms += 100; platform.factories = &fresh; RunReady(); assert(x.inits == 1);
    x.Info({}); x.Ready(); assert(x.fallbacks == 0);
    x.pen_output_seen_ = true; assert(!x.BeginPenRecovery(disconnected));
    clock_ms -= 200; assert(!x.BeginPenRecovery(disconnected));
    clock_ms += 31000; assert(x.BeginPenRecovery(disconnected));
    auto epoch = x.pen_epoch_; x.FailPenRecovery(epoch - 1); assert(x.pen_recovering_);
    x.FailPenRecovery(epoch); assert(x.fallbacks == 1);
  }
  {
    Fresh(); media::GpuVideoAcceleratorFactories waiting; waiting.known = false; platform.factories = &waiting;
    Impl x(&old); assert(x.BeginPenRecovery(disconnected)); RunReady(); assert(x.inits == 0);
    waiting.SignalSupport(); RunReady(); assert(x.inits == 1);
    x.Info({}); x.Ready(); assert(!x.pen_recovering_);
  }
  {
    Fresh(); media::GpuVideoAcceleratorFactories waiting; waiting.known = false; platform.factories = &waiting;
    Impl x(&old); assert(x.BeginPenRecovery(disconnected)); RunReady(); clock_ms += 5001; RunReady();
    assert(x.fallbacks == 1); waiting.SignalSupport(); RunReady(); assert(x.inits == 0);
  }
  {
    Fresh(); platform.factories = &fresh; Impl x(&old);
    assert(x.BeginPenRecovery(disconnected)); RunReady(); assert(x.inits == 1);
    clock_ms += 5001; RunReady(); assert(x.fallbacks == 1 && !x.video_encoder_);
    x.Info({}); x.Ready(); assert(x.fallbacks == 1 && !x.pen_recovering_);
  }
  {
    Fresh(); platform.factories = &old; Impl x(&old);
    assert(x.BeginPenRecovery(disconnected)); refuse_media = true; RunReady();
    assert(x.fallbacks == 1);
  }
  {
    Fresh(); Platform::current = nullptr; Impl x(&old);
    assert(x.BeginPenRecovery(disconnected)); RunReady(); clock_ms += 5001; RunReady();
    assert(x.fallbacks == 1); Platform::current = &platform;
  }
  for (int fault = 0; fault < 4; ++fault) {
    Fresh(); platform.factories = &fresh; Impl x(&old); x.fail_init = fault == 0;
    assert(x.BeginPenRecovery(disconnected)); RunReady();
    if (fault == 1) x.Info({"other", true});
    if (fault == 2) x.Info({"PenMppVideoEncoder", false});
    if (fault == 3) x.Ready();
    assert(x.fallbacks == 1 && !x.pen_recovering_);
  }
  {
    Fresh(); platform.factories = &fresh; Impl x(&old); int value = 9, signals = 0;
    assert(x.BeginPenRecovery(disconnected)); x.SizeDuringRecovery({&value,&signals});
    assert(value == WEBRTC_VIDEO_CODEC_FALLBACK_SOFTWARE && signals == 1 && x.fallbacks == 1);
    RunReady(); assert(x.inits == 0);
  }
  {
    Fresh(); platform.factories = &fresh; Impl x(&old); int value = 9, signals = 0;
    assert(x.BeginPenRecovery(disconnected)); x.SuspendOrDrain({&value,&signals});
    assert(value == WEBRTC_VIDEO_CODEC_FALLBACK_SOFTWARE && signals == 1 && x.fallbacks == 1);
    RunReady(); assert(x.inits == 0);
  }
  {
    Fresh(); platform.factories = &fresh; Impl x(&old); int value = 9;
    x.async_init_event_.sv.valid = true; x.async_init_event_.result = &value;
    x.NotifyErrorStatus(disconnected);
    assert(value == WEBRTC_VIDEO_CODEC_FALLBACK_SOFTWARE && x.async_init_event_.signals == 1);
    assert(x.fallbacks == 1 && jobs.empty());
  }
  {
    Fresh(); platform.factories = &fresh; Impl x(&old); x.fail_rates = true; x.Rate({17});
    // An ordinary rate error already follows normal upstream fallback.
    assert(x.fallbacks == 1 && !x.pen_recovering_);
  }
  {
    Fresh(); platform.factories = &fresh; Impl x(&old); x.Rate({17});
    assert(x.BeginPenRecovery(disconnected)); RunReady(); x.fail_rates = true; x.Info({});
    const size_t log_start = test_log.str().size(); x.Ready();
    assert(x.fallbacks == 1 && x.status_ == WEBRTC_VIDEO_CODEC_FALLBACK_SOFTWARE);
    assert(test_log.str().substr(log_start).find("ready epoch=") == std::string::npos);
  }
  {
    Fresh(); platform.factories = &fresh; auto x = std::make_unique<Impl>(&old);
    auto held = x->RetainedRelease(); int* bytes = x->input_buffers_[0]->data.bytes.get();
    assert(x->BeginPenRecovery(disconnected)); x.reset(); assert(*bytes == 42); RunReady(); held();
  }
  assert(base::MappedReadOnlyRegion::alive == 0);
  jobs.clear(); return 0;
}
