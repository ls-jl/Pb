// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_browser/pen_badging.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/service_worker_version_base_info.h"
#include "mojo/public/cpp/bindings/lib/report_bad_message.h"

namespace pen {
void BindFrameBadgeService(content::RenderFrameHost* frame,
    mojo::PendingReceiver<blink::mojom::BadgeService> receiver) {
  if (frame->IsNestedWithinFencedFrame()) {
    mojo::ReportBadMessage("The Badging API is not allowed in a fenced frame");
    return;
  }
  // Match Chrome's BadgeManager binding when no manager exists. Pb has no
  // installed-web-app badge target; declining this known interface must not
  // be treated as an unknown-interface protocol violation by the broker.
  receiver.reset();
}

void BindWorkerBadgeService(const content::ServiceWorkerVersionBaseInfo& info,
    mojo::PendingReceiver<blink::mojom::BadgeService> receiver) {
  if (info.ancestor_frame_type == blink::mojom::AncestorFrameType::kFencedFrame) {
    mojo::ReportBadMessage("The Badging API is not allowed in a fenced frame");
    return;
  }
  receiver.reset();
}
}  // namespace pen
