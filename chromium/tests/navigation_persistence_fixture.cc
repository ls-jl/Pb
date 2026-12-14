// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Actual Window navigation/persistence and visit mailbox methods. Content,
// Views, timers, task scheduling and database calls are explicit fake boundaries.
#include "pen_internal_history.h"
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <deque>
#include <functional>
#include <memory>
#include <mutex>
#include <optional>
#include <sstream>
#include <string>
#include <utility>
#include <vector>
#define FROM_HERE 0
static std::ostringstream logs;
#define LOG(level) logs
namespace base {
struct TimeTicks {static TimeTicks Now(){return {};}};
std::u16string UTF8ToUTF16(const std::string& value) { return {value.begin(), value.end()}; }
std::string UTF16ToUTF8(const std::u16string& value) { return {value.begin(), value.end()}; }
int Milliseconds(int value) { return value; }
template<class T> struct WeakPtr {
  T* owner;
  std::weak_ptr<int> life;
  explicit operator bool() const { return !life.expired(); }
  T* operator->() const { assert(*this); return owner; }
};
template<class T> struct WeakFactory {
  T* owner;
  std::shared_ptr<int> life = std::make_shared<int>(0);
  WeakPtr<T> GetWeakPtr() { return {owner, life}; }
};
template<class F, class... Args> auto BindOnce(F fn, Args... args) {
  return [fn = std::move(fn), ...args = std::move(args)](auto... rest) mutable {
    return std::invoke(fn, args..., rest...);
  };
}
struct Timer {
  bool running = false;
  unsigned starts = 0;
  std::function<void()> callback;
  bool IsRunning() const { return running; }
  void Stop() { running = false; callback = {}; }
  template<class F> void Start(int, int delay, F fn) {
    assert(delay == 300); ++starts; running = true; callback = std::move(fn);
  }
  void Fire() { assert(running); running = false; auto fn = std::move(callback); fn(); }
};
}
struct Url {
  std::string value;
  const std::string& spec() const { return value; }
  bool SchemeIsHTTPOrHTTPS() const { return value.starts_with("https://"); }
};
namespace content {
struct NavigationEntry {
  Url url;
  bool initial = false;
  const Url& GetURL() const { return url; }
  bool IsInitialEntry() const { return initial; }
};
struct NavigationHandle {
  Url url;
  bool primary = true, committed = true, same = true, replace = false, history = false;
  bool update = true, error = false;
  bool HasCommitted() const { return committed; }
  bool IsInPrimaryMainFrame() const { return primary; }
  bool IsSameDocument() const { return same; }
  bool DidReplaceEntry() const { return replace; }
  bool IsHistory() const { return history; }
  bool ShouldUpdateHistory() const { return update; }
  bool IsErrorPage() const { return error; }
  const Url& GetURL() const { return url; }
};
}
struct Controller {
  std::vector<content::NavigationEntry> entries{{{"https://site.test/root"}}};
  int current = 0;
  int GetLastCommittedEntryIndex() const { return current; }
  int GetEntryCount() const { return static_cast<int>(entries.size()); }
  content::NavigationEntry* GetEntryAtIndex(int index) { return &entries.at(index); }
  bool CanGoBack() const { return current > 0; }
  bool CanGoForward() const { return current + 1 < GetEntryCount(); }
};
struct Contents {
  Controller controller;
  std::u16string title = u"Root";
  Controller& GetController() { return controller; }
  const std::u16string& GetTitle() const { return title; }
};
struct Field {
  std::u16string text;
  unsigned writes = 0;
  bool focused = false;
  bool HasFocus() const { return focused; }
  const std::u16string& GetText() const { return text; }
  void SetText(std::u16string value) { text = std::move(value); ++writes; }
};
struct Keyboard {
  bool editing = false;
  bool IsAddressEditing() const { return editing; }
};
struct Departure { void Cancel() {} };
struct Portal {unsigned checks=0;void Check(){++checks;}};
struct Tasks {
  std::deque<std::function<void()>> jobs, replies;
  template<class F> void PostTask(int, F fn) { jobs.emplace_back(std::move(fn)); }
  template<class F, class R> void PostTaskAndReplyWithResult(int, F fn, R reply) {
    jobs.emplace_back([this, fn = std::move(fn), reply = std::move(reply)]() mutable {
      bool result = fn();
      replies.emplace_back([reply = std::move(reply), result]() mutable { reply(result); });
    });
  }
  void RunJobs() { while (!jobs.empty()) { auto fn = std::move(jobs.front()); jobs.pop_front(); fn(); } }
  void RunReplies() { while (!replies.empty()) { auto fn = std::move(replies.front()); replies.pop_front(); fn(); } }
  void Drain() { RunJobs(); RunReplies(); }
};
namespace pen {
bool RestorableNavigation(const Url& url) {
  return url.SchemeIsHTTPOrHTTPS() || url.value == "about:blank";
}
struct StoredTab {
  int64_t id;
  std::string url, title;
  bool active;
  std::vector<std::string> back, forward;
};
struct Snapshot {
  struct { int64_t id = 1; } profile;
  std::vector<StoredTab> tabs{{9, "https://site.test/root", "Root", true, {}, {}},
                            {27, "https://other.test/", "Other", false, {}, {}}};
  int64_t next_tab_id = 28;
};
struct BrowserStore {
  struct Visit { int64_t profile, id; std::string url, title; };
  std::vector<Visit> visits;
  Snapshot saved;
  uint64_t epoch = 0;
  unsigned saves = 0, updates = 0;
  int64_t next_visit = 1;
  bool fail_save = false;
  bool SaveSession(int64_t profile, const std::vector<StoredTab>& tabs, int64_t next, uint64_t close) {
    ++saves;
    if (fail_save) return false;
    saved.profile.id = profile; saved.tabs = tabs; saved.next_tab_id = next; epoch = close;
    return true;
  }
  int64_t RecordVisit(int64_t profile, const std::string& url, const std::string& title) {
    visits.push_back({profile, next_visit++, url, title});
    if (visits.size() > 1000) visits.erase(visits.begin());
    return visits.back().id;
  }
  bool UpdateVisit(int64_t profile, int64_t id, const std::string& url, const std::string& title) {
    ++updates;
    for (auto& visit : visits) if (visit.profile == profile && visit.id == id) {
      visit.url = url; visit.title = title;
    }
    return true;
  }
  std::string error() const { return "injected save failure"; }
};
ACTUAL_VISIT_CLASS
ACTUAL_VISIT_QUEUE
ACTUAL_VISIT_WRITE
struct Window {
  Portal portal;Portal* portal_=&portal;
  bool closing_ = false, exiting_ = false, restoration_valid_ = true, recovery_needed_ = false;
  bool tabs_open_ = false, session_save_in_flight_ = false, session_save_pending_ = false;
  bool tabs_refresh_pending_ = false;
  uint64_t navigation_epoch_ = 0, tab_document_epoch_ = 0, close_epoch_ = 0;
  size_t active_tab_ = 0;
  Snapshot state_;
  Contents contents;
  Contents* contents_ = &contents;
  Field field;
  Field* address_ = &field;
  Keyboard* keyboard_ = nullptr;
  Departure tab_departure_;
  std::shared_ptr<Tasks> io_ = std::make_shared<Tasks>();
  std::shared_ptr<BrowserStore> store_ = std::make_shared<BrowserStore>();
  std::shared_ptr<NavigationVisit> visit_;
  std::optional<std::pair<bool, bool>> navigation_buttons_;
  std::optional<int> sent_scroll_tail_;
  InternalHistory internal_history_;
  base::Timer save_timer_;
  base::TimeTicks page_document_started_;
  base::WeakFactory<Window> weak_factory_{this};
  unsigned toolbar = 0, permissions = 0, extensions = 0, document_work = 0, rebuilt = 0, refreshed_rows = 0;
  void CancelToolbarVisibility() { ++document_work; }
  bool InternalPageVisible() const { return false; }
  void ResetPageTools() {}
  void RefreshToolbarInputWidgets() {}
  void InstallRecoveryView() { ++document_work; }
  void ApplyPageZoom() { ++document_work; }
  void PublishGesturePolicy() { ++document_work; }
  void UpdateToolbar() { ++toolbar; }
  void UpdatePermissionStatus() { ++permissions; }
  void NotifyExtensionTabsChanged() { ++extensions; }
  void RebuildTabs() { ++rebuilt; }
  void UpdateVisibleTabRows() { ++refreshed_rows; }
  void DidFinishNavigation(content::NavigationHandle*);
  void CaptureTab();
  void Persist(const char*);
  void SchedulePersist();
  void QueueVisit(bool);
  void TitleWasSet(content::NavigationEntry*);
  void Commit(bool replace = false, bool update = true, bool history = false, bool same = true) {
    content::NavigationHandle nav;
    nav.url = contents.controller.entries.at(contents.controller.current).url;
    nav.replace = replace; nav.update = update; nav.history = history; nav.same = same;
    DidFinishNavigation(&nav);
  }
  void Push(const std::string& url, bool update = true) {
    auto& c = contents.controller;
    c.entries.resize(c.current + 1);
    c.entries.push_back({{url}}); ++c.current; Commit(false, update);
  }
  void Replace(const std::string& url) {
    contents.controller.entries.at(contents.controller.current).url.value = url;
    Commit(true, false);
  }
};
ACTUAL_NAVIGATION
ACTUAL_CAPTURE
ACTUAL_PERSIST
ACTUAL_SCHEDULE
ACTUAL_QUEUE_VISIT
ACTUAL_TITLE
}
int main() {
  using pen::Window;
  for (bool focused : {false, true}) for (int keyboard = 0; keyboard < 3; ++keyboard) {
    Window w;
    Keyboard editor{keyboard == 2};
    w.keyboard_ = keyboard ? &editor : nullptr;
    w.field.focused = focused;
    w.field.text = u"new address draft";
    w.Push("https://site.test/late-commit");
    const bool preserved = focused || editor.editing;
    assert(w.field.text == (preserved ? u"new address draft" : u"https://site.test/late-commit"));
    assert(w.field.writes == unsigned(!preserved));
    w.save_timer_.Fire(); w.io_->Drain();
    assert(w.store_->saved.tabs[0].url == "https://site.test/late-commit");
    w.field.focused = false; editor.editing = false;
    w.Commit();
    assert(w.field.text == u"https://site.test/late-commit" && w.field.writes == 1);
  }
  {
    Window w;
    auto& controller = w.contents.controller;
    controller.entries = {{{""}, true}};
    w.Persist("empty_initial_document");
    w.io_->Drain();
    assert(w.store_->saved.tabs.front().url == "https://site.test/root");
    assert(w.store_->saved.tabs.size() == 2);
    controller.entries = {{{""}, true}, {{"javascript:bad"}}, {{"https://site.test/player"}}};
    controller.current = 2;
    w.CaptureTab();
    assert(w.state_.tabs.front().url == "https://site.test/player");
    assert(w.state_.tabs.front().back.empty());
  }
  {
    Window w; w.tabs_open_ = true;
    w.contents.title = u"First title"; w.TitleWasSet(nullptr);
    w.contents.title = u"Latest title"; w.TitleWasSet(nullptr);
    assert(w.refreshed_rows == 0 && w.save_timer_.starts == 1);
    w.save_timer_.Fire(); w.io_->Drain();
    assert(w.refreshed_rows == 1 && w.rebuilt == 0);
  }
  {
    Window w; w.tabs_open_ = true; w.Commit(false, true, false, false);
    for (int i = 0; i < 1000; ++i) w.Commit(true, false);
    assert(w.io_->jobs.size() == 1 && w.store_->saves == 0);
    assert(w.save_timer_.starts == 1 && w.toolbar == 1 && w.extensions == 1);
    assert(w.permissions == 1 && w.document_work == 4 && w.field.writes == 1);
    w.save_timer_.Fire(); w.io_->Drain();
    assert(w.store_->saves == 1 && w.store_->visits.size() == 1);
    assert(w.rebuilt == 0);
    assert(!w.save_timer_.IsRunning() && !w.session_save_pending_);
  }
  {
    Window w; w.Commit(false, true, false, false);
    for (int i = 0; i < 1000; ++i) w.Replace("https://site.test/replaced/" + std::to_string(i));
    assert(w.io_->jobs.size() == 1); // Pending insertion receives latest replacement.
    w.io_->RunJobs();
    assert(w.store_->visits.size() == 1 && w.store_->visits[0].url.ends_with("/999"));
    w.Replace("https://site.test/after-insert");
    w.contents.title = u"Updated"; w.TitleWasSet(nullptr); w.TitleWasSet(nullptr);
    assert(w.io_->jobs.size() == 1); // URL and title share one queued update.
    w.io_->RunJobs(); assert(w.store_->visits.size() == 1 && w.store_->updates == 1);
    assert(w.store_->visits[0].title == "Updated");
    w.store_->visits.clear(); w.Replace("https://site.test/after-clear"); w.io_->RunJobs();
    assert(w.store_->visits.empty()); // No resurrection after clear/pruning.
  }
  {
    Window w; w.Commit(false, true, false, false);
    for (int i = 0; i < 1000; ++i) w.Push("https://site.test/push/" + std::to_string(i));
    assert(w.io_->jobs.size() == 1001); // True history visits are deliberately retained.
    w.save_timer_.Fire(); w.io_->Drain();
    assert(w.store_->saves == 1 && w.store_->visits.size() == 1000);
    assert(w.store_->saved.tabs[0].back.size() == 256);
    assert(w.store_->saved.tabs[1].id == 27 && w.store_->saved.next_tab_id == 28);
    w.contents.controller.current -= 2; w.Commit(false, true, true);
    w.save_timer_.Fire(); w.io_->Drain();
    assert(w.store_->saved.tabs[0].forward.size() == 2);
    assert(w.store_->saved.tabs[0].forward.back().ends_with("/998"));
    w.contents.controller.current += 1; w.Commit(false, true, true);
    w.Replace("https://site.test/replaced-after-traversal");
    w.Push("https://site.test/branch"); w.save_timer_.Fire(); w.io_->Drain();
    assert(w.store_->saved.tabs[0].forward.empty());
    assert(w.store_->visits.back().url == "https://site.test/branch");
  }
  {
    Window w; w.Commit(); w.save_timer_.Fire();
    w.io_->RunJobs(); // Hold the save reply while new mutations arrive.
    for (int i = 0; i < 1000; ++i) w.Push("https://site.test/root", false);
    assert(w.io_->jobs.empty() && w.save_timer_.starts == 1);
    w.Persist("tab_closed");
    assert(w.io_->jobs.empty()); // No full snapshot copy before the reply.
    w.io_->RunReplies(); assert(w.save_timer_.IsRunning());
    w.save_timer_.Fire(); w.io_->Drain();
    assert(w.store_->saves == 2 && w.store_->saved.tabs[0].back.size() == 256);
    assert(w.store_->visits.size() == 1); // Chromium suppressed browser history, not session history.
  }
  {
    Window w; w.store_->fail_save = true; w.Commit(); w.save_timer_.Fire(); w.io_->Drain();
    assert(w.session_save_pending_ && !w.save_timer_.IsRunning() && w.io_->jobs.empty());
    w.Replace("https://site.test/retry-on-mutation");
    assert(w.save_timer_.IsRunning()); w.store_->fail_save = false;
    w.save_timer_.Fire(); w.io_->Drain(); assert(w.store_->saves == 2);
  }
  {
    Window w; w.Commit();
    // Match CreateContents' history-owner reset when selecting a logical tab.
    // Previously queued visits retain ownership; they cannot publish an ID
    // through a stale Window reply or acquire the new tab's title.
    w.visit_.reset(); w.navigation_buttons_.reset(); w.active_tab_ = 1;
    w.contents.controller.entries = {{{"https://other.test/"}}};
    w.contents.title = u"Other tab"; w.Commit(false, true, false, false);
    w.io_->Drain();
    assert(w.store_->visits.size() == 2);
    assert(w.store_->visits[0].url == "https://site.test/root" && w.store_->visits[0].title == "Root");
    assert(w.store_->visits[1].url == "https://other.test/" && w.store_->visits[1].title == "Other tab");
  }
  {
    auto w = std::make_unique<Window>(); w->Commit(); w->save_timer_.Fire();
    w->Push("https://site.test/final");
    w->state_.tabs.erase(w->state_.tabs.begin() + 1); ++w->close_epoch_;
    auto io = w->io_; auto store = w->store_;
    // Model the existing Exit barrier: stop timer, capture latest state, mark
    // closing and post final snapshot after queued writes. No Window reply may rearm.
    w->exiting_ = true; w->save_timer_.Stop(); w->CaptureTab(); w->closing_ = true;
    io->PostTask(0, [store, state = w->state_, epoch = w->close_epoch_]() {
      store->SaveSession(state.profile.id, state.tabs, state.next_tab_id, epoch);
    });
    io->Drain(); assert(!w->save_timer_.IsRunning()); w.reset();
    assert(store->saved.tabs.size() == 1 && store->epoch == 1 && store->saved.next_tab_id == 28);
    assert(store->saved.tabs[0].url == "https://site.test/final");
    assert(store->visits.size() == 2);
  }
  {
    auto w = std::make_unique<Window>(); w->Commit(); w->save_timer_.Fire();
    w->Replace("https://site.test/destruction"); w->exiting_ = true; w->Persist("window_destroyed");
    auto io = w->io_; auto store = w->store_; w.reset(); io->Drain();
    assert(store->saves == 2 && store->saved.tabs[0].url.ends_with("/destruction"));
    assert(store->visits.size() == 1 && store->visits[0].url.ends_with("/destruction"));
  }
  for (int mode = 0; mode < 3; ++mode) {
    Window w;
    if (mode == 0) w.state_.profile.id = 0;
    content::NavigationHandle nav; nav.url = {"https://site.test/ignored"};
    if (mode == 1) nav.error = true;
    if (mode == 2) nav.update = false;
    w.DidFinishNavigation(&nav); w.save_timer_.Fire(); w.io_->Drain();
    assert(w.store_->visits.empty());
    assert(w.portal.checks==unsigned(mode==1));
  }
}
