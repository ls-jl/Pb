// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// Window::InternalRoute, Window::BuildLicenseRows, Window::SaveInternalEntry
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_window.h"

#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

#include <algorithm>
#include <cerrno>
#include <set>
#include <utility>

#include "pen_browser/pen_internal_page.h"
#include "pen_browser/pen_chrome_controls.h"
#include "pen_browser/pen_preferences.h"
#include "base/base_paths.h"
#include "base/containers/span.h"
#include "base/files/file_path.h"
#include "base/files/scoped_file.h"
#include "base/functional/bind.h"
#include "base/json/json_reader.h"
#include "base/path_service.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/string_util.h"
#include "base/strings/utf_string_conversions.h"
#include "base/task/thread_pool.h"
#include "base/values.h"
#include "content/public/browser/navigation_controller.h"
#include "content/public/browser/web_contents.h"
#include "crypto/hash.h"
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
    {Panel::kLicenses,"licenses/"},
    {Panel::kLicenseProject,"licenses/project/"},
    {Panel::kLicenseAlternative,"licenses/alternative/"},
    {Panel::kLicenseThirdParty,"licenses/third-party/"},
    {Panel::kLicenseVendor,"licenses/vendor/"},
    {Panel::kLicenseSource,"licenses/source/"},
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
  // Only a native index action can open a notice. Its separate document lets
  // Chromium restore the list's scroll position without a path or query input.
  if (panel==Panel::kLicenseNotice) return InternalUrl("licenses/notice/");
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
namespace licenses {
struct Notice {
  Panel section;
  std::string id, name, version, digest;
};

namespace {
constexpr size_t kIndexLimit = 2 * 1024 * 1024;
constexpr size_t kTextLimit = 8 * 1024 * 1024;
constexpr size_t kPageBytes = 3072;
constexpr size_t kPageRows = 12;

bool IsDigest(std::string_view value) {
  return value.size() == 64 && value.find_first_not_of("0123456789abcdef") == value.npos;
}

// The only optional input is the verified form of a digest from the catalog.
// Open each package component relative to its parent, never following links.
std::optional<std::string> ReadFile(std::string_view digest = {}) {
  base::FilePath executable;
  if ((!digest.empty() && !IsDigest(digest)) ||
      !base::PathService::Get(base::DIR_EXE, &executable) || !executable.IsAbsolute())
    return {};
  constexpr int flags = O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW;
  const auto root = executable.DirName().AppendASCII("pb-legal");
  base::ScopedFD directory(open(root.value().c_str(), flags));
  if (!directory.is_valid()) return {};
  if (!digest.empty()) {
    directory.reset(openat(directory.get(), "texts", flags));
    if (!directory.is_valid()) return {};
  }
  const auto name = digest.empty() ? "index.json" : std::string(digest) + ".txt";
  base::ScopedFD file(openat(directory.get(), name.c_str(),
                            O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK));
  struct stat info{};
  const size_t limit = digest.empty() ? kIndexLimit : kTextLimit;
  if (!file.is_valid() || fstat(file.get(), &info) || !S_ISREG(info.st_mode) ||
      info.st_size <= 0 || static_cast<uint64_t>(info.st_size) > limit) return {};
  std::string data(static_cast<size_t>(info.st_size), '\0');
  auto remaining = base::span(data);
  while (!remaining.empty()) {
    const ssize_t n = read(file.get(), remaining.data(), remaining.size());
    if (n < 0 && errno == EINTR) continue;
    if (n <= 0) return {};
    remaining = remaining.subspan(static_cast<size_t>(n));
  }
  char extra;
  if (read(file.get(), &extra, 1) != 0 || data.find('\0') != data.npos ||
      !base::IsStringUTF8(data) ||
      (!digest.empty() && base::HexEncodeLower(crypto::hash::Sha256(data)) != digest))
    return {};
  return data;
}

std::optional<std::vector<Notice>> ReadIndex() {
  auto data = ReadFile();
  if (!data) return {};
  auto root = base::JSONReader::Read(*data, base::JSON_PARSE_RFC, 6);
  if (!root || !root->is_dict() || root->GetDict().FindInt("schema") != 1) return {};
  const auto* items = root->GetDict().FindList("entries");
  if (!items || items->size() > 2000) return {};
  std::set<std::string_view> ids;
  std::vector<Notice> entries;
  for (const auto& item : *items) {
    if (!item.is_dict()) return {};
    const auto& fields = item.GetDict();
    const auto* id = fields.FindString("id");
    const auto* section = fields.FindString("section");
    const auto* name = fields.FindString("name");
    const auto* version = fields.FindString("version");
    const auto* digest = fields.FindString("sha256");
    if (!id || id->empty() || id->size() > 128 || id->front() == '-' || id->back() == '-' ||
        id->find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789-") != id->npos ||
        !ids.insert(*id).second || !section || !name || name->empty() || name->size() > 1024 ||
        name->find('\0') != name->npos || !version || version->size() > 256 ||
        version->find('\0') != version->npos || !digest || !IsDigest(*digest)) return {};
    const auto* group = std::ranges::find(kLicenseSections, *section, &LicenseSection::slug);
    if (group == std::end(kLicenseSections)) return {};
    entries.push_back({group->panel, *id, *name, *version, *digest});
  }
  return entries;
}

// Prefer line breaks. Hard-wrap long lines on UTF-8 boundaries without
// dropping whitespace or splitting CRLF, including in minified notices.
size_t Boundary(std::string_view text, size_t offset) {
  while (offset < text.size() && (static_cast<unsigned char>(text[offset]) & 0xc0) == 0x80)
    --offset;
  return offset;
}
size_t PageEnd(std::string_view text, size_t begin) {
  if (text.size() - begin <= kPageBytes) return text.size();
  const auto line = text.substr(begin, kPageBytes).rfind('\n');
  if (line != text.npos && line >= kPageBytes / 2) return begin + line + 1;
  size_t end = Boundary(text, begin + kPageBytes);
  if (text[end - 1] == '\r' && text[end] == '\n') --end;
  return end;
}
}  // namespace

struct Page {
  size_t count = 0;
  std::vector<Notice> entries;
  std::string body;
  struct Match { size_t page; std::string excerpt; };
  std::vector<Match> matches;
};

struct View {
  std::optional<Notice> notice;
  std::string query;
  size_t page = 0;
  uint64_t pending_epoch = 0;
  bool failed = false;
  std::optional<Page> result;
};

// Only touched on the file sequence. Cache one verified document, never a
// corpus. History gets one small display page per entry, not this cache.
class Reader {
 public:
  std::optional<Page> Read(Panel panel, const std::string& digest,
                           const std::string& query, size_t page) {
    const auto needle = base::ToLowerASCII(query);
    if (panel == Panel::kLicenseNotice) {
      if (!IsDigest(digest)) return {};
      if (digest != digest_) {
        text_.clear();
        digest_.clear();
        auto data = ReadFile(digest);
        if (!data) return {};
        text_ = std::move(*data);
        digest_ = digest;
      }
      return TextPage(needle, page);
    }
    if (!index_) index_ = ReadIndex();
    if (!index_) return {};
    Page result;
    size_t total = 0;
    for (const auto& entry : *index_) {
      if (panel != Panel::kLicenses && entry.section != panel) continue;
      if (!needle.empty() && entry.id.find(needle) == entry.id.npos &&
          base::ToLowerASCII(entry.name).find(needle) == needle.npos &&
          base::ToLowerASCII(entry.version).find(needle) == needle.npos) continue;
      if (total++ / kPageRows == page) result.entries.push_back(entry);
    }
    result.count = (total + kPageRows - 1) / kPageRows;
    return result;
  }

 private:
  Page TextPage(std::string_view needle, size_t page) const {
    Page result;
    const std::string_view text(text_);
    size_t number = 0, hits = 0;
    for (size_t begin = 0; begin < text.size(); ++number) {
      const size_t end = PageEnd(text, begin);
      if (needle.empty()) {
        if (number == page) result.body = text.substr(begin, end - begin);
      } else {
        // One excerpt per matching page. Look ahead for cross-page matches;
        // ASCII folding preserves byte offsets in the original UTF-8.
        const auto part = text.substr(begin, end - begin + needle.size() - 1);
        const auto hit = base::ToLowerASCII(part).find(needle);
        if (hit < end - begin && hits++ / kPageRows == page) {
          const size_t offset = begin + hit;
          const size_t first = Boundary(text, offset - std::min<size_t>(offset, 64));
          const size_t last = Boundary(text, std::min(text.size(), offset + needle.size() + 96));
          result.matches.push_back({number, std::string(text.substr(first, last - first))});
        }
      }
      begin = end;
    }
    result.count = needle.empty() ? number : (hits + kPageRows - 1) / kPageRows;
    return result;
  }

  std::optional<std::vector<Notice>> index_;
  std::string digest_, text_;
};
}  // namespace licenses

void Window::SetLicensePage(std::string query, size_t page) {
  const auto* entry = internal_history_.current();
  if (!entry || entry->panel != panel_ || !entry->license ||
      closing_ || exiting_ || pending_restart_) return;
  auto& view = *entry->license;
  view.query = std::move(query);
  view.page = page;
  view.result.reset();
  view.failed = false;
  RebuildPanel();
}

std::vector<InternalPageRow> Window::BuildLicenseRows() {
  const auto* entry = internal_history_.current();
  if (!entry || entry->panel != panel_ || !entry->license) return {};
  auto& view = *entry->license;
  const auto weak = weak_factory_.GetWeakPtr();
  const bool home = panel_ == Panel::kLicenses;
  const bool reading = view.notice.has_value();
  std::vector<InternalPageRow> rows;
  auto add = [&](std::string id, const char* kind, std::u16string label,
                 base::RepeatingClosure action = {}) -> InternalPageRow& {
    rows.push_back({std::move(label), std::move(action)});
    auto& row = rows.back();
    row.id = std::move(id);
    row.kind = kind;
    return row;
  };
  auto contact = [&] {
    add("contact", "action", Text("license_contact")).detail = u"https://github.com/ls-jl";
  };
  auto turn = [&](std::string query, size_t page) {
    return base::BindRepeating(&Window::SetLicensePage, weak, std::move(query), page);
  };
  const char* search = reading ? "license_find" : "license_search";
  auto search_bar = [&] {
    auto& row = add("search", "search", view.query.empty() ? Text(search) : base::UTF8ToUTF16(view.query),
                    base::BindRepeating(&Window::BeginEdit, weak, std::string(search), view.query, false));
    row.checked = !view.query.empty();
    row.action_key = view.query;
    if (row.checked) add("clear", "action", Text("license_clear"), turn({}, 0));
  };
  if (home && view.query.empty()) {
    search_bar();
    for (const auto& section : kLicenseSections) {
      const auto url = InternalRoute(section.panel);
      auto& row = add(section.label, "link", Text(section.label),
          base::BindRepeating([](base::WeakPtr<Window> window, GURL target) {
            if (window) window->OpenInternalAddress(target);
          }, weak, url));
      row.destination = url;
    }
    add("gap", "section", {});
    contact();
    return rows;
  }
  if (!view.result && !view.failed && view.pending_epoch != panel_epoch_) {
    if (!license_io_) {
      license_io_ = base::ThreadPool::CreateSequencedTaskRunner(
          {base::MayBlock(), base::TaskPriority::USER_VISIBLE});
    }
    if (!license_reader_) license_reader_ = std::make_shared<licenses::Reader>();
    view.pending_epoch = panel_epoch_;
    const bool posted = license_io_->PostTaskAndReplyWithResult(FROM_HERE,
        base::BindOnce(&licenses::Reader::Read, license_reader_, panel_,
                       reading ? view.notice->digest : std::string(), view.query, view.page),
        base::BindOnce([](base::WeakPtr<Window> window, uint64_t epoch, uint64_t key,
                          std::optional<licenses::Page> result) {
          if (!window || !window->AcceptPanelReply(epoch)) return;
          const auto* current = window->internal_history_.current();
          if (!current || current->key != key || !current->license) return;
          auto& state = *current->license;
          state.pending_epoch = 0;
          state.failed = !result;
          state.result = std::move(result);
          window->RebuildPanel();
        }, weak, panel_epoch_, entry->key));
    if (!posted) {
      view.pending_epoch = 0;
      view.failed = true;
    }
  }
  if (!view.result && !view.failed) {
    add("loading", "loading", Text("loading"));
    return rows;
  }
  if (reading) {
    auto& title = add("title", "section", base::UTF8ToUTF16(view.notice->name));
    title.value = u"license";
    if (!view.notice->version.empty())
      add("version", "note", Text("version") + u" " + base::UTF8ToUTF16(view.notice->version));
  }
  if (view.failed) {
    add("error", "alert", Text(reading ? "license_text_error" : "license_index_error"));
    add("retry", "action", Text("retry"), turn(view.query, view.page));
    if (!view.query.empty()) add("clear", "action", Text("license_clear"), turn({}, 0));
  } else {
    search_bar();
    const auto& result = *view.result;
    auto pager = [&](std::string prefix) {
      if (result.count <= 1) return;
      auto button = [&](const char* id, size_t target, bool enabled) {
        auto& row = add(prefix + id, "pager", Text(id), turn(view.query, target));
        row.enabled = enabled;
        row.value = u"license";
        row.action_key = base::NumberToString(target);
      };
      button("previous", view.page ? view.page - 1 : 0, view.page > 0);
      add(prefix + "position", "pager", base::NumberToString16(view.page + 1) + u" / " +
          base::NumberToString16(result.count)).value = u"license";
      button("next", view.page + 1, view.page + 1 < result.count);
    };
    pager("top-");
    if (!result.count)
      add("empty", "note", Text(view.query.empty() ? "empty" : "license_matches"));
    for (const auto& item : result.entries) {
      auto& row = add("notice:" + item.id, "link", base::UTF8ToUTF16(item.name),
          base::BindRepeating([](base::WeakPtr<Window> window, licenses::Notice notice) {
            if (!window || window->closing_ || window->exiting_ || window->pending_restart_) return;
            auto detail = std::make_shared<licenses::View>();
            detail->notice = std::move(notice);
            window->internal_history_.Push({Panel::kLicenseNotice, {}, {}, false, 0, std::move(detail)});
            window->ShowPanel(Panel::kLicenseNotice, true);
          }, weak, item));
      row.action_key = item.digest;
      if (home) row.detail = Text(LicenseSectionFor(item.section)->label);
      if (!item.version.empty()) {
        if (!row.detail.empty()) row.detail += u" / ";
        row.detail += base::UTF8ToUTF16(item.version);
      }
    }
    for (const auto& match : result.matches) {
      auto& row = add("hit:" + base::NumberToString(match.page), "link",
                      Text("license_page") + u" " + base::NumberToString16(match.page + 1),
                      turn({}, match.page));
      row.detail = base::UTF8ToUTF16(match.excerpt);
    }
    if (!result.body.empty())
      add("body", "note", base::UTF8ToUTF16(result.body)).value = u"license";
    pager("bottom-");
  }
  if (panel_ == Panel::kLicenseAlternative || panel_ == Panel::kLicenseSource) contact();
  return rows;
}

void Window::SaveInternalEntry(Panel panel,bool returning) {
  const bool license = panel==Panel::kLicenses || LicenseSectionFor(panel);
  if (!license && panel!=Panel::kLicenseNotice) license_reader_.reset();
  if (returning) return;
  internal_history_.Push({panel,panel==Panel::kChoice?choice_key_:std::string(),
      (panel==Panel::kManageExtension || panel==Panel::kStoreDetail)?selected_extension_:std::string(),
      panel==Panel::kChoice && choice_global_,0,license?std::make_shared<licenses::View>():nullptr});
}
void Window::ClearInternalPage() {
  license_reader_.reset();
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
