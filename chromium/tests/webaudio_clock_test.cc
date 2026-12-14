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
// Test boundaries for the extracted BSD-licensed Chromium sink/proxy methods.
#include <cassert>
#include <functional>
#include <iostream>
#include <memory>
#include <mutex>
#include <string>
#include <utility>
#include <vector>

#define DCHECK_CALLED_ON_VALID_THREAD(...) ((void)0)
#define DCHECK(...) assert(__VA_ARGS__)
#define CHECK(...) assert(__VA_ARGS__)
#define CHECK_GT(a, b) assert((a) > (b))
#define THREAD_CHECKER(...)
#define NON_REENTRANT_SCOPE(...) ((void)0)
struct Log { template<class T> Log& operator<<(const T&) { return *this; } };
#define LOG(...) Log()
#define DVLOG(...) Log()
template<class T> struct scoped_refptr : std::shared_ptr<T> {
  scoped_refptr() = default;
  scoped_refptr(std::nullptr_t) : std::shared_ptr<T>(nullptr) {}
  template<class U> scoped_refptr(std::shared_ptr<U> p) : std::shared_ptr<T>(std::move(p)) {}
  explicit scoped_refptr(T* p) : std::shared_ptr<T>(retain(p)) {}
 private:
  static std::shared_ptr<T> retain(T* p) {
    if constexpr (requires { p->shared_from_this(); })
      return std::static_pointer_cast<T>(p->shared_from_this());
    else return std::shared_ptr<T>(p);
  }
};
namespace base {
struct TimeDelta {
  int value = 0;
  bool operator>(TimeDelta other) const { return value > other.value; }
};
using Lock = std::mutex;
using AutoLock = std::lock_guard<Lock>;
template<class Signature> class Callback;
template<class... Args> class Callback<void(Args...)> {
 public:
  Callback() = default;
  template<class F> Callback(F fn) : fn_(std::move(fn)) {}
  bool is_null() const { return !fn_; }
  void Run(Args... args) { assert(fn_);fn_(std::forward<Args>(args)...); }
 private:
  std::function<void(Args...)> fn_;
};
template<class T> using RepeatingCallback = Callback<T>;
template<class T> using OnceCallback = Callback<T>;
template<class F> auto BindRepeating(F fn) { return fn; }
}
namespace media {
using OutputDeviceStatusCB = std::function<void(int)>;
struct ChannelLayoutConfig { static int Stereo() { return 2; } };
struct AudioParameters {
  enum Format { AUDIO_PCM_LOW_LATENCY };
  AudioParameters(Format, int, int rate, int frames) { assert(rate > 0 && frames == 128); }
  bool IsValid() const { return true; }
};
}
namespace blink {
bool graph_locked = false;
bool IsMainThread() { return true; }
class WebLocalFrame {};
using WebString = std::string;
struct MediaStreamAudioTrack {
  bool remote = false;
  static MediaStreamAudioTrack* From(struct MediaStreamComponent*);
};
struct MediaStreamComponent {
  MediaStreamAudioTrack track;
  WebLocalFrame* frame = nullptr;
  bool ended = false;
  WebLocalFrame* CreationFrame() { return frame; }
};
MediaStreamAudioTrack* MediaStreamAudioTrack::From(MediaStreamComponent* c) { return &c->track; }
struct PeerConnectionRemoteAudioTrack {
  static MediaStreamAudioTrack* From(MediaStreamAudioTrack* t) { return t->remote ? t : nullptr; }
};
using MediaStreamComponentVector = std::vector<MediaStreamComponent*>;
struct MediaStreamDescriptor {
  MediaStreamDescriptor(const MediaStreamComponentVector& a, const MediaStreamComponentVector& v) {
    assert(a.size() == 1 && v.empty());component = a.front();
  }
  MediaStreamComponent* component;
};
std::vector<std::unique_ptr<MediaStreamDescriptor>> descriptors;
template<class T, class... Args> T* MakeGarbageCollected(Args&&... args) {
  auto value = std::make_unique<T>(std::forward<Args>(args)...);
  T* raw = value.get();descriptors.push_back(std::move(value));return raw;
}
template<class T> struct Persistent {
  Persistent(T* p) : value(p) {}
  T* Get() const { return value; }
  operator T*() const { return value; }
  T* operator->() const { return value; }
  T* value;
};
struct WebMediaStream { explicit WebMediaStream(MediaStreamDescriptor* d) : descriptor(d) {} MediaStreamDescriptor* descriptor; };
struct WebMediaStreamTrack { explicit WebMediaStreamTrack(MediaStreamComponent* c) : component(c) {} MediaStreamComponent* component; };
class MediaStreamAudioRenderer {
 public:
  virtual ~MediaStreamAudioRenderer() = default;
  virtual void Start() = 0;
  virtual void Play() = 0;
  virtual void Pause() = 0;
  virtual void Stop() = 0;
  virtual void SetVolume(float) = 0;
  virtual void SwitchOutputDevice(const std::string&, media::OutputDeviceStatusCB) = 0;
  virtual base::TimeDelta GetCurrentRenderTime() = 0;
};
struct WebRtcAudioRenderer {
  struct PlayingState {
    bool playing() const { return playing_; }
    void set_playing(bool value) { playing_ = value; }
    void set_volume(float value) { volume_ = value; }
    bool playing_ = false;float volume_ = 1;
  };
};
#include "shared_renderer.inc"
struct OwnedProxy : SharedAudioRenderer { using SharedAudioRenderer::SharedAudioRenderer;~OwnedProxy() override = default; };
struct Delegate : MediaStreamAudioRenderer {
  int refs = 0, starts = 0, stops = 0, plays = 0, pauses = 0;
  void Start() override { ++refs;++starts; }
  void Stop() override { assert(refs > 0);--refs;++stops; }
  void Play() override { ++plays; }
  void Pause() override { ++pauses; }
  void SetVolume(float) override { assert(false); }
  void SwitchOutputDevice(const std::string&, media::OutputDeviceStatusCB) override { assert(false); }
  base::TimeDelta GetCurrentRenderTime() override { return {}; }
};
auto delegate = std::make_shared<Delegate>();
int factory_calls = 0, removed = 0, added = 0, detached = 0;
bool factory_failure = false;
class MediaStreamRendererFactory {
 public:
  scoped_refptr<MediaStreamAudioRenderer> GetAudioRenderer(const WebMediaStream& stream,
      WebLocalFrame* frame, const WebString& device, base::RepeatingCallback<void()>) {
    assert(!graph_locked);
    assert(frame && device.empty() && stream.descriptor->component->track.remote);++factory_calls;
    if (factory_failure) return nullptr;
    return std::make_shared<OwnedProxy>(delegate, stream.descriptor,
        [](MediaStreamDescriptor*, WebRtcAudioRenderer::PlayingState* state) {
          if (state->playing()) delegate->Play();else delegate->Pause();
        }, [](WebRtcAudioRenderer::PlayingState*) { ++removed; });
  }
};
struct WebMediaStreamSource { enum ReadyState { kReadyStateLive, kReadyStateEnded }; };
class WebAudioMediaStreamAudioSink;
struct WebMediaStreamAudioSink {
  static void AddToAudioTrack(WebAudioMediaStreamAudioSink*, WebMediaStreamTrack);
  static void RemoveFromAudioTrack(WebAudioMediaStreamAudioSink*, WebMediaStreamTrack) { ++detached; }
};
struct Converter { void RemoveInput(void*) {} };
struct Fifo { int queued = 0;void Clear() { queued = 0; } };
class WebAudioSourceProvider {
 public:
  virtual ~WebAudioSourceProvider() = default;
  virtual void SetIsActive(bool) {}
};
class WebAudioMediaStreamAudioSink : public WebAudioSourceProvider {
 public:
  static const int kWebAudioRenderBufferSize = 128;
  WebAudioMediaStreamAudioSink(MediaStreamComponent*, int, base::TimeDelta);
  ~WebAudioMediaStreamAudioSink();
  void StartRemoteAudioClock();
  void StopRemoteAudioClock();
  void OnReadyStateChanged(WebMediaStreamSource::ReadyState);
#ifdef PEN_CONTEXT_CLOCK_TEST
  void SetIsActive(bool) override;
#else
  void SetIsActive(bool) override {}
#endif
  bool is_enabled_;
  Persistent<MediaStreamComponent> component_;
  bool track_stopped_;
  base::TimeDelta platform_buffer_duration_;
  media::AudioParameters sink_params_;
  base::Lock lock_;
  std::unique_ptr<Converter> audio_converter_;
  std::unique_ptr<Fifo> fifo_;
  bool context_running_ = false;
  scoped_refptr<MediaStreamAudioRenderer> remote_audio_clock_;
};
void WebMediaStreamAudioSink::AddToAudioTrack(WebAudioMediaStreamAudioSink* sink, WebMediaStreamTrack track) {
  ++added;
  if (track.component->ended) sink->OnReadyStateChanged(WebMediaStreamSource::kReadyStateEnded);
}
#include "sink_methods.inc"
#ifdef PEN_CONTEXT_CLOCK_TEST
template<class T> using Vector = std::vector<T>;
struct AudioSourceProvider { virtual ~AudioSourceProvider() = default;virtual void SetIsActive(bool) = 0; };
struct MediaStreamWebAudioSource : AudioSourceProvider {
  std::unique_ptr<WebAudioSourceProvider> web_audio_source_provider_;
  void SetIsActive(bool) override;
};
struct AudioHandler : std::enable_shared_from_this<AudioHandler> {
  enum class NodeType { kNodeTypeMediaStreamAudioSource, kOther };
  virtual ~AudioHandler() = default;
  virtual NodeType GetNodeType() const { return NodeType::kOther; }
};
struct MediaStreamAudioSourceHandler : AudioHandler {
  NodeType GetNodeType() const override { return NodeType::kNodeTypeMediaStreamAudioSource; }
  std::unique_ptr<AudioSourceProvider> audio_source_provider_;
  void SetContextRunning(bool);
};
struct ExecutionContext {
  bool destroyed = false, frozen = false;
  bool IsContextDestroyed() const { return destroyed; }
  bool IsContextFrozenOrPaused() const { return frozen; }
};
struct V8AudioContextState { enum class Enum { kRunning, kSuspended, kClosed }; };
struct DeferredTaskHandler {
  struct GraphAutoLocker {
    explicit GraphAutoLocker(DeferredTaskHandler&) { assert(!graph_locked);graph_locked = true; }
    ~GraphAutoLocker() { graph_locked = false; }
  };
  Vector<scoped_refptr<AudioHandler>> handlers;
  auto* GetActiveSourceHandlers() { return &handlers; }
};
struct BaseAudioContext {
  V8AudioContextState::Enum state = V8AudioContextState::Enum::kSuspended;
  ExecutionContext* execution = nullptr;
  DeferredTaskHandler tasks;
  auto ContextState() const { return state; }
  auto* GetExecutionContext() const { return execution; }
  auto& GetDeferredTaskHandler() { return tasks; }
  bool MediaStreamSourcesAreRunning() const;
  void UpdateMediaStreamSourceState(bool);
};
#include "context_methods.inc"
#endif
void reset() {
  assert(delegate->refs == 0);delegate = std::make_shared<Delegate>();
  descriptors.clear();factory_calls = removed = added = detached = 0;factory_failure = false;
}
}

int main(int argc, char** argv) {
  using namespace blink;
  assert(argc == 2);
  const bool fixed = std::string(argv[1]) == "fixed";
  WebLocalFrame frame;
  MediaStreamComponent remote{{true}, &frame, false};
#ifndef PEN_CONTEXT_CLOCK_TEST
  if (!fixed) {
    { WebAudioMediaStreamAudioSink sink(&remote, 48000, {10}); }
    assert(factory_calls == 0 && delegate->starts == 0);
    std::cout << "{\"control_missing_clock\":true}\n";return 0;
  }
  { WebAudioMediaStreamAudioSink sink(&remote, 48000, {10});
    assert(delegate->refs == 1 && factory_calls == 1);
    sink.StartRemoteAudioClock();assert(factory_calls == 1);
    sink.OnReadyStateChanged(WebMediaStreamSource::kReadyStateLive);assert(delegate->refs == 1);
    sink.OnReadyStateChanged(WebMediaStreamSource::kReadyStateEnded);assert(delegate->refs == 0);
    sink.OnReadyStateChanged(WebMediaStreamSource::kReadyStateEnded);assert(delegate->stops == 1);
  }
  assert(detached == 0 && delegate->stops == 1 && delegate->plays == 0 && removed == 1);
  reset();
  { WebAudioMediaStreamAudioSink sink(&remote, 48000, {10});assert(delegate->refs == 1); }
  assert(delegate->refs == 0 && detached == 1 && removed == 1);
  reset();
  { auto a = std::make_unique<WebAudioMediaStreamAudioSink>(&remote, 48000, base::TimeDelta{10});
    auto b = std::make_unique<WebAudioMediaStreamAudioSink>(&remote, 48000, base::TimeDelta{10});
    assert(delegate->refs == 2);a.reset();assert(delegate->refs == 1);b.reset();assert(delegate->refs == 0);
  }
  assert(delegate->plays == 0 && delegate->pauses == 0 && removed == 2);
  reset();
  { MediaStreamComponentVector audio{&remote}, video;
    auto descriptor = MakeGarbageCollected<MediaStreamDescriptor>(audio, video);
    auto element = MediaStreamRendererFactory().GetAudioRenderer(WebMediaStream(descriptor), &frame, "", [] {});
    element->Start();element->Play();
    { WebAudioMediaStreamAudioSink sink(&remote, 48000, {10});assert(delegate->refs == 2); }
    assert(delegate->refs == 1 && delegate->plays == 1 && delegate->pauses == 0);
    element->Stop();assert(delegate->refs == 0 && delegate->pauses == 1);
  }
  reset();
  for (auto c : {MediaStreamComponent{{false}, &frame, false}, MediaStreamComponent{{true}, nullptr, false},
                  MediaStreamComponent{{true}, &frame, true}}) {
    WebAudioMediaStreamAudioSink sink(&c, 48000, {10});assert(factory_calls == 0);
  }
  reset();factory_failure = true;
  { WebAudioMediaStreamAudioSink sink(&remote, 48000, {10});assert(factory_calls == 1 && delegate->refs == 0); }
  assert(delegate->starts == 0 && detached == 1);
  reset();
  std::cout << "{\"cases\":8,\"real_sink_and_shared_proxy_methods\":true,\"audible_play_calls_from_clock\":0}\n";
#else
  (void)fixed;
  ExecutionContext execution;
  BaseAudioContext context;context.execution = &execution;
  auto handler = std::make_shared<MediaStreamAudioSourceHandler>();
  auto wrapper = std::make_unique<MediaStreamWebAudioSource>();
  auto sink = std::make_unique<WebAudioMediaStreamAudioSink>(&remote, 48000, base::TimeDelta{10});
  auto* native = sink.get();native->fifo_ = std::make_unique<Fifo>();
  wrapper->web_audio_source_provider_ = std::move(sink);
  handler->audio_source_provider_ = std::move(wrapper);
  context.tasks.handlers.emplace_back(handler);
  context.tasks.handlers.emplace_back(std::make_shared<AudioHandler>());
  assert(factory_calls == 0 && delegate->refs == 0 && !context.MediaStreamSourcesAreRunning());
  context.state = V8AudioContextState::Enum::kRunning;
  context.UpdateMediaStreamSourceState(context.MediaStreamSourcesAreRunning());
  assert(delegate->refs == 1 && factory_calls == 1);
  native->fifo_->queued = 11;
  context.UpdateMediaStreamSourceState(true);assert(factory_calls == 1 && native->fifo_->queued == 11);
  context.state = V8AudioContextState::Enum::kSuspended;
  context.UpdateMediaStreamSourceState(context.MediaStreamSourcesAreRunning());
  assert(delegate->refs == 0 && native->fifo_->queued == 0 && !native->context_running_);
  context.state = V8AudioContextState::Enum::kRunning;
  context.UpdateMediaStreamSourceState(context.MediaStreamSourcesAreRunning());
  assert(delegate->refs == 1 && factory_calls == 2);
  execution.frozen = true;
  context.UpdateMediaStreamSourceState(context.MediaStreamSourcesAreRunning());assert(delegate->refs == 0);
  execution.frozen = false;
  context.UpdateMediaStreamSourceState(context.MediaStreamSourcesAreRunning());assert(delegate->refs == 1);
  context.state = V8AudioContextState::Enum::kClosed;
  context.UpdateMediaStreamSourceState(context.MediaStreamSourcesAreRunning());
  assert(delegate->refs == 0 && handler->audio_source_provider_ && native->component_.Get() == &remote);
  context.UpdateMediaStreamSourceState(false);assert(delegate->stops == 3);
  execution.destroyed = true;context.state = V8AudioContextState::Enum::kRunning;
  assert(!context.MediaStreamSourcesAreRunning());
  context.execution = nullptr;assert(!context.MediaStreamSourcesAreRunning());
  context.tasks.handlers.clear();handler.reset();
  assert(delegate->refs == 0 && delegate->plays == 0 && delegate->pauses == 0 && !graph_locked);
  reset();
  std::cout << "{\"real_context_provider_sink_chain\":true,\"retained_closed_node_releases_clock\":true,\"suspend_resume_freeze\":true}\n";
#endif
}
