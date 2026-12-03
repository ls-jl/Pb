// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_BADGING_H_
#define PEN_BROWSER_BADGING_H_
#include "mojo/public/cpp/bindings/pending_receiver.h"
#include "third_party/blink/public/mojom/badging/badging.mojom.h"

namespace content {
class RenderFrameHost;
struct ServiceWorkerVersionBaseInfo;
}
namespace pen {
void BindFrameBadgeService(content::RenderFrameHost*,
    mojo::PendingReceiver<blink::mojom::BadgeService>);
void BindWorkerBadgeService(const content::ServiceWorkerVersionBaseInfo&,
    mojo::PendingReceiver<blink::mojom::BadgeService>);
}  // namespace pen
#endif
