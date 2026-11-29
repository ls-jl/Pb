// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_browser/pen_window.h"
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
#include "pen_browser/pen_renderer_status.h"
#include "pen_browser/pen_overflow_paging.h"
#include "pen_browser/pen_ui_geometry.h"
#include "pen_browser/pen_exit.h"
#include <array>
#include <cstdlib>
#include "base/check_op.h"
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/logging.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/utf_string_conversions.h"
#include "base/timer/timer.h"
#include "base/task/single_thread_task_runner.h"
#include "components/embedder_support/user_agent_utils.h"
#include "components/vector_icons/vector_icons.h"
#include "content/public/browser/gpu_data_manager.h"
#include "content/browser/gpu/compositor_util.h"
#include "gpu/config/gpu_info.h"
#include "content/public/browser/host_zoom_map.h"
#include "content/public/browser/navigation_controller.h"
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
#include "ui/gfx/animation/animation.h"
#include "content/browser/renderer_host/render_widget_host_impl.h"
#include "ui/gfx/geometry/transform.h"
#include "ui/gfx/paint_vector_icon.h"
#include "ui/compositor/layer.h"
#include "ui/compositor/layer_animator.h"
#include "ui/compositor/scoped_layer_animation_settings.h"
#include "ui/views/background.h"
#include "ui/views/border.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/button/toggle_button.h"
#include "ui/views/controls/button/radio_button.h"
#include "ui/views/controls/label.h"
#include "ui/views/controls/scroll_view.h"
#include "ui/views/controls/textfield/textfield.h"
#include "ui/views/controls/webview/webview.h"
#include "ui/views/layout/box_layout.h"
#include "ui/views/widget/widget.h"
#include "pen_browser/pen_native_keyboard.h"
#include "cc/paint/paint_flags.h"

namespace pen {
namespace {
void FadePanelView(views::View* view, float opacity, int duration) {
  if (!view->layer()) return;
  ui::ScopedLayerAnimationSettings settings(view->layer()->GetAnimator());
  settings.SetTransitionDuration(base::Milliseconds(duration));
  settings.SetPreemptionStrategy(ui::LayerAnimator::IMMEDIATELY_ANIMATE_TO_NEW_TARGET);
  view->layer()->SetOpacity(opacity);
}
SkColor Foreground(bool dark) { return dark ? SkColorSetRGB(232,234,237) : SkColorSetRGB(32,33,36); }
SkColor Background(bool dark) { return dark ? SkColorSetRGB(41,42,45) : SkColorSetRGB(241,243,244); }
SkColor Card(bool dark) { return dark ? SkColorSetRGB(60,64,67) : SK_ColorWHITE; }
const char* PanelName(Panel panel) {
  switch (panel) {
    case Panel::kSettings:return "settings";case Panel::kAppearance:return "appearance";case Panel::kWeb:return "web";
    case Panel::kStartup:return "startup";case Panel::kPrivacy:return "privacy";case Panel::kAbout:return "about";
    case Panel::kLanguage:return "language";case Panel::kProfiles:return "profiles";case Panel::kManageProfile:return "manage_profile";
    case Panel::kHistory:return "history";case Panel::kBookmarks:return "bookmarks";case Panel::kRotation:return "rotation";
    case Panel::kExtensions:case Panel::kManageExtension:return "extensions";
    case Panel::kUpdate:return "update";
    case Panel::kDiagnostics:return "diagnostics";
    case Panel::kAudioOutput:return "audio_output";
    case Panel::kPageTools:return "page_tools";
    case Panel::kPermissions:return "site_permissions";
    case Panel::kConfirm:return "confirm";default:return "menu";
  }
}
class MenuTile final : public views::Button {
  METADATA_HEADER(MenuTile, views::Button)
 public:
  MenuTile(PressedCallback callback, std::u16string text, const gfx::VectorIcon& icon, bool dark);
  ~MenuTile() override;
 protected:
  void PaintButtonContents(gfx::Canvas* canvas) override;
 private:
  std::u16string text_;
  gfx::ImageSkia image_;
  bool dark_;
};
MenuTile::MenuTile(PressedCallback callback, std::u16string text, const gfx::VectorIcon& icon, bool dark)
    : views::Button(std::move(callback)), text_(std::move(text)),
      image_(gfx::CreateVectorIcon(icon,24,Foreground(dark))), dark_(dark) { SetAccessibleName(text_); }
MenuTile::~MenuTile() = default;
void MenuTile::PaintButtonContents(gfx::Canvas* canvas) {
  if (GetState() == STATE_PRESSED) canvas->FillRect(GetLocalBounds(), dark_ ? SkColorSetRGB(74,79,84) : SkColorSetRGB(226,233,246));
  canvas->DrawImageInt(image_, width()/2-12, height()/2-29);
  canvas->DrawStringRectWithFlags(text_,gfx::FontList("sans-serif, 14px"),Foreground(dark_),
      gfx::Rect(6,height()/2+3,width()-12,40),gfx::Canvas::TEXT_ALIGN_CENTER|gfx::Canvas::MULTI_LINE);
}
BEGIN_METADATA(MenuTile)
END_METADATA
class OverflowGrid final : public views::View {
  METADATA_HEADER(OverflowGrid, views::View)
 public:
  OverflowGrid(bool dark,bool portrait,bool cache_pages);
  ~OverflowGrid() override;
  void AddTile(size_t index,std::unique_ptr<MenuTile> tile);
 protected:
  void Layout(PassKey) override;
  void OnGestureEvent(ui::GestureEvent* event) override;
  void OnPaint(gfx::Canvas* canvas) override;
 private:
  void Position();
  void Animate();
  bool dark_;
  bool portrait_;
  bool diagnostics_;
  bool cache_pages_;
  std::array<raw_ptr<views::View>,2> pages_{};
  int indicator_page_=-1;
  OverflowPaging paging_;
  base::TimeTicks gesture_started_;
  base::TimeTicks animation_started_;
  base::RepeatingTimer animation_;
};
OverflowGrid::OverflowGrid(bool dark,bool portrait,bool cache_pages) : dark_(dark),portrait_(portrait),
    diagnostics_(base::CommandLine::ForCurrentProcess()->HasSwitch("pen-diagnostics")),cache_pages_(cache_pages) {
  for(auto& page:pages_) {
    page=AddChildView(std::make_unique<views::View>());
    if(cache_pages_) {
      page->SetPaintToLayer();
      page->layer()->SetFillsBoundsOpaquely(true);
      page->SetBackground(views::CreateSolidBackground(Background(dark_)));
    }
  }
  if(diagnostics_) LOG(WARNING)<<"Pen overflow composition="<<(cache_pages_?"layer-pages":"raster-bounds");
}
OverflowGrid::~OverflowGrid() = default;
void OverflowGrid::AddTile(size_t index,std::unique_ptr<MenuTile> tile) {
  CHECK_LT(index,pages_.size()*6);
  pages_[index/6]->AddChildView(std::move(tile));
}
void OverflowGrid::Layout(PassKey) {
  int columns = portrait_ ? 2 : 3;
  int rows = 6 / columns;
  int cell_height = std::max(1,(height()-20)/rows);
  for(size_t page=0;page<pages_.size();++page) {
    pages_[page]->SetBounds(static_cast<int>(page)*width(),0,width(),std::max(1,height()-20));
    const auto& tiles=pages_[page]->children();
    for(size_t i=0;i<tiles.size();++i) {
      int column=static_cast<int>(i)%columns,row=static_cast<int>(i)/columns;
      tiles[i]->SetBounds(column*width()/columns,row*cell_height,width()/columns,cell_height);
    }
  }
  Position();
}
void OverflowGrid::Position() {
  int x=-paging_.page()*width()+static_cast<int>(paging_.offset());
  if(cache_pages_) {
    // GPU translates cached page rasters; software compositing must not pay
    // for extra textured layers merely to move the same native controls.
    gfx::Transform transform;
    transform.Translate(x,0);
    for(const auto& page:pages_)page->SetTransform(transform);
  } else {
    for(size_t page=0;page<pages_.size();++page)
      pages_[page]->SetBounds(static_cast<int>(page)*width()+x,0,width(),std::max(1,height()-20));
    SchedulePaint();
  }
  if(indicator_page_!=paging_.page()) {
    indicator_page_=paging_.page();
    SchedulePaintInRect(gfx::Rect(0,std::max(0,height()-20),width(),20));
  }
}
void OverflowGrid::OnGestureEvent(ui::GestureEvent* event) {
  if (event->type()==ui::EventType::kGestureScrollBegin) {
    bool interrupted=paging_.animating();
    animation_.Stop(); gesture_started_=base::TimeTicks::Now(); paging_.Begin(); event->SetHandled();
    int visible_x=pages_[0]->x();
    if(cache_pages_)visible_x+=static_cast<int>(pages_[0]->GetTransform().To2dTranslation().x());
    if(diagnostics_) LOG(WARNING)<<"Pen overflow begin page="<<paging_.page()<<" offset="<<paging_.offset()
        <<" visible_x="<<visible_x
        <<" model_x="<<-paging_.page()*width()+static_cast<int>(paging_.offset())<<" interrupted="<<interrupted;
  } else if (event->type()==ui::EventType::kGestureScrollUpdate) {
    paging_.Move(event->details().scroll_x(),width());
    Position(); event->SetHandled();
  } else if (event->type()==ui::EventType::kGestureScrollEnd || event->type()==ui::EventType::kScrollFlingStart) {
    double elapsed=std::max(.001,(base::TimeTicks::Now()-gesture_started_).InSecondsF());
    bool animate=paging_.End(width(),elapsed);
    Position();
    if(animate) {
      animation_started_=base::TimeTicks::Now();
      animation_.Start(FROM_HERE,base::Milliseconds(16),this,&OverflowGrid::Animate);
    }
    event->SetHandled();
  }
}
void OverflowGrid::Animate() {
  if(!paging_.animating()) { animation_.Stop(); return; }
  double t=std::min(1.,(base::TimeTicks::Now()-animation_started_).InMillisecondsF()/120.);
  paging_.Advance(t);
  Position();
  if (!paging_.animating()) animation_.Stop();
}
void OverflowGrid::OnPaint(gfx::Canvas* canvas) {
  canvas->FillRect(GetLocalBounds(),Background(dark_));
  cc::PaintFlags flags; flags.setAntiAlias(true);
  for (int i=0;i<2;++i) {
    flags.setColor(i==paging_.page()?SkColorSetRGB(26,115,232):Foreground(dark_));
    canvas->DrawCircle(gfx::PointF(width()/2.f+(i==0?-7:7),height()-9.f),i==paging_.page()?3:2,flags);
  }
}
BEGIN_METADATA(OverflowGrid)
END_METADATA
}  // namespace

std::string Window::Workdir() const {
  auto* command=base::CommandLine::ForCurrentProcess();
  auto directory=command->GetSwitchValuePath("pen-workdir");
  if (directory.empty()) directory=command->GetSwitchValuePath("user-data-dir").DirName();
  return directory.value();
}
void Window::ApplyPreferences(bool reload) {
  InstallRecoveryView();
  PublishGesturePolicy();
  static_cast<BrowserContext*>(context_.get())->SetPreferences(state_.profile.settings);
  contents_->NotifyPreferencesChanged();
  contents_->GetMutableRendererPrefs()->accept_languages=AcceptLanguages(state_.profile.settings);
  contents_->SyncRendererPrefs();
  bool mobile=Preference(state_.profile.settings,"site_profile")=="mobile";
  blink::UserAgentOverride agent=blink::UserAgentOverride::UserAgentOnly(mobile ?
      "Mozilla/5.0 (Linux; Android 10; Dictpen) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/" PEN_BROWSER_VERSION " Mobile Safari/537.36" : embedder_support::GetUserAgent());
  agent.ua_metadata_override=embedder_support::GetUserAgentMetadata();
  agent.ua_metadata_override->mobile=mobile;
  agent.ua_metadata_override->form_factors={mobile?"Mobile":"Desktop"};
  if (mobile) { agent.ua_metadata_override->platform="Android";agent.ua_metadata_override->model="Dictpen"; }
  contents_->SetUserAgentOverride(agent,true);
  ApplyPageZoom();
  if (reload) contents_->GetController().Reload(content::ReloadType::NORMAL,false);
}
void Window::ApplyPageZoom() {
  double zoom=1;
  base::StringToDouble(Preference(state_.profile.settings,"page_zoom"),&zoom);
  if (temporary_page_zoom_) zoom=temporary_page_zoom_/100.;
  // Request-desktop layout is independent of DRM resolution. The native engine
  // zoom keeps a minimum 980 CSS-pixel desktop viewport usable on portrait SKUs.
  if (Preference(state_.profile.settings,"site_profile") != "mobile")
    zoom*=std::min(1.,PageCanvasBounds(root_->width(),root_->height(),page_ratio_,0).width/980.);
  auto* map=content::HostZoomMap::GetForWebContents(contents_.get());
  if ((temporary_page_zoom_ || page_ratio_) && contents_->GetPrimaryMainFrame()) {
    map->SetTemporaryZoomLevel(contents_->GetPrimaryMainFrame()->GetGlobalId(),
                              blink::ZoomFactorToZoomLevel(zoom));
  } else {
    if (contents_->GetPrimaryMainFrame())
      map->ClearTemporaryZoomLevel(contents_->GetPrimaryMainFrame()->GetGlobalId());
    content::HostZoomMap::SetZoomLevel(contents_.get(),blink::ZoomFactorToZoomLevel(zoom));
  }
  UpdatePermissionStatus();
}
void Window::ApplyTheme() {
  dark_=Preference(state_.global,"ui_theme")=="dark";
  if (keyboard_) keyboard_->SetLocalUi(dark_, {});
  if (keyboard_) keyboard_->SetLocalLandscape(PreferenceEnabled(state_.global, "keyboard_landscape_in_portrait"));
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
      static_cast<views::ImageButton*>(action_.get()),static_cast<views::ImageButton*>(more_.get())})
    StyleCapsuleSurface(button,dark_,button==back_ || button==forward_ || button==tabs_button_);
  back_->SetImageModel(views::Button::STATE_NORMAL,ui::ImageModel::FromVectorIcon(vector_icons::kArrowBackIcon,Foreground(dark_),20));
  forward_->SetImageModel(views::Button::STATE_NORMAL,ui::ImageModel::FromVectorIcon(vector_icons::kArrowForwardIcon,Foreground(dark_),20));
  InstallRecoveryView();
  UpdateToolbar();
  UpdatePermissionStatus();
}
std::u16string Window::ValueText(const std::string& key,bool global) const {
  std::string value=Preference(global?state_.global:state_.profile.settings,key);
  if (key=="cookie_policy") return Text(value=="0"?"cookies_all":value=="1"?"cookies_third_party":"cookies_never");
  if (key=="page_zoom") { double zoom=1;base::StringToDouble(value,&zoom);return base::NumberToString16(static_cast<int>(zoom*100+.5))+u"%"; }
  if (key=="default_font_size") return base::UTF8ToUTF16(value)+u"px";
  if (key=="home_url" || key=="custom_search_template") return base::UTF8ToUTF16(value);
  return Text(value.c_str());
}
void Window::ClosePanel() {
  if(exiting_ || pending_restart_) return;
  if (keyboard_) keyboard_->ClearEditor();
  editor_=nullptr;
  panel_=Panel::kNone;tabs_open_=false;++panel_epoch_;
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
          }
        },weak_factory_.GetWeakPtr(),epoch));
  }
  if (keyboard_) keyboard_->SetWebInputBlocked(panel_closing_);
  UpdateToolbar();
  if(!panel_closing_)RestoreContentInputFocus();
}
void Window::ShowPanel(Panel panel,bool returning) {
  if (exiting_ || pending_restart_) return;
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
  if(!returning && (panel==Panel::kHistory || panel==Panel::kBookmarks)) {
    pages_.clear();page_offset_=0;pages_has_next_=false;
  }
  if (!returning && panel!=Panel::kMenu && panel!=Panel::kTabs &&
      panel_!=Panel::kNone && panel_!=panel) panel_stack_.push_back(panel_);
  panel_=panel;tabs_open_=panel==Panel::kTabs;++panel_epoch_;
  status_.clear();
  // Full internal pages must not expose the webpage at their rounded corners.
  dismiss_->SetBackground(views::CreateSolidBackground(SkColorSetARGB(37,0,0,0)));
  dismiss_->SetVisible(true);tabs_scroll_->SetVisible(true);panel_header_->SetVisible(PanelHeader(panel)||panel==Panel::kTabs);
  tabs_scroll_->SetCanProcessEventsWithinSubtree(true);panel_header_->SetCanProcessEventsWithinSubtree(true);
  if (keyboard_) keyboard_->SetWebInputBlocked(true);
  RebuildPanel(returning ? panel_offsets_[panel] : 0);UpdateToolbar();
  for(views::View* view:std::array<views::View*,3>{tabs_scroll_.get(),dismiss_.get(),panel_header_.get()})
    FadePanelView(view,1,gfx::Animation::ShouldRenderRichAnimation()?180:80);
  LOG(INFO)<<"Pen panel="<<static_cast<int>(panel_)<<" epoch="<<panel_epoch_;
  if (panel==Panel::kHistory || panel==Panel::kBookmarks) RefreshPages();
  if (panel==Panel::kProfiles) RefreshProfiles();
  if (panel==Panel::kExtensions) RefreshExtensions();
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
  if(effects.global_ui) {ApplyTheme();PublishGesturePolicy();}
  if(effects.page) ApplyPreferences(effects.reload);
  if(effects.toolbar && Preference(state_.global,"toolbar_auto_hide")=="0") CancelToolbarVisibility();
}
void Window::ShowChoice(std::string key,bool global) { choice_key_=std::move(key);choice_global_=global;ShowPanel(Panel::kChoice); }
void Window::ChangePreference(std::string key,std::string value,bool global) {
  if(closing_ || exiting_ || pending_restart_) return;
  if (!ValidPreference(key,value)) { status_=Text("invalid");RebuildPanel();return; }
  if(key=="gpu_acceleration" && !BeginRestart(73)) return;
  status_=Text("busy");RebuildPanel();
  auto before=Preference(global?state_.global:state_.profile.settings,key);
  bool editing=!global && panel_==Panel::kEdit && edit_kind_==key;
  bool activate_custom=editing && key=="custom_search_template" && activate_custom_search_;
  auto epoch=panel_epoch_;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<BrowserStore> store,int64_t profile,
      std::string directory,std::string key,std::string value,std::string before,bool global,bool activate_custom) {
    bool ok=activate_custom ? store->SetSettings(profile,{{key,value},{"search_engine","custom"}}) :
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
    return ok;
  },store_,state_.profile.id,Workdir(),key,value,before,global,activate_custom),
  base::BindOnce([](base::WeakPtr<Window> window,std::string key,std::string value,bool global,bool editing,
      bool activate_custom,uint64_t epoch,bool ok) {
    if(!window || window->closing_ || window->exiting_) return;
    if(key=="gpu_acceleration" && window->pending_restart_!=73) return;
    if(!ok) {
      if(key=="gpu_acceleration") window->CancelRestart();
      else if(window->AcceptPanelReply(epoch)) {window->status_=window->Text("failed");window->RebuildPanel();}
      return;
    }
    (global?window->state_.global:window->state_.profile.settings)[key]=value;
    if(activate_custom) window->state_.profile.settings["search_engine"]="custom";
    LOG(INFO)<<"Pen preference profile="<<window->state_.profile.id<<" key="<<key;
    if(key=="gpu_acceleration") {window->Exit(73);return;}
    if(window->pending_restart_) {
      // Successful restarts load committed values; only cancellation needs
      // these effects applied to the old WebContents.
      window->deferred_preference_effects_.Add(key,global);
      return;
    }
    PreferenceEffects effects;effects.Add(key,global);window->ApplyPreferenceEffects(effects);
    if(!window->AcceptPanelReply(epoch)) return;
    window->status_=window->Text("saved");
    if(editing && window->panel_==Panel::kEdit && window->edit_kind_==key && window->panel_epoch_==epoch)
      window->BackPanel();
    else window->RebuildPanel();
  },weak_factory_.GetWeakPtr(),key,value,global,editing,activate_custom,epoch));
}

void Window::RebuildPanel(int scroll_offset) {
  if(panel_==Panel::kNone) return;
  ResetUpdatePanelViews();
  if(panel_==Panel::kTabs) {RebuildTabs(true);return;}
  int restore=scroll_offset<0 ? tabs_scroll_->GetVisibleRect().y() : scroll_offset;
  if(keyboard_) keyboard_->ClearEditor();
  editor_=nullptr;
  tabs_new_button_=nullptr;panel_header_->RemoveAllChildViews();
  panel_header_->SetLayoutManager(std::make_unique<views::BoxLayout>(views::BoxLayout::Orientation::kHorizontal));
  panel_header_->SetBackground(views::CreateSolidBackground(Background(dark_)));
  auto* back=panel_header_->AddChildView(std::make_unique<views::ImageButton>(base::BindRepeating(&Window::BackPanel,base::Unretained(this))));
  back->SetEnabled(!pending_restart_);
  back->SetPreferredSize(gfx::Size(40,32));back->SetTooltipText(Text("back"));
  back->SetImageModel(views::Button::STATE_NORMAL,ui::ImageModel::FromVectorIcon(vector_icons::kArrowBackIcon,Foreground(dark_),20));
  auto caption=Text(panel_==Panel::kChoice?choice_key_.c_str():panel_==Panel::kEdit?edit_kind_.c_str():PanelName(panel_));
  if(!status_.empty()) caption+=u"  "+status_;
  auto* title=panel_header_->AddChildView(std::make_unique<views::Label>(caption));title->SetEnabledColor(Foreground(dark_));
  if (panel_ == Panel::kUpdate || panel_ == Panel::kDiagnostics ||
      (panel_ == Panel::kConfirm && confirmation_.starts_with("diagnostics_"))) {
    tabs_scroll_->SetContents(panel_ == Panel::kUpdate ? BuildUpdatePanel() :
        BuildDiagnosticsPanel(panel_ == Panel::kConfirm));
    root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();
    tabs_scroll_->ScrollToPosition(tabs_scroll_->vertical_scroll_bar(), restore);
    LogUpdateUi();
    return;
  }
  if(panel_==Panel::kMenu) {
    auto features=content::GetFeatureStatus();
    const auto* compositing=features.GetDict().FindString("gpu_compositing");
    auto grid=std::make_unique<OverflowGrid>(dark_,root_->width()<root_->height(),compositing && *compositing=="enabled");
    const std::array<const gfx::VectorIcon*,10> icons={&vector_icons::kStarFilledIcon,&vector_icons::kHistoryIcon,&vector_icons::kStarOldIcon,
        &vector_icons::kAccountCircleIcon,&vector_icons::kCookieIcon,&vector_icons::kSettingsIcon,&vector_icons::kRefreshIcon,&vector_icons::kExtensionOldIcon,
        &vector_icons::kTuneIcon,&vector_icons::kCloseIcon};
    for(size_t i=0;i<kMenuItems.size();++i) {
      auto tile=std::make_unique<MenuTile>(
          base::BindRepeating(&Window::SelectMenu,base::Unretained(this),kMenuItems[i].action),Text(kMenuItems[i].label),*icons[i],dark_);
      if(kMenuItems[i].action==MenuAction::kSettings)tile->SetID(kUpdateSettingsControlId);
      grid->AddTile(i,std::move(tile));
    }
    auto geometry = Geometry(root_->width(), root_->height(), toolbar_->GetVisible());
    geometry.rounded=base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display");
    geometry.toolbar_height = CurrentCapsuleGeometry().panel_top;
    const auto grid_bounds = geometry.PanelContent(false);
    grid->SetPreferredSize(gfx::Size(grid_bounds.width, grid_bounds.height));
    tabs_scroll_->SetContents(std::move(grid));root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();LogUpdateUi();return;
  }
  auto list=std::make_unique<views::View>();
  auto* layout=list->SetLayoutManager(std::make_unique<views::BoxLayout>(views::BoxLayout::Orientation::kVertical,gfx::Insets(8),8));
  layout->set_cross_axis_alignment(views::BoxLayout::CrossAxisAlignment::kStretch);
  auto row=[&](std::u16string text,base::RepeatingClosure callback,bool danger=false,bool enabled=true) {
    auto* button=list->AddChildView(std::make_unique<views::MdTextButton>(std::move(callback),text));
    button->SetPreferredSize(gfx::Size(root_->width()-16,48));button->SetCornerRadius(8);
    button->SetBgColorOverrideDeprecated(Card(dark_));button->SetStrokeColorOverrideDeprecated(danger?SkColorSetRGB(217,48,37):SK_ColorTRANSPARENT);
    button->SetEnabledTextColors(danger?SkColorSetRGB(217,48,37):Foreground(dark_));button->SetHorizontalAlignment(gfx::ALIGN_LEFT);button->SetEnabled(enabled && !pending_restart_);return button;
  };
  auto navigate=[&](const char* label,Panel pane){
    auto* button=row(Text(label),base::BindRepeating(&Window::ShowPanel,base::Unretained(this),pane,false));
    if(pane==Panel::kAbout)button->SetID(kUpdateAboutControlId);
  };
  auto info=[&](const char* label,std::u16string value) {
    auto* text=list->AddChildView(std::make_unique<views::Label>(Text(label)+u"\n"+value));
    text->SetMultiLine(true);text->SetMaxLines(2);text->SetHorizontalAlignment(gfx::ALIGN_LEFT);
    text->SetEnabledColor(Foreground(dark_));text->SetPreferredSize(gfx::Size(root_->width()-16,48));
    text->SetBorder(views::CreateEmptyBorder(gfx::Insets::VH(4,12)));
    text->SetBackground(views::CreateRoundedRectBackground(Card(dark_),8));
  };
  auto choice=[&](const char* key,bool global=false){row(Text(key)+u"  "+ValueText(key,global),base::BindRepeating(&Window::ShowChoice,base::Unretained(this),std::string(key),global));};
  auto edit=[&](const char* key){row(Text(key)+u"  "+ValueText(key,false),base::BindRepeating(&Window::BeginEdit,base::Unretained(this),std::string(key),Preference(state_.profile.settings,key),false));};
  auto toggle=[&](const char* key,bool global=false) {
    auto* card=list->AddChildView(std::make_unique<views::View>());card->SetPreferredSize(gfx::Size(root_->width()-16,48));
    card->SetBackground(views::CreateRoundedRectBackground(Card(dark_),8));
    auto* horizontal=card->SetLayoutManager(std::make_unique<views::BoxLayout>(views::BoxLayout::Orientation::kHorizontal,gfx::Insets::VH(0,12)));
    auto* label=card->AddChildView(std::make_unique<views::Label>(Text(key)));label->SetHorizontalAlignment(gfx::ALIGN_LEFT);label->SetEnabledColor(Foreground(dark_));horizontal->SetFlexForView(label,1);
    if (std::string(key) == "keyboard_landscape_in_portrait") { label->SetMultiLine(true); label->SetMaxLines(2); }
    bool checked=PreferenceEnabled(global?state_.global:state_.profile.settings,key);
    auto* control=card->AddChildView(std::make_unique<views::ToggleButton>(base::BindRepeating(&Window::ChangePreference,
        base::Unretained(this),std::string(key),checked?std::string("0"):std::string("1"),global)));
    control->SetIsOn(checked);control->SetAccessibleName(Text(key));control->SetEnabled(!pending_restart_);
  };
  switch(panel_) {
    case Panel::kPageTools: {
      row(Text(toolbar_->GetVisible()?"page_tools_hide":"page_tools_show"),
          base::BindRepeating([](Window* w) {
            if (w->panel_!=Panel::kPageTools || !w->CanToggleToolbar()) return;
            w->CancelToolbarVisibility();
            w->toolbar_presentation_.Toggle(w->fullscreen_);
            w->SyncToolbarPresentation();
            w->RebuildPanel();
          },base::Unretained(this)));
      double default_zoom=1;
      base::StringToDouble(Preference(state_.profile.settings,"page_zoom"),&default_zoom);
      const int current=temporary_page_zoom_?temporary_page_zoom_:std::lround(default_zoom*100);
      auto* zoom=list->AddChildView(std::make_unique<views::View>());
      auto* zoom_layout=zoom->SetLayoutManager(std::make_unique<views::BoxLayout>(
          views::BoxLayout::Orientation::kHorizontal,gfx::Insets(),4));
      const auto lower=std::lower_bound(kPageZoomSteps.begin(),kPageZoomSteps.end(),current);
      const auto upper=std::upper_bound(kPageZoomSteps.begin(),kPageZoomSteps.end(),current);
      auto button=[&](views::View* parent,views::BoxLayout* box,std::u16string label,
                      std::u16string name,base::RepeatingClosure callback,bool enabled,bool selected) {
        auto* control=parent->AddChildView(std::make_unique<views::MdTextButton>(
            std::move(callback),label));
        control->SetMinSize(gfx::Size());
        control->SetCustomPadding(gfx::Insets::VH(0,2));
        control->SetPreferredSize(gfx::Size(0,44));
        control->SetTooltipText(name);
        control->SetAccessibleName(name);
        control->SetCornerRadius(8);
        control->SetBgColorOverrideDeprecated(selected?ChromeOutlineColor(dark_):Card(dark_));
        control->SetEnabledTextColors(Foreground(dark_));
        control->SetEnabled(enabled);
        box->SetFlexForView(control,1);
      };
      const auto change_zoom=[](Window* w,int percentage) {
        if (w->panel_!=Panel::kPageTools) return;
        w->temporary_page_zoom_=percentage;
        w->ApplyPageZoom();
        w->RebuildPanel();
      };
      button(zoom,zoom_layout,u"\u2212",Text("page_tools_zoom_out"),base::BindRepeating(
          change_zoom,base::Unretained(this),lower==kPageZoomSteps.begin()?current:*std::prev(lower)),
          lower!=kPageZoomSteps.begin(),false);
      button(zoom,zoom_layout,base::NumberToString16(current)+u"%",Text("page_tools_reset_zoom"),
          base::BindRepeating(change_zoom,base::Unretained(this),0),true,false);
      button(zoom,zoom_layout,u"+",Text("page_tools_zoom_in"),base::BindRepeating(
          change_zoom,base::Unretained(this),upper==kPageZoomSteps.end()?current:*upper),
          upper!=kPageZoomSteps.end(),false);
      auto* ratios=list->AddChildView(std::make_unique<views::View>());
      auto* ratio_layout=ratios->SetLayoutManager(std::make_unique<views::BoxLayout>(
          views::BoxLayout::Orientation::kHorizontal,gfx::Insets(),4));
      for (size_t i=0;i<kPageRatios.size();++i) {
        const auto label=i?std::u16string(kPageRatios[i]):Text("page_tools_native");
        button(ratios,ratio_layout,label,label,base::BindRepeating([](Window* w,int ratio) {
          if (w->panel_!=Panel::kPageTools) return;
          w->SetPageCanvasRatio(ratio);
          w->RebuildPanel();
        },base::Unretained(this),static_cast<int>(i)),true,page_ratio_==static_cast<int>(i));
      }
      break;
    }
    case Panel::kExtensions:
      for (const auto& extension : extension_entries_)
        row(base::UTF8ToUTF16(extension.name) + u"  " + Text(extension.enabled ? "on" : "off"),
            base::BindRepeating(&Window::OpenExtensionDetails, base::Unretained(this), extension.id),
            false, !extension_operation_pending_);
      if (extension_entries_.empty()) row(Text("empty"), {}, false, false);
      break;
    case Panel::kManageExtension: {
      const auto found = std::find_if(extension_entries_.begin(), extension_entries_.end(),
          [this](const auto& entry) { return entry.id == selected_extension_; });
      if (found == extension_entries_.end()) { row(Text("empty"), {}, false, false); break; }
      info("extensions", base::UTF8ToUTF16(found->name));
      info("version", base::UTF8ToUTF16(found->version));
      row(Text(found->enabled ? "extension_disable" : "extension_enable"),
          base::BindRepeating(&Window::RunExtensionOperation, base::Unretained(this),
              found->enabled ? extensions::Operation::kDisable : extensions::Operation::kEnable),
          false, !extension_operation_pending_);
      row(Text("reload"), base::BindRepeating(&Window::RunExtensionOperation,
          base::Unretained(this), extensions::Operation::kReload), false, !extension_operation_pending_);
      if (found->has_action) row(Text("extension_action"), base::BindRepeating(&Window::RunExtensionOperation,
          base::Unretained(this), extensions::Operation::kInvokeAction), false,
          !extension_operation_pending_ && CanInvokeExtensionAction(found->id));
      if (found->has_options) row(Text("extension_options"), base::BindRepeating(&Window::RunExtensionOperation,
          base::Unretained(this), extensions::Operation::kOpenOptions), false, found->enabled && !extension_operation_pending_);
      row(Text("extension_remove"), base::BindRepeating(&Window::ConfirmAction,
          base::Unretained(this), std::string("extension_remove"), int64_t(0)), true, !extension_operation_pending_);
      break;
    }
    case Panel::kSettings:
      navigate("appearance",Panel::kAppearance);navigate("web",Panel::kWeb);navigate("startup",Panel::kStartup);
      if (audio_routes_) navigate("audio_output", Panel::kAudioOutput);
      navigate("privacy",Panel::kPrivacy);navigate("language",Panel::kLanguage);navigate("about",Panel::kAbout);break;
    case Panel::kAudioOutput: {
      if (!audio_routes_) break;
      const auto& audio = audio_routes_->state();
      auto output = Text(audio.unavailable() ? "audio_not_ready" :
                         !audio.ready() ? "audio_switching" :
                         audio.target().empty() ? "audio_speaker" : "audio_bluetooth");
      if (audio.muted()) output += u" · " + Text("audio_muted");
      info("audio_output", std::move(output));
      row(Text("audio_follow"), base::BindRepeating(&AudioRoutes::Follow,
                                                   base::Unretained(audio_routes_.get())));
      row(Text("audio_speaker"), base::BindRepeating(&AudioRoutes::Select,
           base::Unretained(audio_routes_.get()), std::string()));
      for (const auto& device : audio_routes_->outputs()) {
        auto name = base::UTF8ToUTF16(device.label);
        for (auto& ch : name) {
          if (ch < 32 || (ch >= 0x7f && ch <= 0x9f) ||
              (ch >= 0x202a && ch <= 0x202e) || (ch >= 0x2066 && ch <= 0x2069))
            ch = u' ';
        }
        auto label = name.empty() ? Text("audio_bluetooth") : std::move(name);
        if (audio.ready() && device.address == audio.target()) label = u"✓ " + label;
        row(std::move(label), base::BindRepeating(&AudioRoutes::Select,
            base::Unretained(audio_routes_.get()), device.address));
      }
      row(Text(audio.muted() ? "audio_restore" : "audio_mute"),
          base::BindRepeating(&AudioRoutes::MuteOrRestore,
                              base::Unretained(audio_routes_.get())),
          false, audio.ready() || !audio.muted());
      if (!audio.ready()) row(Text("audio_retry"), base::BindRepeating(
          &AudioRoutes::Retry, base::Unretained(audio_routes_.get())));
      break;
    }
    case Panel::kAppearance: {
      choice("ui_theme",true);toggle("toolbar_auto_hide",true);toggle("toolbar_gesture_in_immersive",true);
      toggle("keyboard_landscape_in_portrait",true);
      toggle("gpu_acceleration",true);info("renderer",Text(Renderer().c_str()));
      choice("page_zoom");choice("default_font_size");
      toggle("prefer_60hz",true);
      std::u16string rate=Text("screen_refresh_unknown");
      if(display_refresh_millihz_>0) {
        const int hundredths=(display_refresh_millihz_+5)/10;
        rate=base::NumberToString16(hundredths/100)+u"."+(hundredths%100<10 ? u"0" : u"")+
             base::NumberToString16(hundredths%100)+u" Hz";
      }
      info("screen_refresh_rate",std::move(rate));
      break;
    }
    case Panel::kWeb:
      choice("site_profile");toggle("javascript_enabled");toggle("autoplay_requires_gesture");toggle("smooth_scrolling");toggle("block_popups");break;
    case Panel::kStartup:
      choice("search_engine");edit("custom_search_template");edit("home_url");toggle("restore_tabs");break;
    case Panel::kPrivacy:
    case Panel::kManageProfile:
      if(panel_==Panel::kManageProfile) row(Text("rename_profile"),base::BindRepeating(&Window::BeginEdit,base::Unretained(this),std::string("rename_profile"),state_.profile.name,false),false,state_.profile.id!=0);
      choice("cookie_policy");
      for(const char* action:{"clear_site","clear_cache","clear_history"}) row(Text(action),base::BindRepeating(&Window::ConfirmAction,base::Unretained(this),std::string(action),int64_t(0)),true);
      if(panel_==Panel::kPrivacy) navigate("site_permissions",Panel::kPermissions);
      if(panel_==Panel::kPrivacy) row(Text("diagnostics"),base::BindRepeating(
          &Window::OpenDiagnosticsPanel,base::Unretained(this)));
      if(panel_==Panel::kManageProfile) row(Text("delete_profile"),base::BindRepeating(&Window::ConfirmAction,base::Unretained(this),std::string("delete_profile"),state_.profile.id),true,!state_.profile.is_default && state_.profile.id!=0);
      break;
    case Panel::kPermissions: {
      auto& permissions = static_cast<BrowserContext*>(context_.get())->capture_permissions();
      auto* main = contents_->GetPrimaryMainFrame();
      auto details = [&](const char* label, const std::u16string& value) {
        auto* text = list->AddChildView(std::make_unique<views::Label>(Text(label) + u"\n" + value));
        text->SetMultiLine(true);text->SetAllowCharacterBreak(true);
        text->SetHorizontalAlignment(gfx::ALIGN_LEFT);text->SetEnabledColor(Foreground(dark_));
        text->SetBorder(views::CreateEmptyBorder(gfx::Insets::VH(6,12)));
        text->SetBackground(views::CreateRoundedRectBackground(Card(dark_),8));
        const int width = std::max(1,root_->width()-32);
        text->SetPreferredSize(gfx::Size(width,std::max(48,text->GetHeightForWidth(width))));
      };
      details("capture_embedding",base::UTF8ToUTF16(main->GetLastCommittedOrigin().Serialize()));
      details("capture_scope",Text("capture_scope_document"));
      auto permission_row = [&](content::RenderFrameHost* target,unsigned mask,const char* event_reason) {
        details("capture_requesting",base::UTF8ToUTF16(target->GetLastCommittedOrigin().Serialize()));
        details(mask==1?"capture_mic":mask==2?"capture_camera":"capture_other",
            Text(PermissionState(target,mask,event_reason))+u"\n"+Text(event_reason));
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
      if(!displayed) {
        details("capture_last_result",Text("capture_not_requested"));
        for(unsigned mask : {1u,2u})permission_row(main,mask,permissions.PeekReason(main,mask));
      }
      row(Text("capture_reset_page"),base::BindRepeating([](base::WeakPtr<Window> window) {
        if(!window || window->closing_ || window->exiting_)return;
        static_cast<BrowserContext*>(window->context_.get())->capture_permissions()
            .RevokeDocument(window->contents_->GetPrimaryMainFrame());
        if(window) {window->status_=window->Text("capture_ask");window->RebuildPanel();}
      },weak_factory_.GetWeakPtr()));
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
      auto selected=Preference(choice_global_?state_.global:state_.profile.settings,key);
      for(const auto& value:values) {
        std::u16string label=key=="page_zoom"||key=="default_font_size"?base::UTF8ToUTF16(value):key=="cookie_policy"?Text(value=="0"?"cookies_all":value=="1"?"cookies_third_party":"cookies_never"):Text(value.c_str());
        auto* radio=list->AddChildView(std::make_unique<views::RadioButton>(label,1));radio->SetChecked(value==selected);radio->SetPreferredSize(gfx::Size(root_->width()-16,48));
        radio->SetEnabled(!pending_restart_);
        radio->SetCallback(base::BindRepeating([](Window* window,std::string key,std::string value) {
          if(key=="search_engine" && value=="custom" && !ValidSearchTemplate(Preference(window->state_.profile.settings,"custom_search_template"))) {
            window->BeginEdit("custom_search_template","",true);return;
          }
          window->ChangePreference(key,value,window->choice_global_);
        },base::Unretained(this),key,value));
      }
      break;
    }
    case Panel::kProfiles:
      for(const auto& profile:state_.profiles) {
        auto* item=row(base::UTF8ToUTF16(profile.name),base::BindRepeating(&Window::SwitchProfile,base::Unretained(this),profile.id,false));
        if(profile.id==state_.profile.id) item->SetImageModel(views::Button::STATE_NORMAL,ui::ImageModel::FromVectorIcon(vector_icons::kCheckCircleFilledIcon,Foreground(dark_),18));
      }
      row(Text("guest"),base::BindRepeating(&Window::SwitchProfile,base::Unretained(this),int64_t(0),true));
      row(Text("new_profile"),base::BindRepeating(&Window::BeginEdit,base::Unretained(this),std::string("new_profile"),std::string(),false),false,state_.profiles.size()<8);
      navigate("manage_profile",Panel::kManageProfile);break;
    case Panel::kHistory:
    case Panel::kBookmarks:
      for(const auto& page:pages_) {
        auto* card=list->AddChildView(std::make_unique<views::View>());card->SetPreferredSize(gfx::Size(root_->width()-16,48));
        auto* horizontal=card->SetLayoutManager(std::make_unique<views::BoxLayout>(views::BoxLayout::Orientation::kHorizontal));
        auto* open=card->AddChildView(std::make_unique<views::MdTextButton>(base::BindRepeating([](Window* window,std::string url){window->ClosePanel();window->Load(GURL(url));},base::Unretained(this),page.url),base::UTF8ToUTF16(page.title.empty()?page.url:page.title)));
        open->SetBgColorOverrideDeprecated(Card(dark_));open->SetEnabledTextColors(Foreground(dark_));open->SetCornerRadius(8);horizontal->SetFlexForView(open,1);
        StyleChromeAction(open);
        auto* erase=card->AddChildView(std::make_unique<views::ImageButton>(base::BindRepeating(&Window::ConfirmAction,base::Unretained(this),
            std::string(panel_==Panel::kBookmarks?"delete_bookmark":"delete_visit"),page.id)));
        erase->SetImageModel(views::Button::STATE_NORMAL,ui::ImageModel::FromVectorIcon(vector_icons::kCloseIcon,SkColorSetRGB(217,48,37),20));erase->SetPreferredSize(gfx::Size(48,48));erase->SetTooltipText(Text("delete"));
      }
      if(pages_.empty()) row(Text("empty"),{},false,false);
      row(Text("previous"),base::BindRepeating([](Window* window){window->page_offset_=std::max(0,window->page_offset_-7);window->RefreshPages(true);},base::Unretained(this)),false,page_offset_>0);
      row(Text("next"),base::BindRepeating([](Window* window){window->page_offset_+=7;window->RefreshPages(true);},base::Unretained(this)),false,pages_has_next_);break;
    case Panel::kRotation: {
      auto mode=base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("pen-browser-mode");
      for(const char* value:{"native","rotate90","rotate180","rotate270"}) {
        auto* item=row(Text(value),base::BindRepeating(&Window::Rotate,base::Unretained(this),std::string(value)));
        if(mode==value) item->SetImageModel(views::Button::STATE_NORMAL,ui::ImageModel::FromVectorIcon(vector_icons::kCheckCircleFilledIcon,Foreground(dark_),18));
      }
      break;
    }
    case Panel::kConfirm: {
      const bool enabled = confirmation_ != "extension_remove" || !extension_operation_pending_;
      row(Text(confirmation_.starts_with("delete_")?"delete":confirmation_.c_str()),{},true,false);
      row(Text("confirm"),base::BindRepeating(&Window::PerformConfirmedAction,base::Unretained(this)),true,enabled);
      row(Text("cancel"),base::BindRepeating(&Window::BackPanel,base::Unretained(this)),false,enabled);break;
    }
    case Panel::kAbout:
      info("app_version",CurrentApplicationVersion());
      info("engine_version",u"Chromium " +base::UTF8ToUTF16(std::string(PEN_BROWSER_VERSION)));
      row(Text("update_check"),base::BindRepeating(&Window::OpenUpdatePanel,base::Unretained(this)),
          false,update_controller_ && !updates_stopped_)->SetID(kUpdateCheckControlId);
      info("profiles",base::UTF8ToUTF16(state_.profile.name));
      info("renderer",Text(Renderer().c_str()));
      info("display",base::NumberToString16(root_->width())+u"×"+base::NumberToString16(root_->height())+u"  "+base::UTF8ToUTF16(base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("pen-browser-mode")));
      break;
    case Panel::kEdit:
      editor_=list->AddChildView(std::make_unique<views::Textfield>());editor_->SetPreferredSize(gfx::Size(root_->width()-16,48));
      StyleChromeTextfield(editor_,dark_);
      editor_->SetText(base::UTF8ToUTF16(edit_value_));
      editor_->SetTextInputType(edit_kind_=="home_url"||edit_kind_=="custom_search_template"?ui::TEXT_INPUT_TYPE_URL:ui::TEXT_INPUT_TYPE_TEXT);
      editor_->SetAccessibleName(Text(edit_kind_.c_str()));
      if(keyboard_) keyboard_->RegisterEditor(editor_,edit_kind_,base::BindRepeating(&Window::ConfirmEdit,base::Unretained(this),edit_kind_));
      break;
    default:break;
  }
  int rows=static_cast<int>(list->children().size());
  int list_height=8;
  for(const auto& child:list->children())list_height+=child->GetPreferredSize().height()+8;
  list->SetPreferredSize(gfx::Size(root_->width()-16,list_height));
  tabs_scroll_->SetContents(std::move(list));root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();
  panel_header_->DeprecatedLayoutImmediately();
  tabs_scroll_->ScrollToPosition(tabs_scroll_->vertical_scroll_bar(),restore);
  LogUpdateUi();
  if(base::CommandLine::ForCurrentProcess()->HasSwitch("pen-diagnostics")) LOG(WARNING)<<"Pen list panel="<<static_cast<int>(panel_)<<" page="<<page_offset_
      <<" scroll="<<tabs_scroll_->GetVisibleRect().y()<<" rows="<<rows;
  LOG(INFO)<<"Pen header panel="<<static_cast<int>(panel_)<<" bounds="<<panel_header_->bounds().ToString()
      <<" back="<<back->bounds().ToString()<<" visible="<<panel_header_->GetVisible();
  if(editor_) editor_->RequestFocus();
}
void Window::RefreshPages(bool reset_scroll) {
  auto panel=panel_;auto epoch=panel_epoch_;
  auto sequence=++page_load_sequence_;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<BrowserStore> store,int64_t profile,bool bookmarks,int offset) {
    StoredPageWindow pages;bool ok=store->ReadPageWindow(profile,bookmarks,offset,7,&pages);
    return std::make_pair(ok,std::move(pages));
  },store_,state_.profile.id,panel==Panel::kBookmarks,page_offset_),
  base::BindOnce([](base::WeakPtr<Window> window,Panel panel,uint64_t epoch,uint64_t sequence,bool reset_scroll,
      std::pair<bool,StoredPageWindow> result) {
    if(!window || !window->AcceptPanelReply(epoch) || window->panel_!=panel || window->page_load_sequence_!=sequence) return;
    if(result.first) {
      window->pages_=std::move(result.second.pages);window->pages_has_next_=result.second.has_next;
      window->page_offset_=result.second.offset;
    } else window->status_=window->Text("failed");
    window->RebuildPanel(reset_scroll?0:-1);
  },weak_factory_.GetWeakPtr(),panel,epoch,sequence,reset_scroll));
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
  activate_custom_search_=activate_custom_search;
  edit_kind_=std::move(kind);edit_value_=std::move(value);ShowPanel(Panel::kEdit);
}
void Window::ConfirmEdit(std::string kind,std::u16string text) {
  if(exiting_ || pending_restart_ || panel_!=Panel::kEdit || kind!=edit_kind_) return;
  std::string value=base::UTF16ToUTF8(text);edit_value_=value;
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
    if (send) update_controller_->SendDiagnostics();
    else update_controller_->ClearDiagnostics();
    return;
  }
  if (confirmation_=="extension_remove") { RunExtensionOperation(extensions::Operation::kUnload); return; }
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
  if(mode==base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("pen-browser-mode")) {ClosePanel();return;}
  if(mode!="native" && mode!="rotate90" && mode!="rotate180" && mode!="rotate270") return;
  if(!BeginRestart(72)) return;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce(&WriteSessionFile,Workdir(),std::string("display-mode"),mode),
      base::BindOnce([](base::WeakPtr<Window> window,bool ok) {if(window && !window->closing_ && !window->exiting_ && window->pending_restart_==72) {if(ok) window->Exit(72);else window->CancelRestart();}},weak_factory_.GetWeakPtr()));
}
bool Window::BeginRestart(int code) {
  if(exiting_ || pending_restart_ || tab_departure_.busy() || (code!=72 && code!=73 && code!=75)) return false;
  if(update_controller_ && update_controller_->snapshot().stage==UpdateStage::kInstalling)return false;
  CancelToolbarVisibility();
  pending_restart_=code;status_=Text("busy");
  if(update_controller_ && !updates_stopped_)update_controller_->Cancel();
  if (extension_surface_) extension_surface_->Close();
  if (extension_permission_prompt_) extension_permission_prompt_->Close();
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
  auto extension_window = weak_factory_.GetWeakPtr();
  if (auto* extensions = static_cast<BrowserContext*>(context_.get())->extensions())
    extensions->SetSuspended(false);
  if (!extension_window || closing_ || exiting_ || pending_restart_) return;
  ApplyPreferenceEffects(deferred_preference_effects_.Take());
  status_=Text("failed");RebuildPanel();UpdateToolbar();
}
void Window::Exit(int code) {
  if(exiting_) return;
  exiting_=true;
  StopUpdates();
  if (extension_surface_) extension_surface_->Close();
  if (extension_permission_prompt_) extension_permission_prompt_->Close();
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
  ResetPageTools();
  ApplyPageZoom();
  CancelToolbarVisibility();
  fullscreen_=true;toolbar_presentation_.fullscreen_reveal=false;ClosePanel();SyncToolbarPresentation();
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
      [](base::WeakPtr<Window> window,base::WeakPtr<content::WebContents> source,uint64_t epoch,content::OpenURLParams params) {
        if(!window) return;
        --window->pending_popups_;
        if(window->closing_ || window->exiting_ || !source || source.get()!=window->contents_.get() ||
            epoch!=window->navigation_epoch_) return;
        window->OpenURLFromTab(source.get(),params,{});
      },weak_factory_.GetWeakPtr(),contents_->GetWeakPtr(),navigation_epoch_,std::move(params)));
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
  progress_->SetVisible(next!=ToolbarMode::kHidden && contents_ && contents_->IsLoading() && progress_->GetValue()<1);
  root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();
}
bool Window::CanToggleToolbar() const {
  return contents_ && !closing_ && !exiting_ && !pending_restart_ && !tab_departure_.busy() &&
      !(keyboard_ && (keyboard_->IsLocalOpen() || keyboard_->IsSystemOpen() || keyboard_->IsAddressEditing())) &&
      !dialogs_->GetVisible() && !capture_prompt_->GetVisible() && !audio_notice_->GetVisible();
}
void Window::ToggleToolbarManually() {
  if(!CanToggleToolbar())return;
  CancelToolbarVisibility();
  ClosePanel();
  toolbar_presentation_.Toggle(fullscreen_);
  SyncToolbarPresentation();
}
bool Window::CanSwipeBack() const {
  return contents_ && !closing_ && !exiting_ && !pending_restart_ && !tab_departure_.busy() &&
      panel_==Panel::kNone && !panel_closing_ && !fullscreen_ && !recovery_needed_ && !contents_->IsCrashed() &&
      !(keyboard_ && (keyboard_->IsLocalOpen() || keyboard_->IsSystemOpen())) &&
      !dialogs_->GetVisible() && !capture_prompt_->GetVisible() && !audio_notice_->GetVisible() &&
      contents_->GetController().CanGoBack();
}
bool Window::CanOpenPageTools() const {
  return contents_ && widget_ && widget_->IsActive() && CanToggleToolbar() &&
      !fullscreen_ && !recovery_needed_ && !contents_->IsCrashed() && !panel_closing_ &&
      panel_==Panel::kNone && root_->width()>=200 && root_->height()>=180 &&
      (!audio_routes_ || audio_routes_->host_accepts_input());
}
void Window::PublishGesturePolicy() {
  const auto workdir=base::CommandLine::ForCurrentProcess()->GetSwitchValuePath("pen-workdir");
  if(workdir.empty())return;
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
      contents_->GetController().GoBack();
    }
    return;
  }
  if (keyboard_ && keyboard_->IsLocalOpen()) {
    if (event->key_code() == ui::VKEY_F9) event->StopPropagation();
    return;
  }
  if(capture_prompt_->GetVisible()){capture_prompt_->HandleKey(event);return;}
  if(dialogs_->GetVisible()){dialogs_->HandleKey(event);return;}
  if (audio_notice_->GetVisible()) {
    if (event->key_code() == ui::VKEY_ESCAPE || event->key_code() == ui::VKEY_BROWSER_BACK) {
      event->StopPropagation();
      if (event->type() == ui::EventType::kKeyPressed)
        audio_routes_->Answer(audio_notice_loss_, AudioRoutes::NoticeAction::kDismiss);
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
  if (!audio_routes_->host_accepts_input() && panel_==Panel::kPageTools) ClosePanel();
  PublishGesturePolicy();
  if (refresh_panel && panel_ == Panel::kAudioOutput) RebuildPanel();
  const auto& route = audio_routes_->state();
  const bool show = route.notice() && audio_routes_->host_accepts_input() &&
      widget_->IsVisible() && widget_->IsActive() && !pending_restart_ &&
      !capture_prompt_->GetVisible() && !dialogs_->GetVisible() &&
      root_->width() >= 200 && root_->height() >= 180 &&
      !(keyboard_ && (keyboard_->IsLocalOpen() || keyboard_->IsSystemOpen()));
  if (!show) {
    if (audio_notice_->GetVisible()) {
      audio_notice_->SetVisible(false);
      PublishGesturePolicy();
    }
    return;
  }
  const bool speaker_ready = route.ready() && route.target().empty();
  const bool speaker_failed = route.unavailable() && route.target().empty();
  if (audio_notice_->GetVisible() && audio_notice_loss_ == route.loss() &&
      audio_notice_can_restore_ == speaker_ready &&
      audio_notice_output_error_ == speaker_failed) return;
  audio_notice_loss_ = route.loss();
  audio_notice_can_restore_ = speaker_ready;
  audio_notice_output_error_ = speaker_failed;
  audio_notice_->RemoveAllChildViews();
  auto* center = audio_notice_->SetLayoutManager(std::make_unique<views::BoxLayout>(
      views::BoxLayout::Orientation::kVertical));
  center->set_main_axis_alignment(views::BoxLayout::MainAxisAlignment::kCenter);
  center->set_cross_axis_alignment(views::BoxLayout::CrossAxisAlignment::kCenter);
  auto* card = audio_notice_->AddChildView(std::make_unique<views::View>());
  card->SetPreferredSize(gfx::Size(std::min(420, root_->width() - 24), 170));
  card->SetBackground(views::CreateRoundedRectBackground(Card(dark_), 8));
  auto* layout = card->SetLayoutManager(std::make_unique<views::BoxLayout>(
      views::BoxLayout::Orientation::kVertical, gfx::Insets(12), 10));
  layout->set_cross_axis_alignment(views::BoxLayout::CrossAxisAlignment::kStretch);
  auto* label = card->AddChildView(std::make_unique<views::Label>(Text("audio_lost")));
  label->SetEnabledColor(Foreground(dark_));
  label->SetMultiLine(true);
  label->SetHorizontalAlignment(gfx::ALIGN_LEFT);
  layout->SetFlexForView(label, 1);
  auto action = [this, card](const char* text, AudioRoutes::NoticeAction choice) {
    return card->AddChildView(std::make_unique<views::MdTextButton>(
        base::BindRepeating(&AudioRoutes::Answer, base::Unretained(audio_routes_.get()),
                            audio_notice_loss_, choice), Text(text)));
  };
  auto* restore = action(speaker_ready ? "audio_restore_speaker" :
                         speaker_failed ? "audio_speaker_unavailable" : "audio_switching",
                         AudioRoutes::NoticeAction::kRestoreSpeaker);
  restore->SetEnabled(speaker_ready);
  auto* keep = action("audio_keep", AudioRoutes::NoticeAction::kKeepMuted);
  audio_notice_->SetVisible(true);
  PublishGesturePolicy();
  widget_->LayoutRootViewIfNecessary();
  keep->RequestFocus();
}
void Window::OnTouchEvent(ui::TouchEvent* event) {
  if (keyboard_ && keyboard_->IsLocalOpen()) return;
  if(event->type()==ui::EventType::kTouchPressed) {
    contacts_.insert(event->pointer_details().id);
    toolbar_timer_.Stop();++toolbar_visibility_epoch_;
  }
  if(event->type()==ui::EventType::kTouchReleased || event->type()==ui::EventType::kTouchCancelled) contacts_.erase(event->pointer_details().id);
  if(event->type()==ui::EventType::kTouchCancelled) {
    CancelToolbarVisibility();capsule_.SetProgress(capsule_.expanded()?0:1);RefreshCapsule();
  } else if(event->type()==ui::EventType::kTouchReleased && contacts_.empty()) QueueCapsuleSettle();
  if (capture_sessions_) capture_sessions_->Touch(event, CaptureWebPoint(event->root_location()), contacts_.size());
}
void Window::OnMouseEvent(ui::MouseEvent* event) {
  if (keyboard_ && keyboard_->IsLocalOpen()) return;
  if (capture_sessions_) capture_sessions_->Mouse(event, CaptureWebPoint(event->root_location()));
}
void Window::RefreshToolbarInputWidgets() {
  if (!contents_) return;
  contents_->ForEachRenderFrameHost([this](content::RenderFrameHost* frame) {
    if (!frame->IsRenderFrameLive()) return;
    auto* widget = frame->GetRenderWidgetHost();
    if (widget && !toolbar_input_.IsObservingSource(widget)) {
      toolbar_widget_lifetime_.AddObservation(widget);
      toolbar_input_.AddObservation(widget);
    }
  });
  auto* primary = contents_->GetPrimaryMainFrame();
  auto* widget = primary ? primary->GetRenderWidgetHost() : nullptr;
  if (widget != capsule_metadata_widget_) {
    capsule_metadata_.Reset();capsule_metadata_widget_=widget;
    if (widget) {
      // Even an initial, not-yet-live primary widget owns a metadata provider.
      if(!toolbar_widget_lifetime_.IsObservingSource(widget))toolbar_widget_lifetime_.AddObservation(widget);
      if(!toolbar_input_.IsObservingSource(widget))toolbar_input_.AddObservation(widget);
      capsule_metadata_.Observe(static_cast<content::RenderWidgetHostImpl*>(widget)->render_frame_metadata_provider());
    }
    page_at_top_=true;
  }
}
void Window::RenderFrameCreated(content::RenderFrameHost*) {
  RefreshToolbarInputWidgets();
}
void Window::RenderWidgetHostDestroyed(content::RenderWidgetHost* widget) {
  if(widget==capsule_metadata_widget_) {
    capsule_metadata_.Reset();capsule_metadata_widget_=nullptr;
    CancelToolbarVisibility();capsule_.SetProgress(capsule_.expanded()?0:1);RefreshCapsule();
  }
  toolbar_input_.RemoveObservation(widget);
  toolbar_widget_lifetime_.RemoveObservation(widget);
}
CapsuleGeometry Window::CurrentCapsuleGeometry() const {
  const auto metrics=address_->MeasureAddress();
  return CapsuleBounds(root_->width(),root_->height(),capsule_.progress(),metrics.domain,
      metrics.body,metrics.scheme,capsule_forward_,toolbar_->GetVisible(),
      base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display"));
}
void Window::RefreshCapsule() {
  if(closing_ || !root_ || !widget_)return;
  root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();
}
void Window::AnimateCapsule(bool expanded) {
  if(closing_ || exiting_ || pending_restart_ || !toolbar_->GetVisible())return;
  toolbar_timer_.Stop();capsule_animation_.Stop();
  capsule_.SetExpanded(expanded);
  toolbar_presentation_.style=expanded?ToolbarMode::kExpanded:ToolbarMode::kCapsule;
  capsule_animation_from_=capsule_.progress();capsule_animation_to_=expanded?0:1;
  if(!gfx::Animation::ShouldRenderRichAnimation() ||
      std::abs(capsule_animation_from_-capsule_animation_to_)<.001) {
    capsule_.SetProgress(capsule_animation_to_);RefreshCapsule();return;
  }
  capsule_animation_started_=base::TimeTicks::Now();
  capsule_animation_.Start(FROM_HERE,base::Milliseconds(16),this,&Window::TickCapsule);
}
void Window::TickCapsule() {
  if(closing_ || exiting_ || pending_restart_ || !toolbar_->GetVisible()) {CancelToolbarVisibility();return;}
  const double time=(base::TimeTicks::Now()-capsule_animation_started_).InMillisecondsF()/300.;
  capsule_.SetProgress(capsule_animation_from_+
      (capsule_animation_to_-capsule_animation_from_)*CapsuleState::Ease(time));
  if(time>=1)capsule_animation_.Stop();
  RefreshCapsule();
}
void Window::QueueCapsuleSettle() {
  if (closing_ || exiting_ || pending_restart_) return;
  if(!capsule_.dragging())return;
  const auto epoch = ++toolbar_visibility_epoch_;
  toolbar_timer_.Start(FROM_HERE, base::Milliseconds(140), base::BindOnce(
      [](base::WeakPtr<Window> window, uint64_t epoch) {
        if (!window || epoch != window->toolbar_visibility_epoch_ || window->closing_ ||
            window->exiting_ || window->pending_restart_ || !window->contacts_.empty() ||
            window->panel_!=Panel::kNone) return;
        if(window->capsule_.End())window->AnimateCapsule(window->capsule_.expanded());
      }, weak_factory_.GetWeakPtr(), epoch));
}
void Window::CancelToolbarVisibility() {
  toolbar_timer_.Stop();
  capsule_animation_.Stop();capsule_.CancelDrag();capsule_web_gesture_=false;
  ++toolbar_visibility_epoch_;
}
void Window::DeferToolbarVisibility(const blink::WebInputEvent& event) {
  if (!capsule_.dragging()) return;
  using Type = blink::WebInputEvent::Type;
  switch (event.GetType()) {
    case Type::kGestureScrollEnd:
    case Type::kGestureFlingStart:
      QueueCapsuleSettle();
      break;
    default: break;
  }
}
void Window::OnInputEvent(const content::RenderWidgetHost&,
    const blink::WebInputEvent& event, InputEventSource) {
  if(event.GetType()==blink::WebInputEvent::Type::kMouseWheel && !closing_ && !exiting_ &&
      CanToggleToolbar() && !pending_restart_ && !panel_closing_ && panel_==Panel::kNone && toolbar_->GetVisible() &&
      !address_->HasFocus() && (!keyboard_ || !keyboard_->IsLocalOpen()) &&
      PreferenceEnabled(state_.global,"toolbar_auto_hide") && capsule_.expanded() && !page_at_top_) {
    const auto& wheel=static_cast<const blink::WebMouseWheelEvent&>(event);
    if(std::isfinite(wheel.delta_y) && wheel.delta_y!=0) {
      if(!capsule_.dragging()) {capsule_animation_.Stop();capsule_.Begin();}
      if(capsule_.Move(wheel.delta_y)) {RefreshCapsule();QueueCapsuleSettle();}
    }
  }
  DeferToolbarVisibility(event);
}
void Window::OnInputEventAck(const content::RenderWidgetHost&,
    blink::mojom::InputEventResultSource, blink::mojom::InputEventResultState ack,
    const blink::WebInputEvent& event) {
  if(inertia_ack_pending_ && event.GetType()==blink::WebInputEvent::Type::kGestureScrollUpdate &&
      static_cast<const blink::WebGestureEvent&>(event).data.scroll_update.inertial_phase==
          blink::WebGestureEvent::InertialPhaseState::kMomentum) {
    inertia_ack_pending_=false;
    LOG(WARNING)<<"Pen local: event=browser stage=11 result="<<static_cast<int>(ack)
        <<" generation="<<tab_document_epoch_<<" count="<<inertia_trace_count_;
  }
  DeferToolbarVisibility(event);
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
  TraceGestureRoute(*event);
  if(!CanToggleToolbar())return;
  if (keyboard_ && keyboard_->IsLocalOpen()) return;
  if(closing_ || exiting_ || pending_restart_) return;
  if(dialogs_->GetVisible()||capture_prompt_->GetVisible()||audio_notice_->GetVisible())return;
  if(!toolbar_->GetVisible() || panel_closing_ || panel_!=Panel::kNone || address_->HasFocus() ||
      !PreferenceEnabled(state_.global,"toolbar_auto_hide")) return;
  if(event->type()==ui::EventType::kGestureScrollBegin) {
    const bool web=CaptureWebPoint(event->root_location());
    if(!web)return;
    CancelToolbarVisibility();capsule_web_gesture_=web;capsule_top_pull_=0;
    if(web)capsule_.Begin();
  }
  if(event->type()==ui::EventType::kGestureScrollUpdate && capsule_web_gesture_) {
    if(page_at_top_ && !capsule_.expanded()) {
      capsule_top_pull_=std::max(0.,capsule_top_pull_+event->details().scroll_y());
      if(capsule_top_pull_>=48) {capsule_web_gesture_=false;AnimateCapsule(true);}
    } else if(!page_at_top_ && capsule_.Move(event->details().scroll_y())) RefreshCapsule();
  }
  if(event->type()==ui::EventType::kGestureScrollEnd || event->type()==ui::EventType::kScrollFlingStart) {
    capsule_web_gesture_=false;QueueCapsuleSettle();
  }
}
void Window::OnRenderFrameMetadataChangedAfterActivation(base::TimeTicks) {
  if(!capsule_metadata_.IsObserving())return;
  const bool at_top=capsule_metadata_.GetSource()->LastRenderFrameMetadata().is_scroll_offset_at_top;
  const bool reached=at_top && !page_at_top_;page_at_top_=at_top;
  if(reached && CanToggleToolbar() && !closing_ && !exiting_ && !pending_restart_ && panel_==Panel::kNone &&
      toolbar_->GetVisible() && !address_->HasFocus() && (!keyboard_ || !keyboard_->IsLocalOpen()) &&
      PreferenceEnabled(state_.global,"toolbar_auto_hide")) AnimateCapsule(true);
}
}  // namespace pen
