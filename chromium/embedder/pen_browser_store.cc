// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_browser_store.h"

#include <algorithm>
#include <cerrno>
#include <chrono>
#include <cstdlib>
#include <dirent.h>
#include <fcntl.h>
#include <glib.h>
#include <linux/fs.h>
#include <set>
#include <sys/stat.h>
#include <sys/file.h>
#include <sys/syscall.h>
#include <string_view>
#include <thread>
#include <unistd.h>
#include <utility>
#ifdef PEN_CHROMIUM_SQLITE
#include "third_party/sqlite/sqlite3.h"
#else
#include <sqlite3.h>
#endif

namespace pen {
ProfileDeletionIntent ParseProfileDeletionIntent(const std::string& value) {
  using Kind=ProfileDeletionIntent::Kind;
  if(value.empty()) return {Kind::kNone,0,0};
  auto number=[](std::string_view text,int64_t& result) {
    if(text.empty() || text.size()>19)return false;
    const std::string bounded(text);char* end=nullptr;errno=0;
    result=g_ascii_strtoll(bounded.c_str(),&end,10);
    return errno!=ERANGE && end && !*end && result>0 && std::to_string(result)==bounded;
  };
  ProfileDeletionIntent intent;
  if(value.compare(0,3,"v1:")!=0) {
    if(number(value,intent.target))intent.kind=Kind::kLegacy;
    return intent;
  }
  std::string_view fields(value);fields.remove_prefix(3);
  auto split=fields.find(':');
  if(split!=std::string_view::npos && number(fields.substr(0,split),intent.target) &&
      number(fields.substr(split+1),intent.fallback) && intent.target!=intent.fallback)intent.kind=Kind::kCommitted;
  return intent;
}
namespace {
const char kSchema[] =
    "CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);"
    "CREATE TABLE profiles(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL UNIQUE,"
    "is_default INTEGER NOT NULL DEFAULT 0,created_at INTEGER NOT NULL,last_used_at INTEGER NOT NULL);"
    "CREATE UNIQUE INDEX one_default_profile ON profiles(is_default) WHERE is_default=1;"
    "CREATE TABLE profile_settings(profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,"
    "key TEXT NOT NULL,value TEXT NOT NULL,PRIMARY KEY(profile_id,key));"
    "CREATE TABLE tabs(id INTEGER PRIMARY KEY AUTOINCREMENT,profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,"
    "logical_id INTEGER NOT NULL,position INTEGER NOT NULL,url TEXT NOT NULL,title TEXT NOT NULL DEFAULT '',active INTEGER NOT NULL DEFAULT 0,UNIQUE(profile_id,position));"
    "CREATE TABLE tab_navigation(tab_id INTEGER NOT NULL REFERENCES tabs(id) ON DELETE CASCADE,kind INTEGER NOT NULL,"
    "position INTEGER NOT NULL,url TEXT NOT NULL,PRIMARY KEY(tab_id,kind,position));"
    "CREATE TABLE visits(id INTEGER PRIMARY KEY AUTOINCREMENT,profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,"
    "url TEXT NOT NULL,title TEXT NOT NULL DEFAULT '',visited_at INTEGER NOT NULL);"
    "CREATE INDEX visits_profile_time ON visits(profile_id,visited_at DESC,id DESC);"
    "CREATE TABLE bookmarks(id INTEGER PRIMARY KEY AUTOINCREMENT,profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,"
    "url TEXT NOT NULL,title TEXT NOT NULL DEFAULT '',created_at INTEGER NOT NULL,UNIQUE(profile_id,url));"
    "CREATE INDEX bookmarks_profile_time ON bookmarks(profile_id,created_at DESC,id DESC);"
    "INSERT INTO profiles(name,is_default,created_at,last_used_at) VALUES('DEFAULT',1,0,0);"
    "INSERT INTO meta(key,value) VALUES('active_profile_id','1');"
    "PRAGMA user_version=1;";
struct CloseStatement { void operator()(sqlite3_stmt* statement) const { sqlite3_finalize(statement); } };
using Statement = std::unique_ptr<sqlite3_stmt, CloseStatement>;
Statement Prepare(sqlite3* database, const char* sql) {
  sqlite3_stmt* raw = nullptr;
  if (sqlite3_prepare_v2(database, sql, -1, &raw, nullptr) != SQLITE_OK) return {};
  return Statement(raw);
}
void Bind(sqlite3_stmt* statement, int index, const std::string& value) {
  sqlite3_bind_text(statement, index, value.c_str(), static_cast<int>(value.size()), SQLITE_TRANSIENT);
}
std::string Text(sqlite3_stmt* statement, int index) {
  const unsigned char* value = sqlite3_column_text(statement, index);
  return value ? std::string(reinterpret_cast<const char*>(value), sqlite3_column_bytes(statement, index)) : "";
}
int64_t Now() {
  return std::chrono::duration_cast<std::chrono::seconds>(
      std::chrono::system_clock::now().time_since_epoch()).count();
}
int64_t MonotonicNanoseconds() {
  return std::chrono::duration_cast<std::chrono::nanoseconds>(
      std::chrono::steady_clock::now().time_since_epoch()).count();
}
bool PrivateFile(const std::string& path) {
  struct stat st;
  return lstat(path.c_str(), &st) == 0 && S_ISREG(st.st_mode) && st.st_uid == geteuid() &&
      st.st_nlink == 1 && (st.st_mode & 0777) == 0600;
}
bool SyncPath(const std::string& path, bool directory) {
  int fd = open(path.c_str(), O_RDONLY | O_CLOEXEC | O_NOFOLLOW | (directory ? O_DIRECTORY : 0));
  if (fd < 0) return false;
  int result;
  do { result = fsync(fd); } while (result < 0 && errno == EINTR);
  close(fd);
  return result == 0;
}
bool NormalizeName(const std::string& name, std::string* normalized) {
  if (name.size() > 256 || !g_utf8_validate(name.c_str(), name.size(), nullptr)) return false;
  size_t first = name.size(), last = 0;
  for (size_t offset = 0; offset < name.size();) {
    auto remaining = std::string_view(name).substr(offset);
    gunichar character = g_utf8_get_char(remaining.data());
    size_t width = g_unichar_to_utf8(character, nullptr);
    if (g_unichar_iscntrl(character)) return false;
    if (!g_unichar_isspace(character)) { first = std::min(first, offset); last = offset + width; }
    offset += width;
  }
  if (last <= first) return false;
  *normalized = name.substr(first, last - first);
  return g_utf8_strlen(normalized->c_str(), normalized->size()) <= 20;
}
}  // namespace
StoredTab::StoredTab() = default;
StoredTab::StoredTab(const StoredTab&) = default;
StoredTab& StoredTab::operator=(const StoredTab&) = default;
StoredTab::StoredTab(StoredTab&&) noexcept = default;
StoredTab& StoredTab::operator=(StoredTab&&) noexcept = default;
StoredTab::~StoredTab() = default;
StoredProfile::StoredProfile() = default;
StoredProfile::StoredProfile(const StoredProfile&) = default;
StoredProfile& StoredProfile::operator=(const StoredProfile&) = default;
StoredProfile::StoredProfile(StoredProfile&&) noexcept = default;
StoredProfile& StoredProfile::operator=(StoredProfile&&) noexcept = default;
StoredProfile::~StoredProfile() = default;
BrowserSnapshot::BrowserSnapshot() = default;
BrowserSnapshot::BrowserSnapshot(const BrowserSnapshot&) = default;
BrowserSnapshot& BrowserSnapshot::operator=(const BrowserSnapshot&) = default;
BrowserSnapshot::BrowserSnapshot(BrowserSnapshot&&) noexcept = default;
BrowserSnapshot& BrowserSnapshot::operator=(BrowserSnapshot&&) noexcept = default;
BrowserSnapshot::~BrowserSnapshot() = default;
void CloseBrowserDatabase::operator()(sqlite3* database) const { if (database) sqlite3_close(database); }
BrowserStore::BrowserStore() = default;
BrowserStore::~BrowserStore() {
  database_.reset();
  if (lock_fd_ >= 0) close(lock_fd_);
}
bool BrowserStore::Fail(const char* operation, int code) {
  error_code_ = code;
  error_ = std::string(operation) + ": sqlite=" + std::to_string(code);
  return false;
}
bool BrowserStore::Execute(const char* sql) {
  int code = sqlite3_exec(database_.get(), sql, nullptr, nullptr, nullptr);
  return code == SQLITE_OK || Fail("execute", code);
}
bool BrowserStore::Check(sqlite3* database) {
  auto version = Prepare(database, "PRAGMA user_version");
  if (!version) return Fail("version", sqlite3_errcode(database));
  const int version_result = sqlite3_step(version.get());
  if (version_result != SQLITE_ROW) return Fail("version_read", version_result);
  if (sqlite3_column_int(version.get(), 0) != 1) return Fail("unsupported_schema", SQLITE_SCHEMA);
  auto integrity = Prepare(database, "PRAGMA quick_check(1)");
  if (!integrity) return Fail("quick_check", sqlite3_errcode(database));
  int result = sqlite3_step(integrity.get());
  if (result != SQLITE_ROW) return Fail("quick_check", result);
  if (Text(integrity.get(), 0) != "ok") return Fail("integrity", SQLITE_CORRUPT);
  auto schema = Prepare(database, "SELECT key,value FROM meta LIMIT 0");
  auto profiles = Prepare(database, "SELECT id,name,is_default,created_at,last_used_at FROM profiles LIMIT 0");
  auto settings = Prepare(database, "SELECT profile_id,key,value FROM profile_settings LIMIT 0");
  auto tabs = Prepare(database, "SELECT id,profile_id,logical_id,position,url,title,active FROM tabs LIMIT 0");
  auto navigation = Prepare(database, "SELECT tab_id,kind,position,url FROM tab_navigation LIMIT 0");
  auto visits = Prepare(database, "SELECT id,profile_id,url,title,visited_at FROM visits LIMIT 0");
  auto bookmarks = Prepare(database, "SELECT id,profile_id,url,title,created_at FROM bookmarks LIMIT 0");
  if (!schema || !profiles || !settings || !tabs || !navigation || !visits || !bookmarks)
    return Fail("schema_columns", SQLITE_SCHEMA);
  auto foreign_keys = Prepare(database, "PRAGMA foreign_key_check");
  if (!foreign_keys || sqlite3_step(foreign_keys.get()) != SQLITE_DONE)
    return Fail("foreign_keys", SQLITE_CONSTRAINT);
  return true;
}
bool BrowserStore::Publish(const std::string& temporary, const std::string& target) {
  if (!PrivateFile(temporary)) return Fail("publish_private_stage", SQLITE_CANTOPEN);
  if (!SyncPath(temporary, false)) return Fail("publish_sync", SQLITE_IOERR);
  // Never replace an existing destination. Unlike link/unlink, this cannot
  // leave a two-link canonical database after a crash between those operations.
  if (syscall(SYS_renameat2, AT_FDCWD, temporary.c_str(), AT_FDCWD, target.c_str(),
              RENAME_NOREPLACE) != 0) return Fail("publish_no_replace", SQLITE_CANTOPEN);
  return true;
}
bool BrowserStore::Initialize(const std::string& directory, const std::string& target) {
  DIR* entries = opendir(directory.c_str());
  if (!entries) return Fail("initialize_stage_scan", SQLITE_CANTOPEN);
  constexpr std::string_view prefix = "browser.sqlite3.initializing-";
  size_t retained = 0;
  errno = 0;
  while (auto* entry = readdir(entries)) {
    const std::string_view name(entry->d_name);
    if (name.size() == prefix.size() + 6 && name.compare(0, prefix.size(), prefix) == 0) ++retained;
  }
  int read_error = errno;
  closedir(entries);
  if (read_error) return Fail("initialize_stage_scan", SQLITE_IOERR);
  if (retained >= 8) return Fail("initialize_stage_limit", SQLITE_CANTOPEN);
  std::string temporary = target + ".initializing-XXXXXX";
  int fd = mkostemp(temporary.data(), O_CLOEXEC);
  if (fd < 0) return Fail("initialize_stage_create", SQLITE_CANTOPEN);
  bool private_stage = fchmod(fd, 0600) == 0;
  int closed = close(fd);
  if (!private_stage || closed != 0) return Fail("initialize_stage_close", SQLITE_IOERR);
  sqlite3* raw = nullptr;
  int code = sqlite3_open_v2(temporary.c_str(), &raw, SQLITE_OPEN_READWRITE | SQLITE_OPEN_NOFOLLOW, nullptr);
  std::unique_ptr<sqlite3, CloseBrowserDatabase> stage(raw);
  if (code != SQLITE_OK) return Fail("initialize_stage_open", code);
  code = sqlite3_exec(stage.get(), "PRAGMA locking_mode=NORMAL;PRAGMA journal_mode=DELETE;"
      "PRAGMA synchronous=FULL;BEGIN IMMEDIATE", nullptr, nullptr, nullptr);
  if (code == SQLITE_OK) code = sqlite3_exec(stage.get(), kSchema, nullptr, nullptr, nullptr);
  if (code == SQLITE_OK) code = sqlite3_exec(stage.get(), "COMMIT", nullptr, nullptr, nullptr);
  if (code != SQLITE_OK) {
    sqlite3_exec(stage.get(), "ROLLBACK", nullptr, nullptr, nullptr);
    return Fail("initialize_schema", code);
  }
  if (!Check(stage.get())) return false;
  stage.reset();
  // Keep failed/interrupted private stages for inspection. A later fresh
  // attempt uses a new name, never an unvalidated stage as its database.
  return Publish(temporary, target);
}
void BrowserStore::BeginShutdown() {
  int64_t expected=0;
  shutdown_deadline_ns_.compare_exchange_strong(expected,MonotonicNanoseconds()+1500000000);
}
int BrowserStore::WaitForWriter(void* context,int attempts) {
  auto* store=static_cast<BrowserStore*>(context);
  const int64_t now=MonotonicNanoseconds();
  if(!attempts) store->writer_deadline_ns_=now+2000000000;
  int64_t deadline=store->writer_deadline_ns_;
  const int64_t shutdown=store->shutdown_deadline_ns_.load();
  if(shutdown) deadline=std::min(deadline,shutdown);
  if(now>=deadline) return 0;
  const int64_t pause=std::min<int64_t>(deadline-now,
      (1+2*std::min(attempts,24))*1000000LL);
  std::this_thread::sleep_for(std::chrono::nanoseconds(pause));
  return MonotonicNanoseconds()<deadline;
}
bool BrowserStore::Open(const std::string& directory) {
  if (database_) return Fail("already_open", SQLITE_MISUSE);
  sqlite3_initialize();
  if (mkdir(directory.c_str(), 0700) != 0 && errno != EEXIST) return Fail("directory", SQLITE_CANTOPEN);
  struct stat st;
  if (lstat(directory.c_str(), &st) != 0 || !S_ISDIR(st.st_mode) ||
      st.st_uid != geteuid() || (st.st_mode & 0777) != 0700)
    return Fail("private_directory", SQLITE_CANTOPEN);
  const std::string path = directory + "/browser.sqlite3";
  const std::string lock_path = path + ".lock";
  lock_fd_ = open(lock_path.c_str(), O_RDWR | O_CREAT | O_NOFOLLOW | O_CLOEXEC, 0600);
  if (lock_fd_ < 0 || !PrivateFile(lock_path)) return Fail("private_lock", SQLITE_CANTOPEN);
  if (flock(lock_fd_, LOCK_EX | LOCK_NB) != 0) return Fail("session_lock", SQLITE_BUSY);
  if (lstat(path.c_str(), &st) != 0) {
    if (errno != ENOENT) return Fail("database_stat", SQLITE_CANTOPEN);
    // A replacement DEFAULT must never inherit orphaned site data or WAL.
    // Preserve every entry (including symlinks) for explicit recovery instead.
    for (const char* entry : {"profiles", "browser.sqlite3-wal", "browser.sqlite3-shm", "browser.sqlite3.migration"}) {
      const std::string orphan = directory + "/" + entry;
      if (lstat(orphan.c_str(), &st) == 0) return Fail("orphaned_state", SQLITE_CANTOPEN);
      if (errno != ENOENT) return Fail("orphan_stat", SQLITE_CANTOPEN);
    }
    if (!Initialize(directory, path)) return false;
    if (!SyncPath(directory, true)) return Fail("database_publish_sync", SQLITE_IOERR);
  }
  if (!PrivateFile(path)) return Fail("private_database", SQLITE_CANTOPEN);
  for (const char* suffix : {"-wal", "-shm"}) {
    const std::string sidecar = path + suffix;
    if (lstat(sidecar.c_str(), &st) == 0 && !PrivateFile(sidecar))
      return Fail("private_sidecar", SQLITE_CANTOPEN);
  }
  sqlite3* raw = nullptr;
  int code = sqlite3_open_v2(path.c_str(), &raw, SQLITE_OPEN_READWRITE | SQLITE_OPEN_NOFOLLOW, nullptr);
  database_.reset(raw);
  if (code != SQLITE_OK) return Fail("open", code);
  sqlite3_extended_result_codes(database_.get(), 1);
  sqlite3_busy_handler(database_.get(),&BrowserStore::WaitForWriter,this);
  if (!Execute("PRAGMA locking_mode=NORMAL")) return false;
  if (!Check(database_.get())) return false;
  if (!Execute("PRAGMA foreign_keys=ON;PRAGMA journal_mode=WAL;PRAGMA synchronous=NORMAL")) return false;
  return SetGlobal("engine", "chromium");
}
bool BrowserStore::ReadSettings(StoredProfile* profile) {
  profile->settings.clear();
  auto statement = Prepare(database_.get(), "SELECT key,value FROM profile_settings WHERE profile_id=?1");
  if (!statement) return Fail("settings_prepare", sqlite3_errcode(database_.get()));
  sqlite3_bind_int64(statement.get(), 1, profile->id);
  int code;
  while ((code = sqlite3_step(statement.get())) == SQLITE_ROW)
    profile->settings.emplace(Text(statement.get(), 0), Text(statement.get(), 1));
  return code == SQLITE_DONE || Fail("settings_read", code);
}
bool BrowserStore::ListProfiles(std::vector<StoredProfile>* profiles) {
  profiles->clear();
  auto statement = Prepare(database_.get(), "SELECT id,name,is_default FROM profiles ORDER BY is_default DESC,id");
  if (!statement) return Fail("profiles_prepare", sqlite3_errcode(database_.get()));
  int code;
  while ((code = sqlite3_step(statement.get())) == SQLITE_ROW) {
    if (profiles->size() >= 8) return Fail("profile_limit", SQLITE_CONSTRAINT);
    StoredProfile profile;
    profile.id = sqlite3_column_int64(statement.get(), 0);
    profile.name = Text(statement.get(), 1);
    profile.is_default = sqlite3_column_int(statement.get(), 2) != 0;
    if (profile.id <= 0 || !ReadSettings(&profile)) return false;
    profiles->push_back(std::move(profile));
  }
  if (code != SQLITE_DONE) return Fail("profiles_read", code);
  if (profiles->empty() || std::count_if(profiles->begin(), profiles->end(),
      [](const StoredProfile& p) { return p.is_default; }) != 1) return Fail("default_profile", SQLITE_CONSTRAINT);
  return true;
}
bool BrowserStore::ReadTabs(int64_t profile, std::vector<StoredTab>* tabs) {
  tabs->clear();
  auto statement = Prepare(database_.get(), "SELECT id,logical_id,url,title,active,position FROM tabs WHERE profile_id=?1 ORDER BY position");
  if (!statement) return Fail("tabs_prepare", sqlite3_errcode(database_.get()));
  auto nav = Prepare(database_.get(), "SELECT kind,url FROM tab_navigation WHERE tab_id=?1 AND kind IN (0,1) ORDER BY kind,position");
  if (!nav) return Fail("navigation_prepare", sqlite3_errcode(database_.get()));
  sqlite3_bind_int64(statement.get(), 1, profile);
  std::set<int64_t> ids;
  int code;
  while ((code = sqlite3_step(statement.get())) == SQLITE_ROW) {
    StoredTab tab;
    int64_t row = sqlite3_column_int64(statement.get(), 0);
    tab.id = sqlite3_column_int64(statement.get(), 1);
    if (tab.id <= 0 || tab.id >= INT32_MAX || !ids.insert(tab.id).second)
      return Fail("tab_id", SQLITE_CONSTRAINT);
    if (sqlite3_column_int64(statement.get(), 5) != static_cast<int64_t>(tabs->size()))
      return Fail("tab_position", SQLITE_CONSTRAINT);
    tab.url = Text(statement.get(), 2);
    tab.title = Text(statement.get(), 3);
    tab.active = sqlite3_column_int(statement.get(), 4) != 0;
    int step = sqlite3_bind_int64(nav.get(), 1, row);
    if (step != SQLITE_OK) return Fail("navigation_bind", step);
    while ((step = sqlite3_step(nav.get())) == SQLITE_ROW) {
      auto& entries = sqlite3_column_int(nav.get(), 0) == 0 ? tab.back : tab.forward;
      if (entries.size() >= 256) return Fail("navigation_limit", SQLITE_CONSTRAINT);
      entries.push_back(Text(nav.get(), 1));
    }
    if (step != SQLITE_DONE) return Fail("navigation_read", step);
    sqlite3_reset(nav.get());
    tabs->push_back(std::move(tab));
  }
  if (code != SQLITE_DONE) return Fail("tabs_read", code);
  if (!tabs->empty() && std::count_if(tabs->begin(), tabs->end(),
      [](const StoredTab& t) { return t.active; }) != 1) return Fail("active_tab", SQLITE_CONSTRAINT);
  return true;
}
bool BrowserStore::Load(bool guest, BrowserSnapshot* snapshot) {
  loaded_profile_ = -1;
  *snapshot = BrowserSnapshot();
  if (!ListProfiles(&snapshot->profiles)) return false;
  auto meta = Prepare(database_.get(), "SELECT key,value FROM meta");
  if (!meta) return Fail("meta_prepare", sqlite3_errcode(database_.get()));
  int code;
  int64_t active = 0;
  while ((code = sqlite3_step(meta.get())) == SQLITE_ROW) {
    std::string key = Text(meta.get(), 0);
    snapshot->global.emplace(key, Text(meta.get(), 1));
    if (key == "active_profile_id") active = sqlite3_column_int64(meta.get(), 1);
  }
  if (code != SQLITE_DONE) return Fail("meta_read", code);
  auto found = std::find_if(snapshot->profiles.begin(), snapshot->profiles.end(),
                            [active](const StoredProfile& p) { return p.id == active; });
  if (found == snapshot->profiles.end()) return Fail("active_profile", SQLITE_CONSTRAINT);
  if (guest) {
    snapshot->profile.name = "GUEST";
  } else {
    snapshot->profile = *found;
    if (!ReadTabs(active, &snapshot->tabs)) return false;
    auto next = Prepare(database_.get(), "SELECT CAST(value AS INTEGER) FROM profile_settings WHERE profile_id=?1 AND key='next_tab_id'");
    if (!next) return Fail("next_id_prepare", sqlite3_errcode(database_.get()));
    sqlite3_bind_int64(next.get(), 1, active);
    code = sqlite3_step(next.get());
    if (code == SQLITE_ROW) {
      snapshot->next_tab_id = sqlite3_column_int64(next.get(), 0);
      if (snapshot->next_tab_id <= 0 || snapshot->next_tab_id >= INT32_MAX) return Fail("next_tab_id", SQLITE_CONSTRAINT);
    } else if (code != SQLITE_DONE) return Fail("next_id_read", code);
    for (const auto& tab : snapshot->tabs) snapshot->next_tab_id = std::max(snapshot->next_tab_id, tab.id + 1);
  }
  loaded_profile_ = snapshot->profile.id;
  saved_tabs_ = snapshot->tabs;
  saved_next_id_ = snapshot->next_tab_id;
  saved_close_epoch_ = 0;
  return true;
}
bool BrowserStore::SetSetting(int64_t profile, const std::string& key, const std::string& value) {
  if (profile == 0) return true;  // Guest settings are held by the window.
  auto statement = Prepare(database_.get(), "INSERT OR REPLACE INTO profile_settings(profile_id,key,value) VALUES(?1,?2,?3)");
  if (!statement) return Fail("setting_prepare", sqlite3_errcode(database_.get()));
  sqlite3_bind_int64(statement.get(), 1, profile);
  Bind(statement.get(), 2, key);
  Bind(statement.get(), 3, value);
  int code = sqlite3_step(statement.get());
  return code == SQLITE_DONE || Fail("setting_write", code);
}
bool BrowserStore::SetSettings(int64_t profile, const std::map<std::string,std::string>& values) {
  if(profile==0 || values.empty()) return true;
  if(!Execute("BEGIN IMMEDIATE")) return false;
  for(const auto& [key,value]:values) {
    if(!SetSetting(profile,key,value)) { Execute("ROLLBACK");return false; }
  }
  if(!Execute("COMMIT")) { Execute("ROLLBACK");return false; }
  return true;
}
bool BrowserStore::SetGlobal(const std::string& key, const std::string& value) {
  auto statement = Prepare(database_.get(), "INSERT OR REPLACE INTO meta(key,value) VALUES(?1,?2)");
  if (!statement) return Fail("global_prepare", sqlite3_errcode(database_.get()));
  Bind(statement.get(), 1, key);
  Bind(statement.get(), 2, value);
  int code = sqlite3_step(statement.get());
  return code == SQLITE_DONE || Fail("global_write", code);
}
bool BrowserStore::SaveSession(int64_t profile, std::vector<StoredTab> tabs,
                               int64_t next_id, uint64_t close_epoch) {
  if (profile != loaded_profile_) return Fail("session_not_loaded", SQLITE_MISUSE);
  if (profile == 0) return true;
  if (tabs.empty() || tabs.size() > static_cast<size_t>(INT32_MAX) || next_id <= 0 || next_id >= INT32_MAX ||
      std::count_if(tabs.begin(), tabs.end(), [](const StoredTab& t) { return t.active; }) != 1)
    return Fail("invalid_session", SQLITE_CONSTRAINT);
  std::map<int64_t, size_t> previous, wanted;
  for (size_t index = 0; index < tabs.size(); ++index) {
    const auto& tab = tabs[index];
    if (tab.id <= 0 || tab.id >= next_id || tab.url.empty() || tab.back.size() > 256 || tab.forward.size() > 256)
      return Fail("invalid_tab", SQLITE_CONSTRAINT);
    if (!wanted.emplace(tab.id, index).second) return Fail("duplicate_tab", SQLITE_CONSTRAINT);
  }
  for (size_t i = 0; i < saved_tabs_.size(); ++i) {
    const auto id = saved_tabs_[i].id;
    previous.emplace(id, i);
    if (!wanted.count(id) && close_epoch <= saved_close_epoch_)
      return Fail("unintentional_tab_loss", SQLITE_CONSTRAINT);
  }
  if (!Execute("BEGIN IMMEDIATE")) return false;
  bool ok = true;
  for (const auto& [id, index] : previous) {
    auto target = wanted.find(id);
    if (target != wanted.end() && target->second == index) continue;
    // Temporarily park moved rows out of the way of UNIQUE(profile, position).
    const bool removed = target == wanted.end();
    auto change = Prepare(database_.get(), removed ?
        "DELETE FROM tabs WHERE profile_id=?1 AND logical_id=?2" :
        "UPDATE tabs SET position=-position-1 WHERE profile_id=?1 AND logical_id=?2");
    if (!change) { ok = Fail("session_layout_prepare", sqlite3_errcode(database_.get())); break; }
    sqlite3_bind_int64(change.get(), 1, profile);
    sqlite3_bind_int64(change.get(), 2, id);
    int code = sqlite3_step(change.get());
    if (code != SQLITE_DONE || sqlite3_changes(database_.get()) != 1) {
      ok = Fail("session_layout", code == SQLITE_DONE ? SQLITE_CONSTRAINT : code);
      break;
    }
  }
  for (size_t index = 0; ok && index < tabs.size(); ++index) {
    const auto& tab = tabs[index];
    auto found = previous.find(tab.id);
    const auto* old = found == previous.end() ? nullptr : &saved_tabs_[found->second];
    const bool back = !old || old->back != tab.back;
    const bool forward = !old || old->forward != tab.forward;
    if (old && found->second == index && old->url == tab.url &&
        old->title == tab.title && old->active == tab.active && !back && !forward) continue;
    auto change = Prepare(database_.get(), old ?
        "UPDATE tabs SET position=?3,url=?4,title=?5,active=?6 WHERE profile_id=?1 AND logical_id=?2 RETURNING id" :
        "INSERT INTO tabs(profile_id,logical_id,position,url,title,active) VALUES(?1,?2,?3,?4,?5,?6) RETURNING id");
    if (!change) { ok = Fail("session_row_prepare", sqlite3_errcode(database_.get())); break; }
    sqlite3_bind_int64(change.get(), 1, profile);
    sqlite3_bind_int64(change.get(), 2, tab.id);
    sqlite3_bind_int(change.get(), 3, static_cast<int>(index));
    Bind(change.get(), 4, tab.url);
    Bind(change.get(), 5, tab.title);
    sqlite3_bind_int(change.get(), 6, tab.active);
    int code = sqlite3_step(change.get());
    if (code != SQLITE_ROW) {
      ok = Fail("session_row", code == SQLITE_DONE ? SQLITE_CONSTRAINT : code);
      break;
    }
    const int64_t row = sqlite3_column_int64(change.get(), 0);
    code = sqlite3_step(change.get());
    if (code != SQLITE_DONE) { ok = Fail("session_row_finish", code); break; }
    for (int kind : {0, 1}) {
      if (!(kind == 0 ? back : forward)) continue;
      if (old) {
        auto erase = Prepare(database_.get(), "DELETE FROM tab_navigation WHERE tab_id=?1 AND kind=?2");
        if (!erase) { ok = Fail("session_nav_delete_prepare", sqlite3_errcode(database_.get())); break; }
        sqlite3_bind_int64(erase.get(), 1, row);
        sqlite3_bind_int(erase.get(), 2, kind);
        code = sqlite3_step(erase.get());
        if (code != SQLITE_DONE) { ok = Fail("session_nav_delete", code); break; }
      }
      const auto& entries = kind == 0 ? tab.back : tab.forward;
      for (size_t position = 0; ok && position < entries.size(); ++position) {
        auto nav = Prepare(database_.get(), "INSERT INTO tab_navigation(tab_id,kind,position,url) VALUES(?1,?2,?3,?4)");
        if (!nav) { ok = Fail("session_nav_prepare", sqlite3_errcode(database_.get())); break; }
        sqlite3_bind_int64(nav.get(), 1, row);
        sqlite3_bind_int(nav.get(), 2, kind);
        sqlite3_bind_int(nav.get(), 3, static_cast<int>(position));
        Bind(nav.get(), 4, entries[position]);
        code = sqlite3_step(nav.get());
        ok = code == SQLITE_DONE || Fail("session_nav_write", code);
      }
    }
  }
  ok = ok && (next_id == saved_next_id_ || SetSetting(profile, "next_tab_id", std::to_string(next_id)));
  ok = ok && Execute("COMMIT");
  if (!ok) {
    int code = error_code_;
    std::string message = error_;
    Execute("ROLLBACK");
    error_code_ = code;
    error_ = std::move(message);
    return false;
  }
  saved_tabs_ = std::move(tabs);
  saved_next_id_ = next_id;
  saved_close_epoch_ = std::max(saved_close_epoch_, close_epoch);
  return true;
}
bool BrowserStore::CreateProfile(const std::string& name, int64_t* id) {
  std::string normalized;
  if (!NormalizeName(name, &normalized)) return Fail("profile_name", SQLITE_CONSTRAINT);
  auto insert = Prepare(database_.get(), "INSERT INTO profiles(name,is_default,created_at,last_used_at) "
      "SELECT ?1,0,?2,?2 WHERE (SELECT count(*) FROM profiles)<8 AND length(?1)<=20");
  if (!insert) return Fail("profile_create_prepare", sqlite3_errcode(database_.get()));
  Bind(insert.get(), 1, normalized);
  sqlite3_bind_int64(insert.get(), 2, Now());
  int code = sqlite3_step(insert.get());
  if (code != SQLITE_DONE || sqlite3_changes(database_.get()) != 1) return Fail("profile_create", code == SQLITE_DONE ? SQLITE_CONSTRAINT : code);
  *id = sqlite3_last_insert_rowid(database_.get());
  return true;
}
bool BrowserStore::RenameProfile(int64_t id, const std::string& name) {
  std::string normalized;
  if (!NormalizeName(name, &normalized)) return Fail("profile_name", SQLITE_CONSTRAINT);
  auto update = Prepare(database_.get(), "UPDATE profiles SET name=?1 WHERE id=?2 AND length(?1)<=20");
  if (!update) return Fail("profile_rename_prepare", sqlite3_errcode(database_.get()));
  Bind(update.get(), 1, normalized);
  sqlite3_bind_int64(update.get(), 2, id);
  int code = sqlite3_step(update.get());
  return (code == SQLITE_DONE && sqlite3_changes(database_.get()) == 1) || Fail("profile_rename", code == SQLITE_DONE ? SQLITE_CONSTRAINT : code);
}
bool BrowserStore::SetActiveProfile(int64_t id) {
  // Make existence validation and metadata update one write statement. Keeping
  // a SELECT cursor open here prevents the normal busy timeout on WAL upgrade.
  auto statement = Prepare(database_.get(), "INSERT OR REPLACE INTO meta(key,value) "
      "SELECT 'active_profile_id',CAST(id AS TEXT) FROM profiles WHERE id=?1");
  if (!statement) return Fail("profile_active_prepare", sqlite3_errcode(database_.get()));
  sqlite3_bind_int64(statement.get(), 1, id);
  int code = sqlite3_step(statement.get());
  if (code != SQLITE_DONE) return Fail("profile_active_write", code);
  return sqlite3_changes(database_.get()) == 1 || Fail("profile_not_found", SQLITE_NOTFOUND);
}
bool BrowserStore::CompleteProfileTransaction(bool ok) {
  if(ok && Execute("COMMIT")) return true;
  const int code=error_code_;const std::string message=error_;
  Execute("ROLLBACK");error_code_=code;error_=message;return false;
}
bool BrowserStore::SelectProfile(int64_t id,bool guest) {
  if(loaded_profile_<0 || (guest ? id!=0 : id<=0)) return Fail("profile_choice_invalid",SQLITE_MISUSE);
  if(!Execute("BEGIN IMMEDIATE")) return false;
  return CompleteProfileTransaction((guest || SetActiveProfile(id)) &&
      SetGlobal("session_profile_mode",guest?"guest":"persistent"));
}
bool BrowserStore::ScheduleProfileDeletion(int64_t current,int64_t fallback) {
  if(current<=0 || current!=loaded_profile_ || current==fallback)
    return Fail("profile_delete_choice_invalid",SQLITE_MISUSE);
  if(!Execute("BEGIN IMMEDIATE")) return false;
  auto validate=Prepare(database_.get(),"SELECT id FROM profiles WHERE id=?1 AND is_default=0 "
      "AND EXISTS(SELECT 1 FROM profiles WHERE id=?2 AND is_default=1)");
  bool ok=validate!=nullptr;
  if(!ok) Fail("profile_delete_choice_prepare",sqlite3_errcode(database_.get()));
  else {
    sqlite3_bind_int64(validate.get(),1,current);sqlite3_bind_int64(validate.get(),2,fallback);
    int code=sqlite3_step(validate.get());
    ok=code==SQLITE_ROW;
    if(!ok) Fail("profile_delete_choice",code==SQLITE_DONE?SQLITE_CONSTRAINT:code);
  }
  validate.reset();
  return CompleteProfileTransaction(ok && SetGlobal("pen_delete_profile","v1:"+std::to_string(current)+":"+std::to_string(fallback)) &&
      SetActiveProfile(fallback) && SetGlobal("session_profile_mode","persistent"));
}
bool BrowserStore::DeleteProfile(int64_t id) {
  auto statement = Prepare(database_.get(), "DELETE FROM profiles WHERE id=?1 AND is_default=0 "
      "AND id!=CAST((SELECT value FROM meta WHERE key='active_profile_id') AS INTEGER)");
  if (!statement) return Fail("profile_delete_prepare", sqlite3_errcode(database_.get()));
  sqlite3_bind_int64(statement.get(), 1, id);
  int code = sqlite3_step(statement.get());
  return (code == SQLITE_DONE && sqlite3_changes(database_.get()) == 1) || Fail("profile_delete", code == SQLITE_DONE ? SQLITE_CONSTRAINT : code);
}
int64_t BrowserStore::RecordVisit(int64_t profile, const std::string& url, const std::string& title) {
  if (profile == 0) return 0;
  if (!Execute("BEGIN IMMEDIATE")) return -1;
  auto insert = Prepare(database_.get(), "INSERT INTO visits(profile_id,url,title,visited_at) VALUES(?1,?2,?3,?4)");
  bool ok = insert != nullptr;
  if (ok) {
    sqlite3_bind_int64(insert.get(), 1, profile);
    Bind(insert.get(), 2, url);
    Bind(insert.get(), 3, title);
    sqlite3_bind_int64(insert.get(), 4, Now());
    ok = sqlite3_step(insert.get()) == SQLITE_DONE;
  }
  int64_t id = sqlite3_last_insert_rowid(database_.get());
  auto prune = Prepare(database_.get(), "DELETE FROM visits WHERE profile_id=?1 AND id NOT IN "
      "(SELECT id FROM visits WHERE profile_id=?1 ORDER BY visited_at DESC,id DESC LIMIT 1000)");
  ok = ok && prune != nullptr;
  if (ok) { sqlite3_bind_int64(prune.get(), 1, profile); ok = sqlite3_step(prune.get()) == SQLITE_DONE; }
  if (!ok) { Fail("record_visit", sqlite3_errcode(database_.get())); Execute("ROLLBACK"); return -1; }
  if (!Execute("COMMIT")) { Execute("ROLLBACK"); return -1; }
  return id;
}
bool BrowserStore::UpdateVisitTitle(int64_t id, const std::string& title) {
  if (id == 0) return true;
  auto statement = Prepare(database_.get(), "UPDATE visits SET title=?1 WHERE id=?2");
  if (!statement) return Fail("visit_title_prepare", sqlite3_errcode(database_.get()));
  Bind(statement.get(), 1, title);
  sqlite3_bind_int64(statement.get(), 2, id);
  int code = sqlite3_step(statement.get());
  return code == SQLITE_DONE || Fail("visit_title", code);
}
bool BrowserStore::UpdateVisit(int64_t profile, int64_t id, const std::string& url,
                               const std::string& title) {
  if (profile == 0 || id <= 0) return true;
  auto statement = Prepare(database_.get(), "UPDATE visits SET url=?1,title=?2 WHERE id=?3 AND profile_id=?4");
  if (!statement) return Fail("visit_update_prepare", sqlite3_errcode(database_.get()));
  Bind(statement.get(), 1, url);
  Bind(statement.get(), 2, title);
  sqlite3_bind_int64(statement.get(), 3, id);
  sqlite3_bind_int64(statement.get(), 4, profile);
  int code = sqlite3_step(statement.get());
  // A cleared/pruned visit stays deleted; replacement must never recreate it.
  return code == SQLITE_DONE || Fail("visit_update", code);
}
NavigationVisit::NavigationVisit(int64_t profile) : profile_(profile) {}
NavigationVisit::~NavigationVisit() = default;

bool NavigationVisit::Queue(const std::string& url, const std::string& title) {
  std::lock_guard<std::mutex> lock(mutex_);
  if (url_ == url && title_ == title) return false;
  url_ = url;
  title_ = title;
  if (queued_) return false;
  queued_ = true;
  return true;
}
bool NavigationVisit::Write(BrowserStore* store) {
  std::string url, title;
  {
    std::lock_guard<std::mutex> lock(mutex_);
    url = url_;
    title = title_;
    queued_ = false;
  }
  if (id_ == 0) {
    id_ = store->RecordVisit(profile_, url, title);
    return id_ > 0 || profile_ == 0;
  }
  return store->UpdateVisit(profile_, id_, url, title);
}
bool BrowserStore::ListPages(int64_t profile, bool bookmarks, int offset, int limit,
                            std::vector<StoredPage>* pages) {
  pages->clear();
  if (profile == 0) return true;
  if (offset < 0 || limit < 1 || limit > 1000) return Fail("page_bounds", SQLITE_MISUSE);
  auto statement = Prepare(database_.get(), bookmarks ?
      "SELECT id,url,title,created_at FROM bookmarks WHERE profile_id=?1 ORDER BY created_at DESC,id DESC LIMIT ?2 OFFSET ?3" :
      "SELECT id,url,title,visited_at FROM visits WHERE profile_id=?1 ORDER BY visited_at DESC,id DESC LIMIT ?2 OFFSET ?3");
  if (!statement) return Fail("pages_prepare", sqlite3_errcode(database_.get()));
  sqlite3_bind_int64(statement.get(), 1, profile);
  sqlite3_bind_int(statement.get(), 2, limit);
  sqlite3_bind_int(statement.get(), 3, offset);
  int code;
  while ((code = sqlite3_step(statement.get())) == SQLITE_ROW)
    pages->push_back({sqlite3_column_int64(statement.get(), 0), Text(statement.get(), 1),
                     Text(statement.get(), 2), sqlite3_column_int64(statement.get(), 3)});
  return code == SQLITE_DONE || Fail("pages_read", code);
}
bool BrowserStore::ReadPageWindow(int64_t profile, bool bookmarks, int offset, int page_size,
                                 StoredPageWindow* window) {
  *window = StoredPageWindow();
  if(offset<0 || page_size<1 || page_size>=1000) return Fail("page_window_bounds",SQLITE_MISUSE);
  if(profile==0) return true;
  window->offset=offset;
  if(!ListPages(profile,bookmarks,offset,page_size+1,&window->pages)) return false;
  if(window->pages.empty() && offset>0) {
    auto count=Prepare(database_.get(),bookmarks ? "SELECT count(*) FROM bookmarks WHERE profile_id=?1" :
                                                "SELECT count(*) FROM visits WHERE profile_id=?1");
    if(!count) return Fail("page_count_prepare",sqlite3_errcode(database_.get()));
    sqlite3_bind_int64(count.get(),1,profile);
    int code=sqlite3_step(count.get());
    if(code!=SQLITE_ROW) return Fail("page_count_read",code);
    auto total=sqlite3_column_int64(count.get(),0);
    if(total<0 || total>INT32_MAX) return Fail("page_count_limit",SQLITE_TOOBIG);
    window->offset=total ? static_cast<int>((total-1)/page_size*page_size) : 0;
    if(!ListPages(profile,bookmarks,window->offset,page_size+1,&window->pages)) return false;
  }
  window->has_next=window->pages.size()>static_cast<size_t>(page_size);
  if(window->has_next) window->pages.resize(page_size);
  return true;
}
bool BrowserStore::ToggleBookmark(int64_t profile, const std::string& url, const std::string& title) {
  if (profile == 0) return true;
  if (!Execute("BEGIN IMMEDIATE")) return false;
  auto erase = Prepare(database_.get(), "DELETE FROM bookmarks WHERE profile_id=?1 AND url=?2");
  bool ok = erase != nullptr;
  if (ok) { sqlite3_bind_int64(erase.get(), 1, profile); Bind(erase.get(), 2, url); ok = sqlite3_step(erase.get()) == SQLITE_DONE; }
  if (ok && sqlite3_changes(database_.get()) == 0) {
    auto insert = Prepare(database_.get(), "INSERT INTO bookmarks(profile_id,url,title,created_at) VALUES(?1,?2,?3,?4)");
    ok = insert != nullptr;
    if (ok) {
      sqlite3_bind_int64(insert.get(), 1, profile); Bind(insert.get(), 2, url); Bind(insert.get(), 3, title);
      sqlite3_bind_int64(insert.get(), 4, Now()); ok = sqlite3_step(insert.get()) == SQLITE_DONE;
    }
  }
  if (!ok) { Fail("bookmark_toggle", sqlite3_errcode(database_.get())); Execute("ROLLBACK"); return false; }
  if (Execute("COMMIT")) return true;
  Execute("ROLLBACK");
  return false;
}
bool BrowserStore::DeletePage(int64_t profile, bool bookmark, int64_t id) {
  if (profile == 0) return true;
  auto statement = Prepare(database_.get(), bookmark ?
      "DELETE FROM bookmarks WHERE profile_id=?1 AND id=?2" : "DELETE FROM visits WHERE profile_id=?1 AND id=?2");
  if (!statement) return Fail("page_delete_prepare", sqlite3_errcode(database_.get()));
  sqlite3_bind_int64(statement.get(), 1, profile);
  sqlite3_bind_int64(statement.get(), 2, id);
  int code = sqlite3_step(statement.get());
  return code == SQLITE_DONE || Fail("page_delete", code);
}
bool BrowserStore::ClearHistory(int64_t profile) {
  if (profile == 0) return true;
  auto statement = Prepare(database_.get(), "DELETE FROM visits WHERE profile_id=?1");
  if (!statement) return Fail("history_clear_prepare", sqlite3_errcode(database_.get()));
  sqlite3_bind_int64(statement.get(), 1, profile);
  int code = sqlite3_step(statement.get());
  return code == SQLITE_DONE || Fail("history_clear", code);
}
}  // namespace pen
