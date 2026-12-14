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
#include "pen_browser/pen_capture_sessions.h"
#include "pen_browser/pen_capture_permissions.h"
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/logging.h"
#include "base/task/thread_pool.h"
#include "base/strings/string_number_conversions.h"
#include "pen_browser/pen-capture-route.h"
#include "content/public/browser/media_capture_devices.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/web_contents.h"
#include "third_party/blink/public/mojom/mediastream/media_stream.mojom.h"
#include "ui/events/event.h"
#include <algorithm>

namespace pen {
struct CaptureRouteState {
  CaptureRouteState(const base::FilePath& directory, const std::string& session,
      unsigned generation, const std::string& device, scoped_refptr<base::SequencedTaskRunner> runner)
      : owner(directory.value(), session, generation, device), directory(directory.value()),
        session(session), runner(std::move(runner)) {}
  CaptureRouteOwner<> owner;
  std::string directory, session;
  scoped_refptr<base::SequencedTaskRunner> runner;
};
struct CaptureRouteTicket {
  explicit CaptureRouteTicket(std::shared_ptr<CaptureRouteState> state) : state(std::move(state)) {}
  ~CaptureRouteTicket() {
    state->runner->PostTask(FROM_HERE, base::BindOnce([](std::shared_ptr<CaptureRouteState> state) {
      state->owner.Release();
    }, state));
  }
  std::shared_ptr<CaptureRouteState> state;
};
namespace {
using Type = blink::mojom::MediaStreamType;
using Result = blink::mojom::MediaStreamRequestResult;
void SampleHost(scoped_refptr<base::SequencedTaskRunner> runner,
    std::shared_ptr<CaptureHostCache> cache, base::FilePath directory, std::string session) {
  if (!cache->Active()) return;
  cache->Sample([&] {
    return ReadCaptureHost(directory.value().c_str(), session);
  });
  if (cache->Active()) runner->PostDelayedTask(FROM_HERE, base::BindOnce(
      &SampleHost, runner, cache, std::move(directory), std::move(session)), base::Milliseconds(100));
}
const blink::MediaStreamDevice* Select(const blink::MediaStreamDevices& devices,
    const std::vector<std::string>& requested) {
  for (const auto& id : requested)
    for (const auto& device : devices) if (device.id == id) return &device;
  return requested.empty() && !devices.empty() ? &devices.front() : nullptr;
}
class StreamOwner final : public content::MediaStreamUI {
 public:
  StreamOwner(base::WeakPtr<CaptureSessions>, uint64_t);
  ~StreamOwner() override;
  gfx::NativeViewId OnStarted(base::RepeatingClosure, SourceCallback, const std::string&,
      std::vector<content::DesktopMediaID>, StateChangeCallback) override;
  void OnDeviceStoppedForSourceChange(const std::string&, const content::DesktopMediaID&,
      const content::DesktopMediaID&, bool) override;
  void OnDeviceStopped(const std::string&, const content::DesktopMediaID&) override;
 private:
  base::WeakPtr<CaptureSessions> owner_;
  uint64_t id_;
};
StreamOwner::StreamOwner(base::WeakPtr<CaptureSessions> owner, uint64_t id) : owner_(owner), id_(id) {}
StreamOwner::~StreamOwner() { if (owner_) owner_->Retire(id_); }
gfx::NativeViewId StreamOwner::OnStarted(base::RepeatingClosure stop, SourceCallback,
    const std::string&, std::vector<content::DesktopMediaID>, StateChangeCallback) {
  if (owner_) owner_->Started(id_, std::move(stop)); else stop.Run();
  return 0;
}
void StreamOwner::OnDeviceStoppedForSourceChange(const std::string&, const content::DesktopMediaID&,
    const content::DesktopMediaID&, bool) {}
// These callbacks are desktop-only upstream. Physical closure is identified
// by MediaObserver; the UI owner lives until the request's last device closes.
void StreamOwner::OnDeviceStopped(const std::string&, const content::DesktopMediaID&) {}
}

CaptureSessions::CaptureSessions(CapturePermissions* permissions,
    base::RepeatingCallback<void(unsigned, bool)> changed, base::RepeatingClosure lost)
    : permissions_(permissions), changed_(std::move(changed)), lost_(std::move(lost)) {
  const auto* command = base::CommandLine::ForCurrentProcess();
  audio_ = command->HasSwitch("pen-capture-audio");
  camera_ = command->GetSwitchValueASCII("pen-camera-current-format");
  enabled_ = audio_ || !camera_.empty() || command->HasSwitch("pen-capture-consent-probe");
  if (!enabled_) return;
  workdir_ = command->GetSwitchValuePath("pen-workdir");
  session_ = command->GetSwitchValueASCII("pen-session");
  io_ = base::ThreadPool::CreateSequencedTaskRunner({base::MayBlock(), base::TaskPriority::USER_VISIBLE});
  // Host evidence has its own bounded sequence. A route ioctl or UI reply
  // cannot hold an otherwise fresh observation behind the audio queue.
  auto host_io = base::ThreadPool::CreateSequencedTaskRunner({base::MayBlock(), base::TaskPriority::USER_VISIBLE});
  host_ = std::make_shared<CaptureHostCache>();
  host_io->PostTask(FROM_HERE, base::BindOnce(&SampleHost, host_io, host_, workdir_, session_));
  if (audio_) {
    unsigned generation = 0;
    base::StringToUint(command->GetSwitchValueASCII("pen-control-generation"), &generation);
    route_ = std::make_shared<CaptureRouteState>(workdir_, session_, generation,
        command->GetSwitchValueASCII("alsa-input-device"), io_);
  }
  timer_.Start(FROM_HERE, base::Milliseconds(100), this, &CaptureSessions::Tick);
}
CaptureSessions::~CaptureSessions() { if (host_) host_->Cancel(); Revoke(nullptr); }
void CaptureSessions::SetContents(content::WebContents* contents) {
  auto weak = weak_factory_.GetWeakPtr();
  Revoke(nullptr);
  if (!weak) return;
  if (contents != web_contents()) requests_.Clear();
  Observe(contents);
  if (enabled_) Tick();
}
bool CaptureSessions::Fresh() const {
  return host_ && Fresh(host_->Load());
}
bool CaptureSessions::Fresh(const CaptureHostSample& sample) const {
  return enabled_ && web_contents() && web_contents()->GetVisibility() == content::Visibility::VISIBLE &&
      CaptureHostFresh(sample.state, CaptureNowUs());
}
bool CaptureSessions::InvalidateHost(const CaptureHostSample& sample, bool fresh) {
  const bool changed = host_revocation_ != sample.revocations;
  host_revocation_ = sample.revocations;
  if ((changed || !fresh) && (was_allowed_ || !leases_.entries().empty())) {
    const auto now = CaptureNowUs();
    LOG(WARNING) << "Pen capture authority unavailable sequence=" << sample.sequence
        << " revocations=" << sample.revocations
        << " allowed=" << sample.state.allowed
        << " observed_age_us=" << (sample.state.observed_us && now >= sample.state.observed_us ? now - sample.state.observed_us : 0)
        << " sample_age_us=" << (sample.completed_us && now >= sample.completed_us ? now - sample.completed_us : 0)
        << " io_us=" << (sample.completed_us >= sample.started_us ? sample.completed_us - sample.started_us : 0);
    was_allowed_ = false;
    lost_.Run();
    return true;  // Callback may have deleted the owner; do not access it again.
  }
  return false;
}
bool CaptureSessions::Admit(bool consume) {
  const auto sample = host_ ? host_->Load() : CaptureHostSample{};
  const bool fresh = Fresh(sample);
  // A blocked sample followed by CLEAR must not resurrect the old grant while
  // its UI callback was delayed. Preserve that transition, not just the latest value.
  if (InvalidateHost(sample, fresh) || !fresh) return false;
  const bool restored = !was_allowed_;
  was_allowed_ = true;
  if (restored) permissions_->RefreshStatus();
  return !consume || activation_.Consume(CaptureNowUs());
}
void CaptureSessions::Tick() {
  auto weak = weak_factory_.GetWeakPtr();
  const auto sample = host_ ? host_->Load() : CaptureHostSample{};
  const bool fresh = Fresh(sample);
  const bool invalidated = InvalidateHost(sample, fresh);
  if (!weak) return;
  if (fresh && !invalidated && !was_allowed_) {
    was_allowed_ = true;
    permissions_->RefreshStatus();
  }
  if (!route_ || route_poll_pending_) return;
  route_poll_pending_ = true;
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(
      [](std::shared_ptr<CaptureRouteState> route) { return route->owner.Poll(); }, route_),
      base::BindOnce([](base::WeakPtr<CaptureSessions> owner, bool) {
        if (owner) owner->route_poll_pending_ = false;
      }, weak));
}
void CaptureSessions::Changed() {
  unsigned mask = 0;
  bool started = false;
  for (const auto& [id, entry] : leases_.entries()) {
    mask |= entry.context.mask;
    started |= entry.started;
  }
  changed_.Run(mask, started);
}
bool CaptureSessions::HasLease(content::RenderFrameHost* frame, unsigned mask, bool started_only) const {
  if (!frame || !mask || (mask & ~3u)) return false;
  unsigned leased = 0;
  for (const auto& [id, entry] : leases_.entries()) {
    if (entry.context.document.AsRenderFrameHostIfValid() == frame &&
        (!started_only || entry.started)) leased |= entry.context.mask;
  }
  return (leased & mask) == mask;
}
void CaptureSessions::Revoke(content::RenderFrameHost* ancestor) {
  activation_.Clear();
  contact_ = -1;
  mouse_pressed_ = false;
  auto before = leases_.entries().size();
  auto stops = leases_.Cancel([ancestor](const Context& context) {
    auto* frame = context.document.AsRenderFrameHostIfValid();
    if (!ancestor || !frame) return true;
    for (auto* node = frame; node; node = node->GetParent()) if (node == ancestor) return true;
    return false;
  });
  if (before != leases_.entries().size()) LOG(INFO) << "Pen capture revoked removed="
      << (before - leases_.entries().size()) << " stops=" << stops.size();
  Changed();
  // Detached before callbacks: the first stop may delete another MediaStreamUI
  // or the whole window. Late OnStarted receives its own immediate stop.
  for (auto& stop : stops) stop.Run();
}
void CaptureSessions::Retire(uint64_t id) { if (leases_.Retire(id)) Changed(); }
void CaptureSessions::DeviceClosed(const CaptureRequestKey& request, unsigned closed, const url::Origin& origin) {
  uint64_t id = 0;
  for (const auto& [candidate, entry] : leases_.entries()) {
    if (entry.context.request == request) { id = candidate; break; }
  }
  auto* entry = leases_.Find(id);
  auto* frame = entry ? entry->context.document.AsRenderFrameHostIfValid() : nullptr;
  if (!frame || frame->GetLastCommittedOrigin() != origin ||
      content::WebContents::FromRenderFrameHost(frame) != web_contents() ||
      !CaptureDropDevice(entry->context.mask, closed)) return;
  const unsigned remaining = entry->context.mask;
  if (closed == 1) entry->context.route.reset();
  LOG(INFO) << "Pen capture device closed id=" << id << " mask=" << closed << " remaining=" << remaining;
  if (!remaining) leases_.Retire(id);
  Changed();
}
void CaptureSessions::Started(uint64_t id, base::RepeatingClosure stop) {
  auto weak = weak_factory_.GetWeakPtr();
  const auto* entry = leases_.Find(id);
  auto* frame = entry ? entry->context.document.AsRenderFrameHostIfValid() : nullptr;
  const bool allowed = entry && Fresh() && permissions_->Allows(frame, entry->context.mask);
  if (!weak) { stop.Run(); return; }
  if (!allowed || !leases_.Start(id, stop)) {
    leases_.Retire(id);
    Changed();
    stop.Run();
    return;
  }
  LOG(INFO) << "Pen capture started id=" << id << " mask=" << entry->context.mask;
  Changed();
}
bool CaptureSessions::Check(content::RenderFrameHost* frame, const url::Origin& origin, Type type) {
  const unsigned mask = audio_ && type == Type::DEVICE_AUDIO_CAPTURE ? 1 :
      !camera_.empty() && type == Type::DEVICE_VIDEO_CAPTURE ? 2 : 0;
  return mask && Fresh() && frame && frame->GetLastCommittedOrigin() == origin &&
      permissions_->Allows(frame, mask);
}
void CaptureSessions::Request(const content::MediaStreamRequest& request, content::MediaResponseCallback callback) {
  auto weak = weak_factory_.GetWeakPtr();
  auto* frame = content::RenderFrameHost::FromID(request.render_process_id, request.render_frame_id);
  const bool audio = request.audio_type == Type::DEVICE_AUDIO_CAPTURE;
  const bool video = request.video_type == Type::DEVICE_VIDEO_CAPTURE;
  const unsigned mask = (audio ? 1 : 0) | (video ? 2 : 0);
  const bool eligible = request.request_type == blink::MEDIA_GENERATE_STREAM && mask &&
      !request.request_pan_tilt_zoom_permission &&
      (request.audio_type == Type::NO_SERVICE || (audio && audio_)) &&
      (request.video_type == Type::NO_SERVICE || (video && !camera_.empty())) &&
      frame && frame->GetLastCommittedOrigin() == request.url_origin &&
      content::WebContents::FromRenderFrameHost(frame) == web_contents() && Fresh() &&
      permissions_->Allows(frame, mask);
  if (!weak || !eligible) {
    LOG(INFO) << "Pen capture access denied mask=" << mask;
    std::move(callback).Run(blink::mojom::StreamDevicesSet(), Result::PERMISSION_DENIED, nullptr);
    return;
  }
  auto stream = blink::mojom::StreamDevices::New();
  auto* devices = content::MediaCaptureDevices::GetInstance();
  if (audio) {
    const auto* selected = Select(devices->GetAudioCaptureDevices(), request.requested_audio_device_ids);
    if (selected) stream->audio_device = *selected;
  }
  if (video) {
    const auto& cameras = devices->GetVideoCaptureDevices();
    const auto selected = std::find_if(cameras.begin(), cameras.end(), [&](const auto& device) {
      return device.id == camera_ && (request.requested_video_device_ids.empty() ||
          std::find(request.requested_video_device_ids.begin(), request.requested_video_device_ids.end(),
              device.id) != request.requested_video_device_ids.end());
    });
    if (selected != cameras.end()) stream->video_device = *selected;
  }
  if ((audio && !stream->audio_device) || (video && !stream->video_device)) {
    permissions_->ReportFailure(frame, mask, "capture_no_hardware");
    std::move(callback).Run(blink::mojom::StreamDevicesSet(), Result::NO_HARDWARE, nullptr);
    return;
  }
  const CaptureRequestKey key{request.render_process_id, request.render_frame_id, request.page_request_id};
  const bool camera_busy = video && std::any_of(leases_.entries().begin(), leases_.entries().end(),
      [](const auto& entry) { return entry.second.context.mask & 2; });
  const auto id = !camera_busy && requests_.Accept(key) ?
      leases_.Reserve(Context{frame->GetWeakDocumentPtr(), mask, key, {}}) : 0;
  if (!id) {
    permissions_->ReportFailure(frame, mask, "capture_device_busy");
    std::move(callback).Run(blink::mojom::StreamDevicesSet(), Result::DEVICE_IN_USE, nullptr);
    return;
  }
  auto set = blink::mojom::StreamDevicesSet::New();
  set->stream_devices.push_back(std::move(stream));
  if (!audio) {
    auto ui = std::make_unique<StreamOwner>(weak, id);
    Changed();
    if (!weak) std::move(callback).Run(blink::mojom::StreamDevicesSet(), Result::PERMISSION_DENIED, nullptr);
    else {
      LOG(INFO) << "Pen capture camera access result=0 fixed_format=1";
      std::move(callback).Run(*set, Result::OK, std::move(ui));
    }
    return;
  }
  // Select both devices atomically; acquire audio routing off the UI thread
  // only after consent and revalidate the whole request before returning OK.
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(
      [](std::shared_ptr<CaptureRouteState> route) -> std::unique_ptr<CaptureRouteTicket> {
        if (!route->owner.Acquire([&] {
              return ReadCaptureHost(route->directory.c_str(), route->session).allowed;
            })) return nullptr;
        return std::make_unique<CaptureRouteTicket>(std::move(route));
      }, route_), base::BindOnce(
      [](base::WeakPtr<CaptureSessions> owner, uint64_t id, blink::mojom::StreamDevicesSetPtr set,
          content::MediaResponseCallback callback, std::unique_ptr<CaptureRouteTicket> route) {
        if (owner) owner->AudioReady(id, std::move(set), std::move(callback), std::move(route));
        else std::move(callback).Run(blink::mojom::StreamDevicesSet(), Result::PERMISSION_DENIED, nullptr);
      }, weak, id, std::move(set), std::move(callback)));
  Changed();
}
void CaptureSessions::AudioReady(uint64_t id, blink::mojom::StreamDevicesSetPtr set,
    content::MediaResponseCallback callback, std::unique_ptr<CaptureRouteTicket> route) {
  auto weak = weak_factory_.GetWeakPtr();
  auto* entry = leases_.Find(id);
  auto* frame = entry ? entry->context.document.AsRenderFrameHostIfValid() : nullptr;
  unsigned selected = 0;
  if (set && set->stream_devices.size() == 1) {
    const auto& devices = set->stream_devices.front();
    selected = (devices->audio_device ? 1 : 0) | (devices->video_device ? 2 : 0);
  }
  const bool valid = entry && selected && entry->context.mask == selected && Fresh() &&
      permissions_->Allows(frame, selected);
  if (!weak) {
    std::move(callback).Run(blink::mojom::StreamDevicesSet(), Result::PERMISSION_DENIED, nullptr);
    return;
  }
  // Authority loss takes precedence even when route acquisition also failed.
  if (!valid) {
    Retire(id);
    LOG(WARNING) << "Pen capture route denied id=" << id << " authority=0";
    std::move(callback).Run(blink::mojom::StreamDevicesSet(), Result::PERMISSION_DENIED, nullptr);
    return;
  }
  if (!route) {
    permissions_->ReportFailure(frame, selected, "capture_route_failed");
    Retire(id);
    LOG(WARNING) << "Pen capture route unavailable id=" << id << " authority=1";
    std::move(callback).Run(blink::mojom::StreamDevicesSet(), Result::TRACK_START_FAILURE_AUDIO, nullptr);
    return;
  }
  entry->context.route = std::shared_ptr<CaptureRouteTicket>(std::move(route));
  LOG(INFO) << "Pen capture route acquired id=" << id << " mask=" << entry->context.mask;
  auto ui = std::make_unique<StreamOwner>(weak_factory_.GetWeakPtr(), id);
  std::move(callback).Run(*set, Result::OK, std::move(ui));
}
void CaptureSessions::OnVisibilityChanged(content::Visibility visibility) {
  if (visibility != content::Visibility::VISIBLE) lost_.Run();
}
void CaptureSessions::RenderFrameDeleted(content::RenderFrameHost* frame) {
  const auto id = frame->GetGlobalId();
  requests_.ForgetFrame(id.child_id.GetUnsafeValue(), id.frame_routing_id);
  Revoke(frame);
}
void CaptureSessions::Touch(ui::TouchEvent* event, bool webpage, size_t contacts) {
  if (event->flags() & ui::EF_IS_SYNTHESIZED) return;
  auto now = CaptureNowUs();
  if (event->type() == ui::EventType::kTouchPressed) {
    contact_ = webpage && contacts == 1 ? event->pointer_details().id : -1;
    origin_ = event->root_location(); down_ = now;
  } else if (event->type() == ui::EventType::kTouchMoved) {
    if ((event->root_location() - origin_).LengthSquared() > 144) contact_ = -1;
  } else if (event->type() == ui::EventType::kTouchReleased) {
    if (contact_ == event->pointer_details().id && webpage && !contacts && now >= down_ && now - down_ <= 500000)
      activation_.Mark(now);
    contact_ = -1;
  } else if (event->type() == ui::EventType::kTouchCancelled) contact_ = -1;
}
void CaptureSessions::Mouse(ui::MouseEvent* event, bool webpage) {
  if (event->flags() & ui::EF_IS_SYNTHESIZED) return;
  auto now = CaptureNowUs();
  if (event->type() == ui::EventType::kMousePressed) {
    mouse_pressed_ = webpage && event->IsOnlyLeftMouseButton();
    mouse_origin_ = event->root_location(); mouse_down_ = now;
  } else if (event->type() == ui::EventType::kMouseDragged) {
    if ((event->root_location() - mouse_origin_).LengthSquared() > 144) mouse_pressed_ = false;
  } else if (event->type() == ui::EventType::kMouseReleased) {
    if (mouse_pressed_ && webpage && now >= mouse_down_ && now - mouse_down_ <= 500000) activation_.Mark(now);
    mouse_pressed_ = false;
  }
}
}  // namespace pen
