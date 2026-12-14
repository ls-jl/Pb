// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// CapturePermissions::RevokeDocument, CapturePermissions::PromptComplete
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_capture_permissions.h"

#include "pen_browser/pen_capture_grant.h"
#include "base/functional/bind.h"
#include "base/logging.h"
#include "base/task/single_thread_task_runner.h"
#include "content/public/browser/browser_context.h"
#include "content/public/browser/document_user_data.h"
#include "content/public/browser/permission_request_description.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/web_contents.h"
#include "services/network/public/cpp/is_potentially_trustworthy.h"
#include "services/network/public/mojom/permissions_policy/permissions_policy_feature.mojom.h"
#include "third_party/blink/public/common/permissions/permission_utils.h"
#include "third_party/blink/public/mojom/permissions/permission.mojom.h"
#include <algorithm>
#include <string_view>

namespace pen {
namespace {
using Status = blink::mojom::PermissionStatus;
bool SensorPermission(const blink::mojom::PermissionDescriptorPtr& permission) {
  return permission && permission->name==blink::mojom::PermissionName::SENSORS && !permission->extension;
}
unsigned Mask(const blink::mojom::PermissionDescriptorPtr& permission) {
  if (!permission) return 0;
  if (permission->extension &&
      !(permission->name == blink::mojom::PermissionName::VIDEO_CAPTURE &&
        permission->extension->is_camera_device() &&
        !permission->extension->get_camera_device()->panTiltZoom)) return 0;
  if (permission->name == blink::mojom::PermissionName::AUDIO_CAPTURE) return 1;
  if (permission->name == blink::mojom::PermissionName::VIDEO_CAPTURE) return 2;
  return 0;
}
bool Eligible(content::RenderFrameHost* frame) {
  if (!frame || !frame->IsActive() || !frame->IsRenderFrameLive()) return false;
  auto* contents = content::WebContents::FromRenderFrameHost(frame);
  return contents && contents->GetVisibility() == content::Visibility::VISIBLE &&
      !frame->GetLastCommittedOrigin().opaque() &&
      network::IsOriginPotentiallyTrustworthy(frame->GetLastCommittedOrigin()) &&
      network::IsOriginPotentiallyTrustworthy(
          contents->GetPrimaryMainFrame()->GetLastCommittedOrigin());
}
const char* DocumentRestriction(content::RenderFrameHost* frame, unsigned mask) {
  if (!frame || !frame->IsActive() || !frame->IsRenderFrameLive())
    return "capture_document_gone";
  auto* contents = content::WebContents::FromRenderFrameHost(frame);
  if (!contents || contents->GetVisibility() != content::Visibility::VISIBLE)
    return "capture_background";
  if (!Eligible(frame)) return "capture_insecure";
  using Feature = network::mojom::PermissionsPolicyFeature;
  if (((mask & 1) && !frame->IsFeatureEnabled(Feature::kMicrophone)) ||
      ((mask & 2) && !frame->IsFeatureEnabled(Feature::kCamera)))
    return "capture_frame_policy";
  return nullptr;
}
class DocumentGrant final : public content::DocumentUserData<DocumentGrant> {
 public:
  ~DocumentGrant() override = default;
  CaptureGrant lease;
 private:
  explicit DocumentGrant(content::RenderFrameHost* frame) : DocumentUserData(frame) {}
  friend content::DocumentUserData<DocumentGrant>;
  DOCUMENT_USER_DATA_KEY_DECL();
};
DOCUMENT_USER_DATA_KEY_IMPL(DocumentGrant);
std::vector<content::PermissionResult> Results(size_t count, Status status) {
  return std::vector<content::PermissionResult>(count, content::PermissionResult(status));
}
}  // namespace

CapturePermissions::CapturePermissions() = default;
CapturePermissions::~CapturePermissions() { RevokeAll(); }
void CapturePermissions::SetPrompt(Prompt prompt) {
  RevokeAll();
  prompt_ = std::move(prompt);
}
std::vector<CapturePermissions::Event> CapturePermissions::Events() const {
  std::vector<Event> events;
  for (const auto& event : events_) {
    auto* frame = event.document.AsRenderFrameHostIfValid();
    if (frame && frame->IsActive() && frame->IsRenderFrameLive()) events.push_back(event);
  }
  return events;
}
void CapturePermissions::SetUiChanged(base::RepeatingClosure changed) {
  ui_changed_ = std::move(changed);
}
void CapturePermissions::RevokeAll() {
  ++epoch_;
  last_document_ = {};
  last_reason_ = "capture_not_requested";
  events_.clear();
  ScheduleRequests();
  ScheduleNotifications();
  if (revoked_) revoked_.Run(nullptr);
}
void CapturePermissions::SetPolicy(base::RepeatingCallback<bool(bool)> admission,
    base::RepeatingCallback<void(content::RenderFrameHost*)> revoked, unsigned mask) {
  RevokeAll();
  admission_ = std::move(admission);
  revoked_ = std::move(revoked);
  allowed_mask_ = mask;
}
void CapturePermissions::RevokeDocument(content::RenderFrameHost* frame) {
  if (!frame) return;
  frame->ForEachRenderFrameHost([this](content::RenderFrameHost* child) {
    if (auto* grant = DocumentGrant::GetForCurrentDocument(child)) grant->lease = {};
    events_.erase(std::remove_if(events_.begin(), events_.end(), [child](const Event& event) {
      auto* owner = event.document.AsRenderFrameHostIfValid();
      return !owner || owner == child;
    }), events_.end());
    if (LastRequestFrame() == child) {
      last_document_ = {};
      last_reason_ = "capture_not_requested";
    }
  });
  ScheduleNotifications();
  if (revoked_) revoked_.Run(frame);
}
bool CapturePermissions::Allows(content::RenderFrameHost* frame, unsigned mask) {
  if (!mask || (mask & ~allowed_mask_) || DocumentRestriction(frame, mask) ||
      (admission_ && !admission_.Run(false))) return false;
  auto* grant = DocumentGrant::GetForCurrentDocument(frame);
  return grant && grant->lease.Allows(mask, epoch_);
}
const char* CapturePermissions::Reason(content::RenderFrameHost* frame, unsigned mask) {
  if (!mask || (mask & ~3u)) return "capture_unsupported";
  if (const char* reason = DocumentRestriction(frame, mask)) return reason;
  if (mask & ~allowed_mask_) return "capture_unavailable";
  if (admission_ && !admission_.Run(false)) return "capture_host_blocked";
  auto* grant = DocumentGrant::GetForCurrentDocument(frame);
  if (grant && grant->lease.Blocked(mask, epoch_)) return "capture_blocked_page";
  if (grant && grant->lease.Allows(mask, epoch_)) return "capture_allowed_page";
  return "capture_ask";
}
const char* CapturePermissions::PeekReason(content::RenderFrameHost* frame, unsigned mask) const {
  if (!mask || (mask & ~3u)) return "capture_unsupported";
  if (const char* reason = DocumentRestriction(frame, mask)) return reason;
  if (mask & ~allowed_mask_) return "capture_unavailable";
  auto* grant = DocumentGrant::GetForCurrentDocument(frame);
  if (grant && grant->lease.Blocked(mask, epoch_)) return "capture_blocked_page";
  if (grant && grant->lease.Allows(mask, epoch_)) return "capture_allowed_page";
  return "capture_ask";
}
content::RenderFrameHost* CapturePermissions::LastRequestFrame() const {
  return last_document_.AsRenderFrameHostIfValid();
}
void CapturePermissions::Record(content::RenderFrameHost* frame, unsigned mask, const char* reason) {
  last_document_ = frame ? frame->GetWeakDocumentPtr() : content::WeakDocumentPtr();
  last_reason_ = reason;
  // Keep the latest decision per document/device, never renderer input or URLs.
  // Reinsert updates at the end so the bounded history evicts the oldest state.
  for (unsigned bit : {0u, 1u, 2u}) {
    if (mask ? !(mask & bit) : bit != 0) continue;
    events_.erase(std::remove_if(events_.begin(), events_.end(), [frame, bit](const Event& event) {
      auto* owner = event.document.AsRenderFrameHostIfValid();
      return !owner || (owner == frame && event.mask == bit);
    }), events_.end());
    if (frame) events_.push_back({last_document_, bit, reason});
    if (events_.size() > 32) events_.erase(events_.begin());
  }
  ScheduleNotifications();
  LOG(INFO) << "Pen capture decision mask=" << mask << " reason=" << reason;
}
void CapturePermissions::SetDocumentBlocked(content::RenderFrameHost* frame, unsigned mask, bool blocked) {
  if (!frame || !mask || (mask & ~3u)) return;
  auto* grant = DocumentGrant::GetOrCreateForCurrentDocument(frame);
  const bool revoking = ((mask & 1) && grant->lease.Allows(1, epoch_)) ||
      ((mask & 2) && grant->lease.Allows(2, epoch_));
  if (blocked) grant->lease.Block(mask, epoch_);
  else grant->lease.Reset(mask, epoch_);
  Record(frame, mask, blocked ? "capture_blocked_page" : "capture_ask");
  ScheduleNotifications();
  if (revoking && revoked_) revoked_.Run(frame);
}
void CapturePermissions::RequestPermissionsFromCurrentDocument(
    content::RenderFrameHost* frame, const content::PermissionRequestDescription& request,
    base::OnceCallback<void(const std::vector<content::PermissionResult>&)> callback) {
  const size_t count = request.permissions.size();
  if(count && std::ranges::all_of(request.permissions,SensorPermission)) {
    const bool origin_matches=frame && (request.requesting_origin.is_empty() ||
        url::Origin::Create(request.requesting_origin)==frame->GetLastCommittedOrigin());
    std::move(callback).Run(Results(count,origin_matches && Eligible(frame)?Status::GRANTED:Status::DENIED));
    return;
  }
  unsigned mask = 0;
  for (const auto& permission : request.permissions) {
    if (!Mask(permission)) {
      Record(frame, mask, "capture_unsupported");
      std::move(callback).Run(Results(count, Status::DENIED));
      return;
    }
    mask |= Mask(permission);
  }
  // Do not interpret a renderer-supplied request origin as authority to grant
  // access on behalf of a different document or worker.
  if (!frame || (!request.requesting_origin.is_empty() &&
       url::Origin::Create(request.requesting_origin) != frame->GetLastCommittedOrigin())) {
    Record(frame, mask, "capture_origin_mismatch");
    std::move(callback).Run(Results(count, Status::DENIED));
    return;
  }
  if (requests_.size() >= 32) {
    Record(frame, mask, "capture_queue_full");
    std::move(callback).Run(Results(count, Status::DENIED));
    return;
  }
  // getUserMedia does not require transient activation. The visible native
  // consent action, not a second expiring click token, authorizes capture.
  requests_.push_back({frame->GetWeakDocumentPtr(), epoch_, mask, count, std::move(callback)});
  ScheduleRequests();
}
void CapturePermissions::ScheduleRequests() {
  if (request_task_pending_ || prompt_active_ || requests_.empty()) return;
  request_task_pending_ = true;
  base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,
      base::BindOnce(&CapturePermissions::ProcessRequests, weak_factory_.GetWeakPtr()));
}
void CapturePermissions::ProcessRequests() {
  request_task_pending_ = false;
  if (prompt_active_ || requests_.empty()) return;
  auto request = std::move(requests_.front());
  requests_.pop_front();
  auto* frame = request.document.AsRenderFrameHostIfValid();
  const char* reason = request.epoch != epoch_ ? "capture_document_gone" : Reason(frame, request.mask);
  const bool granted = std::string_view(reason) == "capture_allowed_page";
  const bool ask = std::string_view(reason) == "capture_ask";
  if (!ask || !prompt_) {
    Record(frame, request.mask, ask ? "capture_prompt_unavailable" : reason);
    ScheduleRequests();
    std::move(request.callback).Run(Results(request.count, granted ? Status::GRANTED : Status::DENIED));
    return;
  }
  Record(frame, request.mask, "capture_waiting");
  prompt_active_ = true;
  const auto serial = ++prompt_serial_;
  prompt_.Run(frame, request.mask & 1, request.mask & 2,
      base::BindOnce(&CapturePermissions::PromptComplete, weak_factory_.GetWeakPtr(), serial,
          std::move(request.document), request.epoch, request.mask, request.count, std::move(request.callback)));
}
void CapturePermissions::PromptComplete(uint64_t serial, content::WeakDocumentPtr document,
    uint64_t epoch, unsigned mask, size_t count, ResultCallback callback, bool accepted) {
  if (serial != prompt_serial_) {
    std::move(callback).Run(Results(count, Status::DENIED));
    return;
  }
  prompt_active_ = false;
  ScheduleRequests();
  Complete(std::move(document), epoch, mask, count, std::move(callback), accepted);
}
void CapturePermissions::Complete(content::WeakDocumentPtr document, uint64_t epoch,
    unsigned mask, size_t count,
    base::OnceCallback<void(const std::vector<content::PermissionResult>&)> callback,
    bool accepted) {
  auto* frame = document.AsRenderFrameHostIfValid();
  const char* reason = epoch != epoch_ ? "capture_document_gone" : Reason(frame, mask);
  const bool eligible = std::string_view(reason) == "capture_ask" ||
      std::string_view(reason) == "capture_allowed_page";
  bool allowed = accepted && eligible;
  if (allowed) {
    auto* grant = DocumentGrant::GetOrCreateForCurrentDocument(frame);
    grant->lease.Grant(mask, epoch_);
    ScheduleNotifications();
  }
  const bool unavailable = !accepted && eligible && LastRequestFrame() == frame &&
      std::string_view(last_reason_) == "capture_prompt_unavailable";
  Record(frame, mask, allowed ? "capture_allowed_page" : unavailable ? "capture_prompt_unavailable" :
      eligible ? "capture_dismissed" : reason);
  LOG(INFO) << "Pen capture permission result granted=" << allowed << " mask=" << mask;
  std::move(callback).Run(Results(count, allowed ? Status::GRANTED : Status::DENIED));
}
blink::mojom::PermissionStatus CapturePermissions::GetPermissionStatus(
    const blink::mojom::PermissionDescriptorPtr& permission, const GURL& requesting,
    const GURL& embedding) {
  if(SensorPermission(permission))return network::IsUrlPotentiallyTrustworthy(requesting) &&
      network::IsUrlPotentiallyTrustworthy(embedding)?Status::GRANTED:Status::DENIED;
  return Mask(permission) && !(Mask(permission) & ~allowed_mask_) && network::IsUrlPotentiallyTrustworthy(requesting) &&
      network::IsUrlPotentiallyTrustworthy(embedding) ? Status::ASK : Status::DENIED;
}
content::PermissionResult CapturePermissions::GetPermissionResultForOriginWithoutContext(
    const blink::mojom::PermissionDescriptorPtr& permission, const url::Origin& requesting,
    const url::Origin& embedding) {
  return content::PermissionResult(GetPermissionStatus(permission, requesting.GetURL(), embedding.GetURL()));
}
content::PermissionResult CapturePermissions::GetPermissionResultForCurrentDocument(
    const blink::mojom::PermissionDescriptorPtr& permission, content::RenderFrameHost* frame, bool) {
  if(SensorPermission(permission))return content::PermissionResult(Eligible(frame)?Status::GRANTED:Status::DENIED);
  const std::string_view reason = Reason(frame, Mask(permission));
  return content::PermissionResult(reason == "capture_allowed_page" ? Status::GRANTED :
      reason == "capture_ask" ? Status::ASK : Status::DENIED);
}
content::PermissionResult CapturePermissions::GetPermissionResultForWorker(
    const blink::mojom::PermissionDescriptorPtr&, content::RenderProcessHost*, const GURL&) {
  return content::PermissionResult(Status::DENIED);
}
content::PermissionResult CapturePermissions::GetPermissionResultForEmbeddedRequester(
    const blink::mojom::PermissionDescriptorPtr&, content::RenderFrameHost*, const url::Origin&) {
  return content::PermissionResult(Status::DENIED);
}
void CapturePermissions::ResetPermission(blink::PermissionType, const GURL&, const GURL&) {
  // No persistent origin permission store yet; revocation is conservative and
  // invalidates pending grants as well as the current document grants.
  RevokeAll();
}
content::PermissionResult CapturePermissions::SubscriptionResult(
    const content::PermissionResultSubscription& subscription) {
  auto* frame = content::RenderFrameHost::FromID(subscription.render_process_id, subscription.render_frame_id);
  if (!frame || url::Origin::Create(subscription.requesting_origin) != frame->GetLastCommittedOrigin())
    return content::PermissionResult(Status::DENIED);
  auto* controller = frame->GetBrowserContext()->GetPermissionController();
  // Use Content's policy/lifecycle/device checks, not just our document grant.
  if (subscription.should_include_device_status)
    return content::PermissionResult(controller->GetCombinedPermissionAndDeviceStatus(subscription.permission_descriptor, frame));
  return controller->GetPermissionResultForCurrentDocument(subscription.permission_descriptor, frame);
}
void CapturePermissions::OnPermissionStatusChangeSubscriptionAdded(
    content::PermissionController::SubscriptionId id) {
  auto* subscription = subscriptions() ? subscriptions()->Lookup(id) : nullptr;
  if (!subscription) return;
  auto self = weak_factory_.GetWeakPtr();
  auto result = SubscriptionResult(*subscription);
  if (self && (subscription = subscriptions()->Lookup(id))) subscription->permission_result = std::move(result);
}
void CapturePermissions::ScheduleNotifications() {
  if (notifications_pending_ ||
      (!ui_changed_ && (!subscriptions() || subscriptions()->IsEmpty()))) return;
  notifications_pending_ = true;
  base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,
      base::BindOnce(&CapturePermissions::NotifySubscriptions, weak_factory_.GetWeakPtr()));
}
void CapturePermissions::RefreshStatus() { ScheduleNotifications(); }
void CapturePermissions::NotifySubscriptions() {
  notifications_pending_ = false;
  std::vector<content::PermissionController::SubscriptionId> ids;
  if (subscriptions()) {
    for (content::PermissionController::SubscriptionsMap::iterator it(subscriptions()); !it.IsAtEnd(); it.Advance())
      ids.push_back(it.GetCurrentKey());
  }
  auto self = weak_factory_.GetWeakPtr();
  for (auto id : ids) {
    auto* subscription = subscriptions()->Lookup(id);
    if (!subscription) continue;
    auto result = SubscriptionResult(*subscription);
    if (!self) return;
    subscription = subscriptions()->Lookup(id);
    if (!subscription || (subscription->permission_result && *subscription->permission_result == result)) continue;
    subscription->permission_result = result;
    // A listener can unsubscribe peers, revoke again or destroy the context.
    // Keep no iterator/pointer into the subscription map across its callback.
    auto callback = subscription->callback;
    callback.Run(result, /*ignore_status_override=*/false);
    if (!self) return;
  }
  // Copy the closure: it may replace itself, reenter, or destroy this context.
  auto callback = ui_changed_;
  if (callback) callback.Run();
}
}  // namespace pen
