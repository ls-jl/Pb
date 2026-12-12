// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_browser/pen_window.h"

#include "pen_browser/pen_internal_page.h"
#include "pen_browser/pen_chrome_controls.h"
#include "pen_browser/pen_preferences.h"
#include "base/strings/utf_string_conversions.h"
#include "content/public/browser/navigation_controller.h"
#include "content/public/browser/web_contents.h"
#include "extensions/browser/extension_registry.h"
#include "ui/views/controls/webview/webview.h"

namespace pen {
namespace {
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
}  // namespace
GURL Window::InternalRoute(Panel panel,std::string_view choice,std::string_view extension) {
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
  internal_history_.Clear();
  Load(GURL(UserUrl(value,state_.profile.settings)));
}
void Window::SaveInternalEntry(Panel panel,bool returning) {
  if (returning) return;
  internal_history_.Push({panel,panel==Panel::kChoice?choice_key_:std::string(),
      (panel==Panel::kManageExtension || panel==Panel::kStoreDetail)?selected_extension_:std::string(),
      panel==Panel::kChoice && choice_global_});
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
  if (InternalPageVisible() || (forward && internal_history_.CanForward()))
    return !forward || internal_history_.CanForward();
  return forward?contents_->GetController().CanGoForward():contents_->GetController().CanGoBack();
}
void Window::NavigateChrome(bool forward) {
  if (closing_ || exiting_ || pending_restart_ || !CanNavigateChrome(forward)) return;
  if (InternalPageVisible() && !DisplaysScrollablePage()) {
    DismissPanel();return;
  }
  if (InternalPageVisible() || (forward && internal_history_.CanForward() && panel_==Panel::kNone)) {
    internal_history_.Step(forward);
    if (!internal_history_.current()) { ClosePanel();return; }
    const auto entry=*internal_history_.current();
    choice_key_=entry.choice;choice_global_=entry.global;selected_extension_=entry.extension;
    auto* registry=::extensions::ExtensionRegistry::Get(context_.get());
    const bool missing_extension=entry.panel==Panel::kManageExtension &&
        (!registry || !registry->GetInstalledExtension(entry.extension));
    ShowPanel(missing_extension?Panel::kInternalError:entry.panel,true);
    return;
  }
  ClosePanel();
  internal_history_.Clear();
  if (forward) contents_->GetController().GoForward(); else contents_->GetController().GoBack();
}
}  // namespace pen
