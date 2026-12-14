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
// Extracted Window/control/session methods, real strings, geometry and leases.
// Content documents, permission decisions and Views are boundaries. No painting,
// real device startup, Chromium weak-callback dispatch or hardware is certified.
#include "pen_capture_leases.h"
#include "pen_strings.h"
#include "pen_ui_geometry.h"
#include <cassert>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace boundary {
std::vector<std::string> logs;
struct Log : std::ostringstream {
  ~Log() { logs.push_back(str()); }
};
}
#define LOG(level) boundary::Log()

namespace base {
std::u16string UTF8ToUTF16(const std::string& value) {
  // Test origins are ASCII. Message translations come from pen_strings.cc.
  for (unsigned char c : value) assert(c < 128);
  return {value.begin(), value.end()};
}
std::u16string NumberToString16(unsigned value) { return UTF8ToUTF16(std::to_string(value)); }
}
namespace content {
struct RenderFrameHost;
struct Document { RenderFrameHost* frame; };
struct WeakDocumentPtr {
  std::weak_ptr<Document> document;
  RenderFrameHost* AsRenderFrameHostIfValid() const {
    auto live = document.lock();
    return live ? live->frame : nullptr;
  }
};
struct WebContents {
  static WebContents* FromRenderFrameHost(RenderFrameHost*);
};
struct RenderFrameHost {
  WebContents* contents;
  struct Origin {
    std::string value;
    std::string Serialize() const { return value; }
  } origin;
  std::shared_ptr<Document> document;
  RenderFrameHost(WebContents* owner, const char* url) : contents(owner), origin{url} {
    ReplaceDocument();
  }
  RenderFrameHost(const RenderFrameHost&) = delete;
  void ReplaceDocument() { document = std::make_shared<Document>(Document{this}); }
  WeakDocumentPtr GetWeakDocumentPtr() const { return {document}; }
  const Origin& GetLastCommittedOrigin() const { return origin; }
};
WebContents* WebContents::FromRenderFrameHost(RenderFrameHost* frame) { return frame->contents; }
}
namespace pen {
struct CapturePermissions {
  struct Event { content::WeakDocumentPtr document; unsigned mask; const char* reason; };
  std::vector<Event> events;
  std::map<std::pair<content::RenderFrameHost*, unsigned>, std::string> current;
  mutable unsigned reads = 0, snapshots = 0;
  unsigned admission_calls = 0;
  // Deliberately retain invalid/foreign events to exercise Window's own filter.
  std::vector<Event> Events() const { ++snapshots; return events; }
  const char* PeekReason(content::RenderFrameHost* frame, unsigned mask) const {
    ++reads;
    auto it = current.find({frame, mask});
    return it == current.end() ? "capture_ask" : it->second.c_str();
  }
  const char* Reason(content::RenderFrameHost*, unsigned) {
    ++admission_calls;
    return "capture_host_blocked";
  }
  void Set(content::RenderFrameHost& frame, unsigned mask, const char* reason,
           const char* decision = "capture_ask") {
    events = {{frame.GetWeakDocumentPtr(), mask, reason}};
    current[{&frame, mask}] = decision;
  }
};
struct BrowserContext {
  CapturePermissions permissions;
  CapturePermissions& capture_permissions() { return permissions; }
};
struct CaptureSessions {
  struct Context { content::WeakDocumentPtr document; unsigned mask; };
  CaptureLeases<Context, std::function<void()>> leases_;
  bool HasLease(content::RenderFrameHost*, unsigned, bool) const;
};
struct Bounds {
  UiRect rect{0, 0, 0, 0};
  int x() const { return rect.x; }
  int y() const { return rect.y; }
  int width() const { return rect.width; }
  int height() const { return rect.height; }
};
struct PermissionStatusButton {
  std::u16string origin_, summary_, accessible, tooltip;
  bool dark_ = false, active_ = false, alert_ = false;
  unsigned paints = 0;
  Bounds bounds_;
  void SetStatus(std::u16string, std::u16string, std::u16string, bool, bool, bool);
  bool expanded() const { return !summary_.empty(); }
  void SetAccessibleName(const std::u16string& name) { accessible = name; }
  void SetTooltipText(const std::u16string& text) { tooltip = text; }
  void SchedulePaint() { ++paints; }
  Bounds bounds() const { return bounds_; }
};
struct Address {
  Bounds bounds_;
  Bounds bounds() const { return bounds_; }
};
struct ToolStatus {
  bool visible=false,active=false,alert=false;
  void SetPermissionStatus(bool v,bool a,bool e){visible=v;active=a;alert=e;}
};
struct Root {
  unsigned invalidations = 0;
  void InvalidateLayout() { ++invalidations; }
};
struct Widget {
  unsigned layouts = 0;
  std::function<void()> layout;
  void LayoutRootViewIfNecessary() { ++layouts; layout(); }
};
enum class Panel { kNone, kPermissions, kSettings };
std::string Preference(const std::map<std::string, std::string>& settings, const char* key) {
  return settings.at(key);
}
struct Window {
  bool closing_ = false, exiting_ = false, dark_ = false;
  Panel panel_ = Panel::kNone;
  std::unique_ptr<BrowserContext> context_ = std::make_unique<BrowserContext>();
  std::unique_ptr<content::WebContents> contents_ = std::make_unique<content::WebContents>();
  std::unique_ptr<CaptureSessions> capture_sessions_ = std::make_unique<CaptureSessions>();
  PermissionStatusButton button;
  PermissionStatusButton* permission_button_ = &button;
  ToolStatus tool;
  ToolStatus* more_ = &tool;
  Address address;
  Address* address_ = &address;
  Root root;
  Root* root_ = &root;
  Widget widget;
  Widget* widget_ = &widget;
  UiGeometry geometry = Geometry(960, 266, true);
  struct { struct { std::map<std::string, std::string> settings{{"language", "en-US"}}; } profile; } state_;
  unsigned rebuilds = 0;
  std::u16string rebuilt_detail;
  Window() {
    widget.layout = [this] {
      address.bounds_.rect = geometry.Address();
      button.bounds_.rect = {0,0,0,0};
    };
    widget.layout();
  }
  void RebuildPanel() { ++rebuilds; rebuilt_detail = button.accessible; }
  std::u16string Text(const char*) const;
  const char* PermissionState(content::RenderFrameHost*, unsigned, const char*) const;
  void UpdatePermissionStatus();
};
PRODUCTION_METHODS
}

namespace {
using pen::Window;
using content::RenderFrameHost;
bool Contains(const std::u16string& text, const std::u16string& part) {
  return text.find(part) != std::u16string::npos;
}
void CheckLayout(const Window& window) {
  auto button = window.button.bounds_.rect, address = window.address.bounds_.rect;
  assert(button.width==0 && address.x==window.geometry.Address().x);
  assert(address.width==window.geometry.Address().width);
  assert(window.geometry.toolbar_height == (window.geometry.portrait ? 80 : 44));
}
void Refresh(Window& window) {
  auto& permissions = window.context_->permissions;
  const auto current = permissions.current;
  const auto events = permissions.events;
  const auto paints = window.button.paints, layouts = window.widget.layouts;
  const auto origin = window.button.origin_, summary = window.button.summary_;
  const bool dark = window.button.dark_, active = window.button.active_, alert = window.button.alert_;
  window.UpdatePermissionStatus();
  const bool visual_change = origin != window.button.origin_ || summary != window.button.summary_ ||
      dark != window.button.dark_ || active != window.button.active_ || alert != window.button.alert_;
  assert(window.button.paints == paints + static_cast<unsigned>(visual_change));
  assert(window.widget.layouts == layouts);
  assert(window.root.invalidations == window.widget.layouts);
  assert(window.button.accessible == window.button.tooltip);
  assert(window.button.dark_ == window.dark_);
  assert(window.tool.visible==!window.button.origin_.empty() &&
         window.tool.active==window.button.active_ && window.tool.alert==window.button.alert_);
  assert(permissions.current == current && permissions.events.size() == events.size());
  for (size_t i = 0; i < events.size(); ++i) {
    assert(permissions.events[i].mask == events[i].mask);
    assert(permissions.events[i].reason == events[i].reason);
    assert(permissions.events[i].document.AsRenderFrameHostIfValid() ==
           events[i].document.AsRenderFrameHostIfValid());
  }
  assert(permissions.admission_calls == 0);
  CheckLayout(window);
}
void Expect(Window& window, RenderFrameHost& frame, unsigned mask, const char* state,
            bool active = false, bool alert = false) {
  Refresh(window);
  const auto resource = window.Text(mask == 1 ? "capture_mic" : mask == 2 ? "capture_camera" : "capture_other");
  assert(window.button.summary_ == resource + u": " + window.Text(state));
  assert(window.button.origin_ == base::UTF8ToUTF16(frame.origin.value));
  assert(window.button.active_ == active && window.button.alert_ == alert);
  assert(window.button.expanded());
  assert(Contains(window.button.accessible, window.button.summary_));
  assert(Contains(window.button.accessible, window.button.origin_));
}
void Default(Window& window) {
  Refresh(window);
  assert(!window.button.expanded() && window.button.origin_.empty());
  assert(!window.button.active_ && !window.button.alert_);
  assert(window.button.accessible == window.Text("site_permissions"));
  assert(window.button.bounds().width() == 0);
}
void StateTransitions(bool english, bool dark) {
  Window window;
  window.dark_ = dark;
  window.state_.profile.settings["language"] = english ? "en-US" : "zh-CN";
  auto& permissions = window.context_->permissions;
  RenderFrameHost frame(window.contents_.get(), "https://private-request-origin.test");
  Default(window);
  assert(permissions.reads == 0 && permissions.snapshots == 1);
  for (unsigned mask : {1u, 2u}) {
    permissions.Set(frame, mask, "capture_waiting");
    Expect(window, frame, mask, "capture_state_requesting");
    permissions.Set(frame, mask, "capture_allowed_page", "capture_allowed_page");
    Expect(window, frame, mask, "capture_state_allowed");
    const auto id = window.capture_sessions_->leases_.Reserve({frame.GetWeakDocumentPtr(), mask});
    assert(id && !window.capture_sessions_->leases_.Find(id)->started);
    Expect(window, frame, mask, "capture_state_starting");
    permissions.Set(frame, mask, "capture_waiting", "capture_blocked_page");
    Expect(window, frame, mask, "capture_state_starting");
    assert(window.capture_sessions_->leases_.Start(id, [] {}));
    Expect(window, frame, mask, "capture_state_active", true);
    // A late decision must not hide an actually started/reserved stream.
    permissions.Set(frame, mask, "capture_route_failed", "capture_blocked_page");
    Expect(window, frame, mask, "capture_state_active", true);
    assert(window.capture_sessions_->leases_.Retire(id));
    Expect(window, frame, mask, "capture_state_failed", false, true);
    permissions.Set(frame, mask, "capture_blocked_page", "capture_blocked_page");
    Expect(window, frame, mask, "capture_state_blocked", false, true);
    permissions.Set(frame, mask, "capture_dismissed");
    Expect(window, frame, mask, "capture_state_dismissed");
    permissions.Set(frame, mask, "capture_ask");
    Expect(window, frame, mask, "capture_state_ask");
    // Grant reset after a previous allow must not still claim access.
    permissions.Set(frame, mask, "capture_allowed_page");
    Expect(window, frame, mask, "capture_state_ask");
    for (const char* reason : {"capture_route_failed", "capture_device_busy", "capture_no_hardware"}) {
      permissions.Set(frame, mask, reason, "capture_allowed_page");
      Expect(window, frame, mask, "capture_state_failed", false, true);
      assert(Contains(window.button.accessible, window.Text(reason)));
    }
    for (const char* reason : {"capture_background", "capture_insecure", "capture_frame_policy",
        "capture_host_blocked", "capture_origin_mismatch", "capture_queue_full", "capture_prompt_unavailable"}) {
      permissions.Set(frame, mask, reason);
      Expect(window, frame, mask, "capture_state_denied", false, true);
      assert(Contains(window.button.accessible, window.Text(reason)));
    }
  }
  permissions.Set(frame, 0, "capture_unsupported", "capture_unsupported");
  Expect(window, frame, 0, "capture_state_denied", false, true);
  assert(Contains(window.button.accessible, window.Text("capture_unsupported")));
  permissions.events.clear();
  Default(window);
}
void ResourceIsolation(bool english, bool dark) {
  Window window;
  window.dark_ = dark;
  window.state_.profile.settings["language"] = english ? "en-US" : "zh-CN";
  auto& permissions = window.context_->permissions;
  RenderFrameHost frame(window.contents_.get(), "https://same-document-secret.test");
  const auto camera = window.capture_sessions_->leases_.Reserve({frame.GetWeakDocumentPtr(), 2});
  assert(window.capture_sessions_->leases_.Start(camera, [] {}));
  const auto mic = window.capture_sessions_->leases_.Reserve({frame.GetWeakDocumentPtr(), 1});
  permissions.Set(frame, 1, "capture_allowed_page", "capture_allowed_page");
  Expect(window, frame, 1, "capture_state_starting");
  assert(window.capture_sessions_->leases_.Retire(mic));
  Expect(window, frame, 1, "capture_state_allowed");
  permissions.current[{&frame, 2}] = "capture_allowed_page";
  permissions.current[{&frame, 1}] = "capture_blocked_page";
  const pen::CapturePermissions::Event camera_event{frame.GetWeakDocumentPtr(), 2, "capture_allowed_page"};
  const pen::CapturePermissions::Event mic_event{frame.GetWeakDocumentPtr(), 1, "capture_blocked_page"};
  for (bool reverse : {false, true}) {
    permissions.events = reverse ? std::vector{mic_event, camera_event} : std::vector{camera_event, mic_event};
    Refresh(window);
    assert(window.button.active_ && window.button.alert_);
    assert(Contains(window.button.summary_, window.Text("capture_state_active") + u" 1"));
    assert(Contains(window.button.summary_, window.Text("capture_state_blocked") + u" 1"));
    assert(Contains(window.button.accessible, window.Text("capture_camera") + u": " + window.Text("capture_state_active")));
    assert(Contains(window.button.accessible, window.Text("capture_mic") + u": " + window.Text("capture_state_blocked")));
  }
  // Unsupported permission events must not borrow either resource's lease.
  permissions.Set(frame, 0, "capture_unsupported", "capture_unsupported");
  Expect(window, frame, 0, "capture_state_denied", false, true);
}
void MixedFramesAndLifecycle() {
  Window window;
  auto& permissions = window.context_->permissions;
  RenderFrameHost camera(window.contents_.get(), "https://camera-iframe-secret.test");
  RenderFrameHost mic(window.contents_.get(), "https://mic-iframe-secret.test");
  content::WebContents other;
  RenderFrameHost foreign(&other, "https://foreign-origin-secret.test");
  const auto camera_id = window.capture_sessions_->leases_.Reserve({camera.GetWeakDocumentPtr(), 2});
  assert(window.capture_sessions_->leases_.Start(camera_id, [] {}));
  permissions.current[{&camera, 2}] = "capture_allowed_page";
  permissions.current[{&mic, 1}] = "capture_blocked_page";
  const pen::CapturePermissions::Event camera_event{camera.GetWeakDocumentPtr(), 2, "capture_allowed_page"};
  const pen::CapturePermissions::Event mic_event{mic.GetWeakDocumentPtr(), 1, "capture_blocked_page"};
  for (bool reverse : {false, true}) {
    permissions.events = reverse ? std::vector{mic_event, camera_event} : std::vector{camera_event, mic_event};
    permissions.events.push_back({foreign.GetWeakDocumentPtr(), 2, "capture_waiting"});
    Refresh(window);
    assert(window.button.active_ && window.button.alert_);
    assert(Contains(window.button.summary_, window.Text("capture_state_active") + u" 1"));
    assert(Contains(window.button.summary_, window.Text("capture_state_blocked") + u" 1"));
    for (auto* frame : {&camera, &mic})
      assert(Contains(window.button.accessible, base::UTF8ToUTF16(frame->origin.value)));
    assert(!Contains(window.button.accessible, base::UTF8ToUTF16(foreign.origin.value)));
    assert(!Contains(window.button.accessible, window.Text("capture_state_requesting")));
    assert(Contains(window.button.accessible, window.Text("capture_camera") + u": " + window.Text("capture_state_active")));
    assert(Contains(window.button.accessible, window.Text("capture_mic") + u": " + window.Text("capture_state_blocked")));
  }
  // The menu boundary records the freshly published status, not an old snapshot.
  window.panel_ = pen::Panel::kPermissions;
  Refresh(window);
  assert(window.rebuilds == 1 && window.rebuilt_detail == window.button.accessible);
  permissions.Set(mic, 1, "capture_allowed_page", "capture_allowed_page");
  Expect(window, mic, 1, "capture_state_allowed");
  assert(window.rebuilds == 2 && window.rebuilt_detail == window.button.accessible);
  window.dark_ = true;
  window.state_.profile.settings["language"] = "zh-CN";
  Expect(window, mic, 1, "capture_state_allowed");
  assert(window.rebuilds == 3 && window.rebuilt_detail == window.button.accessible);
  window.panel_ = pen::Panel::kSettings;
  Refresh(window);
  assert(window.rebuilds == 3);

  permissions.events = {camera_event, {foreign.GetWeakDocumentPtr(), 2, "capture_waiting"}};
  camera.ReplaceDocument();  // Same RFH, new document must not inherit UI or lease.
  Default(window);
  assert(!window.capture_sessions_->HasLease(&camera, 2, true));
  permissions.Set(camera, 2, "capture_allowed_page", "capture_allowed_page");
  Expect(window, camera, 2, "capture_state_allowed");
  permissions.events = {camera_event, {foreign.GetWeakDocumentPtr(), 2, "capture_waiting"}};
  auto destroyed = std::make_unique<RenderFrameHost>(window.contents_.get(), "https://destroyed-secret.test");
  permissions.events.push_back({destroyed->GetWeakDocumentPtr(), 1, "capture_waiting"});
  destroyed.reset();
  Default(window);

  // Multiple non-active iframe states use count suffix, not the mixed-use label.
  permissions.events = {{camera.GetWeakDocumentPtr(), 2, "capture_allowed_page"},
                        {mic.GetWeakDocumentPtr(), 1, "capture_allowed_page"}};
  Refresh(window);
  assert(!window.button.active_ && !window.button.alert_);
  assert(window.button.summary_ == window.Text("capture_mic") + u": " +
         window.Text("capture_state_allowed") + u" +1");
  assert(window.button.origin_ == base::UTF8ToUTF16(mic.origin.value));

  // Simulate an already-dispatched callback into the real method's close guard.
  // This does not stand in for testing base::WeakPtr's destruction semantics.
  std::function<void()> queued = [&window] { window.UpdatePermissionStatus(); };
  const auto paints = window.button.paints, layouts = window.widget.layouts;
  const auto invalidations = window.root.invalidations, rebuilds = window.rebuilds;
  const auto snapshots = permissions.snapshots, reads = permissions.reads;
  const auto logs = boundary::logs.size();
  window.panel_ = pen::Panel::kPermissions;
  for (int guard : {0, 1, 2, 3, 4}) {
    if (guard == 0) window.closing_ = true;
    if (guard == 1) window.exiting_ = true;
    if (guard == 2) window.permission_button_ = nullptr;
    auto contents = guard == 3 ? std::move(window.contents_) : nullptr;
    auto sessions = guard == 4 ? std::move(window.capture_sessions_) : nullptr;
    queued();
    if (guard == 3) window.contents_ = std::move(contents);
    if (guard == 4) window.capture_sessions_ = std::move(sessions);
    window.closing_ = window.exiting_ = false;
    window.permission_button_ = &window.button;
  }
  assert(window.button.paints == paints && window.widget.layouts == layouts);
  assert(window.root.invalidations == invalidations && window.rebuilds == rebuilds);
  assert(permissions.snapshots == snapshots && permissions.reads == reads && boundary::logs.size() == logs);
}
}
int main() {
  {
    pen::PermissionStatusButton button;
    button.SetStatus(u"site", u"allowed", u"first detail", false, false, false);
    const auto paints = button.paints;
    for (int i = 0; i < 100; ++i)
      button.SetStatus(u"site", u"allowed", u"new detail", false, false, false);
    assert(button.paints == paints);
    assert(button.tooltip == u"new detail" && button.accessible == u"new detail");
    button.SetStatus(u"site", u"allowed", u"new detail", true, false, false);
    button.SetStatus(u"site", u"allowed", u"new detail", true, true, false);
    button.SetStatus(u"site", u"blocked", u"new detail", true, true, true);
    assert(button.paints == paints + 3);
  }
  for (bool english : {false, true})
    for (bool dark : {false, true}) {
      StateTransitions(english, dark);
      ResourceIsolation(english, dark);
    }
  MixedFramesAndLifecycle();
  assert(!boundary::logs.empty());
  for (const auto& log : boundary::logs) {
    assert(log.find("Pen permission toolbar count=") != std::string::npos);
    assert(log.find("https://") == std::string::npos && log.find(".test") == std::string::npos);
    assert(log.find("origin") == std::string::npos && log.find("secret") == std::string::npos);
    assert(log.find(" address=") != std::string::npos && log.find(" button=") != std::string::npos);
  }
  std::cout << "Production permission toolbar: state transitions, mixed iframe states, document filtering, "
               "theme/language, live panel, late close callbacks and log privacy passed (ASan/UBSan).\n"
               "Limits: mocked Content/Views/permission decisions; no pixel, whole-engine or hardware proof.\n";
}
