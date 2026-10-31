// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_CAPTURE_PERMISSIONS_H_
#define PEN_BROWSER_CAPTURE_PERMISSIONS_H_

#include "base/functional/callback.h"
#include "base/memory/weak_ptr.h"
#include "content/public/browser/permission_controller_delegate.h"
#include "content/public/browser/weak_document_ptr.h"

namespace pen {
// Grants belong to a document, never just an origin or a shared Profile. The
// getUserMedia pre-enumeration and stream-stop gates must also pass before the
// runtime may remove pen-deny-local-capture.
class CapturePermissions final : public content::PermissionControllerDelegate {
 public:
  using Prompt = base::RepeatingCallback<void(content::RenderFrameHost*, bool,
      bool, base::OnceCallback<void(bool)>)>;
  CapturePermissions();
  ~CapturePermissions() override;
  void SetPrompt(Prompt);
  void SetPolicy(base::RepeatingCallback<bool(bool)>, base::RepeatingCallback<void(content::RenderFrameHost*)>, unsigned);
  void RevokeAll();
  void RevokeDocument(content::RenderFrameHost*);
  void RefreshStatus();
  bool Allows(content::RenderFrameHost*, unsigned);
  void RequestPermissionsFromCurrentDocument(content::RenderFrameHost*,
      const content::PermissionRequestDescription&,
      base::OnceCallback<void(const std::vector<content::PermissionResult>&)>) override;
  blink::mojom::PermissionStatus GetPermissionStatus(const blink::mojom::PermissionDescriptorPtr&,
      const GURL&, const GURL&) override;
  content::PermissionResult GetPermissionResultForOriginWithoutContext(
      const blink::mojom::PermissionDescriptorPtr&, const url::Origin&,
      const url::Origin&) override;
  content::PermissionResult GetPermissionResultForCurrentDocument(
      const blink::mojom::PermissionDescriptorPtr&, content::RenderFrameHost*, bool) override;
  content::PermissionResult GetPermissionResultForWorker(
      const blink::mojom::PermissionDescriptorPtr&, content::RenderProcessHost*, const GURL&) override;
  content::PermissionResult GetPermissionResultForEmbeddedRequester(
      const blink::mojom::PermissionDescriptorPtr&, content::RenderFrameHost*, const url::Origin&) override;
  void ResetPermission(blink::PermissionType, const GURL&, const GURL&) override;
  void OnPermissionStatusChangeSubscriptionAdded(content::PermissionController::SubscriptionId) override;

 private:
  content::PermissionResult SubscriptionResult(const content::PermissionResultSubscription&);
  void ScheduleNotifications();
  void NotifySubscriptions();
  void Complete(content::WeakDocumentPtr, uint64_t epoch, unsigned mask,
      size_t count,
      base::OnceCallback<void(const std::vector<content::PermissionResult>&)>, bool);
  Prompt prompt_;
  base::RepeatingCallback<bool(bool)> admission_;
  base::RepeatingCallback<void(content::RenderFrameHost*)> revoked_;
  unsigned allowed_mask_ = 3;
  uint64_t epoch_ = 1;
  bool notifications_pending_ = false;
  base::WeakPtrFactory<CapturePermissions> weak_factory_{this};
};
}  // namespace pen
#endif
