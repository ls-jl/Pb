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
#ifndef PEN_CAPTURE_SESSIONS_H_
#define PEN_CAPTURE_SESSIONS_H_
#include "base/files/file_path.h"
#include "base/functional/callback.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/weak_ptr.h"
#include "base/task/sequenced_task_runner.h"
#include "base/timer/timer.h"
#include "content/public/browser/media_stream_request.h"
#include "content/public/browser/weak_document_ptr.h"
#include "content/public/browser/web_contents_observer.h"
#include "pen_browser/pen_capture_leases.h"
#include "pen_browser/pen_capture_host_cache.h"
#include "pen_browser/pen_capture_device_state.h"
#include "pen_browser/pen-capture-host.h"
#include "ui/gfx/geometry/point.h"
namespace ui { class TouchEvent; class MouseEvent; }
namespace pen {
class CapturePermissions;
struct CaptureRouteState;
struct CaptureRouteTicket;
class CaptureSessions final : public content::WebContentsObserver {
 public:
  CaptureSessions(CapturePermissions*, base::RepeatingCallback<void(unsigned, bool)>, base::RepeatingClosure);
  ~CaptureSessions() override;
  void SetContents(content::WebContents*);
  bool Enabled() const { return enabled_; }
  unsigned Mask() const {
    const unsigned physical = (audio_ ? 1 : 0) | (!camera_.empty() ? 2 : 0);
    return enabled_ ? physical ? physical : 3 : 0;
  }
  bool Admit(bool consume);
  bool HasLease(content::RenderFrameHost*, unsigned mask, bool started_only) const;
  void Revoke(content::RenderFrameHost*);
  void Request(const content::MediaStreamRequest&, content::MediaResponseCallback);
  bool Check(content::RenderFrameHost*, const url::Origin&, blink::mojom::MediaStreamType);
  void Touch(ui::TouchEvent*, bool webpage, size_t contacts);
  void Mouse(ui::MouseEvent*, bool webpage);
  void Retire(uint64_t);
  void Started(uint64_t, base::RepeatingClosure);
  void DeviceClosed(const CaptureRequestKey&, unsigned, const url::Origin&);
  void OnVisibilityChanged(content::Visibility) override;
  void RenderFrameDeleted(content::RenderFrameHost*) override;
 private:
  struct Context {
    content::WeakDocumentPtr document;
    unsigned mask;
    CaptureRequestKey request;
    std::shared_ptr<CaptureRouteTicket> route;
  };
  void Tick();
  void AudioReady(uint64_t, blink::mojom::StreamDevicesSetPtr, content::MediaResponseCallback,
      std::unique_ptr<CaptureRouteTicket>);
  bool Fresh() const;
  bool Fresh(const CaptureHostSample&) const;
  bool InvalidateHost(const CaptureHostSample&, bool fresh);
  void Changed();
  raw_ptr<CapturePermissions> permissions_;
  base::RepeatingCallback<void(unsigned, bool)> changed_;
  base::RepeatingClosure lost_;
  bool enabled_ = false, audio_ = false, route_poll_pending_ = false, was_allowed_ = false;
  uint64_t host_revocation_ = 0;
  base::FilePath workdir_;
  std::string session_;
  std::string camera_;
  std::shared_ptr<CaptureHostCache> host_;
  CaptureActivation activation_;
  CaptureLeases<Context, base::RepeatingClosure> leases_;
  CaptureRequestSequence requests_;
  int contact_ = -1;
  gfx::Point origin_;
  uint64_t down_ = 0;
  bool mouse_pressed_ = false;
  gfx::Point mouse_origin_;
  uint64_t mouse_down_ = 0;
  scoped_refptr<base::SequencedTaskRunner> io_;
  std::shared_ptr<CaptureRouteState> route_;
  base::RepeatingTimer timer_;
  base::WeakPtrFactory<CaptureSessions> weak_factory_{this};
};
}  // namespace pen
#endif
