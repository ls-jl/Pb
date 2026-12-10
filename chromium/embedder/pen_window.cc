// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_browser/pen_window.h"
#include "pen_browser/pen-performance-policy.h"
#include "pen_browser/pen_announcements.h"
#include "pen_browser/pen_proxy_test.h"
#include "pen_browser/pen_portal.h"
#include "pen_browser/pen_portal_login.h"
#include "pen_browser/pen_internal_page.h"
#include "pen_browser/pen_audio_routes.h"
#include <limits>
#include <cmath>
#include <cstdlib>
#include "pen_browser/pen_extensions_browser_client.h"
#include "pen_browser/pen_extensions_content.h"
#include "pen_browser/pen_extension_surface.h"
#include "pen_browser/pen_extension_permission_prompt.h"
#include "pen_browser/pen_extensions_tab_api.h"
#include "pen_browser/pen_native_keyboard.h"
#include "pen_browser/pen_web_dialog.h"
#include "pen_browser/pen_capture_permissions.h"
#include "pen_browser/pen_capture_prompt.h"
#include "pen_browser/pen_file_chooser.h"
#include "pen_browser/pen_capture_sessions.h"
#include "content/public/browser/gpu_data_manager.h"
#include "pen_browser/pen_ui_geometry.h"
#include "pen_browser/pen_page_canvas.h"
#include "pen_browser/pen-page-tools-edge.h"
#include "pen_browser/pen_chrome_controls.h"
#include "pen_browser/pen_local_keyboard_theme.h"
#include "pen_browser/pen_preferences.h"
#include "pen_browser/pen_session_restore.h"
#include "pen_browser/pen_strings.h"
#include "pen_browser/pen_browser_context.h"
#include "pen_browser/pen_exit.h"
#include <array>
#include <algorithm>
#include "base/functional/bind.h"
#include "base/command_line.h"
#include "base/logging.h"
#include "base/base_paths.h"
#include "base/files/file_util.h"
#include "base/path_service.h"
#include "base/strings/string_number_conversions.h"
#include "components/pen_memory/activity_observer.h"
#include "base/strings/utf_string_conversions.h"
#include "content/public/browser/navigation_controller.h"
#include "content/public/browser/navigation_handle.h"
#include "content/public/browser/host_zoom_map.h"
#include "content/public/browser/navigation_entry.h"
#include "content/public/browser/ssl_status.h"
#include "net/cert/cert_status_flags.h"
#include "content/public/browser/render_widget_host_view.h"
#include "content/public/browser/media_stream_request.h"
#include "third_party/blink/public/mojom/mediastream/media_stream.mojom.h"
#include "content/public/browser/web_contents.h"
#include "components/vector_icons/vector_icons.h"
#include "cc/paint/paint_flags.h"
#include "ui/accessibility/ax_enums.mojom.h"
#include "ui/events/event.h"
#include "ui/gfx/animation/animation_delegate.h"
#include "ui/gfx/animation/slide_animation.h"
#include "ui/gfx/canvas.h"
#include "ui/aura/window.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "services/network/public/cpp/shared_url_loader_factory.h"
#include "ui/views/background.h"
#include "ui/views/border.h"
#include "ui/views/controls/button/image_button.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/progress_bar.h"
#include "ui/views/controls/label.h"
#include "ui/compositor/layer.h"
#include "ui/compositor/compositor.h"
#include "ui/views/accessibility/view_accessibility.h"
#include "ui/views/controls/scroll_view.h"
#include "ui/views/controls/textfield/textfield.h"
#include "ui/views/controls/webview/webview.h"
#include "ui/views/layout/box_layout.h"
#include "ui/views/layout/fill_layout.h"
#include "ui/views/layout/layout_manager.h"
#include "ui/views/touchui/touch_selection_controller.h"
#include "ui/views/widget/widget.h"
#include "ui/views/widget/widget_delegate.h"
#include "url/gurl.h"
#include "base/task/single_thread_task_runner.h"
#include "content/public/browser/render_frame_host.h"
#include "mojo/public/cpp/bindings/associated_remote.h"
#include "pen_browser/pen_centered_ime.mojom.h"
#include "third_party/blink/public/common/associated_interfaces/associated_interface_provider.h"

namespace pen {
namespace {
class PageCanvasRail final : public views::View {
  METADATA_HEADER(PageCanvasRail,views::View)
 public:
  explicit PageCanvasRail(base::RepeatingCallback<void(int)> pan)
      : pan_callback_(std::move(pan)) {
    SetPaintToLayer();
    layer()->SetFillsBoundsOpaquely(false);
    SetFocusBehavior(FocusBehavior::ACCESSIBLE_ONLY);
    auto& ax=GetViewAccessibility();
    ax.SetRole(ax::mojom::Role::kSlider);
    ax.SetMinValueForRange(0);
    ax.SetMaxValueForRange(100);
  }
  void SetPresentation(bool dark,const std::u16string& label) {
    if (dark_!=dark) {
      dark_=dark;
      SchedulePaint();
    }
    if (label_!=label) {
      label_=label;
      GetViewAccessibility().SetName(label);
    }
  }
  void Update(int viewport,int maximum,int pan) {
    if (viewport_==viewport && maximum_==maximum && pan_==pan) return;
    if (maximum_!=maximum || viewport_!=viewport) EndDrag();
    viewport_=viewport;
    maximum_=maximum;
    pan_=pan;
    GetViewAccessibility().SetValueForRange(maximum ? 100.f*pan/maximum : 0.f);
    SchedulePaint();
  }
  void EndDrag() {
    if (grab_<0) return;
    grab_=-1;
    SchedulePaint();
  }
  bool OnMousePressed(const ui::MouseEvent& event) override {
    if (!GetEnabled() || !event.IsOnlyLeftMouseButton()) return false;
    BeginDrag(event.y());
    return true;
  }
  bool OnMouseDragged(const ui::MouseEvent& event) override {
    Drag(event.y());
    return true;
  }
  void OnMouseReleased(const ui::MouseEvent&) override { EndDrag(); }
  void OnMouseCaptureLost() override { EndDrag(); }
  void OnGestureEvent(ui::GestureEvent* event) override {
    if (!GetEnabled()) return;
    if (event->details().touch_points()>1) {
      EndDrag();
      event->SetHandled();
      return;
    }
    switch (event->type()) {
      case ui::EventType::kGestureTapDown:
        BeginDrag(event->y());
        break;
      case ui::EventType::kGestureScrollBegin:
      case ui::EventType::kGestureScrollUpdate:
        Drag(event->y());
        break;
      case ui::EventType::kGestureScrollEnd:
      case ui::EventType::kGestureEnd:
        EndDrag();
        break;
      default:
        break;
    }
    event->SetHandled();
  }
  bool OnKeyPressed(const ui::KeyEvent& event) override {
    switch (event.key_code()) {
      case ui::VKEY_UP: pan_callback_.Run(pan_-32); return true;
      case ui::VKEY_DOWN: pan_callback_.Run(pan_+32); return true;
      case ui::VKEY_HOME: pan_callback_.Run(0); return true;
      case ui::VKEY_END: pan_callback_.Run(maximum_); return true;
      default: return false;
    }
  }
 protected:
  void OnPaint(gfx::Canvas* canvas) override {
    const auto thumb=Thumb();
    if (!thumb.length) return;
    const float x=width()/2.f;
    cc::PaintFlags flags;
    flags.setAntiAlias(true);
    flags.setColor(dark_ ? 0xff34373b : 0xffe8eaed);
    canvas->DrawRoundRect(gfx::RectF(x-8,0,16,height()),8,flags);
    flags.setColor(dark_ ? (grab_>=0 ? 0xffd2e3fc : 0xff9aa0a6)
                         : (grab_>=0 ? 0xff174ea6 : 0xff5f6368));
    const float half=grab_>=0 ? 7 : 5;
    canvas->DrawRoundRect(gfx::RectF(x-half,thumb.top,2*half,thumb.length),half,flags);
  }
 private:
  PageCanvasThumb Thumb() const {
    return PageCanvasThumbBounds(height(),viewport_,maximum_,pan_);
  }
  void BeginDrag(int y) {
    const auto thumb=Thumb();
    if (!thumb.length) return;
    const bool on_thumb=y>=thumb.top && y<thumb.top+thumb.length;
    grab_=on_thumb ? y-thumb.top : thumb.length/2;
    if (!on_thumb) Drag(y);
    SchedulePaint();
  }
  void Drag(int y) {
    if (GetEnabled() && grab_>=0) pan_callback_.Run(Thumb().PanForDrag(y,grab_,maximum_));
  }
  base::RepeatingCallback<void(int)> pan_callback_;
  int viewport_=0,maximum_=0,pan_=0,grab_=-1;
  bool dark_=false;
  std::u16string label_;
};
BEGIN_METADATA(PageCanvasRail)
END_METADATA
}  // namespace
class PageCanvasView final : public views::View, private gfx::AnimationDelegate {
  METADATA_HEADER(PageCanvasView,views::View)
 public:
  PageCanvasView(content::BrowserContext* context,
      base::RepeatingCallback<void(const gfx::Rect&)> docked_bounds_changed,bool fixed_top)
      : fixed_top_(fixed_top),docked_bounds_changed_(std::move(docked_bounds_changed)) {
    top_clearance_.Reset(0);
    top_clearance_.SetSlideDuration(base::Milliseconds(160));
    clip_=AddChildView(std::make_unique<views::View>());
    web_=clip_->AddChildView(std::make_unique<views::WebView>(context));
    rail_=AddChildView(std::make_unique<PageCanvasRail>(
        base::BindRepeating(&PageCanvasView::SetPan,base::Unretained(this))));
    rail_->SetVisible(false);
    marker_=AddChildView(std::make_unique<views::View>());
    marker_->SetPaintToLayer();
    marker_->layer()->SetFillsBoundsOpaquely(false);
    marker_->SetBackground(views::CreateRoundedRectBackground(0xff666d75,2));
    marker_->layer()->SetOpacity(.23f);
    marker_->SetCanProcessEventsWithinSubtree(false);
    marker_->SetVisible(false);
  }
  views::WebView* web() const { return web_; }
  void SetPortraitNavigation(bool fixed) {
    if(fixed_top_==fixed)return;
    top_clearance_.Reset(0);fixed_top_=fixed;pan_=0;InvalidateLayout();
  }
  void SetMarkerVisible(bool show) { marker_->SetVisible(show); }
  void SetCanvasLayout(int ratio,bool fit) {
    if (ratio_==ratio && fit_==fit) return;
    ratio_=ratio;
    fit_=fit;
    pan_=0;
    if (!ratio_ || !top_clearance_.is_animating()) CommitHeadClearance();
    InvalidateLayout();
  }
  void SetCapsuleClearance(int top) {
    if (top_==top) return;
    top_=top;
    if (fixed_top_) InvalidateLayout();
    else {
      if (!top_ || !top_clearance_.is_animating()) CommitHeadClearance();
      ApplyTopClearance();
    }
  }
  int capsule_clearance() const { return top_; }
  int viewport_top() const { return fixed_top_ ? top_ : ratio_ ? head_viewport_top_ : 0; }
  bool at_top() const { return pan_==0; }
  int page_origin_y() const {
    return canvas_origin_y_+(fixed_top_?0:
        static_cast<int>(std::lround(top_*top_clearance_.GetCurrentValue())));
  }
  void SetHeadRevealed(bool revealed, bool animate) {
    if (fixed_top_) return;
    if (animate && revealed==head_revealed_) return;
    head_revealed_=revealed;
    if (!animate || keyboard_docked_ || !top_ || !gfx::Animation::ShouldRenderRichAnimation()) {
      top_clearance_.Reset(revealed?1:0);
      CommitHeadClearance();
      ApplyTopClearance();
    } else if (revealed) {
      top_clearance_.Show();
    } else {
      top_clearance_.Hide();
    }
  }
  void SetKeyboardDocked(bool docked) {
    if (keyboard_docked_==docked) return;
    keyboard_docked_=docked;
    if (docked) SetHeadRevealed(head_revealed_,false);
  }
  void SetRailPresentation(bool enabled,bool dark,const std::u16string& label) {
    if (!enabled) rail_->EndDrag();
    rail_->SetEnabled(enabled);
    rail_->SetCanProcessEventsWithinSubtree(enabled);
    rail_->SetPresentation(dark,label);
  }
  bool ContainsWebPoint(gfx::Point point) const {
    if (!clip_->bounds().Contains(point)) return false;
    views::View::ConvertPointToTarget(this,clip_,&point);
    return web_->bounds().Contains(point);
  }
 protected:
  void Layout(PassKey) override {
    // A ratio viewport is committed once at the animation endpoint. Until then
    // only the native origin moves, sharing the ordinary page's hit mapping.
    if (!top_clearance_.is_animating() && !views::IsPenSelectionHandleActive())
      head_viewport_top_=ratio_ && !fixed_top_ && head_revealed_ ? top_ : 0;
    const int right_inset=PageToolsRightInset();
    const int visible_height=std::max(0,height()-viewport_top());
    const auto g=PageCanvasBounds(width(),visible_height,ratio_,pan_,fit_,right_inset);
    pan_=std::clamp(pan_,0,g.max_pan);
    canvas_origin_y_=g.y;
    const int clip_top=fixed_top_?viewport_top():0;
    clip_->SetBounds(0,clip_top,g.clip_width,std::max(0,height()-clip_top));
    // NativeViewHost derives its Aura clip from the parent Views bounds. A
    // pan changes only the native origin, not the renderer's viewport size.
    const int origin=views::IsPenSelectionHandleActive()?web_->y():page_origin_y();
    web_->SetBounds(g.x,origin,g.width,g.height);
    const int edge_top=pen_tools_edge_top(width(),height());
    const int edge_height=pen_tools_edge_height(width(),height());
    const ScreenSafety safety{width(),height(),
        base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display")};
    auto rail=PageCanvasRailBounds(safety,g.rail,right_inset);
    const int rail_end=rail.y+rail.height;
    rail.y=std::max(rail.y,viewport_top());
    rail.height=std::max(0,rail_end-rail.y);
    rail_->SetBounds(rail.x,rail.y,rail.width,rail.height);
    rail_->SetVisible(g.max_pan>0 && rail.width>0 && rail.height>=2);
    rail_->Update(visible_height,g.max_pan,pan_);
    marker_->SetBounds(std::max(0,pen_tools_edge_marker(width(),height(),right_inset)),
                       edge_top,3,edge_height);
    LayoutSuperclass<views::View>(this);
    NotifyDockedBounds();
  }
 private:
  void CommitHeadClearance() {
    if (views::IsPenSelectionHandleActive()) return;
    const int top=ratio_ && !fixed_top_ && head_revealed_ ? top_ : 0;
    if (head_viewport_top_==top) return;
    head_viewport_top_=top;
    InvalidateLayout();
  }
  void ApplyTopClearance() {
    if (!fixed_top_ && !views::IsPenSelectionHandleActive()) {
      web_->SetPosition(gfx::Point(web_->x(),page_origin_y()));
      NotifyDockedBounds();
    }
  }
  void NotifyDockedBounds() {
    if (keyboard_docked_) docked_bounds_changed_.Run(web_->GetBoundsInScreen());
  }
  void AnimationProgressed(const gfx::Animation*) override { ApplyTopClearance(); }
  void AnimationEnded(const gfx::Animation*) override {
    CommitHeadClearance();
    ApplyTopClearance();
  }

  void SetPan(int offset) {
    if (views::IsPenSelectionHandleActive()) return;
    const int visible_height=std::max(0,height()-viewport_top());
    const auto g=PageCanvasBounds(width(),visible_height,ratio_,offset,fit_,PageToolsRightInset());
    offset=std::clamp(offset,0,g.max_pan);
    if (pan_==offset) return;
    pan_=offset;
    canvas_origin_y_=g.y;
    web_->SetPosition(gfx::Point(g.x,page_origin_y()));
    rail_->Update(visible_height,g.max_pan,pan_);
  }
  raw_ptr<views::View> clip_;
  raw_ptr<views::WebView> web_;
  raw_ptr<PageCanvasRail> rail_;
  raw_ptr<views::View> marker_;
  int ratio_=0,pan_=0,top_=0;
  int canvas_origin_y_=0,head_viewport_top_=0;
  bool fit_=false;
  bool head_revealed_=false;
  bool keyboard_docked_=false;
  bool fixed_top_;
  base::RepeatingCallback<void(const gfx::Rect&)> docked_bounds_changed_;
  gfx::SlideAnimation top_clearance_{this};
};
BEGIN_METADATA(PageCanvasView)
END_METADATA
namespace {
gfx::Rect Rect(UiRect rectangle) { return {rectangle.x, rectangle.y, rectangle.width, rectangle.height}; }
class DismissButton final : public views::Button {
  METADATA_HEADER(DismissButton, views::Button)
 public:
  explicit DismissButton(PressedCallback callback) : views::Button(std::move(callback)) {
    // Aura consults layered Views before descending into embedded native windows.
    SetPaintToLayer();
    layer()->SetFillsBoundsOpaquely(false);
  }
  ~DismissButton() override = default;
};
BEGIN_METADATA(DismissButton)
END_METADATA
class ChromeLayout final : public views::LayoutManager {
 public:
  ChromeLayout(views::View* toolbar, CapsuleAddressField* address, PermissionStatusButton* permission,
      const std::array<raw_ptr<views::View>, 6>& buttons, PageCanvasView* web,
      views::ProgressBar* progress, views::Button* dismiss, views::ScrollView* tabs,views::View* internal,
      views::View* header, views::View* dialog, views::View* capture, views::View* chooser, views::View* indicator, views::View* recovery, views::View* audio_notice, const Panel* panel,
      const CapsuleState* capsule, const bool* can_forward, const bool* dark,
      const bool* fullscreen,const int* navigation_height,base::RepeatingClosure sync_scroll_tail);
  ~ChromeLayout() override;
  void Layout(views::View* host) override {
    const auto metrics = address_->MeasureAddress();
    const bool visible = toolbar_->GetVisible();
    const auto capsule = CapsuleBounds(host->width(),host->height(),capsule_->progress(),
        metrics.domain,metrics.body,metrics.scheme,*can_forward_,visible,rounded_,*panel_==Panel::kTabs,
        UsesLargeNavigation(host->width(),host->height(),tall_display_),*navigation_height_,
        metrics.compact_domain,host->height()>host->width());
    auto geometry = Geometry(host->width(),host->height(),visible);
    geometry.rounded=rounded_;
    geometry.toolbar_height = capsule.panel_top;
    const bool moved = last_capsule_.x!=capsule.capsule.x || last_capsule_.y!=capsule.capsule.y ||
        last_capsule_.width!=capsule.capsule.width || last_capsule_.height!=capsule.capsule.height;
    if(moved){
      const int bottom=std::max(last_capsule_.y+last_capsule_.height,
          capsule.capsule.y+capsule.capsule.height)+4;
      host->SchedulePaintInRect(gfx::Rect(0,0,host->width(),std::min(host->height(),bottom)));
      last_capsule_=capsule.capsule;
    }
    toolbar_->SetBoundsRect(Rect(capsule.capsule));
    if (toolbar_->layer()) {
      toolbar_->layer()->SetRoundedCornerRadius(gfx::RoundedCornersF(capsule.capsule.height/2.f));
      toolbar_->layer()->SetOpacity(CapsuleBackplateOpacity(*dark_,capsule.compact_blend));
    }
    address_->SetBoundsRect(Rect(capsule.address));
    address_->SetPresentation(*dark_,capsule_->progress(),capsule.optional,capsule.scheme_allowed,
        capsule_->CanEditAddress());
    permission_->SetVisible(false);
    address_->SetVisible(toolbar_->GetVisible());
    const std::array<UiRect,6> slots = {capsule.back,capsule.forward,capsule.tabs,capsule.new_tab,
        capsule.reload,capsule.menu};
    for (int index = 0; index < static_cast<int>(slots.size()); ++index) {
      buttons_[index]->SetBoundsRect(Rect(slots[index]));
      const bool show = visible && capsule_->progress() < .999 && slots[index].width > 0 &&
          (index != 1 || *can_forward_);
      buttons_[index]->SetVisible(show);
      buttons_[index]->SetCanProcessEventsWithinSubtree(show);
      if (buttons_[index]->layer()) {
        buttons_[index]->layer()->SetOpacity(index >= 4 ? capsule.optional : 1-capsule_->progress());
        buttons_[index]->layer()->SetRoundedCornerRadius(gfx::RoundedCornersF(slots[index].height/2.f));
      }
    }
    web_->SetCapsuleClearance(CommitPageViewportTop(web_->capsule_clearance(),host->height(),
        visible,*fullscreen_,views::IsPenSelectionHandleActive(),*capsule_,capsule));
    web_->SetBoundsRect(host->GetLocalBounds());
    sync_scroll_tail_.Run();
    internal_->SetBoundsRect(host->GetLocalBounds());
    recovery_->SetBoundsRect(host->GetLocalBounds());
    progress_->SetBoundsRect(Rect(capsule.progress));
    dismiss_->SetBoundsRect(host->GetLocalBounds());
    // ClosePanel clears the logical panel before its layers finish fading. Do
    // not lay out those outgoing layers as a different panel during the fade.
    if (*panel_ != Panel::kNone) {
      auto bounds = *panel_ == Panel::kTabs ? geometry.Panel(true) :
          *panel_ == Panel::kMenu ? geometry.Panel(false) : geometry.Content();
      if (tall_display_ && geometry.portrait && *panel_==Panel::kTabs) {
        bounds={0,capsule.panel_top,host->width(),std::max(0,host->height()-capsule.panel_top)};
      }
      if (*panel_ == Panel::kMenu) bounds.x = host->width()-bounds.x-bounds.width;
      // A portrait menu ends below its last control instead of leaving an
      // empty band; the ScrollView border adds one pixel on each edge.
      if (*panel_ == Panel::kMenu && geometry.portrait && tabs_->contents())
        bounds.height=std::min(bounds.height,tabs_->contents()->GetPreferredSize().height()+2);
      if (*panel_ == Panel::kPageTools) {
        const auto safe=PageToolsBounds({host->width(),host->height(),rounded_},tall_display_,*navigation_height_);
        bounds={safe.x,safe.y,safe.width,safe.height};
      }
      // Matches the header's back button (one touch target, RebuildPanel).
      const int header_height=std::min(bounds.height, PanelHeader(*panel_) ?
          UiTouch(UiScale(*navigation_height_,host->width(),host->height())) : 0);
      header_->SetBounds(bounds.x,bounds.y,bounds.width,header_height);
      tabs_->SetBounds(bounds.x,bounds.y+header_height,bounds.width,bounds.height-header_height);
    }
    dialog_->SetBounds(0,0,host->width(),host->height());
    capture_->SetBounds(0,0,host->width(),host->height());
    chooser_->SetBoundsRect(host->GetLocalBounds());
    audio_notice_->SetBounds(0, 0, host->width(), host->height());
    int badge_width = std::max(0, std::min(280, host->width() - 16));
    indicator_->SetBoundsRect(Rect(ScreenSafety{host->width(),host->height(),rounded_}.Fit(UiRect{
        host->width()-badge_width-8,std::max(geometry.toolbar_height+8,host->height()-68),badge_width,36})));
  }
  gfx::Size GetPreferredSize(const views::View* host) const override { return host->size(); }
  gfx::Size GetPreferredSize(const views::View* host, const views::SizeBounds&) const override { return host->size(); }
 private:
  raw_ptr<views::View> toolbar_;
  raw_ptr<CapsuleAddressField> address_;
  raw_ptr<PermissionStatusButton> permission_;
  std::array<raw_ptr<views::View>, 6> buttons_;
  raw_ptr<PageCanvasView> web_;
  raw_ptr<views::ProgressBar> progress_;
  raw_ptr<views::Button> dismiss_;
  raw_ptr<views::ScrollView> tabs_;
  raw_ptr<views::View> internal_;
  raw_ptr<views::View> header_;
  raw_ptr<views::View> dialog_;
  raw_ptr<views::View> capture_;
  raw_ptr<views::View> chooser_;
  raw_ptr<views::View> audio_notice_;
  raw_ptr<views::View> indicator_;
  raw_ptr<views::View> recovery_;
  raw_ptr<const Panel> panel_;
  raw_ptr<const CapsuleState> capsule_;
  raw_ptr<const bool> can_forward_, dark_;
  raw_ptr<const bool> fullscreen_;
  base::RepeatingClosure sync_scroll_tail_;
  UiRect last_capsule_{};
  const bool rounded_=base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display");
  const bool tall_display_=base::CommandLine::ForCurrentProcess()->HasSwitch("pen-tall-display-ui");
  raw_ptr<const int> navigation_height_;
};
ChromeLayout::ChromeLayout(views::View* toolbar, CapsuleAddressField* address, PermissionStatusButton* permission,
    const std::array<raw_ptr<views::View>, 6>& buttons, PageCanvasView* web,
    views::ProgressBar* progress, views::Button* dismiss, views::ScrollView* tabs,views::View* internal,
    views::View* header, views::View* dialog, views::View* capture, views::View* chooser, views::View* indicator, views::View* recovery, views::View* audio_notice, const Panel* panel,
    const CapsuleState* capsule, const bool* can_forward, const bool* dark,
    const bool* fullscreen,const int* navigation_height,base::RepeatingClosure sync_scroll_tail)
    : toolbar_(toolbar), address_(address), permission_(permission), buttons_(buttons), web_(web),
      progress_(progress), dismiss_(dismiss), tabs_(tabs), internal_(internal), header_(header), dialog_(dialog), capture_(capture), chooser_(chooser), audio_notice_(audio_notice), indicator_(indicator), recovery_(recovery), panel_(panel),capsule_(capsule),can_forward_(can_forward),dark_(dark),fullscreen_(fullscreen),
      sync_scroll_tail_(std::move(sync_scroll_tail)),navigation_height_(navigation_height) {}
ChromeLayout::~ChromeLayout() = default;
void Icon(views::ImageButton* button, const gfx::VectorIcon& icon, SkColor color,
          int size=base::CommandLine::ForCurrentProcess()->HasSwitch("pen-tall-display-ui")?30:20) {
  button->SetImageModel(views::Button::STATE_NORMAL, ui::ImageModel::FromVectorIcon(icon, color, size));
  button->SetImageModel(views::Button::STATE_DISABLED, ui::ImageModel::FromVectorIcon(icon, SkColorSetRGB(128,128,128), size));
}
class TabMenuRow : public views::View {
  METADATA_HEADER(TabMenuRow, views::View)

 public:
  TabMenuRow(int64_t id, base::RepeatingClosure select, base::RepeatingClosure close)
      : id(id) {
    auto* layout = SetLayoutManager(std::make_unique<views::BoxLayout>(
        views::BoxLayout::Orientation::kHorizontal));
    select_ = AddChildView(std::make_unique<views::MdTextButton>(std::move(select), u""));
    select_->SetCornerRadius(8);
    select_->SetStrokeColorOverrideDeprecated(SK_ColorTRANSPARENT);
    select_->SetHorizontalAlignment(gfx::ALIGN_LEFT);
    layout->SetFlexForView(select_, 1);
    close_ = AddChildView(std::make_unique<views::ImageButton>(std::move(close)));
    close_->SetPreferredSize(gfx::Size(48, 56));
    close_->SetImageHorizontalAlignment(views::ImageButton::ALIGN_CENTER);
    close_->SetImageVerticalAlignment(views::ImageButton::ALIGN_MIDDLE);
  }
  void Update(const StoredTab& tab, bool dark, const std::u16string& close_label, double scale) {
    const auto& title = tab.title.empty() ? tab.url : tab.title;
    if (title_ != title) {
      title_ = title;
      select_->SetText(base::UTF8ToUTF16(title));
    }
    if (close_->GetTooltipText() != close_label) close_->SetTooltipText(close_label);
    if (dark_ == dark && active_ == tab.active && scale_ == scale) return;
    dark_ = dark;
    active_ = tab.active;
    scale_ = scale;
    // Chrome palette cards (as the internal pages); the current tab is the
    // accent-tinted card with accent bold text, like a checked option.
    const auto palette = ChromePalette(dark);
    const SkColor color = tab.active ? palette.accent_soft : palette.card;
    const SkColor text = tab.active ? palette.accent_text : palette.text;
    SetBackground(views::CreateRoundedRectBackground(color, 14));
    select_->SetBgColorOverrideDeprecated(color);
    select_->SetEnabledTextColors(text);
    select_->SetCornerRadius(14);
    select_->SetCustomPadding(gfx::Insets::TLBR(0, 16, 0, 4));
    SetChromeButtonFont(select_, ChromeFont(scale, 17, tab.active));
    Icon(close_, vector_icons::kCloseIcon, tab.active ? palette.accent_text : palette.muted);
  }
  const int64_t id;
 private:
  raw_ptr<views::MdTextButton> select_ = nullptr;
  raw_ptr<views::ImageButton> close_ = nullptr;
  std::string title_;
  std::optional<bool> dark_, active_;
  std::optional<double> scale_;
};
BEGIN_METADATA(TabMenuRow)
END_METADATA
}  // namespace
Window::Window(content::BrowserContext* context, const gfx::Size& size, BrowserSnapshot state,
    std::shared_ptr<BrowserStore> store, scoped_refptr<base::SequencedTaskRunner> io)
    : state_(std::move(state)), store_(std::move(store)), io_(std::move(io)), context_(context) {
  dark_ = Preference(state_.global, "ui_theme") == "dark";
  if (!RestoreTabsRequested(state_.profile.settings,
      base::CommandLine::ForCurrentProcess()->HasSwitch("pen-resume-session"))) {
    if (!state_.tabs.empty()) ++close_epoch_;
    state_.tabs.clear();
  }
  if (state_.tabs.empty()) {
    StoredTab tab;
    tab.id = state_.next_tab_id++;
    tab.url = Home();
    tab.active = true;
    state_.tabs.push_back(std::move(tab));
  }
  for (size_t i = 0; i < state_.tabs.size(); ++i) if (state_.tabs[i].active) active_tab_ = i;
  auto root = std::make_unique<views::View>();
  root_ = root.get();
  auto* toolbar = root->AddChildView(std::make_unique<views::View>());
  toolbar_ = toolbar;
  SkColor background = dark_ ? SkColorSetRGB(41,42,45) : SkColorSetRGB(241,243,244);
  SkColor foreground = dark_ ? SkColorSetRGB(232,234,237) : SkColorSetRGB(32,33,36);
  root->SetBackground(views::CreateSolidBackground(background));
  StyleCapsuleSurface(toolbar,dark_);
  toolbar->SetCanProcessEventsWithinSubtree(false);
  toolbar_presentation_.hidden=base::CommandLine::ForCurrentProcess()->HasSwitch("pen-hide-toolbar");
  toolbar->SetVisible(!base::CommandLine::ForCurrentProcess()->HasSwitch("pen-hide-toolbar"));
  const bool large_navigation=UsesLargeNavigation(size.width(),size.height(),
      base::CommandLine::ForCurrentProcess()->HasSwitch("pen-tall-display-ui"));
  int dpi=0;
  if (!base::StringToInt(base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII(
          "pen-navigation-dpi"),&dpi)) dpi=0;
  navigation_height_=NavigationHeightForDpi(dpi,large_navigation);
  portrait_navigation_=size.height()>size.width();
  if (portrait_navigation_) {
    toolbar_presentation_.style=ToolbarMode::kExpanded;
    capsule_.SetExpanded(true);
    capsule_.SnapToTarget();
  }
  address_ = root->AddChildView(std::make_unique<CapsuleAddressField>(base::BindRepeating(
      &Window::ExpandCapsuleManually,base::Unretained(this)),navigation_height_));
  address_->SetController(this);
  address_->SetAccessibleName(Text("address"));
  address_->SetTextInputType(ui::TEXT_INPUT_TYPE_URL);
  StyleChromeTextfield(address_, dark_);
  address_->SetBackgroundColor(SK_ColorTRANSPARENT);
  address_->SetBorder(views::CreateEmptyBorder(0));
  address_->layer()->SetFillsBoundsOpaquely(false);
  address_->layer()->SetRoundedCornerRadius(gfx::RoundedCornersF(8));
  address_->layer()->SetMasksToBounds(true);
  permission_button_ = root->AddChildView(std::make_unique<PermissionStatusButton>(
      base::BindRepeating(&Window::OpenPermissions,base::Unretained(this))));
  back_ = root->AddChildView(std::make_unique<ToolButton>(base::BindRepeating(
      &Window::NavigateChrome,base::Unretained(this),false),navigation_height_));
  forward_ = root->AddChildView(std::make_unique<ToolButton>(base::BindRepeating(
      &Window::NavigateChrome,base::Unretained(this),true),navigation_height_));
  tabs_button_ = root->AddChildView(std::make_unique<ToolButton>(
      base::BindRepeating(&Window::ToggleTabs, base::Unretained(this)),navigation_height_));
  tabs_new_button_ = root->AddChildView(std::make_unique<ToolButton>(
      base::BindRepeating(&Window::NewTab, weak_factory_.GetWeakPtr()),navigation_height_));
  action_ = root->AddChildView(std::make_unique<ToolButton>(base::BindRepeating(
      [](Window* window) {
        if (window->InternalPageVisible()) {
          if (!window->DisplaysScrollablePage()) return;
          window->CancelToolbarVisibility();
          if (window->internal_contents_->IsLoading()) window->internal_contents_->Stop();
          else window->RebuildPanel();
        }
        else if (window->contents_->IsLoading()) window->contents_->Stop();
        else window->contents_->GetController().Reload(content::ReloadType::NORMAL, false);
      }, base::Unretained(this)),navigation_height_));
  more_ = root->AddChildView(std::make_unique<ToolButton>(base::BindRepeating(
      [](Window* window) {
        if (window->panel_==Panel::kMenu) window->DismissPanel();
        else window->ShowPanel(Panel::kMenu);
      }, base::Unretained(this)),navigation_height_));
  more_->SetID(kUpdateMoreControlId);
  update_notice_dot_ = more_->AddChildView(std::make_unique<views::View>());
  update_notice_dot_->SetCanProcessEventsWithinSubtree(false);
  update_notice_dot_->SetVisible(false);
  for (views::ImageButton* button : {back_.get(), forward_.get(), static_cast<views::ImageButton*>(action_.get()),
        static_cast<views::ImageButton*>(tabs_button_.get()), static_cast<views::ImageButton*>(tabs_new_button_.get()),
        static_cast<views::ImageButton*>(more_.get())}) {
    StyleCapsuleSurface(button,dark_,button==back_ || button==forward_ || button==tabs_button_ || button==tabs_new_button_);
    button->SetImageHorizontalAlignment(views::ImageButton::ALIGN_CENTER);
    button->SetImageVerticalAlignment(views::ImageButton::ALIGN_MIDDLE);
  }
  back_->SetTooltipText(Text("back"));
  forward_->SetTooltipText(Text("forward"));
  tabs_button_->SetTooltipText(Text("tabs"));
  Icon(back_, vector_icons::kArrowBackIcon, foreground,navigation_height_/2);
  Icon(forward_, vector_icons::kArrowForwardIcon, foreground,navigation_height_/2);
  page_canvas_ = root->AddChildView(std::make_unique<PageCanvasView>(context,
      base::BindRepeating([](base::WeakPtr<Window> window,const gfx::Rect& bounds) {
        if (window && window->keyboard_) window->keyboard_->UpdateDockedInsets(bounds);
      },weak_factory_.GetWeakPtr()),portrait_navigation_));
  web_view_ = page_canvas_->web();
  internal_view_=root->AddChildView(std::make_unique<views::WebView>(context));
  internal_view_->SetVisible(false);
  recovery_host_ = root->AddChildView(std::make_unique<views::View>());
  recovery_host_->SetLayoutManager(std::make_unique<views::FillLayout>());
  recovery_host_->SetPaintToLayer();
  recovery_host_->layer()->SetFillsBoundsOpaquely(true);
  recovery_host_->SetVisible(false);
  progress_ = root->AddChildView(std::make_unique<views::ProgressBar>());
  StylePageProgress(progress_);
  dismiss_ = root->AddChildView(std::make_unique<DismissButton>(base::BindRepeating(&Window::DismissPanel, base::Unretained(this))));
  dismiss_->SetAccessibleName(Text("dismiss_tabs"));
  dismiss_->SetVisible(false);
  tabs_scroll_ = root->AddChildView(std::make_unique<views::ScrollView>(views::ScrollView::ScrollWithLayers::kEnabled));
  update_scroll_subscription_ = tabs_scroll_->AddContentsScrolledCallback(
      base::BindRepeating([](base::WeakPtr<Window> window) {
        if (!window) return;
        window->UpdateVisibleTabRows();
        window->LogUpdateUi();
      }, weak_factory_.GetWeakPtr()));
  // The viewport is layered already; its inset border/background must also
  // paint above the embedded WebView instead of leaving a one-pixel seam.
  tabs_scroll_->SetPaintToLayer();
  tabs_scroll_->layer()->SetFillsBoundsOpaquely(false);
  tabs_scroll_->layer()->SetRoundedCornerRadius(gfx::RoundedCornersF(10));
  // Clip the layered viewport without an extra full-panel render surface.
  tabs_scroll_->layer()->SetIsFastRoundedCorner(true);
  tabs_scroll_->layer()->SetMasksToBounds(true);
  tabs_scroll_->SetBackgroundColor(background);
  tabs_scroll_->SetViewportRoundedCornerRadius(gfx::RoundedCornersF(10));
  tabs_scroll_->SetHorizontalScrollBarMode(views::ScrollView::ScrollBarMode::kDisabled);
  tabs_scroll_->SetVerticalScrollBarMode(views::ScrollView::ScrollBarMode::kHiddenButEnabled);
  tabs_scroll_->SetUseContentsPreferredSize(true);
  tabs_scroll_->SetBorder(views::CreateRoundedRectBorder(1, 10, ChromeOutlineColor(dark_)));
  tabs_scroll_->SetVisible(false);
  panel_header_ = root->AddChildView(std::make_unique<views::View>());
  panel_header_->SetPaintToLayer();
  panel_header_->layer()->SetFillsBoundsOpaquely(true);
  panel_header_->SetVisible(false);
  capture_indicator_=root->AddChildView(std::make_unique<views::MdTextButton>(base::BindRepeating(
      [](Window* window) {
        static_cast<BrowserContext*>(window->context_.get())->capture_permissions().RevokeAll();
        window->capture_prompt_->Cancel();
      }, base::Unretained(this)), Text("capture_active_stop")));
  capture_indicator_->SetPaintToLayer();
  capture_indicator_->layer()->SetFillsBoundsOpaquely(false);
  capture_indicator_->SetBackground(views::CreateRoundedRectBackground(SkColorSetRGB(252,232,230), 8));
  capture_indicator_->SetVisible(false);
  page_audio_popup_ = root->AddChildView(std::make_unique<DismissButton>(base::BindRepeating(
      &Window::ClosePageToolsAudio,weak_factory_.GetWeakPtr())));
  page_audio_popup_->SetVisible(false);
  page_audio_devices_=page_audio_popup_->AddChildView(std::make_unique<views::ScrollView>(
      views::ScrollView::ScrollWithLayers::kEnabled));
  page_audio_devices_->SetHorizontalScrollBarMode(views::ScrollView::ScrollBarMode::kDisabled);
  page_audio_devices_->SetVerticalScrollBarMode(views::ScrollView::ScrollBarMode::kHiddenButEnabled);
  page_audio_devices_->SetUseContentsPreferredSize(true);
  dialogs_=root->AddChildView(std::make_unique<WebDialogView>(this));
  capture_prompt_=root->AddChildView(std::make_unique<CapturePrompt>(this));
  file_chooser_=root->AddChildView(std::make_unique<FileChooserView>(this));
  root->SetLayoutManager(std::make_unique<ChromeLayout>(toolbar, address_, permission_button_,
      std::array<raw_ptr<views::View>,6>{back_, forward_, tabs_button_, tabs_new_button_, action_, more_}, page_canvas_, progress_, dismiss_, tabs_scroll_, internal_view_, panel_header_, dialogs_, capture_prompt_, file_chooser_, capture_indicator_, recovery_host_, page_audio_popup_, &panel_, &capsule_, &capsule_forward_, &dark_,&fullscreen_,
      &navigation_height_,base::BindRepeating(&Window::SyncPageScrollTail,weak_factory_.GetWeakPtr())));
  // Layered chrome is above the embedded native WebView, but the shared scrim
  // stays below it so it never paints an opaque strip behind the capsule.
  root->ReorderChildView(page_canvas_,0);
  root->ReorderChildView(recovery_host_,1);
  root->ReorderChildView(internal_view_,2);
  root->ReorderChildView(dismiss_,3);
  delegate_ = std::make_unique<views::WidgetDelegate>();
  delegate_->SetContentsView(std::move(root));
  widget_ = std::make_unique<views::Widget>();
  views::Widget::InitParams params(views::Widget::InitParams::CLIENT_OWNS_WIDGET);
  params.type = views::Widget::InitParams::TYPE_WINDOW_FRAMELESS;
  params.bounds = gfx::Rect(size);
  params.delegate = delegate_.get();
  params.wm_class_name = "pen_browser";
  params.wm_class_class = "pen_browser";
  widget_->Init(std::move(params));
  widget_->SetColorModeOverride(dark_ ? ui::ColorProviderKey::ColorMode::kDark : ui::ColorProviderKey::ColorMode::kLight);
  widget_->AddObserver(this);
  widget_->Show();
  selection_handle_subscription_=views::ObservePenSelectionHandle(
      base::BindRepeating(&Window::SelectionHandleChanged,weak_factory_.GetWeakPtr()));
  widget_->GetNativeWindow()->AddPreTargetHandler(this);
  const auto& command = *base::CommandLine::ForCurrentProcess();
  if (command.HasSwitch("pen-runtime") &&
      command.GetSwitchValueASCII("alsa-output-device") == "default" &&
      command.GetSwitchValueASCII("pen-audio-library") == "firmware") {
    audio_routes_ = std::make_unique<AudioRoutes>(Workdir(),AudioGainPercent(state_.global),
        base::BindRepeating(&Window::AudioRoutesChanged, weak_factory_.GetWeakPtr()));
  }
  auto& permissions = static_cast<BrowserContext*>(context_.get())->capture_permissions();
  capture_sessions_ = std::make_unique<CaptureSessions>(&permissions,
      base::BindRepeating(&Window::UpdateCaptureIndicator, weak_factory_.GetWeakPtr()),
      base::BindRepeating([](base::WeakPtr<Window> window) {
        if (!window) return;
        LOG(INFO) << "Pen capture host authority lost";
        static_cast<BrowserContext*>(window->context_.get())->capture_permissions().RevokeAll();
        window->capture_prompt_->Cancel();
      }, weak_factory_.GetWeakPtr()));
  static_cast<BrowserContext*>(context_.get())->capture_permissions().SetPrompt(base::BindRepeating(
      [](base::WeakPtr<Window> window, content::RenderFrameHost* frame,
          bool audio, bool video, base::OnceCallback<void(bool)> callback) {
        if (!window) { std::move(callback).Run(false); return; }
        window->capture_prompt_->Show(frame, audio, video, std::move(callback));
      }, weak_factory_.GetWeakPtr()));
  permissions.SetPolicy(base::BindRepeating([](base::WeakPtr<Window> window, bool consume) {
    return window && window->capture_sessions_->Admit(consume);
  }, weak_factory_.GetWeakPtr()), base::BindRepeating([](base::WeakPtr<Window> window, content::RenderFrameHost* frame) {
    if (window) window->capture_sessions_->Revoke(frame);
  }, weak_factory_.GetWeakPtr()), capture_sessions_->Mask());
  permissions.SetUiChanged(base::BindRepeating(&Window::UpdatePermissionStatus,weak_factory_.GetWeakPtr()));
  CreateContents();
  ApplyPreferences(false);
  // Restore navigation entries without fetching the old active URL when the
  // caller supplied an explicit destination. MainParts loads that URL next.
  RestoreTab(base::CommandLine::ForCurrentProcess()->GetArgs().empty());
  ConfigureDownloads();
  UpdateToolbar();
  UpdatePermissionStatus();
  const auto performance=PerformanceText({PreferenceEnabled(state_.global,"release_npu_memory"),
      Preference(state_.global,"background_mode")=="freeze"?BackgroundMode::kFreeze:
      Preference(state_.global,"background_mode")=="slow"?BackgroundMode::kSlow:BackgroundMode::kClose});
  io_->PostTask(FROM_HERE,base::BindOnce([](std::string directory,std::string value) {
    WriteSessionFile(directory,"performance-preferences.v1",value);
  },Workdir(),performance));
  performance_timer_.Start(FROM_HERE,base::Milliseconds(500),this,&Window::PollPerformance);
  if (const char* ipc=std::getenv("XDG_RUNTIME_DIR");ipc && ipc[0]=='/') {
    io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](base::FilePath path) {
      int rate=0;
      std::string value;
      if(!base::ReadFileToStringWithMaxSize(path.AppendASCII("display-rate-millihz"),&value,8) ||
         !base::StringToInt(value,&rate) || rate<1000 || rate>1000000)return 0;
      return rate;
    },base::FilePath(ipc)),base::BindOnce([](base::WeakPtr<Window> window,int rate) {
      if(!window || !rate || window->closing_ || window->exiting_)return;
      window->display_refresh_millihz_=rate;
      if(window->panel_==Panel::kAppearance)window->RebuildPanel();
    },weak_factory_.GetWeakPtr()));
  }
  SetExtensionBrowserOpenURLCallback(base::BindRepeating(
      [](base::WeakPtr<Window> window, content::BrowserContext* context, const GURL& url) {
        return window && context == window->context_.get() && window->OpenExtensionURL(url);
      }, weak_factory_.GetWeakPtr()));
  SetPenExtensionActionDelegate(context_.get(), weak_factory_.GetWeakPtr());
  SetExtensionTabApiDelegate(context_.get(), base::BindRepeating(
      [](base::WeakPtr<Window> window, ExtensionTabCommand command, ExtensionTabCallback done) {
        if (!window) { std::move(done).Run(base::unexpected("Browser window closed")); return; }
        window->RunExtensionTabCommand(std::move(command), std::move(done));
      }, weak_factory_.GetWeakPtr()));
  extension_tab_events_ready_ = true;
  NotifyExtensionTabsChanged();
  SetPenExtensionPermissionPromptCallback(context_.get(), base::BindRepeating(
      [](base::WeakPtr<Window> window, content::BrowserContext* context,
          PenExtensionPermissionPrompt prompt, base::OnceCallback<void(bool)> done) {
        if (!window || context != window->context_.get() || window->closing_ ||
            window->exiting_ || window->pending_restart_) {
          std::move(done).Run(false); return;
        }
        if (!window->extension_permission_prompt_)
          window->extension_permission_prompt_ = std::make_unique<ExtensionPermissionPrompt>();
        window->extension_permission_prompt_->Show(window->widget_.get(), context,
            prompt.extension_id, prompt.warnings, std::move(done));
      }, weak_factory_.GetWeakPtr()));
  content::GpuDataManager::GetInstance()->AddObserver(this);
  announcements_ = std::make_unique<Announcements>(
      base::BindRepeating(&Window::OnAnnouncementsChanged, weak_factory_.GetWeakPtr()),
      static_cast<BrowserContext*>(context_.get())->proxy_config());
  base::FilePath executable;
  if (base::PathService::Get(base::FILE_EXE, &executable)) {
    update_controller_ = std::make_unique<UpdateController>(
        base::CommandLine::ForCurrentProcess()->GetSwitchValuePath("pen-workdir"),
        executable.DirName().DirName(), io_,
        base::BindRepeating(&Window::OnUpdateChanged, weak_factory_.GetWeakPtr()),
        static_cast<BrowserContext*>(context_.get())->proxy_config());
    ConfigureDiagnostics();
  }
  RequestRendererPresentation();
  orientation_=std::make_unique<OrientationClient>(io_,
      base::BindRepeating([](base::WeakPtr<Window> window,const pen_orientation_state& state) {
        return window && window->ApplyOrientation(state);
      },weak_factory_.GetWeakPtr()),
      base::BindRepeating([](base::WeakPtr<Window> window) {
        return !window || (window->keyboard_ &&
            (window->keyboard_->IsLocalOpen() || window->keyboard_->IsSystemOpen()));
      },weak_factory_.GetWeakPtr()));
  portal_=std::make_unique<Portal>(base::BindRepeating(&Window::PortalChanged,weak_factory_.GetWeakPtr()));
  portal_->SetEnabled(PreferenceEnabled(state_.profile.settings,"captive_portal_detection"));
}
bool Window::ApplyOrientation(const pen_orientation_state& state) {
  if(closing_ || exiting_ || pending_restart_)return false;
  const auto& geometry=state.geometry;
  if(!orientation_geometry_ || *orientation_geometry_!=geometry) {
    orientation_geometry_=geometry;
    CancelToolbarVisibility();contacts_.clear();
    portrait_navigation_=geometry.height>geometry.width;
    int dpi=0;
    base::StringToInt(base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("pen-navigation-dpi"),&dpi);
    navigation_height_=NavigationHeightForDpi(dpi,UsesLargeNavigation(geometry.width,geometry.height,
        base::CommandLine::ForCurrentProcess()->HasSwitch("pen-tall-display-ui")));
    address_->SetNavigationHeight(navigation_height_);
    const SkColor foreground=dark_?SkColorSetRGB(232,234,237):SkColorSetRGB(32,33,36);
    for(auto* button:std::array<views::View*,6>{back_.get(),forward_.get(),tabs_button_.get(),
        tabs_new_button_.get(),action_.get(),more_.get()})
      static_cast<ToolButton*>(button)->SetNavigationHeight(navigation_height_);
    Icon(back_,vector_icons::kArrowBackIcon,foreground,navigation_height_/2);
    Icon(forward_,vector_icons::kArrowForwardIcon,foreground,navigation_height_/2);
    page_canvas_->SetPortraitNavigation(portrait_navigation_);
    if(portrait_navigation_) {
      capsule_.SetExpanded(true);capsule_.SetProgress(0);
      toolbar_presentation_.style=ToolbarMode::kExpanded;
    }
    if(keyboard_)keyboard_->GeometryChanged();
    keyboard_input_region_=gfx::Rect(-1,-1,0,0);
    root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();UpdateToolbar();
    ScheduleGeometryLayout();
  }
  // Menu sheet and internal pages are laid out from the screen size and UI scale.
  if(panel_==Panel::kRotation || panel_==Panel::kPageTools || panel_==Panel::kMenu ||
     (internal_view_ && internal_view_->GetVisible() && panel_!=Panel::kEdit && panel_!=Panel::kConfirm))RebuildPanel();
  if(!orientation_calibration_prompted_ && state.automatic && state.sensor==PEN_ORIENT_OK &&
     state.reason==PEN_ORIENT_CALIBRATION_REQUIRED && state.phase==PEN_ORIENT_IDLE &&
     panel_==Panel::kNone && !fullscreen_ && widget_->IsActive() &&
     !(keyboard_ && (keyboard_->IsLocalOpen() || keyboard_->IsSystemOpen()))) {
    orientation_calibration_prompted_=true;ShowPanel(Panel::kRotation);
  }
  PublishGesturePolicy();
  return true;
}
void Window::OnWidgetBoundsChanged(views::Widget*,const gfx::Rect&) {
  if(closing_ || exiting_ || !page_canvas_)return;
  if(keyboard_)keyboard_->SetLocalLandscape(KeyboardLandscapeInPortrait());
  root_->InvalidateLayout();
  ScheduleGeometryLayout();
  PublishGesturePolicy();
}
void Window::ScheduleGeometryLayout() {
  if(geometry_layout_pending_)return;
  geometry_layout_pending_=true;
  base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,
      base::BindOnce([](base::WeakPtr<Window> w) {
        if(!w)return;
        w->geometry_layout_pending_=false;
        if(w->closing_ || w->exiting_ || !w->widget_)return;
        w->root_->InvalidateLayout();w->widget_->LayoutRootViewIfNecessary();
        if(w->keyboard_) {
          w->keyboard_->SetLocalLandscape(w->KeyboardLandscapeInPortrait());
          w->keyboard_->GeometryChanged();
        }
        // Rebuild cached grid/row widths after Aura has applied the new bounds,
        // not while the orientation request still has the previous root size.
        w->RelayoutOpenPanel();
        w->UpdateToolbar();w->PublishGesturePolicy();
      },weak_factory_.GetWeakPtr()));
}
void Window::ToggleOrientationLock() {
  if(!orientation_ || !orientation_->state())return;
  if(!orientation_->state()->automatic && !pen_orientation_sensor_available(&*orientation_->state()))return;
  orientation_->Request(orientation_->state()->automatic?PEN_ORIENT_LOCK:PEN_ORIENT_AUTO);
}
void Window::RotateOrientation(int quarter_turn) {
  if(closing_ || exiting_ || pending_restart_ || !orientation_ || !orientation_->state() ||
     (quarter_turn!=-1 && quarter_turn!=1))return;
  const auto& state=*orientation_->state();
  if(state.phase!=PEN_ORIENT_IDLE || state.mode>3)return;
  orientation_->Request(PEN_ORIENT_MANUAL,(state.mode+(quarter_turn>0?1:3))%4);
}
void Window::RestoreContentInputFocus() {
  if(closing_ || exiting_ || pending_restart_ || !widget_ || !widget_->IsActive() ||
      !DisplaysScrollablePage() || !DisplayedContents() || DisplayedContents()->IsCrashed() ||
      dialogs_->GetVisible() || capture_prompt_->GetVisible() || file_chooser_->GetVisible() ||
      (keyboard_ && (keyboard_->IsLocalOpen() || keyboard_->IsSystemOpen())))return;
  // NativeViewHost attachment does not itself transfer Views/content focus.
  // Keep the WebView selected even before the new render frame becomes live.
  auto* view=InternalPageVisible()?internal_view_.get():web_view_.get();
  if (view->GetVisible() && view->GetWebContents()==DisplayedContents()) view->RequestFocus();
}
void Window::CreateContents(std::unique_ptr<content::WebContents> replacement) {
  file_chooser_->Cancel();
  CancelDeferredPopup();
  CancelToolbarVisibility();
  capsule_metadata_.Reset();capsule_metadata_widget_=nullptr;
  toolbar_input_.RemoveAllObservations();
  toolbar_widget_lifetime_.RemoveAllObservations();
  recovery_needed_=false;
  progress_->SetVisible(false);
  progress_->SetValue(0);
  tab_departure_.Cancel();
  ++tab_document_epoch_;
  page_document_started_=base::TimeTicks::Now();
  inertia_trace_count_=inertia_route_count_=0;inertia_ack_pending_=inertia_route_pending_=false;
  dialogs_->SetContents(nullptr);
  static_cast<BrowserContext*>(context_.get())->capture_permissions().RevokeAll();
  capture_prompt_->SetContents(nullptr);
  capture_sessions_->SetContents(nullptr);
  keyboard_.reset();
  page_canvas_->SetKeyboardDocked(false);
  memory_activity_.reset();
  Observe(nullptr);
  ResetPageTools();
  web_view_->SetWebContents(nullptr);
  if (contents_) contents_->SetDelegate(nullptr);
  if (contents_) UnregisterExtensionsWebContents(contents_.get());
  live_popup_opener_.reset();
  if (replacement && contents_) {
    // A player or login window can still message the opener after navigation.
    // Preserve that document without its Views delegates, capture or audio.
    live_popup_opener_ = std::move(contents_);
    live_popup_opener_->WasHidden();
    live_popup_opener_->SetAudioMuted(true);
  }
  contents_ = replacement ? std::move(replacement) :
      content::WebContents::Create(content::WebContents::CreateParams(context_));
  sent_scroll_tail_.reset();
  extensions_content::AttachToWebContents(contents_.get());
  const auto extension_tab_id = state_.tabs[active_tab_].id;
  if (extension_tab_id > 0 && extension_tab_id <= std::numeric_limits<int>::max())
    RegisterExtensionsWebContents(contents_.get(), static_cast<int>(extension_tab_id), 1);
  contents_->SetDelegate(this);
  Observe(contents_.get());
  RefreshToolbarInputWidgets();
  web_view_->SetWebContents(contents_.get());
  if (fullscreen_) ExitFullscreenModeForTab(contents_.get());
  SyncPageScrollTail();
  visit_.reset();
  navigation_buttons_.reset();
  ++navigation_epoch_;
  if (base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("pen-memory-policy") == "balanced")
    memory_activity_ = std::make_unique<content::PenMemoryActivityObserver>(contents_.get());
  auto workdir = base::CommandLine::ForCurrentProcess()->GetSwitchValuePath("pen-workdir");
  if (!workdir.empty()) {
    keyboard_ = std::make_unique<NativeKeyboard>(widget_.get(), address_, contents_.get(), workdir,
        base::BindRepeating([](Window* window, std::u16string text) {
          window->LoadAddress(std::move(text));
        }, base::Unretained(this)));
    keyboard_->SetWebInputBlocked(panel_ != Panel::kNone);
    keyboard_->SetLocalUi(dark_, base::BindRepeating([](base::WeakPtr<Window> window) {
      if (!window || window->closing_) return;
      window->page_canvas_->SetKeyboardDocked(window->keyboard_ && window->keyboard_->IsDockedOpen());
      window->CancelToolbarVisibility();
      if(window->keyboard_ && window->keyboard_->IsAddressEditing()) {
        window->capsule_.SetExpanded(true);window->capsule_.SetProgress(0);
      }
      window->contacts_.clear();
      window->PublishGesturePolicy();
      window->UpdateToolbar();
    }, weak_factory_.GetWeakPtr()));
    keyboard_->SetLocalChinesePreference(Preference(state_.global, "pinyin_chinese_layout") == "zh9" ? 2 : 0,
        base::BindRepeating(&Window::RememberKeyboardChinese, weak_factory_.GetWeakPtr()));
    keyboard_->SetLocalLandscape(KeyboardLandscapeInPortrait());
  }
  dialogs_->SetContents(contents_.get());
  capture_prompt_->SetContents(contents_.get());
  capture_sessions_->SetContents(contents_.get());
  ApplyPreferences(false);
  RestoreContentInputFocus();
}
Window::~Window() {
  exiting_ = true;
  performance_timer_.Stop();
  proxy_test_.reset();
  portal_login_.reset();portal_.reset();
  orientation_.reset();
  file_chooser_->Cancel();
  CancelDeferredPopup();
  audio_routes_.reset();
  CancelToolbarVisibility();
  panel_close_timer_.Stop();
  capsule_metadata_.Reset();capsule_metadata_widget_=nullptr;
  toolbar_input_.RemoveAllObservations();
  toolbar_widget_lifetime_.RemoveAllObservations();
  StopUpdates();
  SetExtensionBrowserOpenURLCallback({});
  SetPenExtensionActionDelegate(context_.get(), {});
  SetPenExtensionPermissionPromptCallback(context_.get(), {});
  SetExtensionTabApiDelegate(context_.get(), {});
  extension_permission_prompt_.reset();
  extension_surface_.reset();
  if (contents_) UnregisterExtensionsWebContents(contents_.get());
  content::GpuDataManager::GetInstance()->RemoveObserver(this);
  widget_->GetNativeWindow()->RemovePreTargetHandler(this);
  if (removing_data_) context_->GetBrowsingDataRemover()->RemoveObserver(this);
  if (!closing_) Persist("window_destroyed");
  closing_=exiting_=true;
  tab_departure_.Cancel();
  dialogs_->SetContents(nullptr);
  auto& permissions = static_cast<BrowserContext*>(context_.get())->capture_permissions();
  permissions.SetUiChanged({});
  permissions.SetPolicy({}, {}, 0);
  permissions.SetPrompt({});
  capture_prompt_->SetContents(nullptr);
  capture_sessions_.reset();
  keyboard_.reset();
  memory_activity_.reset();
  if (widget_) {
    widget_->RemoveObserver(this);
    web_view_->SetWebContents(nullptr);
    internal_view_->SetWebContents(nullptr);
    widget_->CloseNow();
    widget_.reset();
  }
  Observe(nullptr);
  contents_->SetDelegate(nullptr);
}
void Window::PollPerformance() {
  if(performance_read_pending_ || closing_ || exiting_ || pending_restart_)return;
  performance_read_pending_=true;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::string work) {
    std::string text;
    base::ReadFileToStringWithMaxSize(base::FilePath(work).AppendASCII("performance-state.v1"),&text,256);
    return text;
  },Workdir()),base::BindOnce([](base::WeakPtr<Window> w,std::string text) {
    if(!w)return;
    w->performance_read_pending_=false;
    if(!w->closing_ && !w->exiting_)w->ApplyPerformance(text);
  },weak_factory_.GetWeakPtr()));
}
void Window::ApplyPerformance(const std::string& text) {
  PerformanceState state;
  if(!ParsePerformanceState(text,state) || state.session!=
      base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("pen-session"))return;
  const bool changed=state.phase!=performance_npu_phase_ || state.supported!=performance_npu_supported_;
  performance_npu_phase_=state.phase;performance_npu_supported_=state.supported;
  if(changed && panel_==Panel::kPerformance)RebuildPanel();
  if(state.active) {performance_seen_foreground_=true;performance_hidden_since_={};}
  if(!performance_seen_foreground_)return;
  if(!state.active && performance_hidden_since_.is_null())performance_hidden_since_=base::TimeTicks::Now();
  const auto decision=DecideBackground(state.background,performance_seen_foreground_,state.active,
      state.active?0:(base::TimeTicks::Now()-performance_hidden_since_).InMilliseconds());
  if(decision.close) {
    ShutdownFromHost();return;
  }
  const bool hidden=decision.hidden;
  const bool frozen=decision.frozen;
  for(auto* page:{contents_.get(),internal_contents_.get()})if(page) {
    if(hidden && page->GetVisibility()!=content::Visibility::HIDDEN)page->WasHidden();
    if(performance_frozen_!=frozen || frozen)page->SetPageFrozen(frozen);
    if(!hidden && performance_hidden_)page->WasShown();
  }
  performance_hidden_=hidden;performance_frozen_=frozen;
}
bool Window::OpenExtensionURL(const GURL& url) {
  if (closing_ || exiting_ || pending_restart_ || !widget_) return false;
  if (extensions_content::IsEnabledExtensionURL(context_.get(), url)) {
    if (keyboard_) keyboard_->ClearEditor();
    if (!extension_surface_) {
      extension_surface_ = std::make_unique<ExtensionSurface>(context_.get(),
          widget_->GetClientAreaBoundsInScreen().size(), widget_.get(), dark_,
          base::BindRepeating([](base::WeakPtr<Window> window, const GURL& target) {
            if (window) window->OpenExtensionURL(target);
          }, weak_factory_.GetWeakPtr()));
    }
    return extension_surface_->Show(url);
  }
  if (!url.SchemeIsHTTPOrHTTPS()) return false;
  if (extension_surface_) extension_surface_->Close();
  Load(url);
  return true;
}
void Window::Load(const GURL& url) {
  const bool extension = RestorableExtensionNavigation(url) &&
      extensions_content::IsEnabledExtensionURL(context_.get(), url);
  if (!url.is_valid() || !(url.SchemeIsHTTPOrHTTPS() || url.SchemeIs("about") || url.SchemeIsFile() || extension)) return;
  content::NavigationController::LoadURLParams params(url);
  params.override_user_agent = content::NavigationController::UA_OVERRIDE_TRUE;
  contents_->GetController().LoadURLWithParams(params);
}
void Window::SetQuitClosure(base::RepeatingClosure closure) { quit_ = std::move(closure); }
content::JavaScriptDialogManager* Window::GetJavaScriptDialogManager(content::WebContents*) {return dialogs_;}
void Window::RequestMediaAccessPermission(content::WebContents* source, const content::MediaStreamRequest& request,
    content::MediaResponseCallback callback) {
  if (source != contents_.get() || closing_ || exiting_ || pending_restart_) {
    std::move(callback).Run(blink::mojom::StreamDevicesSet(), blink::mojom::MediaStreamRequestResult::PERMISSION_DENIED, nullptr);
    return;
  }
  capture_sessions_->Request(request, std::move(callback));
}
bool Window::CheckMediaAccessPermission(content::RenderFrameHost* frame, const url::Origin& origin,
    blink::mojom::MediaStreamType type) { return capture_sessions_ && capture_sessions_->Check(frame, origin, type); }
void Window::CaptureDeviceClosed(const CaptureRequestKey& request, unsigned mask, const url::Origin& origin) {
  if (capture_sessions_) capture_sessions_->DeviceClosed(request, mask, origin);
}
void Window::UpdateCaptureIndicator(unsigned mask, bool started) {
  if (closing_ || exiting_) return;
  const char* label = mask == 3 ? (started ? "capture_av_active_stop" : "capture_av_pending_stop") :
      mask == 2 ? (started ? "capture_camera_active_stop" : "capture_camera_pending_stop") :
      started ? "capture_active_stop" : "capture_pending_stop";
  capture_indicator_->SetText(Text(label));
  capture_indicator_->SetVisible(mask != 0);
  root_->InvalidateLayout();
  if (widget_) widget_->LayoutRootViewIfNecessary();
  UpdatePermissionStatus();
  if (mask && base::CommandLine::ForCurrentProcess()->HasSwitch("pen-diagnostics")) {
    const auto bounds = capture_indicator_->bounds();
    LOG(INFO) << "Pen capture indicator started=" << started << " bounds=" << bounds.x() << "," << bounds.y()
        << "," << bounds.width() << "," << bounds.height() << " mask=" << mask;
  }
}
void Window::OpenPermissions() {
  if(closing_ || exiting_ || pending_restart_ || tab_departure_.busy() ||
      dialogs_->GetVisible() || capture_prompt_->GetVisible())return;
  ShowPanel(Panel::kPermissions);
}
const char* Window::PermissionState(content::RenderFrameHost* frame,unsigned mask,const char* reason) const {
  if(capture_sessions_ && mask && capture_sessions_->HasLease(frame,mask,true))return "capture_state_active";
  if(capture_sessions_ && mask && capture_sessions_->HasLease(frame,mask,false))return "capture_state_starting";
  std::string_view last(reason);
  if(last=="capture_waiting")return "capture_state_requesting";
  if(last=="capture_route_failed" || last=="capture_device_busy" || last=="capture_no_hardware")return "capture_state_failed";
  const std::string_view current=static_cast<BrowserContext*>(context_.get())->capture_permissions().PeekReason(frame,mask);
  if(current=="capture_blocked_page")return "capture_state_blocked";
  if(last=="capture_dismissed")return "capture_state_dismissed";
  if(current=="capture_allowed_page")return "capture_state_allowed";
  if(current=="capture_ask" && last=="capture_ask")return "capture_state_ask";
  if(current=="capture_ask" && last=="capture_allowed_page")return "capture_state_ask";
  return "capture_state_denied";
}
void Window::UpdatePermissionStatus() {
  if(closing_ || exiting_ || !permission_button_ || !contents_ || !capture_sessions_)return;
  auto& permissions=static_cast<BrowserContext*>(context_.get())->capture_permissions();
  std::u16string origin,summary,detail=Text("site_permissions");
  unsigned count=0,active_count=0,denied_count=0;bool active=false,alert=false;
  for(const auto& event:permissions.Events()) {
    auto* frame=event.document.AsRenderFrameHostIfValid();
    if(!frame || content::WebContents::FromRenderFrameHost(frame)!=contents_.get())continue;
    const std::string_view state=PermissionState(frame,event.mask,event.reason);
    auto resource=Text(event.mask==1?"capture_mic":event.mask==2?"capture_camera":"capture_other");
    origin=base::UTF8ToUTF16(frame->GetLastCommittedOrigin().Serialize());
    summary=resource+u": "+Text(state.data());
    detail+=u"\n"+origin+u" · "+summary+u"\n"+Text(event.reason);
    active|=state=="capture_state_active";
    alert|=state=="capture_state_blocked" || state=="capture_state_denied" || state=="capture_state_failed";
    active_count+=state=="capture_state_active";
    denied_count+=state=="capture_state_blocked" || state=="capture_state_denied";
    ++count;
  }
  if(active_count && denied_count)summary=Text("capture_state_active")+u" "+base::NumberToString16(active_count)+
      u" · "+Text("capture_state_blocked")+u" "+base::NumberToString16(denied_count);
  else if(count>1)summary+=u" +"+base::NumberToString16(count-1);
  permission_button_->SetStatus(std::move(origin),std::move(summary),std::move(detail),dark_,active,alert);
  more_->SetPermissionStatus(count>0,active,alert);
  // A permission badge only paints inside the existing menu button.
  auto address=address_->bounds(),button=permission_button_->bounds();
  LOG(INFO)<<"Pen permission toolbar count="<<count<<" panel="<<static_cast<int>(panel_)
      <<" address="<<address.x()<<","<<address.y()<<","<<address.width()<<","<<address.height()
      <<" button="<<button.x()<<","<<button.y()<<","<<button.width()<<","<<button.height();
  if(panel_==Panel::kPermissions)RebuildPanel();
}
bool Window::CaptureWebPoint(gfx::Point point) const {
  return !closing_ && !exiting_ && !pending_restart_ && !panel_closing_ && panel_ == Panel::kNone &&
      !recovery_needed_ && web_view_->GetVisible() && !dialogs_->GetVisible() && !capture_prompt_->GetVisible() && page_canvas_->ContainsWebPoint(point) &&
      !(capture_indicator_->GetVisible() && capture_indicator_->bounds().Contains(point)) &&
      !(toolbar_->GetVisible() && toolbar_->bounds().Contains(point)) &&
      !(back_->GetVisible() && back_->bounds().Contains(point)) &&
      !(forward_->GetVisible() && forward_->bounds().Contains(point)) &&
      !(tabs_button_->GetVisible() && tabs_button_->bounds().Contains(point)) &&
      !(tabs_new_button_->GetVisible() && tabs_new_button_->bounds().Contains(point));
}
bool Window::HandleKeyEvent(views::Textfield*, const ui::KeyEvent& event) {
  if (event.type() != ui::EventType::kKeyPressed || event.key_code() != ui::VKEY_RETURN) return false;
  LoadAddress(std::u16string(address_->GetText()));
  return true;
}
void Window::DidFinishNavigation(content::NavigationHandle* navigation) {
  if (closing_ || exiting_ || !navigation->HasCommitted()) return;
  const bool same_document = navigation->IsSameDocument();
  // Same-document commits cannot change document-scoped capture authority.
  if (!same_document) UpdatePermissionStatus();
  if (!navigation->IsInPrimaryMainFrame()) return;
  if(navigation->IsErrorPage() && portal_)portal_->Check();
  ++navigation_epoch_;
  if (!same_document) {
    sent_scroll_tail_.reset();
    page_document_started_=base::TimeTicks::Now();
    if (internal_index_<0) internal_entries_.clear();
    ResetPageTools();
    if (!InternalPageVisible()) CancelToolbarVisibility();
    // A cross-site commit can promote a speculative widget after
    // RenderFrameCreated. Observe the now-current widget before its first scroll.
    RefreshToolbarInputWidgets();
    recovery_needed_ = false;
    InstallRecoveryView();
    tab_departure_.Cancel();
    ++tab_document_epoch_;
    ApplyPageZoom();
    PublishGesturePolicy();
  }
  auto& tab = state_.tabs[active_tab_];
  const auto url = navigation->GetURL().spec();
  const auto title = base::UTF16ToUTF8(contents_->GetTitle());
  const bool visible_change = tab.url != url || (!title.empty() && tab.title != title);
  tabs_refresh_pending_ |= visible_change;
  tab.url = url;
  if (!title.empty()) tab.title = title;
  // Navigation can settle after the user has started a newer address edit.
  // Native focus precedes the keyboard-open timer; both it and a suspended
  // official editor must keep the draft authoritative.
  if (!InternalPageVisible() && !address_->HasFocus() &&
      (!keyboard_ || !keyboard_->IsAddressEditing()) && address_->GetText() != base::UTF8ToUTF16(url))
    address_->SetText(base::UTF8ToUTF16(url));
  // Always capture the controller later, even for identical URLs: pushState,
  // replacement and traversal change session history independently of the URL.
  SchedulePersist();
  const auto buttons = std::make_pair(contents_->GetController().CanGoBack(),
                                      contents_->GetController().CanGoForward());
  if (!same_document || navigation_buttons_ != buttons) UpdateToolbar();
  navigation_buttons_ = buttons;
  if (!same_document || visible_change) NotifyExtensionTabsChanged();
  const bool replace_visit = same_document && navigation->DidReplaceEntry() && !navigation->IsHistory();
  if (navigation->GetURL().SchemeIsHTTPOrHTTPS() && !navigation->IsErrorPage() && state_.profile.id != 0 &&
      (replace_visit || navigation->ShouldUpdateHistory())) {
    QueueVisit(!replace_visit);
  } else {
    visit_.reset();
  }
}
void Window::OnWidgetClosing(views::Widget*) {
  if(!closing_ && !exiting_) Exit(0);
}
std::string Window::Home() const {
  const auto* command = base::CommandLine::ForCurrentProcess();
  if (command->HasSwitch("pen-diagnostics") && command->HasSwitch("pen-test-home-url")) {
    GURL test(command->GetSwitchValueASCII("pen-test-home-url"));
    if (test.is_valid() && test.SchemeIsFile()) return test.spec();
  }
  const GURL home(Preference(state_.profile.settings, "home_url"));
  // New tabs must never turn an invalid preference into a broken saved session.
  return RestorableNavigation(home) ? home.spec() : "about:blank";
}
std::u16string Window::Text(const char* id) const {
  return Localized(id, Preference(state_.profile.settings, "language") == "en-US");
}

void Window::RememberKeyboardChinese(int layout) {
  if (closing_ || exiting_ || pending_restart_ || (layout != 0 && layout != 2)) return;
  const std::string value = layout == 2 ? "zh9" : "zh26";
  const auto before = Preference(state_.global, "pinyin_chinese_layout");
  if (before == value) return;
  const auto sequence = ++keyboard_preference_write_;
  state_.global["pinyin_chinese_layout"] = value;
  // Unlike changing a settings panel, remembering actual Chinese input must
  // not rebuild/destroy the current editor or reload its webpage.
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(
      [](std::shared_ptr<BrowserStore> store, std::string value) {
        return store->SetGlobal("pinyin_chinese_layout", value);
      }, store_, value), base::BindOnce(
      [](base::WeakPtr<Window> window, uint64_t sequence, std::string before, bool ok) {
        if (!window || window->closing_ || window->exiting_ ||
            sequence != window->keyboard_preference_write_) return;
        if (!ok) {
          window->state_.global["pinyin_chinese_layout"] = before;
          LOG(ERROR) << "Pen Chinese keyboard preference persistence failed";
        }
      }, weak_factory_.GetWeakPtr(), sequence, before));
}
void Window::RestoreTab(bool load) {
  const auto& tab = state_.tabs[active_tab_];
  std::vector<std::unique_ptr<content::NavigationEntry>> entries;
  auto append = [&](const std::string& address) {
    GURL url(address);
    if (!RestorableNavigation(url)) return false;
    entries.push_back(content::NavigationController::CreateNavigationEntry(url, content::Referrer(),
        std::nullopt, std::nullopt, ui::PAGE_TRANSITION_RELOAD, false, "", context_, nullptr));
    entries.back()->SetIsOverridingUserAgent(true);
    return true;
  };
  bool valid = true;
  for (const auto& entry : tab.back) valid = append(entry) && valid;
  int selected = static_cast<int>(entries.size());
  valid = append(tab.url) && valid;
  for (auto entry = tab.forward.rbegin(); entry != tab.forward.rend(); ++entry) valid = append(*entry) && valid;
  if (!valid) {
    restoration_valid_ = false;
    LOG(ERROR) << "Pen session restoration blocked: invalid navigation profile=" << state_.profile.id;
    address_->SetReadOnly(true);
    return;
  }
  entries[selected]->SetTitle(base::UTF8ToUTF16(tab.title));
  contents_->GetController().Restore(selected, content::RestoreType::kRestored, &entries);
  address_->SetText(base::UTF8ToUTF16(tab.url));
  if (load) contents_->GetController().LoadIfNecessary();
}
void Window::CaptureTab() {
  if (!contents_ || state_.tabs.empty()) return;
  auto& controller = contents_->GetController();
  int current = controller.GetLastCommittedEntryIndex();
  if (current < 0) return;
  auto* entry = controller.GetEntryAtIndex(current);
  // A freshly adopted/created WebContents may still have a synthetic empty
  // initial entry. It must not replace the logical tab's restorable URL.
  if (!entry || entry->IsInitialEntry() || !RestorableNavigation(entry->GetURL())) return;
  auto& tab = state_.tabs[active_tab_];
  tab.url = entry->GetURL().spec();
  if (!contents_->GetTitle().empty()) tab.title = base::UTF16ToUTF8(contents_->GetTitle());
  tab.back.clear();
  tab.forward.clear();
  auto append = [&](std::vector<std::string>& history, int i) {
    auto* candidate = controller.GetEntryAtIndex(i);
    if (candidate && !candidate->IsInitialEntry() && RestorableNavigation(candidate->GetURL()))
      history.push_back(candidate->GetURL().spec());
  };
  for (int i = std::max(0, current - 256); i < current; ++i) append(tab.back, i);
  for (int i = std::min(controller.GetEntryCount() - 1, current + 256); i > current; --i) append(tab.forward, i);
}
void Window::Persist(const char* reason) {
  if (!restoration_valid_) return;
  save_timer_.Stop();
  // Do not even copy/capture another full logical-tab snapshot while IO is
  // behind. Destruction still posts its final owned snapshot without depending
  // on a reply.
  if (session_save_in_flight_ && !exiting_) {
    session_save_pending_ = true;
    return;
  }
  CaptureTab();
  session_save_pending_ = false;
  session_save_in_flight_ = true;
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce([](std::shared_ptr<BrowserStore> store, int64_t profile,
      std::vector<StoredTab> tabs, int64_t next_id, uint64_t epoch, std::string reason) {
    const size_t count = tabs.size();
    const bool saved = store->SaveSession(profile, std::move(tabs), next_id, epoch);
    if (!saved)
      LOG(ERROR) << "Pen session save failed reason=" << reason << " " << store->error();
    else LOG(INFO) << "Pen session saved profile=" << profile << " tabs=" << count << " reason=" << reason;
    return saved;
  }, store_, state_.profile.id, state_.tabs, state_.next_tab_id, close_epoch_, std::string(reason)),
      base::BindOnce([](base::WeakPtr<Window> window, bool saved) {
        if (!window || window->closing_ || window->exiting_) return;
        window->session_save_in_flight_ = false;
        // A mutation received during IO needs a newer snapshot. A failure on
        // its own stays dirty until another mutation/explicit save or exit;
        // persistent database faults must not create an endless retry loop.
        if (window->session_save_pending_) window->SchedulePersist();
        else if (!saved) window->session_save_pending_ = true;
      }, weak_factory_.GetWeakPtr()));
}
void Window::SchedulePersist() {
  if (closing_ || exiting_ || !restoration_valid_) return;
  session_save_pending_ = true;
  // A non-sliding window avoids starving disk persistence under a steady SPA
  // stream; an in-flight save rearms it once its IO reply arrives.
  if (save_timer_.IsRunning() || session_save_in_flight_) return;
  save_timer_.Start(FROM_HERE, base::Milliseconds(300), base::BindOnce([](base::WeakPtr<Window> window) {
    if (!window || window->closing_ || window->exiting_) return;
    window->Persist("navigation_or_title_changed");
    if (window->tabs_refresh_pending_) {
      window->tabs_refresh_pending_ = false;
      if (window->tabs_open_) window->UpdateVisibleTabRows();
    }
  }, weak_factory_.GetWeakPtr()));
}
void Window::QueueVisit(bool create) {
  if (create) visit_ = std::make_shared<NavigationVisit>(state_.profile.id);
  const auto& tab = state_.tabs[active_tab_];
  if (!visit_ || !visit_->Queue(tab.url, tab.title)) return;
  // Both owners survive tab destruction and shutdown. No delayed Window reply
  // can attach a visit ID/title to a different tab, document or profile.
  io_->PostTask(FROM_HERE, base::BindOnce([](std::shared_ptr<BrowserStore> store,
                                          std::shared_ptr<NavigationVisit> visit) {
    if (!visit->Write(store.get())) LOG(ERROR) << "Pen history save failed " << store->error();
  }, store_, visit_));
}
void Window::TitleWasSet(content::NavigationEntry*) {
  if (closing_ || exiting_ || state_.tabs.empty()) return;
  auto& tab = state_.tabs[active_tab_];
  const auto title = base::UTF16ToUTF8(contents_->GetTitle());
  if (title.empty() || tab.title == title) return;
  tab.title = title;
  tabs_refresh_pending_ = true;
  QueueVisit(false);
  SchedulePersist();
  NotifyExtensionTabsChanged();
}
void Window::LoadProgressChanged(double progress) {
  if(closing_ || exiting_ || InternalPageVisible() || !std::isfinite(progress)) return;
  progress_->SetValue(std::clamp(progress,0.0,1.0));
  progress_->SetVisible(toolbar_->GetVisible() && contents_->IsLoading() && progress < 1);
}
void Window::DidChangeVisibleSecurityState() { UpdateCapsuleAddress(); }
void Window::UpdateCapsuleAddress() {
  if (!contents_ || !address_) return;
  address_->SetDisplayTitle(InternalPageVisible() ? internal_title_ : std::u16string());
  if (InternalPageVisible()) {
    address_->SetTooltipText(base::UTF8ToUTF16(internal_route_.spec()));
    address_->SetSecurityWarning(false);
    if (!address_->HasFocus() && (!keyboard_ || !keyboard_->IsAddressEditing()))
      address_->SetText(base::UTF8ToUTF16(internal_route_.spec()));
    return;
  }
  const GURL& url = contents_->GetLastCommittedURL();
  if (!address_->HasFocus() && (!keyboard_ || !keyboard_->IsAddressEditing()) &&
      address_->GetText() != base::UTF8ToUTF16(url.spec()))
    address_->SetText(base::UTF8ToUTF16(url.spec()));
  auto* entry = contents_->GetController().GetLastCommittedEntry();
  const bool bad_cert = entry && net::IsCertStatusError(entry->GetSSL().cert_status);
  const bool warning = bad_cert || url.SchemeIs("http");
  std::u16string label = url.has_host() ? base::UTF8ToUTF16(url.host()) : Text("address");
  if (url.has_port()) label += u":" + base::UTF8ToUTF16(url.port());
  if (warning) label = Text(bad_cert ? "address_cert_warning" : "address_http_warning") + u": " + label;
  address_->SetTooltipText(label);address_->SetSecurityWarning(warning);
}
void Window::DidStartLoading() {
  if(closing_ || exiting_) return;
  if (!InternalPageVisible()) {
    progress_->SetValue(0);
    progress_->SetVisible(toolbar_->GetVisible());
    UpdateToolbar();
  }
  NotifyExtensionTabsChanged();
}
void Window::DidStopLoading() {
  if(closing_ || exiting_) return;
  if (!InternalPageVisible()) progress_->SetVisible(false);
  if(recovery_needed_)InstallRecoveryView();
  UpdateToolbar();
  NotifyExtensionTabsChanged();
}
void Window::InstallRecoveryView() {
  // Chromium clears IsCrashed before a retry commits. Keep native recovery
  // independent of WebView's crash overlay, including an aborted retry.
  recovery_host_->RemoveAllChildViews();
  recovery_host_->SetVisible(recovery_needed_);
  web_view_->SetVisible(!recovery_needed_);
  if(!recovery_needed_)return;
  recovery_host_->AddChildView(std::make_unique<RecoveryView>(dark_,Text("page_stopped"),Text("page_stopped_message"),
      Text("retry"),Text("open_home"),base::BindRepeating([](base::WeakPtr<Window> window){
        if(!window||window->closing_||window->exiting_||window->pending_restart_||window->contents_->IsLoading())return;
        if(window->contents_->GetController().GetLastCommittedEntry())
          window->contents_->GetController().Reload(content::ReloadType::NORMAL,false);
        else window->Load(GURL(window->state_.tabs[window->active_tab_].url));
      },weak_factory_.GetWeakPtr()),base::BindRepeating([](base::WeakPtr<Window> window){
        if(window&&!window->closing_&&!window->exiting_&&!window->pending_restart_)window->Load(GURL(window->Home()));
      },weak_factory_.GetWeakPtr())));
}
void Window::PrimaryMainFrameRenderProcessGone(base::TerminationStatus status) {
  if(closing_||exiting_)return;
  // A pending async restart can fail and leave this WebContents in use.
  recovery_needed_=true;
  static_cast<BrowserContext*>(context_.get())->capture_permissions().RevokeAll();
  capture_prompt_->Cancel();
  tab_departure_.Cancel();++tab_document_epoch_;++navigation_epoch_;visit_.reset();
  dialogs_->CancelDialogs(contents_.get(),true);
  CancelToolbarVisibility();contacts_.clear();capsule_.SetProgress(capsule_.expanded()?0:1);
  if(fullscreen_)ExitFullscreenModeForTab(contents_.get());
  SetToolbarVisible(true);progress_->SetVisible(false);
  InstallRecoveryView();UpdateToolbar();
  root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();
  Persist("renderer_gone");
  LOG(WARNING)<<"Pen renderer stopped status="<<static_cast<int>(status)<<" tab="<<state_.tabs[active_tab_].id;
}
void Window::UpdateToolbar() {
  if(closing_) return;
  if (panel_==Panel::kPageTools && !CanToggleToolbar() && !exiting_ && !pending_restart_) {
    ClosePanel();
    return;
  }
  UpdateCapsuleAddress();PublishGesturePolicy();
  bool blocked = panel_ != Panel::kNone || panel_closing_ || pending_restart_ || tab_departure_.busy() ||
      (dialogs_&&dialogs_->GetVisible()) || (capture_prompt_&&capture_prompt_->GetVisible()) ||
      (file_chooser_&&file_chooser_->GetVisible());
  if(keyboard_)keyboard_->SetWebInputBlocked(blocked||recovery_needed_||contents_->IsCrashed());
  const bool local_keyboard = keyboard_ && keyboard_->IsLocalOpen();
  const bool keyboard_covers_page=local_keyboard && !keyboard_->IsDockedOpen();
  const bool internal_input=InternalPageVisible() && DisplaysScrollablePage() && !exiting_ &&
      !pending_restart_ && !keyboard_covers_page &&
      !(keyboard_ && keyboard_->IsSystemOpen()) &&
      !dialogs_->GetVisible() && !capture_prompt_->GetVisible() && !file_chooser_->GetVisible();
  if (internal_contents_) {
    InternalPage::FromWebContents(internal_contents_.get())->SetInteractive(internal_input);
    internal_view_->SetCanProcessEventsWithinSubtree(internal_input);
    if (auto* view=internal_contents_->GetRenderWidgetHostView();view && view->GetNativeView())
      view->GetNativeView()->SetEventTargetingPolicy(internal_input ?
          aura::EventTargetingPolicy::kTargetAndDescendants : aura::EventTargetingPolicy::kNone);
  }
  if ((!CanToggleToolbar() || !DisplaysScrollablePage()) &&
      (capsule_web_gesture_ || capsule_.dragging() || capsule_controls_held_)) CancelToolbarVisibility();
  page_canvas_->SetRailPresentation(!blocked && !local_keyboard && !fullscreen_ &&
      !recovery_needed_ && !contents_->IsCrashed(),dark_,Text("page_canvas_pan"));
  web_view_->SetCanProcessEventsWithinSubtree(!blocked && !keyboard_covers_page);
  if (auto* view = contents_->GetRenderWidgetHostView())
    view->GetNativeView()->SetEventTargetingPolicy(blocked||keyboard_covers_page||recovery_needed_||contents_->IsCrashed() ?
        aura::EventTargetingPolicy::kNone : aura::EventTargetingPolicy::kTargetAndDescendants);
  bool interactive=!pending_restart_ && !exiting_ && !tab_departure_.busy() &&
      !(capture_prompt_&&capture_prompt_->GetVisible()) && !file_chooser_->GetVisible();
  back_->SetEnabled(interactive && CanNavigateChrome(false));
  forward_->SetEnabled(interactive && CanNavigateChrome(true));
  capsule_forward_ = CanNavigateChrome(true);
  tabs_button_->SetEnabled(interactive);more_->SetEnabled(interactive);address_->SetEnabled(interactive);
  SkColor foreground = dark_ ? SkColorSetRGB(232,234,237) : SkColorSetRGB(32,33,36);
  tabs_button_->SetShape(ToolButton::kCount, foreground, static_cast<int>(state_.tabs.size()));
  action_->SetEnabled(interactive);
  tabs_new_button_->SetEnabled(interactive && CanCreateLogicalTab(state_.next_tab_id,pending_popups_));
  tabs_new_button_->SetTooltipText(Text("new_tab"));
  tabs_new_button_->SetAccessibleName(Text("new_tab"));
  Icon(tabs_new_button_,vector_icons::kAdd2Icon,foreground,navigation_height_/2);
  const bool loading=DisplayedContents()->IsLoading();
  const double progress=DisplayedContents()->GetLoadProgress();
  progress_->SetValue(progress);
  progress_->SetVisible(toolbar_->GetVisible() && loading && progress<1);
  action_->SetTooltipText(Text(loading ? "stop" : "reload"));
  action_->SetShape(ToolButton::kImage, foreground);
  more_->SetShape(ToolButton::kMore, foreground);
  RefreshUpdateNotice();
  Icon(more_, vector_icons::kCloseIcon, foreground,navigation_height_/2);
  Icon(action_, loading ? vector_icons::kCloseIcon : vector_icons::kRefreshIcon,
      foreground,navigation_height_/2);
  LogUpdateUi();
  RefreshCapsule();
  MaybeShowAnnouncements();
}
void Window::SetPageToolsHandleVisible(bool visible) {
  if (page_canvas_) page_canvas_->SetMarkerVisible(visible);
}
void Window::SetPageCanvasRatio(int ratio) {
  page_ratio_=ratio;
  page_canvas_->SetCanvasLayout(ratio,page_canvas_fit_);
  SyncPageScrollTail();
  ApplyPageZoom();
}
void Window::SetPageCanvasFit(bool fit) {
  page_canvas_fit_=fit;
  page_canvas_->SetCanvasLayout(page_ratio_,fit);
  ApplyPageZoom();
}
void Window::ResetPageTools() {
  page_zoom_timer_.Stop();
  ++page_zoom_epoch_;
  page_zoom_update_={};
  if ((temporary_page_zoom_ || page_ratio_) && contents_ && contents_->GetPrimaryMainFrame())
    content::HostZoomMap::GetForWebContents(contents_.get())->ClearTemporaryZoomLevel(
        contents_->GetPrimaryMainFrame()->GetGlobalId());
  temporary_page_zoom_=0;
  page_ratio_=0;
  page_canvas_fit_=false;
  page_canvas_->SetCanvasLayout(0,false);
  SetPageHeadRevealed(false,false);
  SyncPageScrollTail();
  if (panel_==Panel::kPageTools) ClosePanel();
}
int Window::CommittedPageTop() const {
  return page_canvas_?web_view_->GetBoundsInScreen().y()-root_->GetBoundsInScreen().y():0;
}
bool Window::PageCanvasAtTop() const { return page_canvas_ && page_canvas_->at_top(); }
void Window::SetPageHeadRevealed(bool revealed,bool animate) {
  page_head_revealed_=revealed;
  if (page_canvas_) page_canvas_->SetHeadRevealed(revealed,animate);
}
void Window::SelectionHandleChanged() {
  if (views::IsPenSelectionHandleActive()) {
    if (keyboard_) keyboard_->CancelPendingCenter();
    return;
  }
  // The handle receives the terminal event in a different native widget.
  // Flush the deferred layout after that widget finishes releasing capture.
  base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,
      base::BindOnce([](base::WeakPtr<Window> window) {
        if (!window || window->closing_ || window->exiting_) return;
        window->page_canvas_->InvalidateLayout();
        window->RefreshCapsule();
      },weak_factory_.GetWeakPtr()));
}
void Window::SyncPageScrollTail() {
  if (!root_ || !contents_ || !page_canvas_ || closing_ || exiting_) return;
  auto* frame=contents_->GetPrimaryMainFrame();
  if (!frame || !frame->IsRenderFrameLive() || frame->GetLastCommittedURL().is_empty()) return;
  const ScreenSafety screen{root_->width(),root_->height(),
      base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display")};
  const int tail=fullscreen_ || page_ratio_ ? 0 : screen.corner_inset();
  const auto margins=std::make_pair(0,tail);
  if (sent_scroll_tail_==margins) return;
  mojo::AssociatedRemote<mojom::CenteredIme> presentation;
  frame->GetRemoteAssociatedInterfaces()->GetInterface(&presentation);
  if (!presentation.is_bound()) return;
  presentation->SetScrollMargins(0,tail);
  sent_scroll_tail_=margins;
}
void Window::OnWidgetActivationChanged(views::Widget*,bool active) {
  if (closing_ || exiting_ || !contents_) return;
  if (!active) ResetToolbarTouchTracking();
  if (!active) file_chooser_->Cancel();
  if (!active && panel_==Panel::kPageTools) ClosePanel();
  PublishGesturePolicy();
  if (active) MaybeShowAnnouncements();
}
void Window::ToggleTabs() {
  if (panel_ == Panel::kTabs) DismissPanel();
  else ShowPanel(Panel::kTabs);
}
void Window::RebuildTabs(bool position_current) {
  int previous_offset = tabs_scroll_->GetVisibleRect().y();
  if (!tab_list_.view()) {
    auto list = std::make_unique<views::View>();
    tab_list_.SetView(list.get());
    tabs_scroll_->SetContents(std::move(list));
  }
  tab_list_.view()->SetPreferredSize(gfx::Size(1,
                                             TabsContentHeight(state_.tabs.size())));
  root_->InvalidateLayout();
  // Scroll ranges exist only after real Views layout, not merely after the
  // next posted task. Otherwise opening the last tab incorrectly stays at 0.
  widget_->LayoutRootViewIfNecessary();
  int content_height = TabsContentHeight(state_.tabs.size());
  int viewport = tabs_scroll_->GetVisibleRect().height();
  int offset = !position_current ? previous_offset : TabsSelectionOffset(state_.tabs.size(),active_tab_,viewport);
  int maximum = std::max(0, content_height - viewport);
  tabs_scroll_->ScrollToPosition(tabs_scroll_->vertical_scroll_bar(), std::clamp(offset, 0, maximum));
  UpdateVisibleTabRows();
  LOG(INFO) << "Pen tabs positioned count=" << state_.tabs.size() << " active=" << state_.tabs[active_tab_].id
            << " requested=" << std::clamp(offset, 0, maximum)
            << " actual=" << tabs_scroll_->GetVisibleRect().y() << " max=" << maximum;
}
void Window::UpdateVisibleTabRows() {
  auto* list = tab_list_.view();
  if (!tabs_open_ || !list || tabs_scroll_->contents() != list) return;
  const auto visible = tabs_scroll_->GetVisibleRect();
  if (visible.IsEmpty()) return;
  const auto [first, last] = TabsVisibleRows(state_.tabs.size(), visible.y(), visible.height());
  std::map<int64_t, TabMenuRow*> existing;
  for (const auto& child : list->children()) {
    auto* row = static_cast<TabMenuRow*>(child.get());
    existing.emplace(row->id, row);
  }
  const auto close_label = Text("close_tab");
  const ScreenSafety screen{root_->width(),root_->height(),
      base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display")};
  gfx::Point origin(0,visible.y());
  views::View::ConvertPointToTarget(list,root_,&origin);
  for (size_t index = first; index < last; ++index) {
    const auto& tab = state_.tabs[index];
    auto found = existing.find(tab.id);
    auto* row = found != existing.end() ? found->second :
        list->AddChildView(std::make_unique<TabMenuRow>(tab.id,
            base::BindRepeating(&Window::SelectTab, weak_factory_.GetWeakPtr(), tab.id),
            base::BindRepeating(&Window::CloseTab, weak_factory_.GetWeakPtr(), tab.id)));
    if (found != existing.end()) existing.erase(found);
    const int y=8+static_cast<int>(index)*64;
    const auto safe=InsetPanelControl(screen,{origin.x()+8,origin.y()+y-visible.y(),
        std::max(0,list->width()-16),56},origin.y(),origin.y()+visible.height());
    row->SetBounds(safe.x-origin.x(),y,safe.width,56);
    row->Update(tab, dark_, close_label, UiScale(navigation_height_, root_->width(), root_->height()));
  }
  for (const auto& entry : existing) list->RemoveChildViewT(entry.second);
}
}  // namespace pen
