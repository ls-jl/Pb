// Copyright 2026 The Chromium Authors
// SPDX-License-Identifier: Apache-2.0
// Production methods are included verbatim by test_local_keyboard_actions.py.
// These fakes implement only external APIs, never keyboard action decisions.
#include "pen_local_keyboard_modes.h"
#include "pen_pinyin_engine.h"
#include "pen_keyboard_edit.h"
#include "pen_keyboard_clipboard.h"
#include "pen_keyboard_emoji.h"
#include "pen_keyboard_grapheme.h"
#include "pen_keyboard_performance.h"
#include "pen_local_keyboard_surface.h"

#include <algorithm>
#include <array>
#include <cassert>
#include <charconv>
#include <codecvt>
#include <cstdint>
#include <cstdlib>
#include <functional>
#include <iostream>
#include <locale>
#include <memory>
#include <map>
#include <optional>
#include <stdexcept>
#include <sstream>
#include <string>
#include <string_view>
#include <tuple>
#include <utility>
#include <vector>
#ifdef PEN_TEST_REAL_ICU
#include <fstream>
extern "C" bool PenTestInstallIcuData(const void*);
extern "C" void* PenTestOpenGraphemes(const char16_t*,int32_t);
extern "C" void PenTestCloseGraphemes(void*);
extern "C" int32_t PenTestNextGrapheme(void*);
#endif

#define FROM_HERE 0
static std::vector<std::string> capture_logs;
struct CaptureLog {
  std::ostringstream message;
  ~CaptureLog() { capture_logs.push_back(message.str()); }
  template<class T> CaptureLog& operator<<(const T& value) { message << value; return *this; }
};
#define LOG(level) CaptureLog()

namespace base {
struct CommandLine {
  static const CommandLine* ForCurrentProcess() { static const CommandLine command; return &command; }
  bool HasSwitch(const char*) const { return false; }
};
namespace i18n {
#ifdef PEN_TEST_REAL_ICU
// Same character-break API and pinned data as Chromium's BreakIterator.
class BreakIterator {
 public:
  enum { BREAK_CHARACTER };
  BreakIterator(const std::u16string& text,int):text_(text) {}
  ~BreakIterator(){if (iter_) PenTestCloseGraphemes(iter_);}
  bool Init() {
    static const std::string data=[] {
      std::ifstream input(std::getenv("PEN_TEST_ICU_DATA"),std::ios::binary);
      return std::string(std::istreambuf_iterator<char>(input),{});
    }();
    static const bool initialized=[] {
      assert(!data.empty());
      return PenTestInstallIcuData(data.data());
    }();
    assert(initialized);
    iter_=PenTestOpenGraphemes(text_.data(),text_.size());
    return iter_!=nullptr;
  }
  bool Advance(){ position_=PenTestNextGrapheme(iter_);return position_>=0; }
  size_t pos() const {return position_;}
 private:
  const std::u16string& text_;
  void* iter_=nullptr;
  int32_t position_=0;
};
#else
inline std::vector<size_t> grapheme_boundaries;
class BreakIterator {
 public:
  enum { BREAK_CHARACTER };
  BreakIterator(const std::u16string& text,int) : text_(text) {}
  bool Init() { return true; }
  bool Advance() {
    previous_=position_;
    if (position_>=text_.size()) return false;
    const auto next=std::upper_bound(grapheme_boundaries.begin(),grapheme_boundaries.end(),position_);
    position_=next==grapheme_boundaries.end()?position_+1:*next;
    return true;
  }
  size_t prev() const { return previous_; }
  size_t pos() const { return position_; }
 private:
  const std::u16string& text_;
  size_t previous_=0,position_=0;
};
#endif
}
// The fixture owns objects for its entire scope; this is not a Chromium
// WeakPtr invalidation/lifetime test. Reentrant session changes use real ids.
template <class T> struct WeakPtrFactory {
  T* owner;
  T* GetWeakPtr() { return owner; }
};
template<class T> using WeakPtr=T*;
template <class Signature> struct RepeatingCallback;
template <class... Args> struct RepeatingCallback<void(Args...)> {
  std::function<void(Args...)> function;
  explicit operator bool() const { return bool(function); }
  void Run(Args... args) { function(std::move(args)...); }
};
template <class Method, class Owner, class... Args>
auto BindOnce(Method method, Owner* owner, Args... args) {
  if constexpr(std::is_member_function_pointer_v<Method>)
    return [=](auto result) { std::invoke(method, owner, args..., std::move(result)); };
  else return [=](auto&&... rest) { std::invoke(method, owner, args...,std::forward<decltype(rest)>(rest)...); };
}
template <class Callback> auto BindOnce(Callback callback) { return callback; }
struct ScopedClosureRunner {
  std::function<void()> callback;
  template<class T> explicit ScopedClosureRunner(T value):callback(std::move(value)){}
  ~ScopedClosureRunner(){callback();}
};

inline uint64_t now_ms = 10000;
struct Duration {
  uint64_t value;
  uint64_t InMilliseconds() const { return value; }
  bool operator>=(const Duration& other) const{return value>=other.value;}
};
inline Duration Milliseconds(uint64_t value) { return {value}; }
struct TimeTicks {
  uint64_t value=0;
  static TimeTicks Now() { return {now_ms}; }
  Duration since_origin() const { return {value}; }
  bool is_null() const{return value==0;}
  Duration operator-(const TimeTicks& other) const{return {value-other.value};}
};
struct OneShotTimer {
  std::function<void()> task;
  uint64_t delay_ms = 0;
  size_t starts = 0, stops = 0;
  template <class T> void Start(int, Duration delay, T* owner, void (T::*method)()) {
    ++starts;
    delay_ms = delay.value;
    task = [=] { (owner->*method)(); };
  }
  bool IsRunning() const { return bool(task); }
  void Stop() { ++stops; task = {}; }
  void Fire() {
    assert(task);
    auto callback = std::move(task);
    task = {};
    callback();
  }
};

inline size_t utf16_conversions=0;
inline std::u16string UTF8ToUTF16(const std::string& text) {
  ++utf16_conversions;
  return std::wstring_convert<std::codecvt_utf8_utf16<char16_t>, char16_t>().from_bytes(text);
}
inline std::string UTF16ToUTF8(const std::u16string& text) {
  return std::wstring_convert<std::codecvt_utf8_utf16<char16_t>, char16_t>().to_bytes(text);
}
inline bool IsStringUTF8(const std::string& text) {
  try { UTF8ToUTF16(text); return true; }
  catch (const std::range_error&) { return false; }
}
inline bool IsAsciiAlpha(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'); }
inline char ToUpperASCII(char c) { return c >= 'a' && c <= 'z' ? c - 'a' + 'A' : c; }
inline char ToLowerASCII(char c) { return c >= 'A' && c <= 'Z' ? c - 'A' + 'a' : c; }
template <class T> bool ParseNumber(const std::string& text, T* value) {
  const auto result = std::from_chars(text.data(), text.data() + text.size(), *value);
  return result.ec == std::errc() && result.ptr == text.data() + text.size();
}
inline bool StringToInt(const std::string& s, int* v) { return ParseNumber(s, v); }
inline bool StringToUint64(const std::string& s, uint64_t* v) { return ParseNumber(s, v); }
inline bool StringToSizeT(const std::string& s, size_t* v) { return ParseNumber(s, v); }
}  // namespace base

namespace gfx {
struct Range {
  size_t first = 0, last = 0;
  Range() = default;
  explicit Range(size_t caret) : first(caret), last(caret) {}
  static Range InvalidRange(){return {size_t(-1),size_t(-1)};}
  Range(size_t start, size_t end) : first(start), last(end) {}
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
enum class ClipboardBuffer { kCopyPaste };
using ClipboardSequenceNumberToken=uint64_t;
inline constexpr char16_t kMimeTypePlainText16[]=u"text/plain";
struct Clipboard {
  std::u16string text;
  uint64_t sequence=1;
  int probes=0,reads=0;
  bool delay_formats=false;
  std::vector<std::function<void(std::vector<std::u16string>)>> format_replies;
  bool confidential=false;
  const uint64_t& GetSequenceNumber(ClipboardBuffer) const {return sequence;}
  bool IsMarkedByOriginatorAsConfidential() const {return confidential;}
  template<class Callback> void GetStandardFormats(ClipboardBuffer,std::nullopt_t,Callback callback) {
    ++probes;
    if (delay_formats) {format_replies.emplace_back(std::move(callback));return;}
    std::vector<std::u16string> formats;
    if (!text.empty()) formats.emplace_back(kMimeTypePlainText16);
    callback(std::move(formats));
  }
  bool delayed=false;
  std::function<void(std::u16string)> reply;
  std::function<void()> on_write;
  static Clipboard* GetForCurrentThread() {static Clipboard c;return &c;}
  template<class Callback> void ReadText(ClipboardBuffer,std::nullopt_t,Callback callback) {
    ++reads;
    if (delayed) reply=std::move(callback); else callback(text);
  }
};
struct ScopedClipboardWriter {
  explicit ScopedClipboardWriter(ClipboardBuffer) {}
  void WriteText(const std::u16string& value) {
    auto* clipboard=Clipboard::GetForCurrentThread();
    clipboard->text=value;
    ++clipboard->sequence;
    if (clipboard->on_write) clipboard->on_write();
  }
};
enum { TEXT_INPUT_TYPE_TEXT, TEXT_INPUT_TYPE_PASSWORD, TEXT_INPUT_TYPE_NUMBER, TEXT_INPUT_TYPE_TELEPHONE };
enum { TEXT_INPUT_MODE_DEFAULT, TEXT_INPUT_MODE_NUMERIC, TEXT_INPUT_MODE_DECIMAL, TEXT_INPUT_MODE_TEL };
enum { TEXT_INPUT_FLAG_HAS_BEEN_PASSWORD = 1 << 12,
       TEXT_INPUT_FLAG_HAS_BEEN_CUSTOM_PASSWORD = 1 << 14 };
enum KeyboardCode { VKEY_BACK, VKEY_RETURN, VKEY_LEFT, VKEY_RIGHT, VKEY_Z, VKEY_A };
enum { EF_CONTROL_DOWN = 1 };
enum class EventType { kKeyPressed, kKeyReleased };
enum class TextEditCommand { UNDO };
struct Event { using Properties = std::map<std::string, std::vector<uint8_t>>; };
inline constexpr char kPropertyFromVK[] = "from_vk";
inline constexpr size_t kPropertyFromVKSize = 1;
struct KeyEvent {
  EventType type;
  KeyboardCode code;
  int flags;
  Event::Properties properties;
  KeyEvent(EventType t, KeyboardCode c, int f) : type(t), code(c), flags(f) {}
  void SetProperties(const Event::Properties& value) { properties = value; }
};
struct CompositionText {
  std::u16string text;
  gfx::Range selection;
};
struct TextInputClient {
  enum class InsertTextCursorBehavior { kMoveCursorAfterText };
  int type = TEXT_INPUT_TYPE_TEXT, flags = 0;
  int mode = TEXT_INPUT_MODE_DEFAULT;
  int deleted_before = -1;
  bool can_compose = true, learning = true;
  bool undo_enabled = true;
  bool surrounding_includes_composition = false;
  bool range_readable = true, selection_readable = true, selection_supported = true;
  bool selection_delayed = false;
  std::optional<gfx::Range> selected;
  std::u16string committed = u"seed", composition;
  std::vector<std::u16string> inserts;
  std::vector<std::string> events;
  std::vector<gfx::Range> selections;
  std::function<void()> on_insert, on_clear, on_select, on_get_range;
  int GetTextInputType() const { return type; }
  int GetTextInputMode() const { return mode; }
  int GetTextInputFlags() const { return flags; }
  bool ShouldDoLearning() const { return learning; }
  bool IsTextEditCommandEnabled(TextEditCommand command) const {
    assert(command == TextEditCommand::UNDO);
    return undo_enabled;
  }
  bool CanComposeInline() const { return can_compose; }
  void SetCompositionText(const CompositionText& value) {
    composition = value.text;
    events.push_back("compose:" + base::UTF16ToUTF8(value.text));
  }
  void ClearCompositionText() {
    events.push_back("clear");
    composition.clear();
    if (on_clear) on_clear();
  }
  void InsertText(const std::u16string& value, InsertTextCursorBehavior) {
    events.push_back("insert:" + base::UTF16ToUTF8(value));
    inserts.push_back(value);
    committed += value;
    composition.clear();
    if (on_insert) on_insert();
  }
  bool GetEditableSelectionRange(gfx::Range* range) const {
    *range = selected.value_or(gfx::Range(committed.size()));
    return selection_readable;
  }
  bool GetTextFromRange(gfx::Range range,std::u16string* text) const {
    if (!range_readable || !range.IsValid() || range.end()>committed.size()) return false;
    *text=committed.substr(range.start(),range.length());
    return true;
  }
  bool GetTextRange(gfx::Range* range) const {
    if (on_get_range) on_get_range();
    *range = {0, committed.size()+(surrounding_includes_composition?composition.size():0)};
    return range_readable;
  }
  bool HasCompositionText() const { return !composition.empty(); }
  bool GetCompositionTextRange(gfx::Range* range) const {
    *range={committed.size(),committed.size()+composition.size()};
    return HasCompositionText();
  }
  bool SetEditableSelectionRange(gfx::Range range) {
    events.push_back("select");
    selections.push_back(range);
    if (!selection_supported) return false;
    if (!selection_delayed) selected = range;
    if (on_select) on_select();
    return true;
  }
  void ExtendSelectionAndDelete(int before,int after) {
    const auto range=selected.value_or(gfx::Range(committed.size()));
    assert(before>=0 && size_t(before)<=range.GetMin());
    assert(after>=0 && range.GetMax()+after<=committed.size());
    const size_t begin=range.GetMin()-before;
    committed.erase(begin,range.GetMax()+after-begin);
    selected=gfx::Range(begin);
    deleted_before=before;events.push_back("delete_selection");
  }
};
struct InputMethod {
  struct Details { bool dispatcher_destroyed = false, target_destroyed = false; };
  std::vector<KeyEvent> events;
  std::function<void(const KeyEvent&)> on_dispatch;
  Details DispatchKeyEvent(KeyEvent* event) {
    assert(event->properties.contains(kPropertyFromVK));
    assert(event->properties.at(kPropertyFromVK) == std::vector<uint8_t>{0});
    events.push_back(*event);
    if (on_dispatch) on_dispatch(*event);
    return {};
  }
};
}  // namespace ui

namespace views {
struct Compositor {
  float rate=60;
  float refresh_rate() const {return rate;}
};
struct Widget {
  bool active = true;
  Compositor compositor;
  Compositor* GetCompositor(){return &compositor;}
  bool IsActive() const { return active; }
};
struct Textfield : ui::TextInputClient {
  bool focused = true, focus_succeeds = true;
  int focus_requests = 0, selection_restores = 0;
  std::function<void()> on_focus, on_restore;
  bool HasFocus() const { return focused; }
  gfx::Range GetSelectedRange() const { return selected.value_or(gfx::Range(committed.size())); }
  void RequestFocus() {
    ++focus_requests;
    if (focus_succeeds) focused = true;
    if (on_focus) on_focus();
  }
  void SetSelectedRange(gfx::Range range) {
    ++selection_restores; selected = range;
    if (on_restore) on_restore();
  }
};
}  // namespace views

namespace pen {
// Only asynchronous transport is fake; production RunLocalQuery supplies all
// arguments and binds job/session/revision to production LocalQueryReady.
struct QueryTransport {
  struct Job {
    std::string raw, fixed;
    bool nine_key = false, correction = false;
    std::function<void(PinyinEngine::Result)> reply;
  };
  std::vector<Job> jobs;
  std::vector<PinyinEngine::Candidate> learned;
  std::string confirmed;
  struct QueryCall {
    QueryTransport* owner;
    QueryCall& WithArgs(std::string raw, bool nine, bool correction, std::string fixed) {
      owner->jobs.push_back({std::move(raw), std::move(fixed), nine, correction, {}});
      return *this;
    }
    template <class Callback> void Then(Callback callback) {
      owner->jobs.back().reply = std::move(callback);
    }
  };
  struct LearnCall {
    QueryTransport* owner;
    LearnCall& WithArgs(std::vector<PinyinEngine::Candidate> records, std::string value) {
      owner->learned = std::move(records);
      owner->confirmed = std::move(value);
      return *this;
    }
    template <class Callback> void Then(Callback callback) { callback(true); }
  };
  QueryCall AsyncCall(decltype(&PinyinEngine::Query)) { return {this}; }
  LearnCall AsyncCall(decltype(&PinyinEngine::Learn)) { return {this}; }
  void Reply(size_t index, PinyinEngine::Result result) {
    auto reply = std::move(jobs.at(index).reply);
    assert(reply);
    reply(std::move(result));
  }
};
struct BrowserContext {
  pen::KeyboardClipboard clipboard;
  pen::KeyboardClipboard& keyboard_clipboard() { return clipboard; }
  int preferences() const{return 0;}
};
inline std::string Preference(int,std::string_view){return "en-US";}
struct WebContents {
  BrowserContext context;
  struct Constraint { int frame=1,node_id=2,max_length=-1; } constraint;
  BrowserContext* GetBrowserContext() { return &context; }
};
}  // namespace pen
namespace content {
inline const auto* GetPenTextInputConstraint(const pen::WebContents* web) {return &web->constraint;}
}  // namespace content
namespace pen {

struct LocalKeyboardState {
  bool dark=false,english_ui=false,shift=false,shift_locked=false,parked_composition=false;
  bool password=false,busy=false,can_paste=false,can_undo=false;
  bool rounded_display=false,can_emoji=false,phone=false,tall_display_ui=false;
  uint64_t revision=0;
  int layout=0,page=0;
  KeyboardTextSnapshot text;
  std::u16string preedit,fixed,status;
  gfx::Range selection;
  std::vector<std::u16string> candidates,exact;
  std::vector<bool> corrected;
};
struct LocalKeyboardView {
  void ShowClipboard(const std::deque<std::u16string>&,uint64_t revision,uint64_t epoch) {
    if(!history_open || history_revision!=revision || history_epoch!=epoch)++history_shown;
    history_open=true;history_revision=revision;history_epoch=epoch;
  }
  void CloseClipboard(){history_open=false;}
  int* refreshes;
  LocalKeyboardState state;
  int history_shown=0;
  bool history_open=false;
  uint64_t history_revision=0,history_epoch=0;
  void Update(const LocalKeyboardState& value){++*refreshes;state=value;}
};
class NativeKeyboard {
 public:
  void RememberLocalChinese();
  void SwitchLocalLayout(int layout, bool globe);
  bool RefreshLocalPrivacy();
  void UpdateLocalComposition();
  void QueryLocal();
  void RunLocalQuery();
  void LocalQueryReady(uint64_t, std::string, uint64_t, PinyinEngine::Result);
  void InsertLocal(std::u16string);
  void CommitLocalCandidate(size_t);
  void LocalKey(int key, int flags = 0);
  void LocalSelect(gfx::Range);
  void DoneLocal();
  void DeleteLocalEmoji();
  void DeleteWebEmoji() { ++renderer_deletes; }
  int renderer_deletes = 0;
  void AcceptLocalDefault();
  bool ConsumeLocalDefault(uint64_t);
  uint64_t local_default_revision_=0;
  gfx::Range local_default_selection_=gfx::Range::InvalidRange();
  void LocalAction(std::string);
  bool WriteLocalClipboard(const std::u16string& text);
  void ProbeLocalClipboard(bool force);
  void ReadLocalClipboard(bool show_history);
  bool PasteLocalText(std::u16string);
  uint64_t clipboard_read_epoch_=0;
  uint64_t clipboard_page_epoch_=0;
  bool clipboard_page_open_=false;
  std::optional<ui::ClipboardSequenceNumberToken> clipboard_formats_sequence_;
  bool clipboard_has_text_=false;

  // Focus, surrounding-text reads, view rendering and terminal notification
  // belong to Chromium; record calls here without a replacement controller.
  bool CurrentTarget() const { return current_target && bool(target_); }
  bool IsDockedOpen() const { return phone_ && local_open_; }
  void TryOpen() { assert(false); }
  void OnCaretBoundsChanged(const ui::TextInputClient*);
  void OnTextInputStateChanged(const ui::TextInputClient*);
  std::function<void()> on_read;
  bool ReadText(std::u16string* value) const {
    ++text_reads;
    if (!CurrentTarget() || !readable) return false;
    *value = target_->committed;
    if (target_->surrounding_includes_composition) *value += target_->composition;
    if (on_read) on_read();
    return true;
  }
  int frame_=1,web_node_id_=2;
  bool CanInsertLocalWhole(size_t units) const;
  void RefreshLocal();
  void ScheduleLocalRefresh(bool read_text=true);
  void FlushLocalRefresh();
  void PollLocal();
  void ReportLocalPerformance();
  void RefreshLocalState(bool);
  // Handoff lifecycle belongs to the native session fixture, not this action
  // fixture. Record the production LocalAction dispatch without simulating it.
  void SuspendLocal() { ++suspends; }
  void SchedulePhoneFocusCheck() { ++phone_focus_checks; }
  void CloseLocal(const char* status, const char* detail) {
    local_open_=false;
    Finish(status,detail);
  }
  void Finish(const char* status, const char* detail) {
    finishes.emplace_back(status, detail);
  }
  WebContents* web_contents() { return &web_; }
  const WebContents* web_contents() const { return &web_; }

  std::shared_ptr<ui::TextInputClient> target_ = std::make_shared<views::Textfield>();
  views::Widget widget;
  views::Widget* widget_ = &widget;
  ui::InputMethod input;
  ui::InputMethod* input_method_ = &input;
  bool current_target = true, readable = true;
  bool local_open_ = true, local_password_ = false, local_learning_ = true;
  bool local_composing_ = false, local_query_busy_ = false;
  bool local_query_pending_=false,local_refreshing_=false,local_text_dirty_=true,local_candidates_dirty_=true;
  bool local_dark_=false;
  std::unique_ptr<KeyboardPerformance> performance_;
  uint64_t performance_report_at_=0,query_started_us_=0;
  std::string session_="0123456789abcdef0123456789abcdef";
  bool phone_=false;
  int phone_focus_checks=0;
  std::shared_ptr<LocalKeyboardState> local_state_;
  base::TimeTicks local_text_read_at_;
  int local_recheck_ms_=500;
  mutable size_t text_reads=0;
  bool address_target_ = false, editor_target_ = false;
  int local_layout_ = 0, local_page_ = 0, refreshes = 0, suspends = 0;
  LocalKeyboardView view{&refreshes,{}};
  LocalKeyboardView* local_view_=&view;
  uint64_t local_revision_ = 1, local_query_job_ = 0;
  std::string id_ = "session", local_preedit_, local_fixed_;
  KeyboardTextSnapshot local_text_;
  std::u16string local_status_;
  LocalKeyboardModes local_modes_;
  PinyinEngine::Result local_candidates_;
  std::vector<PinyinEngine::Candidate> local_learned_;
  base::RepeatingCallback<void(int)> local_remember_chinese_;
  base::RepeatingCallback<void(std::u16string)> editor_confirm_, address_confirm_;
  base::OneShotTimer local_query_timer_;
  base::OneShotTimer local_refresh_timer_;
  QueryTransport pinyin_;
  base::WeakPtrFactory<NativeKeyboard> weak_factory_{this};
  WebContents web_;
  std::vector<std::pair<std::string, std::string>> finishes;
};

#include "local-keyboard-actions.inc"
}  // namespace pen

#include "renderer_keyboard_edit_fixture.h"

namespace {
using pen::NativeKeyboard;
using pen::PinyinEngine;

void Type(NativeKeyboard& keyboard, const std::string& text) {
  for (char c : text) keyboard.LocalAction(std::string("text:") + c);
  if(keyboard.local_refresh_timer_.IsRunning())keyboard.local_refresh_timer_.Fire();
}
PinyinEngine::Result Candidate(std::string text, size_t consumed) {
  PinyinEngine::Result result;
  result.ok = true;
  result.candidates.push_back({std::move(text), "spelling", consumed, false});
  return result;
}
void Resolve(NativeKeyboard& keyboard, PinyinEngine::Result result = {}) {
  assert(keyboard.local_query_timer_.IsRunning());
  assert(keyboard.local_query_timer_.delay_ms == 35);
  keyboard.local_query_timer_.Fire();
  keyboard.pinyin_.Reply(keyboard.pinyin_.jobs.size() - 1, std::move(result));
}
std::string CandidateAction(const NativeKeyboard& keyboard, size_t index = 0) {
  return "candidate:" + std::to_string(keyboard.local_revision_) + ":" + std::to_string(index);
}
std::string ExactAction(const NativeKeyboard& keyboard, const std::string& item) {
  return "exact:" + std::to_string(keyboard.local_revision_) + ":" + item;
}

auto CandidateSnapshot(const std::vector<PinyinEngine::Candidate>& candidates) {
  std::vector<std::tuple<std::string, std::string, size_t, bool>> values;
  for (const auto& candidate : candidates)
    values.emplace_back(candidate.text, candidate.spelling, candidate.consumed, candidate.corrected);
  return values;
}

auto ActionSnapshot(const NativeKeyboard& k) {
  // Observe state and boundary calls only; this does not predict controller
  // decisions. Timer counters also detect an unintended restart or Stop().
  std::vector<std::tuple<ui::EventType, ui::KeyboardCode, int>> keys;
  for (const auto& event : k.input.events) keys.emplace_back(event.type, event.code, event.flags);
  std::vector<std::tuple<std::string, std::string, bool, bool, bool>> queries;
  for (const auto& job : k.pinyin_.jobs)
    queries.emplace_back(job.raw, job.fixed, job.nine_key, job.correction, bool(job.reply));
  return std::make_tuple(
      k.id_, k.local_open_, k.local_password_, k.local_learning_, k.local_composing_,
      k.local_query_busy_, k.local_layout_, k.local_page_, k.local_revision_, k.local_query_job_,
      k.local_preedit_, k.local_fixed_, k.local_text_, k.local_status_,
      k.local_modes_.preferred_chinese, k.local_modes_.shift, k.local_modes_.HasParked(),
      k.local_candidates_.ok, k.local_candidates_.error, k.local_candidates_.exact,
      CandidateSnapshot(k.local_candidates_.candidates), CandidateSnapshot(k.local_learned_),
      k.target_->committed, k.target_->composition, k.target_->inserts, k.target_->events,
      k.target_->type, k.target_->flags, k.target_->undo_enabled,
      k.refreshes, k.suspends, k.finishes, keys,
      k.local_query_timer_.IsRunning(), k.local_query_timer_.delay_ms,
      k.local_query_timer_.starts, k.local_query_timer_.stops, queries,
      CandidateSnapshot(k.pinyin_.learned), k.pinyin_.confirmed, k.web_.context.clipboard.entries());
}

void ParkRestoreAndSeparateSlots() {
  NativeKeyboard k;
  std::vector<int> remembered;
  k.local_remember_chinese_.function = [&](int layout) { remembered.push_back(layout); };
  Type(k, "nihao");
  k.local_fixed_ = "ni'hao";
  k.target_->events.clear();
  k.LocalAction("language");
  assert(k.local_layout_ == 1 && k.local_preedit_.empty() && k.local_fixed_.empty());
  assert(k.local_modes_.HasParked() && !k.local_composing_);
  assert(k.target_->events == std::vector<std::string>{"clear"});
  assert(!k.local_query_timer_.IsRunning());
  Type(k, "en");
  assert(k.target_->committed == u"seeden");
  k.LocalAction("language");
  assert(k.local_layout_ == 0 && k.local_preedit_ == "nihao" && k.local_fixed_ == "ni'hao");
  assert(k.target_->composition == u"nihao" && k.target_->inserts.size() == 2);

  k.LocalAction("layout:2");
  assert(k.local_preedit_.empty() && k.local_fixed_.empty());
  Type(k, "64426");
  Resolve(k, {true, {}, {}, {"ni", "mi"}});
  k.LocalAction(ExactAction(k, "0"));
  assert(k.local_fixed_ == "ni");
  k.LocalAction("layout:1");
  assert(k.local_modes_.HasParked());
  for (int next : {0, 2, 0, 2}) {
    k.LocalAction("layout:" + std::to_string(next));
    assert(k.local_preedit_ == (next == 0 ? "nihao" : "64426"));
    assert(k.local_fixed_ == (next == 0 ? "ni'hao" : "ni"));
  }
  assert(k.target_->committed == u"seeden" && k.target_->inserts.size() == 2);
  k.LocalAction("layout:1");
  k.LocalAction("language");
  assert(k.local_layout_ == 2);  // T9 input, not merely layout choice, persisted preference.
  assert(remembered == std::vector<int>{2});
}

void OfficialDispatchDoesNotConsumeComposition() {
  for (int layout : {0, 1, 2}) for (int phase : {0, 1, 2}) {
    if (layout == 1 && phase != 0) continue;
    NativeKeyboard k;
    k.local_layout_ = layout;
    Type(k, layout == 2 ? "64426" : "nihao");
    if (phase == 1) k.local_query_timer_.Fire();
    if (phase == 2) Resolve(k, Candidate("unused", 5));
    const auto raw = k.local_preedit_, fixed = k.local_fixed_;
    const auto revision = k.local_revision_;
    const auto candidates = CandidateSnapshot(k.local_candidates_.candidates);
    const auto inserts = k.target_->inserts;
    const auto composition = k.target_->composition;
    const bool timer = k.local_query_timer_.IsRunning();
    k.LocalAction("official");
    assert(k.suspends == 1 && k.finishes.empty() && k.input.events.empty());
    assert(k.local_preedit_ == raw && k.local_fixed_ == fixed && k.local_revision_ == revision);
    assert(CandidateSnapshot(k.local_candidates_.candidates) == candidates);
    assert(k.target_->inserts == inserts && k.target_->composition == composition);
    assert(k.local_query_timer_.IsRunning() == timer);
  }
  NativeKeyboard password;
  password.target_->type = ui::TEXT_INPUT_TYPE_PASSWORD;
  password.LocalAction("official");
  assert(password.local_password_ && password.suspends == 1);
  for (bool focused : {false, true}) {
    NativeKeyboard unavailable;
    unavailable.current_target = focused;
    unavailable.local_open_ = !focused;
    unavailable.LocalAction("official");
    assert(unavailable.suspends == 0);
  }
}

void ClipboardHistoryAndEmojiSequences() {
  NativeKeyboard k;
  k.LocalAction("emoji-delete"); k.LocalAction("emoji-delete");
  assert(k.renderer_deletes==2 && k.target_->deleted_before==-1);
  auto& clipboard=k.web_.context.clipboard;
  for (int i=0;i<22;++i) assert(clipboard.Copy(std::u16string(1,u'a'+i)));
  assert(clipboard.entries().size()==20 && clipboard.entries().back()==u"c");
  assert(clipboard.Copy(u"c") && clipboard.entries().front()==u"c");
  assert(clipboard.entries().size()==20);
  NativeKeyboard isolated;
  assert(isolated.web_.context.clipboard.empty());
  const auto before=k.target_->committed;
  k.LocalAction("clipboard");
  assert(k.target_->committed==before);
  const auto paste="clipboard:"+std::to_string(k.clipboard_page_epoch_)+":"+std::to_string(clipboard.revision())+":1";
  k.LocalAction(paste);
  assert(k.target_->committed==before+u"v");
  k.LocalAction(paste);
  assert(k.target_->committed==before+u"v" && !k.clipboard_page_open_);
  assert(!clipboard.Copy(std::u16string(262145,u'x')));
  assert(clipboard.Copy(std::u16string(262144,u'x')));
  assert(clipboard.entries().size()==1);
  for (size_t i:{size_t{0},size_t{13},size_t{20},size_t{24},size_t{42}}) {
    NativeKeyboard emoji;
    emoji.editor_target_=true;
    emoji.LocalAction("emoji:"+std::to_string(i));
    auto value=std::u16string(pen::KeyboardEmoji(i));
    assert(!value.empty() && emoji.target_->inserts==std::vector<std::u16string>{value});
#ifndef PEN_TEST_REAL_ICU
    base::i18n::grapheme_boundaries={1,2,3,4,4+value.size()};
#endif
    emoji.LocalAction("emoji-delete");
    assert(emoji.target_->deleted_before==static_cast<int>(value.size()));
    emoji.target_->mode=ui::TEXT_INPUT_MODE_NUMERIC;
    emoji.LocalAction("emoji:0");
    assert(emoji.target_->inserts.size()==1);
    emoji.target_->mode=ui::TEXT_INPUT_MODE_DEFAULT;
    emoji.target_->flags=pen::kPenOneTimeCodeFlag;
    emoji.LocalAction("emoji:0");
    assert(emoji.target_->inserts.size()==1);
  }
#ifndef PEN_TEST_REAL_ICU
  base::i18n::grapheme_boundaries.clear();
#endif
}

#ifdef PEN_TEST_REAL_ICU
void RealIcuEmojiEdits() {
  // Adjacent clusters have different UTF-16 widths. Using the previous
  // deletion's width on the final face would also remove the left sentinel.
  NativeKeyboard mixed;
  mixed.editor_target_=true;
  std::u16string sequence = u"L";
  for (size_t i : {0, 13, 42, 20}) sequence += pen::KeyboardEmoji(i);
  mixed.target_->committed = sequence + u"R";
  mixed.target_->selected = gfx::Range(sequence.size());
  for (size_t i : {20, 42, 13, 0}) {
    mixed.LocalAction("emoji-delete");
    sequence.resize(sequence.size() - pen::KeyboardEmoji(i).size());
    assert(mixed.target_->committed == sequence + u"R");
    assert(mixed.target_->selected == gfx::Range(sequence.size()));
  }
  std::vector<std::u16string> clusters={u"e\u0301",u"1\ufe0f\u20e3",u"\r\n"};
  for (auto& page:pen::kKeyboardEmoji) for (auto item:page) clusters.emplace_back(item);
  for (auto& cluster:clusters) {
    NativeKeyboard k;
    k.editor_target_=true;
    const size_t start=40000,end=start+cluster.size();
    const auto prefix=std::u16string(start,u'x');
    const auto original=prefix+cluster+u"!";
    k.target_->committed=original;
    k.target_->selected=gfx::Range(end);
    k.LocalAction("emoji-delete");
    assert(k.target_->deleted_before==static_cast<int>(cluster.size()) &&
           k.target_->committed==prefix+u"!");
    for (size_t i=start+1;i<end;++i) {
      for (auto range:{gfx::Range(i),gfx::Range(start,i),gfx::Range(i,start)}) {
        k.target_->committed=original;k.target_->selected=range;k.target_->deleted_before=-1;
        k.LocalAction("emoji-delete");
        assert(k.target_->deleted_before==-1 && k.target_->committed==original);
        assert(k.target_->selected==(range.start()>range.end()?gfx::Range(end,start):gfx::Range(start,end)));
        k.LocalAction("emoji-delete");assert(k.target_->deleted_before==0 && k.target_->committed==prefix+u"!");
      }
    }
  }
  NativeKeyboard flags;
  flags.editor_target_=true;
  flags.target_->committed=u"🇨🇳🇺🇸🇯🇵";
  for (size_t end : {12,8,4}) {
    flags.target_->selected=gfx::Range(end);flags.LocalAction("emoji-delete");
    assert(flags.target_->deleted_before==4 && flags.target_->committed.size()==end-4);
  }
  NativeKeyboard huge;
  huge.editor_target_=true;
  huge.target_->committed=std::u16string(40000,u'\u0301');
  huge.target_->selected=gfx::Range(39000);
  huge.LocalAction("emoji-delete");
  assert(huge.target_->deleted_before==-1 && huge.target_->committed.size()==40000);
  huge.target_->selected=gfx::Range(40000,0);
  huge.LocalAction("emoji-delete");assert(huge.target_->committed.empty());
}
#endif

void ClipboardAndUndoDoNotConsumeComposition() {
  for (const std::string action : {"paste", "undo"}) {
    for (int layout : {0, 2}) for (int phase : {0, 1, 2}) {
      NativeKeyboard k;
      k.local_layout_ = layout;
      k.web_.context.clipboard.Copy(u"clipboard");
      Type(k, layout == 2 ? "64426" : "nihao");
      if (phase == 1) k.local_query_timer_.Fire();
      if (phase == 2) Resolve(k, Candidate("unused", 5));
      const auto before = ActionSnapshot(k);
      k.LocalAction(action);
      assert(ActionSnapshot(k) == before);
    }
    NativeKeyboard password;
    password.target_->type = ui::TEXT_INPUT_TYPE_PASSWORD;
    password.web_.context.clipboard.Copy(u"clipboard");
    assert(password.RefreshLocalPrivacy());
    const auto before = ActionSnapshot(password);
    password.LocalAction(action);
    assert(ActionSnapshot(password) == before);
  }
  NativeKeyboard paste;
  ui::Clipboard::GetForCurrentThread()->text=u"clipboard";
  paste.LocalAction("paste");
  assert(paste.target_->inserts == std::vector<std::u16string>{u"clipboard"});
  assert(paste.target_->committed == u"seedclipboard" && paste.finishes.empty());
  for (bool enabled : {false, true}) {
    NativeKeyboard undo;
    undo.target_->undo_enabled = enabled;
    const auto before = ActionSnapshot(undo);
    undo.LocalAction("undo");
    if (!enabled) assert(ActionSnapshot(undo) == before);
    else {
      assert(undo.input.events.size() == 2);
      for (const auto& event : undo.input.events)
        assert(event.code == ui::VKEY_Z && event.flags == ui::EF_CONTROL_DOWN);
    }
  }
}

void ClipboardSelectionAndLateReplies() {
  NativeKeyboard k;
  auto* board=ui::Clipboard::GetForCurrentThread();
  auto& history=k.web_.context.clipboard;
  k.target_->committed=std::u16string(40000,u'x')+u"浏览器";
  k.target_->selected=gfx::Range(40003,40000);
  k.LocalAction("copy");
  assert(board->text==u"浏览器" && history.entries().front()==board->text);
  board->on_write=[&] { k.target_->selected=gfx::Range(3,0); };
  k.LocalAction("cut");
  assert(k.target_->deleted_before==-1);
  board->on_write={};
  k.LocalAction("cut");
  assert(k.target_->deleted_before==0 && board->text==u"xxx");

  auto shown_revision=history.revision();
  k.LocalAction("clipboard");
  assert(k.view.history_shown==1 && history.revision()==shown_revision);
  history.Copy(u"different");
  k.LocalAction("clipboard:"+std::to_string(k.clipboard_page_epoch_)+":"+std::to_string(shown_revision)+":0");
  assert(k.target_->inserts.empty());

  board->delayed=true;
  auto reply=[&](std::u16string text){auto cb=std::move(board->reply);assert(cb);cb(text);};
  k.ProbeLocalClipboard(true);
  assert(k.clipboard_has_text_ && history.entries().front()==u"different");
  board->text.clear();++board->sequence;k.PollLocal();
  assert(!k.clipboard_has_text_ && !history.empty());
  k.LocalAction("paste");
  k.target_->selected=gfx::Range(1);
  reply(u"old caret");
  assert(k.target_->inserts.empty());
  k.LocalAction("clipboard-close");
  k.LocalAction("clipboard");
  k.LocalAction("clipboard-close");
  const auto shown=k.view.history_shown;
  reply(u"old popup");
  assert(k.view.history_shown==shown && !k.clipboard_page_open_);
  k.LocalAction("clipboard");auto old_page=std::move(board->reply);
  const auto old_epoch=k.clipboard_page_epoch_;
  k.LocalAction("clipboard-close");k.LocalAction("clipboard");
  const auto new_shown=k.view.history_shown;
  assert(k.clipboard_page_epoch_>old_epoch);
  old_page(u"closed page");
  assert(k.view.history_shown==new_shown && history.entries().front()==u"different");
  k.LocalAction("clipboard-close");
  k.LocalAction("paste");
  k.target_->type=ui::TEXT_INPUT_TYPE_PASSWORD;
  reply(u"sensitive");
  assert(k.target_->inserts.empty() && history.entries().front()==u"different");
  *board={};
}

void ClipboardFormatChangesWithoutReading() {
  NativeKeyboard k;
  auto& history=k.web_.context.clipboard;
  auto* board=ui::Clipboard::GetForCurrentThread();
  board->text=u"new from page";
  for (int i=0;i<50;++i) k.PollLocal();
  if(k.local_refresh_timer_.IsRunning())k.local_refresh_timer_.Fire();
  assert(board->probes==1 && board->reads==0 && k.view.state.can_paste && history.empty());
  board->text.clear();++board->sequence;
  k.PollLocal();if(k.local_refresh_timer_.IsRunning())k.local_refresh_timer_.Fire();
  assert(!k.view.state.can_paste && board->probes==2 && board->reads==0);
  board->delay_formats=true;board->text=u"sensitive";++board->sequence;
  k.PollLocal();
  ++board->sequence;k.PollLocal();
  assert(board->format_replies.size()==2);
  board->format_replies.back()({ui::kMimeTypePlainText16});board->format_replies.front()({});
  k.PollLocal();assert(k.view.state.can_paste && board->reads==0);
  board->confidential=true;
  k.LocalAction("clipboard");assert(k.view.history_shown==1 && history.empty());
  k.LocalAction("paste");assert(k.target_->committed==u"seedsensitive" && history.empty());
  board->delayed=true;
  k.LocalAction("paste");
  ++board->sequence;board->reply(u"stale");
  assert(k.target_->inserts.size()==1 && history.empty());
  *board={};
  for (bool replace_target:{false,true}) {
    NativeKeyboard changed;
    changed.web_.constraint.max_length=32;
    changed.target_->on_get_range=[&] {
      if (replace_target) changed.id_="next";
      else changed.target_->selected=gfx::Range(0);
    };
    board->text=u"stale";
    changed.LocalAction("paste");
    assert(changed.target_->inserts.empty());
  }
  *board={};
}

void ClipboardHistoryDuringComposition() {
  for (int layout:{0,2}) for (bool fits:{false,true}) {
    NativeKeyboard k;k.local_layout_=layout;
    auto* board=ui::Clipboard::GetForCurrentThread();
    board->text=u"abc";
    const std::string raw=layout==0?"ni":"64";
    Type(k,raw);
    k.local_query_timer_.Fire();
    k.LocalAction("clipboard");
    assert(k.view.history_open && k.view.history_revision==k.web_.context.clipboard.revision() &&
           k.local_preedit_==raw && k.target_->inserts.empty());
    k.web_.constraint.max_length=fits?9:8;
    k.target_->surrounding_includes_composition=true;
    auto& history=k.web_.context.clipboard;
    k.LocalAction("clipboard:"+std::to_string(k.clipboard_page_epoch_)+":"+std::to_string(history.revision())+":0");
    k.pinyin_.Reply(0,Candidate("late",2));
    if (fits) {
      assert(k.target_->inserts==std::vector<std::u16string>{base::UTF8ToUTF16(raw)+u"abc"} &&
             k.local_preedit_.empty() && k.view.state.candidates.empty());
    } else {
      assert(k.target_->inserts.empty() && k.local_preedit_==raw && !k.view.state.candidates.empty());
    }
    assert(k.finishes.empty() && k.local_learned_.empty());
    *board={};
  }
}

void NativeKeysRestoreOnlyRealFieldFocusAndSelection() {
  for (bool address : {false, true}) {
    for (const gfx::Range selection : {gfx::Range(1), gfx::Range(4, 1), gfx::Range(1, 4)}) {
      NativeKeyboard k;
      k.address_target_ = address; k.editor_target_ = !address;
      auto* field = static_cast<views::Textfield*>(k.target_.get());
      field->committed = u"A\U0001f600BC";
      field->focused = false;
      field->selected = selection;
      field->on_focus = [&] { field->selected = gfx::Range(0, field->committed.size()); };
      k.input.on_dispatch = [&](const ui::KeyEvent&) {
        assert(field->HasFocus() && field->GetSelectedRange() == selection);
      };
      for (int i = 0; i < 4; ++i) k.LocalAction("backspace");
      assert(field->focus_requests == 1 && field->selection_restores == 1);
      assert(k.input.events.size() == 8 && k.refreshes == 0);
      k.local_refresh_timer_.Fire();assert(k.refreshes==1);
      for (const auto& event : k.input.events) assert(event.code == ui::VKEY_BACK);
      assert(field->inserts.empty() && field->selections.empty());
      assert(field->committed == u"A\U0001f600BC");
      // This fixture proves native dispatch/focus boundaries, not deletion
      // semantics. Grapheme deletion remains entirely in Chromium's engine.
    }
    for (const std::string action : {"left", "right", "undo"}) {
      NativeKeyboard k;
      k.address_target_ = address; k.editor_target_ = !address;
      auto* field = static_cast<views::Textfield*>(k.target_.get());
      field->focused = false;
      k.LocalAction(action);
      assert(field->focus_requests == 1 && field->selection_restores == 0);
      assert(k.input.events.size() == 2);
    }
  }
}

void CaptureTracePrecedesInactiveWidgetGuard() {
  const char* prior = std::getenv("CHROMIUM_CAPTURE_SOCKET");
  const auto saved = prior ? std::optional<std::string>(prior) : std::nullopt;
  unsetenv("CHROMIUM_CAPTURE_SOCKET");
  NativeKeyboard k; k.address_target_ = true; k.widget.active = false;
  auto* field = static_cast<views::Textfield*>(k.target_.get());
  field->focused = false; field->committed = u"private field contents";
  capture_logs.clear();
  k.LocalKey(ui::VKEY_BACK);
  assert(capture_logs.empty());
  setenv("CHROMIUM_CAPTURE_SOCKET", "fixture", 1);
  k.LocalKey(ui::VKEY_BACK);
  assert(capture_logs == std::vector<std::string>{"Pen local key native=1 active=0 focus=0"});
  assert(field->focus_requests == 0 && k.input.events.empty());
  if (saved) setenv("CHROMIUM_CAPTURE_SOCKET", saved->c_str(), 1);
  else unsetenv("CHROMIUM_CAPTURE_SOCKET");
}

void NativeFocusRepairCannotActivateOrUseInvalidOwner() {
  for (int failure = 0; failure < 9; ++failure) {
    NativeKeyboard k; k.address_target_ = true;
    auto old = k.target_;
    auto* field = static_cast<views::Textfield*>(old.get());
    field->focused = false;
    if (failure == 0) k.widget.active = false;
    if (failure == 1) field->focus_succeeds = false;
    if (failure == 2) field->on_focus = [&] { k.id_ = "replacement"; };
    if (failure == 3) field->on_focus = [&] { k.current_target = false; };
    if (failure == 4) field->on_focus = [&] { k.target_ = std::make_shared<views::Textfield>(); };
    if (failure == 5) field->on_focus = [&] { k.widget.active = false; };
    if (failure == 6) field->on_focus = [&] { k.local_open_ = false; };
    if (failure == 7) field->selected = gfx::Range(size_t(-1));
    if (failure == 8) k.current_target = false;
    k.LocalKey(ui::VKEY_BACK);
    assert(k.input.events.empty() && k.refreshes == 0 && field->inserts.empty());
    assert(field->selection_restores == 0);
    assert(field->focus_requests == int(failure != 0 && failure != 7 && failure != 8));
  }
  for (int boundary = 0; boundary < 3; ++boundary) {
    NativeKeyboard k; k.editor_target_ = true;
    auto* field = static_cast<views::Textfield*>(k.target_.get());
    field->selected = gfx::Range(3, 1);
    field->focused = false;
    field->on_focus = [&] { field->selected = gfx::Range(0); };
    field->on_restore = [&] {
      if (boundary == 0) k.id_ = "replacement";
      if (boundary == 1) field->focused = false;
      if (boundary == 2) k.widget.active = false;
    };
    k.LocalKey(ui::VKEY_BACK);
    assert(field->selection_restores == 1 && k.input.events.empty() && k.refreshes == 0);
  }
  for (bool released : {false, true}) for (int boundary = 0; boundary < 3; ++boundary) {
    NativeKeyboard k; k.editor_target_ = true;
    auto* field = static_cast<views::Textfield*>(k.target_.get());
    k.input.on_dispatch = [&](const ui::KeyEvent& event) {
      if ((event.type == ui::EventType::kKeyReleased) != released) return;
      if (boundary == 0) k.id_ = "replacement";
      if (boundary == 1) field->focused = false;
      if (boundary == 2) k.widget.active = false;
    };
    k.LocalKey(ui::VKEY_BACK);
    assert(k.input.events.size() == (released ? 2u : 1u) && k.refreshes == 0);
  }
}

void NativeSelectAllUsesRangeWithoutKeyFocus() {
  for (bool address : {false, true}) for (const std::u16string text : {u"", u"A\U0001f600BC"}) {
    NativeKeyboard k;
    k.address_target_ = address; k.editor_target_ = !address;
    auto* field = static_cast<views::Textfield*>(k.target_.get());
    field->committed = text; field->focused = false;
    k.LocalAction("select_all");
    assert(field->selections == std::vector<gfx::Range>{gfx::Range(0, text.size())});
    assert(field->GetSelectedRange() == gfx::Range(0, text.size()));
    assert(k.input.events.empty() && field->focus_requests == 0 && field->inserts.empty());
    assert(field->committed == text && k.refreshes == 1);
  }
  for (int failure = 0; failure < 5; ++failure) {
    NativeKeyboard k; k.address_target_ = true;
    auto* field = static_cast<views::Textfield*>(k.target_.get());
    if (failure == 0) k.widget.active = false;
    if (failure == 1) field->range_readable = false;
    if (failure == 2) field->on_get_range = [&] { k.id_ = "replacement"; };
    if (failure == 3) field->on_get_range = [&] { k.current_target = false; };
    if (failure == 4) field->on_get_range = [&] { k.widget.active = false; };
    k.LocalAction("select_all");
    assert(field->selections.empty() && field->inserts.empty() && k.input.events.empty());
    assert(field->focus_requests == 0);
  }
}

void WebRouteAndPasswordMetadataRemainPrivate() {
  for (const std::string action : {"select_all", "backspace", "left", "right"}) {
    NativeKeyboard web;
    auto* field = static_cast<views::Textfield*>(web.target_.get());
    field->focused = false;
    web.widget.active = false;
    web.LocalAction(action);
    assert(web.input.events.size() == 2 && field->focus_requests == 0 && field->selections.empty());
  }
  for (const std::string action : {"backspace", "select_all"}) {
    NativeKeyboard password; password.editor_target_ = true; password.readable = false;
    auto* field = static_cast<views::Textfield*>(password.target_.get());
    field->type = ui::TEXT_INPUT_TYPE_PASSWORD;
    field->selection_readable = field->range_readable = false;
    field->focused = false; field->selected = gfx::Range(3, 1);
    field->on_focus = [&] { field->selected = gfx::Range(0); };
    password.LocalAction(action);
    assert(password.local_password_ && password.local_text_.value().empty());
    assert(password.text_reads==0);
    assert(field->GetSelectedRange() == gfx::Range(3, 1));
    assert(field->focus_requests == 1 && field->selection_restores == 1);
    assert(password.input.events.size() == 2 && field->selections.empty() && field->inserts.empty());
  }
}

void PendingRepliesCannotCrossLayouts() {
  NativeKeyboard k;
  Type(k, "ni");
  k.local_query_timer_.Fire();
  assert(k.local_query_busy_ && k.pinyin_.jobs.size() == 1);
  k.LocalAction("layout:1");
  k.pinyin_.Reply(0, Candidate("old", 2));
  assert(!k.local_query_busy_ && k.local_candidates_.candidates.empty());
  assert(!k.local_query_timer_.IsRunning() && k.target_->committed == u"seed");
  k.LocalAction("layout:0");
  k.local_query_timer_.Fire();
  const auto previous_action = CandidateAction(k);
  k.LocalAction("layout:2");
  Type(k, "64");
  assert(k.local_query_busy_ && !k.local_query_timer_.IsRunning());
  k.pinyin_.Reply(1, Candidate("wrong-layout", 2));
  assert(k.local_candidates_.candidates.empty() && k.local_query_busy_);
  assert(k.local_preedit_ == "64" && !k.local_query_timer_.IsRunning());
  assert(k.pinyin_.jobs.size()==3);
  k.pinyin_.Reply(2, Candidate("\u4f60", 2));
  assert(k.pinyin_.jobs.back().raw == "64" && k.pinyin_.jobs.back().nine_key);
  assert(k.pinyin_.jobs.back().correction && k.pinyin_.jobs.back().fixed.empty());
  k.LocalAction(previous_action);
  assert(k.target_->inserts.empty() && k.local_preedit_ == "64");
  k.LocalAction(CandidateAction(k));
  assert(k.target_->inserts == std::vector<std::u16string>{u"\u4f60"});
}

void ShiftAndChineseUppercase() {
  for (int layout : {0, 1, 2}) {
    NativeKeyboard k;
    k.local_layout_ = layout;
    base::now_ms = 10000;
    k.LocalAction("shift");
    k.LocalAction("text:,");
    assert(k.local_modes_.shift == 1);  // Punctuation does not consume one-shot shift.
    k.LocalAction("text:a");
    assert(k.target_->inserts.back() == u"A" && k.local_modes_.shift == 0);
    assert(k.local_preedit_.empty() && !k.local_query_timer_.IsRunning());
    k.LocalAction("shift");
    base::now_ms += 399;
    k.LocalAction("shift");
    assert(k.local_modes_.shift == 2);
    Type(k, "bc");
    assert(k.target_->inserts.back() == u"C" && k.local_modes_.shift == 2);
    k.LocalAction("shift");
    assert(k.local_modes_.shift == 0);
    k.LocalAction("text:D");
    if (layout == 0) assert(k.local_preedit_ == "d");
    else assert(k.target_->inserts.back() == u"d");
  }
  NativeKeyboard k;
  Type(k, "ni");
  k.LocalAction("shift");
  k.LocalAction("text:a");
  assert(k.target_->inserts.back() == u"niA" && k.local_preedit_.empty());
}

void PagesAndPunctuation() {
  for (int layout : {0, 1, 2}) {
    NativeKeyboard k;
    k.local_layout_ = layout;
    k.LocalAction("numbers");
    assert(k.local_page_ == 1);
    k.LocalAction("text:1");
    k.LocalAction("symbols");
    assert(k.local_page_ == 2);
    k.LocalAction("symbols");
    assert(k.local_page_ == 1);  // Symbol page's 123 returns to numbers.
    k.LocalAction("symbols");
    k.LocalAction("numbers");  // ABC from symbols.
    assert(k.local_page_ == 0 && k.local_layout_ == layout);
    k.LocalAction("numbers");
    assert(k.local_page_ == 1);
    k.LocalAction("numbers");  // ABC from numbers.
    assert(k.local_page_ == 0);
    assert(k.target_->inserts == std::vector<std::u16string>{u"1"});
    assert(k.local_preedit_.empty());
    const std::string keys[] = {",", ".", "?", "!", ":", ";", "(", ")", "[", "]"};
    const std::u16string mapped[] = {u"\uff0c", u"\u3002", u"\uff1f", u"\uff01", u"\uff1a",
                                     u"\uff1b", u"\uff08", u"\uff09", u"\u3010", u"\u3011"};
    for (size_t i = 0; i < std::size(keys); ++i) {
      k.LocalAction("text:" + keys[i]);
      assert(k.target_->inserts.back() == (layout == 1 ? base::UTF8ToUTF16(keys[i]) : mapped[i]));
    }
  }
  NativeKeyboard k;
  Type(k, "ni");
  k.LocalAction("text:,");
  assert(k.target_->inserts.back() == u"ni\uff0c");
}

void NoCandidateKeepsRawAndEnterUsesRaw() {
  for (int layout : {0, 2}) {
    for (const std::string action : {"done", "space"}) {
      NativeKeyboard k;
      k.local_layout_ = layout;
      const std::string raw = layout == 0 ? "nihao" : "64426";
      Type(k, raw);
      k.LocalAction(action);  // Timer pending.
      assert(k.local_preedit_ == raw && k.target_->inserts.empty() && k.finishes.empty());
      assert(!k.local_query_timer_.IsRunning() && k.pinyin_.jobs.size()==1);
      k.LocalAction(action);  // Query in flight.
      assert(k.local_preedit_ == raw && k.target_->inserts.empty() && k.finishes.empty());
      k.pinyin_.Reply(0, {true, {}, {}, {}});
      k.LocalAction(action);  // Successful dictionary reply, no candidates.
      assert(k.local_preedit_ == raw && !k.local_status_.empty());
      assert(k.target_->inserts.empty() && k.finishes.empty());
      k.LocalAction("enter");
      assert(k.target_->inserts == std::vector<std::u16string>{base::UTF8ToUTF16(raw)});
      assert(k.local_preedit_.empty() && k.finishes.empty() && k.input.events.empty());
      k.LocalAction(action);
      if (action == "done") assert(k.finishes.size() == 1);
      else assert(k.target_->inserts.back() == u" ");
    }
    // Enter is an explicit raw escape even if a candidate query is in flight.
    NativeKeyboard k;
    k.local_layout_ = layout;
    Type(k, layout == 0 ? "ni" : "64");
    k.local_query_timer_.Fire();
    const auto raw = k.local_preedit_;
    k.LocalAction("enter");
    k.pinyin_.Reply(0, Candidate("late", 2));
    assert(k.target_->inserts.back() == base::UTF8ToUTF16(raw));
    assert(k.local_candidates_.candidates.empty() && k.local_preedit_.empty());
  }
}

void AcceptBeforeCandidateReply() {
  for (int layout : {0,2}) for (const auto* action : {"space","done"}) {
    const std::string raw=layout==0?"ni":"64";
    for (int phase=0;phase<3;++phase) {
      NativeKeyboard k;k.local_layout_=layout;
      Type(k,raw.substr(0,1));
      if (phase==2) k.local_query_timer_.Fire(); // Older word still in flight.
      Type(k,raw.substr(1));
      if (phase==1) k.local_query_timer_.Fire();
      k.LocalAction(action);
      k.LocalAction(action); // Same outstanding request, not a second commit.
      if (phase==2) {
        k.pinyin_.Reply(0,Candidate("old",1));
        assert(k.target_->inserts.empty() && k.pinyin_.jobs.size()==2);
      }
      k.pinyin_.Reply(k.pinyin_.jobs.size()-1,Candidate("你",2));
      assert(k.target_->inserts==std::vector<std::u16string>{u"你"});
      assert(k.local_preedit_.empty() && k.finishes.empty() && !k.local_default_revision_);
    }
    for (int cancel=0;cancel<7;++cancel) {
      NativeKeyboard k;k.local_layout_=layout;Type(k,raw);k.LocalAction(action);
      switch(cancel) {
        case 0:k.LocalAction("backspace");break;
        case 1:k.LocalAction("shift");break;
        case 2:k.widget.active=false;break;
        case 3:k.target_->selected=gfx::Range(0);break;
        case 4:k.id_="next";break;
        case 5:k.target_->type=ui::TEXT_INPUT_TYPE_PASSWORD;break;
        case 6:k.current_target=false;break;
      }
      k.pinyin_.Reply(0,Candidate("wrong",2));
      assert(k.target_->inserts.empty());
      if (cancel==6) {
        assert(k.finishes.size()==1 && k.finishes.front().first=="superseded");
      } else assert(k.finishes.empty());
    }
  }
}

void CandidateConsumptionAndGuards() {
  for (bool deferred : {false,true}) {
    NativeKeyboard limited;
    limited.web_.constraint.max_length=5; // Four committed UTF-16 units, one free.
    limited.target_->surrounding_includes_composition=true;
    Type(limited,"nihao");
    if (deferred) limited.LocalAction("space"); else limited.local_query_timer_.Fire();
    auto result=Candidate("你好",5);
    result.candidates.push_back({"你","ni",2,false});
    limited.pinyin_.Reply(0,std::move(result));
    if (!deferred) limited.LocalAction(CandidateAction(limited));
    assert(limited.local_preedit_=="nihao" && !limited.local_status_.empty() &&
        limited.target_->inserts.empty() && limited.local_learned_.empty());
    limited.LocalAction(CandidateAction(limited,1));
    assert(limited.target_->inserts==std::vector<std::u16string>{u"你"} &&
        limited.local_preedit_=="hao" && limited.local_learned_.size()==1);
  }
  for (const std::string action : {"candidate", "done", "space"}) {
    NativeKeyboard k;
    Type(k, "nihaoma");
    k.local_fixed_ = "ni'hao'ma";
    Resolve(k, Candidate("\u4f60\u597d", 5));  // Two Hanzi, five raw bytes.
    assert(k.pinyin_.jobs.back().raw == "nihaoma");
    assert(k.pinyin_.jobs.back().fixed == "ni'hao'ma" && !k.pinyin_.jobs.back().nine_key);
    k.LocalAction(action == "candidate" ? CandidateAction(k) : action);
    assert(k.target_->inserts == std::vector<std::u16string>{u"\u4f60\u597d"});
    assert(k.local_preedit_ == "ma" && k.local_fixed_ == "ma");
    assert(k.target_->composition == u"ma" && k.finishes.empty());
    assert(k.local_learned_.size() == 1 && k.pinyin_.learned.empty());
    Resolve(k, Candidate("\u5417", 2));
    k.LocalAction(CandidateAction(k));
    assert(k.local_preedit_.empty() && k.local_fixed_.empty());
    k.LocalAction("layout:1");
    k.LocalAction("layout:0");
    assert(k.local_preedit_.empty());  // Consumed parked slot cannot resurrect.
  }
  for (size_t consumed : {size_t{0}, size_t{3}}) {
    NativeKeyboard k;
    Type(k, "ni");
    Resolve(k, Candidate("bad", consumed));
    k.LocalAction(CandidateAction(k));
    assert(k.target_->inserts.empty() && k.local_preedit_ == "ni");
  }
  NativeKeyboard t9;
  t9.local_layout_ = 2;
  Type(t9, "6442662");
  t9.local_fixed_ = "ni'hao'ma";
  Resolve(t9, Candidate("\u4f60\u597d", 5));
  t9.LocalAction(CandidateAction(t9));
  assert(t9.target_->inserts.back() == u"\u4f60\u597d");
  assert(t9.local_preedit_ == "62" && t9.local_fixed_ == "ma");
  Resolve(t9);
  assert(t9.pinyin_.jobs.back().raw == "62" && t9.pinyin_.jobs.back().fixed == "ma");
  NativeKeyboard k;
  Type(k, "ni");
  k.local_candidates_ = Candidate("pending", 2);
  k.LocalAction(CandidateAction(k));
  assert(k.target_->inserts.empty());  // Timer guard.
  k.local_query_timer_.Fire();
  k.LocalAction(CandidateAction(k));
  assert(k.target_->inserts.empty());  // Busy guard.
  k.pinyin_.Reply(0, Candidate("\u4f60", 2));
  k.LocalAction(CandidateAction(k, 1));
  assert(k.target_->inserts.empty());  // Index guard.
  k.current_target = false;
  k.LocalAction(CandidateAction(k));
  assert(k.target_->inserts.empty());  // Focus guard.
}

void ExactFilteringAndDelete() {
  NativeKeyboard k;
  k.local_layout_ = 2;
  Type(k, "64426");
  Resolve(k, {true, {}, {}, {"ni", "mi"}});
  const auto stale = ExactAction(k, "0");
  k.LocalAction(ExactAction(k, "2"));
  assert(k.local_fixed_.empty() && !k.local_query_timer_.IsRunning());
  k.LocalAction(ExactAction(k, "0"));
  assert(k.local_fixed_ == "ni" && k.local_preedit_ == "64426");
  Resolve(k, {true, {}, {}, {"hao"}});
  k.LocalAction(stale);
  assert(k.local_fixed_ == "ni");
  assert(k.pinyin_.jobs.back().fixed == "ni");
  k.LocalAction(ExactAction(k, "0"));
  assert(k.local_fixed_ == "ni'hao");
  Resolve(k);
  k.LocalAction(ExactAction(k, "all"));
  assert(k.local_fixed_.empty() && k.local_preedit_ == "64426");
  Resolve(k);
  assert(k.pinyin_.jobs.back().fixed.empty());
  k.local_fixed_ = "ni'hao";
  k.LocalAction("backspace");
  assert(k.local_preedit_ == "6442" && k.local_fixed_.empty() && k.input.events.empty());
  for (int i = 0; i < 4; ++i) k.LocalAction("backspace");
  assert(k.local_preedit_.empty() && !k.local_composing_);
  assert(k.target_->composition.empty() && !k.local_query_timer_.IsRunning());
  assert(k.target_->inserts.empty() && k.target_->committed == u"seed");

  // Empty native delete does not break rapid globe cycling; a real native
  // content change does. The dispatch hook supplies that platform outcome.
  for (bool changed : {false, true}) {
    NativeKeyboard empty;
    empty.target_->committed.clear();
    empty.LocalAction("language");
    assert(empty.local_layout_ == 1);
    empty.input.on_dispatch = [&](const ui::KeyEvent& event) {
      if (changed && event.type == ui::EventType::kKeyPressed)
        empty.target_->committed = u"native-edit";
    };
    empty.LocalAction("backspace");
    assert(empty.input.events.size() == 2);
    assert(empty.input.events[0].code == ui::VKEY_BACK);
    assert(empty.input.events[0].type == ui::EventType::kKeyPressed);
    assert(empty.input.events[1].type == ui::EventType::kKeyReleased);
    empty.LocalAction("language");
    assert(empty.local_layout_ == (changed ? 0 : 2));
  }
}

void PendingExactNeverCommitsRaw(bool busy) {
  NativeKeyboard k;
  k.local_layout_ = 2;
  Type(k, "64426");
  Resolve(k, {true, {}, {}, {"ni"}});
  const auto old_action = ExactAction(k, "0");
  k.LocalAction(old_action);
  assert(k.local_fixed_ == "ni" && k.local_query_timer_.IsRunning());
  if (busy) k.local_query_timer_.Fire();
  const auto revision = k.local_revision_;
  k.LocalAction(old_action);
  // An unavailable/stale filter must be a no-op, not a raw commit through the
  // generic command fallthrough. Keep this assertion if production regresses.
  assert(k.target_->inserts.empty());
  assert(k.local_preedit_ == "64426" && k.local_fixed_ == "ni");
  assert(k.local_revision_ == revision);
}
void PendingExactTimer() { PendingExactNeverCommitsRaw(false); }
void PendingExactBusy() { PendingExactNeverCommitsRaw(true); }

void StaleExactAfterZh26Restore() {
  // Check all three query phases, so layout guarding cannot accidentally rely
  // on only the timer/busy guards or a stale revision comparison.
  for (int phase : {0, 1, 2}) {
    NativeKeyboard k;
    Type(k, "nihao");
    k.local_fixed_ = "ni'hao";
    k.LocalAction("layout:2");
    Type(k, "64426");
    Resolve(k, {true, {}, {}, {"ni"}});
    const auto old_index = ExactAction(k, "0");
    const auto old_all = ExactAction(k, "all");
    k.LocalAction(old_index);
    k.LocalAction("layout:1");
    k.LocalAction("layout:0");
    assert(k.local_preedit_ == "nihao" && k.local_fixed_ == "ni'hao");
    assert(k.target_->composition == u"nihao" && k.local_modes_.HasParked());
    if (phase != 0) k.local_query_timer_.Fire();
    if (phase == 2) k.pinyin_.Reply(k.pinyin_.jobs.size() - 1, Candidate("\u4f60\u597d", 5));
    const auto before = ActionSnapshot(k);
    for (const auto& action : {old_index, old_all, ExactAction(k, "0"), ExactAction(k, "all")}) {
      k.LocalAction(action);
      assert(k.target_->inserts.empty());
      assert(ActionSnapshot(k) == before);
    }
    k.LocalAction("layout:2");
    assert(k.local_preedit_ == "64426" && k.local_fixed_ == "ni");
    k.LocalAction("layout:0");
    assert(k.local_preedit_ == "nihao" && k.local_fixed_ == "ni'hao");
    assert(k.target_->committed == u"seed" && k.target_->inserts.empty());
  }
}

void UnknownActionsHaveNoSideEffects() {
  const std::string unknown[] = {
      "", "unknown", "Space", " done", "done ", "cancel:unexpected", "done:unexpected",
      "language:unexpected", "shift:unexpected", "backspace:unexpected", "space:unexpected",
      "enter:unexpected", "left:unexpected", "right:unexpected", "undo:unexpected",
      "select_all:unexpected", "copy:unexpected", "cut:unexpected", "paste:unexpected",
      "numbers:unexpected", "symbols:unexpected", "official:unexpected", "text", "candidate", "exact", "layout",
      "textual:a", "candidatex:1:0", "exactly:1:all", "layouts:2", "TEXT:a",
      std::string("enter\0ignored", 13),
  };
  for (int layout : {0, 1, 2}) {
    for (int phase : {0, 1, 2}) {
      if (layout == 1 && phase != 0) continue;  // English has no active raw query.
      NativeKeyboard k;
      Type(k, "nihao");
      k.local_fixed_ = "ni'hao";
      k.LocalAction("layout:2");
      Type(k, "64426");
      k.local_fixed_ = "ni";
      k.LocalAction("layout:1");
      if (layout != 1) k.LocalAction("layout:" + std::to_string(layout));
      if (phase != 0) k.local_query_timer_.Fire();
      if (phase == 2) k.pinyin_.Reply(k.pinyin_.jobs.size() - 1, Candidate("\u4f60\u597d", 5));
      k.LocalAction("shift");
      k.local_status_ = u"keep-status";
      k.local_text_.Update(u"keep-visible-text");
      k.web_.context.clipboard.Copy(u"clipboard");
      k.local_learned_.push_back({"learned", "ni", 2, false});
      int remembers = 0;
      k.local_remember_chinese_.function = [&](int) { ++remembers; };
      const auto before = ActionSnapshot(k);
      for (const auto& action : unknown) {
        k.LocalAction(action);
        assert(k.target_->inserts.empty() && remembers == 0);
        assert(ActionSnapshot(k) == before);
      }
      // Also observe the hidden parked buffers and globe chain via real actions.
      if (layout == 1) {
        k.LocalAction("language");
        assert(k.local_layout_ == 2 && k.local_preedit_ == "64426");
        for (const auto& action : unknown) k.LocalAction(action);
        k.LocalAction("language");
        assert(k.local_layout_ == 0);  // Unknown input did not break rapid cycling.
      }
      k.LocalAction("layout:0");
      assert(k.local_preedit_ == "nihao" && k.local_fixed_ == "ni'hao");
      k.LocalAction("layout:2");
      assert(k.local_preedit_ == "64426" && k.local_fixed_ == "ni");
      assert(k.target_->committed == u"seed" && k.target_->inserts.empty());
    }
  }
}

void PasswordDiscardsBothParkedSlots() {
  for (int sensitive : {0, int{ui::TEXT_INPUT_FLAG_HAS_BEEN_PASSWORD},
                          int{ui::TEXT_INPUT_FLAG_HAS_BEEN_CUSTOM_PASSWORD}}) {
    NativeKeyboard k;
    Type(k, "ni");
    k.LocalAction("layout:2");
    Type(k, "64");
    k.local_fixed_ = "ni";
    k.LocalAction("layout:1");
    assert(k.local_modes_.HasParked());
    k.LocalAction("layout:0");
    k.local_query_timer_.Fire();
    k.local_learned_.push_back({"private", "ni", 2, false});
    k.local_text_.Update(u"old-visible-text");
    if (sensitive) k.target_->flags = sensitive;
    else k.target_->type = ui::TEXT_INPUT_TYPE_PASSWORD;
    k.LocalAction("layout:2");
    assert(k.local_password_ && !k.local_learning_ && k.local_layout_ == 1 && k.local_page_ == 0);
    assert(k.local_preedit_.empty() && k.local_fixed_.empty() && !k.local_modes_.HasParked());
    assert(k.local_learned_.empty() && k.local_text_.value().empty() && k.local_modes_.shift == 0);
    assert(!k.local_composing_ && k.target_->composition.empty());
    assert(!k.local_query_timer_.IsRunning() && k.target_->inserts.empty());
    k.pinyin_.Reply(0, Candidate("secret-old-reply", 2));
    assert(k.local_candidates_.candidates.empty() && !k.local_query_timer_.IsRunning());
    // Revealing the field cannot undo the session's sticky privacy policy.
    k.target_->type = ui::TEXT_INPUT_TYPE_TEXT;
    k.target_->flags = 0;
    for (const std::string action : {"language", "layout:0", "layout:2"}) {
      k.LocalAction(action);
      assert(k.local_layout_ == 1 && !k.local_modes_.HasParked());
    }
    k.LocalAction("text:a");
    k.LocalAction("text:,");
    assert(k.target_->committed == u"seeda," && k.local_preedit_.empty());
    assert(k.local_candidates_.candidates.empty() && k.pinyin_.learned.empty());
    // Inspect emptied helper slots without bypassing the production password gate.
    int layout = 1, page = 0;
    std::string raw, fixed;
    for (int next : {0, 2}) {
      k.local_modes_.Switch(layout, page, raw, fixed, next);
      assert(raw.empty() && fixed.empty());
    }
  }
}

void ReentrantSessionChangeStopsRestore() {
  NativeKeyboard k;
  Type(k, "ni");
  k.target_->on_clear = [&] { k.id_ = "replacement"; };
  k.target_->events.clear();
  k.LocalAction("layout:1");
  assert(k.target_->events == std::vector<std::string>{"clear"});
  assert(k.target_->inserts.empty());
  NativeKeyboard candidate;
  Type(candidate, "nihao");
  Resolve(candidate, Candidate("\u4f60", 2));
  candidate.target_->on_insert = [&] { candidate.id_ = "replacement"; };
  candidate.LocalAction(CandidateAction(candidate));
  assert(candidate.local_preedit_.empty() && candidate.local_learned_.empty());
  assert(!candidate.local_query_timer_.IsRunning());
}

void SeedSnapshot(NativeKeyboard& keyboard) {
  std::u16string value;
  assert(keyboard.ReadText(&value));
  keyboard.local_text_.Update(std::move(value));
}

void SelectionCommitsRawAndAppliesSameTap() {
  for (bool inline_composition : {false, true}) {
    for (int layout : {0, 2}) {
      for (int phase : {0, 1, 2}) {
        for (const gfx::Range selection : {gfx::Range(1), gfx::Range(1, 3), gfx::Range(3, 1)}) {
          NativeKeyboard k;
          k.local_layout_ = layout;
          k.target_->can_compose = inline_composition;
          k.target_->surrounding_includes_composition = inline_composition;
          const std::string raw = layout == 0 ? "ni" : "64";
          Type(k, raw);
          if (phase == 1) k.local_query_timer_.Fire();
          if (phase == 2) Resolve(k, Candidate("unused", 2));
          SeedSnapshot(k);
          k.target_->events.clear();
          k.LocalSelect(selection);
          assert(k.target_->committed == u"seed" + base::UTF8ToUTF16(raw));
          assert(k.target_->events == std::vector<std::string>({"insert:" + raw, "select"}));
          assert(k.target_->selections == std::vector<gfx::Range>{selection});
          assert(k.local_preedit_.empty() && k.local_fixed_.empty() && !k.local_composing_);
          assert(k.local_learned_.empty() && k.pinyin_.learned.empty());
          assert(!k.local_query_timer_.IsRunning());
          if (phase == 1) {
            k.pinyin_.Reply(0, Candidate("late", 2));
            assert(k.local_candidates_.candidates.empty());
            assert(k.target_->selections == std::vector<gfx::Range>{selection});
          }
        }
      }
    }
  }
  NativeKeyboard k;
  k.target_->surrounding_includes_composition = true;
  Type(k, "ni");
  SeedSnapshot(k);
  k.LocalSelect(gfx::Range(5));  // A caret inside the visible inline composition.
  assert(k.target_->selections == std::vector<gfx::Range>{gfx::Range(5)});
  assert(k.target_->committed == u"seedni");
}

void SelectionRejectsStaleInvalidAndPrivateSnapshots() {
  for (int invalid : {0, 1, 2, 3, 4, 5}) {
    NativeKeyboard k;
    k.target_->committed = u"a\U0001f600b";
    Type(k, "ni");
    SeedSnapshot(k);
    gfx::Range selection(0, 1);
    if (invalid == 0) selection = gfx::Range(size_t(-1));
    if (invalid == 1) selection = gfx::Range(0, 5);
    if (invalid == 2) selection = gfx::Range(2, 3);  // Split a surrogate pair.
    if (invalid == 3) k.local_text_.Update(u"stale");
    if (invalid == 4) k.readable = false;
    if (invalid == 5) k.target_->type = ui::TEXT_INPUT_TYPE_PASSWORD;
    k.LocalSelect(selection);
    assert(k.target_->inserts.empty() && k.target_->selections.empty());
  }
  NativeKeyboard k;
  k.target_->committed = u"a\U0001f600b";
  SeedSnapshot(k);
  k.LocalSelect(gfx::Range(1, 3));
  assert(k.target_->inserts.empty());
  assert(k.target_->selections == std::vector<gfx::Range>{gfx::Range(1, 3)});
}

void SelectionStopsAfterReentrantCommit() {
  for (bool changed_session : {false, true}) {
    NativeKeyboard k;
    Type(k, "ni");
    SeedSnapshot(k);
    k.target_->on_insert = [&] {
      if (changed_session) k.id_ = "replacement";
      else k.current_target = false;
    };
    k.LocalSelect(gfx::Range(1, 3));
    assert(k.target_->inserts == std::vector<std::u16string>{u"ni"});
    assert(k.target_->selections.empty());
  }
  NativeKeyboard k;
  SeedSnapshot(k);
  k.target_->on_select = [&] { k.id_ = "replacement"; };
  k.LocalSelect(gfx::Range(1));
  assert(k.target_->selections.size() == 1 && k.refreshes == 0);
}
void SelectionAfterCompositionKeepsNativeAcknowledgment() {
  NativeKeyboard k;
  k.target_->surrounding_includes_composition = true;
  k.target_->selection_delayed = true;
  k.target_->selected = gfx::Range(4);
  Type(k, "ni");
  const gfx::Range requested(6, 2);  // Reversed, crossing the inline composition.
  k.LocalSelect(requested);
  assert(k.target_->committed == u"seedni" && k.local_preedit_.empty());
  assert(k.target_->selections == std::vector<gfx::Range>{requested});
  assert(k.view.state.selection == gfx::Range(4));
  for (int tick = 0; tick < 10; ++tick) {
    base::now_ms += 100;
    k.PollLocal();
    assert(k.view.state.selection == gfx::Range(4));
  }
  assert(k.target_->selections.size() == 1);
  k.target_->selected = requested;  // Actual native acknowledgment, not intent.
  k.RefreshLocal();
  assert(k.view.state.selection == requested);
  for (int tick = 0; tick < 10; ++tick) {
    base::now_ms += 100;
    k.PollLocal();
    assert(k.view.state.selection == requested);
  }
  assert(k.target_->selections.size() == 1 && k.target_->committed == u"seedni");
}
void SelectionRejectsPostCommitTextMutation() {
  for (const auto& mutated : {std::u16string(u"s"), std::u16string(u"JIT!ni"),
                             std::u16string(u"s\U0001f600dni")}) {
    NativeKeyboard k;
    k.target_->surrounding_includes_composition = true;
    Type(k, "ni");
    k.target_->on_insert = [&] { k.target_->committed = mutated; };
    k.LocalSelect(gfx::Range(2, 5));
    assert(k.target_->inserts == std::vector<std::u16string>{u"ni"});
    assert(k.target_->committed == mutated && k.local_text_.value() == mutated);
    assert(k.target_->selections.empty());  // No stale range, no text rollback.
    k.PollLocal();
    assert(k.target_->selections.empty() && k.target_->committed == mutated);
  }
}
void FixedDeadlineAndLatestPending() {
  NativeKeyboard k;
  Type(k,"n");
  const auto starts=k.local_query_timer_.starts;
  base::now_ms+=10;Type(k,"i");base::now_ms+=10;Type(k,"h");
  assert(starts==1 && k.local_query_timer_.starts==1 && k.pinyin_.jobs.empty());
  k.local_query_timer_.Fire();
  assert(k.pinyin_.jobs.size()==1 && k.pinyin_.jobs[0].raw=="nih");
  const auto stale=CandidateAction(k);
  Type(k,"ao");
  for(int repeat=0;repeat<100;++repeat)k.QueryLocal();
  assert(k.local_query_pending_ && k.pinyin_.jobs.size()==1 && !k.local_query_timer_.IsRunning());
  k.pinyin_.Reply(0,Candidate("old",3));
  assert(k.local_candidates_.candidates.empty() && k.local_query_busy_ && !k.local_query_timer_.IsRunning());
  assert(k.pinyin_.jobs.size()==2 && k.pinyin_.jobs[1].raw=="nihao");
  Type(k,"ma");k.pinyin_.Reply(1,Candidate("stale",5));
  assert(k.pinyin_.jobs.size()==3 && k.pinyin_.jobs[2].raw=="nihaoma");
  k.pinyin_.Reply(2,Candidate("current",7));
  assert(!k.local_query_busy_ && !k.local_query_pending_ && k.local_candidates_.candidates[0].text=="current");
  k.LocalAction(stale);assert(k.target_->inserts.empty());
  assert(k.target_->composition==u"nihaoma");
}
void CapsBusyDoesNotReadTextOrQueueQueries() {
  NativeKeyboard k;Type(k,"ni");k.local_query_timer_.Fire();
  const auto reads=k.text_reads;
  base::now_ms+=40;k.LocalAction("shift");
  assert(k.view.state.shift && !k.view.state.shift_locked && k.view.state.busy);
  base::now_ms+=100;k.LocalAction("shift");
  assert(k.view.state.shift_locked && k.local_modes_.shift==2 && k.local_query_busy_);
  assert(k.text_reads==reads && k.pinyin_.jobs.size()==1 && k.local_query_timer_.starts==1);
  k.LocalAction("text:a");
  assert(k.target_->committed==u"seedniA" && k.local_modes_.shift==2);
  k.local_refresh_timer_.Fire();assert(!k.view.state.busy);
  k.pinyin_.Reply(0,Candidate("must-not-return",2));
  assert(k.local_candidates_.candidates.empty() && !k.local_query_busy_ && !k.local_query_pending_);
}
void IdleRefreshReadAndConversionBudget() {
  NativeKeyboard k;k.target_->committed=std::u16string(20000,u'x');
  k.local_preedit_="ni";
  for(int i=0;i<100;++i)k.local_candidates_.candidates.push_back({"candidate","ni",2,false});
  k.RefreshLocal();
  const auto initial_reads=k.text_reads,initial_conversions=base::utf16_conversions;
  for(int tick=0;tick<100;++tick){
    base::now_ms+=100;k.PollLocal();
    if(k.local_refresh_timer_.IsRunning())k.local_refresh_timer_.Fire();
  }
  assert(k.text_reads-initial_reads==20);
  assert(base::utf16_conversions==initial_conversions);
  assert(k.view.state.candidates.size()==100 && k.view.state.text.value().size()==20000);
  std::cout<<"PERF production refresh: 100 idle ticks, 20 full reads (baseline 100), 0 candidate UTF16 reconversions (baseline 10000); 20k UTF16 text/100 candidates\n";
}
void SnapshotAndReadBudget() {
  for (size_t units : {8, 4096, 16384, 32768}) {
    NativeKeyboard k;
    k.target_->committed.assign(units, u'x');
    k.RefreshLocal();
    const auto original = k.view.state.text;
    assert(original.value().size() == units && k.text_reads == 1);
    const auto shared = [&] {
      assert(&original.value() == &k.local_text_.value());
      assert(&original.value() == &k.local_state_->text.value());
      assert(&original.value() == &k.view.state.text.value());
      assert(k.view.state.text.revision() == original.revision());
    };
    for (int i = 0; i < 100; ++i) {
      k.target_->selected = gfx::Range(units - i % 5, i % 3);
      k.OnCaretBoundsChanged(k.target_.get());
      k.local_refresh_timer_.Fire();
      assert(k.view.state.selection == *k.target_->selected);
      k.local_dark_ = !k.local_dark_;
      ++k.local_revision_;
      k.local_candidates_dirty_ = true;
      k.RefreshLocalState(false);
      shared();
    }
    assert(k.text_reads == 1);
    const auto tick = [&] {
      base::now_ms += 100;
      k.PollLocal();
      if (k.local_refresh_timer_.IsRunning()) k.local_refresh_timer_.Fire();
    };
    for (int i = 0; i < 100; ++i) { tick(); shared(); }
    assert(k.text_reads == 7);  // 0.5, 1.5, 3.5, 5.5, 7.5, 9.5 seconds.
    k.target_->committed.back() = u'y';
    for (int i = 0; i < 14; ++i) { tick(); shared(); }
    tick();
    assert(k.text_reads == 8 && k.view.state.text.value().back() == u'y');
    assert(k.view.state.text.revision() == original.revision() + 1);
    k.target_->committed.front() = u'z';
    k.OnCaretBoundsChanged(k.target_.get());
    k.OnTextInputStateChanged(k.target_.get());
    k.OnCaretBoundsChanged(k.target_.get());
    k.local_refresh_timer_.Fire();
    assert(k.text_reads == 9 && k.view.state.text.value() == k.target_->committed);
    assert(k.view.state.text.revision() == original.revision() + 2);
    assert(original.value().front() == u'x' && original.value().back() == u'x');
    k.LocalSelect(gfx::Range(1));
    assert(k.text_reads == 10 && k.view.state.selection == gfx::Range(1));
    k.target_->committed.pop_back();
    k.OnCaretBoundsChanged(k.target_.get());
    k.local_refresh_timer_.Fire();
    assert(k.text_reads == 11 && k.view.state.text.value().size() == units - 1);
    k.clipboard_page_open_ = true;
    for (int i = 0; i < 100; ++i) tick();
    assert(k.text_reads == 11);
    std::cout << "PERF " << units << " UTF16: shared snapshot, 100 caret/style updates: "
              << "0 reads; 100 idle polls: 6 reads; 100 clipboard polls: 0 reads\n";
  }
}

void SelectionRechecksTargetAfterLiveRead() {
  for (int change = 0; change < 4; ++change) {
    NativeKeyboard k;
    k.RefreshLocal();
    const auto client = k.target_;
    k.on_read = [&] {
      if (change == 0) k.current_target = false;
      if (change == 1) k.id_ = "replaced";
      if (change == 2) k.target_ = std::make_shared<views::Textfield>();
      if (change == 3) client->flags = ui::TEXT_INPUT_FLAG_HAS_BEEN_PASSWORD;
    };
    k.LocalSelect(gfx::Range(1));
    assert(client->selections.empty() && k.target_->selections.empty());
  }
}

void DockedKeyboardDoesNotMirrorUnshownText() {
  NativeKeyboard k;k.phone_=true;k.local_layout_=1;
  const std::u16string original(20000,u'x');
  k.target_->committed=original;
  k.RefreshLocal();
  Type(k,std::string(50,'y'));
  for (int i=0;i<100;++i) {base::now_ms+=100;k.PollLocal();}
  k.input.on_dispatch=[&](const auto& key) {
    if (key.type==ui::EventType::kKeyPressed && key.code==ui::VKEY_BACK)
      k.target_->committed.pop_back();
  };
  for (int i=0;i<50;++i) k.LocalAction("backspace");
  std::cout<<"Docked mirror: "<<k.text_reads<<" full reads with 50 letters, 100 polls, 50 backspaces"<<std::endl;
  assert(k.target_->committed==original && k.text_reads==0 && k.view.state.text.value().empty());
  k.LocalSelect(gfx::Range(0)); // Hidden preview cannot move the real caret.
  assert(k.target_->selections.empty());
  k.LocalAction("layout:0");Type(k,"ni");
  assert(k.view.state.text.value()==original && k.view.state.selection.IsValid());
  Resolve(k,Candidate("你",2));k.LocalAction("space");
  if(k.local_refresh_timer_.IsRunning())k.local_refresh_timer_.Fire();
  assert(k.target_->committed==original+u"你" && k.view.state.text.value().empty());
  for (bool edit:{false,true}) {
    NativeKeyboard switching;switching.phone_=true;switching.LocalAction("language");
    assert(switching.local_layout_==1);
    switching.input.on_dispatch=[&](const auto& key) {
      if (edit && key.type==ui::EventType::kKeyPressed) switching.target_->committed.pop_back();
    };
    switching.LocalAction(edit?"backspace":"left");
    switching.LocalAction("language");
    assert(switching.local_layout_==(edit?0:2));
  }
}
void RealNotificationsAndSelectionStayAuthoritative() {
  NativeKeyboard k;k.RefreshLocal();
  k.target_->committed=u"JIT!";
  base::now_ms+=100;k.PollLocal();
  assert(k.local_text_.value()==u"seed");  // Poll cache is not an editing authority.
  k.LocalSelect(gfx::Range(1,3));
  assert(k.target_->selections.empty() && k.local_text_.value()==u"JIT!");
  k.target_->committed=u"next";k.RefreshLocal();
  assert(k.view.state.text.value()==u"next");  // Same-length notification is immediate.
  k.target_->selected=gfx::Range(3,1);base::now_ms+=10;k.PollLocal();
  assert(k.view.state.selection==gfx::Range(3,1));
  k.target_->committed=u"last";base::now_ms+=500;k.PollLocal();
  assert(k.view.state.text.value()!=u"last" && k.local_refresh_timer_.IsRunning());
  k.local_refresh_timer_.Fire();
  assert(k.view.state.text.value()==u"last");
  k.LocalSelect(gfx::Range(1,3));assert(k.target_->selections==std::vector<gfx::Range>{gfx::Range(1,3)});
}
void SensitiveReplyCannotPublishOrReadPrivateText() {
  NativeKeyboard k;Type(k,"ni");k.local_query_timer_.Fire();
  const auto reads=k.text_reads;
  k.target_->flags=ui::TEXT_INPUT_FLAG_HAS_BEEN_PASSWORD;
  k.pinyin_.Reply(0,Candidate("private-result",2));
  assert(k.local_password_ && !k.local_learning_ && k.local_preedit_.empty());
  assert(k.view.state.password && k.view.state.text.value().empty() && k.view.state.candidates.empty());
  assert(k.text_reads==reads && !k.local_query_pending_ && !k.local_query_timer_.IsRunning());
}
void ResultConversionAndRequestGates() {
  NativeKeyboard k;Type(k,"ni");k.local_query_timer_.Fire();
  k.id_="replacement";k.QueryLocal();
  k.pinyin_.Reply(0,Candidate("old-request",2));
  assert(k.local_candidates_.candidates.empty() && k.pinyin_.jobs.size()==2);
  k.pinyin_.Reply(1,Candidate("new-request",2));
  assert(k.view.state.candidates==std::vector<std::u16string>{u"new-request"});
  const auto conversions=base::utf16_conversions;
  k.PollLocal();k.RefreshLocalState(false);
  assert(base::utf16_conversions==conversions);
  auto old=CandidateAction(k);k.LocalAction("backspace");
  assert(k.local_candidates_.candidates.empty());
  k.LocalAction(old);assert(k.target_->inserts.empty());
  k.local_refresh_timer_.Fire();assert(k.view.state.candidates.empty());
}
void RefreshReentrancyDoesNotPublishAcrossRequests() {
  NativeKeyboard k;
  k.target_->on_get_range=[&]{k.RefreshLocal();};
  k.RefreshLocal();assert(k.refreshes==1 && !k.local_refreshing_);
  const auto updates=k.refreshes;
  k.target_->on_get_range=[&]{k.id_="replaced-during-read";k.local_state_.reset();};
  k.RefreshLocal();assert(k.refreshes==updates && !k.local_refreshing_);
}
void NotificationsCoalesceWithoutDelayingNativeEdits() {
  NativeKeyboard k;
  k.local_layout_=1;
  k.target_->committed.clear();
  for (int i=0;i<20;++i) k.ScheduleLocalRefresh();
  assert(k.local_refresh_timer_.starts==1 && k.local_refresh_timer_.delay_ms==17);
  assert(k.text_reads==0 && k.refreshes==0);
  k.target_->on_insert=[&] { for (int i=0;i<10;++i) k.ScheduleLocalRefresh(); };
  k.LocalAction("text:a");
  assert(k.target_->committed==u"a" && k.view.state.text.value().empty());
  assert(k.refreshes==0 && k.local_refresh_timer_.IsRunning() && k.text_reads==0);
  for(int i=0;i<19;++i)k.LocalAction("text:a");
  assert(k.target_->committed==std::u16string(20,u'a') && k.text_reads==0);
  k.local_refresh_timer_.Fire();
  assert(k.view.state.text.value()==std::u16string(20,u'a') && k.text_reads==1 && k.refreshes==1);
  k.target_->committed=u"b";k.ScheduleLocalRefresh();
  assert(k.view.state.text.value()==std::u16string(20,u'a'));
  k.local_refresh_timer_.Fire();assert(k.view.state.text.value()==u"b");
  k.ScheduleLocalRefresh();k.local_open_=false;k.local_refresh_timer_.Fire();
  assert(k.view.state.text.value()==u"b");
  k.local_open_=true;k.target_->flags=ui::TEXT_INPUT_FLAG_HAS_BEEN_PASSWORD;
  k.ScheduleLocalRefresh();
  assert(k.view.state.password && k.view.state.text.value().empty());
  assert(!k.local_refresh_timer_.IsRunning());
}
}  // namespace

int main(int argc, char** argv) {
  const std::pair<const char*, void (*)()> cases[] = {
      {"renderer-emoji-backspace-live-owner-and-focus",renderer_test::LiveEmojiBackspace},
#ifdef PEN_TEST_REAL_ICU
      {"real-icu-all-emoji-long-field-caret-and-partial-selection",RealIcuEmojiEdits},
#endif
      {"ime-notifications-coalesce-native-edit-immediate", NotificationsCoalesceWithoutDelayingNativeEdits},
      {"snapshot-shared-caret-idle-and-recovery-budgets", SnapshotAndReadBudget},
      {"selection-rechecks-live-read-target", SelectionRechecksTargetAfterLiveRead},
      {"park-restore-slots", ParkRestoreAndSeparateSlots},
      {"official-dispatch-preserves-composition", OfficialDispatchDoesNotConsumeComposition},
      {"clipboard-undo-composition-guards", ClipboardAndUndoDoNotConsumeComposition},
      {"clipboard-history-and-emoji-sequences", ClipboardHistoryAndEmojiSequences},
      {"clipboard-selection-and-late-replies", ClipboardSelectionAndLateReplies},
      {"clipboard-format-changes-without-reading",ClipboardFormatChangesWithoutReading},
      {"clipboard-history-during-composition",ClipboardHistoryDuringComposition},
      {"native-focus-selection-key-route", NativeKeysRestoreOnlyRealFieldFocusAndSelection},
      {"native-key-capture-inactive-guard", CaptureTracePrecedesInactiveWidgetGuard},
      {"native-focus-owner-guards", NativeFocusRepairCannotActivateOrUseInvalidOwner},
      {"native-select-all-range", NativeSelectAllUsesRangeWithoutKeyFocus},
      {"web-route-password-metadata", WebRouteAndPasswordMetadataRemainPrivate},
      {"pending-replies", PendingRepliesCannotCrossLayouts},
      {"shift-chinese-uppercase", ShiftAndChineseUppercase},
      {"pages-punctuation", PagesAndPunctuation},
      {"no-candidate-raw-enter", NoCandidateKeepsRawAndEnterUsesRaw},
      {"accept-before-candidate-reply", AcceptBeforeCandidateReply},
      {"candidate-consumption-guards", CandidateConsumptionAndGuards},
      {"exact-filter-delete", ExactFilteringAndDelete},
      {"pending-exact-timer", PendingExactTimer},
      {"pending-exact-busy", PendingExactBusy},
      {"stale-exact-zh26-restored", StaleExactAfterZh26Restore},
      {"unknown-actions-no-side-effects", UnknownActionsHaveNoSideEffects},
      {"password-clears-parked", PasswordDiscardsBothParkedSlots},
      {"reentrant-session", ReentrantSessionChangeStopsRestore},
      {"selection-commits-raw-same-tap", SelectionCommitsRawAndAppliesSameTap},
      {"selection-snapshot-guards", SelectionRejectsStaleInvalidAndPrivateSnapshots},
      {"selection-reentrant-commit", SelectionStopsAfterReentrantCommit},
      {"selection-composition-native-ack-polling", SelectionAfterCompositionKeepsNativeAcknowledgment},
      {"selection-postcommit-web-mutation", SelectionRejectsPostCommitTextMutation},
      {"query-first-deadline-latest-pending", FixedDeadlineAndLatestPending},
      {"caps-busy-read-query-budget", CapsBusyDoesNotReadTextOrQueueQueries},
      {"refresh-idle-read-conversion-budget", IdleRefreshReadAndConversionBudget},
      {"docked-unshown-text-read-budget", DockedKeyboardDoesNotMirrorUnshownText},
      {"refresh-real-notifications-selection", RealNotificationsAndSelectionStayAuthoritative},
      {"privacy-reply-before-poll", SensitiveReplyCannotPublishOrReadPrivateText},
      {"query-result-conversion-request-gate", ResultConversionAndRequestGates},
      {"refresh-reentrancy-request-gate", RefreshReentrancyDoesNotPublishAcrossRequests},
  };
  if (argc == 2 && std::string(argv[1]) == "--list") {
    for (const auto& item : cases) std::cout << item.first << '\n';
    return 0;
  }
  bool found = false;
  for (const auto& item : cases) {
    if (argc == 1 || (argc == 2 && std::string(argv[1]) == item.first)) {
      item.second();
      std::cout << "PASS " << item.first << '\n';
      found = true;
    }
  }
  return found ? 0 : 2;
}
