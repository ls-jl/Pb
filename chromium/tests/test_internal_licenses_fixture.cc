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
#include <fcntl.h>
#include <glib.h>
#include <sqlite3.h>
#include <sys/stat.h>
#include <unistd.h>

#include <algorithm>
#include <cassert>
#include <cerrno>
#include <filesystem>
#include <fstream>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <span>
#include <string>
#include <utility>
#include <vector>

#include "pen_internal_history.h"
#include "pen_internal_scheme.h"
#include "pen_strings.h"

namespace fs = std::filesystem;
#define FROM_HERE 0
namespace crypto::hash {
std::string Sha256(std::string_view bytes) {
  auto* hash = g_compute_checksum_for_data(G_CHECKSUM_SHA256,
      reinterpret_cast<const guchar*>(bytes.data()), bytes.size());
  std::string result(hash);
  g_free(hash);
  return result;
}
}  // namespace crypto::hash

namespace base {
using std::span;
struct FilePath {
  fs::path path;
  FilePath DirName() const { return {path.parent_path()}; }
  FilePath AppendASCII(const char* s) const { return {path / s}; }
  bool IsAbsolute() const { return path.is_absolute(); }
  std::string value() const { return path; }
};
constexpr int DIR_EXE = 1;
struct PathService {
  static bool Get(int key, FilePath* path) {
    assert(key == DIR_EXE);
    path->path = fs::current_path() / "browser-runtime";
    return true;
  }
};
struct ScopedFD {
  int fd;
  ~ScopedFD() { reset(-1); }
  void reset(int next) { if (fd >= 0) close(fd); fd = next; }
  int get() const { return fd; }
  bool is_valid() const { return fd >= 0; }
};
bool IsStringUTF8(const std::string& s) { return g_utf8_validate(s.data(), s.size(), nullptr); }
std::string HexEncodeLower(std::string hash) { return hash; }
std::string ToLowerASCII(std::string_view s) {
  std::string out(s);
  for (auto& c : out) c = g_ascii_tolower(c);
  return out;
}
std::u16string UTF8ToUTF16(const std::string& s) {
  auto* data = g_utf8_to_utf16(s.data(), s.size(), nullptr, nullptr, nullptr);
  assert(data);
  std::u16string out(data, data + std::char_traits<gunichar2>::length(data));
  g_free(data);
  return out;
}
std::string UTF16ToUTF8(const std::u16string& s) {
  auto* data = g_utf16_to_utf8(reinterpret_cast<const gunichar2*>(s.data()), s.size(),
                              nullptr, nullptr, nullptr);
  assert(data);
  std::string out(data);
  g_free(data);
  return out;
}
std::string NumberToString(size_t n) { return std::to_string(n); }
std::u16string NumberToString16(size_t n) { return UTF8ToUTF16(std::to_string(n)); }

// SQLite JSON supplies typed input to the production schema validator.
constexpr int JSON_PARSE_RFC = 0;
struct Value {
  bool object = false, list = false;
  int schema = 0;
  std::vector<Value> items = {};
  std::map<std::string, std::string> fields = {};
  bool is_dict() const { return object; }
  const Value& GetDict() const { return *this; }
  int FindInt(std::string_view name) const { assert(name == "schema"); return schema; }
  const auto* FindList(std::string_view name) const {
    assert(name == "entries");
    return list ? &items : nullptr;
  }
  const std::string* FindString(const char* name) const {
    auto it = fields.find(name);
    return it == fields.end() ? nullptr : &it->second;
  }
};
struct JSONReader {
  static std::optional<Value> Read(const std::string& text, int mode, int depth) {
    assert(mode == JSON_PARSE_RFC && depth >= 3);
    sqlite3* db = nullptr;
    assert(sqlite3_open(":memory:", &db) == SQLITE_OK);
    auto query = [&](const char* sql, auto row) {
      sqlite3_stmt* stmt = nullptr;
      assert(sqlite3_prepare_v2(db, sql, -1, &stmt, nullptr) == SQLITE_OK);
      assert(sqlite3_bind_text(stmt, 1, text.data(), text.size(), SQLITE_STATIC) == SQLITE_OK);
      while (sqlite3_step(stmt) == SQLITE_ROW) row(stmt);
      return sqlite3_finalize(stmt) == SQLITE_OK;
    };
    Value root;
    bool ok = query("SELECT json_type(?1)='object',?1->>'schema',json_type(?1,'$.entries')='array'",
        [&](auto* s) {
          root.object = sqlite3_column_int(s, 0);
          if (sqlite3_column_type(s, 1) == SQLITE_INTEGER) root.schema = sqlite3_column_int(s, 1);
          root.list = sqlite3_column_int(s, 2);
        });
    if (ok && root.list) {
      ok = query("SELECT type='object',value->>'id',value->>'section',value->>'name',"
                 "value->>'version',value->>'sha256' FROM json_each(?1,'$.entries')",
          [&](auto* s) {
            auto& item = root.items.emplace_back();
            item.object = sqlite3_column_int(s, 0);
            for (int i = 1; i <= 5; ++i) {
              if (sqlite3_column_type(s, i) != SQLITE_TEXT) continue;
              const char* keys[] = {"id", "section", "name", "version", "sha256"};
              item.fields[keys[i-1]] = std::string(reinterpret_cast<const char*>(
                  sqlite3_column_text(s, i)), sqlite3_column_bytes(s, i));
            }
          });
    }
    assert(sqlite3_close(db) == SQLITE_OK);
    if (!ok) return {};
    return root;
  }
};

template<class T> using WeakPtr = T*;
template<class T> struct WeakPtrFactory { T* owner; T* GetWeakPtr() { return owner; } };
template<class F, class... Args> auto BindOnce(F f, Args... args) {
  return std::bind_front(f, args...);
}
template<class F, class... Args> auto BindRepeating(F f, Args... args) {
  return std::bind_front(f, args...);
}
using RepeatingClosure = std::function<void()>;
struct SequencedTaskRunner {
  bool reject = false;
  std::vector<RepeatingClosure> tasks;
  template<class Task, class Reply>
  bool PostTaskAndReplyWithResult(int, Task work, Reply reply) {
    if (reject) return false;
    tasks.emplace_back([=] { reply(work()); });
    return true;
  }
  void Pump() {
    assert(!tasks.empty());
    auto task = std::move(tasks.front());
    tasks.erase(tasks.begin());
    task();
  }
};
enum TaskPriority { USER_VISIBLE };
int MayBlock() { return 0; }
struct ThreadPool {
  static auto CreateSequencedTaskRunner(std::initializer_list<int>) {
    return std::make_shared<SequencedTaskRunner>();
  }
};
}  // namespace base

struct GURL {
  std::string spec = {};
  bool operator==(const GURL&) const = default;
  bool SchemeIs(const char* name) const { return spec.starts_with(std::string(name) + "://"); }
  std::string host() const { return {}; }
  std::string path() const { return {}; }
};
namespace extensions {
struct ExtensionRegistry {
  static ExtensionRegistry* Get(void*) { return nullptr; }
  bool GetInstalledExtension(const std::string&) { return false; }
};
}  // namespace extensions

namespace pen {
namespace licenses { class Reader; }
struct InternalPageRow {
  std::u16string text;
  base::RepeatingClosure action;
  bool enabled = true, checked = false;
  GURL destination = {};
  std::string id = {}, kind = {}, action_key = {};
  std::u16string value = {}, detail = {};
};
struct Window {
  Panel panel_ = Panel::kNone;
  bool closing_ = false, exiting_ = false, pending_restart_ = false, choice_global_ = false;
  std::string selected_extension_, choice_key_, edit_kind_, edit_value_;
  std::u16string status_;
  std::shared_ptr<int> context_;
  InternalHistory internal_history_;
  std::shared_ptr<base::SequencedTaskRunner> license_io_;
  std::shared_ptr<licenses::Reader> license_reader_;
  uint64_t panel_epoch_ = 0;
  base::WeakPtrFactory<Window> weak_factory_{this};
  std::vector<InternalPageRow> rows;
  static GURL InternalRoute(Panel, std::string_view = {}, std::string_view = {});
  bool OpenInternalAddress(const GURL&);
  bool OpenStoreAddress(const GURL&) { return false; }
  void OpenDiagnosticsPanel() { assert(false); }
  void OpenUpdatePanel() { assert(false); }
  void OpenAnnouncements() { assert(false); }
  void BeginLocalExtensionInstall() { assert(false); }
  void ShowChoice(std::string, bool) { assert(false); }
  void OpenExtensionDetails(std::string) { assert(false); }
  void SaveInternalEntry(Panel, bool);
  bool AcceptPanelReply(uint64_t) const;
  std::vector<InternalPageRow> BuildLicenseRows();
  void SetLicensePage(std::string, size_t);
  void ConfirmEdit(std::string, std::u16string);
  void BeginEdit(std::string kind, std::string query, bool) {
    edit_kind_ = kind;
    edit_value_ = query;
    panel_ = Panel::kEdit;
    ++panel_epoch_;
  }
  void BackPanel() { ShowPanel(internal_history_.current()->panel, true); }
  void RebuildPanel() { rows = BuildLicenseRows(); }
  void ShowPanel(Panel panel, bool returning = false) {
    ++panel_epoch_;
    panel_ = panel;
    SaveInternalEntry(panel, returning);
    RebuildPanel();
  }
  void Step(bool forward) { internal_history_.Step(forward); BackPanel(); }
  std::u16string Text(const char* label) {
    assert(Localized(label, false) != u"?" && Localized(label, true) != u"?");
    return Localized(label, true);
  }
  InternalPageRow Get(std::string id) const {
    auto it = std::ranges::find(rows, id, &InternalPageRow::id);
    assert(it != rows.end());
    return *it;
  }
  void Click(std::string id) {
    auto row = Get(id);
    assert(row.action && row.enabled);
    row.action();
  }
  void Search(std::u16string query) {
    Click("search");
    assert(panel_ == Panel::kEdit);
    ConfirmEdit(edit_kind_, query);
    license_io_->Pump();
  }
};
#include "license_production.inc"
}  // namespace pen

namespace {
using namespace pen;
using crypto::hash::Sha256;
const fs::path root = "pb-legal";
const auto index_file = root / "index.json";
const auto texts = root / "texts";
void Write(const fs::path& path, const std::string& data) {
  std::ofstream out(path, std::ios::binary);
  out << data;
  assert(out.good());
}
std::string Item(const std::string& id, const std::string& digest,
                 const std::string& section = "third-party", const std::string& name = "Library",
                 const std::string& version = "") {
  return "{\"id\":\"" + id + "\",\"name\":\"" + name + "\",\"version\":\"" + version +
         "\",\"section\":\"" + section + "\",\"sha256\":\"" + digest + "\"}";
}
std::string Catalog(const std::string& entries) {
  return "{\"schema\":1,\"entries\":[" + entries + "]}";
}
std::string Many(size_t size, const std::string& digest) {
  std::string entries;
  for (size_t n = 0; n < size; ++n) {
    if (n) entries += ",";
    entries += Item("lib-" + std::to_string(n), digest);
  }
  return entries;
}
void CheckIndex() {
  const auto digest = Sha256("sample");
  const auto good = Item("id-1", digest);
  assert(!licenses::ReadIndex());
  for (const auto& invalid : std::vector<std::string>{
           "", "{", "{}", R"({"schema":2,"entries":[]})", R"({"schema":1,"entries":{}})",
           Catalog("0"), Catalog("{}"), Catalog(good + "," + good),
           Catalog(Item("bad", digest, "unknown")), Catalog(Item("bad", digest, "vendor", "")),
           Catalog(Item("bad", "../" + digest)), Catalog(Item("bad", std::string(64, 'B'))),
           Catalog(Item("bad", digest.substr(1))), Catalog(Item("../x", digest)),
           Catalog(Item("UPPER", digest)), Catalog(Item("", digest)),
           Catalog(Item("bad", digest, "source", "\xff")), Catalog(Many(2001, digest))}) {
    Write(index_file, invalid);
    assert(!licenses::ReadIndex());
  }
  auto full = Catalog(Many(2000, digest));
  full.resize(2 * 1024 * 1024, ' ');
  Write(index_file, full);
  auto index = licenses::ReadIndex();
  assert(index && index->size() == 2000);
  Write(index_file, full + " ");
  assert(!licenses::ReadIndex());
  fs::remove(index_file);
  Write("external", Catalog(good));
  fs::create_symlink("../external", index_file);
  assert(!licenses::ReadIndex());
  fs::remove(index_file);
  assert(mkfifo(index_file.c_str(), 0600) == 0);
  assert(!licenses::ReadIndex());
  fs::remove(index_file);
  Write(index_file, Catalog(good));
  assert(licenses::ReadIndex());
  fs::rename(root, "other");
  fs::create_directory_symlink("other", root);
  assert(!licenses::ReadIndex());
  fs::remove(root);
  fs::rename("other", root);
  assert(licenses::ReadIndex());
}
void CheckFiles() {
  const std::string original = "content";
  const auto digest = Sha256(original);
  const auto file = texts / (digest + ".txt");
  assert(!licenses::ReadFile("../external"));
  assert(!licenses::ReadFile(digest));
  Write(file, "changed");
  assert(!licenses::ReadFile(digest));
  fs::remove(file);
  Write("external", original);
  fs::create_symlink("../../external", file);
  assert(!licenses::ReadFile(digest));
  fs::remove(file);
  Write(file, original);
  fs::rename(texts, "elsewhere");
  fs::create_directory_symlink("../elsewhere", texts);
  assert(!licenses::ReadFile(digest));
  fs::remove(texts);
  fs::rename("elsewhere", texts);
  assert(licenses::ReadFile(digest) == original);
  for (const auto& invalid : std::vector<std::string>{
           "", "\xff", std::string("foo\0bar", 7), std::string(8 * 1024 * 1024 + 1, 'x')}) {
    auto hash = Sha256(invalid);
    Write(texts / (hash + ".txt"), invalid);
    assert(!licenses::ReadFile(hash));
  }
  std::string large(8 * 1024 * 1024, 'x');
  large.replace(large.size() - 5, 5, "Final");
  auto hash = Sha256(large);
  Write(texts / (hash + ".txt"), large);
  licenses::Reader reader;
  auto hits = reader.Read(Panel::kLicenseNotice, hash, "FINAL", 0);
  assert(hits && hits->matches.size() == 1 && hits->matches.front().excerpt.ends_with("Final"));
  fs::remove(texts / (hash + ".txt"));
  auto last = reader.Read(Panel::kLicenseNotice, hash, "", hits->matches.front().page);
  assert(last && last->body.ends_with("Final") && last->count > 2000);
  auto frequent = reader.Read(Panel::kLicenseNotice, hash, "x", 0);
  assert(frequent && frequent->count > 100 && frequent->matches.size() == 12);
}
void CheckPages() {
  std::string body(3071, 'a');
  body += "\xf0\x90\x80\x80" + std::string(3067, 'b') + "\r\n";
  body += std::string(1600, 'c') + "\n" + std::string(2000, 'd') + "\xe5\xad\x97";
  const auto digest = Sha256(body);
  Write(texts / (digest + ".txt"), body);
  licenses::Reader reader;
  std::string joined;
  for (size_t i = 0;; ++i) {
    auto page = reader.Read(Panel::kLicenseNotice, digest, "", i);
    assert(page && !page->body.empty() && page->body.size() <= 3072);
    assert(base::IsStringUTF8(page->body) && !page->body.ends_with("\r"));
    joined += page->body;
    if (i + 1 == page->count) break;
  }
  assert(joined == body);
  for (const char* term : {"a\xf0\x90\x80\x80", "b\r\nc", "\xe5\xad\x97"}) {
    auto hits = reader.Read(Panel::kLicenseNotice, digest, term, 0);
    assert(hits && hits->matches.size() == 1);
    assert(hits->matches[0].excerpt.find(term) != std::string::npos);
  }
}
void CheckWindow() {
  Window w;
  for (const std::string path : {"texts/abc.txt", "notice/", "project/?file=x",
                                 "vendor/#ref", "third-party/index.json", "project/other"}) {
    assert(w.OpenInternalAddress(GURL{"pb://licenses/" + path}));
    assert(w.panel_ == Panel::kInternalError && !w.license_io_);
  }
  assert(w.OpenInternalAddress(GURL{"pb://licenses/"}));
  assert(!w.license_io_ && w.rows.size() == 8);
  assert(w.Get("contact").detail == u"https://github.com/ls-jl");
  for (const auto& section : kLicenseSections) {
    assert(w.Get(section.label).destination.spec == "pb://licenses/" + std::string(section.slug) + "/");
    assert(w.Get(section.label).text == w.Text(PanelName(section.panel)));
  }
  Write(index_file, "{}");
  w.Click("license_project");
  w.license_io_->Pump();
  assert(w.Get("error").text == w.Text("license_index_error"));
  const std::string id(48, 'q'), version(64, '7');
  std::string name;
  for (int i = 0; i < 140; ++i) name += "\xf0\x90\x80\x80";
  const std::string body = std::string(3069, 'x') + "NeeDle<script>text</script>\nEnd";
  const auto hash = Sha256(body);
  const auto file = texts / (hash + ".txt");
  Write(index_file, Catalog(Many(675, hash) + "," + Item(id, hash, "third-party", name, version) +
                           "," + Item("pb", hash, "project", "<b>Pb</b>") +
                           "," + Item("grant", hash, "alternative") + "," + Item("driver", hash, "vendor") +
                           "," + Item("code", hash, "source")));
  w.Click("retry");
  w.license_io_->Pump();
  assert(w.Get("notice:pb").text == u"<b>Pb</b>");
  w.Step(false);
  for (const auto& section : kLicenseSections) {
    w.Click(section.label);
    assert(w.panel_ == section.panel && w.Get("loading").kind == "loading");
    w.RebuildPanel();
    assert(w.license_io_->tasks.size() == 1);
    w.license_io_->Pump();
    assert(!w.rows.empty() && w.rows.front().kind == "search");
    w.Step(false);
  }
  w.Search(u"<B>Pb");
  assert(w.Get("notice:pb").text == u"<b>Pb</b>" && w.Get("notice:pb").detail == w.Text("license_project"));
  w.Click("clear");
  w.Click("license_third_party");
  auto io = w.license_io_;
  io->Pump();
  assert(!w.Get("top-previous").enabled && w.Get("top-position").text == u"1 / 57");
  w.Click("bottom-next");
  io->Pump();
  assert(w.Get("top-position").text == u"2 / 57" && w.Get("notice:lib-12").enabled);
  w.Search(u"not-present");
  assert(w.Get("empty").text == u"No matches");
  w.Search(base::UTF8ToUTF16(version));
  assert(w.Get("notice:" + id).detail == base::UTF8ToUTF16(version));
  w.Search(base::UTF8ToUTF16(id));
  assert(w.Get("notice:" + id).text == base::UTF8ToUTF16(name));
  assert(w.Get("notice:" + id).destination.spec.empty());
  auto key = w.internal_history_.current()->key;
  w.Click("notice:" + id);
  assert(w.panel_ == Panel::kLicenseNotice && io->tasks.size() == 1);
  io->Pump();
  assert(w.Get("error").kind == "alert");  // No text file was required for the index.
  Write(file, body);
  w.Click("retry");
  io->Pump();
  assert(w.Get("body").text.ends_with(u"Nee") && w.Get("body").kind == "note");
  w.Search(u"needle");
  assert(w.Get("hit:0").detail.find(u"NeeDle") != std::u16string::npos);
  w.Click("hit:0");
  io->Pump();
  w.Click("bottom-next");
  io->Pump();
  assert(!w.Get("top-next").enabled && w.Get("body").text == u"Dle<script>text</script>\nEnd");
  assert(!w.Get("body").action && w.Get("body").destination.spec.empty());
  w.Step(false);
  assert(w.internal_history_.current()->key == key && w.Get("search").text == base::UTF8ToUTF16(id));
  w.Step(true);
  assert(w.Get("top-position").text == u"2 / 2" && io->tasks.empty());
  w.Click("top-previous");
  w.Step(false);
  io->Pump();  // A reply to the old panel must not replace the list.
  assert(w.Get("notice:" + id).enabled);
  w.Step(true);
  io->Pump();
  assert(w.Get("top-position").text == u"1 / 2");
  io->reject = true;
  w.Click("top-next");
  assert(w.Get("error").kind == "alert");
  io->reject = false;
  w.Click("retry");
  io->Pump();
  w.Click("search");
  w.ConfirmEdit("license_find", std::u16string(257, u'x'));
  assert(w.status_ == w.Text("invalid") && io->tasks.empty());
  w.ShowPanel(Panel::kAbout);
  assert(!w.license_reader_);
}
}  // namespace

int main() {
  assert(fs::create_directory("browser-runtime"));
  assert(fs::create_directories(texts));
  CheckIndex();
  CheckFiles();
  CheckPages();
  CheckWindow();
}
