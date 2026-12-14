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
#ifndef PEN_BROWSER_CAPSULE_H_
#define PEN_BROWSER_CAPSULE_H_
#include <algorithm>
#include <cmath>
#include "pen_ui_geometry.h"

namespace pen {
class CapsuleHorizontalSwipe {
 public:
  void Begin(int id,double x,double y,int navigation_height,bool eligible) {
    active_=eligible;id_=id;x_=x;y_=y;dx_=dy_=0;
    threshold_=std::ceil(24.*std::max(1,navigation_height)/40.);
  }
  void Move(int id,double x,double y) {
    if (!active_ || id!=id_) return;
    if (!std::isfinite(x) || !std::isfinite(y)) {Cancel();return;}
    dx_=x-x_;dy_=y-y_;
  }
  bool End(int id,double x,double y) {
    Move(id,x,y);
    const bool collapse=active_ && id==id_ && std::abs(dx_)>=threshold_ &&
        std::abs(dx_)>=2*std::abs(dy_);
    Cancel();return collapse;
  }
  void Cancel() {active_=false;}
  bool active() const {return active_;}
 private:
  bool active_=false;
  int id_=0;
  double x_=0,y_=0,dx_=0,dy_=0,threshold_=24;
};
class PageHeadPull {
 public:
  void Begin(bool eligible) { active_=eligible;x_=y_=0; }
  void Cancel() { Begin(false); }
  void Move(double x,double y,bool unconsumed) {
    if (!active_)return;
    if (!unconsumed || !std::isfinite(x) || !std::isfinite(y)) {Cancel();return;}
    x_+=x;y_+=y;
    if (y_<0 || (std::abs(x_)>=12 && std::abs(x_)*2>std::abs(y_)))Cancel();
  }
  bool End() {
    const bool reveal=active_ && y_>=24 && y_>=2*std::abs(x_);
    Cancel();return reveal;
  }
 private:
  bool active_=false;
  double x_=0,y_=0;
};
// The viewport never participates in a capsule animation. Input and painting
// share this state; inertial updates cannot restart a released gesture.
class CapsuleState {
 public:
  double progress() const { return progress_; }
  bool expanded() const { return expanded_; }
  bool dragging() const { return dragging_; }
  bool CanEditAddress() const { return expanded_ && !dragging_ && progress_ == 0; }
  void SetProgress(double value) { if (std::isfinite(value)) progress_ = std::clamp(value, 0., 1.); }
  void SetExpanded(bool value) { expanded_ = value; CancelDrag(); }
  void Begin() { CancelDrag(); tracking_ = true; }
  bool Move(double delta) {
    if (!tracking_ || !expanded_ || !std::isfinite(delta) || !delta) return false;
    if (!dragging_) { direction_ = delta > 0 ? 1 : -1; distance_ = progress_ * 96.; }
    dragging_ = true;
    distance_ = std::clamp(distance_ + delta * direction_, 0., 96.);
    progress_ = distance_ / 96.;
    return true;
  }
  bool End() {
    const bool changed = dragging_;
    if (dragging_) expanded_ = progress_ < .3 - 1e-7;
    CancelDrag();
    return changed;
  }
  bool ReversesDrag(double delta) const { return dragging_ && delta * direction_ < 0; }
  void CancelDrag() { tracking_ = dragging_ = false; direction_ = 0; distance_ = 0; }
  void SnapToTarget() { CancelDrag(); progress_ = expanded_ ? 0 : 1; }
  static double Ease(double time) {
    // CSS cubic-bezier(.22, 1, .36, 1), shared with the reviewed prototype.
    time = std::clamp(time, 0., 1.);
    double lo = 0, hi = 1;
    for (int i = 0; i < 20; ++i) {
      const double t = (lo + hi) / 2, s = 1 - t;
      const double x = 3 * s * s * t * .22 + 3 * s * t * t * .36 + t * t * t;
      if (x < time) lo = t; else hi = t;
    }
    return time == 0 ? 0 : time == 1 ? 1 : 1 - std::pow(1 - (lo + hi) / 2, 3);
  }
 private:
  double progress_ = 1, distance_ = 0;
  int direction_ = 0;
  bool expanded_ = false, tracking_ = false, dragging_ = false;
};

struct CapsuleGeometry {
  UiRect capsule, address, back, forward, tabs, new_tab, menu, reload, progress;
  int panel_top = 0;
  double optional = 0;
  double compact_blend = 0;
  bool scheme_allowed = false;
};
inline bool UsesLargeNavigation(int width, int height, bool tall_display) {
  return tall_display || (width > 0 && height > width);
}
inline int NavigationHeightForDpi(int dpi,bool large) {
  return dpi>=100 && dpi<=650 ? std::clamp(static_cast<int>(std::lround(dpi*5./25.4)),34,72)
                            : large?60:40;
}
// One logical unit for browser chrome, tied to the navigation bar's physical
// height (40px is the 5mm reference). Chromium's DSF stays 1x: this scales only
// Pen-owned Views and internal pages. Width keeps >=320 logical pixels so a
// narrow 280px portrait panel is not enlarged into uselessness.
inline double UiScale(int navigation_height,int width,int height) {
  double scale=std::clamp((navigation_height>0?navigation_height:40)/40.,.85,1.8);
  if (width>0) scale=std::min(scale,width/320.);
  if (height>0) scale=std::min(scale,height/220.);
  return std::clamp(scale,.75,1.8);
}
inline int UiDp(int pixels,double scale) {
  return static_cast<int>(std::lround(pixels*scale));
}
inline int UiTouch(double scale) { return std::max(44,UiDp(48,scale)); }
// Internal page arrangement from logical size. "compact" is the very short
// landscape strip (two columns, illustration beside text).
inline const char* InternalPageLayout(int width,int height,double scale) {
  if (width<=0 || height<=0 || !(scale>0)) return "single";
  const double w=width/scale,h=height/scale;
  if (w<560) return "single";
  return h<=360 ? "compact" : "wide";
}
inline constexpr int CapsuleFillAlpha(bool dark) { return dark?184:168; }
inline double CapsuleBackplateOpacity(bool dark,double compact_blend) {
  return 1.+(89./CapsuleFillAlpha(dark)-1.)*compact_blend;
}
inline CapsuleGeometry CapsuleBounds(int width, int height, double progress,
    int domain_width, int body_width, int scheme_width, bool forward, bool visible,
    bool rounded = false, bool tabs_open = false, bool phone = false,
    int navigation_height = 0, int compact_domain_width = -1, bool fixed_portrait = false) {
  const int target=navigation_height>0?navigation_height:phone?60:40;
  const double scale=target/40.;
  auto dp=[scale](int pixels) {return static_cast<int>(std::lround(pixels*scale));};
  const ScreenSafety safety{width,height,rounded};
  if(visible && safety.enabled() && width>=64 && height>=64) {
    const double p=std::clamp(progress,0.,1.);
    const int system_top=std::max(8,std::min(width,height)/25);
    const int top=std::max(system_top,safety.corner_inset());
    const int y=std::max(system_top,static_cast<int>(std::lround(top-dp(4)*p-8)));
    const int side=std::min(width/4,safety.side_inset(y,dp(40)));
    auto safe=CapsuleBounds(width-2*side,height,progress,domain_width,body_width,scheme_width,
        forward,visible,false,tabs_open,phone,target,compact_domain_width,fixed_portrait);
    const int dy=y-safe.capsule.y;
    for(auto* r:{&safe.capsule,&safe.address,&safe.back,&safe.forward,&safe.tabs,&safe.new_tab,
        &safe.menu,&safe.reload,&safe.progress}) {
      r->x+=side;r->y+=dy;
    }
    safe.panel_top=std::min(height,safe.panel_top+dy);
    return safe;
  }
  CapsuleGeometry g{};
  if (!visible || width < 32 || height < 28) return g;
  const double p = std::clamp(progress, 0., 1.);
  const int left_count = forward ? 2 : 1;
  const int usable = width - std::min(dp(16),width/5);
  const int address_demand = std::max(dp(150), std::clamp(body_width,0,width) +
      std::clamp(scheme_width,0,width) + dp(111));
  // The extra control gives up its slot before a long address does, except
  // when the tabs panel is open and its primary action must stay reachable.
  const auto capped=[](int width) { return std::max(1,width*95/100); };
  const int gap_target=fixed_portrait && usable<(target+dp(8))*4+dp(112)?dp(4):dp(8);
  const int gap = std::min(gap_target,std::max(1,usable/20));
  const bool show_new_tab = tabs_open ||
      capped(usable-(target+gap)*(left_count+2)) >= address_demand;
  const int right_count = show_new_tab ? 2 : 1;
  const int count = left_count + right_count;
  const int tight_min_address=std::min(dp(112),fixed_portrait?usable*2/5:usable/2);
  // Reserve the height of the worst-case row in portrait, so history and Tabs
  // cannot resize the webpage when they change the number of visible circles.
  const int expanded_height=std::clamp((usable-tight_min_address)/(fixed_portrait?4:count)-gap,1,target);
  const int large = std::max(1,std::min(std::max(dp(540),address_demand),
      capped(usable-(expanded_height+gap)*count)));
  const int domain=compact_domain_width<0?domain_width:compact_domain_width;
  const int compact = std::min(large,std::max(dp(26),std::clamp(domain,0,usable)+2*dp(8)));
  const int w=std::lround(large+(compact-large)*p);
  const int h=std::min(w,static_cast<int>(std::lround(
      expanded_height+(std::min(expanded_height,dp(26))-expanded_height)*p)));
  const int top = std::max(8, std::min(width, height) / 25);
  const int y = std::max(0, static_cast<int>(std::lround(top - dp(4) * p)));
  const bool show_buttons=p<.999;
  const int spacing=show_buttons?std::lround(gap*(1-p)):0;
  const int step=show_buttons?h+spacing:0;
  const int ideal=(width-w)/2+std::lround((left_count-right_count)*step/2.*(1-p));
  const int x=std::clamp(ideal,left_count*step,width-w-right_count*step);
  g.capsule = {x, y, w, h};
  // Responsive constraints hide the complete scheme, not a stationary fragment.
  const int scheme = large >= body_width + scheme_width + dp(111) ? scheme_width : 0;
  g.scheme_allowed = scheme > 0;
  const double tool_space = std::clamp((large-std::min(domain_width,dp(90))-dp(12))/2.,
      24.*scale,40.*scale);
  const int budget = std::min(body_width,std::max(1,large-scheme-static_cast<int>(2*tool_space)-dp(31)));
  g.optional = std::min(1-p,std::clamp((w-budget-double(dp(31)))/(scheme+2*tool_space),0.,1.));
  const int tool = std::lround((tool_space-dp(4)) * g.optional), space = std::lround(tool_space * g.optional);
  g.menu = {x + 2, y + (h - tool) / 2, tool, tool};
  g.reload = {x + w - tool - 2, y + (h - tool) / 2, tool, tool};
  g.address = {x + space, y + 1, std::max(1, w - space * 2), h - 2};
  const int circle=show_buttons?h:0;
  g.back = {x-left_count*step,y,circle,circle};
  g.forward = {x-step,y,circle,circle};
  g.tabs = {x+w+spacing,y,circle,circle};
  if (show_new_tab) g.new_tab = {x+w+step+spacing,y,circle,circle};
  const int progress_height=dp(kPageProgressHeight);
  g.progress = {x + h / 2, y + h - progress_height,
                std::max(1, w - h), progress_height};
  const double blend = std::clamp((p - .87) / .13, 0., 1.);
  g.compact_blend = blend * blend * (3 - 2 * blend);
  g.panel_top = std::min(height, y + h + dp(3));
  return g;
}

inline int CommitPageViewportTop(int current,int height,bool visible,bool fullscreen,
    bool editing_handle,const CapsuleState& state,const CapsuleGeometry& geometry) {
  const int limit=std::max(0,height-1);
  if (editing_handle) return std::clamp(current,0,limit);
  if (!visible || fullscreen) return 0;
  const bool at_target=!state.dragging() && state.progress()==(state.expanded()?0:1);
  return std::clamp(at_target?geometry.panel_top:current,0,limit);
}
}  // namespace pen
#endif
