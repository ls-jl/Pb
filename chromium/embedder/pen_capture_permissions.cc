// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
#include "third_party/blink/public/common/permissions/permission_utils.h"
#include "third_party/blink/public/mojom/permissions/permission.mojom.h"

namespace pen {
namespace {
using Status = blink::mojom::PermissionStatus;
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
void CapturePermissions::RevokeAll() {
  ++epoch_;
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
  frame->ForEachRenderFrameHost([](content::RenderFrameHost* child) {
    if (auto* grant = DocumentGrant::GetForCurrentDocument(child)) grant->lease = {};
  });
  ScheduleNotifications();
  if (revoked_) revoked_.Run(frame);
}
bool CapturePermissions::Allows(content::RenderFrameHost* frame, unsigned mask) {
  if (!mask || (mask & ~allowed_mask_) || !Eligible(frame) || (admission_ && !admission_.Run(false))) return false;
  auto* grant = DocumentGrant::GetForCurrentDocument(frame);
  return grant && grant->lease.Allows(mask, epoch_);
}
void CapturePermissions::RequestPermissionsFromCurrentDocument(
    content::RenderFrameHost* frame, const content::PermissionRequestDescription& request,
    base::OnceCallback<void(const std::vector<content::PermissionResult>&)> callback) {
  const size_t count = request.permissions.size();
  unsigned mask = 0;
  for (const auto& permission : request.permissions) {
    if (!Mask(permission)) {
      std::move(callback).Run(Results(count, Status::DENIED));
      return;
    }
    mask |= Mask(permission);
  }
  // Do not interpret a renderer-supplied request origin as authority to grant
  // access on behalf of a different document or worker.
  if (!mask || (mask & ~allowed_mask_) || !Eligible(frame) || !prompt_ || (admission_ && !admission_.Run(false)) ||
      (!request.requesting_origin.is_empty() &&
       url::Origin::Create(request.requesting_origin) != frame->GetLastCommittedOrigin())) {
    std::move(callback).Run(Results(count, Status::DENIED));
    return;
  }
  auto* grant = DocumentGrant::GetForCurrentDocument(frame);
  if (grant && grant->lease.Allows(mask, epoch_)) {
    std::move(callback).Run(Results(count, Status::GRANTED));
    return;
  }
  if (!request.user_gesture || (admission_ && !admission_.Run(true))) {
    std::move(callback).Run(Results(count, Status::DENIED));
    return;
  }
  prompt_.Run(frame, mask & 1, mask & 2, base::BindOnce(&CapturePermissions::Complete,
      weak_factory_.GetWeakPtr(), frame->GetWeakDocumentPtr(), epoch_, mask,
      count, std::move(callback)));
}
void CapturePermissions::Complete(content::WeakDocumentPtr document, uint64_t epoch,
    unsigned mask, size_t count,
    base::OnceCallback<void(const std::vector<content::PermissionResult>&)> callback,
    bool accepted) {
  auto* frame = document.AsRenderFrameHostIfValid();
  bool allowed = accepted && epoch == epoch_ && Eligible(frame) && !(mask & ~allowed_mask_) &&
      (!admission_ || admission_.Run(false));
  if (allowed) {
    auto* grant = DocumentGrant::GetOrCreateForCurrentDocument(frame);
    grant->lease.Grant(mask, epoch_);
    ScheduleNotifications();
  }
  LOG(INFO) << "Pen capture permission result granted=" << allowed << " mask=" << mask;
  std::move(callback).Run(Results(count, allowed ? Status::GRANTED : Status::DENIED));
}
blink::mojom::PermissionStatus CapturePermissions::GetPermissionStatus(
    const blink::mojom::PermissionDescriptorPtr& permission, const GURL& requesting,
    const GURL& embedding) {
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
  if (!Mask(permission) || (Mask(permission) & ~allowed_mask_) || !Eligible(frame) ||
      (admission_ && !admission_.Run(false))) return content::PermissionResult(Status::DENIED);
  auto* grant = DocumentGrant::GetForCurrentDocument(frame);
  return content::PermissionResult(grant && grant->lease.Allows(Mask(permission), epoch_) ? Status::GRANTED : Status::ASK);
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
  if (notifications_pending_ || !subscriptions() || subscriptions()->IsEmpty()) return;
  notifications_pending_ = true;
  base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,
      base::BindOnce(&CapturePermissions::NotifySubscriptions, weak_factory_.GetWeakPtr()));
}
void CapturePermissions::RefreshStatus() { ScheduleNotifications(); }
void CapturePermissions::NotifySubscriptions() {
  notifications_pending_ = false;
  if (!subscriptions()) return;
  std::vector<content::PermissionController::SubscriptionId> ids;
  for (content::PermissionController::SubscriptionsMap::iterator it(subscriptions()); !it.IsAtEnd(); it.Advance())
    ids.push_back(it.GetCurrentKey());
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
}
}  // namespace pen
