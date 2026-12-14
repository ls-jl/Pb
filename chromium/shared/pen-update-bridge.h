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
// Native-only journal shared by the Chromium/libc++ child and Falcon/libstdc++
// parent. No C++ object crosses either process or ABI boundary.
#ifndef PEN_UPDATE_BRIDGE_H_
#define PEN_UPDATE_BRIDGE_H_
#include <cerrno>
#include <cstdint>
#include <cstdlib>
#include <fcntl.h>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

namespace pen_update_bridge {
constexpr const char* kAppId = "8001237796221269";
inline void Need(bool ok, const char* reason) {
  if (!ok) throw std::runtime_error(reason);
}
struct Fd {
  int value;
  explicit Fd(int n) : value(n) { Need(n >= 0, "update_open_failed"); }
  ~Fd() { close(value); }
  Fd(const Fd&) = delete;
  Fd& operator=(const Fd&) = delete;
};
inline bool Hex(const std::string& s, size_t length) {
  return s.size() == length && s.find_first_not_of("0123456789abcdef") == s.npos;
}
inline bool Uuid(const std::string& s) {
  if (s.size() != 36) return false;
  for (size_t i = 0; i < s.size(); ++i) {
    if (i == 8 || i == 13 || i == 18 || i == 23) { if (s[i] != '-') return false; }
    else if (std::string("0123456789abcdef").find(s[i]) == std::string::npos) return false;
  }
  return true;
}
inline uint64_t Integer(const std::string& s) {
  Need(!s.empty() && s.size() <= 19 && (s.size() == 1 || s[0] != '0'), "update_integer");
  uint64_t n = 0;
  for (char c : s) {
    Need(c >= '0' && c <= '9' && n <= (UINT64_MAX - unsigned(c - '0')) / 10, "update_integer");
    n = n * 10 + unsigned(c - '0');
  }
  return n;
}
inline bool Version(const std::string& s) {
  std::istringstream input(s); std::string part; unsigned count = 0;
  try {
    while (std::getline(input, part, '.')) {
      if (++count > 3 || Integer(part) > UINT32_MAX) return false;
    }
  } catch (...) { return false; }
  return count == 3 && !s.empty() && s.back() != '.';
}
inline void Private(int fd, bool directory) {
  struct stat st{};
  Need(!fstat(fd, &st) && st.st_uid == geteuid() &&
      (st.st_mode & 07777) == (directory ? 0700 : 0600) &&
      (directory ? S_ISDIR(st.st_mode) : S_ISREG(st.st_mode) && st.st_nlink == 1),
      "update_private_permissions");
}
inline int Directory(const std::string& path) {
  Need(!path.empty() && path[0] == '/' && path.back() != '/', "update_absolute_path");
  int fd = open("/", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
  Need(fd >= 0, "update_root");
  try {
    std::istringstream input(path.substr(1)); std::string name;
    while (std::getline(input, name, '/')) {
      if (name.empty()) continue; // Falcon may publish its own data path with //.
      Need(name != "." && name != ".." && name.find('\0') == name.npos, "update_path_component");
      int next = openat(fd, name.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
      Need(next >= 0, "update_directory"); close(fd); fd = next;
    }
    Private(fd, true); return fd;
  } catch (...) { close(fd); throw; }
}
inline int Child(int parent, const std::string& name, bool create = false) {
  Need(!name.empty() && name.find('/') == name.npos && name != "." && name != "..", "update_child");
  if (create) Need(!mkdirat(parent, name.c_str(), 0700) || errno == EEXIST, "update_mkdir");
  Fd child(openat(parent, name.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
  Private(child.value, true); return fcntl(child.value, F_DUPFD_CLOEXEC, 3);
}
inline std::string Read(int dir, const std::string& name, size_t maximum = 8192) {
  Fd file(openat(dir, name.c_str(), O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC));
  Private(file.value, false);
  struct stat st{}; Need(!fstat(file.value, &st) && st.st_size >= 0 &&
      uint64_t(st.st_size) <= maximum, "update_record_limit");
  std::string out; char bytes[1024];
  for (;;) {
    ssize_t n = read(file.value, bytes, sizeof(bytes));
    if (n < 0 && errno == EINTR) continue;
    Need(n >= 0 && out.size() + (n > 0 ? size_t(n) : 0) <= maximum, "update_record_read");
    if (!n) return out;
    out.append(bytes, size_t(n));
  }
}
inline void Atomic(int dir, const std::string& name, const std::string& bytes) {
  Need(bytes.size() <= 8192, "update_record_limit");
  // The caller holds the one bridge lock. A pre-rename crash can leave only
  // this uncommitted file; the authoritative record must never be replaced by
  // its bytes. Remove a private orphan so reconciliation can still commit.
  const std::string temporary = name + ".new";
  struct stat orphan{};
  if (!fstatat(dir, temporary.c_str(), &orphan, AT_SYMLINK_NOFOLLOW)) {
    Fd stale(openat(dir, temporary.c_str(), O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC));
    Private(stale.value, false);
    Need(!unlinkat(dir, temporary.c_str(), 0) && !fsync(dir), "update_orphan_sync");
  } else Need(errno == ENOENT, "update_orphan_stat");
  Fd file(openat(dir, temporary.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600));
  try {
    for (size_t at = 0; at < bytes.size();) {
      const auto remaining = bytes.substr(at);
      ssize_t n = write(file.value, remaining.data(), remaining.size());
      if (n < 0 && errno == EINTR) continue;
      Need(n > 0, "update_record_write"); at += size_t(n);
    }
    Need(!fsync(file.value) && !renameat(dir, temporary.c_str(), dir, name.c_str()) && !fsync(dir), "update_record_sync");
  } catch (...) { unlinkat(dir, temporary.c_str(), 0); throw; }
}
using Fields = std::map<std::string, std::string>;
inline Fields Decode(const std::string& bytes) {
  Fields out; std::istringstream input(bytes); std::string line;
  Need(!bytes.empty() && bytes.back() == '\n' && bytes.size() <= 8192, "update_record_format");
  while (std::getline(input, line)) {
    const auto split = line.find('=');
    Need(split != line.npos && split && split < 64 &&
        line.find_first_of("\r\0", 0, 2) == line.npos &&
        out.emplace(line.substr(0, split), line.substr(split + 1)).second, "update_record_format");
  }
  return out;
}
inline std::string Encode(const Fields& values) {
  std::string out;
  for (const auto& entry : values) {
    Need(entry.first.find_first_of("=\r\n") == entry.first.npos &&
        entry.second.find_first_of("\r\n") == entry.second.npos &&
        entry.second.find('\0') == entry.second.npos, "update_record_format");
    out += entry.first + "=" + entry.second + "\n";
  }
  return out;
}
inline const std::string& Get(const Fields& f, const char* key) {
  auto found = f.find(key); Need(found != f.end(), "update_record_missing"); return found->second;
}
inline void Validate(const Fields& f) {
  Need(Get(f, "schema") == "1" && Get(f, "appid") == kAppId && Uuid(Get(f, "operation")) &&
      Hex(Get(f, "session"), 32) && Version(Get(f, "current")) && Version(Get(f, "target")) &&
      Hex(Get(f, "sha256"), 64) && Hex(Get(f, "contract"), 64) &&
      Integer(Get(f, "bytes")) > 0 && Integer(Get(f, "bytes")) <= 1024ULL * 1024 * 1024 &&
      Integer(Get(f, "generation")) > 0 && Integer(Get(f, "generation")) <= UINT32_MAX &&
      Integer(Get(f, "supervisor")) > 1 && Integer(Get(f, "birth")) > 0,
      "update_record_identity");
  const std::string stage = Get(f, "stage");
  Need(stage == "prepared" || stage == "stopping" || stage == "accepted" ||
      stage == "submitted" || stage == "unknown" || stage == "installed" ||
      stage == "cancelled" || stage == "failed" || stage == "complete", "update_record_stage");
  Need(Get(f, "reopen") == "0" || Get(f, "reopen") == "1", "update_record_reopen");
  for (const char* name : {"app","engine","jsapi","jsapi_build","old_app","old_engine","old_contract","old_jsapi_build","old_jsapi"})
    Need(Hex(Get(f,name),64),"update_record_build_binding");
  const auto& library=Get(f,"old_jsapi_name");
  Need(!library.empty()&&library.size()<255&&library.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.-")==library.npos,"update_record_library");
}
inline uint64_t Birth(int pid) {
  Fd file(open(("/proc/" + std::to_string(pid) + "/stat").c_str(), O_RDONLY | O_CLOEXEC));
  char bytes[8192]; ssize_t n = read(file.value, bytes, sizeof(bytes));
  Need(n > 0 && size_t(n) < sizeof(bytes), "update_process_identity");
  std::string text(bytes, size_t(n)); const auto end = text.rfind(')');
  Need(end != text.npos, "update_process_identity");
  std::istringstream input(text.substr(end + 2)); std::string word;
  for (unsigned field = 3; field <= 22; ++field) Need(bool(input >> word), "update_process_identity");
  return Integer(word);
}
inline bool Submitted(const Fields& f) {
  const auto& stage = Get(f, "stage");
  return stage == "accepted" || stage == "submitted" || stage == "unknown" || stage == "installed" || stage == "complete";
}
// Entire journal transaction is held under this lock, including accepted and
// native package-manager submission. The lock is NOT held waiting for callback.
class Journal {
 public:
  explicit Journal(const std::string& workdir, bool wait = false);
  ~Journal();
  std::string Active() const {
    struct stat st{};
    if (fstatat(updates_.value, "bridge.active", &st, AT_SYMLINK_NOFOLLOW)) {
      Need(errno == ENOENT, "update_active_read"); return {};
    }
    std::string id = Read(updates_.value, "bridge.active", 64);
    Need(id.size() == 37 && id.back() == '\n' && Uuid(id.substr(0, 36)), "update_active_identity");
    return id.substr(0, 36);
  }
  int Operation(const std::string& id, bool create = false) const {
    Need(Uuid(id), "update_operation_identity");
    if (create) Need(!mkdirat(operations_.value, id.c_str(), 0700), "update_operation_exists");
    return Child(operations_.value, id);
  }
  Fields Load(const std::string& id) const {
    Need(Active() == id, "update_stale_operation");
    Fd dir(Operation(id)); auto f = Decode(Read(dir.value, "install.v1"));
    Validate(f); Need(Get(f, "operation") == id, "update_stale_operation"); return f;
  }
  void Save(const Fields& f) const {
    Validate(f); Need(Active() == Get(f, "operation"), "update_stale_operation");
    auto previous = Load(Get(f, "operation"));
    const auto& old = Get(previous,"stage"); const auto& next = Get(f,"stage");
    Need(next == old ||
        (old == "prepared" && (next == "stopping" || next == "cancelled" || next == "failed")) ||
        (old == "stopping" && (next == "accepted" || next == "cancelled" || next == "failed")) ||
        (old == "accepted" && (next == "submitted" || next == "unknown" || next == "installed")) ||
        (old == "submitted" && (next == "unknown" || next == "installed")) ||
        (old == "unknown" && (next == "installed" || (next == "failed" &&
            f.count("pm_result") && Get(f,"pm_result") != "0"))) ||
        (old == "installed" && next == "complete"), "update_invalid_transition");
    Need(Get(previous,"reopen") != "0" || Get(f,"reopen") == "0", "update_cancel_is_terminal");
    for (const auto& entry : previous) {
      if (entry.first == "stage" || entry.first == "reopen") continue;
      Need(f.count(entry.first) && f.at(entry.first) == entry.second, "update_immutable_identity");
    }
    Fd dir(Operation(Get(f, "operation"))); Atomic(dir.value, "install.v1", Encode(f));
  }
  void Prepare(const Fields& f, const std::string& candidate) const {
    Validate(f); Need(Get(f, "stage") == "prepared", "update_prepare_stage");
    Need(!StopRequested(Get(f,"session")),"update_session_cancelled");
    struct stat stopped{};
    if (!fstatat(updates_.value,"cancelled-session",&stopped,AT_SYMLINK_NOFOLLOW))
      Need(Read(updates_.value,"cancelled-session",64) != Get(f,"session")+"\n", "update_session_cancelled");
    else Need(errno == ENOENT,"update_cancel_read");
    const auto old = Active();
    if (!old.empty()) {
      const auto previous = Load(old); const auto& stage = Get(previous, "stage");
      Need(stage == "cancelled" || stage == "failed" || stage == "complete", "update_operation_pending");
    }
    Fd dir(Operation(Get(f, "operation"), true));
    Fd parent(Directory(candidate.substr(0, candidate.rfind('/'))));
    Need(candidate.substr(candidate.rfind('/') + 1) == "candidate.amr", "update_candidate_name");
    Fd package(openat(parent.value, "candidate.amr", O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC));
    Private(package.value, false);
    struct stat st{}; Need(!fstat(package.value, &st) && uint64_t(st.st_size) == Integer(Get(f, "bytes")), "update_candidate_size");
    Atomic(dir.value, "install.v1", Encode(f));
    Need(!syscall(SYS_renameat2, parent.value, "candidate.amr", dir.value, "package.amr", 1U) &&
        !fsync(parent.value) && !fsync(dir.value) && !fsync(operations_.value), "update_candidate_publish");
    Atomic(updates_.value, "bridge.active", Get(f, "operation") + "\n");
  }
  void CancelSession(const std::string& session) const {
    Need(Hex(session,32),"update_cancel_session");
    Atomic(updates_.value,"cancelled-session",session+"\n");
    const auto id=Active();if(id.empty())return;
    auto job=Load(id);if(Get(job,"session")!=session)return;
    job["reopen"]="0";
    if(Get(job,"stage")=="prepared" || Get(job,"stage")=="stopping")job["stage"]="cancelled";
    Save(job);
  }
  void Released(const Fields& f) const {
    auto release = f; release["stage"] = "stopping";
    Fd dir(Operation(Get(f, "operation")));
    for (const char* name : {"browser", "weston", "gpu", "planes", "modules", "capture", "ipc"})
      release[name] = "1";
    Atomic(dir.value, "release.v1", Encode(release));
    auto next = f; next["stage"] = "stopping"; Save(next);
  }
  void RequireReleased(const Fields& f) const {
    if(StopRequested(Get(f,"session"))) {
      CancelSession(Get(f,"session"));
      throw std::runtime_error("update_session_cancelled");
    }
    Fd dir(Operation(Get(f, "operation")));
    const auto release = Decode(Read(dir.value, "release.v1"));
    for (const char* name : {"operation", "session", "generation", "supervisor", "birth", "sha256", "target"})
      Need(Get(release, name) == Get(f, name), "update_stale_release");
    for (const char* name : {"browser", "weston", "gpu", "planes", "modules", "capture", "ipc"})
      Need(Get(release, name) == "1", "update_release_incomplete");
    struct stat st{};
    Need(lstat(("/proc/" + Get(f, "supervisor")).c_str(), &st) && errno == ENOENT,
        "update_supervisor_not_reaped");
  }
 private:
  bool StopRequested(const std::string& session) const {
    struct stat info{};
    if(fstatat(work_.value,"browser-stop.request",&info,AT_SYMLINK_NOFOLLOW)) {
      Need(errno==ENOENT,"update_stop_read");return false;
    }
    const auto value=Read(work_.value,"browser-stop.request",64);
    return value==session||value==session+"\n";
  }
  Fd work_, updates_, lock_, operations_;
};
inline Journal::Journal(const std::string& workdir, bool wait)
    : work_(Directory(workdir)), updates_(Child(work_.value, "updates", true)),
      lock_(openat(updates_.value, "bridge.lock", O_RDWR | O_CREAT | O_NOFOLLOW | O_CLOEXEC, 0600)),
      operations_(Child(updates_.value, "operations", true)) {
  Private(lock_.value, false);
  Need(!flock(lock_.value, LOCK_EX | (wait ? 0 : LOCK_NB)), "update_busy");
}
inline Journal::~Journal() = default;
inline std::string Package(const std::string& workdir, const std::string& id) {
  Need(Uuid(id), "update_operation_identity");
  return workdir + "/updates/operations/" + id + "/package.amr";
}
inline void Cancel(const std::string& workdir, const std::string& id) {
  Journal journal(workdir,true); auto f = journal.Load(id);
  f["reopen"] = "0";
  if (Get(f,"stage")=="prepared" || Get(f,"stage")=="stopping") f["stage"] = "cancelled";
  journal.Save(f);
}
} // namespace pen_update_bridge
#endif
