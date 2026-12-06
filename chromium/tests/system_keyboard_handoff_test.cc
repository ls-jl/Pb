// Copyright 2026 The Chromium Authors
// SPDX-License-Identifier: Apache-2.0
// Only Chromium/platform boundaries are fake. Controller methods are extracted
// verbatim by test_system_keyboard_handoff.py, not reimplemented in this test.
#include "pen_keyboard_edit.h"
#include "pen_keyboard_queue.h"
#include "pen_keyboard_session.h"
#include "pen_local_keyboard_modes.h"
#include "pen_pinyin_engine.h"
#include "pen_keyboard_performance.h"
#include <cassert>
#include <codecvt>
#include <deque>
#include <functional>
#include <iostream>
#include <locale>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <variant>

#define FROM_HERE 0
struct QuietLog { template<class T> QuietLog& operator<<(const T&) { return *this; } };
#define LOG(level) QuietLog()

namespace base {
template<class T> using WeakPtr = std::shared_ptr<T>;
template<class T> struct WeakPtrFactory { T* pointer; T* GetWeakPtr() { return pointer; } };
template<class> struct RepeatingCallback;
template<class... Args> struct RepeatingCallback<void(Args...)> {
  std::function<void(Args...)> fn;
  explicit operator bool() const { return bool(fn); }
  void Run(Args... args) { fn(std::move(args)...); }
};
using RepeatingClosure = RepeatingCallback<void()>;
template<class Fn, class... Args> auto BindOnce(Fn fn, Args... args) {
  return [=](auto... rest) { return std::invoke(fn, args..., std::move(rest)...); };
}
inline int64_t now = 10000;
struct Duration {
  int64_t ms;
  auto operator<=>(const Duration&) const = default;
};
inline Duration Milliseconds(int64_t ms) { return {ms}; }
inline Duration Seconds(int64_t seconds) { return {seconds * 1000}; }
struct TimeTicks {
  int64_t value = 0;
  static TimeTicks Now() { return {now}; }
  bool is_null() const { return !value; }
  auto operator<=>(const TimeTicks&) const = default;
  TimeTicks operator+(Duration delay) const { return {value + delay.ms}; }
  Duration operator-(TimeTicks other) const { return {value - other.value}; }
};
struct Timer {
  std::function<void()> fn;
  template<class T> void Start(int, Duration, T* owner, void (T::*method)()) {
    fn = [=] { (owner->*method)(); };
  }
  bool IsRunning() const { return bool(fn); }
  void Stop() { fn = {}; }
  void Fire() { assert(fn); auto task = fn; task(); }
};
struct PlatformThread { static void Sleep(Duration) {} };
inline std::u16string UTF8ToUTF16(const std::string& s) {
  return std::wstring_convert<std::codecvt_utf8_utf16<char16_t>, char16_t>().from_bytes(s);
}
inline std::string UTF16ToUTF8(const std::u16string& s) {
  return std::wstring_convert<std::codecvt_utf8_utf16<char16_t>, char16_t>().to_bytes(s);
}
inline bool IsStringUTF8(const std::string& s) {
  try { UTF8ToUTF16(s); return true; } catch (const std::range_error&) { return false; }
}
struct DictValue {
  std::map<std::string, std::variant<std::string, int, bool>> values;
  void Set(std::string key, const char* value) { values[key] = std::string(value); }
  template<class T> void Set(std::string key, T value) { values[key] = value; }
  const std::string* FindString(const char* key) const {
    auto it = values.find(key);
    return it == values.end() ? nullptr : std::get_if<std::string>(&it->second);
  }
  std::optional<int> FindInt(const char* key) const {
    auto it = values.find(key);
    if (it != values.end()) if (auto* v = std::get_if<int>(&it->second)) return *v;
    return {};
  }
};
inline std::map<std::string, DictValue> wire;
inline std::string Encode(const DictValue& value) {
  auto key = "json-" + std::to_string(wire.size()); wire[key] = value; return key;
}
inline constexpr int JSON_PARSE_RFC = 0;
struct JSONReader {
  static std::optional<DictValue> ReadDict(std::string key, int) {
    auto it = wire.find(key); return it == wire.end() ? std::nullopt : std::optional(it->second);
  }
};
struct Uuid {
  static Uuid GenerateRandomV4() { return {}; }
  std::string AsLowercaseString() const {
    static int serial = 0; return "system-" + std::to_string(++serial);
  }
};
struct IO {
  std::deque<std::function<void()>> tasks;
  template<class Task, class Reply> void PostTaskAndReplyWithResult(int, Task task, Reply reply) {
    tasks.push_back([=] { reply(task()); });
  }
  template<class Task> void PostTask(int, Task task) { tasks.push_back(task); }
  void Drain() { while (!tasks.empty()) { auto task = tasks.front(); tasks.pop_front(); task(); } }
};
}  // namespace base

namespace gfx {
struct Range {
  size_t first = 0, last = 0;
  Range() = default;
  explicit Range(size_t caret) : first(caret), last(caret) {}
  Range(size_t start, size_t end) : first(start), last(end) {}
  static Range InvalidRange() { return Range(size_t(-1)); }
  bool IsValid() const { return first != size_t(-1) && last != size_t(-1); }
  size_t start() const { return first; }
  size_t end() const { return last; }
  size_t GetMin() const { return std::min(first, last); }
  size_t GetMax() const { return std::max(first, last); }
  size_t length() const { return GetMax() - GetMin(); }
  bool is_empty() const { return first == last; }
  bool operator==(const Range&) const = default;
};
}  // namespace gfx
namespace ui {
enum { TEXT_INPUT_TYPE_TEXT, TEXT_INPUT_TYPE_URL, TEXT_INPUT_TYPE_EMAIL,
       TEXT_INPUT_TYPE_TEXT_AREA, TEXT_INPUT_TYPE_CONTENT_EDITABLE };
struct TextInputClient {
  enum class InsertTextCursorBehavior { kMoveCursorAfterText };
  std::u16string text = u"seed";
  gfx::Range selection{4}, composition = gfx::Range::InvalidRange();
  int type = TEXT_INPUT_TYPE_TEXT, flags = 0, clears = 0, writes = 0, selects = 0;
  bool delayed_clear = false, selection_supported = true;
  bool selection_readable = true, composition_readable = true;
  std::function<void()> on_clear, on_select, on_insert;
  int GetTextInputType() const { return type; }
  int GetTextInputFlags() const { return flags; }
  bool HasCompositionText() const { return composition.IsValid(); }
  bool GetEditableSelectionRange(gfx::Range* out) const { *out = selection; return selection_readable; }
  bool GetCompositionTextRange(gfx::Range* out) const {
    *out = composition; return composition_readable && HasCompositionText();
  }
  bool GetTextRange(gfx::Range* out) const { *out = {0, text.size()}; return true; }
  void SettleClear() {
    text.erase(composition.GetMin(), composition.length());
    selection = gfx::Range(composition.GetMin()); composition = gfx::Range::InvalidRange();
  }
  void ClearCompositionText() {
    ++clears;
    if (HasCompositionText() && !delayed_clear) SettleClear();
    if (on_clear) on_clear();
  }
  bool SetEditableSelectionRange(gfx::Range range) {
    assert(!HasCompositionText()); ++selects;
    if (!selection_supported) return false;
    selection = range; if (on_select) on_select(); return true;
  }
  void InsertText(const std::u16string& value, InsertTextCursorBehavior) {
    assert(!HasCompositionText()); ++writes;
    text.replace(selection.GetMin(), selection.length(), value);
    selection = gfx::Range(selection.GetMin() + value.size());
    if (on_insert) on_insert();
  }
  void ExtendSelectionAndDelete(int, int) { InsertText(u"", InsertTextCursorBehavior::kMoveCursorAfterText); }
};
}  // namespace ui
namespace pen {
struct BrowserContext {
  std::string language = "zh-CN";
  const std::string& preferences() const { return language; }
};
std::string Preference(const std::string& preferences, const char*) { return preferences; }
}  // namespace pen
namespace content {
struct Constraint { int frame = 1, node_id = 2, max_length = -1; };
struct WebContents {
  Constraint constraint;
  pen::BrowserContext context;
  pen::BrowserContext* GetBrowserContext() { return &context; }
};
inline std::optional<Constraint> GetPenTextInputConstraint(WebContents* contents) { return contents->constraint; }
}  // namespace content
namespace pen {
std::string Json(const base::DictValue& value) { return base::Encode(value); }
bool Numeric(ui::TextInputClient*) { return false; }
class KeyboardMailbox {
 public:
  struct Reply { enum Kind { kNone, kUpdate, kConfirm, kCancel, kError } kind = kNone; std::string payload; };
  bool successful = true;
  std::vector<std::pair<std::string, base::DictValue>> requests, completions;
  bool Open(std::string id, std::string payload) {
    requests.emplace_back(id, base::wire.at(payload)); return successful;
  }
  Reply Poll(std::string) { return {}; }
  template<class Pause> bool CompleteWithRetry(std::string id, std::string payload, Pause) {
    completions.emplace_back(id, base::wire.at(payload)); return true;
  }
};
struct View {
  bool protected_edge_ready = false;
  void SetProtectedEdgeReady(bool value) { protected_edge_ready = value; }
  bool visible = true;
  int cancels = 0;
  void CancelHeldKeys() { ++cancels; }
  void SetVisible(bool value) { visible = value; }
  void ResetTransientUi() {}
};
class NativeKeyboard {
 public:
  void OpenSystem();
  void SuspendLocal();
  bool LocalSnapshotCurrent() const;
  void ResumeLocal();
  void CloseLocal(const char*, const char*);
  void ApplyPhoneInsets(bool visible) { phone_inset_visible=visible; }
  void OnOpened(std::string, bool);
  void Poll();
  void OnReply(std::string, KeyboardMailbox::Reply);
  void ApplyNext();
  void Verify();
  void EndSystem(const char*, const char*, bool);
  void Finish(const char*, const char*);
  void LocalQueryReady(uint64_t, std::string, uint64_t, PinyinEngine::Result);
  uint64_t local_default_revision_=0;
  bool ConsumeLocalDefault(uint64_t) { assert(local_default_revision_==0);return false; }
  bool CurrentTarget() const { return target_ && current; }
  bool ReadText(std::u16string* out) const {
    if (!CurrentTarget() || !readable) return false;
    *out = target_->text; return true;
  }
  void CancelTap() { activation_timer_.Stop(); }
  void RefreshLocal() { ++refreshes; }
  int clipboard_probes = 0;
  void ProbeLocalClipboard(bool force) {
    assert(local_open_ && force);
    ++clipboard_probes;
  }
  void PollLocal() { ++refreshes; }
  void RefreshLocalState(bool) { ++refreshes; }
  bool RefreshLocalPrivacy() { return CurrentTarget(); }
  void QueryLocal() { ++queries; }
  void RunLocalQuery() { ++queries; local_query_busy_ = true; local_query_pending_ = false; }
  void LayoutLocal() {}
  content::WebContents* web_contents() { return &contents; }
  bool current = true, readable = true;
  int frame_ = 1, web_node_id_ = 2, refreshes = 0, queries = 0;
  content::WebContents contents;
  std::string session_ = std::string(32, 'a'), id_ = "local-session", system_id_, editor_kind_ = "editor";
  std::shared_ptr<ui::TextInputClient> target_ = std::make_shared<ui::TextInputClient>();
  std::shared_ptr<KeyboardMailbox> mailbox_ = std::make_shared<KeyboardMailbox>();
  std::shared_ptr<base::IO> io_ = std::make_shared<base::IO>();
  bool address_target_ = false, editor_target_ = false, opening_ = false, poll_inflight_ = false;
  bool rejected_session_logged_ = false, limited_ = false, system_clearing_composition_ = false;
  bool local_open_ = true, local_composing_ = false, local_query_busy_ = false;
  bool clipboard_page_open_=false;
  uint64_t clipboard_page_epoch_=0,clipboard_read_epoch_=0;
  bool key_contact_phone_=false,phone_inset_visible=true;
  bool local_query_pending_ = false, local_text_dirty_ = true, local_candidates_dirty_ = true;
  std::shared_ptr<int> local_state_;
  KeyboardQueue queue_;
  KeyboardTextProjector projector_;
  std::optional<KeyboardQueue::Edit> applying_;
  int applying_maximum_ = -1;
  std::u16string expected_, system_text_, local_text_, local_status_;
  base::TimeTicks expires_, verify_deadline_, verified_since_;
  base::Timer poll_timer_, verify_timer_, local_timer_, local_query_timer_, activation_timer_, local_refresh_timer_;
  base::Timer phone_focus_timer_;
  uint64_t local_query_job_ = 0, local_revision_ = 0;
  std::unique_ptr<KeyboardPerformance> performance_;
  uint64_t query_started_us_=0;
  std::set<int> activation_contacts_;
  std::string local_preedit_, local_fixed_;
  LocalKeyboardModes local_modes_;
  PinyinEngine::Result local_candidates_;
  std::vector<PinyinEngine::Candidate> local_learned_;
  struct LocalHandoff {
    std::u16string text;
    gfx::Range selection, composition = gfx::Range::InvalidRange();
    int input_type = 0, input_flags = 0;
  };
  std::optional<LocalHandoff> local_handoff_;
  View view;
  View* local_view_ = &view;
  base::RepeatingClosure local_changed_;
  base::RepeatingCallback<void(std::u16string)> address_confirm_, editor_confirm_;
  base::WeakPtrFactory<NativeKeyboard> weak_factory_{this};
};
#include "system-keyboard-methods.inc"
}  // namespace pen

namespace {
using pen::NativeKeyboard;
using Reply = pen::KeyboardMailbox::Reply;
Reply Response(Reply::Kind kind, const std::string& text = "", int sequence = 1,
               const std::string& session = std::string(32, 'a')) {
  base::DictValue value;
  value.Set("session", session); value.Set("text", text); value.Set("sequence", sequence);
  return {kind, base::Encode(value)};
}
void ParkBoth(NativeKeyboard& k, bool active) {
  int layout = 0, page = 0;
  std::string raw = "nihao", fixed = "ni'hao";
  k.local_modes_.Switch(layout, page, raw, fixed, 2);
  raw = "64426"; fixed = "ni";
  k.local_modes_.Switch(layout, page, raw, fixed, 1);
  k.local_modes_.shift = 2;
  if (active) {
    k.local_preedit_ = "zhong"; k.local_fixed_ = "zhong";
    k.local_composing_ = true;
    k.target_->text = u"sezhonged";
    k.target_->composition = {2, 7}; k.target_->selection = gfx::Range(7);
  } else k.target_->selection = {3, 1};
}
void CheckParked(NativeKeyboard& k) {
  int layout = 1, page = 0; std::string raw, fixed;
  k.local_modes_.Switch(layout, page, raw, fixed, 0);
  assert(raw == "nihao" && fixed == "ni'hao");
  k.local_modes_.Switch(layout, page, raw, fixed, 2);
  assert(raw == "64426" && fixed == "ni");
}
void Verify(NativeKeyboard& k) {
  k.Verify(); base::now += 60; k.Verify(); k.io_->Drain();
}
void RestoreFailures() {
  for (bool active : {false, true}) for (int failure = 0; failure < 5; ++failure) {
    NativeKeyboard k; ParkBoth(k, active);
    const auto text = k.target_->text; const auto selection = k.target_->selection;
    k.local_query_busy_ = true;
    const auto old_job = k.local_query_job_;
    if (failure == 1) k.mailbox_->successful = false;
    k.SuspendLocal();
    const auto system = k.system_id_;
    assert(!system.empty() && system != k.id_ && k.id_ == "local-session");
    assert(!k.local_open_ && !k.view.visible && k.local_handoff_);
    assert(k.local_query_busy_ && k.local_query_job_ == old_job);
    assert(!k.local_query_pending_);  // Suspension is not physical query completion.
    k.SuspendLocal();  // A held/double official action cannot open another IME.
    k.LocalQueryReady(old_job, k.id_, k.local_revision_, {});
    assert(!k.local_query_busy_ && k.local_candidates_.candidates.empty());
    if (failure != 4) k.io_->Drain();
    if (failure != 1) {
      k.OnReply(system, Response(Reply::kUpdate, "speculative", 8));
      assert(k.target_->text == text && k.target_->writes == 0 && k.target_->clears == 0);
      if (failure == 0) k.OnReply(system, Response(Reply::kCancel));
      else if (failure == 2) k.OnReply(system, {Reply::kError, {}});
      else { base::now += 120001; k.Poll(); }
      k.io_->Drain();
    }
    assert(k.local_open_ && k.view.visible && !k.local_handoff_ && k.system_id_.empty());
    assert(k.clipboard_probes==1);
    assert(k.id_ == "local-session" && k.target_->text == text && k.target_->selection == selection);
    assert(k.target_->writes == 0 && k.target_->clears == 0 && k.target_->selects == 0);
    assert(k.local_modes_.shift == 2 && k.local_preedit_ == (active ? "zhong" : ""));
    assert(k.local_composing_ == active);
    CheckParked(k);
    k.OnReply(system, Response(Reply::kConfirm, "late"));
    k.OnOpened(system, true);
    assert(k.target_->writes == 0 && k.system_id_.empty());
  }
}
void ConfirmFinalOnly() {
  for (bool active : {false, true}) for (const auto& final : {std::string(), std::string("A\xf0\x9f\x98\x80Z")}) {
    NativeKeyboard k; ParkBoth(k, active);
    auto client = k.target_;
    k.SuspendLocal(); k.io_->Drain();
    const auto system = k.system_id_;
    const auto& request = k.mailbox_->requests.back().second;
    assert(*request.FindString("text") == (active ? "sezhonged" : "seed"));
    assert(request.FindInt("selectionStart") == (active ? 7 : 3));
    assert(request.FindInt("selectionEnd") == (active ? 7 : 1));
    k.OnReply(system, Response(Reply::kUpdate, "not-final", 20));
    k.OnReply(system, Response(Reply::kUpdate, "older-update", 2));
    assert(client->writes == 0 && client->clears == 0);
    k.OnReply(system, Response(Reply::kConfirm, final, 0));
    if (active) k.ApplyNext();
    k.OnReply(system, Response(Reply::kConfirm, "duplicate"));
    Verify(k);
    assert(client->text == base::UTF8ToUTF16(final));
    assert(client->writes == 1 && client->clears == int(active));
    assert(k.id_.empty() && k.system_id_.empty() && !k.local_open_ && !k.local_handoff_);
    assert(!k.local_modes_.HasParked());
    assert(*k.mailbox_->completions.back().second.FindString("status") == "confirmed");
  }
}
void AsyncClearAndReentry() {
  NativeKeyboard k; ParkBoth(k, true); k.target_->delayed_clear = true;
  auto client = k.target_;
  k.SuspendLocal(); k.io_->Drain();
  k.OnReply(k.system_id_, Response(Reply::kConfirm, "final"));
  k.ApplyNext();
  assert(client->clears == 1 && client->writes == 0 && k.system_clearing_composition_);
  client->SettleClear(); k.ApplyNext(); Verify(k);
  assert(client->text == u"final" && client->writes == 1);
  for (int stage = 0; stage < 3; ++stage) {
    NativeKeyboard old; ParkBoth(old, stage == 0); auto target = old.target_;
    auto stop = [&] { old.Finish("superseded", "reentry"); };
    if (stage == 0) target->on_clear = stop;
    else if (stage == 1) target->on_select = stop;
    else target->on_insert = stop;
    old.SuspendLocal(); old.io_->Drain();
    old.OnReply(old.system_id_, Response(Reply::kConfirm, "final"));
    assert(old.id_.empty() && old.system_id_.empty() && !old.verify_timer_.IsRunning());
    assert(target->writes == int(stage == 2));
  }
}
void InvalidationAndOldRequests() {
  for (int change = 0; change < 5; ++change) {
    NativeKeyboard k; ParkBoth(k, true); auto target = k.target_;
    k.SuspendLocal(); k.io_->Drain(); auto system = k.system_id_;
    if (change == 0) k.current = false;
    if (change == 1) target->text = u"script changed";
    if (change == 2) target->selection = gfx::Range(0);
    if (change == 3) ++target->flags;
    if (change == 4) k.Finish("cancelled", "Home/navigation/session destroyed");
    k.OnReply(system, Response(Reply::kConfirm, "obsolete"));
    k.io_->Drain();
    assert(k.id_.empty() && k.system_id_.empty() && !k.local_open_ && !k.view.visible);
    assert(target->writes == 0 && !k.local_handoff_);
  }
  NativeKeyboard k;
  k.SuspendLocal(); k.io_->Drain(); const auto first = k.system_id_;
  k.OnReply(first, Response(Reply::kCancel)); k.io_->Drain();
  k.SuspendLocal(); k.io_->Drain(); const auto second = k.system_id_;
  assert(first != second && k.id_ == "local-session");
  k.OnOpened(first, false); k.OnReply(first, Response(Reply::kConfirm, "obsolete"));
  k.OnReply(second, Response(Reply::kConfirm, "foreign", 1, std::string(32, 'b')));
  assert(k.system_id_ == second && k.target_->writes == 0);
  k.OnReply(second, Response(Reply::kConfirm, "current")); Verify(k);
}
void LimitsAndCallbacks() {
  for (int kind = 0; kind < 3; ++kind) {
    NativeKeyboard k; auto target = k.target_;
    k.address_target_ = kind == 1; k.editor_target_ = kind == 2;
    int address = 0, editor = 0;
    k.address_confirm_.fn = [&](std::u16string value) { assert(value == u"done"); ++address; };
    k.editor_confirm_.fn = [&](std::u16string value) { assert(value == u"done"); ++editor; };
    k.SuspendLocal(); k.io_->Drain();
    k.OnReply(k.system_id_, Response(Reply::kConfirm, "done")); Verify(k);
    assert(address == int(kind == 1) && editor == int(kind == 2));
    assert(target->writes == 1);  // No synthetic Enter/form-submit path.
  }
  NativeKeyboard k; k.contents.constraint.max_length = 2;
  auto client = k.target_; k.SuspendLocal(); k.io_->Drain();
  k.OnReply(k.system_id_, Response(Reply::kConfirm, "ABCDE")); Verify(k);
  assert(client->text == u"AB");
}
void LegacySystemOnlyStaysIncremental() {
  NativeKeyboard k;
  k.local_open_ = false; k.view.visible = false;
  auto client = k.target_;
  k.OpenSystem(); k.io_->Drain(); const auto system = k.system_id_;
  k.OnReply(system, Response(Reply::kUpdate, "incremental", 1));
  assert(client->text == u"incremental" && client->writes == 1);
  Verify(k);
  assert(k.id_ == "local-session" && k.system_id_ == system);
  k.OnReply(system, Response(Reply::kConfirm, "", 0)); Verify(k);
  assert(client->text.empty() && client->writes == 2 && k.id_.empty());
}
void UnsupportedSnapshotStaysLocal() {
  for (bool english : {false, true}) for (int failure = 0; failure < 6; ++failure) {
    NativeKeyboard k; ParkBoth(k, true);
    k.contents.context.language = english ? "en-US" : "zh-CN";
    if (failure == 0) k.readable = false;  // Also covers private surrounding-text denial.
    if (failure == 1) k.target_->selection_readable = false;
    if (failure == 2) k.target_->composition_readable = false;
    if (failure == 3) k.target_->composition = gfx::Range::InvalidRange();
    if (failure == 4) k.target_->selection = gfx::Range(99);
    if (failure == 5) k.local_preedit_ = "mismatch";
    k.SuspendLocal();
    assert(k.local_open_ && k.view.visible && k.id_ == "local-session");
    assert(!k.local_handoff_ && k.system_id_.empty() && k.io_->tasks.empty());
    assert(k.local_status_ == (english ? u"Official keyboard unavailable for this field" :
                                       u"\u6b64\u8f93\u5165\u6846\u6682\u4e0d\u652f\u6301\u5b98\u65b9\u952e\u76d8"));
    assert(k.refreshes == 1 && k.target_->clears == 0 && k.target_->writes == 0);
    CheckParked(k);
  }
}
void PublishedPreeditAndOriginalUtf16Selection() {
  for (const std::string raw : {"nihao", "64426"})
    for (bool confirmed : {false, true}) for (bool delayed : {false, true}) {
      NativeKeyboard k;
      auto client = k.target_;
      k.local_preedit_ = raw;
      k.local_fixed_ = "ni'hao";
      k.local_composing_ = true;
      const std::u16string prefix = u"A\U0001f600";
      client->text = prefix + base::UTF8ToUTF16(raw) + u"Z";
      client->composition = {prefix.size(), prefix.size() + raw.size()};
      // A reversed range inside the raw preedit must not be projected onto the
      // committed baseline or counted as UTF-8 bytes/code points.
      client->selection = {prefix.size() + raw.size(), prefix.size() + 1};
      client->delayed_clear = delayed;
      const auto original = client->text;
      const auto selection = client->selection;
      const auto composition = client->composition;
      k.SuspendLocal(); k.io_->Drain();
      const auto id = k.system_id_;
      const auto& payload = k.mailbox_->requests.back().second;
      assert(*payload.FindString("text") == base::UTF16ToUTF8(original));
      assert(payload.FindInt("selectionStart") == int(selection.start()));
      assert(payload.FindInt("selectionEnd") == int(selection.end()));
      assert(*payload.FindString("selectionUnit") == "utf16");
      assert(k.system_text_ == prefix + u"Z");
      assert(client->text == original && client->composition == composition);
      assert(client->selection == selection && client->clears == 0 && client->writes == 0);
      k.OnReply(id, Response(Reply::kUpdate, "speculative"));
      assert(client->text == original && client->clears == 0 && client->writes == 0);
      if (!confirmed) {
        k.OnReply(id, Response(Reply::kCancel)); k.io_->Drain();
        assert(k.local_open_ && k.local_composing_ && k.local_preedit_ == raw);
        assert(k.local_fixed_ == "ni'hao" && client->text == original);
        assert(client->composition == composition && client->selection == selection);
        assert(client->clears == 0 && client->writes == 0 && client->selects == 0);
      } else {
        // Explicitly confirming unchanged official text commits raw exactly
        // once, but only after native composition cancellation has settled.
        k.OnReply(id, Response(Reply::kConfirm, base::UTF16ToUTF8(original), 0));
        k.ApplyNext();
        if (delayed) {
          assert(client->clears == 1 && client->writes == 0);
          client->SettleClear(); k.ApplyNext();
        }
        Verify(k);
        assert(client->text == original && client->clears == 1 && client->writes == 1);
        assert(!client->HasCompositionText() && k.id_.empty());
      }
    }
}
}  // namespace
int main() {
  RestoreFailures(); ConfirmFinalOnly(); AsyncClearAndReentry();
  InvalidationAndOldRequests(); LimitsAndCallbacks(); LegacySystemOnlyStaysIncremental();
  UnsupportedSnapshotStaysLocal();
  PublishedPreeditAndOriginalUtf16Selection();
  std::cout << "PASS restore failures/parked slots, final-only confirm, async IME, reentry, invalidation, UUIDs, limits/callbacks\n";
}
