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
// Actual patched methods with Blink layout and native event boundary doubles.
#include <algorithm>
#include <cassert>
#include <cmath>

using LayoutUnit=int;
struct PhysicalSize {
  int width, height;
  bool operator==(const PhysicalSize&) const=default;
};
struct PhysicalRect {
  struct Offset { int top; Offset(int y):top(y){} bool operator==(const Offset&) const=default; } offset;
  PhysicalSize size;
  void Unite(PhysicalRect rhs) {
    assert(offset==rhs.offset);
    size={std::max(size.width,rhs.size.width),std::max(size.height,rhs.size.height)};
  }
};
struct FrameView {
  bool outermost=true;
  int head=64,tail=45;
  const FrameView& GetFrame() const { return *this; }
  bool IsOutermostMainFrame() const { return outermost; }
  int PenScrollTailPixels() const { return tail; }
  int PenScrollHeadPixels() const { return head; }
};
struct LayoutView {
  bool document=true;
  int height=1000;
  FrameView frame;
  PhysicalRect ScrollableOverflowRect() const { return {0,{400,height}}; }
  FrameView* GetFrameView() { return &frame; }
};
template<class T> bool IsA(const T* box) { return box->document; }
enum { kExcludeScrollbars, kVerticalScrollbar };
struct PaintLayerScrollableArea {
  LayoutView box;
  PhysicalRect overflow_rect_={0,{0,0}};
  int resizes=0;
  bool scrollable=true;
  LayoutView* GetLayoutBox() { return &box; }
  PhysicalRect LayoutContentRect(int) const { return {0,{400,450}}; }
  bool UserInputScrollable(int) const { return scrollable; }
  void ContentsResized() { ++resizes; }
  void UpdateScrollOrigin() {}
  void UpdateScrollDimensions();
};

namespace gfx {
struct Animation {
  static bool ShouldRenderRichAnimation() { return true; }
};
struct Point { int x,y; };
struct Rect {
  int top=0,w=280,h=936;
  int y() const { return top; }
  int bottom() const { return top+h; }
  int height() const { return h; }
  bool IsEmpty() const { return w<=0 || h<=0; }
};
struct Insets {
  int bottom=0;
  static Insets TLBR(int,int,int bottom,int) { return {bottom}; }
};
struct PointF {
  float x_=0,y_=0;
  float y() const { return y_; }
  float LengthSquared() const { return x_*x_+y_*y_; }
  bool operator==(const PointF&) const=default;
  PointF operator+(PointF p) const { return {x_+p.x_,y_+p.y_}; }
  PointF operator-(PointF p) const { return {x_-p.x_,y_-p.y_}; }
};
struct RectF { float y() const { return 0; } };
}  // namespace gfx
constexpr float kMinTouchMajorForHitTesting=2,kMaxTouchMajorForHitTesting=20;
bool RectIntersectsCircle(gfx::RectF,gfx::PointF,float) { return true; }
struct MotionEvent {
  enum class Action { DOWN,MOVE,UP,CANCEL,POINTER_DOWN };
  Action action;
  float x=10;
  int id=1,contacts=1;
  Action GetAction() const { return action; }
  float GetX() const { return x; }
  float GetY() const { return 5; }
  float GetTouchMajor() const { return 2; }
  int GetEventTime() const { return 10; }
  int GetPointerCount() const { return contacts; }
  int GetPointerId(int) const { return id; }
};
struct TouchHandle;
struct HandleClient {
  int taps=0,moves=0;
  gfx::PointF last;
  bool IsWithinTapSlop(gfx::PointF) const { return true; }
  int GetMaxTapDuration() const { return 100; }
  void OnHandleTapped(TouchHandle&) { ++taps; }
  void OnDragUpdate(TouchHandle&,gfx::PointF point) { ++moves;last=point; }
};
struct HandleDrawable { gfx::RectF GetVisibleBounds() const { return {}; } };
struct TouchSelectionMenuRunner {
  static bool UsePenHandlePolicy() { return true; }
  static bool IsPenHandleActive() { return active; }
  static inline bool active=false;
};
struct TouchHandle {
  bool WillHandleTouchEvent(const MotionEvent&);
  HandleClient client;
  HandleClient* client_=&client;
  HandleDrawable drawable;
  HandleDrawable* drawable_=&drawable;
  bool enabled_=true,is_visible_=true,is_dragging_=false;
  bool is_drag_within_tap_region_=false,pen_drag_moved_=false;
  int pen_drag_pointer_id_=-1,touch_down_time_=0;
  gfx::PointF touch_down_position_,pen_last_touch_,touch_drag_offset_,focus_bottom_{10,10};
  void BeginDrag() { is_dragging_=is_drag_within_tap_region_=true; }
  void EndDrag() { is_dragging_=false; }
};
namespace ui {
using ::TouchSelectionMenuRunner;
struct Event { int flags() const { return 3; } };
void RecordTouchSelectionMenuCommandAction(int) {}
}  // namespace ui
bool UsePenVerticalSelectionMenu() { return true; }
struct MenuClient {
  int last_command=-1;
  void ExecuteCommand(int command,int flags) { assert(flags==3);last_command=command; }
};
struct TouchSelectionMenuViews {
  MenuClient client;
  MenuClient* client_=&client;
  bool owner_=true;
  void CloseMenu() { owner_=false; }
  void ButtonPressed(int command,const ui::Event&);
};
#include "page-safe-methods.inc"

namespace views {
bool selection_active=false;
bool IsPenSelectionHandleActive() { return selection_active; }
}
struct Canvas {
  int ratio_=0,top_=0,layouts=0,canvas_origin_y_=0,head_viewport_top_=0;
  bool head_revealed_=false;
  bool keyboard_docked_=false;
  bool fixed_top_=false;
  int notifications=0;
  struct Slide {
    double value=0;
    double target=0;
    bool running=false;
    bool is_animating() const { return running; }
    double GetCurrentValue() const { return value; }
    void Reset(double v) { value=target=v;running=false; }
    void Show() { target=1;running=true; }
    void Hide() { target=0;running=true; }
  } top_clearance_;
  struct Web {
    gfx::Point origin{};
    int x() const { return origin.x; }
    void SetPosition(gfx::Point point) { origin=point; }
  } page,*web_=&page;
  void InvalidateLayout() { ++layouts; }
  void NotifyDockedBounds() { if (keyboard_docked_) ++notifications; }
#include "page-canvas-clearance.inc"
};

namespace viz {
struct LocalSurfaceId {
  int value=0;
  bool is_valid() const { return value>0; }
  bool IsSameOrNewerThan(LocalSurfaceId other) const { return value>=other.value; }
};
}
namespace content {
struct RenderWidgetHostViewBase {
  gfx::Rect bounds;
  viz::LocalSurfaceId surface;
  int bottom=0,updates=0;
  struct Weak {
    RenderWidgetHostViewBase* pointer=nullptr;
    explicit operator bool() const { return pointer!=nullptr; }
    RenderWidgetHostViewBase* get() const { return pointer; }
    void reset() { pointer=nullptr; }
  };
  Weak GetWeakPtr() { return {this}; }
  gfx::Rect GetViewBounds() const { return bounds; }
  RenderWidgetHostViewBase* GetNativeView() { return this; }
  viz::LocalSurfaceId GetLocalSurfaceId() const { return surface; }
};
void SetPenDockedKeyboardInsets(RenderWidgetHostViewBase* view,gfx::Insets insets) {
  view->bottom=insets.bottom;
  ++view->updates;
  ++view->surface.value;
}
struct RenderFrameHost {
  static inline RenderFrameHost* active=nullptr;
  static RenderFrameHost* FromID(int) { return active; }
  RenderFrameHost* GetRemoteAssociatedInterfaces() { return this; }
  template<class T> void GetInterface(T* value) { value->bound=true; }
};
}
namespace mojom { struct CenteredIme {}; }
namespace mojo {
template<class T> struct AssociatedRemote {
  static inline int calls=0;
  bool bound=false;
  bool is_bound() const { return bound; }
  AssociatedRemote* operator->() { return this; }
  void Center(int node,int) { assert(node==4);++calls; }
};
}
struct NativeKeyboard {
  bool phone_=true,local_open_=true,center_on_present_=true;
  bool address_target_=false,editor_target_=false;
  int frame_=1,web_node_id_=4;
  content::RenderFrameHost frame;
  content::RenderWidgetHostViewBase host;
  struct Contents {
    NativeKeyboard* owner;
    content::RenderWidgetHostViewBase* GetRenderWidgetHostView() { return &owner->host; }
    content::RenderFrameHost* GetFocusedFrame() { return &owner->frame; }
  } contents{this};
  struct KeyboardView {
    gfx::Rect GetBoundsInScreen() const { return {473,280,463}; }
  } view,*local_view_=&view;
  viz::LocalSurfaceId phone_inset_surface_;
  content::RenderWidgetHostViewBase::Weak phone_inset_view_;
  int phone_bottom_inset_=0;
  Contents* web_contents() { return &contents; }
  bool IsDockedOpen() const { return phone_ && local_open_; }
  bool CurrentTarget() const { return true; }
  void ApplyPhoneInsets(bool);
  void UpdateDockedInsets(const gfx::Rect&);
  void OnViewportPresented(const viz::LocalSurfaceId&,int);
};
#include "page-docked-insets.inc"

int main() {
  Canvas portrait;
  portrait.fixed_top_=true;
  portrait.SetCapsuleClearance(49);
  portrait.SetHeadRevealed(false,true);
  assert(portrait.viewport_top()==49 && portrait.layouts==1 && portrait.page.origin.y==0);
  portrait.SetCapsuleClearance(0);
  assert(portrait.viewport_top()==0 && portrait.layouts==2);
  NativeKeyboard keyboard;
  content::RenderFrameHost::active=&keyboard.frame;
  keyboard.host.bounds.top=49;
  keyboard.ApplyPhoneInsets(true);
  assert(keyboard.host.bottom==512 && keyboard.host.updates==1);
  const auto old_surface=keyboard.host.surface;
  keyboard.UpdateDockedInsets({0,280,936});
  keyboard.UpdateDockedInsets({0,280,936});
  assert(keyboard.host.bottom==463 && keyboard.host.updates==2);
  keyboard.OnViewportPresented(old_surface,49);
  assert(keyboard.center_on_present_);
  keyboard.OnViewportPresented(keyboard.host.surface,49);
  assert(!keyboard.center_on_present_ && mojo::AssociatedRemote<mojom::CenteredIme>::calls==1);
  keyboard.UpdateDockedInsets({49,280,936});
  keyboard.OnViewportPresented(keyboard.host.surface,0);
  assert(keyboard.host.bottom==512 && mojo::AssociatedRemote<mojom::CenteredIme>::calls==1);
  keyboard.ApplyPhoneInsets(false);
  assert(keyboard.host.bottom==0 && !keyboard.phone_inset_surface_.is_valid());

  Canvas canvas;
  canvas.SetCapsuleClearance(64);
  assert(canvas.page.origin.y==0);
  canvas.SetHeadRevealed(true,false);
  for (int top : {64,24,0}) {
    canvas.SetCapsuleClearance(top);
    assert(canvas.viewport_top()==0 && canvas.capsule_clearance()==top && !canvas.layouts);
    assert(canvas.page.origin.y==top);
  }
  canvas.SetCapsuleClearance(64);
  canvas.SetHeadRevealed(false,true);
  assert(canvas.top_clearance_.target==0 && canvas.page.origin.y==64);
  canvas.top_clearance_.value=.5;
  canvas.ApplyTopClearance();
  assert(canvas.page.origin.y==32 && !canvas.layouts);
  views::selection_active=true;
  canvas.top_clearance_.value=0;
  canvas.ApplyTopClearance();
  assert(canvas.page.origin.y==32);
  views::selection_active=false;
  canvas.ApplyTopClearance();
  assert(canvas.page.origin.y==0 && canvas.viewport_top()==0 && !canvas.layouts);
  canvas.SetHeadRevealed(true,true);
  assert(canvas.top_clearance_.target==1);
  canvas.SetHeadRevealed(true,false);
  assert(canvas.page.origin.y==64);
  canvas.SetHeadRevealed(false,true);
  canvas.SetKeyboardDocked(true);
  assert(canvas.page.origin.y==0 && canvas.notifications==1);
  views::selection_active=true;
  canvas.SetHeadRevealed(true,true);
  assert(canvas.page.origin.y==0 && canvas.notifications==1);
  views::selection_active=false;
  canvas.ApplyTopClearance();
  assert(canvas.page.origin.y==64 && canvas.notifications==2);
  canvas.SetKeyboardDocked(false);
  canvas.SetCapsuleClearance(0);
  assert(canvas.page.origin.y==0);
  canvas.ratio_=1;
  canvas.SetCapsuleClearance(64);
  canvas.SetCapsuleClearance(64);
  assert(canvas.viewport_top()==64 && canvas.layouts==1);
  PaintLayerScrollableArea area;
  area.UpdateScrollDimensions();
  assert(area.overflow_rect_.offset.top==-64);
  assert(area.overflow_rect_.offset.top+area.overflow_rect_.size.height==1045);
  area.UpdateScrollDimensions();
  assert(area.overflow_rect_.size.height==1109 && area.resizes==1);
  area.box.frame.tail=0;
  area.UpdateScrollDimensions();
  assert(area.overflow_rect_.offset.top==-64 && area.overflow_rect_.size.height==1064);
  area.box.frame.head=0;
  area.UpdateScrollDimensions();
  assert(area.overflow_rect_.size.height==1000);
  area.box.frame.tail=45;
  area.box.frame.head=64;
  area.box.frame.outermost=false;
  area.UpdateScrollDimensions();
  assert(area.overflow_rect_.size.height==1000);
  area.box.frame.outermost=true;area.box.document=false;
  area.UpdateScrollDimensions();
  assert(area.overflow_rect_.size.height==1000);
  area.box.document=true;area.scrollable=false;
  area.UpdateScrollDimensions();
  assert(area.overflow_rect_.size.height==1000);
  area.scrollable=true;area.box.height=300;
  area.UpdateScrollDimensions();
  assert(area.overflow_rect_.size.height==450);

  using A=MotionEvent::Action;
  TouchHandle handle;
  assert(handle.WillHandleTouchEvent({A::DOWN}));
  assert(handle.WillHandleTouchEvent({A::MOVE,10.5f}));
  assert(handle.WillHandleTouchEvent({A::UP}) && handle.client.taps==1 && !handle.client.moves);
  assert(handle.WillHandleTouchEvent({A::DOWN}));
  handle.focus_bottom_={50,50};  // Selection repaint moves the handle.
  assert(handle.WillHandleTouchEvent({A::MOVE,13}));
  assert(handle.WillHandleTouchEvent({A::MOVE,13}));
  assert((handle.client.last==gfx::PointF{13,10}) && handle.client.moves==1);
  assert(handle.WillHandleTouchEvent({A::UP}) && handle.client.taps==1);
  assert(handle.WillHandleTouchEvent({A::DOWN}));
  assert(handle.WillHandleTouchEvent({A::POINTER_DOWN,11,1,2}));
  assert(!handle.is_dragging_ && !handle.WillHandleTouchEvent({A::UP}) && handle.client.taps==1);

  TouchSelectionMenuViews menu;
  TouchSelectionMenuRunner::active=true;
  menu.ButtonPressed(1,{});
  assert(menu.client.last_command==-1 && menu.owner_);
  TouchSelectionMenuRunner::active=false;
  menu.CloseMenu();
  menu.ButtonPressed(1,{});
  assert(menu.client.last_command==-1);
  TouchSelectionMenuViews fresh;
  fresh.ButtonPressed(2,{});
  assert(fresh.client.last_command==2 && !fresh.owner_);
}
