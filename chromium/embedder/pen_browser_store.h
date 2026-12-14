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
#ifndef PEN_BROWSER_STORE_H_
#define PEN_BROWSER_STORE_H_

#include <cstdint>
#include <atomic>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

struct sqlite3;
namespace pen {
struct StoredTab {
  StoredTab();
  StoredTab(const StoredTab&);
  StoredTab& operator=(const StoredTab&);
  StoredTab(StoredTab&&) noexcept;
  StoredTab& operator=(StoredTab&&) noexcept;
  ~StoredTab();
  int64_t id = 0;
  std::string url;
  std::string title;
  bool active = false;
  std::vector<std::string> back;
  std::vector<std::string> forward;
};
struct StoredProfile {
  StoredProfile();
  StoredProfile(const StoredProfile&);
  StoredProfile& operator=(const StoredProfile&);
  StoredProfile(StoredProfile&&) noexcept;
  StoredProfile& operator=(StoredProfile&&) noexcept;
  ~StoredProfile();
  int64_t id = 0;
  std::string name;
  bool is_default = false;
  std::map<std::string, std::string> settings;
};
struct StoredPage {
  int64_t id;
  std::string url;
  std::string title;
  int64_t timestamp;
};
struct StoredPageWindow {
  std::vector<StoredPage> pages;
  int offset = 0;
  bool has_next = false;
};
struct BrowserSnapshot {
  BrowserSnapshot();
  BrowserSnapshot(const BrowserSnapshot&);
  BrowserSnapshot& operator=(const BrowserSnapshot&);
  BrowserSnapshot(BrowserSnapshot&&) noexcept;
  BrowserSnapshot& operator=(BrowserSnapshot&&) noexcept;
  ~BrowserSnapshot();
  StoredProfile profile;
  std::vector<StoredProfile> profiles;
  std::vector<StoredTab> tabs;
  std::map<std::string, std::string> global;
  int64_t next_tab_id = 1;
};
struct CloseBrowserDatabase { void operator()(sqlite3*) const; };
struct ProfileDeletionIntent {
  enum class Kind { kNone, kLegacy, kCommitted, kInvalid };
  Kind kind=Kind::kInvalid;
  int64_t target=0;
  int64_t fallback=0;
};
ProfileDeletionIntent ParseProfileDeletionIntent(const std::string&);

// Except BeginShutdown(), calls/destruction belong to one sequenced IO runner.
// Existing databases and their WAL/SHM are never renamed/deleted for recovery.
class BrowserStore {
 public:
  BrowserStore();
  ~BrowserStore();
  bool Open(const std::string& directory);
  // Thread-safe while the owner holds this store alive; never touches SQLite.
  // One deadline covers pending work and the final save, not one per statement.
  void BeginShutdown();
  bool Load(bool guest, BrowserSnapshot*);
  bool SaveSession(int64_t profile, std::vector<StoredTab>, int64_t next_id,
                   uint64_t explicit_close_epoch);
  bool SetSetting(int64_t profile, const std::string& key, const std::string& value);
  bool SetSettings(int64_t profile, const std::map<std::string,std::string>& values);
  bool SetGlobal(const std::string& key, const std::string& value);
  bool ListProfiles(std::vector<StoredProfile>*);
  bool CreateProfile(const std::string& name, int64_t* id);
  bool RenameProfile(int64_t id, const std::string& name);
  bool SetActiveProfile(int64_t id);
  bool SelectProfile(int64_t id, bool guest);
  bool ScheduleProfileDeletion(int64_t current, int64_t fallback);
  bool DeleteProfile(int64_t id);
  int64_t RecordVisit(int64_t profile, const std::string& url, const std::string& title);
  bool UpdateVisit(int64_t profile, int64_t visit, const std::string& url,
                   const std::string& title);
  bool ListPages(int64_t profile, bool bookmarks, int offset, int limit,
                 std::vector<StoredPage>*);
  bool ReadPageWindow(int64_t profile, bool bookmarks, int offset, int page_size,
                      StoredPageWindow*);
  bool ToggleBookmark(int64_t profile, const std::string& url, const std::string& title);
  bool DeletePage(int64_t profile, bool bookmark, int64_t id);
  bool ClearHistory(int64_t profile);
  const std::string& error() const { return error_; }
  int error_code() const { return error_code_; }
 private:
  static int WaitForWriter(void*, int attempts);
  bool Execute(const char* sql);
  bool Fail(const char* operation, int code);
  bool Check(sqlite3* database);
  bool Initialize(const std::string& directory, const std::string& target);
  bool Publish(const std::string& temporary, const std::string& target);
  bool ReadSettings(StoredProfile*);
  bool ReadTabs(int64_t profile, std::vector<StoredTab>*);
  bool CompleteProfileTransaction(bool ok);
  std::unique_ptr<sqlite3, CloseBrowserDatabase> database_;
  int lock_fd_ = -1;
  std::string error_;
  int error_code_ = 0;
  int64_t loaded_profile_ = -1;
  std::vector<StoredTab> saved_tabs_;
  int64_t saved_next_id_ = 0;
  uint64_t saved_close_epoch_ = 0;
  std::atomic<int64_t> shutdown_deadline_ns_{0};
  int64_t writer_deadline_ns_ = 0;  // IO sequence only.
};

// One browser-history visit, not one document or session-history entry. UI
// updates merge while its IO task is queued; only the IO sequence touches id_.
class NavigationVisit {
 public:
  explicit NavigationVisit(int64_t profile);
  ~NavigationVisit();
  // True means the caller must enqueue one Write on the store's IO sequence.
  bool Queue(const std::string& url, const std::string& title);
  bool Write(BrowserStore* store);
 private:
  const int64_t profile_;
  int64_t id_ = 0;
  std::mutex mutex_;
  std::string url_;
  std::string title_;
  bool queued_ = false;
};
}  // namespace pen
#endif
