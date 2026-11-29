// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_browser/pen_window.h"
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
#include "pen_browser/pen_capture_sessions.h"
#include "content/public/browser/gpu_data_manager.h"
#include "pen_browser/pen_ui_geometry.h"
#include "pen_browser/pen_page_canvas.h"
#include "pen_browser/pen-page-tools-edge.h"
#include "pen_browser/pen_chrome_controls.h"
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
#include "ui/events/event.h"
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
#include "ui/views/controls/scroll_view.h"
#include "ui/views/controls/scrollbar/scroll_bar.h"
#include "ui/views/controls/scrollbar/scroll_bar_views.h"
#include "ui/views/controls/textfield/textfield.h"
#include "ui/views/controls/webview/webview.h"
#include "ui/views/layout/box_layout.h"
#include "ui/views/layout/fill_layout.h"
#include "ui/views/layout/layout_manager.h"
#include "ui/views/widget/widget.h"
#include "ui/views/widget/widget_delegate.h"
#include "url/gurl.h"

namespace pen {
class PageCanvasView final : public views::View, public views::ScrollBarController {
  METADATA_HEADER(PageCanvasView,views::View)
 public:
  explicit PageCanvasView(content::BrowserContext* context) {
    clip_=AddChildView(std::make_unique<views::View>());
    web_=clip_->AddChildView(std::make_unique<views::WebView>(context));
    rail_=AddChildView(std::make_unique<views::ScrollBarViews>(
        views::ScrollBar::Orientation::kVertical));
    rail_->set_controller(this);
    rail_->SetFocusBehavior(FocusBehavior::NEVER);
    rail_->SetPaintToLayer();
    rail_->layer()->SetFillsBoundsOpaquely(false);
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
  void SetMarkerVisible(bool show) { marker_->SetVisible(show); }
  void SetRatio(int ratio) {
    if (ratio_==ratio) return;
    ratio_=ratio; pan_=0; InvalidateLayout();
  }
  void SetRailEnabled(bool enabled) { rail_->SetCanProcessEventsWithinSubtree(enabled); }
  bool ContainsWebPoint(gfx::Point point) const {
    return clip_->bounds().Contains(point) && web_->bounds().Contains(point);
  }
  void ScrollToPosition(views::ScrollBar*,int offset) override {
    pan_=offset;
    InvalidateLayout();
  }
  int GetScrollIncrement(views::ScrollBar*,bool page,bool) override {
    return page?std::max(1,height()-32):32;
  }
 protected:
  void Layout(PassKey) override {
    const auto g=PageCanvasBounds(width(),height(),ratio_,pan_);
    pan_=std::clamp(pan_,0,g.max_pan);
    clip_->SetBounds(0,0,g.clip_width,height());
    // NativeViewHost derives its Aura clip from the parent Views bounds. A
    // pan changes only the native origin, not the renderer's viewport size.
    web_->SetBounds(g.x,g.y,g.width,g.height);
    const int edge_top=pen_tools_edge_top(width(),height());
    const int edge_height=pen_tools_edge_height(width(),height());
    const int start=std::min(height(),edge_top+edge_height+8);
    const int rail_width=rail_->GetPreferredSize({}).width();
    rail_->SetBounds(g.clip_width+(g.rail-rail_width)/2,start,rail_width,
                     std::max(0,height()-start-12));
    rail_->SetVisible(g.max_pan>0);
    if (g.max_pan>0) rail_->Update(height(),g.height,pan_);
    marker_->SetBounds(std::max(0,width()-5),edge_top,3,edge_height);
    LayoutSuperclass<views::View>(this);
  }
 private:
  raw_ptr<views::View> clip_;
  raw_ptr<views::WebView> web_;
  raw_ptr<views::ScrollBarViews> rail_;
  raw_ptr<views::View> marker_;
  int ratio_=0,pan_=0;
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
      const std::array<raw_ptr<views::View>, 5>& buttons, views::View* web,
      views::ProgressBar* progress, views::Button* dismiss, views::ScrollView* tabs,
      views::View* header, views::View* dialog, views::View* capture, views::View* indicator, views::View* recovery, views::View* audio_notice, const Panel* panel,
      const CapsuleState* capsule, const bool* can_forward, const bool* dark);
  ~ChromeLayout() override;
  void Layout(views::View* host) override {
    const auto metrics = address_->MeasureAddress();
    const bool visible = toolbar_->GetVisible();
    const auto capsule = CapsuleBounds(host->width(),host->height(),capsule_->progress(),
        metrics.domain,metrics.body,metrics.scheme,*can_forward_,visible,rounded_);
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
    if (toolbar_->layer()) toolbar_->layer()->SetRoundedCornerRadius(gfx::RoundedCornersF(capsule.capsule.height/2.f));
    address_->SetBoundsRect(Rect(capsule.address));
    address_->SetPresentation(*dark_,capsule_->progress(),capsule.optional,capsule.scheme_allowed);
    permission_->SetVisible(false);
    address_->SetVisible(toolbar_->GetVisible());
    const std::array<UiRect,5> slots = {capsule.back,capsule.forward,capsule.tabs,capsule.reload,capsule.menu};
    for (int index = 0; index < 5; ++index) {
      buttons_[index]->SetBoundsRect(Rect(slots[index]));
      const bool show = visible && capsule_->progress() < .999 && slots[index].width > 0 &&
          (index != 1 || *can_forward_);
      buttons_[index]->SetVisible(show);
      buttons_[index]->SetCanProcessEventsWithinSubtree(show &&
          (index >= 3 ? capsule.optional >= .5 : capsule_->progress() < .9));
      if (buttons_[index]->layer()) {
        buttons_[index]->layer()->SetOpacity(index >= 3 ? capsule.optional : 1-capsule_->progress());
        buttons_[index]->layer()->SetRoundedCornerRadius(gfx::RoundedCornersF(slots[index].height/2.f));
      }
    }
    // Floating chrome must never resize or recopy WebContents on animation ticks.
    web_->SetBoundsRect(host->GetLocalBounds());
    recovery_->SetBoundsRect(host->GetLocalBounds());
    progress_->SetBoundsRect(Rect(capsule.progress));
    dismiss_->SetBoundsRect(host->GetLocalBounds());
    auto bounds = *panel_ == Panel::kTabs ? geometry.Panel(true) :
        *panel_ == Panel::kMenu ? geometry.Panel(false) : geometry.Content();
    if (*panel_ == Panel::kMenu) bounds.x = host->width()-bounds.x-bounds.width;
    if (*panel_ == Panel::kPageTools) {
      bounds.width=std::min(336,host->width()-16);
      bounds.height=std::max(0,std::min(224,host->height()-bounds.y-8));
      bounds.x=host->width()-bounds.width-8;
      const auto safe=ScreenSafety{host->width(),host->height(),rounded_}.Fit(
          ScreenRect{bounds.x,bounds.y,bounds.width,bounds.height});
      bounds={safe.x,safe.y,safe.width,safe.height};
    }
    const bool tabs = *panel_ == Panel::kTabs;
    int header_height = tabs ? std::min(44,bounds.height) : PanelHeader(*panel_) ? 32 : 0;
    header_->SetBounds(bounds.x, tabs ? bounds.y+bounds.height-header_height : bounds.y,
        bounds.width, header_height);
    tabs_->SetBounds(bounds.x, bounds.y + (tabs ? 0 : header_height), bounds.width, bounds.height - header_height);
    dialog_->SetBounds(0,0,host->width(),host->height());
    capture_->SetBounds(0,0,host->width(),host->height());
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
  std::array<raw_ptr<views::View>, 5> buttons_;
  raw_ptr<views::View> web_;
  raw_ptr<views::ProgressBar> progress_;
  raw_ptr<views::Button> dismiss_;
  raw_ptr<views::ScrollView> tabs_;
  raw_ptr<views::View> header_;
  raw_ptr<views::View> dialog_;
  raw_ptr<views::View> capture_;
  raw_ptr<views::View> audio_notice_;
  raw_ptr<views::View> indicator_;
  raw_ptr<views::View> recovery_;
  raw_ptr<const Panel> panel_;
  raw_ptr<const CapsuleState> capsule_;
  raw_ptr<const bool> can_forward_, dark_;
  UiRect last_capsule_{};
  const bool rounded_=base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display");
};
ChromeLayout::ChromeLayout(views::View* toolbar, CapsuleAddressField* address, PermissionStatusButton* permission,
    const std::array<raw_ptr<views::View>, 5>& buttons, views::View* web,
    views::ProgressBar* progress, views::Button* dismiss, views::ScrollView* tabs,
    views::View* header, views::View* dialog, views::View* capture, views::View* indicator, views::View* recovery, views::View* audio_notice, const Panel* panel,
    const CapsuleState* capsule, const bool* can_forward, const bool* dark)
    : toolbar_(toolbar), address_(address), permission_(permission), buttons_(buttons), web_(web),
      progress_(progress), dismiss_(dismiss), tabs_(tabs), header_(header), dialog_(dialog), capture_(capture), audio_notice_(audio_notice), indicator_(indicator), recovery_(recovery), panel_(panel),capsule_(capsule),can_forward_(can_forward),dark_(dark) {}
ChromeLayout::~ChromeLayout() = default;
void Icon(views::ImageButton* button, const gfx::VectorIcon& icon, SkColor color) {
  button->SetImageModel(views::Button::STATE_NORMAL, ui::ImageModel::FromVectorIcon(icon, color, 20));
  button->SetImageModel(views::Button::STATE_DISABLED, ui::ImageModel::FromVectorIcon(icon, SkColorSetRGB(128,128,128), 20));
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
  void Update(const StoredTab& tab, bool dark, const std::u16string& close_label) {
    const auto& title = tab.title.empty() ? tab.url : tab.title;
    if (title_ != title) {
      title_ = title;
      select_->SetText(base::UTF8ToUTF16(title));
    }
    if (close_->GetTooltipText() != close_label) close_->SetTooltipText(close_label);
    if (dark_ == dark && active_ == tab.active) return;
    dark_ = dark;
    active_ = tab.active;
    const SkColor color = tab.active ? (dark ? SkColorSetRGB(43,72,107) : SkColorSetRGB(232,240,254)) :
        (dark ? SkColorSetRGB(60,64,67) : SK_ColorWHITE);
    const SkColor text = dark ? SkColorSetRGB(232,234,237) : SkColorSetRGB(32,33,36);
    SetBackground(views::CreateRoundedRectBackground(color, 8));
    select_->SetBgColorOverrideDeprecated(color);
    select_->SetEnabledTextColors(text);
    Icon(close_, vector_icons::kCloseIcon, text);
  }
  const int64_t id;
 private:
  raw_ptr<views::MdTextButton> select_ = nullptr;
  raw_ptr<views::ImageButton> close_ = nullptr;
  std::string title_;
  std::optional<bool> dark_, active_;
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
  address_ = root->AddChildView(std::make_unique<CapsuleAddressField>(base::BindRepeating(
      &Window::AnimateCapsule,base::Unretained(this),true)));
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
      [](Window* window) { window->ClosePanel();window->contents_->GetController().GoBack(); }, base::Unretained(this))));
  forward_ = root->AddChildView(std::make_unique<ToolButton>(base::BindRepeating(
      [](Window* window) { window->ClosePanel();window->contents_->GetController().GoForward(); }, base::Unretained(this))));
  tabs_button_ = root->AddChildView(std::make_unique<ToolButton>(
      base::BindRepeating(&Window::ToggleTabs, base::Unretained(this))));
  action_ = root->AddChildView(std::make_unique<ToolButton>(base::BindRepeating(
      [](Window* window) {
        if (window->contents_->IsLoading()) window->contents_->Stop();
        else window->contents_->GetController().Reload(content::ReloadType::NORMAL, false);
      }, base::Unretained(this))));
  more_ = root->AddChildView(std::make_unique<ToolButton>(base::BindRepeating(
      [](Window* window) { if (OverflowStack(window->panel_)) window->ClosePanel(); else window->ShowPanel(Panel::kMenu); }, base::Unretained(this))));
  more_->SetID(kUpdateMoreControlId);
  update_notice_dot_ = more_->AddChildView(std::make_unique<views::View>());
  update_notice_dot_->SetCanProcessEventsWithinSubtree(false);
  update_notice_dot_->SetVisible(false);
  for (views::ImageButton* button : {back_.get(), forward_.get(), static_cast<views::ImageButton*>(action_.get()),
        static_cast<views::ImageButton*>(tabs_button_.get()), static_cast<views::ImageButton*>(more_.get())}) {
    StyleCapsuleSurface(button,dark_,button==back_ || button==forward_ || button==tabs_button_);
    button->SetImageHorizontalAlignment(views::ImageButton::ALIGN_CENTER);
    button->SetImageVerticalAlignment(views::ImageButton::ALIGN_MIDDLE);
  }
  back_->SetTooltipText(Text("back"));
  forward_->SetTooltipText(Text("forward"));
  tabs_button_->SetTooltipText(Text("tabs"));
  Icon(back_, vector_icons::kArrowBackIcon, foreground);
  Icon(forward_, vector_icons::kArrowForwardIcon, foreground);
  page_canvas_ = root->AddChildView(std::make_unique<PageCanvasView>(context));
  web_view_ = page_canvas_->web();
  recovery_host_ = root->AddChildView(std::make_unique<views::View>());
  recovery_host_->SetLayoutManager(std::make_unique<views::FillLayout>());
  recovery_host_->SetPaintToLayer();
  recovery_host_->layer()->SetFillsBoundsOpaquely(true);
  recovery_host_->SetVisible(false);
  progress_ = root->AddChildView(std::make_unique<views::ProgressBar>());
  StylePageProgress(progress_);
  dismiss_ = root->AddChildView(std::make_unique<DismissButton>(base::BindRepeating(&Window::ClosePanel, base::Unretained(this))));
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
  audio_notice_ = root->AddChildView(std::make_unique<DismissButton>(base::BindRepeating(
      [](base::WeakPtr<Window> window) {
        if (window && window->audio_routes_)
          window->audio_routes_->Answer(window->audio_notice_loss_,
                                        AudioRoutes::NoticeAction::kDismiss);
      }, weak_factory_.GetWeakPtr())));
  audio_notice_->SetVisible(false);
  audio_notice_->SetBackground(views::CreateSolidBackground(SkColorSetARGB(120, 0, 0, 0)));
  dialogs_=root->AddChildView(std::make_unique<WebDialogView>(this));
  capture_prompt_=root->AddChildView(std::make_unique<CapturePrompt>(this));
  root->SetLayoutManager(std::make_unique<ChromeLayout>(toolbar, address_, permission_button_,
      std::array<raw_ptr<views::View>,5>{back_, forward_, tabs_button_, action_, more_}, page_canvas_, progress_, dismiss_, tabs_scroll_, panel_header_, dialogs_, capture_prompt_, capture_indicator_, recovery_host_, audio_notice_, &panel_, &capsule_, &capsule_forward_, &dark_));
  // Layered chrome is above the embedded native WebView, but the shared scrim
  // stays below it so it never paints an opaque strip behind the capsule.
  root->ReorderChildView(page_canvas_,0);
  root->ReorderChildView(recovery_host_,1);
  root->ReorderChildView(dismiss_,2);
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
  widget_->GetNativeWindow()->AddPreTargetHandler(this);
  const auto& command = *base::CommandLine::ForCurrentProcess();
  if (command.HasSwitch("pen-runtime") &&
      command.GetSwitchValueASCII("alsa-output-device") == "default" &&
      command.GetSwitchValueASCII("pen-audio-library") == "firmware") {
    audio_routes_ = std::make_unique<AudioRoutes>(Workdir(),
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
  UpdateToolbar();
  UpdatePermissionStatus();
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
  base::FilePath executable;
  if (base::PathService::Get(base::FILE_EXE, &executable)) {
    update_controller_ = std::make_unique<UpdateController>(
        base::CommandLine::ForCurrentProcess()->GetSwitchValuePath("pen-workdir"),
        executable.DirName().DirName(), io_,
        base::BindRepeating(&Window::OnUpdateChanged, weak_factory_.GetWeakPtr()));
    ConfigureDiagnostics();
  }
  RequestRendererPresentation();
}
void Window::RestoreContentInputFocus() {
  if(closing_ || exiting_ || pending_restart_ || !widget_ || !widget_->IsActive() ||
      panel_!=Panel::kNone || panel_closing_ || !contents_ || contents_->IsCrashed() ||
      !web_view_->GetVisible() || web_view_->GetWebContents()!=contents_.get() ||
      dialogs_->GetVisible() || capture_prompt_->GetVisible() || audio_notice_->GetVisible() ||
      (keyboard_ && (keyboard_->IsLocalOpen() || keyboard_->IsSystemOpen())))return;
  // NativeViewHost attachment does not itself transfer Views/content focus.
  // Keep the WebView selected even before the new render frame becomes live.
  web_view_->RequestFocus();
}
void Window::CreateContents(std::unique_ptr<content::WebContents> replacement) {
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
  inertia_trace_count_=inertia_route_count_=0;inertia_ack_pending_=inertia_route_pending_=false;
  dialogs_->SetContents(nullptr);
  static_cast<BrowserContext*>(context_.get())->capture_permissions().RevokeAll();
  capture_prompt_->SetContents(nullptr);
  capture_sessions_->SetContents(nullptr);
  keyboard_.reset();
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
  extensions_content::AttachToWebContents(contents_.get());
  const auto extension_tab_id = state_.tabs[active_tab_].id;
  if (extension_tab_id > 0 && extension_tab_id <= std::numeric_limits<int>::max())
    RegisterExtensionsWebContents(contents_.get(), static_cast<int>(extension_tab_id), 1);
  contents_->SetDelegate(this);
  Observe(contents_.get());
  RefreshToolbarInputWidgets();
  web_view_->SetWebContents(contents_.get());
  if (fullscreen_) ExitFullscreenModeForTab(contents_.get());
  visit_.reset();
  navigation_buttons_.reset();
  ++navigation_epoch_;
  if (base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("pen-memory-policy") == "balanced")
    memory_activity_ = std::make_unique<content::PenMemoryActivityObserver>(contents_.get());
  auto workdir = base::CommandLine::ForCurrentProcess()->GetSwitchValuePath("pen-workdir");
  if (!workdir.empty()) {
    keyboard_ = std::make_unique<NativeKeyboard>(widget_.get(), address_, contents_.get(), workdir,
        base::BindRepeating([](Window* window, std::u16string text) {
          window->ClosePanel();
          window->Load(GURL(UserUrl(base::UTF16ToUTF8(text), window->state_.profile.settings)));
        }, base::Unretained(this)));
    keyboard_->SetWebInputBlocked(panel_ != Panel::kNone);
    keyboard_->SetLocalUi(dark_, base::BindRepeating([](base::WeakPtr<Window> window) {
      if (!window || window->closing_) return;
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
    keyboard_->SetLocalLandscape(PreferenceEnabled(state_.global, "keyboard_landscape_in_portrait"));
  }
  dialogs_->SetContents(contents_.get());
  capture_prompt_->SetContents(contents_.get());
  capture_sessions_->SetContents(contents_.get());
  ApplyPreferences(false);
  RestoreContentInputFocus();
}
Window::~Window() {
  exiting_ = true;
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
    widget_->CloseNow();
    widget_.reset();
  }
  Observe(nullptr);
  contents_->SetDelegate(nullptr);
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
  if (!url.is_valid() || !(url.SchemeIsHTTPOrHTTPS() || url.SchemeIs("about") || url.SchemeIsFile())) return;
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
  root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();
  auto address=address_->bounds(),button=permission_button_->bounds();
  LOG(INFO)<<"Pen permission toolbar count="<<count<<" panel="<<static_cast<int>(panel_)
      <<" address="<<address.x()<<","<<address.y()<<","<<address.width()<<","<<address.height()
      <<" button="<<button.x()<<","<<button.y()<<","<<button.width()<<","<<button.height();
  if(panel_==Panel::kPermissions)RebuildPanel();
}
bool Window::CaptureWebPoint(gfx::Point point) const {
  return !closing_ && !exiting_ && !pending_restart_ && !panel_closing_ && panel_ == Panel::kNone &&
      !recovery_needed_ && web_view_->GetVisible() && !dialogs_->GetVisible() && !capture_prompt_->GetVisible() && !audio_notice_->GetVisible() && page_canvas_->ContainsWebPoint(point) &&
      !(capture_indicator_->GetVisible() && capture_indicator_->bounds().Contains(point)) &&
      !(toolbar_->GetVisible() && toolbar_->bounds().Contains(point)) &&
      !(back_->GetVisible() && back_->bounds().Contains(point)) &&
      !(forward_->GetVisible() && forward_->bounds().Contains(point)) &&
      !(tabs_button_->GetVisible() && tabs_button_->bounds().Contains(point));
}
bool Window::HandleKeyEvent(views::Textfield*, const ui::KeyEvent& event) {
  if (event.type() != ui::EventType::kKeyPressed || event.key_code() != ui::VKEY_RETURN) return false;
  std::string value = base::UTF16ToUTF8(address_->GetText());
  Load(GURL(UserUrl(value, state_.profile.settings)));
  return true;
}
void Window::DidFinishNavigation(content::NavigationHandle* navigation) {
  if (closing_ || exiting_ || !navigation->HasCommitted()) return;
  const bool same_document = navigation->IsSameDocument();
  // Same-document commits cannot change document-scoped capture authority.
  if (!same_document) UpdatePermissionStatus();
  if (!navigation->IsInPrimaryMainFrame()) return;
  ++navigation_epoch_;
  if (!same_document) {
    ResetPageTools();
    CancelToolbarVisibility();
    capsule_.SetProgress(capsule_.expanded()?0:1);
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
  // Keep that edit (including a suspended official editor) authoritative.
  if ((!keyboard_ || !keyboard_->IsAddressEditing()) && address_->GetText() != base::UTF8ToUTF16(url))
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
  if(closing_ || exiting_ || !std::isfinite(progress)) return;
  progress_->SetValue(std::clamp(progress,0.0,1.0));
  progress_->SetVisible(toolbar_->GetVisible() && contents_->IsLoading() && progress < 1);
}
void Window::DidChangeVisibleSecurityState() { UpdateCapsuleAddress(); }
void Window::UpdateCapsuleAddress() {
  if (!contents_ || !address_) return;
  const GURL& url = contents_->GetLastCommittedURL();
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
  progress_->SetValue(0);
  progress_->SetVisible(toolbar_->GetVisible());
  UpdateToolbar();
  NotifyExtensionTabsChanged();
}
void Window::DidStopLoading() {
  if(closing_ || exiting_) return;
  progress_->SetVisible(false);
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
      (audio_notice_&&audio_notice_->GetVisible());
  if(keyboard_)keyboard_->SetWebInputBlocked(blocked||recovery_needed_||contents_->IsCrashed());
  const bool local_keyboard = keyboard_ && keyboard_->IsLocalOpen();
  page_canvas_->SetRailEnabled(!blocked && !local_keyboard);
  web_view_->SetCanProcessEventsWithinSubtree(!blocked && !local_keyboard);
  if (auto* view = contents_->GetRenderWidgetHostView())
    view->GetNativeView()->SetEventTargetingPolicy(blocked||local_keyboard||recovery_needed_||contents_->IsCrashed() ?
        aura::EventTargetingPolicy::kNone : aura::EventTargetingPolicy::kTargetAndDescendants);
  bool interactive=!pending_restart_ && !exiting_ && !tab_departure_.busy() &&
      !(capture_prompt_&&capture_prompt_->GetVisible()) && !(audio_notice_&&audio_notice_->GetVisible());
  back_->SetEnabled(interactive && contents_->GetController().CanGoBack());
  forward_->SetEnabled(interactive && contents_->GetController().CanGoForward());
  capsule_forward_ = contents_->GetController().CanGoForward();
  tabs_button_->SetEnabled(interactive);more_->SetEnabled(interactive);address_->SetEnabled(interactive);
  SkColor foreground = dark_ ? SkColorSetRGB(232,234,237) : SkColorSetRGB(32,33,36);
  tabs_button_->SetShape(ToolButton::kCount, foreground, static_cast<int>(state_.tabs.size()));
  action_->SetEnabled(interactive);
  if(tabs_new_button_)tabs_new_button_->SetEnabled(interactive && CanCreateLogicalTab(state_.next_tab_id,pending_popups_));
  action_->SetTooltipText(Text(contents_->IsLoading() ? "stop" : "reload"));
  action_->SetShape(ToolButton::kImage, foreground);
  more_->SetShape(ToolButton::kMore, foreground);
  RefreshUpdateNotice();
  Icon(more_, vector_icons::kCloseIcon, foreground);
  Icon(action_, contents_->IsLoading() ? vector_icons::kCloseIcon : vector_icons::kRefreshIcon,
      dark_ ? SkColorSetRGB(232,234,237) : SkColorSetRGB(32,33,36));
  LogUpdateUi();
  RefreshCapsule();
}
void Window::SetPageToolsHandleVisible(bool visible) {
  if (page_canvas_) page_canvas_->SetMarkerVisible(visible);
}
void Window::SetPageCanvasRatio(int ratio) {
  page_ratio_=ratio;
  page_canvas_->SetRatio(ratio);
  ApplyPageZoom();
}
void Window::ResetPageTools() {
  if ((temporary_page_zoom_ || page_ratio_) && contents_ && contents_->GetPrimaryMainFrame())
    content::HostZoomMap::GetForWebContents(contents_.get())->ClearTemporaryZoomLevel(
        contents_->GetPrimaryMainFrame()->GetGlobalId());
  temporary_page_zoom_=0;
  page_ratio_=0;
  page_canvas_->SetRatio(0);
  if (panel_==Panel::kPageTools) ClosePanel();
}
void Window::OnWidgetActivationChanged(views::Widget*,bool active) {
  if (closing_ || exiting_ || !contents_) return;
  if (!active && panel_==Panel::kPageTools) ClosePanel();
  PublishGesturePolicy();
}
void Window::ToggleTabs() {
  if (panel_ == Panel::kTabs) ClosePanel();
  else ShowPanel(Panel::kTabs);
}
void Window::RebuildTabs(bool position_current) {
  int previous_offset = tabs_scroll_->GetVisibleRect().y();
  tabs_new_button_=nullptr;panel_header_->RemoveAllChildViews();
  panel_header_->SetLayoutManager(std::make_unique<views::FillLayout>());
  tabs_new_button_=panel_header_->AddChildView(std::make_unique<views::MdTextButton>(
      base::BindRepeating(&Window::NewTab,weak_factory_.GetWeakPtr()),Text("new_tab")));
  tabs_new_button_->SetImageModel(views::Button::STATE_NORMAL,
      ui::ImageModel::FromVectorIcon(vector_icons::kAdd2Icon,dark_?SK_ColorWHITE:SK_ColorBLACK,20));
  tabs_new_button_->SetBgColorOverrideDeprecated(dark_?SkColorSetRGB(60,64,67):SK_ColorWHITE);
  tabs_new_button_->SetEnabledTextColors(dark_?SK_ColorWHITE:SK_ColorBLACK);
  tabs_new_button_->SetCornerRadius(8);StyleChromeAction(tabs_new_button_);
  tabs_new_button_->SetEnabled(!pending_restart_ && !exiting_ && !tab_departure_.busy() &&
      CanCreateLogicalTab(state_.next_tab_id,pending_popups_));
  if (!tab_list_.view()) {
    auto list = std::make_unique<views::View>();
    tab_list_.SetView(list.get());
    tabs_scroll_->SetContents(std::move(list));
  }
  tab_list_.view()->SetPreferredSize(gfx::Size(root_->width() / 2 - 16,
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
  for (size_t index = first; index < last; ++index) {
    const auto& tab = state_.tabs[index];
    auto found = existing.find(tab.id);
    auto* row = found != existing.end() ? found->second :
        list->AddChildView(std::make_unique<TabMenuRow>(tab.id,
            base::BindRepeating(&Window::SelectTab, weak_factory_.GetWeakPtr(), tab.id),
            base::BindRepeating(&Window::CloseTab, weak_factory_.GetWeakPtr(), tab.id)));
    if (found != existing.end()) existing.erase(found);
    row->SetBounds(8, 8 + static_cast<int>(index) * 64, std::max(0, list->width() - 16), 56);
    row->Update(tab, dark_, close_label);
  }
  for (const auto& entry : existing) list->RemoveChildViewT(entry.second);
}
}  // namespace pen
