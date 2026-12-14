// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
// Verbatim production methods; Content, Mojo, weak pointers and route IO are fakes.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <tuple>
#include <type_traits>
#include <utility>
#include <vector>
#include "pen_capture_device_state.h"
#include "pen_capture_leases.h"

#define FROM_HERE 0
static std::ostringstream logging;
#define LOG(level) logging

namespace base {
template<class T> struct WeakPtr {
  T* pointer;
  std::weak_ptr<int> life;
  explicit operator bool() const { return !life.expired(); }
  T* operator->() const { assert(*this); return pointer; }
};
template<class T> struct WeakPtrFactory {
  T* pointer;
  std::shared_ptr<int> life = std::make_shared<int>(1);
  WeakPtr<T> GetWeakPtr() { return {pointer, life}; }
};
template<class Signature> class OnceCallback;
template<class R, class... Args> class OnceCallback<R(Args...)> {
  struct Function {
    virtual ~Function() = default;
    virtual R Run(Args...) = 0;
  };
  template<class F> struct Bound final : Function {
    F function;
    explicit Bound(F f) : function(std::move(f)) {}
    R Run(Args... args) override { return function(std::forward<Args>(args)...); }
  };
 public:
  OnceCallback() = default;
  OnceCallback(OnceCallback&&) = default;
  OnceCallback& operator=(OnceCallback&&) = default;
  template<class F> requires (!std::is_same_v<std::decay_t<F>, OnceCallback>)
  OnceCallback(F f) : function_(std::make_unique<Bound<F>>(std::move(f))) {}
  R Run(Args... args) {
    assert(function_);
    auto function = std::move(function_);
    return function->Run(std::forward<Args>(args)...);
  }
 private:
  std::unique_ptr<Function> function_;
};
using RepeatingClosure = std::function<void()>;
template<class F, class... Args> auto BindOnce(F function, Args&&... args) {
  return [function, bound = std::make_tuple(std::forward<Args>(args)...)](auto&&... rest) mutable {
    return std::apply([&](auto&... values) {
      return function(std::move(values)..., std::forward<decltype(rest)>(rest)...);
    }, bound);
  };
}
struct TaskRunner {
  std::vector<OnceCallback<void()>> tasks;
  template<class Work, class Reply> void PostTaskAndReplyWithResult(int, Work work, Reply reply) {
    tasks.emplace_back([work = std::move(work), reply = std::move(reply)]() mutable {
      reply(work());
    });
  }
  void Drain() {
    auto pending = std::move(tasks);
    tasks.clear();
    for (auto& task : pending) task.Run();
  }
};
}

namespace url {
struct Origin {
  int value = 1;
  bool operator==(const Origin&) const = default;
};
}
namespace blink {
constexpr int MEDIA_GENERATE_STREAM = 1;
namespace mojom {
enum class MediaStreamType { NO_SERVICE, DEVICE_AUDIO_CAPTURE, DEVICE_VIDEO_CAPTURE };
enum class MediaStreamRequestResult {
  OK = 0, PERMISSION_DENIED = 1, NO_HARDWARE = 4,
  TRACK_START_FAILURE_AUDIO = 10, DEVICE_IN_USE = 16,
};
}
struct MediaStreamDevice { std::string id; };
using MediaStreamDevices = std::vector<MediaStreamDevice>;
namespace mojom {
struct StreamDevices {
  std::optional<MediaStreamDevice> audio_device, video_device;
  static auto New() { return std::make_shared<StreamDevices>(); }
};
struct StreamDevicesSet {
  std::vector<std::shared_ptr<StreamDevices>> stream_devices;
  static auto New() { return std::make_unique<StreamDevicesSet>(); }
};
using StreamDevicesSetPtr = std::unique_ptr<StreamDevicesSet>;
}
}
namespace content {
struct WebContents;
struct RenderFrameHost;
struct WeakDocumentPtr {
  RenderFrameHost* frame = nullptr;
  std::weak_ptr<int> document;
  RenderFrameHost* AsRenderFrameHostIfValid() const {
    return document.expired() ? nullptr : frame;
  }
};
struct RenderFrameHost {
  static inline RenderFrameHost* current = nullptr;
  WebContents* contents = nullptr;
  url::Origin origin;
  std::shared_ptr<int> document = std::make_shared<int>(1);
  static RenderFrameHost* FromID(int process, int frame) {
    return process == 1 && frame == 2 ? current : nullptr;
  }
  url::Origin GetLastCommittedOrigin() const { return origin; }
  WeakDocumentPtr GetWeakDocumentPtr() { return {this, document}; }
};
struct WebContents {
  static WebContents* FromRenderFrameHost(RenderFrameHost* frame) { return frame->contents; }
};
struct MediaStreamRequest {
  int render_process_id = 1, render_frame_id = 2, page_request_id = 0;
  int request_type = blink::MEDIA_GENERATE_STREAM;
  bool request_pan_tilt_zoom_permission = false;
  blink::mojom::MediaStreamType audio_type = blink::mojom::MediaStreamType::NO_SERVICE;
  blink::mojom::MediaStreamType video_type = blink::mojom::MediaStreamType::NO_SERVICE;
  url::Origin url_origin;
  std::vector<std::string> requested_audio_device_ids, requested_video_device_ids;
};
struct MediaStreamUI { virtual ~MediaStreamUI() = default; };
using MediaResponseCallback = base::OnceCallback<void(const blink::mojom::StreamDevicesSet&,
    blink::mojom::MediaStreamRequestResult, std::unique_ptr<MediaStreamUI>)>;
struct MediaCaptureDevices {
  blink::MediaStreamDevices audio, video;
  static MediaCaptureDevices* GetInstance() { static MediaCaptureDevices devices; return &devices; }
  const auto& GetAudioCaptureDevices() { return audio; }
  const auto& GetVideoCaptureDevices() { return video; }
};
}
namespace pen {
using Type = blink::mojom::MediaStreamType;
using Result = blink::mojom::MediaStreamRequestResult;
struct CapturePermissions {
  bool allowed = true;
  std::function<void()> on_allows;
  struct Failure { content::RenderFrameHost* frame; unsigned mask; std::string reason; };
  std::vector<Failure> failures;
  bool Allows(content::RenderFrameHost* frame, unsigned) {
    const bool result = frame && allowed;
    if (on_allows) { auto callback = std::move(on_allows); callback(); }
    return result;
  }
  void ReportFailure(content::RenderFrameHost* frame, unsigned mask, const char* reason) {
    assert(frame && mask);
    const std::string fixed(reason);
    assert(fixed == "capture_no_hardware" || fixed == "capture_device_busy" ||
        fixed == "capture_route_failed");
    failures.push_back({frame, mask, fixed});
  }
};
struct RouteOwner {
  bool available = true;
  unsigned acquisitions = 0;
  template<class Admission> bool Acquire(Admission allowed) {
    ++acquisitions;
    return allowed() && available;
  }
};
struct CaptureRouteState { RouteOwner owner; std::string directory = "unused", session = "unused"; };
struct CaptureRouteTicket {
  static inline unsigned live = 0;
  explicit CaptureRouteTicket(std::shared_ptr<CaptureRouteState> state) : state(std::move(state)) { ++live; }
  ~CaptureRouteTicket() { assert(live); --live; }
  std::shared_ptr<CaptureRouteState> state;
};
static bool host_allowed = true;
struct HostState { bool allowed; };
static HostState ReadCaptureHost(const char*, const std::string&) { return {host_allowed}; }
class CaptureSessions;
struct StreamOwner final : content::MediaStreamUI {
  StreamOwner(base::WeakPtr<CaptureSessions>, uint64_t);
  ~StreamOwner() override;
  base::WeakPtr<CaptureSessions> owner_;
  uint64_t id_;
};
class CaptureSessions {
 public:
  struct Context {
    content::WeakDocumentPtr document;
    unsigned mask;
    CaptureRequestKey request;
    std::shared_ptr<CaptureRouteTicket> route;
  };
  explicit CaptureSessions(CapturePermissions* permissions) : permissions_(permissions) {}
  bool Fresh() const { return fresh; }
  content::WebContents* web_contents() { return contents; }
  void Changed() {
    ++changes;
    if (on_changed) { auto callback = on_changed; callback(); }
  }
  void Retire(uint64_t);
  void Request(const content::MediaStreamRequest&, content::MediaResponseCallback);
  void AudioReady(uint64_t, blink::mojom::StreamDevicesSetPtr, content::MediaResponseCallback,
      std::unique_ptr<CaptureRouteTicket>);
  CapturePermissions* permissions_;
  bool fresh = true, audio_ = true;
  std::string camera_ = "/dev/video30";
  content::WebContents* contents = nullptr;
  CaptureLeases<Context, base::RepeatingClosure> leases_;
  CaptureRequestSequence requests_;
  unsigned changes = 0;
  std::function<void()> on_changed;
  std::shared_ptr<base::TaskRunner> io_ = std::make_shared<base::TaskRunner>();
  std::shared_ptr<CaptureRouteState> route_ = std::make_shared<CaptureRouteState>();
  base::WeakPtrFactory<CaptureSessions> weak_factory_{this};
};
PRODUCTION_STREAM_OWNER
PRODUCTION_SELECT
PRODUCTION_METHODS

struct Test {
  CapturePermissions permissions;
  content::WebContents contents;
  content::RenderFrameHost frame;
  std::unique_ptr<CaptureSessions> sessions = std::make_unique<CaptureSessions>(&permissions);
  std::shared_ptr<base::TaskRunner> runner = sessions->io_;
  unsigned callbacks = 0;
  Result result = Result::OK;
  std::unique_ptr<content::MediaStreamUI> ui;
  std::function<void()> on_reply;
  Test() {
    frame.contents = &contents;
    content::RenderFrameHost::current = &frame;
    sessions->contents = &contents;
    auto* devices = content::MediaCaptureDevices::GetInstance();
    devices->audio = {{"mic"}};
    devices->video = {{"/dev/video30"}};
    host_allowed = true;
  }
  ~Test() {
    ui.reset();
    sessions.reset();
    runner->Drain();
    content::RenderFrameHost::current = nullptr;
    assert(!CaptureRouteTicket::live);
  }
  uint64_t Reserve(unsigned mask = 1) {
    return sessions->leases_.Reserve({frame.GetWeakDocumentPtr(), mask, {1, 2, 0}, {}});
  }
  static blink::mojom::StreamDevicesSetPtr Devices(unsigned mask = 1) {
    auto set = blink::mojom::StreamDevicesSet::New();
    auto stream = blink::mojom::StreamDevices::New();
    if (mask & 1) stream->audio_device = blink::MediaStreamDevice{"mic"};
    if (mask & 2) stream->video_device = blink::MediaStreamDevice{"/dev/video30"};
    set->stream_devices.push_back(std::move(stream));
    return set;
  }
  content::MediaResponseCallback Reply() {
    return [this](const blink::mojom::StreamDevicesSet& set, Result response,
        std::unique_ptr<content::MediaStreamUI> owner) {
      ++callbacks;
      result = response;
      assert((response == Result::OK) == !set.stream_devices.empty());
      assert((response == Result::OK) == bool(owner));
      ui = std::move(owner);
      if (on_reply) on_reply();
    };
  }
  void Ready(uint64_t id, bool route, unsigned mask = 1) {
    sessions->AudioReady(id, Devices(mask), Reply(), route ?
        std::make_unique<CaptureRouteTicket>(sessions->route_) : nullptr);
  }
  static content::MediaStreamRequest RequestFor(unsigned mask = 1) {
    content::MediaStreamRequest request;
    if (mask & 1) request.audio_type = Type::DEVICE_AUDIO_CAPTURE;
    if (mask & 2) request.video_type = Type::DEVICE_VIDEO_CAPTURE;
    return request;
  }
  void Expect(Result expected, const char* reason = nullptr, unsigned mask = 1) {
    assert(callbacks == 1 && result == expected);
    if (!reason) { assert(permissions.failures.empty()); return; }
    assert(permissions.failures.size() == 1);
    const auto& failure = permissions.failures.front();
    assert(failure.frame == &frame && failure.mask == mask && failure.reason == reason);
  }
};

static void AudioCompletionFailures() {
  for (unsigned mask : {1u, 3u}) {
    Test test;
    auto unrelated = test.Reserve(2);
    auto id = test.Reserve(mask);
    test.on_reply = [&] {
      assert(!test.sessions->leases_.Find(id));
      assert(test.sessions->leases_.Find(unrelated));
      assert(test.permissions.allowed);
    };
    test.Ready(id, false, mask);
    test.Expect(Result::TRACK_START_FAILURE_AUDIO, "capture_route_failed", mask);
  }
  for (bool route : {false, true}) {
    for (unsigned cause = 0; cause < 7; ++cause) {
      Test test;
      const auto id = test.Reserve();
      if (cause == 0) test.sessions->fresh = false;
      if (cause == 1) test.permissions.allowed = false;
      if (cause == 2) test.frame.document.reset();
      if (cause == 3) test.sessions->leases_.Retire(id);
      if (cause == 4) test.sessions->leases_.Find(id)->context.mask = 3;
      auto set = cause == 5 ? nullptr : Test::Devices(cause == 6 ? 0 : 1);
      test.sessions->AudioReady(id, std::move(set), test.Reply(), route ?
          std::make_unique<CaptureRouteTicket>(test.sessions->route_) : nullptr);
      test.Expect(Result::PERMISSION_DENIED);
      assert(!test.sessions->leases_.Find(id) && !CaptureRouteTicket::live);
    }
  }
  {
    Test test;
    auto id = test.Reserve();
    auto set = Test::Devices();
    set->stream_devices.push_back(blink::mojom::StreamDevices::New());
    test.sessions->AudioReady(id, std::move(set), test.Reply(), nullptr);
    test.Expect(Result::PERMISSION_DENIED);
  }
  for (bool route : {false, true}) {
    Test test;
    const auto id = test.Reserve();
    test.permissions.on_allows = [&] { test.sessions.reset(); };
    test.Ready(id, route);
    test.Expect(Result::PERMISSION_DENIED);
    assert(!test.sessions && !CaptureRouteTicket::live);
  }
  for (bool valid : {false, true}) {
    Test test;
    const auto id = test.Reserve();
    test.sessions->fresh = valid;
    test.sessions->on_changed = [&] { test.sessions.reset(); };
    test.Ready(id, false);
    test.Expect(valid ? Result::TRACK_START_FAILURE_AUDIO : Result::PERMISSION_DENIED,
        valid ? "capture_route_failed" : nullptr);
    assert(!test.sessions);
  }
  {
    Test test;
    const auto id = test.Reserve(3);
    test.Ready(id, true, 3);
    test.Expect(Result::OK);
    assert(test.sessions->leases_.Find(id)->context.route && CaptureRouteTicket::live == 1);
    test.ui.reset();
    assert(!test.sessions->leases_.Find(id) && !CaptureRouteTicket::live);
  }
}

static void RequestFailures() {
  for (unsigned mask : {1u, 2u, 3u}) {
    Test test;
    auto* devices = content::MediaCaptureDevices::GetInstance();
    if (mask & 1) devices->audio.clear();
    else devices->video.clear();
    test.sessions->Request(Test::RequestFor(mask), test.Reply());
    test.Expect(Result::NO_HARDWARE, "capture_no_hardware", mask);
    assert(test.sessions->leases_.entries().empty() && test.runner->tasks.empty());
  }
  for (unsigned mask : {1u, 2u}) {
    Test test;
    auto request = Test::RequestFor(mask);
    if (mask == 1) request.requested_audio_device_ids = {"missing"};
    else request.requested_video_device_ids = {"/dev/video31"};
    test.sessions->Request(request, test.Reply());
    test.Expect(Result::NO_HARDWARE, "capture_no_hardware", mask);
  }
  {
    Test test;
    content::MediaCaptureDevices::GetInstance()->video.clear();
    test.sessions->Request(Test::RequestFor(3), test.Reply());
    test.Expect(Result::NO_HARDWARE, "capture_no_hardware", 3);
  }
  for (unsigned cause = 0; cause < 3; ++cause) {
    Test test;
    const unsigned mask = cause == 0 ? 2 : 1;
    if (cause == 0) test.Reserve(2);
    if (cause == 1) assert(test.sessions->requests_.Accept({1, 2, 0}));
    if (cause == 2) for (unsigned index = 0; index < 4; ++index) assert(test.Reserve());
    const auto count = test.sessions->leases_.entries().size();
    test.sessions->Request(Test::RequestFor(mask), test.Reply());
    test.Expect(Result::DEVICE_IN_USE, "capture_device_busy", mask);
    assert(test.sessions->leases_.entries().size() == count && test.runner->tasks.empty());
  }
  for (bool fresh : {false, true}) {
    Test test;
    test.sessions->fresh = fresh;
    test.permissions.allowed = !fresh;
    content::MediaCaptureDevices::GetInstance()->audio.clear();
    test.sessions->Request(Test::RequestFor(), test.Reply());
    test.Expect(Result::PERMISSION_DENIED);
  }
  for (unsigned cause = 0; cause < 5; ++cause) {
    Test test;
    auto request = Test::RequestFor();
    if (cause == 0) request.url_origin.value = 2;
    if (cause == 1) request.request_pan_tilt_zoom_permission = true;
    if (cause == 2) test.sessions->audio_ = false;
    if (cause == 3) test.frame.contents = nullptr;
    if (cause == 4) request.render_frame_id = -1;
    test.sessions->Request(request, test.Reply());
    test.Expect(Result::PERMISSION_DENIED);
  }
  {
    Test test;
    test.sessions->Request(Test::RequestFor(2), test.Reply());
    test.Expect(Result::OK);
    assert(test.sessions->leases_.entries().size() == 1 && test.runner->tasks.empty());
    test.ui.reset();
    assert(test.sessions->leases_.entries().empty());
  }
}

static void AsyncRouteCompletion() {
  for (unsigned cause = 0; cause < 5; ++cause) {
    Test test;
    const auto route = test.sessions->route_;
    route->owner.available = false;
    test.sessions->Request(Test::RequestFor(3), test.Reply());
    assert(!test.callbacks && test.runner->tasks.size() == 1);
    if (cause == 1) test.sessions->fresh = false;
    if (cause == 2) test.permissions.allowed = false;
    if (cause == 3) test.sessions.reset();
    if (cause == 4) test.frame.document.reset();
    test.runner->Drain();
    test.Expect(cause ? Result::PERMISSION_DENIED : Result::TRACK_START_FAILURE_AUDIO,
        cause ? nullptr : "capture_route_failed", 3);
    assert(route->owner.acquisitions == 1);
    if (test.sessions) assert(test.sessions->leases_.entries().empty());
  }
  for (unsigned cause = 0; cause < 3; ++cause) {
    Test test;
    test.sessions->Request(Test::RequestFor(), test.Reply());
    if (cause == 1) test.sessions->fresh = false;
    if (cause == 2) test.sessions.reset();
    test.runner->Drain();
    test.Expect(cause ? Result::PERMISSION_DENIED : Result::OK);
    if (cause) assert(!CaptureRouteTicket::live);
    else assert(CaptureRouteTicket::live == 1);
  }
}
}  // namespace pen

int main() {
  pen::AudioCompletionFailures();
  pen::RequestFailures();
  pen::AsyncRouteCompletion();
  std::cout << "Production Request/AudioReady/Retire failure paths: PASS\n";
}
