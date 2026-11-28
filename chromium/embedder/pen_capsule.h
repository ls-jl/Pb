// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_CAPSULE_H_
#define PEN_BROWSER_CAPSULE_H_
#include <algorithm>
#include <cmath>
#include "pen_ui_geometry.h"

namespace pen {
// The viewport never participates in a capsule animation. Input and painting
// share this state; inertial updates cannot restart a released gesture.
class CapsuleState {
 public:
  double progress() const { return progress_; }
  bool expanded() const { return expanded_; }
  bool dragging() const { return dragging_; }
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
  void CancelDrag() { tracking_ = dragging_ = false; direction_ = 0; distance_ = 0; }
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
  UiRect capsule, address, back, forward, tabs, menu, reload, progress;
  int panel_top = 0;
  double optional = 0;
  double compact_blend = 0;
  bool scheme_allowed = false;
};
inline CapsuleGeometry CapsuleBounds(int width, int height, double progress,
    int domain_width, int body_width, int scheme_width, bool forward, bool visible,
    bool rounded = false) {
  const ScreenSafety safety{width,height,rounded};
  if(visible && safety.enabled() && width>=64 && height>=64) {
    const double p=std::clamp(progress,0.,1.);
    const int top=std::max(std::max(8,std::min(width,height)/25),safety.corner_inset());
    const int y=std::max(0,static_cast<int>(std::lround(top-4*p)));
    const int side=std::min(width/4,safety.side_inset(y,40));
    auto safe=CapsuleBounds(width-2*side,height,progress,domain_width,body_width,scheme_width,forward,visible,false);
    const int dy=y-safe.capsule.y;
    for(auto* r:{&safe.capsule,&safe.address,&safe.back,&safe.forward,&safe.tabs,&safe.menu,&safe.reload,&safe.progress}) {
      r->x+=side;r->y+=dy;
    }
    safe.panel_top=std::min(height,safe.panel_top+dy);
    return safe;
  }
  CapsuleGeometry g{};
  if (!visible || width < 32 || height < 28) return g;
  const double p = std::clamp(progress, 0., 1.);
  const int count = forward ? 3 : 2;
  // Reserve navigation slots before sizing the address. A long/changed host
  // must not move its layer into the independently layered navigation controls.
  const double step = std::min(48., std::max(0., (width - 16. - std::min(150,width-16)) / count));
  const int large = std::max(1,std::min(540,width-16-static_cast<int>(std::ceil(step*count))));
  const int compact = std::min(large,std::max(32,std::min(width-16,domain_width)+22));
  const int w = std::lround(large + (compact - large) * p), h = std::lround(40 - 14 * p);
  const int top = std::max(8, std::min(width, height) / 25);
  const int y = std::max(0, static_cast<int>(std::lround(top - 4 * p)));
  const int shift = std::lround((forward ? step / 2 : 0) * (1 - p));
  const int x = (width - w) / 2 + shift;
  g.capsule = {x, y, w, h};
  // Responsive constraints hide the complete scheme, not a stationary fragment.
  const int scheme = large >= body_width + scheme_width + 111 ? scheme_width : 0;
  g.scheme_allowed = scheme > 0;
  const double tool_space = std::clamp((large-std::min(domain_width,90)-12.)/2.,24.,40.);
  const int budget = std::min(body_width,std::max(1,large-scheme-static_cast<int>(2*tool_space)-31));
  g.optional = std::min(1-p,std::clamp((w-budget-31.)/(scheme+2*tool_space),0.,1.));
  const int tool = std::lround((tool_space-4) * g.optional), space = std::lround(tool_space * g.optional);
  g.menu = {x + 2, y + (h - tool) / 2, tool, tool};
  g.reload = {x + w - tool - 2, y + (h - tool) / 2, tool, tool};
  g.address = {x + space, y + 1, std::max(1, w - space * 2), h - 2};
  const int circle = std::lround(step * 5 / 6 * (1 - p));
  const int gap = std::lround(step / 6 * (1 - p));
  const int cy = y + (h - circle) / 2;
  g.back = {x - gap - circle * (forward ? 2 : 1) - (forward ? gap : 0), cy, circle, circle};
  g.forward = {x - gap - circle, cy, circle, circle};
  g.tabs = {x + w + gap, cy, circle, circle};
  g.progress = {x + h / 2, y + h - kPageProgressHeight,
                std::max(1, w - h), kPageProgressHeight};
  const double blend = std::clamp((p - .87) / .13, 0., 1.);
  g.compact_blend = blend * blend * (3 - 2 * blend);
  g.panel_top = std::min(height, y + h + 3);
  return g;
}
}  // namespace pen
#endif
