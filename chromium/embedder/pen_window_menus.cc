// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_browser/pen_window.h"
#include "pen_browser/pen-performance-policy.h"
#include "pen_browser/pen_proxy_endpoint.h"
#include "pen_browser/pen_proxy_test.h"
#include "pen_browser/pen_portal.h"
#include "pen_browser/pen_portal_login.h"
#include "pen_browser/pen_file_chooser.h"
#include "pen_browser/pen_internal_page.h"
#include "pen_browser/pen_downloads.h"
#include "content/public/browser/pen_root_scroll_feedback.h"
#include "ui/views/controls/progress_bar.h"
#include "pen_browser/pen_audio_routes.h"
#include "pen_browser/pen_web_dialog.h"
#include "pen_browser/pen_capture_prompt.h"
#include "pen_browser/pen_capture_permissions.h"
#include "pen_browser/pen_capture_sessions.h"
#include "pen_browser/pen_browser_context.h"
#include "pen_browser/pen_extension_surface.h"
#include "pen_browser/pen_extension_permission_prompt.h"
#include "pen_browser/pen_chrome_controls.h"
#include "pen_browser/pen_preferences.h"
#include "pen_browser/pen_local_keyboard_layout.h"
#include "pen_browser/pen_renderer_status.h"
#include "pen_browser/pen_capsule.h"
#include "pen_browser/pen_local_keyboard_theme.h"
#include "ui/views/animation/ink_drop.h"
#include "ui/gfx/text_utils.h"
#include "pen_browser/pen_ui_geometry.h"
#include "pen_browser/pen_exit.h"
#include "pen_browser/pen-keyboard-region.h"
#include <algorithm>
#include <array>
#include <limits>
#include <cstdlib>
#include "base/containers/span.h"
#include "base/check_op.h"
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/logging.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/utf_string_conversions.h"
#include "net/base/net_errors.h"
#include "base/timer/timer.h"
#include "base/task/single_thread_task_runner.h"
#include "components/embedder_support/user_agent_utils.h"
#include "components/vector_icons/vector_icons.h"
#include "content/public/browser/gpu_data_manager.h"
#include "content/browser/gpu/compositor_util.h"
#include "gpu/config/gpu_info.h"
#include "content/public/browser/host_zoom_map.h"
#include "content/public/browser/navigation_controller.h"
#include "content/public/browser/navigation_entry.h"
#include "content/public/browser/storage_partition.h"
#include "content/public/browser/dom_storage_context.h"
#include "content/public/browser/storage_usage_info.h"
#include "services/network/public/mojom/cookie_manager.mojom.h"
#include "base/barrier_closure.h"
#include "content/public/browser/page_navigator.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/render_process_host.h"
#include "content/public/browser/site_instance.h"
#include "content/public/browser/web_contents.h"
#include "extensions/browser/extension_registry.h"
#include "third_party/blink/public/common/page/page_zoom.h"
#include "pen_browser/pen_page_canvas.h"
#include "third_party/blink/public/common/input/web_input_event.h"
#include "third_party/blink/public/common/input/web_mouse_wheel_event.h"
#include "third_party/blink/public/common/input/web_gesture_event.h"
#include "ui/aura/window.h"
#include "third_party/blink/public/common/renderer_preferences/renderer_preferences.h"
#include "third_party/blink/public/common/user_agent/user_agent_metadata.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/gfx/canvas.h"
#include "ui/gfx/image/canvas_image_source.h"
#include "ui/gfx/animation/animation.h"
#include "content/browser/renderer_host/render_widget_host_impl.h"
#include "ui/gfx/geometry/transform.h"
#include "ui/gfx/paint_vector_icon.h"
#include "ui/gfx/vector_icon_types.h"
#include "ui/compositor/layer.h"
#include "ui/compositor/layer_animator.h"
#include "ui/compositor/scoped_layer_animation_settings.h"
#include "ui/views/background.h"
#include "ui/views/border.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/button/toggle_button.h"
#include "ui/views/controls/button/radio_button.h"
#include "ui/views/controls/label.h"
#include "ui/views/controls/slider.h"
#include "ui/views/accessibility/view_accessibility.h"
#include "ui/views/controls/scroll_view.h"
#include "ui/views/controls/textfield/textfield.h"
#include "ui/views/controls/webview/webview.h"
#include "ui/views/layout/box_layout.h"
#include "ui/views/widget/widget.h"
#include "pen_browser/pen_native_keyboard.h"
#include "cc/paint/paint_flags.h"

namespace pen {
namespace {
class RotationArrowSource final : public gfx::CanvasImageSource {
 public:
  RotationArrowSource(bool clockwise,SkColor color)
      :gfx::CanvasImageSource(gfx::Size(22,22)),clockwise_(clockwise),color_(color) {}
  void Draw(gfx::Canvas* canvas) override {
    if(!clockwise_) {
      canvas->Translate(gfx::Vector2d(size().width(),0));
      canvas->Scale(-1,1);
    }
    gfx::PaintVectorIcon(canvas,vector_icons::kRefreshIcon,size().width(),color_);
  }
 private:
  const bool clockwise_;
  const SkColor color_;
};
void FadePanelView(views::View* view, float opacity, int duration) {
  if (!view->layer()) return;
  ui::ScopedLayerAnimationSettings settings(view->layer()->GetAnimator());
  settings.SetTransitionDuration(base::Milliseconds(duration));
  settings.SetPreemptionStrategy(ui::LayerAnimator::IMMEDIATELY_ANIMATE_TO_NEW_TARGET);
  view->layer()->SetOpacity(opacity);
}
// Native panels share the internal pages' palette (pen_local_keyboard_theme.h).
SkColor Foreground(bool dark) { return ChromePalette(dark).text; }
SkColor Background(bool dark) { return ChromePalette(dark).page; }
SkColor Card(bool dark) { return ChromePalette(dark).card; }
constexpr std::pair<Panel,std::string_view> kInternalRoutes[] = {
    {Panel::kSettings,"settings/"},{Panel::kAppearance,"settings/appearance"},
    {Panel::kWeb,"settings/web"},{Panel::kStartup,"settings/startup"},
    {Panel::kPrivacy,"settings/privacy"},{Panel::kAbout,"settings/about"},
    {Panel::kLanguage,"settings/language"},{Panel::kAudioOutput,"settings/audio"},
    {Panel::kProxy,"settings/proxy"},
    {Panel::kPerformance,"settings/performance"},{Panel::kBackground,"settings/performance/background"},
    {Panel::kDiagnostics,"settings/diagnostics"},{Panel::kUpdate,"settings/update"},
    {Panel::kPermissions,"settings/permissions"},{Panel::kRotation,"settings/rotation"},
    {Panel::kProfiles,"profiles/"},{Panel::kManageProfile,"profiles/manage"},
    {Panel::kHistory,"history/"},{Panel::kBookmarks,"bookmarks/"},{Panel::kDownloads,"downloads/"},
    {Panel::kExtensions,"extensions/"},{Panel::kExtensionInstall,"extensions/install"},
    {Panel::kExtensionStore,"extensions/store/"},{Panel::kStoreSources,"extensions/store/sources"},
    {Panel::kDino,"dino/"},{Panel::kAnnouncements,"announcements/"},
    {Panel::kInternalError,"error/"}};
constexpr struct ChoiceRoute {
  std::string_view key, path;
  bool global;
} kChoiceRoutes[] = {
    {"ui_theme","settings/appearance/theme",true},
    {"page_zoom","settings/appearance/page-zoom",false},
    {"default_font_size","settings/appearance/font",false},
    {"site_profile","settings/web/site-profile",false},
    {"search_engine","settings/startup/search-engine",false},
    {"proxy_mode","settings/proxy/mode",false},
    {"cookie_policy","settings/privacy/cookies",false}};
GURL InternalUrl(std::string_view path) {
  return GURL(std::string(kInternalUrlPrefix)+std::string(path));
}
GURL InternalRoute(Panel panel,std::string_view choice={},std::string_view extension={}) {
  if(panel==Panel::kStoreDetail && extension.size()==97 && extension[64]=='/' &&
      extension.substr(0,64).find_first_not_of("0123456789abcdef")==std::string_view::npos &&
      extension.substr(65).find_first_not_of("abcdefghijklmnop")==std::string_view::npos)
    return InternalUrl("extensions/store/"+std::string(extension));
  if (panel==Panel::kChoice) {
    for (const auto& entry:kChoiceRoutes)
      if (entry.key==choice) return InternalUrl(entry.path);
  }
  if (panel==Panel::kManageExtension && extension.size()==32 &&
      std::ranges::all_of(extension,[](char c){return c>='a' && c<='p';}))
    return InternalUrl(std::string("extensions/")+std::string(extension));
  for(const auto& [entry,path]:kInternalRoutes)
    if(entry==panel) return InternalUrl(path);
  return {};
}
bool InternalModal(Panel panel) { return panel==Panel::kEdit || panel==Panel::kConfirm; }
std::u16string OutputName(const BluetoothOutput& output,std::u16string fallback) {
  auto label=base::UTF8ToUTF16(output.label);
  for (char16_t& ch : label) {
    if (ch<32 || (ch>=0x7f && ch<=0x9f) || (ch>=0x202a && ch<=0x202e) ||
        (ch>=0x2066 && ch<=0x2069)) ch=u' ';
  }
  return label.empty()?std::move(fallback):std::move(label);
}
class PercentSlider final : public views::Slider {
  METADATA_HEADER(PercentSlider,views::Slider)
 public:
  PercentSlider(views::SliderListener* listener,bool dark) : views::Slider(listener),dark_(dark) {
    SetValueIndicatorRadius(kInset);
  }

 protected:
  void OnPaint(gfx::Canvas* canvas) override {
    const auto bounds=GetContentsBounds();
    const float span=bounds.width()-2*kInset;
    if(span<=0) return;
    const float left=bounds.x()+kInset;
    const float y=bounds.CenterPoint().y(),x=left+span*GetAnimatingValue();
    const SkColor accent=dark_ ? SkColorSetRGB(138,180,248) : SkColorSetRGB(26,115,232);
    cc::PaintFlags flags;
    flags.setAntiAlias(true);
    flags.setColor(dark_ ? SkColorSetRGB(134,147,163) : SkColorSetRGB(106,117,136));
    canvas->DrawRoundRect(gfx::RectF(left,y-3,span,6),3,flags);
    flags.setColor(accent);
    if(x>left) canvas->DrawRoundRect(gfx::RectF(left,y-3,x-left,6),3,flags);
    canvas->DrawCircle(gfx::PointF(x,y),9,flags);
    if(HasFocus()) {
      flags.setStyle(cc::PaintFlags::kStroke_Style);
      flags.setStrokeWidth(1);
      canvas->DrawCircle(gfx::PointF(x,y),11,flags);
    }
  }

 private:
  static constexpr float kInset=12;
  const bool dark_;
};
BEGIN_METADATA(PercentSlider)
END_METADATA

// BSD glyph from //chrome/app/vector_icons/remove.icon, without a Chrome UI dependency.
constexpr gfx::PathElement kZoomOutPath[] = {
    gfx::CANVAS_DIMENSIONS,16,gfx::FILL_RULE_NONZERO,gfx::MOVE_TO,4.42f,8.69f,
    gfx::R_ARC_TO,.67f,.67f,0,0,1,-.49f,-.2f,
    gfx::R_ARC_TO,.66f,.66f,0,0,1,-.2f,-.49f,
    gfx::R_CUBIC_TO,0,-.19f,.07f,-.36f,.2f,-.49f,
    gfx::R_ARC_TO,.67f,.67f,0,0,1,.49f,-.2f,gfx::R_H_LINE_TO,7.16f,
    gfx::R_CUBIC_TO,.19f,0,.35f,.07f,.49f,.2f,
    gfx::R_ARC_TO,.66f,.66f,0,0,1,.2f,.49f,
    gfx::R_ARC_TO,.68f,.68f,0,0,1,-.2f,.49f,
    gfx::R_ARC_TO,.67f,.67f,0,0,1,-.49f,.2f,gfx::CLOSE};
constexpr gfx::VectorIconRep kZoomOutReps[]={{kZoomOutPath}};
constexpr gfx::VectorIcon kZoomOutIcon(kZoomOutReps,1,"pen-zoom-out");

class PageZoomButton final : public views::ImageButton {
  METADATA_HEADER(PageZoomButton,views::ImageButton)
 public:
  explicit PageZoomButton(base::RepeatingClosure action)
      : ImageButton(action),action_(std::move(action)) {}
  ~PageZoomButton() override=default;

 protected:
  void OnGestureEvent(ui::GestureEvent* event) override {
    if (!CanRepeat() || event->details().touch_points()>1) {
      cancelled_=true;CancelRepeat();event->SetHandled();return;
    }
    const auto type=event->type();
    if (type==ui::EventType::kGestureTapDown) { CancelRepeat();repeated_=false;cancelled_=false; }
    if (type==ui::EventType::kGestureLongPress) {
      event->SetHandled();
      if (!cancelled_ && !repeated_ && HitTestPoint(event->location())) Repeat();
      return;
    }
    if (type==ui::EventType::kGestureTapCancel || type==ui::EventType::kGestureEnd ||
        type==ui::EventType::kGestureLongTap || type==ui::EventType::kGestureScrollBegin ||
        type==ui::EventType::kGesturePinchBegin) {
      if (type!=ui::EventType::kGestureTapCancel) cancelled_=true;
      CancelRepeat();event->SetHandled();return;
    }
    if (type==ui::EventType::kGestureTap && (repeated_ || cancelled_)) {
      CancelRepeat();event->SetHandled();return;
    }
    ImageButton::OnGestureEvent(event);
  }
  bool OnMousePressed(const ui::MouseEvent& event) override {
    if ((event.flags()&(ui::EF_FROM_TOUCH|ui::EF_IS_SYNTHESIZED)) ||
        !event.IsOnlyLeftMouseButton() || !CanRepeat() || !HitTestPoint(event.location())) return false;
    repeated_=false;cancelled_=false;
    repeat_timer_.Start(FROM_HERE,base::Milliseconds(450),this,&PageZoomButton::Repeat);
    return ImageButton::OnMousePressed(event);
  }
  bool OnMouseDragged(const ui::MouseEvent& event) override {
    if (!HitTestPoint(event.location())) { cancelled_=true;CancelRepeat(); }
    return ImageButton::OnMouseDragged(event);
  }
  void OnMouseReleased(const ui::MouseEvent& event) override {
    if (event.flags()&(ui::EF_FROM_TOUCH|ui::EF_IS_SYNTHESIZED)) return;
    const bool notify=!repeated_ && !cancelled_;
    CancelRepeat();
    if (notify) ImageButton::OnMouseReleased(event);
    else ImageButton::OnMouseCaptureLost();
  }
  void OnMouseCaptureLost() override {
    cancelled_=true;CancelRepeat();ImageButton::OnMouseCaptureLost();
  }
  void VisibilityChanged(views::View* from,bool visible) override {
    if (!visible) { cancelled_=true;CancelRepeat(); }
    ImageButton::VisibilityChanged(from,visible);
  }
  void OnEnabledChanged() override {
    if (!GetEnabled()) { cancelled_=true;CancelRepeat(); }
    ImageButton::OnEnabledChanged();
  }

 private:
  bool CanRepeat() const {
    if (!GetEnabled() || !IsDrawn()) return false;
    for (const views::View* view=this;view;view=view->parent())
      if (!view->GetCanProcessEventsWithinSubtree()) return false;
    return true;
  }
  void CancelRepeat() {
    repeat_timer_.Stop();
    if (GetEnabled()) SetState(STATE_NORMAL);
  }
  void Repeat() {
    if (!CanRepeat()) { CancelRepeat();return; }
    repeated_=true;SetState(STATE_PRESSED);
    repeat_timer_.Start(FROM_HERE,base::Milliseconds(kPageZoomCadenceMs),this,&PageZoomButton::Repeat);
    // The callback may disable or destroy this button; schedule first, then stop touching it.
    auto action=action_;
    action.Run();
  }
  const base::RepeatingClosure action_;
  base::OneShotTimer repeat_timer_;
  bool repeated_=false,cancelled_=false;
};
BEGIN_METADATA(PageZoomButton)
END_METADATA

class PageZoomControls final : public views::View {
  METADATA_HEADER(PageZoomControls,views::View)
 public:
  PageZoomControls(int current,int profile,bool dark,std::u16string name,std::u16string zoom_out,
      std::u16string zoom_in,std::u16string reset,base::RepeatingCallback<void(int)> request)
      : current_(std::clamp(current,kPageZoomMin,kPageZoomMax)),profile_(profile),request_(std::move(request)) {
    SetPreferredSize(gfx::Size(1,kPageToolsButtonHeight));
    GetViewAccessibility().SetName(name);
    auto* row=SetLayoutManager(std::make_unique<views::BoxLayout>(
        views::BoxLayout::Orientation::kHorizontal,gfx::Insets(),8));
    row->set_cross_axis_alignment(views::BoxLayout::CrossAxisAlignment::kStretch);
    auto add=[&](const gfx::VectorIcon& icon,std::u16string name,int direction) {
      auto* button=AddChildView(std::make_unique<PageZoomButton>(
          base::BindRepeating(&PageZoomControls::Step,base::Unretained(this),direction)));
      button->SetPreferredSize(gfx::Size(kPageToolsButtonHeight,kPageToolsButtonHeight));
      button->SetBackground(views::CreateRoundedRectBackground(Card(dark),8));
      button->SetImageHorizontalAlignment(views::ImageButton::ALIGN_CENTER);
      button->SetImageVerticalAlignment(views::ImageButton::ALIGN_MIDDLE);
      button->SetTooltipText(name);button->GetViewAccessibility().SetName(name);
      button->SetImageModel(views::Button::STATE_NORMAL,
          ui::ImageModel::FromVectorIcon(icon,Foreground(dark),20));
      button->SetImageModel(views::Button::STATE_DISABLED,
          ui::ImageModel::FromVectorIcon(icon,SkColorSetA(Foreground(dark),0x61),20));
      return button;
    };
    minus_=add(kZoomOutIcon,std::move(zoom_out),-1);
    value_=AddChildView(std::make_unique<views::MdTextButton>(
        base::BindRepeating(&PageZoomControls::Reset,base::Unretained(this)),u""));
    value_->SetPreferredSize(gfx::Size(62,kPageToolsButtonHeight));
    value_->SetCustomPadding(gfx::Insets::VH(0,2));value_->SetCornerRadius(8);
    value_->SetBgColorOverrideDeprecated(Card(dark));value_->SetEnabledTextColors(Foreground(dark));
    value_->SetTooltipText(reset);value_->SetAccessibleName(reset);
    row->SetFlexForView(value_,1);
    plus_=add(vector_icons::kAdd2Icon,std::move(zoom_in),1);
    Preview();
  }
 private:
  void Preview() {
    value_->SetText(base::NumberToString16(current_)+u"%");
    minus_->SetEnabled(current_>kPageZoomMin);plus_->SetEnabled(current_<kPageZoomMax);
  }
  void Step(int direction) {
    const int next=StepPageZoom(current_,direction);
    if (next==current_) return;
    current_=next;Preview();
    request_.Run(current_);
  }
  void Reset() {
    current_=std::clamp(profile_,kPageZoomMin,kPageZoomMax);Preview();
    request_.Run(0);
  }
  int current_;
  const int profile_;
  const base::RepeatingCallback<void(int)> request_;
  raw_ptr<PageZoomButton> minus_;
  raw_ptr<PageZoomButton> plus_;
  raw_ptr<views::MdTextButton> value_;
};
BEGIN_METADATA(PageZoomControls)
END_METADATA

class PercentSliderControls final : public views::View, public views::SliderListener {
  METADATA_HEADER(PercentSliderControls,views::View)
 public:
  PercentSliderControls(int current,int reset_value,bool dark,std::u16string name,
      std::u16string reset,base::RepeatingCallback<void(int)> request,
      int min,int max,int step,int reset_command);
  ~PercentSliderControls() override;
  void SliderValueChanged(views::Slider*,float value,float,
                          views::SliderChangeReason reason) override;

 private:
  void Preview(int percent);
  void Reset();
  float SliderValue(int percent) const;
  const int reset_value_, min_, max_, step_, reset_command_;
  base::RepeatingCallback<void(int)> request_;
  raw_ptr<views::Slider> slider_;
  raw_ptr<views::MdTextButton> value_;
};
PercentSliderControls::PercentSliderControls(int current,int reset_value,bool dark,std::u16string name,
    std::u16string reset,base::RepeatingCallback<void(int)> request,
    int min,int max,int step,int reset_command)
    : reset_value_(reset_value),min_(min),max_(max),step_(step),reset_command_(reset_command),
      request_(std::move(request)) {
  SetPreferredSize(gfx::Size(1,kPageToolsButtonHeight));
  auto* row=SetLayoutManager(std::make_unique<views::BoxLayout>(
      views::BoxLayout::Orientation::kHorizontal,gfx::Insets(),8));
  row->set_cross_axis_alignment(views::BoxLayout::CrossAxisAlignment::kStretch);
  slider_=AddChildView(std::make_unique<PercentSlider>(this,dark));
  slider_->GetViewAccessibility().SetName(name);
  slider_->SetTooltipText(name);
  base::flat_set<float> steps;
  for (int percent=min_;percent<=max_;percent+=step_)
    steps.insert(SliderValue(percent));
  slider_->SetAllowedValues(&steps);
  slider_->SetValue(SliderValue(current));
  row->SetFlexForView(slider_,1);
  value_=AddChildView(std::make_unique<views::MdTextButton>(
      base::BindRepeating(&PercentSliderControls::Reset,base::Unretained(this)),u""));
  value_->SetPreferredSize(gfx::Size(62,kPageToolsButtonHeight));
  value_->SetCustomPadding(gfx::Insets::VH(0,2));
  value_->SetCornerRadius(8);
  value_->SetBgColorOverrideDeprecated(Card(dark));
  value_->SetEnabledTextColors(Foreground(dark));
  value_->SetTooltipText(reset);
  value_->SetAccessibleName(reset);
  Preview(current);
}
PercentSliderControls::~PercentSliderControls()=default;
float PercentSliderControls::SliderValue(int percent) const {
  return static_cast<float>(std::clamp(percent,min_,max_)-min_)/(max_-min_);
}
void PercentSliderControls::Preview(int percent) {
  const auto text=base::NumberToString16(percent)+u"%";
  value_->SetText(text);
  slider_->GetViewAccessibility().SetValue(text);
}
void PercentSliderControls::SliderValueChanged(views::Slider*,float value,float,
    views::SliderChangeReason reason) {
  if (reason!=views::SliderChangeReason::kByUser) return;
  const int percent=min_+step_*std::lround(std::clamp(value,0.f,1.f)*(max_-min_)/step_);
  Preview(percent);
  request_.Run(percent);
}
void PercentSliderControls::Reset() {
  slider_->SetValue(SliderValue(reset_value_));
  Preview(reset_value_);
  request_.Run(reset_command_);
}
BEGIN_METADATA(PercentSliderControls)
END_METADATA

const char* PanelName(Panel panel) {
  switch (panel) {
    case Panel::kSettings:return "settings";case Panel::kAppearance:return "appearance";case Panel::kWeb:return "web";
    case Panel::kStartup:return "startup";case Panel::kPrivacy:return "privacy";case Panel::kAbout:return "about";
    case Panel::kLanguage:return "language";case Panel::kProfiles:return "profiles";case Panel::kManageProfile:return "manage_profile";
    case Panel::kHistory:return "history";case Panel::kBookmarks:return "bookmarks";case Panel::kRotation:return "rotation";
    case Panel::kExtensions:case Panel::kManageExtension:case Panel::kExtensionInstall:return "extensions";
    case Panel::kExtensionStore:case Panel::kStoreDetail:return "extension_store";
    case Panel::kStoreSources:return "store_sources";
    case Panel::kUpdate:return "update";
    case Panel::kDownloads:return "downloads";
    case Panel::kDiagnostics:return "diagnostics";
    case Panel::kAudioOutput:return "audio_output";
    case Panel::kPerformance:return "performance";
    case Panel::kBackground:return "background_settings";
    case Panel::kProxy:return "proxy";
    case Panel::kPermissions:return "site_permissions";
    case Panel::kInternalError:return "internal_page_error";
    case Panel::kDino:return "dino";
    case Panel::kAnnouncements:return "announcements";
    case Panel::kConfirm:return "confirm";default:return "menu";
  }
}
// Overflow menu controls. Colors come from the shared chrome palette; sizes
// from the Pen UI scale, so the sheet keeps its physical size across panels.
class MenuTile final : public views::Button {
  METADATA_HEADER(MenuTile, views::Button)
 public:
  enum class Role { kTile, kChip, kPower };
  MenuTile(PressedCallback callback, std::u16string text, const gfx::VectorIcon& icon,
           bool dark, double scale, Role role);
  ~MenuTile() override;
  void SetText(std::u16string text);
  void SetArmed(bool armed);
  bool armed() const { return armed_; }
  // Largest label size (px) that fits at the current bounds; a sheet gives
  // all tiles the smallest of these so labels share one size.
  int FittingFontSize() const;
  void SetFontSize(int pixels) { font_size_=pixels;SchedulePaint(); }
 protected:
  void PaintButtonContents(gfx::Canvas* canvas) override;
  void StateChanged(ButtonState) override { SchedulePaint(); }
 private:
  std::u16string text_;
  raw_ref<const gfx::VectorIcon> icon_;
  bool dark_;
  double scale_;
  Role role_;
  bool armed_=false;
  int font_size_=0;
  bool Stacked() const;
  gfx::FontList Font(int pixels) const;
};
MenuTile::MenuTile(PressedCallback callback, std::u16string text, const gfx::VectorIcon& icon,
                   bool dark, double scale, Role role)
    : views::Button(std::move(callback)), text_(std::move(text)), icon_(icon), dark_(dark),
      scale_(scale), role_(role) {
  SetAccessibleName(text_);
  views::InkDrop::Get(this)->SetMode(views::InkDropHost::InkDropMode::OFF);
  SetHasInkDropActionOnClick(false);
}
MenuTile::~MenuTile() = default;
void MenuTile::SetText(std::u16string text) {
  text_=std::move(text);SetAccessibleName(text_);SchedulePaint();
}
void MenuTile::SetArmed(bool armed) { armed_=armed;SchedulePaint(); }
bool MenuTile::Stacked() const { return role_!=Role::kChip && height()>=UiDp(72,scale_); }
gfx::FontList MenuTile::Font(int pixels) const {
  const gfx::FontList font(gfx::Font("Noto Sans SC",pixels));
  return role_==Role::kTile?font:font.DeriveWithWeight(gfx::Font::Weight::SEMIBOLD);
}
int MenuTile::FittingFontSize() const {
  const bool stacked=Stacked();
  const int icon=UiDp(stacked?24:20,scale_);
  const int room=std::max(1,stacked?width()-UiDp(8,scale_):width()-icon-UiDp(22,scale_));
  int size=UiDp(role_==Role::kChip?15:14,scale_);
  // Shrink a label that does not fit rather than clipping it.
  while (size>UiDp(11,scale_) && gfx::GetStringWidth(text_,Font(size))>room) --size;
  return size;
}
void MenuTile::PaintButtonContents(gfx::Canvas* canvas) {
  const auto c=ChromePalette(dark_);
  const bool pressed=GetState()==STATE_PRESSED;
  SkColor fill=c.card,ink=c.text;
  if (role_==Role::kChip) { fill=pressed?c.pressed:c.accent_soft;ink=c.accent_text; }
  else if (role_==Role::kPower) { fill=armed_?c.danger:pressed?c.pressed:c.danger_soft;ink=armed_?c.on_accent:c.danger; }
  else if (pressed) fill=c.pressed;
  cc::PaintFlags flags;flags.setAntiAlias(true);flags.setColor(fill);
  const float radius=role_==Role::kChip?height()/2.f:UiDp(14,scale_);
  canvas->DrawRoundRect(gfx::RectF(GetLocalBounds()),radius,flags);
  // Tall cells stack icon over text; chips and short cells sit inline.
  const bool stacked=Stacked();
  const int icon=UiDp(stacked?24:20,scale_);
  const auto image=gfx::CreateVectorIcon(*icon_,icon,ink);
  const gfx::FontList label=Font(std::min(font_size_>0?font_size_:FittingFontSize(),FittingFontSize()));
  if (stacked) {
    const int gap=UiDp(6,scale_),text_h=label.GetHeight();
    const int top=(height()-icon-gap-text_h)/2;
    canvas->DrawImageInt(image,(width()-icon)/2,top);
    canvas->DrawStringRectWithFlags(text_,label,ink,gfx::Rect(UiDp(4,scale_),top+icon+gap,
        std::max(1,width()-UiDp(8,scale_)),text_h),gfx::Canvas::TEXT_ALIGN_CENTER);
    return;
  }
  const int gap=UiDp(6,scale_);
  const int text_w=std::min(gfx::GetStringWidth(text_,label),std::max(1,width()-icon-gap-UiDp(16,scale_)));
  const int left=(width()-icon-gap-text_w)/2;
  canvas->DrawImageInt(image,left,(height()-icon)/2);
  canvas->DrawStringRectWithFlags(text_,label,ink,gfx::Rect(left+icon+gap,0,text_w,height()),
      gfx::Canvas::TEXT_ALIGN_LEFT);
}
BEGIN_METADATA(MenuTile)
END_METADATA

// The whole overflow menu in one screen: current-page card with bookmark and
// site-permission chips, eight destinations, and a power control that needs a
// second tap within three seconds. Geometry is LayoutMenuSheet().
class MenuSheet final : public views::View {
  METADATA_HEADER(MenuSheet, views::View)
 public:
  MenuSheet(bool dark,bool portrait,double scale,ScreenSafety screen,gfx::Point origin,
            std::u16string title,std::u16string host);
  ~MenuSheet() override;
  MenuTile* AddControl(std::unique_ptr<MenuTile> control) { return AddChildView(std::move(control)); }
  void SetControls(MenuTile* bookmark,MenuTile* permissions,std::array<MenuTile*,8> tiles,MenuTile* power) {
    bookmark_=bookmark;permissions_=permissions;power_=power;
    for (size_t i=0;i<tiles.size();++i) tiles_[i]=tiles[i];
  }
  // First tap arms power; the caller performs shutdown only when armed.
  bool ArmPower(std::u16string armed_text,std::u16string idle_text);
  int ContentHeight(int width,int height) const;
 protected:
  void Layout(PassKey) override;
  void OnPaint(gfx::Canvas* canvas) override;
 private:
  bool dark_,portrait_;
  double scale_;
  ScreenSafety screen_;
  gfx::Point origin_;
  std::u16string title_,host_;
  raw_ptr<MenuTile> bookmark_=nullptr,permissions_=nullptr,power_=nullptr;
  std::array<raw_ptr<MenuTile>,8> tiles_{};
  base::OneShotTimer disarm_;
};
MenuSheet::MenuSheet(bool dark,bool portrait,double scale,ScreenSafety screen,gfx::Point origin,
                     std::u16string title,std::u16string host)
    : dark_(dark),portrait_(portrait),scale_(scale),screen_(screen),origin_(origin),
      title_(std::move(title)),host_(std::move(host)) {
  SetPaintToLayer();
  layer()->SetFillsBoundsOpaquely(false);
}
MenuSheet::~MenuSheet() = default;
int MenuSheet::ContentHeight(int width,int height) const {
  return LayoutMenuSheet(width,height,portrait_,scale_,screen_,origin_.x(),origin_.y()).content_height;
}
bool MenuSheet::ArmPower(std::u16string armed_text,std::u16string idle_text) {
  if (power_->armed()) { disarm_.Stop();return true; }
  power_->SetArmed(true);power_->SetText(std::move(armed_text));
  disarm_.Start(FROM_HERE,base::Seconds(3),base::BindOnce([](MenuTile* power,std::u16string text) {
    power->SetArmed(false);power->SetText(std::move(text));
  },power_.get(),std::move(idle_text)));
  return false;
}
void MenuSheet::Layout(PassKey) {
  if (!power_) return;
  const auto sheet=LayoutMenuSheet(width(),height(),portrait_,scale_,screen_,origin_.x(),origin_.y());
  const auto rect=[](UiRect r){return gfx::Rect(r.x,r.y,r.width,r.height);};
  bookmark_->SetBoundsRect(rect(sheet.bookmark));permissions_->SetBoundsRect(rect(sheet.permissions));
  int size=std::numeric_limits<int>::max();
  for (size_t i=0;i<tiles_.size();++i) {
    tiles_[i]->SetBoundsRect(rect(sheet.tiles[i]));
    size=std::min(size,tiles_[i]->FittingFontSize());
  }
  for (auto& tile:tiles_) tile->SetFontSize(size);
  power_->SetBoundsRect(rect(sheet.power));
}
void MenuSheet::OnPaint(gfx::Canvas* canvas) {
  const auto c=ChromePalette(dark_);
  canvas->DrawColor(c.page);
  const auto sheet=LayoutMenuSheet(width(),height(),portrait_,scale_,screen_,origin_.x(),origin_.y());
  cc::PaintFlags flags;flags.setAntiAlias(true);flags.setColor(c.card);
  canvas->DrawRoundRect(gfx::RectF(sheet.card.x,sheet.card.y,sheet.card.width,sheet.card.height),
                        UiDp(16,scale_),flags);
  const gfx::FontList title(gfx::Font("Noto Sans SC",UiDp(17,scale_)));
  const gfx::FontList host(gfx::Font("Noto Sans SC",UiDp(13,scale_)));
  const auto bold=title.DeriveWithWeight(gfx::Font::Weight::SEMIBOLD);
  const int host_h=host.GetHeight();
  const int title_h=std::max(1,std::min(sheet.title.height-host_h,2*bold.GetHeight()));
  canvas->DrawStringRectWithFlags(title_,bold,c.text,
      gfx::Rect(sheet.title.x,sheet.title.y,sheet.title.width,title_h),
      gfx::Canvas::MULTI_LINE|gfx::Canvas::TEXT_ALIGN_LEFT);
  canvas->DrawStringRectWithFlags(host_,host,c.muted,
      gfx::Rect(sheet.title.x,sheet.title.y+title_h,sheet.title.width,host_h),gfx::Canvas::TEXT_ALIGN_LEFT);
}
BEGIN_METADATA(MenuSheet)
END_METADATA
}  // namespace

int PageToolsRightInset() {
  return CurrentPageToolsInset();
}

std::string Window::Workdir() const {
  auto* command=base::CommandLine::ForCurrentProcess();
  auto directory=command->GetSwitchValuePath("pen-workdir");
  if (directory.empty()) directory=command->GetSwitchValuePath("user-data-dir").DirName();
  return directory.value();
}
SiteMode Window::EffectiveSiteMode() const {
  const SiteMode profile=ProfileSiteMode(state_.profile.settings);
  return active_tab_<state_.tabs.size() ?
      tab_site_modes_.Resolve(state_.tabs[active_tab_].id,profile) : profile;
}
void Window::TogglePageSiteMode() {
  if (panel_!=Panel::kPageTools || !CanToggleToolbar() || active_tab_>=state_.tabs.size()) return;
  const auto next=EffectiveSiteMode()==SiteMode::kMobile ? SiteMode::kDesktop : SiteMode::kMobile;
  tab_site_modes_.Set(state_.tabs[active_tab_].id,next);
  auto weak=weak_factory_.GetWeakPtr();
  ApplyPreferences(true);
  if (weak && panel_==Panel::kPageTools) RebuildPanel();
}
void Window::ApplyPreferences(bool reload) {
  InstallRecoveryView();
  PublishGesturePolicy();
  static_cast<BrowserContext*>(context_.get())->SetPreferences(state_.profile.settings);
  const SiteMode mode=EffectiveSiteMode();
  // Stop in-flight loads before swapping the UA, which can itself reload them.
  if (reload && contents_->IsLoading() && contents_->GetController().GetLastCommittedEntry() &&
      WebContentsSiteMode(contents_.get())!=mode)
    contents_->Stop();
  SetWebContentsSiteMode(contents_.get(),mode);
  contents_->NotifyPreferencesChanged();
  contents_->GetMutableRendererPrefs()->accept_languages=AcceptLanguages(state_.profile.settings);
  contents_->SyncRendererPrefs();
  const bool mobile=mode==SiteMode::kMobile;
  blink::UserAgentOverride agent=blink::UserAgentOverride::UserAgentOnly(mobile ?
      "Mozilla/5.0 (Linux; Android 10; Dictpen) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/" PEN_BROWSER_VERSION " Mobile Safari/537.36" : embedder_support::GetUserAgent());
  agent.ua_metadata_override=embedder_support::GetUserAgentMetadata();
  agent.ua_metadata_override->mobile=mobile;
  agent.ua_metadata_override->form_factors={mobile?"Mobile":"Desktop"};
  if (mobile) { agent.ua_metadata_override->platform="Android";agent.ua_metadata_override->model="Dictpen"; }
  contents_->SetUserAgentOverride(agent,true);
  ApplyPageZoom();
  UpdatePermissionStatus();
  if (reload) {
    auto& controller=contents_->GetController();
    if (auto* entry=controller.GetLastCommittedEntry()) {
      entry->SetIsOverridingUserAgent(true);
      controller.Reload(content::ReloadType::NORMAL,false);
    }
  }
}
bool Window::ApplyPageZoom() {
  double zoom=1;
  base::StringToDouble(Preference(state_.profile.settings,"page_zoom"),&zoom);
  if (temporary_page_zoom_) zoom=temporary_page_zoom_/100.;
  // Request-desktop layout is independent of DRM resolution. The native engine
  // zoom keeps a minimum 980 CSS-pixel desktop viewport usable on portrait SKUs.
  if (EffectiveSiteMode()==SiteMode::kDesktop)
    zoom*=std::min(1.,PageCanvasBounds(root_->width(),root_->height(),page_ratio_,0,
        page_canvas_fit_,PageToolsRightInset()).width/980.);
  auto* map=content::HostZoomMap::GetForWebContents(contents_.get());
  const auto* frame=contents_->GetPrimaryMainFrame();
  const double level=blink::ZoomFactorToZoomLevel(zoom);
  const bool temporary=frame && map->UsesTemporaryZoomLevel(frame->GetGlobalId());
  const bool same=blink::ZoomValuesEqual(content::HostZoomMap::GetZoomLevel(contents_.get()),level);
  if ((temporary_page_zoom_ || page_ratio_) && contents_->GetPrimaryMainFrame()) {
    if (temporary && same) return false;
    map->SetTemporaryZoomLevel(frame->GetGlobalId(),level);
  } else {
    if (!temporary && same) return false;
    if (temporary) map->ClearTemporaryZoomLevel(frame->GetGlobalId());
    if (!blink::ZoomValuesEqual(content::HostZoomMap::GetZoomLevel(contents_.get()),level))
      content::HostZoomMap::SetZoomLevel(contents_.get(),level);
  }
  return true;
}
void Window::RequestPageZoom(int percent) {
  if (panel_!=Panel::kPageTools || !CanToggleToolbar()) return;
  page_zoom_update_.Request(percent);
  if (!page_zoom_timer_.IsRunning()) FlushPageZoom();
}
void Window::FlushPageZoom() {
  if (closing_ || exiting_ || pending_restart_ || !contents_ || contents_->IsCrashed() ||
      page_zoom_update_.pending<0 || page_zoom_update_.in_flight) return;
  const int64_t now=base::TimeTicks::Now().since_origin().InMilliseconds();
  const auto delay=page_zoom_update_.delay(now);
  if (delay) {
    page_zoom_timer_.Start(FROM_HERE,base::Milliseconds(delay),this,&Window::FlushPageZoom);
    return;
  }
  const int percent=page_zoom_update_.Take(now);
  if (temporary_page_zoom_!=percent) {
    temporary_page_zoom_=percent;
    const auto weak=weak_factory_.GetWeakPtr();
    if (!ApplyPageZoom() || !weak || closing_ || exiting_ || pending_restart_) return;
    auto* frame=contents_->GetPrimaryMainFrame();
    if (!frame || !frame->IsRenderFrameLive()) return;
    page_zoom_update_.in_flight=true;
    const uint64_t epoch=++page_zoom_epoch_;
    frame->InsertVisualStateCallback(base::BindOnce([](base::WeakPtr<Window> window,
        uint64_t epoch,bool success) {
      if (!window || window->page_zoom_epoch_!=epoch || window->closing_ || window->exiting_) return;
      window->page_zoom_update_.in_flight=false;
      if (success) window->FlushPageZoom();
      else window->page_zoom_update_.pending=-1;
    },weak_factory_.GetWeakPtr(),epoch));
  }
}
bool Window::KeyboardLandscapeInPortrait() const {
  const auto bounds=widget_->GetWindowBoundsInScreen();
  const auto saved=state_.global.find("keyboard_landscape_in_portrait");
  return LocalKeyboardLandscapePreference(bounds.width(),bounds.height(),
      saved==state_.global.end()?std::string_view():std::string_view(saved->second));
}
void Window::ApplyTheme() {
  dark_=Preference(state_.global,"ui_theme")=="dark";
  if (keyboard_) keyboard_->SetLocalUi(dark_, {});
  if (keyboard_) keyboard_->SetLocalLandscape(KeyboardLandscapeInPortrait());
  widget_->SetColorModeOverride(dark_?ui::ColorProviderKey::ColorMode::kDark:ui::ColorProviderKey::ColorMode::kLight);
  root_->SetBackground(views::CreateSolidBackground(Background(dark_)));
  StyleCapsuleSurface(toolbar_,dark_);
  StyleChromeTextfield(address_,dark_);
  address_->SetBackgroundColor(SK_ColorTRANSPARENT);
  address_->layer()->SetFillsBoundsOpaquely(false);
  address_->SetBorder(views::CreateEmptyBorder(0));
  tabs_scroll_->SetBackgroundColor(Background(dark_));
  tabs_scroll_->SetBorder(views::CreateRoundedRectBorder(1,10,ChromeOutlineColor(dark_)));
  dismiss_->SetBackground(views::CreateSolidBackground(SkColorSetARGB(37,0,0,0)));
  for (views::ImageButton* button:{back_.get(),forward_.get(),static_cast<views::ImageButton*>(tabs_button_.get()),
      static_cast<views::ImageButton*>(action_.get()),static_cast<views::ImageButton*>(more_.get()),
      static_cast<views::ImageButton*>(tabs_new_button_.get())})
    StyleCapsuleSurface(button,dark_,button==back_ || button==forward_ || button==tabs_button_ || button==tabs_new_button_);
  for (auto [button,icon] : {std::pair{back_.get(),&vector_icons::kArrowBackIcon},
                            std::pair{forward_.get(),&vector_icons::kArrowForwardIcon}}) {
    button->SetImageModel(views::Button::STATE_NORMAL,
        ui::ImageModel::FromVectorIcon(*icon,Foreground(dark_),navigation_height_/2));
  }
  InstallRecoveryView();
  UpdateToolbar();
  UpdatePermissionStatus();
}
std::u16string Window::ValueText(const std::string& key,bool global) const {
  std::string value=Preference(global?state_.global:state_.profile.settings,key);
  if (key=="cookie_policy") return Text(value=="0"?"cookies_all":value=="1"?"cookies_third_party":"cookies_never");
  if (key=="page_zoom") { double zoom=1;base::StringToDouble(value,&zoom);return base::NumberToString16(static_cast<int>(zoom*100+.5))+u"%"; }
  if (key=="default_font_size") return base::UTF8ToUTF16(value)+u"px";
  if (key=="home_url" || key=="custom_search_template" || key=="proxy_server") return base::UTF8ToUTF16(value);
  if (key=="proxy_mode") return Text(("proxy_"+value).c_str());
  return Text(value.c_str());
}
bool Window::InternalPageVisible() const {
  return internal_view_ && internal_view_->GetVisible();
}
content::WebContents* Window::DisplayedContents() const {
  return InternalPageVisible()?internal_contents_.get():contents_.get();
}
bool Window::DisplaysScrollablePage() const {
  return !panel_closing_ && (panel_==Panel::kNone ||
      (InternalPageVisible() && InternalRoute(panel_,choice_key_,selected_extension_).is_valid()));
}
void Window::OnInternalPageChanged() {
  if (closing_ || exiting_ || !InternalPageVisible()) return;
  RefreshToolbarInputWidgets();
  UpdateToolbar();
}
bool Window::OpenInternalAddress(const GURL& url) {
  if (!url.SchemeIs(kInternalScheme)) return false;
  if (closing_ || exiting_ || pending_restart_) return true;
  if(OpenStoreAddress(url))return true;
  for (const auto& [panel,path] : kInternalRoutes) {
    if (url==InternalUrl(path)) {
      if (panel==Panel::kDiagnostics) OpenDiagnosticsPanel();
      else if (panel==Panel::kUpdate) OpenUpdatePanel();
      else if (panel==Panel::kAnnouncements) OpenAnnouncements();
      else if (panel==Panel::kExtensionInstall) BeginLocalExtensionInstall();
      else ShowPanel(panel);
      return true;
    }
  }
  for (const auto& entry:kChoiceRoutes) {
    if (url==InternalUrl(entry.path)) {
      ShowChoice(std::string(entry.key),entry.global);
      return true;
    }
  }
  if (url.host()=="extensions" && url.path().starts_with("/")) {
    const std::string id(url.path().substr(1));
    auto* registry=::extensions::ExtensionRegistry::Get(context_.get());
    if (url==InternalRoute(Panel::kManageExtension,{},id) && registry &&
        registry->GetInstalledExtension(id)) {
      OpenExtensionDetails(id);
      return true;
    }
  }
  ShowPanel(Panel::kInternalError);
  return true;
}
void Window::LoadAddress(std::u16string text) {
  const auto value=base::UTF16ToUTF8(text);
  if (OpenInternalAddress(GURL(value))) return;
  ClosePanel();
  internal_entries_.clear();
  Load(GURL(UserUrl(value,state_.profile.settings)));
}
void Window::SaveInternalEntry(Panel panel,bool returning) {
  InternalEntry entry{panel,panel==Panel::kChoice?choice_key_:std::string(),
      (panel==Panel::kManageExtension || panel==Panel::kStoreDetail)?selected_extension_:std::string(),
      panel==Panel::kChoice && choice_global_};
  if (returning || (internal_index_>=0 && internal_entries_[internal_index_]==entry)) return;
  entry.key=++next_internal_entry_;
  internal_entries_.resize(static_cast<size_t>(internal_index_+1));
  if (internal_entries_.size()>=32) internal_entries_.erase(internal_entries_.begin());
  internal_entries_.push_back(std::move(entry));
  internal_index_=static_cast<int>(internal_entries_.size())-1;
}
void Window::ClearInternalPage() {
  const bool visible=InternalPageVisible();
  auto* page=internal_contents_?InternalPage::FromWebContents(internal_contents_.get()):nullptr;
  if (page) page->Deactivate();
  if (internal_view_) internal_view_->SetVisible(false);
  internal_route_={};internal_title_.clear();
  if (visible && contents_ && !address_->HasFocus())
    address_->SetText(base::UTF8ToUTF16(contents_->GetLastCommittedURL().spec()));
}
bool Window::CanNavigateChrome(bool forward) const {
  if (InternalPageVisible() && !DisplaysScrollablePage())
    return !forward;
  if (InternalPageVisible() || (forward && !internal_entries_.empty()))
    return forward?internal_index_+1<static_cast<int>(internal_entries_.size()):true;
  return forward?contents_->GetController().CanGoForward():contents_->GetController().CanGoBack();
}
void Window::NavigateChrome(bool forward) {
  if (closing_ || exiting_ || pending_restart_ || !CanNavigateChrome(forward)) return;
  if (InternalPageVisible() && !DisplaysScrollablePage()) {
    DismissPanel();return;
  }
  if (InternalPageVisible() || (forward && !internal_entries_.empty() && panel_==Panel::kNone)) {
    internal_index_+=forward?1:-1;
    if (internal_index_<0) { ClosePanel();return; }
    const auto entry=internal_entries_[internal_index_];
    choice_key_=entry.choice;choice_global_=entry.global;selected_extension_=entry.extension;
    auto* registry=::extensions::ExtensionRegistry::Get(context_.get());
    const bool missing_extension=entry.panel==Panel::kManageExtension &&
        (!registry || !registry->GetInstalledExtension(entry.extension));
    ShowPanel(missing_extension?Panel::kInternalError:entry.panel,true);
    return;
  }
  ClosePanel();
  internal_entries_.clear();
  if (forward) contents_->GetController().GoForward(); else contents_->GetController().GoBack();
}

void Window::ClosePanel() {
  if(exiting_ || pending_restart_) return;
  proxy_test_.reset();
  if(panel_==Panel::kRotation && orientation_ && orientation_->state() &&
     pen_orientation_calibrating(orientation_->state()->calibration_step))orientation_->Request(PEN_ORIENT_CALIBRATE_CANCEL);
  CancelLocalExtensionInstall();
  CancelToolbarVisibility();
  ClearInternalPage();
  if (internal_index_>=0) {internal_entries_.clear();internal_index_=-1;}
  ClosePageToolsAudio();
  if (keyboard_) keyboard_->ClearEditor();
  editor_=nullptr;
  panel_=Panel::kNone;tabs_open_=false;++panel_epoch_;
  RefreshToolbarInputWidgets();
  tabs_scroll_->SetCanProcessEventsWithinSubtree(false);
  panel_header_->SetCanProcessEventsWithinSubtree(false);
  panel_stack_.clear();status_.clear();
  panel_close_timer_.Stop();
  panel_closing_=tabs_scroll_->GetVisible();
  if(panel_closing_) {
    const auto epoch=panel_epoch_;
    const int duration=gfx::Animation::ShouldRenderRichAnimation()?120:60;
    for(views::View* view:std::array<views::View*,3>{tabs_scroll_.get(),dismiss_.get(),panel_header_.get()})
      FadePanelView(view,0,duration);
    panel_close_timer_.Start(FROM_HERE,base::Milliseconds(duration),base::BindOnce(
        [](base::WeakPtr<Window> window,uint64_t epoch) {
          if(!window || window->closing_ || !window->panel_closing_ || window->panel_epoch_!=epoch)return;
          window->dismiss_->SetVisible(false);window->tabs_scroll_->SetVisible(false);
          window->panel_header_->SetVisible(false);window->panel_closing_=false;
          if(!window->exiting_ && !window->pending_restart_) {
            window->UpdateToolbar();window->RestoreContentInputFocus();
            window->UpdateCapsuleAddress();
          }
        },weak_factory_.GetWeakPtr(),epoch));
  }
  if (keyboard_) keyboard_->SetWebInputBlocked(panel_closing_);
  UpdateToolbar();
  if(!panel_closing_) {
    RestoreContentInputFocus();
    UpdateCapsuleAddress();
  }
}
void Window::DismissPanel() {
  if (exiting_ || pending_restart_) return;
  if (!InternalPageVisible() || DisplaysScrollablePage() || internal_index_<0) {
    ClosePanel();return;
  }
  if (InternalModal(panel_)) { BackPanel();return; }
  const auto entry=internal_entries_[internal_index_];
  choice_key_=entry.choice;choice_global_=entry.global;selected_extension_=entry.extension;
  ShowPanel(entry.panel,true);
}
void Window::ShowPanel(Panel panel,bool returning) {
  if (exiting_ || pending_restart_) return;
  if(panel!=Panel::kProxy)proxy_test_.reset();
  if(panel_==Panel::kRotation && panel!=panel_ && orientation_ && orientation_->state() &&
     pen_orientation_calibrating(orientation_->state()->calibration_step))orientation_->Request(PEN_ORIENT_CALIBRATE_CANCEL);
  panel_close_timer_.Stop();panel_closing_=false;
  if(!tabs_scroll_->GetVisible()) {
    tabs_scroll_->layer()->SetOpacity(0);dismiss_->layer()->SetOpacity(0);panel_header_->layer()->SetOpacity(0);
  }
  CancelToolbarVisibility();
  if (panel!=Panel::kPageTools) AnimateCapsule(true);
  if (keyboard_) keyboard_->ClearEditor();
  editor_=nullptr;
  if (panel_!=Panel::kNone) panel_offsets_[panel_]=tabs_scroll_->GetVisibleRect().y();
  if (panel==Panel::kMenu || panel==Panel::kTabs) { panel_stack_.clear();page_offset_=0; }
  if(panel_!=panel && (panel==Panel::kHistory || panel==Panel::kBookmarks)) {
    pages_.clear();page_offset_=0;pages_has_next_=false;page_limit_=40;page_loading_=false;
  }
  if (!returning && panel!=Panel::kMenu && panel!=Panel::kTabs &&
      panel_!=Panel::kNone && panel_!=panel) panel_stack_.push_back(panel_);
  const bool resume_document=returning && InternalPageVisible() &&
      !InternalRoute(panel_,choice_key_,selected_extension_).is_valid() &&
      internal_route_==InternalRoute(panel,choice_key_,selected_extension_);
  panel_=panel;tabs_open_=panel==Panel::kTabs;++panel_epoch_;
  const bool show_internal=InternalRoute(panel,choice_key_,selected_extension_).is_valid();
  if (show_internal) SaveInternalEntry(panel,returning);
  else if (InternalPageVisible())
    InternalPage::FromWebContents(internal_contents_.get())->SetInteractive(false);
  status_.clear();
  // Full internal pages must not expose the webpage at their rounded corners.
  dismiss_->SetBackground(views::CreateSolidBackground(SkColorSetARGB(37,0,0,0)));
  dismiss_->SetVisible(!show_internal);tabs_scroll_->SetVisible(!show_internal);
  panel_header_->SetVisible(!show_internal && PanelHeader(panel));
  tabs_scroll_->SetCanProcessEventsWithinSubtree(true);panel_header_->SetCanProcessEventsWithinSubtree(true);
  if (keyboard_) keyboard_->SetWebInputBlocked(true);
  if (!resume_document) RebuildPanel(returning ? panel_offsets_[panel] : 0);
  RefreshToolbarInputWidgets();
  UpdateToolbar();
  if (show_internal) RestoreContentInputFocus();
  for(views::View* view:std::array<views::View*,3>{tabs_scroll_.get(),dismiss_.get(),panel_header_.get()})
    FadePanelView(view,1,gfx::Animation::ShouldRenderRichAnimation()?180:80);
  LOG(INFO)<<"Pen panel="<<static_cast<int>(panel_)<<" epoch="<<panel_epoch_;
  if (panel==Panel::kHistory || panel==Panel::kBookmarks) RefreshPages();
  if (panel==Panel::kProfiles) RefreshProfiles();
  if (panel==Panel::kExtensions) RefreshExtensions();
  if (panel==Panel::kManageExtension && extension_entries_.empty()) RefreshExtensions();
  if (returning) {
    if(base::CommandLine::ForCurrentProcess()->HasSwitch("pen-diagnostics")) LOG(WARNING)<<"Pen panel return panel="<<static_cast<int>(panel)<<" requested="<<panel_offsets_[panel]
        <<" actual="<<tabs_scroll_->GetVisibleRect().y();
  }
}
void Window::BackPanel() {
  if(exiting_ || pending_restart_) return;
  if (panel_stack_.empty()) { ClosePanel();return; }
  auto parent=panel_stack_.back();panel_stack_.pop_back();ShowPanel(parent,true);
}
void Window::SelectMenu(MenuAction action) {
  if(closing_ || exiting_ || pending_restart_) return;
  switch(action) {
    case MenuAction::kHistory:ShowPanel(Panel::kHistory);break;
    case MenuAction::kBookmarks:ShowPanel(Panel::kBookmarks);break;
    case MenuAction::kProfiles:ShowPanel(Panel::kProfiles);break;
    case MenuAction::kPrivacy:ShowPanel(Panel::kPrivacy);break;
    case MenuAction::kSettings:ShowPanel(Panel::kSettings);break;
    case MenuAction::kRotation:ShowPanel(Panel::kRotation);break;
    case MenuAction::kExtensions:ShowPanel(Panel::kExtensions);break;
    case MenuAction::kDownloads:ShowPanel(Panel::kDownloads);static_cast<BrowserContext*>(context_.get())->downloads()->RefreshFiles();break;
    case MenuAction::kPermissions:OpenPermissions();break;
    case MenuAction::kShutdown:Exit(74);break;
    case MenuAction::kBookmark: {
      auto epoch=panel_epoch_;
      io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce(&BrowserStore::ToggleBookmark,store_,state_.profile.id,
          contents_->GetLastCommittedURL().spec(),base::UTF16ToUTF8(contents_->GetTitle())),
          base::BindOnce([](base::WeakPtr<Window> window,uint64_t epoch,bool ok) {
            if(!window || !window->AcceptPanelReply(epoch)) return;
            window->status_=window->Text(ok?"saved":"failed");window->RebuildPanel();
          },weak_factory_.GetWeakPtr(),epoch));
      break;
    }
  }
}
bool Window::AcceptPanelReply(uint64_t epoch) const {
  return !closing_ && !exiting_ && !pending_restart_ && panel_epoch_==epoch;
}
void Window::ApplyPreferenceEffects(const PreferenceEffects& effects) {
  if(effects.portal && portal_)portal_->SetEnabled(PreferenceEnabled(state_.profile.settings,"captive_portal_detection"));
  if(effects.proxy) static_cast<BrowserContext*>(context_.get())->SetPreferences(state_.profile.settings);
  if(effects.audio_gain && audio_routes_) audio_routes_->SetGainPercent(AudioGainPercent(state_.global));
  if(effects.global_ui) {ApplyTheme();PublishGesturePolicy();}
  if(effects.page) ApplyPreferences(effects.reload);
  if(effects.toolbar && Preference(state_.global,"toolbar_auto_hide")=="0") CancelToolbarVisibility();
}
void Window::ShowChoice(std::string key,bool global) { choice_key_=std::move(key);choice_global_=global;ShowPanel(Panel::kChoice); }
void Window::ChangePreference(std::string key,std::string value,bool global) {
  if(key!="proxy_mode" && key!="proxy_server") {
    SavePreference(std::move(key),std::move(value),global);return;
  }
  if(closing_ || exiting_ || pending_restart_ || proxy_saving_ || global)return;
  proxy_test_.reset();
  if(key=="proxy_mode") {
    proxy_enable_manual_=false;
    const auto current=Preference(state_.profile.settings,"proxy_server");
    if(value=="manual" && !ParseProxyEndpoint(current)) {
      BeginEdit("proxy_server",current,false);proxy_enable_manual_=true;return;
    }
  }
  if(key=="proxy_server" && !value.empty()) {
    auto endpoint=ParseProxyEndpoint(value);
    if(!endpoint){status_=Text("proxy_invalid");RebuildPanel();return;}
    value=endpoint->uri;
  }
  auto proposed=state_.profile.settings;
  proposed[key]=value;
  if(key=="proxy_server" && proxy_enable_manual_) proposed["proxy_mode"]="manual";
  const bool manual=Preference(proposed,"proxy_mode")=="manual";
  const auto endpoint=ParseProxyEndpoint(Preference(proposed,"proxy_server"));
  if(!ValidPreference(key,value) || (manual && !endpoint)) {
    status_=Text("proxy_invalid");RebuildPanel();return;
  }
  proxy_saving_=true;
  if(manual && !endpoint->loopback) {
    if(panel_==Panel::kEdit && edit_kind_==key)BackPanel();
    const auto epoch=panel_epoch_;
    dialogs_->ShowNative(Text("proxy_confirm"),Text(endpoint->encrypted?"proxy_tls_warning":"proxy_plain_warning")+
        u"\n"+base::UTF8ToUTF16(endpoint->uri),base::BindOnce(
        [](base::WeakPtr<Window> window,uint64_t epoch,std::string key,std::string value,bool yes) {
          if(!window)return;
          if(!yes || !window->AcceptPanelReply(epoch)) {
            window->proxy_saving_=false;window->proxy_enable_manual_=false;
            if(window->AcceptPanelReply(epoch))window->RebuildPanel();
            return;
          }
          window->SavePreference(std::move(key),std::move(value),false);
        },weak_factory_.GetWeakPtr(),epoch,std::move(key),std::move(value)));
    return;
  }
  SavePreference(std::move(key),std::move(value),false);
}
void Window::TestProxy() {
  if(closing_ || exiting_ || pending_restart_ || proxy_saving_ || panel_!=Panel::kProxy ||
     Preference(state_.profile.settings,"proxy_mode")!="manual" ||
     (proxy_test_ && proxy_test_->result().phase!=ProxyTest::Phase::kDone))return;
  const auto server=Preference(state_.profile.settings,"proxy_server");
  if(!ParseProxyEndpoint(server))return;
  const auto epoch=panel_epoch_;
  proxy_test_=std::make_unique<ProxyTest>();
  proxy_test_->Start(server,base::BindRepeating([](base::WeakPtr<Window> window,uint64_t epoch) {
    if(window && window->AcceptPanelReply(epoch))window->RebuildPanel();
  },weak_factory_.GetWeakPtr(),epoch));
}
void Window::CheckPortal() {if(portal_ && !closing_ && !exiting_ && !pending_restart_)portal_->Check(true);}
void Window::PortalChanged() {
  if(closing_ || exiting_ || pending_restart_ || !portal_)return;
  if(portal_->state()==Portal::State::kOnline && portal_login_ && portal_login_->IsOpen()) {
    portal_login_->Close();RestoreContentInputFocus();
  }
  if(panel_==Panel::kProxy){RebuildPanel();return;}
  if(portal_->state()!=Portal::State::kLogin || portal_prompt_epoch_==portal_->epoch() ||
      !widget_->IsActive() || fullscreen_ || panel_!=Panel::kNone ||
      (keyboard_ && (keyboard_->IsLocalOpen() || keyboard_->IsSystemOpen())))return;
  portal_prompt_epoch_=portal_->epoch();
  dialogs_->ShowNative(Text("portal_login"),Text("portal_prompt"),base::BindOnce(
      [](base::WeakPtr<Window> w,uint64_t epoch,bool yes) {
        if(w && yes && w->portal_ && w->portal_->epoch()==epoch)w->OpenPortalLogin();
      },weak_factory_.GetWeakPtr(),portal_->epoch()));
}
void Window::OpenPortalLogin() {
  if(closing_ || exiting_ || pending_restart_ || !portal_ || portal_->state()!=Portal::State::kLogin)return;
  const auto url=portal_->login_url();
  if(!PortalLoginUrl(url))return;
  portal_login_=std::make_unique<PortalLogin>(widget_.get(),dark_,Preference(state_.global,"language")=="en",
      base::BindRepeating(&Window::CheckPortal,weak_factory_.GetWeakPtr()));
  if(!portal_login_->Show(url)){portal_login_.reset();status_=Text("failed");if(panel_==Panel::kProxy)RebuildPanel();}
}
void Window::SavePreference(std::string key,std::string value,bool global) {
  if(closing_ || exiting_ || pending_restart_) return;
  if((key=="direct_browser" || key=="release_npu_memory" || key=="background_mode") &&
     (!global || state_.profile.id==0))return;
  if(key=="release_npu_memory" && value=="1" && !performance_npu_supported_) {
    status_=Text("npu_unsupported");RebuildPanel();return;
  }
  if (!ValidPreference(key,value)) { status_=Text("invalid");RebuildPanel();return; }
  if(key=="release_npu_memory" || key=="background_mode") {
    if(performance_saving_)return;
    performance_saving_=true;
  }
  if(key=="gpu_acceleration" && !BeginRestart(73)) return;
  status_=Text("busy");RebuildPanel();
  auto before=Preference(global?state_.global:state_.profile.settings,key);
  bool editing=panel_==Panel::kEdit && edit_kind_==key;
  bool activate_custom=editing && key=="custom_search_template" && activate_custom_search_;
  const bool enable_manual=!global && key=="proxy_server" && std::exchange(proxy_enable_manual_,false);
  auto epoch=panel_epoch_;
  std::string performance;
  if(global && (key=="release_npu_memory" || key=="background_mode")) {
    auto proposed=state_.global;proposed[key]=value;
    BackgroundMode background=BackgroundMode::kClose;
    ParseBackgroundMode(Preference(proposed,"background_mode"),background);
    performance=PerformanceText({PreferenceEnabled(proposed,"release_npu_memory"),background});
  }
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<BrowserStore> store,int64_t profile,
      std::string directory,std::string key,std::string value,std::string before,bool global,bool activate_custom,
      bool enable_manual,std::string performance) {
    bool ok=activate_custom ? store->SetSettings(profile,{{key,value},{"search_engine","custom"}}) :
        enable_manual ? store->SetSettings(profile,{{key,value},{"proxy_mode","manual"}}) :
        global?store->SetGlobal(key,value):store->SetSetting(profile,key,value);
    if (ok && key=="gpu_acceleration") {
      ok=WriteSessionFile(directory,"gpu-mode",value=="1"?"auto":"off");
      if(!ok) store->SetGlobal(key,before);
    }
    if(ok && global && key=="prefer_60hz") {
      const char* ipc=std::getenv("XDG_RUNTIME_DIR");
      ok=ipc && WriteSessionFile(ipc,"prefer-60hz",value);
      if(!ok)store->SetGlobal(key,before);
    }
    if(ok && !performance.empty() && !WriteSessionFile(directory,"performance-preferences.v1",performance)) {
      store->SetGlobal(key,before);ok=false;
    }
    return ok;
  },store_,state_.profile.id,Workdir(),key,value,before,global,activate_custom,enable_manual,performance),
  base::BindOnce([](base::WeakPtr<Window> window,std::string key,std::string value,bool global,bool editing,
      bool activate_custom,bool enable_manual,uint64_t epoch,bool ok) {
    if(window && (key=="proxy_mode" || key=="proxy_server"))window->proxy_saving_=false;
    if(window && (key=="release_npu_memory" || key=="background_mode"))window->performance_saving_=false;
    if(!window || window->closing_ || window->exiting_) return;
    if(key=="gpu_acceleration" && window->pending_restart_!=73) return;
    if(!ok) {
      if(key=="gpu_acceleration") window->CancelRestart();
      else if(window->AcceptPanelReply(epoch)) {window->status_=window->Text("failed");window->RebuildPanel();}
      return;
    }
    const auto previous_mode=window->EffectiveSiteMode();
    (global?window->state_.global:window->state_.profile.settings)[key]=value;
    if(activate_custom) window->state_.profile.settings["search_engine"]="custom";
    if(enable_manual) window->state_.profile.settings["proxy_mode"]="manual";
    LOG(INFO)<<"Pen preference profile="<<window->state_.profile.id<<" key="<<key;
    if(key=="gpu_acceleration") {window->Exit(73);return;}
    if(window->pending_restart_) {
      // Successful restarts load committed values; only cancellation needs
      // these effects applied to the old WebContents.
      window->deferred_preference_effects_.Add(key,global);
      return;
    }
    PreferenceEffects effects;effects.Add(key,global);
    if (!global && key=="site_profile" && previous_mode==window->EffectiveSiteMode())
      effects.reload=false;
    window->ApplyPreferenceEffects(effects);
    if(!window->AcceptPanelReply(epoch)) return;
    window->status_=window->Text("saved");
    if(editing && window->panel_==Panel::kEdit && window->edit_kind_==key && window->panel_epoch_==epoch) {
      window->BackPanel();
      if(key=="audio_gain" && window->panel_==Panel::kAudioOutput) window->RebuildPanel();
    } else window->RebuildPanel();
  },weak_factory_.GetWeakPtr(),key,value,global,editing,activate_custom,enable_manual,epoch));
}

void Window::RelayoutOpenPanel() {
  if(panel_==Panel::kNone)return;
  if(panel_==Panel::kMenu || panel_==Panel::kTabs || panel_==Panel::kPageTools ||
     InternalRoute(panel_,choice_key_,selected_extension_).is_valid()) {
    RebuildPanel();return;
  }
  // Preserve native editor/confirmation objects and their IME targets.
  // RebuildPanel would ClearEditor and cancel a live composition.
  if(auto* list=tabs_scroll_->contents()) {
    list->SetPreferredSize(gfx::Size(std::max(0,tabs_scroll_->GetContentsBounds().width()),
                                   list->GetPreferredSize().height()));
    list->InvalidateLayout();tabs_scroll_->InvalidateLayout();
    widget_->LayoutRootViewIfNecessary();
  }
}
void Window::RebuildPanel(int scroll_offset) {
  ClosePageToolsAudio();
  page_audio_output_=nullptr;
  page_audio_mute_=nullptr;
  if(panel_==Panel::kNone) return;
  if(panel_!=Panel::kExtensionInstall &&
      (extension_install_request_ || !extension_install_token_.empty() ||
       extension_install_stage_==LocalInstallStage::Reading))CancelLocalExtensionInstall();
  const auto route=InternalRoute(panel_,choice_key_,selected_extension_);
  const bool internal=route.is_valid();
  std::vector<InternalPageRow> internal_rows;
  if(panel_==Panel::kTabs) {RebuildTabs(true);return;}
  int restore=scroll_offset<0 ? tabs_scroll_->GetVisibleRect().y() : scroll_offset;
  if (!internal) {
    if(keyboard_) keyboard_->ClearEditor();
    editor_=nullptr;
  }
  panel_header_->RemoveAllChildViews();
  views::ImageButton* back=nullptr;
  const double native_scale=UiScale(navigation_height_,root_->width(),root_->height());
  if (!internal && PanelHeader(panel_)) {
    // One touch target tall (ChromeLayout uses the same height): back arrow
    // and a bold title, like the internal pages' heading.
    auto* header=panel_header_->SetLayoutManager(
        std::make_unique<views::BoxLayout>(views::BoxLayout::Orientation::kHorizontal,
            gfx::Insets::VH(0,UiDp(4,native_scale)),UiDp(4,native_scale)));
    header->set_cross_axis_alignment(views::BoxLayout::CrossAxisAlignment::kCenter);
    panel_header_->SetBackground(views::CreateSolidBackground(Background(dark_)));
    back=panel_header_->AddChildView(std::make_unique<views::ImageButton>(
        base::BindRepeating(&Window::BackPanel,base::Unretained(this))));
    back->SetEnabled(!pending_restart_);
    back->SetPreferredSize(gfx::Size(UiTouch(native_scale),UiTouch(native_scale)));back->SetTooltipText(Text("back"));
    back->SetImageModel(views::Button::STATE_NORMAL,ui::ImageModel::FromVectorIcon(
        vector_icons::kArrowBackIcon,Foreground(dark_),UiDp(22,native_scale)));
    auto caption=Text(panel_==Panel::kChoice?choice_key_.c_str():panel_==Panel::kEdit?edit_kind_.c_str():PanelName(panel_));
    // The edit panel shows its error under the field, not in the title.
    if(!status_.empty() && panel_!=Panel::kEdit) caption+=u"  "+status_;
    auto* title=panel_header_->AddChildView(std::make_unique<views::Label>(caption));
    title->SetEnabledColor(Foreground(dark_));
    title->SetFontList(ChromeFont(native_scale,18,true));
    title->SetElideBehavior(gfx::ELIDE_TAIL);
    header->SetFlexForView(title,1);
  }
  if (panel_ == Panel::kConfirm && confirmation_.starts_with("diagnostics_")) {
    tabs_scroll_->SetContents(BuildDiagnosticsConfirmation());
    root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();
    tabs_scroll_->ScrollToPosition(tabs_scroll_->vertical_scroll_bar(), restore);
    LogUpdateUi();
    return;
  }
  if(panel_==Panel::kMenu) {
    auto geometry=Geometry(root_->width(),root_->height(),toolbar_->GetVisible());
    geometry.rounded=base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display");
    geometry.toolbar_height=CurrentCapsuleGeometry().panel_top;
    const auto bounds=geometry.PanelContent(false);
    const double scale=UiScale(navigation_height_,root_->width(),root_->height());
    const GURL page=contents_?contents_->GetLastCommittedURL():GURL();
    auto title=contents_?contents_->GetTitle():std::u16string();
    if(title.empty()) title=base::UTF8ToUTF16(page.spec());
    auto sheet=std::make_unique<MenuSheet>(dark_,geometry.portrait,scale,
        ScreenSafety{geometry.width,geometry.height,geometry.rounded},
        gfx::Point(geometry.width-bounds.x-bounds.width,bounds.y),std::move(title),
        base::UTF8ToUTF16(page.has_host()?page.host():page.scheme()));
    auto control=[&](MenuAction action,const char* label,const gfx::VectorIcon& icon,MenuTile::Role role) {
      auto* tile=sheet->AddControl(std::make_unique<MenuTile>(
          base::BindRepeating(&Window::SelectMenu,base::Unretained(this),action),Text(label),icon,dark_,scale,role));
      if(action==MenuAction::kSettings)tile->SetID(kUpdateSettingsControlId);
      return tile;
    };
    auto* bookmark=control(MenuAction::kBookmark,"menu_bookmark",vector_icons::kStarOldIcon,MenuTile::Role::kChip);
    auto* permissions=control(MenuAction::kPermissions,"menu_permissions",vector_icons::kTuneIcon,MenuTile::Role::kChip);
    const std::array<MenuTile*,8> tiles={
        control(MenuAction::kHistory,"history",vector_icons::kHistoryIcon,MenuTile::Role::kTile),
        control(MenuAction::kBookmarks,"bookmarks",vector_icons::kStarFilledIcon,MenuTile::Role::kTile),
        control(MenuAction::kDownloads,"downloads",vector_icons::kDownloadIcon,MenuTile::Role::kTile),
        control(MenuAction::kProfiles,"profiles",vector_icons::kAccountCircleIcon,MenuTile::Role::kTile),
        control(MenuAction::kPrivacy,"menu_privacy",vector_icons::kCookieIcon,MenuTile::Role::kTile),
        control(MenuAction::kExtensions,"extensions",vector_icons::kExtensionOldIcon,MenuTile::Role::kTile),
        control(MenuAction::kRotation,"rotation",vector_icons::kRefreshIcon,MenuTile::Role::kTile),
        control(MenuAction::kSettings,"settings",vector_icons::kSettingsIcon,MenuTile::Role::kTile)};
    auto* raw=sheet.get();
    auto* power=sheet->AddControl(std::make_unique<MenuTile>(base::BindRepeating(
        [](Window* window,MenuSheet* menu) {
          if(menu->ArmPower(window->Text("shutdown_confirm"),window->Text("shutdown")))
            window->SelectMenu(MenuAction::kShutdown);
        },base::Unretained(this),raw),Text("shutdown"),vector_icons::kCloseIcon,dark_,scale,MenuTile::Role::kPower));
    sheet->SetControls(bookmark,permissions,tiles,power);
    sheet->SetPreferredSize(gfx::Size(bounds.width,sheet->ContentHeight(bounds.width,bounds.height)));
    tabs_scroll_->SetContents(std::move(sheet));root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();LogUpdateUi();return;
  }
  std::unique_ptr<views::View> list;
  if (!internal) {
    list=std::make_unique<views::View>();
    auto* layout=list->SetLayoutManager(std::make_unique<views::BoxLayout>(
        views::BoxLayout::Orientation::kVertical,gfx::Insets(kPageToolsPadding),kPageToolsGap));
    layout->set_cross_axis_alignment(views::BoxLayout::CrossAxisAlignment::kStretch);
  }

  std::optional<gfx::Size> contents_size;
  auto row=[&](std::u16string text,base::RepeatingClosure callback,bool danger=false,bool enabled=true,GURL destination={}) {
    if (internal) {
      internal_rows.push_back({std::move(text),std::move(callback),danger,enabled && !pending_restart_,std::move(destination)});
      return;
    }
    auto* button=list->AddChildView(std::make_unique<views::MdTextButton>(std::move(callback),text));
    StyleChromeButton(button,dark_,native_scale,danger?ChromeButtonRole::kDanger:ChromeButtonRole::kRow);
    button->SetPreferredSize(gfx::Size(root_->width()-2*kPageToolsPadding,UiTouch(native_scale)));
    button->SetEnabled(enabled && !pending_restart_);
  };
  // Structured rows: the internal page draws the role (see InternalPageRow).
  auto style=[&](const char* kind,std::u16string detail={},std::u16string value={},bool checked=false) {
    if(!internal || internal_rows.empty()) return;
    auto& last=internal_rows.back();
    last.kind=kind;last.detail=std::move(detail);last.value=std::move(value);last.checked=checked;
  };
  auto section=[&](const char* label) {
    if(!internal) return;
    internal_rows.push_back({Text(label),{},false,true,{},std::string("section:")+label});
    internal_rows.back().kind="section";
  };
  // An unlabeled group break: the same grouping as a section, drawn as space.
  auto gap=[&](const char* id) {
    if(!internal) return;
    internal_rows.push_back({{},{},false,true,{},std::string("gap:")+id});
    internal_rows.back().kind="section";
  };
  auto link=[&](std::u16string label,GURL target,bool enabled=true) {
    auto callback=base::BindRepeating([](Window* window,const GURL& url) {
      window->OpenInternalAddress(url);
    },base::Unretained(this),target);
    row(std::move(label),std::move(callback),false,enabled,std::move(target));
    style("link");
  };
  auto navigate=[&](const char* label,Panel pane,const char* hint=nullptr){
    link(Text(label),InternalRoute(pane));
    if(hint) style("link",Text(hint));
  };
  auto info=[&](const char* label,std::u16string value) {
    internal_rows.push_back({Text(label),{},false,true,{},label});
    // Short values trail the label; explanations read as a second line.
    if(value.size()<=24) style("info",{},std::move(value));
    else style("info",std::move(value));
  };
  auto choice=[&](const char* key,bool global=false){
    link(Text(key),InternalRoute(Panel::kChoice,key));
    style("choice",{},ValueText(key,global));
  };
  auto edit=[&](const char* key){
    row(Text(key),base::BindRepeating(&Window::BeginEdit,base::Unretained(this),std::string(key),Preference(state_.profile.settings,key),false));
    style("choice",{},ValueText(key,false));
    if(internal) {internal_rows.back().id=key;internal_rows.back().action_key=Preference(state_.profile.settings,key);}
  };
  auto toggle=[&](const char* key,bool global=false,bool enabled=true,std::u16string hint={}) {
    bool checked=PreferenceEnabled(global?state_.global:state_.profile.settings,key);
    if(global && std::string_view(key)=="keyboard_landscape_in_portrait")checked=KeyboardLandscapeInPortrait();
    auto callback=base::BindRepeating(&Window::ChangePreference,base::Unretained(this),
        std::string(key),std::string(checked?"0":"1"),global);
    row(Text(key),std::move(callback),false,enabled);
    style("toggle",std::move(hint),{},checked);
    internal_rows.back().id=key;internal_rows.back().action_key=checked?"0":"1";
  };
  switch(panel_) {
    case Panel::kAnnouncements:internal_rows=BuildAnnouncementRows();break;
    case Panel::kDownloads:internal_rows=BuildDownloadRows();break;
    case Panel::kPageTools: {
      const auto bounds=PageToolsBounds({root_->width(),root_->height(),
          base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display")},
          base::CommandLine::ForCurrentProcess()->HasSwitch("pen-tall-display-ui"),navigation_height_);
      contents_size.emplace(PageToolsContentWidth(bounds.width),
                            PageToolsContentHeight(bounds.width));
      auto form_row=[&](int height) {
        auto* view=list->AddChildView(std::make_unique<views::View>());
        view->SetPreferredSize(gfx::Size(1,height));
        auto* box=view->SetLayoutManager(std::make_unique<views::BoxLayout>(
            views::BoxLayout::Orientation::kHorizontal,gfx::Insets(),kPageToolsColumnGap));
        box->set_cross_axis_alignment(views::BoxLayout::CrossAxisAlignment::kStretch);
        return std::pair{view,box};
      };
      auto button=[&](views::View* parent,views::BoxLayout* box,std::u16string label,
                      std::u16string name,base::RepeatingClosure callback,bool enabled,bool selected,
                      int width=0) {
        auto* control=parent->AddChildView(std::make_unique<views::MdTextButton>(
            std::move(callback),label));
        control->SetMinSize(gfx::Size());
        control->SetCustomPadding(gfx::Insets::VH(0,2));
        control->SetPreferredSize(gfx::Size(width,kPageToolsButtonHeight));
        control->SetTooltipText(name);
        control->SetAccessibleName(name);
        control->SetCornerRadius(8);
        control->SetBgColorOverrideDeprecated(selected?ChromeOutlineColor(dark_):Card(dark_));
        control->SetEnabledTextColors(Foreground(dark_));
        control->SetEnabled(enabled);
        if (!width) box->SetFlexForView(control,1);
        return control;
      };
      auto [actions,actions_layout]=form_row(kPageToolsAddressRowHeight);
      const auto address_action=Text(toolbar_->GetVisible()?"page_tools_hide":"page_tools_show");
      button(actions,actions_layout,address_action,address_action,base::BindRepeating([](Window* w) {
        if (w->panel_!=Panel::kPageTools || !w->CanToggleToolbar()) return;
        w->CancelToolbarVisibility();
        w->toolbar_presentation_.Toggle(w->fullscreen_);
        w->SyncToolbarPresentation();
        w->RebuildPanel();
      },base::Unretained(this)),true,false);
      const auto site_action=Text(EffectiveSiteMode()==SiteMode::kMobile ?
          "page_tools_desktop" : "page_tools_mobile");
      button(actions,actions_layout,site_action,site_action,
          base::BindRepeating(&Window::TogglePageSiteMode,weak_factory_.GetWeakPtr()),true,false);
      auto [rotation,rotation_layout]=form_row(kPageToolsButtonHeight);
      rotation_layout->set_main_axis_alignment(views::BoxLayout::MainAxisAlignment::kCenter);
      const bool automatic=orientation_ && orientation_->state() && orientation_->state()->automatic;
      const bool can_rotate=orientation_ && orientation_->state() &&
          orientation_->state()->phase==PEN_ORIENT_IDLE;
      auto* left_rotation=button(rotation,rotation_layout,u"",Text("rotation_counterclockwise"),
          base::BindRepeating(&Window::RotateOrientation,weak_factory_.GetWeakPtr(),-1),can_rotate,false,kPageToolsButtonHeight);
      left_rotation->SetCornerRadius(kPageToolsButtonHeight/2);
      left_rotation->SetImageModel(views::Button::STATE_NORMAL,ui::ImageModel::FromImageSkia(
          gfx::CanvasImageSource::MakeImageSkia<RotationArrowSource>(false,Foreground(dark_))));
      const auto rotation_action=Text(automatic?"rotation_lock":"auto_rotation");
      auto* rotation_button=button(rotation,rotation_layout,u"",rotation_action,
          base::BindRepeating(&Window::ToggleOrientationLock,weak_factory_.GetWeakPtr()),
          orientation_ && orientation_->state() &&
          (automatic || pen_orientation_sensor_available(&*orientation_->state())),false,kPageToolsButtonHeight);
      rotation_button->SetCornerRadius(kPageToolsButtonHeight/2);
      rotation_button->SetImageModel(views::Button::STATE_NORMAL,ui::ImageModel::FromVectorIcon(
          automatic?vector_icons::kLockIcon:vector_icons::kSyncIcon,Foreground(dark_),18));
      auto* right_rotation=button(rotation,rotation_layout,u"",Text("rotation_clockwise"),
          base::BindRepeating(&Window::RotateOrientation,weak_factory_.GetWeakPtr(),1),can_rotate,false,kPageToolsButtonHeight);
      right_rotation->SetCornerRadius(kPageToolsButtonHeight/2);
      right_rotation->SetImageModel(views::Button::STATE_NORMAL,ui::ImageModel::FromImageSkia(
          gfx::CanvasImageSource::MakeImageSkia<RotationArrowSource>(true,Foreground(dark_))));
      double default_zoom=1;
      base::StringToDouble(Preference(state_.profile.settings,"page_zoom"),&default_zoom);
      const int profile=std::lround(default_zoom*100);
      const int selected=page_zoom_update_.pending>=0?page_zoom_update_.pending:temporary_page_zoom_;
      list->AddChildView(std::make_unique<PageZoomControls>(selected?selected:profile,profile,
          dark_,Text("page_tools_zoom"),Text("page_tools_zoom_out"),Text("page_tools_zoom_in"),Text("page_tools_reset_zoom"),
          base::BindRepeating(&Window::RequestPageZoom,weak_factory_.GetWeakPtr())));
      const size_t columns=PageToolsRatioColumns(bounds.width);
      for (size_t start=0;start<kPageToolsRatioCells;start+=columns) {
        auto [ratios,ratio_layout]=form_row(kPageToolsButtonHeight);
        for (size_t i=start;i<std::min(start+columns,kPageToolsRatioCells);++i) {
          const int width=PageToolsCellWidth(bounds.width,static_cast<int>(i-start));
          if (i==kPageRatios.size()) {
            auto* cell=ratios->AddChildView(std::make_unique<views::View>());
            cell->SetPreferredSize(gfx::Size(width,kPageToolsButtonHeight));
            auto* column=cell->SetLayoutManager(std::make_unique<views::BoxLayout>(
                views::BoxLayout::Orientation::kVertical));
            column->set_cross_axis_alignment(views::BoxLayout::CrossAxisAlignment::kCenter);
            column->set_main_axis_alignment(views::BoxLayout::MainAxisAlignment::kCenter);
            const auto name=Text("page_tools_fit");
            auto* label=cell->AddChildView(std::make_unique<views::Label>(name));
            label->SetFontList(label->font_list().DeriveWithSizeDelta(-2));
            label->SetEnabledColor(Foreground(dark_));
            auto* control=cell->AddChildView(std::make_unique<views::ToggleButton>(
                base::BindRepeating([](Window* w) {
                  if (w->panel_!=Panel::kPageTools) return;
                  w->SetPageCanvasFit(!w->page_canvas_fit_);
                },base::Unretained(this))));
            control->SetAccessibleName(name);
            control->SetTooltipText(name);
            control->SetIsOn(page_canvas_fit_);
            continue;
          }
          const auto label=i?std::u16string(kPageRatios[i]):Text("page_tools_native");
          button(ratios,ratio_layout,label,label,base::BindRepeating([](Window* w,int ratio) {
            if (w->panel_!=Panel::kPageTools) return;
            w->SetPageCanvasRatio(ratio);
            w->RebuildPanel();
          },base::Unretained(this),static_cast<int>(i)),true,page_ratio_==static_cast<int>(i),width);
        }
      }
      auto* audio=form_row(kPageToolsButtonHeight).first;
      page_audio_output_=audio->AddChildView(std::make_unique<views::MdTextButton>(
          base::BindRepeating(&Window::ShowPageToolsAudio,weak_factory_.GetWeakPtr()),Text("audio_output")));
      page_audio_output_->SetHorizontalAlignment(gfx::ALIGN_LEFT);
      page_audio_output_->SetCornerRadius(8);
      page_audio_output_->SetMinSize(gfx::Size());
      page_audio_output_->SetBgColorOverrideDeprecated(Card(dark_));
      page_audio_output_->SetEnabledTextColors(Foreground(dark_));
      page_audio_output_->SetPreferredSize(gfx::Size(
          PageToolsCellWidth(bounds.width,0,static_cast<int>(columns)-1),kPageToolsButtonHeight));
      page_audio_mute_=audio->AddChildView(std::make_unique<views::ImageButton>(
          base::BindRepeating([](Window* window) {
            if(window->audio_routes_ && window->panel_==Panel::kPageTools)
              window->audio_routes_->MuteOrRestore();
          },base::Unretained(this))));
      page_audio_mute_->SetImageHorizontalAlignment(views::ImageButton::ALIGN_CENTER);
      page_audio_mute_->SetImageVerticalAlignment(views::ImageButton::ALIGN_MIDDLE);
      page_audio_mute_->SetPreferredSize(gfx::Size(
          PageToolsCellWidth(bounds.width,static_cast<int>(columns)-1),kPageToolsButtonHeight));
      page_audio_mute_->SetBackground(views::CreateRoundedRectBackground(Card(dark_),8));
      RefreshPageToolsAudio();
      break;
    }
    case Panel::kExtensions:
      // Getting extensions, then what is installed with its state; source
      // management lives at the bottom of the store.
      section("section_get_extensions");
      link(Text("extension_store"),InternalRoute(Panel::kExtensionStore),!extension_operation_pending_);
      style("link",Text("store_hint"));
      row(Text("extension_install_local"),base::BindRepeating(&Window::BeginLocalExtensionInstall,
          base::Unretained(this),std::string()),false,!extension_operation_pending_);
      style("link");
      section("section_installed");
      for (const auto& extension : extension_entries_) {
        link(base::UTF8ToUTF16(extension.name),
            InternalRoute(Panel::kManageExtension,{},extension.id), !extension_operation_pending_);
        style("choice",{},Text(extension.enabled ? "on" : "off"));
      }
      if (extension_entries_.empty()) {row(Text("empty"), {}, false, false);style("note");}
      break;
    case Panel::kExtensionStore:case Panel::kStoreSources:case Panel::kStoreDetail:
      internal_rows=BuildStoreRows();
      break;
    case Panel::kExtensionInstall: {
      // Picker: where we are, the way up, the folder's contents (folders
      // open, packages install), then "choose this folder" as the main
      // action. Confirmation: the extension, its source and the permissions
      // it receives, then install. Callbacks and conditions are unchanged.
      // Cancel sits under the main button, or with the folder controls.
      auto cancel=[&] {
        row(Text("cancel"),base::BindRepeating([](base::WeakPtr<Window> window) {
          if(!window)return;
          window->CancelLocalExtensionInstall();
          window->BackPanel();
        },weak_factory_.GetWeakPtr()));
        style("action");
      };
      const bool busy=extension_install_stage_==LocalInstallStage::Reading ||
          extension_install_stage_==LocalInstallStage::Preparing || extension_install_stage_==LocalInstallStage::Committing;
      if(busy){row(Text("busy"),{},false,false);style("loading");cancel();}
      else if(extension_install_stage_==LocalInstallStage::Confirming && extension_install_info_) {
        row(base::UTF8ToUTF16(extension_install_info_->name),{});
        style("status",Text("version")+u" "+base::UTF8ToUTF16(extension_install_info_->version));
        if(extension_install_info_->store_source.empty()){row(Text("extension_local_source"),{});style("alert",{},{},true);}
        else {row(base::UTF8ToUTF16(extension_install_info_->store_source),{});style("note");}
        section("extension_section_permissions");
        for(const auto& permission:extension_install_permissions_.api_permissions) {
          row(base::UTF8ToUTF16(permission),{});style("info",{},u"API");
        }
        for(const auto& permission:extension_install_permissions_.host_permissions) {
          row(base::UTF8ToUTF16(permission),{});style("info",Text("extension_site_access"));
        }
        if(extension_install_permissions_.api_permissions.empty() && extension_install_permissions_.host_permissions.empty()) {
          row(Text("extension_no_permissions"),{});style("note");
        }
        row(Text(extension_update_target_.empty()?"extension_install_local":"extension_update_local"),
            base::BindRepeating(&Window::CommitLocalExtensionInstall,weak_factory_.GetWeakPtr()));
        style("primary");
        cancel();
      } else {
        row(base::UTF8ToUTF16(extension_directory_),{});style("note");
        if(extensions::InstallPickerPathAllowed(extension_directory_) && extension_directory_!=extensions::kInstallPickerRoot) {
          row(Text("extension_parent_folder"),base::BindRepeating(&Window::BrowseLocalExtensionDirectory,
              weak_factory_.GetWeakPtr(),base::FilePath(extension_directory_).DirName().value()));
          style("link");
        }
        row(Text("reload"),base::BindRepeating(&Window::BrowseLocalExtensionDirectory,
            weak_factory_.GetWeakPtr(),extension_directory_));
        style("action");
        if(extension_directory_installable_) {
          row(Text("extension_install_folder"),base::BindRepeating(&Window::PrepareLocalExtensionInstall,
              weak_factory_.GetWeakPtr(),extension_directory_,std::nullopt));
          style("primary",Text("extension_install_folder_hint"));
        }
        cancel();
        section("extension_section_contents");
        for(const auto& [path,directory]:extension_local_entries_) {
          row(base::UTF8ToUTF16(base::FilePath(path).BaseName().value()),directory?base::BindRepeating(&Window::BrowseLocalExtensionDirectory,
              weak_factory_.GetWeakPtr(),path):base::BindRepeating(&Window::PrepareLocalExtensionInstall,
              weak_factory_.GetWeakPtr(),path,std::nullopt));
          if(directory)style("link");else style("action",Text("extension_package"));
        }
        if(extension_local_entries_.empty()){row(Text("extension_folder_empty"),{},false,false);style("note");}
      }
      break;
    }
    case Panel::kManageExtension: {
      // The extension and its switch, then what it can do, then removal.
      const auto found = std::find_if(extension_entries_.begin(), extension_entries_.end(),
          [this](const auto& entry) { return entry.id == selected_extension_; });
      if (found == extension_entries_.end()) { row(Text("empty"), {}, false, false); style("note"); break; }
      row(base::UTF8ToUTF16(found->name), {});
      style("status", Text("version") + u" " + base::UTF8ToUTF16(found->version));
      row(Text("extension_enabled"),
          base::BindRepeating(&Window::RunExtensionOperation, base::Unretained(this),
              found->enabled ? extensions::Operation::kDisable : extensions::Operation::kEnable),
          false, !extension_operation_pending_);
      style("toggle", {}, {}, found->enabled);
      section("extension_section_actions");
      if (found->has_action) {
        row(Text("extension_action"), base::BindRepeating(&Window::RunExtensionOperation,
            base::Unretained(this), extensions::Operation::kInvokeAction), false,
            !extension_operation_pending_ && CanInvokeExtensionAction(found->id));
        style("action");
      }
      if (found->has_options) {
        row(Text("extension_options"), base::BindRepeating(&Window::RunExtensionOperation,
            base::Unretained(this), extensions::Operation::kOpenOptions), false, found->enabled && !extension_operation_pending_);
        style("link");
      }
      row(Text("reload"), base::BindRepeating(&Window::RunExtensionOperation,
          base::Unretained(this), extensions::Operation::kReload), false, !extension_operation_pending_);
      style("action");
      row(Text("extension_update_local"),base::BindRepeating(&Window::BeginLocalExtensionInstall,
          base::Unretained(this),found->id),false,!extension_operation_pending_);
      style("link",Text("extension_update_local_hint"));
      row(Text("extension_remove"), base::BindRepeating(&Window::ConfirmAction,
          base::Unretained(this), std::string("extension_remove"), int64_t(0)), true, !extension_operation_pending_);
      style("danger");
      break;
    }
    case Panel::kSettings:
      navigate("web",Panel::kWeb,"web_hint");navigate("startup",Panel::kStartup,"startup_hint");
      navigate("proxy",Panel::kProxy);style("choice",{},ValueText("proxy_mode",false));
      navigate("privacy",Panel::kPrivacy,"privacy_hint");
      navigate("language",Panel::kLanguage);style("choice",{},ValueText("language",false));
      gap("device");
      navigate("appearance",Panel::kAppearance,"appearance_hint");
      if (audio_routes_) navigate("audio_output", Panel::kAudioOutput);
      navigate("rotation",Panel::kRotation,"rotation_hint");
      navigate("performance",Panel::kPerformance,"performance_hint");
      gap("about");
      navigate("about",Panel::kAbout,"about_hint");break;
    case Panel::kPerformance:
      toggle("release_npu_memory",true,!performance_saving_ && state_.profile.id!=0 &&
          (performance_npu_supported_ || PreferenceEnabled(state_.global,"release_npu_memory")),Text("release_npu_memory_hint"));
      row(Text("npu_state"),{});
      style("status",Text(("npu_"+performance_npu_phase_).c_str()));
      navigate("background_settings",Panel::kBackground);
      style("choice",{},Text(("background_"+Preference(state_.global,"background_mode")).c_str()));
      break;
    case Panel::kBackground:
      for(const char* mode:{"close","freeze","slow"}) {
        row(Text((std::string("background_")+mode).c_str()),base::BindRepeating(&Window::ChangePreference,
            base::Unretained(this),std::string("background_mode"),std::string(mode),true),false,
            !performance_saving_ && state_.profile.id!=0);
        style("option",Text((std::string("background_")+mode+"_hint").c_str()),{},
            Preference(state_.global,"background_mode")==mode);
        internal_rows.back().id=std::string("background-")+mode;
      }
      break;
    case Panel::kProxy: {
      toggle("captive_portal_detection");
      const auto network=portal_?portal_->state():Portal::State::kUnknown;
      const char* network_text=network==Portal::State::kChecking?"portal_checking":
          network==Portal::State::kOnline?"portal_online":network==Portal::State::kLogin?"portal_required":
          network==Portal::State::kOffline?"portal_offline":network==Portal::State::kDisabled?"portal_disabled":"portal_unknown";
      internal_rows.push_back({Text(network_text),{},false,true,{},"portal-status"});
      style(network==Portal::State::kLogin?"alert":"note");
      row(Text("portal_check"),base::BindRepeating(&Window::CheckPortal,base::Unretained(this)),false,
          network!=Portal::State::kChecking && network!=Portal::State::kDisabled);style("action");
      if(network==Portal::State::kLogin) {
        row(Text("portal_login"),base::BindRepeating(&Window::OpenPortalLogin,base::Unretained(this)));style("primary");
      }
      // Inline mode choice (each option explains itself), the server group
      // only for manual mode, and the routing scope as a footnote. Saving or
      // a failure leads the page only while it applies. Saving and validation
      // are unchanged (ChangePreference); this only arranges what they report.
      const auto mode=Preference(state_.profile.settings,"proxy_mode");
      const auto server=Preference(state_.profile.settings,"proxy_server");
      const auto endpoint=ParseProxyEndpoint(server);
      const bool saving=proxy_saving_ || status_==Text("busy");
      const bool failed=!saving && !status_.empty();
      if (saving || failed) {
        internal_rows.push_back({saving?Text("proxy_saving"):status_,{},false,true,{},"proxy-status"});
        style(saving?"note":"alert");
      }
      section("proxy_mode");
      for(const char* value:{"system","direct","manual"}) {
        row(Text((std::string("proxy_")+value).c_str()),base::BindRepeating(&Window::ChangePreference,
            base::Unretained(this),std::string("proxy_mode"),std::string(value),false),false,!saving);
        style("option",Text((std::string("proxy_status_")+value).c_str()),{},mode==value);
        internal_rows.back().id=std::string("proxy-mode-")+value;internal_rows.back().action_key=value;
      }
      if(mode=="manual") {
        section("proxy_server");
        row(server.empty()?Text("proxy_server_unset"):base::UTF8ToUTF16(server),
            base::BindRepeating(&Window::BeginEdit,base::Unretained(this),std::string("proxy_server"),
                server,false),false,!saving);
        style("link",Text("proxy_format_short"));
        internal_rows.back().id="proxy_server";internal_rows.back().action_key=server;
        if(!endpoint) {
          internal_rows.push_back({Text("proxy_invalid_short"),{},false,true,{},"proxy-invalid"});
          style("alert");
        } else if(!endpoint->loopback) {
          internal_rows.push_back({Text(endpoint->encrypted?"proxy_tls_short":"proxy_plain_short"),
              {},false,true,{},"proxy-security"});
          style("alert",{},{},true);
        }
        const auto* test=proxy_test_?&proxy_test_->result():nullptr;
        const bool running=test && test->phase!=ProxyTest::Phase::kDone;
        row(Text(running?"proxy_testing":"proxy_test"),base::BindRepeating(&Window::TestProxy,
            base::Unretained(this)),false,!saving && endpoint.has_value() && !running);
        style("action");internal_rows.back().id="proxy-test";
        if(test) {
          const char* label=test->phase==ProxyTest::Phase::kResolving?"proxy_test_dns":
              test->phase==ProxyTest::Phase::kConnecting?"proxy_test_connect":
              test->phase==ProxyTest::Phase::kFetching?"proxy_test_ip":
              test->error==net::OK?"proxy_test_success":test->reachable?"proxy_test_lookup_failed":"proxy_test_unreachable";
          std::u16string message=Text(label);
          if(!test->ip.empty())message+=u"\n"+base::UTF8ToUTF16(test->ip);
          if(test->error!=net::OK)message+=u"\n"+base::UTF8ToUTF16(net::ErrorToShortString(test->error));
          if(test->http_status && test->http_status!=200)message+=u" (HTTP "+base::NumberToString16(test->http_status)+u")";
          internal_rows.push_back({std::move(message),{},false,true,{},"proxy-test-result"});
          style(test->error==net::OK?"note":"alert");
        }
        internal_rows.push_back({Text("proxy_test_notice"),{},false,true,{},"proxy-test-notice"});style("note");
      }
      internal_rows.push_back({Text("proxy_scope")+u"："+Text("proxy_scope_help"),{},false,true,{},"proxy_scope"});
      style("note");
      break;
    }
    case Panel::kAudioOutput: {
      // Where sound goes now, then the choice: follow headsets (switch) and
      // the outputs with the current one checked; gain and mute last.
      // AudioRoutes calls are unchanged; the switch's off is "speaker".
      if (!audio_routes_) break;
      const auto& audio = audio_routes_->state();
      auto output = Text(audio.unavailable() ? "audio_not_ready" :
                         !audio.ready() ? "audio_switching" :
                         audio.target().empty() ? "audio_speaker" : "audio_bluetooth");
      if (audio.muted()) output += u" · " + Text("audio_muted");
      if (audio.unavailable()) {row(std::move(output),{});style("alert");}
      else info("audio_output", std::move(output));
      if (!audio.ready()) {
        row(Text("audio_retry"), base::BindRepeating(&AudioRoutes::Retry, base::Unretained(audio_routes_.get())));
        style("action");
      }
      row(Text("audio_follow"), audio.speaker_only() ?
          base::BindRepeating(&AudioRoutes::Follow, base::Unretained(audio_routes_.get())) :
          base::BindRepeating(&AudioRoutes::Select, base::Unretained(audio_routes_.get()), std::string()));
      style("toggle", {}, {}, !audio.speaker_only());
      section("audio_section_output");
      row(Text("audio_speaker"), base::BindRepeating(&AudioRoutes::Select,
           base::Unretained(audio_routes_.get()), std::string()));
      style("option", {}, {}, audio.ready() && audio.target().empty());
      for (const auto& device : audio_routes_->outputs()) {
        row(OutputName(device,Text("audio_bluetooth")), base::BindRepeating(&AudioRoutes::Select,
            base::Unretained(audio_routes_.get()), device.address));
        style("option",{},{},audio.ready() && device.address == audio.target());
      }
      section("audio_section_volume");
      const auto gain=Preference(state_.global,"audio_gain");
      row(Text("audio_gain"),
          base::BindRepeating(&Window::BeginEdit,weak_factory_.GetWeakPtr(),
                              std::string("audio_gain"),gain,false));
      style("choice",{},base::UTF8ToUTF16(gain)+u"%");
      row(Text("audio_mute"),
          base::BindRepeating(&AudioRoutes::MuteOrRestore,
                              base::Unretained(audio_routes_.get())),
          false, audio.ready() || !audio.muted());
      style("toggle", audio.protected_mute() ? Text("audio_muted") : std::u16string(), {}, audio.muted());
      break;
    }
    case Panel::kAppearance: {
      section("section_theme");
      choice("ui_theme",true);
      section("section_toolbar");
      toggle("toolbar_auto_hide",true);toggle("toolbar_gesture_in_immersive",true);
      toggle("page_tools_in_fullscreen",true);
      section("section_display");
      if (LocalKeyboardStripPanel(root_->width(),root_->height()))
        toggle("keyboard_landscape_in_portrait",true);
      std::u16string rate=Text("screen_refresh_unknown");
      if(display_refresh_millihz_>0) {
        const int hundredths=(display_refresh_millihz_+5)/10;
        rate=base::NumberToString16(hundredths/100)+u"."+(hundredths%100<10 ? u"0" : u"")+
             base::NumberToString16(hundredths%100)+u" Hz";
      }
      toggle("gpu_acceleration",true,true,Text("renderer")+u"："+Text(Renderer().c_str()));
      choice("page_zoom");choice("default_font_size");
      toggle("prefer_60hz",true,true,Text("screen_refresh_rate")+u" "+rate);
      break;
    }
    case Panel::kWeb:
      choice("site_profile");toggle("javascript_enabled");toggle("autoplay_requires_gesture");toggle("smooth_scrolling");toggle("block_popups");break;
    case Panel::kStartup:
      toggle("direct_browser",true,state_.profile.id!=0);toggle("restore_tabs");
      navigate("rotation",Panel::kRotation);style("choice",{},Text(CurrentBrowserMode().c_str()));
      section("section_search");
      choice("search_engine");edit("custom_search_template");edit("home_url");break;
    case Panel::kPrivacy:
    case Panel::kManageProfile:
      // Settings first, the clearing actions as their own group, and (for a
      // profile) deletion as the last, separate button.
      if(panel_==Panel::kManageProfile) {
        row(Text("rename_profile"),base::BindRepeating(&Window::BeginEdit,base::Unretained(this),std::string("rename_profile"),state_.profile.name,false),false,state_.profile.id!=0);
        style("choice",{},base::UTF8ToUTF16(state_.profile.name));
      }
      choice("cookie_policy");
      if(panel_==Panel::kPrivacy) navigate("site_permissions",Panel::kPermissions);
      if(panel_==Panel::kPrivacy) navigate("diagnostics",Panel::kDiagnostics);
      section("privacy_section_clear");
      for(const char* action:{"clear_site","clear_cache","clear_history"}) {
        row(Text(action),base::BindRepeating(&Window::ConfirmAction,base::Unretained(this),std::string(action),int64_t(0)),true);
        style("action");
      }
      if(panel_==Panel::kManageProfile) {
        row(Text("delete_profile"),base::BindRepeating(&Window::ConfirmAction,base::Unretained(this),std::string("delete_profile"),state_.profile.id),true,!state_.profile.is_default && state_.profile.id!=0);
        style("danger");
      }
      break;
    case Panel::kPermissions: {
      auto& permissions = static_cast<BrowserContext*>(context_.get())->capture_permissions();
      auto* main = contents_->GetPrimaryMainFrame();
      // The page, then one row per device: its state on the right, the
      // reason (and a different requesting origin) below, and its control
      // under it. Reset and the scope note close the page.
      const auto embedding=base::UTF8ToUTF16(main->GetLastCommittedOrigin().Serialize());
      info("capture_page",embedding);
      section("capture_section_devices");

      auto permission_row = [&](content::RenderFrameHost* target,unsigned mask,const char* event_reason) {
        const auto origin=base::UTF8ToUTF16(target->GetLastCommittedOrigin().Serialize());
        const auto state=Text(PermissionState(target,mask,event_reason));
        auto detail=Text(event_reason);
        if(detail==state)detail.clear();
        if(origin!=embedding)detail+=(detail.empty()?u"":u"\n")+Text("capture_from")+u" "+origin;
        row(Text(mask==1?"capture_mic":mask==2?"capture_camera":"capture_other"),{});
        style("info",std::move(detail),state);
        if(!mask)return;
        const bool blocked = std::string_view(permissions.PeekReason(target,mask))=="capture_blocked_page";
        const bool active = capture_sessions_->HasLease(target,mask,false);
        const auto document = target->GetWeakDocumentPtr();
        const auto epoch = panel_epoch_;
        row(Text(blocked ? "capture_reset_one" : active ? "capture_stop_block" : mask==1 ? "capture_block_mic" : "capture_block_camera"),
            base::BindRepeating([](base::WeakPtr<Window> window, content::WeakDocumentPtr document,
                uint64_t epoch, unsigned mask, bool blocked) {
              auto* frame = document.AsRenderFrameHostIfValid();
              if(!window || !window->AcceptPanelReply(epoch) || !frame ||
                  content::WebContents::FromRenderFrameHost(frame)!=window->contents_.get())return;
              static_cast<BrowserContext*>(window->context_.get())->capture_permissions()
                  .SetDocumentBlocked(frame,mask,!blocked);
            },weak_factory_.GetWeakPtr(),document,epoch,mask,blocked),!blocked);
      };
      auto events=permissions.Events();
      unsigned displayed=0;
      for(auto event=events.rbegin();event!=events.rend();++event) {
        auto* frame=event->document.AsRenderFrameHostIfValid();
        if(!frame || content::WebContents::FromRenderFrameHost(frame)!=contents_.get())continue;
        permission_row(frame,event->mask,event->reason);++displayed;
      }
      if(!displayed)
        for(unsigned mask : {1u,2u})permission_row(main,mask,permissions.PeekReason(main,mask));
      row(Text("capture_reset_page"),base::BindRepeating([](base::WeakPtr<Window> window) {
        if(!window || window->closing_ || window->exiting_)return;
        static_cast<BrowserContext*>(window->context_.get())->capture_permissions()
            .RevokeDocument(window->contents_->GetPrimaryMainFrame());
        if(window) {window->status_=window->Text("capture_ask");window->RebuildPanel();}
      },weak_factory_.GetWeakPtr()));
      style("action");
      internal_rows.push_back({Text("capture_scope_document"),{},false,true,{},"capture-scope"});style("note");
      break;
    }
    case Panel::kLanguage:choice_key_="language";choice_global_=false;[[fallthrough]];
    case Panel::kChoice: {
      std::vector<std::string> values;
      auto key=choice_key_;
      if(key=="language") values={"zh-CN","en-US"};else if(key=="ui_theme") values={"light","dark"};
      else if(key=="site_profile") values={"mobile","desktop"};else if(key=="cookie_policy") values={"0","1","2"};
      else if(key=="page_zoom") values={"0.75","0.9","1","1.1","1.25"};else if(key=="default_font_size") values={"14","16","20"};
      else if(key=="search_engine") values={"baidu","bing","google","custom"};
      else if(key=="proxy_mode") values={"system","direct","manual"};
      auto selected=Preference(choice_global_?state_.global:state_.profile.settings,key);
      for(const auto& value:values) {
        std::u16string label=key=="page_zoom"||key=="default_font_size"?base::UTF8ToUTF16(value):key=="cookie_policy"?Text(value=="0"?"cookies_all":value=="1"?"cookies_third_party":"cookies_never"):Text(value.c_str());
        if(key=="proxy_mode")label=Text(("proxy_"+value).c_str());
        auto callback=base::BindRepeating([](Window* window,std::string key,std::string value) {
          if(key=="search_engine" && value=="custom" && !ValidSearchTemplate(Preference(window->state_.profile.settings,"custom_search_template"))) {
            window->BeginEdit("custom_search_template","",true);return;
          }
          window->ChangePreference(key,value,window->choice_global_);
        },base::Unretained(this),key,value);
        row(std::move(label),std::move(callback),false,key!="proxy_mode" || !proxy_saving_);
        style("option",{},{},value==selected);
        if(internal) {internal_rows.back().id=key+":"+value;internal_rows.back().action_key=value;}
      }
      break;
    }
    case Panel::kProfiles:
      // Who is browsing (profiles and guest, the current one checked), then
      // adding and managing as a separate group.
      section("profiles_section_switch");
      for(const auto& profile:state_.profiles) {
        row(base::UTF8ToUTF16(profile.name),base::BindRepeating(&Window::SwitchProfile,base::Unretained(this),profile.id,false));
        style("option",{},{},profile.id==state_.profile.id);
      }
      row(Text("guest"),base::BindRepeating(&Window::SwitchProfile,base::Unretained(this),int64_t(0),true));
      style("option",{},{},state_.profile.id==0);
      section("profiles_section_manage");
      row(Text("new_profile"),base::BindRepeating(&Window::BeginEdit,base::Unretained(this),std::string("new_profile"),std::string(),false),false,state_.profiles.size()<8);
      style("link",state_.profiles.size()<8?std::u16string():Text("profiles_full"));
      navigate("manage_profile",Panel::kManageProfile);break;
    case Panel::kHistory:
    case Panel::kBookmarks: {
      // One continuous list. The row opens the page; its trailing x asks to
      // delete it through the existing confirmation.
      if(page_offset_>0) {
        internal_rows.push_back({u"",{},false,true,{},"spacer"});
        internal_rows.back().kind="spacer";internal_rows.back().index=page_offset_;
      }
      for(size_t i=0;i<pages_.size();++i) {
        const auto& page=pages_[i];
        const GURL url(page.url);
        auto title=base::UTF8ToUTF16(page.title.empty()?page.url:page.title);
        const auto id=base::NumberToString(page.id);
        row(title,base::BindRepeating([](Window* w,std::string url){w->ClosePanel();w->Load(GURL(url));},
            base::Unretained(this),page.url));
        auto& entry=internal_rows.back();
        entry.id="open:"+id;entry.action_key=page.url;entry.kind="action";
        entry.detail=base::UTF8ToUTF16(url.has_host()?url.host():page.url);
        if(panel_==Panel::kBookmarks) {
          // A letter tile and host + path, so two pages of one site differ.
          entry.kind="site";entry.value=SiteMark(title,url.has_host()?url.host():std::string());
          if(url.has_host() && url.path()!="/")entry.detail+=base::UTF8ToUTF16(url.path());
        }
        entry.index=page_offset_+static_cast<int>(i);
        row(Text("delete")+u" "+title,base::BindRepeating(&Window::ConfirmAction,base::Unretained(this),
            std::string(panel_==Panel::kBookmarks?"delete_bookmark":"delete_visit"),page.id),true);
        internal_rows.back().id="delete:"+id;internal_rows.back().kind="remove";
      }
      if(pages_.empty() && !page_loading_) {
        const bool bookmarks=panel_==Panel::kBookmarks;
        row(Text(bookmarks?"bookmarks_empty":"empty"),{},false,false);internal_rows.back().kind=bookmarks?"empty":"note";
        if(bookmarks)internal_rows.back().detail=Text("bookmarks_empty_hint");
      }
      if(pages_has_next_ || page_loading_) {
        internal_rows.push_back({Text("loading"),{},false,true,{},"loading"});
        internal_rows.back().kind="loading";
      }
      break;
    }
    case Panel::kRotation: {
      const auto state=orientation_?orientation_->state():std::nullopt;
      auto mode=CurrentBrowserMode();
      if(state && pen_orientation_calibrating(state->calibration_step)) {
        // Two-step wizard: progress, illustration, instruction, then actions.
        const bool first=state->calibration_step==PEN_CALIBRATION_UPRIGHT ||
            state->calibration_step==PEN_CALIBRATION_CAPTURE_FIRST;
        const bool capturing=state->calibration_step==PEN_CALIBRATION_CAPTURE_FIRST ||
            state->calibration_step==PEN_CALIBRATION_CAPTURE_SECOND;
        internal_rows.push_back({Text(first?"rotation_step_1":"rotation_step_2"),{},false,true,{},"steps"});
        style("steps",{},first?u"1/2":u"2/2");
        internal_rows.push_back({Text(first?"rotation_calibration_first":"rotation_calibration_second"),{},false,true,{},"hero"});
        style("hero");
        internal_rows.back().rotation_demo=first?1:2;
        const bool native_landscape=pen_orientation_native_landscape(&*state);
        internal_rows.back().rotation_landscape=native_landscape;
        internal_rows.push_back({Text(first?(native_landscape?"rotation_calibration_first_hint":"rotation_calibration_portrait_hint"):
            "rotation_calibration_second_hint"),
            {},false,true,{},"hint"});
        style("note");
        if(state->reason==PEN_ORIENT_INVALID_SAMPLE || state->reason==PEN_ORIENT_STORAGE) {
          internal_rows.push_back({Text(state->reason==PEN_ORIENT_STORAGE?"rotation_storage":"rotation_calibration_invalid"),
              {},false,true,{},"error"});
          style("alert");
        }
        row(Text(capturing?"rotation_calibration_sampling":first?"rotation_calibration_ready":"rotation_calibration_complete"),
            base::BindRepeating([](Window* w){if(w->orientation_)w->orientation_->Request(PEN_ORIENT_CALIBRATE_NEXT);},
              base::Unretained(this)),false,!capturing && state->sensor==PEN_SENSOR_OK);
        style("primary",{},{},capturing);
        row(Text("cancel"),base::BindRepeating([](Window* w){
          if(w->orientation_)w->orientation_->Request(PEN_ORIENT_CALIBRATE_CANCEL);
        },base::Unretained(this)));
        style("action");
        break;
      }
      const char* status="rotation_interface_unavailable";
      bool failed=!state;
      if(state) {
        status=state->sensor==PEN_SENSOR_UNAVAILABLE?"rotation_sensor_unavailable":
            state->sensor==PEN_SENSOR_CHECKING?"rotation_sensor_checking":
            state->sensor==PEN_SENSOR_BUSY?"rotation_sensor_busy":
            state->sensor==PEN_SENSOR_CONTROL_FAILED?"rotation_sensor_control_failed":
            state->sensor==PEN_SENSOR_READ_FAILED?"rotation_sensor_read_failed":
            state->sensor==PEN_SENSOR_RESTORE_FAILED?"rotation_sensor_restore_failed":
            state->sensor==PEN_SENSOR_HELPER_FAILED?"rotation_sensor_helper_failed":
            state->reason==PEN_ORIENT_TIMEOUT?"rotation_timeout":state->reason==PEN_ORIENT_STORAGE?"rotation_storage":
            state->reason==PEN_ORIENT_INVALID_GEOMETRY?"rotation_invalid_geometry":
            state->reason==PEN_ORIENT_INTERRUPTED?"rotation_interrupted":
            state->reason==PEN_ORIENT_INVALID_SAMPLE?"rotation_calibration_invalid":
            state->phase!=PEN_ORIENT_IDLE?"rotation_changing":
            state->reason==PEN_ORIENT_CALIBRATION_REQUIRED?"rotation_calibration_required":
            state->calibration_step==PEN_CALIBRATION_DONE?"rotation_calibration_done":
            state->automatic?"auto_rotation":"rotation_locked";
        const std::string_view name(status);
        failed=name!="auto_rotation" && name!="rotation_locked" && name!="rotation_changing" &&
            name!="rotation_sensor_checking" &&
            name!="rotation_calibration_done" && name!="rotation_calibration_required";
      }
      // No status card: the toggle and the selected tile already show the
      // mode and orientation. Problems lead the page as an alert (red, or
      // amber when calibration is only advised); transient progress is the
      // toggle's second line.
      const std::string_view name(status);
      if (failed || name=="rotation_calibration_required") {
        internal_rows.push_back({Text(status),{},false,true,{},"rotation-status"});
        style("alert",{},{},!failed);
      }
      row(Text("auto_rotation"),base::BindRepeating(&Window::ToggleOrientationLock,weak_factory_.GetWeakPtr()),
          false,state && (state->automatic || pen_orientation_sensor_available(&*state)));
      style("toggle",name=="rotation_changing" || name=="rotation_calibration_done" || name=="rotation_sensor_checking"?Text(status):
          std::u16string(),{},state && state->automatic);
      if(state) {
        row(Text("rotation_calibrate"),base::BindRepeating([](Window* w){
          if(w->orientation_)w->orientation_->Request(PEN_ORIENT_CALIBRATE);
        },base::Unretained(this)),false,pen_orientation_sensor_available(&*state) && state->phase==PEN_ORIENT_IDLE);
        style("link",Text("rotation_calibrate_hint"));
      }
      section("rotation_fixed");
      constexpr std::pair<const char*,const char16_t*> kModes[]={
          {"native",u"0"},{"rotate90",u"90"},{"rotate180",u"180"},{"rotate270",u"270"}};
      for(const auto& [value,degrees]:kModes) {
        row(Text(value),base::BindRepeating(&Window::Rotate,base::Unretained(this),std::string(value)),
            false,state.has_value());
        style("tile",{},degrees,mode==value);
      }
      break;
    }
    case Panel::kConfirm: {
      // A question naming what is affected, what follows from it, then the
      // destructive button and cancel.
      const bool enabled = confirmation_ != "extension_remove" || !extension_operation_pending_;
      const auto question=Text(("confirm_q_"+confirmation_).c_str());
      const auto subject=ConfirmationSubject();
      auto consequence=Text(("confirm_c_"+confirmation_).c_str());
      if(consequence==u"?")consequence=Text("confirm_c_default");
      row(question==u"?"?Text(confirmation_.starts_with("delete_")?"delete":confirmation_.c_str()):question,{},true,false);
      style("status",subject.empty()?consequence:subject+u"\n"+consequence);
      row(Text("confirm"),base::BindRepeating(&Window::PerformConfirmedAction,base::Unretained(this)),true,enabled);
      style("danger");
      row(Text("cancel"),base::BindRepeating(&Window::BackPanel,base::Unretained(this)),false,enabled);
      style("action");break;
    }
    case Panel::kAbout:
      info("app_version",CurrentApplicationVersion());
      navigate("update",Panel::kUpdate);
      info("engine_version",u"Chromium " +base::UTF8ToUTF16(std::string(PEN_BROWSER_VERSION)));
      navigate("announcements",Panel::kAnnouncements);
      navigate("dino",Panel::kDino);
      info("profiles",base::UTF8ToUTF16(state_.profile.name));
      info("renderer",Text(Renderer().c_str()));
      info("display",base::NumberToString16(root_->width())+u"×"+base::NumberToString16(root_->height())+u"  "+Text(CurrentBrowserMode().c_str()));
      break;
    case Panel::kUpdate:
      internal_rows=BuildUpdateRows();
      break;
    case Panel::kDiagnostics:
      internal_rows=BuildDiagnosticsRows();
      break;
    case Panel::kDino:break;
    case Panel::kInternalError:
      // Centered empty state with a mark from the value; the capsule's back
      // button is the way out.
      row(Text("internal_page_missing"),{},false,false);
      style("empty",Text("internal_page_missing_hint"),u"!");
      break;
    case Panel::kEdit:
      if (edit_kind_=="audio_gain") {
        const bool enabled=status_!=Text("busy");
        const int current=AudioGainPercent(Preferences{{"audio_gain",edit_value_}});
        auto* slider=list->AddChildView(std::make_unique<PercentSliderControls>(
            current,kAudioGainDefault,dark_,Text("audio_gain"),Text("audio_gain_reset"),
            base::BindRepeating([](base::WeakPtr<Window> window,int value) {
              if(window && window->panel_==Panel::kEdit && window->edit_kind_=="audio_gain")
                window->edit_value_=std::to_string(value);
            },weak_factory_.GetWeakPtr()),kAudioGainMin,kAudioGainMax,kAudioGainStep,kAudioGainDefault));
        slider->SetCanProcessEventsWithinSubtree(enabled);
        row(Text("confirm"),base::BindRepeating([](base::WeakPtr<Window> window) {
          if(window && window->panel_==Panel::kEdit && window->edit_kind_=="audio_gain")
            window->ChangePreference("audio_gain",window->edit_value_,true);
        },weak_factory_.GetWeakPtr()),false,enabled);
        StyleChromeButton(static_cast<views::MdTextButton*>(list->children().back().get()),dark_,native_scale,
                          ChromeButtonRole::kPrimary);
        break;
      }
      editor_=list->AddChildView(std::make_unique<views::Textfield>());
      editor_->SetPreferredSize(gfx::Size(root_->width()-2*kPageToolsPadding,UiDp(52,native_scale)));
      StyleChromeTextfield(editor_,dark_);
      StyleChromeEditor(editor_,dark_,native_scale);
      editor_->SetText(base::UTF8ToUTF16(edit_value_));
      editor_->SetTextInputType(edit_kind_=="home_url"||edit_kind_=="custom_search_template"||edit_kind_=="store_source"||edit_kind_=="proxy_server"?ui::TEXT_INPUT_TYPE_URL:ui::TEXT_INPUT_TYPE_TEXT);
      editor_->SetAccessibleName(Text(edit_kind_.c_str()));
      if(keyboard_) keyboard_->RegisterEditor(editor_,edit_kind_,base::BindRepeating(&Window::ConfirmEdit,base::Unretained(this),edit_kind_));
      {
        // Below the field: the error (red), what to enter, and a save button
        // doing what the keyboard's enter does.
        auto paragraph=[&](std::u16string text,SkColor color) {
          auto* label=list->AddChildView(std::make_unique<views::Label>(std::move(text)));
          label->SetMultiLine(true);label->SetAllowCharacterBreak(true);
          label->SetHorizontalAlignment(gfx::ALIGN_LEFT);
          label->SetFontList(ChromeFont(native_scale,14));label->SetEnabledColor(color);
          label->SizeToFit(std::max(1,root_->width()-2*kPageToolsPadding));
        };
        const auto palette=ChromePalette(dark_);
        if(!status_.empty()) paragraph(status_,palette.danger);
        if(edit_kind_=="store_source") paragraph(Text("store_source_hint"),palette.muted);
        row(Text("save"),base::BindRepeating([](base::WeakPtr<Window> window,std::string kind) {
          if(window && window->panel_==Panel::kEdit && window->edit_kind_==kind && window->editor_)
            window->ConfirmEdit(kind,std::u16string(window->editor_->GetText()));
        },weak_factory_.GetWeakPtr(),edit_kind_));
        StyleChromeButton(static_cast<views::MdTextButton*>(list->children().back().get()),dark_,native_scale,
                          ChromeButtonRole::kPrimary);
      }
      break;
    default:break;
  }
  if (internal) {
    if (!internal_contents_) {
      internal_contents_=content::WebContents::Create(content::WebContents::CreateParams(context_.get()));
      InternalPage::CreateForWebContents(internal_contents_.get());
      internal_view_->SetWebContents(internal_contents_.get());
      InternalPage::FromWebContents(internal_contents_.get())->SetChangedCallback(
          base::BindRepeating(&Window::OnInternalPageChanged,weak_factory_.GetWeakPtr()));
      InternalPage::FromWebContents(internal_contents_.get())->SetVisibleRowsCallback(
          base::BindRepeating(&Window::OnInternalRowsVisible,weak_factory_.GetWeakPtr()));
    }
    auto title=Text(panel_==Panel::kChoice?choice_key_.c_str():PanelName(panel_));
    // The title goes to the capsule; a pending status leads the page (the
    // proxy page places its own).
    if (!status_.empty() && panel_!=Panel::kProxy) {
      InternalPageRow status{status_,{}};
      status.id="page-status";status.kind="note";
      internal_rows.insert(internal_rows.begin(),std::move(status));
    }
    internal_route_=route;internal_title_=title;
    CancelToolbarVisibility();
    internal_view_->SetVisible(true);
    const bool rounded=base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display");
    const bool tall_display=base::CommandLine::ForCurrentProcess()->HasSwitch("pen-tall-display-ui");
    const ScreenSafety safe{root_->width(),root_->height(),rounded};
    const auto expanded=CapsuleBounds(safe.width,safe.height,0,0,0,0,false,true,rounded,false,
        UsesLargeNavigation(safe.width,safe.height,tall_display),navigation_height_,-1,portrait_navigation_);
    const double scale=UiScale(navigation_height_,safe.width,safe.height);
    internal_view_->SetBackground(views::CreateSolidBackground(Background(dark_)));
    internal_contents_->SetPageBaseBackgroundColor(Background(dark_));
    InternalPage::FromWebContents(internal_contents_.get())->Present(route,std::move(title),
        std::move(internal_rows),dark_,expanded.panel_top+12,14+safe.corner_inset(),
        internal_index_>=0?base::NumberToString(internal_entries_[internal_index_].key):route.spec(),
        scale,panel_==Panel::kAnnouncements ? "single" : InternalPageLayout(safe.width,safe.height,scale));
    UpdateCapsuleAddress();
    root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();
    return;
  }
  int rows=static_cast<int>(list->children().size());
  if (!contents_size) {
    int list_height=8;
    for(const auto& child:list->children())list_height+=child->GetPreferredSize().height()+8;
    contents_size.emplace(root_->width()-16,list_height);
  }
  list->SetPreferredSize(*contents_size);
  tabs_scroll_->SetContents(std::move(list));root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();
  panel_header_->DeprecatedLayoutImmediately();
  tabs_scroll_->ScrollToPosition(tabs_scroll_->vertical_scroll_bar(),restore);
  LogUpdateUi();
  if(base::CommandLine::ForCurrentProcess()->HasSwitch("pen-diagnostics")) LOG(WARNING)<<"Pen list panel="<<static_cast<int>(panel_)<<" page="<<page_offset_
      <<" scroll="<<tabs_scroll_->GetVisibleRect().y()<<" rows="<<rows;
  if (back) LOG(INFO)<<"Pen header panel="<<static_cast<int>(panel_)<<" bounds="<<panel_header_->bounds().ToString()
      <<" back="<<back->bounds().ToString()<<" visible="<<panel_header_->GetVisible();
  if(editor_) editor_->RequestFocus();
}
void Window::RefreshPages(bool reset_scroll) {
  auto panel=panel_;auto epoch=panel_epoch_;
  auto sequence=++page_load_sequence_;
  page_loading_=true;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<BrowserStore> store,int64_t profile,bool bookmarks,int offset,int limit) {
    StoredPageWindow pages;bool ok=store->ReadPageWindow(profile,bookmarks,offset,limit,&pages);
    return std::make_pair(ok,std::move(pages));
  },store_,state_.profile.id,panel==Panel::kBookmarks,page_offset_,page_limit_),
  base::BindOnce([](base::WeakPtr<Window> window,Panel panel,uint64_t epoch,uint64_t sequence,bool reset_scroll,
      std::pair<bool,StoredPageWindow> result) {
    if(!window || !window->AcceptPanelReply(epoch) || window->panel_!=panel || window->page_load_sequence_!=sequence) return;
    window->page_loading_=false;
    if(result.first) {
      window->pages_=std::move(result.second.pages);window->pages_has_next_=result.second.has_next;
      window->page_offset_=result.second.offset;
    } else window->status_=window->Text("failed");
    window->RebuildPanel(reset_scroll?0:-1);
  },weak_factory_.GetWeakPtr(),panel,epoch,sequence,reset_scroll));
}
// History and bookmarks scroll as one list: keep about twenty rows loaded
// above and below what is on screen, and move that window as the renderer
// reports the visible rows. Rows above the window collapse into a spacer of
// the same height, so moving the window does not move the content.
void Window::OnInternalRowsVisible(int first,int last) {
  if ((panel_!=Panel::kHistory && panel_!=Panel::kBookmarks) || page_loading_) return;
  constexpr int kBuffer=20,kMargin=8,kMaxRows=120;
  const int begin=page_offset_,end=page_offset_+static_cast<int>(pages_.size());
  const bool above=begin>0 && first-begin<kMargin;
  const bool below=pages_has_next_ && end-last<=kMargin;
  const bool excess=end-begin>(last-first+1)+4*kBuffer;
  if (!above && !below && !excess) return;
  page_offset_=std::max(0,first-kBuffer);
  page_limit_=std::clamp(last-first+1+2*kBuffer,40,kMaxRows);
  RefreshPages();
}
void Window::RefreshProfiles() {
  auto epoch=panel_epoch_;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<BrowserStore> store) {
    std::vector<StoredProfile> profiles;bool ok=store->ListProfiles(&profiles);return std::make_pair(ok,std::move(profiles));
  },store_),base::BindOnce([](base::WeakPtr<Window> window,uint64_t epoch,std::pair<bool,std::vector<StoredProfile>> result) {
    if(!window || window->closing_ || window->exiting_) return;
    if(result.first) window->state_.profiles=std::move(result.second);
    else if(window->AcceptPanelReply(epoch)) window->status_=window->Text("failed");
    for(const auto& profile:window->state_.profiles) if(profile.id==window->state_.profile.id) window->state_.profile.name=profile.name;
    if(window->AcceptPanelReply(epoch)) window->RebuildPanel();
  },weak_factory_.GetWeakPtr(),epoch));
}
void Window::BeginEdit(std::string kind,std::string value,bool activate_custom_search) {
  if(exiting_ || pending_restart_) return;
  activate_custom_search_=activate_custom_search;proxy_enable_manual_=false;
  edit_kind_=std::move(kind);edit_value_=std::move(value);ShowPanel(Panel::kEdit);
}
void Window::ConfirmEdit(std::string kind,std::u16string text) {
  if(exiting_ || pending_restart_ || panel_!=Panel::kEdit || kind!=edit_kind_) return;
  std::string value=base::UTF16ToUTF8(text);edit_value_=value;
  if(kind=="store_search") {
    if(value.size()>256){status_=Text("invalid");RebuildPanel();return;}
    catalog_query_=value;catalog_page_=0;BackPanel();RebuildPanel();return;
  }
  if(kind=="store_source") {ConfirmStoreSource(std::move(value));return;}
  if(kind=="proxy_server") {ChangePreference(kind,std::move(value),false);return;}
  if(kind=="home_url") value=UserUrl(value,state_.profile.settings);
  if(kind=="home_url" || kind=="custom_search_template") {
    if(!ValidPreference(kind,value)) {status_=Text("invalid");RebuildPanel();return;}
    ChangePreference(kind,value,false);return;
  }
  auto epoch=panel_epoch_;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<BrowserStore> store,std::string kind,int64_t profile,std::string value) {
    int64_t id=0;return kind=="new_profile"?store->CreateProfile(value,&id):store->RenameProfile(profile,value);
  },store_,kind,state_.profile.id,value),base::BindOnce([](base::WeakPtr<Window> window,uint64_t epoch,std::string kind,std::string value,bool ok) {
    if(!window || !window->AcceptPanelReply(epoch)) return;
    if(!ok) {window->status_=window->Text("invalid");window->RebuildPanel();return;}
    if(kind=="rename_profile") window->state_.profile.name=value;
    window->BackPanel();window->RefreshProfiles();
  },weak_factory_.GetWeakPtr(),epoch,kind,value));
}
std::u16string Window::ConfirmationSubject() const {
  if(confirmation_=="delete_bookmark" || confirmation_=="delete_visit") {
    for(const auto& page:pages_)
      if(page.id==confirmation_target_)return base::UTF8ToUTF16(page.title.empty()?page.url:page.title);
  } else if(confirmation_=="delete_profile") {
    return base::UTF8ToUTF16(state_.profile.name);
  } else if(confirmation_=="extension_remove") {
    for(const auto& entry:extension_entries_)
      if(entry.id==selected_extension_)return base::UTF8ToUTF16(entry.name);
  }
  return {};
}
void Window::ConfirmAction(std::string action,int64_t target) {
  if(exiting_ || pending_restart_) return;
  confirmation_=std::move(action);confirmation_target_=target;ShowPanel(Panel::kConfirm);
}
void Window::PerformConfirmedAction() {
  if(exiting_ || pending_restart_ || panel_!=Panel::kConfirm || removing_data_) return;
  if (confirmation_ == "diagnostics_send" || confirmation_ == "diagnostics_clear") {
    if (!update_controller_ || updates_stopped_ || update_controller_->diagnostics().busy) return;
    const bool send = confirmation_ == "diagnostics_send";
    BackPanel();
    if (send) update_controller_->SendRuntimeLogs();
    else update_controller_->ClearDiagnostics();
    return;
  }
  if (confirmation_=="extension_remove") { RunExtensionOperation(extensions::Operation::kUninstall); return; }
  if(confirmation_=="clear_site") {
    RemoveBrowsingData(content::BrowsingDataRemover::DATA_TYPE_DOM_STORAGE|content::BrowsingDataRemover::DATA_TYPE_COOKIES|
        content::BrowsingDataRemover::DATA_TYPE_CACHE|content::BrowsingDataRemover::DATA_TYPE_MEDIA_LICENSES);return;
  }
  if(confirmation_=="clear_cache") {RemoveBrowsingData(content::BrowsingDataRemover::DATA_TYPE_CACHE);return;}
  auto action=confirmation_;auto target=confirmation_target_;auto epoch=panel_epoch_;
  if(action=="delete_profile" && !BeginRestart(75)) return;
  int64_t fallback=0;for(const auto& profile:state_.profiles) if(profile.is_default) fallback=profile.id;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<BrowserStore> store,int64_t profile,
      std::string action,int64_t target,int64_t fallback) {
    if(action=="clear_history") return store->ClearHistory(profile);
    if(action=="delete_profile") return target==profile && store->ScheduleProfileDeletion(profile,fallback);
    return store->DeletePage(profile,action=="delete_bookmark",target);
  },store_,state_.profile.id,action,target,fallback),
  base::BindOnce([](base::WeakPtr<Window> window,uint64_t epoch,std::string action,bool ok) {
    if(!window || window->closing_ || window->exiting_) return;
    if(action=="delete_profile") {
      if(window->pending_restart_!=75 || window->panel_epoch_!=epoch) return;
      if(ok) window->Exit(75);else window->CancelRestart();
      return;
    }
    if(!window->AcceptPanelReply(epoch)) return;
    if(!ok) {
      window->status_=window->Text("failed");window->RebuildPanel();
      return;
    }
    window->BackPanel();window->status_=window->Text("cleared");
    if(window->panel_==Panel::kHistory || window->panel_==Panel::kBookmarks) window->RefreshPages();else window->RebuildPanel();
  },weak_factory_.GetWeakPtr(),epoch,action));
}
void Window::RemoveBrowsingData(uint64_t mask) {
  if(closing_ || exiting_ || pending_restart_ || removing_data_ || marking_shader_clear_) return;
  removal_panel_epoch_=panel_epoch_;removal_navigation_epoch_=navigation_epoch_;
  remove_shader_cache_=mask==content::BrowsingDataRemover::DATA_TYPE_CACHE && state_.profile.id>0;
  removing_data_=true;status_=Text("busy");RebuildPanel();
  auto* remover=context_->GetBrowsingDataRemover();remover->AddObserver(this);
  remover->RemoveAndReply(base::Time(),base::Time::Max(),mask,
      content::BrowsingDataRemover::ORIGIN_TYPE_UNPROTECTED_WEB|content::BrowsingDataRemover::ORIGIN_TYPE_PROTECTED_WEB,this);
}
void Window::OnBrowsingDataRemoverDone(uint64_t failed) {
  if(!removing_data_) return;
  context_->GetBrowsingDataRemover()->RemoveObserver(this);removing_data_=false;
  if(!failed && remove_shader_cache_) {
    marking_shader_clear_=true;
    io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce(
        [](std::shared_ptr<BrowserStore> store,int64_t profile){
          return store->SetSetting(profile,"pen_clear_shader_cache","1");
        },store_,state_.profile.id),base::BindOnce(
        [](base::WeakPtr<Window> window,bool queued){
          if(!window)return;
          window->marking_shader_clear_=false;
          window->FinishBrowsingDataRemoval(!queued,queued);
        },weak_factory_.GetWeakPtr()));
    return;
  }
  FinishBrowsingDataRemoval(failed!=0,false);
}
void Window::FinishBrowsingDataRemoval(bool failed, bool shader_pending) {
  if(!AcceptPanelReply(removal_panel_epoch_)) return;
  status_=Text(failed?"failed":shader_pending?"shader_cache_pending":"cleared");
  if(!failed && navigation_epoch_==removal_navigation_epoch_) contents_->GetController().Reload(content::ReloadType::NORMAL,false);
  RebuildPanel();
}
void Window::SwitchProfile(int64_t id,bool guest) {
  if(exiting_ || pending_restart_) return;
  if((guest && state_.profile.id==0) || (!guest && state_.profile.id==id)) {ClosePanel();return;}
  if(!BeginRestart(75)) return;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce(&BrowserStore::SelectProfile,store_,id,guest),base::BindOnce([](base::WeakPtr<Window> window,bool ok) {
    if(!window || window->closing_ || window->exiting_ || window->pending_restart_!=75) return;
    if(ok) window->Exit(75);else window->CancelRestart();
  },weak_factory_.GetWeakPtr()));
}
void Window::Rotate(std::string mode) {
  if(exiting_ || pending_restart_) return;
  if(!orientation_)return;
  const std::array<std::string_view,4> modes={"native","rotate90","rotate180","rotate270"};
  for(unsigned index=0;index<modes.size();++index)if(mode==modes[index]) {
    orientation_->Request(PEN_ORIENT_MANUAL,index);return;
  }
}
bool Window::BeginRestart(int code) {
  if(exiting_ || pending_restart_ || tab_departure_.busy() || (code!=72 && code!=73 && code!=75)) return false;
  if(update_controller_ && update_controller_->snapshot().stage==UpdateStage::kInstalling)return false;
  proxy_test_.reset();
  portal_login_.reset();if(portal_)portal_->SetEnabled(false);
  CancelToolbarVisibility();
  pending_restart_=code;status_=Text("busy");
  file_chooser_->Cancel();
  if(update_controller_ && !updates_stopped_)update_controller_->Cancel();
  if (extension_surface_) extension_surface_->Close();
  if (extension_permission_prompt_) extension_permission_prompt_->Close();
  CancelLocalExtensionInstall();
  auto extension_window = weak_factory_.GetWeakPtr();
  if (auto* extensions = static_cast<BrowserContext*>(context_.get())->extensions())
    extensions->SetSuspended(true);
  if (!extension_window || closing_ || exiting_ || pending_restart_ != code) return false;
  static_cast<BrowserContext*>(context_.get())->capture_permissions().RevokeAll();
  capture_prompt_->Cancel();
  RebuildPanel();UpdateToolbar();
  LOG(INFO)<<"Pen restart pending code="<<code;
  return true;
}
void Window::CancelRestart() {
  if(closing_ || exiting_ || !pending_restart_) return;
  pending_restart_=0;
  if(portal_)portal_->SetEnabled(PreferenceEnabled(state_.profile.settings,"captive_portal_detection"));
  auto extension_window = weak_factory_.GetWeakPtr();
  if (auto* extensions = static_cast<BrowserContext*>(context_.get())->extensions())
    extensions->SetSuspended(false);
  if (!extension_window || closing_ || exiting_ || pending_restart_) return;
  ApplyPreferenceEffects(deferred_preference_effects_.Take());
  status_=Text("failed");RebuildPanel();UpdateToolbar();
}
void Window::Exit(int code) {
  if(exiting_) return;
  proxy_test_.reset();
  portal_login_.reset();if(portal_)portal_->Stop();
  file_chooser_->Cancel();
  if(!downloads_stopped_) {
    if(catalog_)catalog_->Stop();
    downloads_stopped_=true;exiting_=true;
    shutdown_timer_.Start(FROM_HERE,base::Seconds(2),base::BindOnce(
        &Window::FinishShutdown,weak_factory_.GetWeakPtr(),76,false));
    static_cast<BrowserContext*>(context_.get())->downloads()->Stop(base::BindOnce(
        [](base::WeakPtr<Window> window,int code,bool saved) {
          if(!window || window->shutdown_finished_)return;
          window->shutdown_timer_.Stop();window->exiting_=false;window->Exit(saved?code:76);
        },weak_factory_.GetWeakPtr(),code));
    return;
  }
  exiting_=true;
  page_zoom_timer_.Stop();
  StopUpdates();
  if (extension_surface_) extension_surface_->Close();
  if (extension_permission_prompt_) extension_permission_prompt_->Close();
  CancelLocalExtensionInstall();
  auto extension_window = weak_factory_.GetWeakPtr();
  if (auto* extensions = static_cast<BrowserContext*>(context_.get())->extensions())
    extensions->Shutdown();
  if (!extension_window) return;
  static_cast<BrowserContext*>(context_.get())->capture_permissions().RevokeAll();
  capture_prompt_->Cancel();
  tab_departure_.Cancel();
  dialogs_->CancelDialogs(contents_.get(),true);
  store_->BeginShutdown();
  if(keyboard_) keyboard_->ClearEditor();
  save_timer_.Stop();
  CancelToolbarVisibility();
  if(restoration_valid_) CaptureTab();
  closing_=true;
  contents_->Stop();
  contents_->SetPageFrozen(true);
  shutdown_timer_.Start(FROM_HERE,base::Seconds(2),base::BindOnce(
      &Window::FinishShutdown,weak_factory_.GetWeakPtr(),76,false));
  // Save the final snapshot after all earlier sequenced writes; failure is not
  // reported as a successful flush. Normal Content shutdown drains DB workers.
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<BrowserStore> store,int64_t profile,
      std::vector<StoredTab> tabs,int64_t next,uint64_t epoch,bool restored) {
    return restored && store->SaveSession(profile,std::move(tabs),next,epoch);
  },store_,state_.profile.id,state_.tabs,state_.next_tab_id,close_epoch_,restoration_valid_),base::BindOnce([](base::WeakPtr<Window> window,int code,bool saved) {
    if(!window || window->shutdown_finished_) return;
    if(!saved) {window->FinishShutdown(76,false);return;}
    auto finish=base::BindOnce([](base::WeakPtr<Window> target,int result) {
      if(!target) return;
      target->FinishShutdown(result,true);
    },window,code);
    std::vector<content::StoragePartition*> partitions;
    window->context_->ForEachLoadedStoragePartition([&](content::StoragePartition* partition){partitions.push_back(partition);});
    auto done=base::BarrierClosure(partitions.size()*2,std::move(finish));
    for(auto* partition:partitions) {
      partition->Flush();
      partition->GetDOMStorageContext()->GetLocalStorageUsage(base::BindOnce(
          [](base::RepeatingClosure callback,const std::vector<content::StorageUsageInfo>&){callback.Run();},done));
      partition->GetCookieManagerForBrowserProcess()->FlushCookieStore(done);
    }
  },weak_factory_.GetWeakPtr(),code));
}
void Window::FinishShutdown(int code,bool completed) {
  if(shutdown_finished_) return;
  shutdown_finished_=true;shutdown_timer_.Stop();
  LOG(WARNING)<<"Pen shutdown: "<<(completed ? "browser database barrier and storage callbacks completed" : "storage save/flush incomplete; bounded failure");
  RequestExitCode(code);
  if(quit_) quit_.Run();
}
void Window::ShutdownFromHost() { Exit(0); }
bool Window::CanEnterFullscreenModeForTab(content::RenderFrameHost*) {return true;}
void Window::EnterFullscreenModeForTab(content::RenderFrameHost*,const blink::mojom::FullscreenOptions&) {
  fullscreen_=true;
  ResetPageTools();
  ApplyPageZoom();
  CancelToolbarVisibility();
  toolbar_presentation_.fullscreen_reveal=false;ClosePanel();SyncToolbarPresentation();
  PublishGesturePolicy();
}
void Window::ExitFullscreenModeForTab(content::WebContents*) {
  CancelToolbarVisibility();
  fullscreen_=false;toolbar_presentation_.fullscreen_reveal=false;SyncToolbarPresentation();
  PublishGesturePolicy();
}
bool Window::IsFullscreenForTabOrPending(const content::WebContents*) {return fullscreen_;}
bool Window::IsWebContentsCreationOverridden(content::RenderFrameHost* opener,content::SiteInstance*,
    content::mojom::WindowContainerType,const GURL&,const std::string&,const GURL& target) {
  const auto ticket = std::exchange(deferred_popup_ticket_, std::nullopt);
  if (!ticket || !CanStageDeferredPopup(opener, target) || *ticket != opener->GetGlobalId())
    return true;
  deferred_popup_creation_ = *ticket;
  return false;
}
content::WebContents* Window::CreateCustomWebContents(content::RenderFrameHost* opener,content::SiteInstance* source,
    bool,const GURL& opener_url,const std::string&,const GURL& target,WindowOpenDisposition disposition,
    const blink::mojom::WindowFeatures&,const content::StoragePartitionConfig&,content::SessionStorageNamespace*) {
  if(closing_ || exiting_ || pending_restart_ || tab_departure_.busy() || content::WebContents::FromRenderFrameHost(opener)!=contents_.get() ||
      !CanCreateLogicalTab(state_.next_tab_id,pending_popups_)) return nullptr;
  if(disposition!=WindowOpenDisposition::NEW_FOREGROUND_TAB && disposition!=WindowOpenDisposition::NEW_BACKGROUND_TAB &&
      disposition!=WindowOpenDisposition::NEW_POPUP && disposition!=WindowOpenDisposition::NEW_WINDOW) return nullptr;
  GURL url=target.is_empty()?GURL("about:blank"):target;
  if(!url.is_valid() || !(url.SchemeIsHTTPOrHTTPS() || url.SchemeIsFile() || url.SchemeIs("about"))) return nullptr;
  content::OpenURLParams params(url,content::Referrer(),disposition,ui::PAGE_TRANSITION_LINK,true);
  params.initiator_origin=opener->GetLastCommittedOrigin();
  params.initiator_process_id=opener->GetProcess()->GetDeprecatedID();
  params.initiator_frame_token=opener->GetFrameToken();
  params.source_site_instance=source;
  if(url.IsAboutBlank() || url.IsAboutSrcdoc()) params.initiator_base_url=opener_url;
  // Logical tabs expose no live opener. Do not let Content show an uninitialized
  // popup widget, or destroy the opener from inside its CreateNewWindow stack.
  ++pending_popups_;
  base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,base::BindOnce(
      [](base::WeakPtr<Window> window,base::WeakPtr<content::WebContents> source,uint64_t epoch,
          content::OpenURLParams params,SiteMode inherited_mode) {
        if(!window) return;
        --window->pending_popups_;
        if(window->closing_ || window->exiting_ || !source || source.get()!=window->contents_.get() ||
            epoch!=window->navigation_epoch_) return;
        window->OpenURLWithSiteMode(source.get(),params,{},inherited_mode);
      },weak_factory_.GetWeakPtr(),contents_->GetWeakPtr(),navigation_epoch_,std::move(params),EffectiveSiteMode()));
  return nullptr;
}
void Window::SetToolbarVisible(bool visible) {
  if(!CanToggleToolbar() || panel_!=Panel::kNone)return;
  toolbar_presentation_.hidden=!visible;
  toolbar_->SetVisible(visible);
  if(visible)AnimateCapsule(true);
  RefreshCapsule();
}
void Window::SyncToolbarPresentation() {
  const auto next=toolbar_presentation_.Mode(fullscreen_);
  toolbar_->SetVisible(next!=ToolbarMode::kHidden);
  if(next!=ToolbarMode::kHidden)AnimateCapsule(next==ToolbarMode::kExpanded);
  progress_->SetVisible(next!=ToolbarMode::kHidden && DisplayedContents() &&
      DisplayedContents()->IsLoading() && progress_->GetValue()<1);
  root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();
}
bool Window::CanToggleToolbar() const {
  return contents_ && !closing_ && !exiting_ && !pending_restart_ && !tab_departure_.busy() &&
      !(keyboard_ && (keyboard_->IsLocalOpen() || keyboard_->IsSystemOpen() || keyboard_->IsAddressEditing())) &&
      !dialogs_->GetVisible() && !capture_prompt_->GetVisible() && !file_chooser_->GetVisible();
}
void Window::ToggleToolbarManually() {
  if(!CanToggleToolbar())return;
  CancelToolbarVisibility();
  ClosePanel();
  toolbar_presentation_.Toggle(fullscreen_);
  SyncToolbarPresentation();
}
bool Window::CanSwipeBack() const {
  return CanToggleToolbar() && DisplaysScrollablePage() && !fullscreen_ &&
      (InternalPageVisible() || !recovery_needed_) && !DisplayedContents()->IsCrashed() &&
      CanNavigateChrome(false);
}
bool Window::CanOpenPageTools() const {
  return contents_ && widget_ && widget_->IsActive() && CanToggleToolbar() &&
      (!fullscreen_ || PreferenceEnabled(state_.global,"page_tools_in_fullscreen")) &&
      !recovery_needed_ && !contents_->IsCrashed() && !panel_closing_ &&
      panel_==Panel::kNone && root_->width()>=200 && root_->height()>=180 && PageToolsRightInset()>=0 &&
      (!audio_routes_ || audio_routes_->host_accepts_input());
}
void Window::PublishGesturePolicy() {
  const auto workdir=base::CommandLine::ForCurrentProcess()->GetSwitchValuePath("pen-workdir");
  if(workdir.empty())return;
  const auto keyboard_region=keyboard_?keyboard_->DockedInputBounds():gfx::Rect();
  if(PageToolsRightInset()>0 && keyboard_input_region_!=keyboard_region) {
    keyboard_input_region_=keyboard_region;
    const auto* command=base::CommandLine::ForCurrentProcess();
    const auto session=command->GetSwitchValueASCII("pen-session");
    const char* ipc=std::getenv("XDG_RUNTIME_DIR");
    unsigned generation=0;
    bool written=false;
    if(ipc && ipc[0]=='/' && session.size()==32 &&
        base::StringToUint(command->GetSwitchValueASCII("pen-control-generation"),&generation) && generation) {
      pen_keyboard_region region={};
      region.magic=PEN_KEYBOARD_REGION_MAGIC;region.version=1;
      region.width=root_->width();region.height=root_->height();
      region.top=keyboard_region.y();region.bottom=keyboard_region.bottom();
      region.generation=generation;base::span(region.session).copy_from(base::span(session));
      // One small /run tmpfs publication per transition, before painting the
      // full-width keys. Failure retains the existing tappable-width layout.
      written=WriteSessionFile(ipc,PEN_KEYBOARD_REGION_FILE,
          std::string(reinterpret_cast<const char*>(&region),sizeof(region)));
    }
    keyboard_input_region_written_=written;
    if(!written && !keyboard_region.IsEmpty())LOG(WARNING)<<"Pen keyboard edge region publication failed";
  }
  if(keyboard_)keyboard_->SetProtectedEdgeReady(keyboard_input_region_written_ && !keyboard_region.IsEmpty());
  const GURL& url=contents_->GetLastCommittedURL();
  bool immersive=fullscreen_ || url.DomainIs("yunys.mihoyo.com") || url.DomainIs("ys.mihoyo.com");
  bool enabled=CanToggleToolbar() &&
      (!immersive || PreferenceEnabled(state_.global,"toolbar_gesture_in_immersive"));
  const bool tools=CanOpenPageTools();
  SetPageToolsHandleVisible(tools);
  const char policy='0'+(enabled ? 1 : 0)+(CanSwipeBack() ? 2 : 0)+(tools ? 4 : 0);
  if(gesture_policy_==policy)return;
  gesture_policy_=policy;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](base::FilePath directory,char flags) {
    const bool written=WriteSessionFile(directory.value(),"toolbar-gesture.enabled",std::string(1,flags));
    if(!written)
      LOG(ERROR)<<"Pen gesture policy publication failed";
    return written;
  },workdir,policy),base::BindOnce([](base::WeakPtr<Window> window,char flags,bool written) {
    if(!written && window && window->gesture_policy_==flags)window->gesture_policy_.reset();
  },weak_factory_.GetWeakPtr(),policy));
}
void Window::OnKeyEvent(ui::KeyEvent* event) {
  if (file_chooser_->GetVisible()) { file_chooser_->HandleKey(event); return; }
  if(event->key_code()==ui::VKEY_F8) {
    event->StopPropagation();
    if(event->type()==ui::EventType::kKeyPressed && CanOpenPageTools())
      ShowPanel(Panel::kPageTools);
    return;
  }
  if(event->key_code()==ui::VKEY_F10) {
    // Reserved Weston command. Never pass it to website shortcuts.
    event->StopPropagation();
    if(event->type()==ui::EventType::kKeyPressed && CanSwipeBack()) {
      CancelToolbarVisibility();
      NavigateChrome(false);
    }
    return;
  }
  if (keyboard_ && keyboard_->IsLocalOpen()) {
    if (event->key_code() == ui::VKEY_F9) event->StopPropagation();
    return;
  }
  if(capture_prompt_->GetVisible()){capture_prompt_->HandleKey(event);return;}
  if(dialogs_->GetVisible()){dialogs_->HandleKey(event);return;}
  if (page_audio_popup_->GetVisible()) {
    if (event->key_code() == ui::VKEY_ESCAPE || event->key_code() == ui::VKEY_BROWSER_BACK) {
      event->StopPropagation();
      if (event->type() == ui::EventType::kKeyPressed)
        ClosePageToolsAudio();
    }
    return;
  }
  if(event->key_code()!=ui::VKEY_F9)return;
  event->StopPropagation();
  if(exiting_ || pending_restart_) return;
  if(event->type()!=ui::EventType::kKeyPressed)return;
  const GURL& url=contents_->GetLastCommittedURL();
  bool immersive=fullscreen_ || url.DomainIs("yunys.mihoyo.com") || url.DomainIs("ys.mihoyo.com");
  if(immersive && !PreferenceEnabled(state_.global,"toolbar_gesture_in_immersive"))return;
  ToggleToolbarManually();
}

void Window::AudioRoutesChanged(bool refresh_panel) {
  if (closing_ || exiting_ || !audio_routes_) return;
  if (!audio_routes_->host_accepts_input()) file_chooser_->Cancel();
  if (!audio_routes_->host_accepts_input() && panel_==Panel::kPageTools) ClosePanel();
  PublishGesturePolicy();
  MaybeShowAnnouncements();
  if (refresh_panel && panel_ == Panel::kAudioOutput) RebuildPanel();
  if (panel_==Panel::kPageTools && refresh_panel) {
    RefreshPageToolsAudio();
    if (page_audio_popup_->GetVisible()) LayoutPageToolsAudioDevices();
  }
}

void Window::RefreshPageToolsAudio() {
  if (!page_audio_output_ || !page_audio_mute_) return;
  page_audio_output_->SetEnabled(bool(audio_routes_));
  page_audio_mute_->SetEnabled(false);
  if (!audio_routes_) return;
  const auto& route=audio_routes_->state();
  auto output=Text(route.target().empty()?"audio_speaker":"audio_bluetooth");
  for (const auto& device : audio_routes_->outputs())
    if (device.address==route.target()) output=OutputName(device,std::move(output));
  if (route.unavailable()) output+=u" / "+Text("audio_not_ready");
  else if (!route.ready()) output+=u" / "+Text("audio_switching");
  else if (route.protected_mute()) output+=u" / "+Text("audio_protected_mute");
  page_audio_output_->SetText(output);
  page_audio_output_->SetElideBehavior(gfx::ELIDE_TAIL);
  page_audio_output_->SetTooltipText(output);
  page_audio_output_->SetAccessibleName(Text("audio_output")+u": "+output);
  const auto action=Text(route.muted()?"audio_restore":"audio_mute");
  page_audio_mute_->SetTooltipText(action);
  page_audio_mute_->SetAccessibleName(action);
  const auto& icon=route.muted()?vector_icons::kVolumeOffIcon:vector_icons::kVolumeUpIcon;
  page_audio_mute_->SetImageModel(views::Button::STATE_NORMAL,
      ui::ImageModel::FromVectorIcon(icon,Foreground(dark_),22));
  page_audio_mute_->SetEnabled(route.ready() || !route.muted());
}

void Window::ClosePageToolsAudio() {
  if (page_audio_popup_) page_audio_popup_->SetVisible(false);
}

void Window::ShowPageToolsAudio() {
  if (!audio_routes_ || panel_!=Panel::kPageTools || !CanToggleToolbar()) return;
  if (page_audio_popup_->GetVisible()) { ClosePageToolsAudio();return; }
  LayoutPageToolsAudioDevices();
}

void Window::LayoutPageToolsAudioDevices() {
  if (!page_audio_output_ || !audio_routes_ || panel_!=Panel::kPageTools) {
    ClosePageToolsAudio();return;
  }
  auto anchor=page_audio_output_->GetBoundsInScreen();
  const auto origin=root_->GetBoundsInScreen().origin();
  anchor.Offset(-origin.x(),-origin.y());
  const auto& devices=audio_routes_->outputs();
  const ScreenSafety safety{root_->width(),root_->height(),
      base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display")};
  const auto bounds=PageToolsAudioBounds(safety,
      {anchor.x(),anchor.y(),anchor.width(),anchor.height()},static_cast<int>(devices.size())+1);
  if (bounds.height<=0 || bounds.width<=0) { ClosePageToolsAudio();return; }
  auto contents=std::make_unique<views::View>();
  auto* list=contents->SetLayoutManager(std::make_unique<views::BoxLayout>(
      views::BoxLayout::Orientation::kVertical));
  list->set_cross_axis_alignment(views::BoxLayout::CrossAxisAlignment::kStretch);
  auto add=[&](std::string address,std::u16string name) {
    const bool selected=address==audio_routes_->state().target();
    auto* row=contents->AddChildView(std::make_unique<views::MdTextButton>(
        base::BindRepeating([](base::WeakPtr<Window> w,const std::string& id) {
          if (!w || w->panel_!=Panel::kPageTools || !w->page_audio_popup_->GetVisible()) return;
          w->ClosePageToolsAudio();
          if (w->audio_routes_) w->audio_routes_->Select(id);
        },weak_factory_.GetWeakPtr(),std::move(address)),selected?u"\u2713  "+name:name));
    row->SetPreferredSize(gfx::Size(std::max(1,bounds.width-2),kPageToolsButtonHeight));
    row->SetElideBehavior(gfx::ELIDE_TAIL);
    row->SetHorizontalAlignment(gfx::ALIGN_LEFT);
    row->SetTooltipText(name);
    row->SetEnabledTextColors(Foreground(dark_));
    row->SetBgColorOverrideDeprecated(Card(dark_));
  };
  add({},Text("audio_speaker"));
  for (const auto& output : devices) add(output.address,OutputName(output,Text("audio_bluetooth")));
  page_audio_devices_->SetContents(std::move(contents));
  page_audio_devices_->SetBorder(views::CreateRoundedRectBorder(1,8,ChromeOutlineColor(dark_)));
  page_audio_devices_->SetBackgroundColor(Card(dark_));
  page_audio_devices_->SetBounds(bounds.x,bounds.y,bounds.width,bounds.height);
  page_audio_popup_->SetVisible(true);
}
void Window::OnTouchEvent(ui::TouchEvent* event) {
  if (keyboard_ && keyboard_->IsLocalOpen()) return;
  if(event->type()==ui::EventType::kTouchPressed) {
    if (contacts_.empty() && capsule_web_gesture_) CancelToolbarVisibility();
    if (contacts_.empty()) {
      capsule_direct_block_=false;
      capsule_direct_swipe_.Begin(event->pointer_details().id,event->root_location().x(),
          event->root_location().y(),navigation_height_,
          root_->width()>root_->height() && CanToggleToolbar() && widget_->IsActive() &&
          (panel_==Panel::kNone || InternalPageVisible()) && toolbar_->GetVisible() && capsule_.CanEditAddress() &&
          !address_->HasFocus() && toolbar_->bounds().Contains(event->root_location()));
      auto* view=contents_?contents_->GetRenderWidgetHostView():nullptr;
      page_head_at_down_=CanDragCapsule() && !InternalPageVisible() && !fullscreen_ && PageCanvasAtTop() &&
          content::PenRootScrollAtTop(view,page_document_started_)==true;
    }
    if (contacts_.empty() && capsule_animation_.IsRunning() && DisplaysScrollablePage()) {
      const auto point = event->root_location();
      auto hit = [&](views::View* view) { return view->GetVisible() && view->bounds().Contains(point); };
      if (hit(toolbar_) || hit(back_) || hit(forward_) || hit(tabs_button_) || hit(tabs_new_button_)) {
        // Keep moving hit targets under the finger until the tap resolves.
        capsule_animation_.Stop();
        capsule_controls_held_ = true;
      }
    }
    contacts_.insert(event->pointer_details().id);
    if (contacts_.size()>1) {
      capsule_direct_swipe_.Cancel();
      capsule_top_swipe_allowed_=false;page_head_at_down_=false;page_head_pull_.Cancel();
    }
  }
  if(event->type()==ui::EventType::kTouchMoved)
    capsule_direct_swipe_.Move(event->pointer_details().id,event->root_location().x(),event->root_location().y());
  if(event->type()==ui::EventType::kTouchReleased || event->type()==ui::EventType::kTouchCancelled) contacts_.erase(event->pointer_details().id);
  if(event->type()==ui::EventType::kTouchCancelled) {
    ResetToolbarTouchTracking();
  } else if(event->type()==ui::EventType::kTouchReleased && contacts_.empty()) {
    if(capsule_direct_swipe_.End(event->pointer_details().id,event->root_location().x(),event->root_location().y()) &&
        CanToggleToolbar() && widget_->IsActive() && !address_->HasFocus()) {
      capsule_direct_block_=true;
      capsule_controls_held_=false;
      AnimateCapsule(false);
    }
    const bool held = std::exchange(capsule_controls_held_, false);
    if (!page_at_top_ && page_head_revealed_)SetPageHeadRevealed(false,true);
    if (capsule_web_gesture_) QueueCapsuleSettle(event->time_stamp());
    else if (held) AnimateCapsule(capsule_.expanded());
  }
  if (contacts_.empty() && (event->type()==ui::EventType::kTouchReleased ||
                           event->type()==ui::EventType::kTouchCancelled))
    MaybeShowAnnouncements();
  if (capture_sessions_) capture_sessions_->Touch(event, CaptureWebPoint(event->root_location()), contacts_.size());
}
void Window::OnMouseEvent(ui::MouseEvent* event) {
  if (keyboard_ && keyboard_->IsLocalOpen()) return;
  if (capture_sessions_) capture_sessions_->Mouse(event, CaptureWebPoint(event->root_location()));
}
void Window::RefreshToolbarInputWidgets() {
  auto* displayed=DisplayedContents();
  if (toolbar_observed_page_!=displayed) {
    CancelToolbarVisibility();
    capsule_metadata_.Reset();capsule_metadata_widget_=nullptr;
    toolbar_input_.RemoveAllObservations();toolbar_widget_lifetime_.RemoveAllObservations();
    toolbar_observed_page_=displayed;
    page_at_top_=true;
  }
  if (!displayed) return;
  displayed->ForEachRenderFrameHost([this](content::RenderFrameHost* frame) {
    if (!frame->IsRenderFrameLive()) return;
    auto* widget = frame->GetRenderWidgetHost();
    if (widget && !toolbar_input_.IsObservingSource(widget)) {
      toolbar_widget_lifetime_.AddObservation(widget);
      toolbar_input_.AddObservation(widget);
    }
  });
  auto* primary = displayed->GetPrimaryMainFrame();
  auto* widget = primary ? primary->GetRenderWidgetHost() : nullptr;
  if (widget != capsule_metadata_widget_) {
    CancelToolbarVisibility();
    capsule_metadata_.Reset();capsule_metadata_widget_=widget;
    if (widget) {
      // Even an initial, not-yet-live primary widget owns a metadata provider.
      if(!toolbar_widget_lifetime_.IsObservingSource(widget))toolbar_widget_lifetime_.AddObservation(widget);
      if(!toolbar_input_.IsObservingSource(widget))toolbar_input_.AddObservation(widget);
      capsule_metadata_.Observe(static_cast<content::RenderWidgetHostImpl*>(widget)->render_frame_metadata_provider());
    }
    page_at_top_=!widget || capsule_metadata_.GetSource()->LastRenderFrameMetadata().is_scroll_offset_at_top;
    if (displayed==contents_.get() && !page_at_top_) SetPageHeadRevealed(false,false);
  }
}
void Window::RenderFrameCreated(content::RenderFrameHost*) {
  RefreshToolbarInputWidgets();
}
void Window::RenderWidgetHostDestroyed(content::RenderWidgetHost* widget) {
  if (widget==capsule_scroll_widget_) CancelToolbarVisibility();
  if(widget==capsule_metadata_widget_) {
    capsule_metadata_.Reset();capsule_metadata_widget_=nullptr;
    CancelToolbarVisibility();capsule_.SetProgress(capsule_.expanded()?0:1);RefreshCapsule();
  }
  if (toolbar_input_.IsObservingSource(widget)) toolbar_input_.RemoveObservation(widget);
  if (toolbar_widget_lifetime_.IsObservingSource(widget)) toolbar_widget_lifetime_.RemoveObservation(widget);
}
CapsuleGeometry Window::CurrentCapsuleGeometry() const {
  const auto metrics=address_->MeasureAddress();
  return CapsuleBounds(root_->width(),root_->height(),capsule_.progress(),metrics.domain,
      metrics.body,metrics.scheme,capsule_forward_,toolbar_->GetVisible(),
      base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display"),panel_==Panel::kTabs,
      UsesLargeNavigation(root_->width(),root_->height(),
          base::CommandLine::ForCurrentProcess()->HasSwitch("pen-tall-display-ui")),
      navigation_height_,metrics.compact_domain,portrait_navigation_);
}
void Window::RefreshCapsule() {
  if(closing_ || !root_ || !widget_)return;
  root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();
}
void Window::ExpandCapsuleManually() {
  if (CanToggleToolbar() && !portrait_navigation_ && !InternalPageVisible() && !fullscreen_)
    SetPageHeadRevealed(page_at_top_ && PageCanvasAtTop(),true);
  AnimateCapsule(true);
}
void Window::AnimateCapsule(bool expanded) {
  if(closing_ || exiting_ || pending_restart_ || !toolbar_->GetVisible())return;
  if (portrait_navigation_) expanded=true;
  if(capsule_animation_.IsRunning() && capsule_animation_to_==(expanded?0:1))return;
  toolbar_timer_.Stop();capsule_animation_.Stop();
  capsule_.SetExpanded(expanded);
  toolbar_presentation_.style=expanded?ToolbarMode::kExpanded:ToolbarMode::kCapsule;
  capsule_animation_from_=capsule_.progress();capsule_animation_to_=expanded?0:1;
  if(portrait_navigation_ || !gfx::Animation::ShouldRenderRichAnimation() ||
      std::abs(capsule_animation_from_-capsule_animation_to_)<.001) {
    capsule_.SetProgress(capsule_animation_to_);RefreshCapsule();return;
  }
  capsule_animation_started_=base::TimeTicks::Now();
  capsule_animation_.Start(FROM_HERE,base::Milliseconds(16),this,&Window::TickCapsule);
}
void Window::TickCapsule() {
  if(closing_ || exiting_ || pending_restart_ || !toolbar_->GetVisible()) {CancelToolbarVisibility();return;}
  const double time=(base::TimeTicks::Now()-capsule_animation_started_).InMillisecondsF()/300.;
  capsule_.SetProgress(time>=1 ? capsule_animation_to_ : capsule_animation_from_+
      (capsule_animation_to_-capsule_animation_from_)*CapsuleState::Ease(time));
  if(time>=1)capsule_animation_.Stop();
  RefreshCapsule();
}
void Window::QueueCapsuleSettle(base::TimeTicks released) {
  if (!capsule_web_gesture_ || !capsule_release_.is_null()) return;
  capsule_release_=released;
  const auto epoch = toolbar_visibility_epoch_;
  toolbar_timer_.Start(FROM_HERE, base::Milliseconds(140), base::BindOnce(
      [](base::WeakPtr<Window> window, uint64_t epoch) {
        if (!window || epoch!=window->toolbar_visibility_epoch_) return;
        window->capsule_web_gesture_=false;
        window->capsule_scroll_widget_=nullptr;
        if (!window->CanDragCapsule()) { window->CancelToolbarVisibility(); return; }
        const bool reveal=window->page_head_pull_.End();
        const bool moved=window->capsule_.End();
        if (reveal && window->page_at_top_ && !window->InternalPageVisible() &&
            !window->fullscreen_ && window->PageCanvasAtTop()) {
          window->SetPageHeadRevealed(true,true);window->AnimateCapsule(true);
        } else if (moved) window->AnimateCapsule(window->capsule_.expanded());
      }, weak_factory_.GetWeakPtr(), epoch));
}
void Window::CancelToolbarVisibility() {
  capsule_direct_swipe_.Cancel();capsule_direct_block_=false;
  toolbar_timer_.Stop();capsule_animation_.Stop();
  const double progress=capsule_.progress();
  const bool editable=capsule_.CanEditAddress();
  capsule_.SnapToTarget();capsule_web_gesture_=false;
  page_head_pull_.Cancel();page_head_at_down_=false;
  capsule_controls_held_ = false;
  if (root_ && !closing_ && !exiting_ &&
      (progress!=capsule_.progress() || editable!=capsule_.CanEditAddress())) root_->InvalidateLayout();
  capsule_scroll_widget_=nullptr;
  capsule_scroll_begin_={};capsule_scroll_sent_={};capsule_scroll_ack_={};capsule_release_={};
  ++toolbar_visibility_epoch_;
}
void Window::ResetToolbarTouchTracking() {
  contacts_.clear();
  CancelToolbarVisibility();
  RefreshCapsule();
}
bool Window::CanDragCapsule() const {
  return !portrait_navigation_ && CanToggleToolbar() && DisplaysScrollablePage() && widget_->IsActive() &&
      toolbar_->GetVisible() && !address_->HasFocus() &&
      PreferenceEnabled(state_.global,"toolbar_auto_hide");
}
void Window::OnInputEvent(const content::RenderWidgetHost& widget,
    const blink::WebInputEvent& event, InputEventSource) {
  using Type=blink::WebInputEvent::Type;
  const auto type=event.GetType();
  if (type!=Type::kGestureScrollBegin && type!=Type::kGestureScrollUpdate &&
      type!=Type::kGestureScrollEnd && type!=Type::kGestureFlingStart) return;
  const auto& gesture=static_cast<const blink::WebGestureEvent&>(event);
  if (gesture.SourceDevice()!=blink::WebGestureDevice::kTouchscreen || !CanDragCapsule()) return;
  if (type==Type::kGestureScrollBegin && !contacts_.empty() && !capsule_controls_held_) {
    const bool head=page_head_at_down_;
    CancelToolbarVisibility();
    page_head_pull_.Begin(head && contacts_.size()==1);
    capsule_web_gesture_=true;
    capsule_top_swipe_allowed_=contacts_.size()==1;
    capsule_scroll_widget_=&widget;
    capsule_scroll_begin_=event.TimeStamp();
    capsule_.Begin();
  } else if (capsule_web_gesture_ && capsule_scroll_widget_==&widget &&
             event.TimeStamp()>=capsule_scroll_begin_) {
    if (type==Type::kGestureScrollUpdate && capsule_release_.is_null() &&
        gesture.data.scroll_update.inertial_phase!=blink::WebGestureEvent::InertialPhaseState::kMomentum)
      capsule_scroll_sent_=std::max(capsule_scroll_sent_,event.TimeStamp());
    if (type==Type::kGestureScrollEnd || type==Type::kGestureFlingStart)
      QueueCapsuleSettle(event.TimeStamp());
  }
}
void Window::OnInputEventAck(const content::RenderWidgetHost& widget,
    blink::mojom::InputEventResultSource source, blink::mojom::InputEventResultState ack,
    const blink::WebInputEvent& event) {
  if (event.GetType()==blink::WebInputEvent::Type::kGestureScrollUpdate &&
      capsule_web_gesture_ && capsule_scroll_widget_==&widget &&
      event.TimeStamp()>=capsule_scroll_begin_ && event.TimeStamp()>=capsule_scroll_ack_ &&
      !capsule_scroll_sent_.is_null() && event.TimeStamp()<=capsule_scroll_sent_ &&
      (capsule_release_.is_null() || event.TimeStamp()<=capsule_release_) && CanDragCapsule()) {
    const auto& gesture=static_cast<const blink::WebGestureEvent&>(event);
    const auto& update=gesture.data.scroll_update;
    if (gesture.SourceDevice()==blink::WebGestureDevice::kTouchscreen &&
        update.inertial_phase!=blink::WebGestureEvent::InertialPhaseState::kMomentum) {
      capsule_scroll_ack_=event.TimeStamp();
      // A compositor-consumed gesture scroll moves a real scroller, including
      // nested frames. Unconsumed reverse motion can only undo a prior drag.
      const bool applied=source==blink::mojom::InputEventResultSource::kCompositorThread &&
          ack==blink::mojom::InputEventResultState::kConsumed;
      const bool vertical=std::abs(update.delta_y)>std::abs(update.delta_x);
      const bool head_unconsumed=&widget==capsule_metadata_widget_ && !InternalPageVisible() &&
          ((source==blink::mojom::InputEventResultSource::kCompositorThread &&
            ack==blink::mojom::InputEventResultState::kNoConsumerExists) ||
           ((source==blink::mojom::InputEventResultSource::kMainThread ||
             source==blink::mojom::InputEventResultSource::kCompositorThread) &&
            ack==blink::mojom::InputEventResultState::kNotConsumed) ||
           content::PenRootTopOverscrollSince(contents_->GetRenderWidgetHostView(),event.TimeStamp()));
      page_head_pull_.Move(update.delta_x,update.delta_y,head_unconsumed);
      const bool top_swipe=capsule_top_swipe_allowed_ && page_at_top_ && !InternalPageVisible() && !fullscreen_ &&
          &widget==capsule_metadata_widget_ && vertical && update.delta_y<0 &&
          ((source==blink::mojom::InputEventResultSource::kCompositorThread &&
            ack==blink::mojom::InputEventResultState::kNoConsumerExists) ||
           ((source==blink::mojom::InputEventResultSource::kMainThread ||
             source==blink::mojom::InputEventResultSource::kCompositorThread) &&
            ack==blink::mojom::InputEventResultState::kNotConsumed));
      if ((applied || top_swipe || (vertical && capsule_.ReversesDrag(update.delta_y))) &&
          capsule_.Move(update.delta_y))
        RefreshCapsule();
    }
  }
  if(inertia_ack_pending_ && event.GetType()==blink::WebInputEvent::Type::kGestureScrollUpdate &&
      static_cast<const blink::WebGestureEvent&>(event).data.scroll_update.inertial_phase==
          blink::WebGestureEvent::InertialPhaseState::kMomentum) {
    inertia_ack_pending_=false;
    LOG(WARNING)<<"Pen local: event=browser stage=11 result="<<static_cast<int>(ack)
        <<" generation="<<tab_document_epoch_<<" count="<<inertia_trace_count_;
  }
}
bool Window::PreHandleGestureEvent(content::WebContents* source,const blink::WebGestureEvent& event) {
  if(source==contents_.get() && !closing_ && !exiting_ && inertia_trace_count_<8 &&
      event.GetType()==blink::WebInputEvent::Type::kGestureFlingStart) {
    ++inertia_trace_count_;inertia_ack_pending_=true;
    auto* view=contents_->GetRenderWidgetHostView();
    LOG(WARNING)<<"Pen local: event=browser stage=10 result="<<(view && view->HasFocus())
        <<" input="<<(view && view->IsShowing())<<" presented="<<(view && view->GetNativeView() && view->GetNativeView()->GetHost())
        <<" generation="<<tab_document_epoch_<<" count="<<inertia_trace_count_;
  }
  return false;
}
void Window::TraceGestureRoute(const ui::GestureEvent& event) {
  const bool begin=event.type()==ui::EventType::kGestureScrollBegin;
  if(closing_ || exiting_)return;
  if(begin) {
    inertia_route_pending_=inertia_route_count_<8;
    if(!inertia_route_pending_)return;
    ++inertia_route_count_;
  } else {
    if(event.type()!=ui::EventType::kScrollFlingStart || !inertia_route_pending_)return;
    inertia_route_pending_=false;
  }
  auto* view=contents_?contents_->GetRenderWidgetHostView():nullptr;
  auto* native=view?view->GetNativeView():nullptr;
  LOG(WARNING)<<"Pen local: event=browser stage="<<(begin?12:13)
      <<" result="<<(native && event.target()==native)
      <<" input="<<(event.target()==widget_->GetNativeWindow())
      <<" route="<<(native?static_cast<int>(native->event_targeting_policy()):-1)
      <<" observed="<<web_view_->GetCanProcessEventsWithinSubtree()
      <<" presented="<<(view && view->IsShowing())<<" released="<<widget_->IsActive()
      <<" elapsed_ms="<<(base::TimeTicks::Now()-event.time_stamp()).InMilliseconds()
      <<" generation="<<tab_document_epoch_<<" count="<<inertia_route_count_;
}
void Window::OnGestureEvent(ui::GestureEvent* event) {
  const auto type=event->type();
  if (type==ui::EventType::kGestureLongPress || type==ui::EventType::kGestureLongTap)
    capsule_direct_swipe_.Cancel();
  const bool scroll=type==ui::EventType::kGestureScrollBegin || type==ui::EventType::kGestureScrollUpdate ||
      type==ui::EventType::kGestureScrollEnd || type==ui::EventType::kScrollFlingStart;
  // Let TapCancel reach the original control to clear its pressed state. A
  // successful swipe must not become a late Tap after the address shrinks.
  if ((scroll && capsule_direct_swipe_.active()) ||
      (capsule_direct_block_ && type!=ui::EventType::kGestureTapCancel)) {
    if(type==ui::EventType::kGestureEnd)capsule_direct_block_=false;
    event->SetHandled();event->StopPropagation();return;
  }
  TraceGestureRoute(*event);
}
void Window::OnRenderFrameMetadataChangedAfterActivation(base::TimeTicks) {
  if(!capsule_metadata_.IsObserving())return;
  const auto& metadata=capsule_metadata_.GetSource()->LastRenderFrameMetadata();
  const bool at_top=metadata.is_scroll_offset_at_top;
  if (!InternalPageVisible() && !at_top && contacts_.empty()) SetPageHeadRevealed(false,true);
  if (!InternalPageVisible() && keyboard_ && metadata.local_surface_id)
    keyboard_->OnViewportPresented(*metadata.local_surface_id,
        std::max(0,CurrentCapsuleGeometry().panel_top-CommittedPageTop()));
  page_at_top_=at_top;
}
}  // namespace pen
