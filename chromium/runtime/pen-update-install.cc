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
#include "pen-update-install.h"
#include "pen-update-native-adapter.h"

#include <glib.h>
#include <json/json.h>
#include <dirent.h>
#include <fcntl.h>
#include <signal.h>
#include <sys/file.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <linux/audit.h>
#include <linux/sched.h>
#include <cstddef>

#include <array>
#include <chrono>
#include <cstring>
#include <memory>
#include <algorithm>
#include <stdexcept>
#include <thread>
#include <map>
#include <set>
#include <sstream>
#include "pen-update-install-cohort.h"

namespace pen_update {
namespace {
using Clock = std::chrono::steady_clock;
struct Fd {
  int n;
  explicit Fd(int fd) : n(fd) {
    if (n < 0) throw std::runtime_error("open_failed");
  }
  ~Fd() { if (n >= 0) close(n); }
  Fd(const Fd&) = delete;
  Fd& operator=(const Fd&) = delete;
};
void Require(bool ok, const char* why) {
  if (!ok) throw std::runtime_error(why);
}
DIR* Stream(int fd) {
  Fd duplicate(openat(fd, ".", O_RDONLY | O_DIRECTORY | O_CLOEXEC));
  DIR* stream = fdopendir(duplicate.n);
  Require(stream != nullptr, "directory_stream");
  duplicate.n = -1;
  return stream;
}
bool Hex(const std::string& s, size_t count) {
  return s.size() == count && s.find_first_not_of("0123456789abcdef") == s.npos;
}
bool Relative(const std::string& path);
InstallAdmission IdentityAdmission(const InstallIdentity& cohort) {
  InstallAdmission result;
  auto need = [&](bool valid, const char* field) {
    if (!valid) result.missing.emplace_back(field);
  };
  need(Hex(cohort.evidence_sha256, 64), "evidence_sha256");
  need(Hex(cohort.framework_sha256, 64), "framework_sha256");
  need(Hex(cohort.cli_sha256, 64), "cli_sha256");
  need(Hex(cohort.hardware_sha256, 64), "hardware_sha256");
  need(cohort.package_root == "/userdisk/secondary/miniapp/data/mini_app/pkg" ||
       cohort.package_root == "/userdisk/miniapp/data/mini_app/pkg" ||
       cohort.package_root == "/userdata/miniapp/data/mini_app/pkg", "package_root");
  bool closure = !cohort.system_files.empty();
  std::set<std::string> paths;
  for (const auto& file : cohort.system_files) {
    closure &= file.path.size() > 1 && file.path[0] == '/' &&
        Relative(file.path.substr(1)) && Hex(file.sha256, 64) && file.size > 0 &&
        paths.insert(file.path).second;
  }
  need(closure, "installer_loader_closure");
  if (!cohort.registry_path.empty())
    need(cohort.registry_path[0] == '/' && Relative(cohort.registry_path.substr(1)), "registry_path");
  result.allowed = result.missing.empty();
  if (!result.allowed) result.reason = "cohort_not_source_qualified";
  return result;
}
InstallAdmission CohortAdmission(const Cohort& cohort) {
  auto result = IdentityAdmission(cohort);
  auto need = [&](bool valid, const char* field) {
    if (!valid) result.missing.emplace_back(field);
  };
  need(cohort.inactive_slot_only, "inactive_slot_only");
  need(cohort.unlinks_old_inodes, "unlinks_old_inodes");
  need(cohort.distinct_library_sonames, "distinct_library_sonames");
  need(cohort.synchronous_proc_fd_reader, "synchronous_proc_fd_reader");
  result.allowed = result.missing.empty();
  if (!result.allowed) result.reason = "cohort_not_source_qualified";
  return result;
}
InstallAdmission NoReferencesAdmission(const NoReferencesCohort& cohort) {
  auto result = IdentityAdmission(cohort);
  if (!cohort.synchronous_proc_fd_reader) result.missing.emplace_back("synchronous_proc_fd_reader");
  if (!cohort.preserves_user_data) result.missing.emplace_back("preserves_user_data");
  if (!cohort.serializes_install_and_launch) result.missing.emplace_back("serializes_install_and_launch");
  result.allowed = result.missing.empty();
  result.reason = result.allowed ? "" : "no_reference_path_not_qualified";
  return result;
}
bool Decimal(const std::string& s) {
  return !s.empty() && s.size() <= 19 && s[0] != '0' &&
         s.find_first_not_of("0123456789") == s.npos;
}
std::array<uint32_t, 3> Version(const std::string& s) {
  std::array<uint32_t, 3> out{};
  size_t pos = 0;
  for (size_t i = 0; i < 3; ++i) {
    size_t end = s.find('.', pos);
    Require((i == 2) == (end == s.npos), "version_format");
    std::string part = s.substr(pos, end == s.npos ? end : end - pos);
    Require(!part.empty() && part.size() <= 9 &&
            (part == "0" || part[0] != '0') &&
            part.find_first_not_of("0123456789") == part.npos, "version_format");
    out[i] = static_cast<uint32_t>(std::stoul(part));
    pos = end + 1;
  }
  return out;
}
void Validate(const Job& j) {
  Require(j.safety == InstallSafety::kRetainedFrameworkAB ||
          j.safety == InstallSafety::kNoPackageReferences, "install_safety_mode");
  Require(Hex(j.job_id, 32) && Hex(j.session, 32) && Hex(j.sha256, 64), "identity_format");
  Require(j.size > 0 && j.size <= 1024ULL * 1024 * 1024, "package_size");
  Require(Version(j.target) > Version(j.current), "not_an_upgrade");
  Require(!j.consumers.empty() && j.consumers.size() <= 256, "consumer_set");
  for (size_t i = 0; i < j.consumers.size(); ++i) {
    Require(j.consumers[i].pid > 1 && j.consumers[i].start_ticks > 0, "consumer_identity");
    for (size_t k = 0; k < i; ++k)
      Require(j.consumers[k].pid != j.consumers[i].pid, "duplicate_consumer");
  }
}
void Private(int fd, bool dir, mode_t mode) {
  struct stat s{};
  Require(fstat(fd, &s) == 0 && s.st_uid == geteuid() &&
          (s.st_mode & 07777) == mode &&
          (dir ? S_ISDIR(s.st_mode) : S_ISREG(s.st_mode) && s.st_nlink == 1),
          "private_permissions");
}
int Directory(const std::string& path, bool private_leaf = true) {
  Require(path.size() > 1 && path[0] == '/' && path.back() != '/', "absolute_workdir");
  int fd = open("/", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
  Require(fd >= 0, "root_open");
  size_t pos = 1;
  try {
    while (pos < path.size()) {
      size_t end = path.find('/', pos);
      std::string part = path.substr(pos, end == path.npos ? end : end - pos);
      Require(!part.empty() && part != "." && part != ".." &&
              part.find('\0') == part.npos, "path_component");
      int next = openat(fd, part.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
      Require(next >= 0, "directory_symlink_or_missing");
      close(fd); fd = next;
      if (end == path.npos) break;
      pos = end + 1;
    }
    if (private_leaf) Private(fd, true, 0700);
    else {
      struct stat s{};
      Require(fstat(fd, &s) == 0 && !(s.st_mode & 0022) &&
              (s.st_uid == 0 || s.st_uid == geteuid()), "unsafe_directory");
    }
    return fd;
  } catch (...) { close(fd); throw; }
}
int Subdir(int fd, const std::string& name, bool create, bool exclusive = false) {
  if (create) Require(mkdirat(fd, name.c_str(), 0700) == 0 ||
                       (!exclusive && errno == EEXIST), "mkdir_failed");
  Fd child(openat(fd, name.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
  Private(child.n, true, 0700);
  return fcntl(child.n, F_DUPFD_CLOEXEC, 0);
}
int File(int dir, const char* name, mode_t mode = 0600) {
  Fd f(openat(dir, name, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC));
  Private(f.n, false, mode);
  return fcntl(f.n, F_DUPFD_CLOEXEC, 0);
}
std::string Read(int fd, size_t limit = 128 * 1024) {
  std::string out;
  char buffer[8192];
  off_t pos = 0;
  for (;;) {
    ssize_t count = pread(fd, buffer, sizeof(buffer), pos);
    if (count < 0 && errno == EINTR) continue;
    Require(count >= 0, "read_failed");
    if (!count) return out;
    Require(out.size() + count <= limit, "record_size");
    out.append(buffer, count); pos += count;
  }
}
void Write(int fd, const char* data, size_t size) {
  while (size) {
    ssize_t n = write(fd, data, size);
    if (n < 0 && errno == EINTR) continue;
    Require(n > 0, "write_failed");
    data += n; size -= n;
  }
}
std::string Digest(int fd, int copy = -1, uint64_t expected = 0) {
  struct stat before{}, after{};
  Require(fstat(fd, &before) == 0 && S_ISREG(before.st_mode) && before.st_size >= 0,
          "regular_input_required");
  Require(static_cast<uint64_t>(before.st_size) <= 1024ULL * 1024 * 1024 &&
          (!expected || expected == static_cast<uint64_t>(before.st_size)), "size_changed");
  std::unique_ptr<GChecksum, decltype(&g_checksum_free)> hash(
      g_checksum_new(G_CHECKSUM_SHA256), g_checksum_free);
  Require(hash != nullptr, "checksum_allocation");
  char buffer[65536];
  off_t pos = 0;
  while (pos < before.st_size) {
    ssize_t n = pread(fd, buffer, std::min<off_t>(sizeof(buffer), before.st_size - pos), pos);
    if (n < 0 && errno == EINTR) continue;
    Require(n > 0, "hash_read_failed");
    g_checksum_update(hash.get(), reinterpret_cast<const guchar*>(buffer), n);
    if (copy >= 0) Write(copy, buffer, n);
    pos += n;
  }
  Require(fstat(fd, &after) == 0 && before.st_size == after.st_size &&
          before.st_mtim.tv_sec == after.st_mtim.tv_sec &&
          before.st_mtim.tv_nsec == after.st_mtim.tv_nsec &&
          before.st_ctim.tv_sec == after.st_ctim.tv_sec &&
          before.st_ctim.tv_nsec == after.st_ctim.tv_nsec, "input_changed");
  return g_checksum_get_string(hash.get());
}
Json::Value Parse(const std::string& text) {
  Json::CharReaderBuilder b;
  b["rejectDupKeys"] = true; b["failIfExtra"] = true;
  b["allowComments"] = false; b["allowTrailingCommas"] = false;
  b["stackLimit"] = 32;
  Json::Value v; std::string errors;
  std::unique_ptr<Json::CharReader> reader(b.newCharReader());
  Require(reader->parse(text.data(), text.data() + text.size(), &v, &errors) && v.isObject(),
          "invalid_json");
  return v;
}
std::string Encode(const Json::Value& v) {
  Json::StreamWriterBuilder b; b["indentation"] = "";
  return Json::writeString(b, v) + "\n";
}
void Atomic(int dir, const char* name, const Json::Value& v, bool replace = true) {
  std::string tmp = std::string(".") + name + ".new";
  Fd f(openat(dir, tmp.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600));
  std::string text = Encode(v);
  Write(f.n, text.data(), text.size());
  Require(fsync(f.n) == 0, "atomic_record_failed");
  int renamed = replace ? renameat(dir, tmp.c_str(), dir, name) :
      static_cast<int>(syscall(SYS_renameat2, dir, tmp.c_str(), dir, name, RENAME_NOREPLACE));
  if (renamed != 0) {
    int error = errno;
    unlinkat(dir, tmp.c_str(), 0);
    Require(!(!replace && error == EEXIST), "result_already_terminal");
    throw std::runtime_error("atomic_record_failed");
  }
  Require(fsync(dir) == 0, "atomic_record_failed");
}
Json::Value Load(int dir, const char* name) {
  Fd f(File(dir, name)); return Parse(Read(f.n));
}
std::string String(const Json::Value& v, const char* key) {
  Require(v[key].isString(), "string_field_required");
  return v[key].asString();
}
uint64_t Number(const Json::Value& v, const char* key) {
  Require(v[key].isUInt64(), "integer_field_required"); return v[key].asUInt64();
}
Json::Value Control(const Job& j, const std::string& digest, const char* stage) {
  Json::Value c;
  c["jobId"] = j.job_id; c["session"] = j.session;
  c["intentSha256"] = digest; c["stage"] = stage;
  c["homeEpoch"] = Json::UInt64(j.home_epoch);
  c["release"]["browser"] = j.release.browser_group_gone;
  c["release"]["gpu"] = j.release.gpu_group_gone;
  c["release"]["weston"] = j.release.weston_group_gone;
  c["release"]["planes"] = j.release.owned_planes_released;
  c["release"]["modules"] = j.release.owned_modules_released;
  return c;
}
void CheckRecord(const Json::Value& c, const Job& j, const std::string& hash, const char* stage) {
  Require(String(c, "jobId") == j.job_id && String(c, "session") == j.session &&
          String(c, "intentSha256") == hash && String(c, "stage") == stage &&
          Number(c, "homeEpoch") == j.home_epoch, "stale_or_cancelled");
}
void CheckControl(int dir, int updates, const Job& j, const std::string& hash, const char* stage) {
  auto c = Load(dir, kControlName), a = Load(updates, kActiveName);
  CheckRecord(c, j, hash, stage); CheckRecord(a, j, hash, stage);
  Require(c == a, "active_control_mismatch");
}
void Lock(int fd) { Require(flock(fd, LOCK_EX | LOCK_NB) == 0, "session_busy"); }
void Unlock(int fd) { Require(flock(fd, LOCK_UN) == 0, "unlock_failed"); }
Job Decode(const Json::Value& v) {
  Require(String(v, "kind") == "pen-update-intent-v1" && String(v, "appId") == kAppId,
          "wrong_app_or_schema");
  Job j;
  if (v.isMember("safetyMode")) {
    const auto mode = String(v, "safetyMode");
    Require(mode == "retained_framework_ab" || mode == "no_package_references", "install_safety_mode");
    if (mode == "no_package_references") j.safety = InstallSafety::kNoPackageReferences;
  }
  j.job_id = String(v, "jobId"); j.session = String(v, "session");
  j.current = String(v, "current"); j.target = String(v, "target");
  j.sha256 = String(v, "sha256"); j.size = Number(v, "size");
  j.home_epoch = Number(v, "homeEpoch");
  j.package_root = String(v, "packageRoot");
  j.active_slot = String(v, "activeSlot");
  j.current_payload_sha256 = String(v, "currentPayloadSha256");
  j.target_payload_sha256 = String(v, "targetPayloadSha256");
  j.active_device = Number(v, "activeDevice"); j.active_inode = Number(v, "activeInode");
  Require(v["framework"]["pid"].isInt(), "framework_pid");
  j.framework = {v["framework"]["pid"].asInt(), Number(v["framework"], "startTicks")};
  Require(v["payloads"].isArray() && v["payloads"].size() <= 16384, "payload_inventory");
  for (const auto& f : v["payloads"])
    j.payloads.push_back({String(f, "path"), Number(f, "size"), String(f, "sha256")});
  Require(v["consumers"].isArray() && v["consumers"].size() <= 256, "consumer_set");
  for (const auto& c : v["consumers"]) {
    Require(c["pid"].isInt(), "pid_field");
    j.consumers.push_back({c["pid"].asInt(), Number(c, "startTicks")});
  }
  Validate(j); return j;
}
void Copy(int dir, const char* name, int input, mode_t mode, const std::string& hash,
          uint64_t size = 0) {
  Fd out(openat(dir, name, O_RDWR | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, mode));
  Require(Digest(input, out.n, size) == hash && fsync(out.n) == 0 &&
          Digest(out.n, -1, size) == hash, "copy_digest_mismatch");
}
bool Matches(const Identity& i, const Job& j, bool installed) {
  std::string expected = installed ? j.target_payload_sha256 : j.current_payload_sha256;
  return i.app_id == kAppId && i.version == (installed ? j.target : j.current) &&
         (i.slot == "a" || i.slot == "b") && Hex(i.payload_sha256, 64) &&
         (expected.empty() ? (!installed || i.payload_sha256 == j.sha256) : i.payload_sha256 == expected) &&
         (j.active_slot.empty() || (installed ? i.slot != j.active_slot : i.slot == j.active_slot));
}

bool Relative(const std::string& path) {
  if (path.empty() || path.size() > 4096 || path.front() == '/' || path.back() == '/' ||
      path.find_first_of("\\\n\r\t") != path.npos || path.find('\0') != path.npos) return false;
  std::istringstream in(path); std::string part;
  while (std::getline(in, part, '/'))
    if (part.empty() || part == "." || part == "..") return false;
  return true;
}
std::string PayloadDigest(std::vector<Payload> files) {
  Require(!files.empty() && files.size() <= 16384, "payload_inventory_required");
  std::sort(files.begin(), files.end(), [](const auto& a, const auto& b) { return a.path < b.path; });
  Json::Value v(Json::arrayValue); std::string previous; uint64_t total = 0;
  for (const auto& f : files) {
    Require(Relative(f.path) && f.path != previous && Hex(f.sha256, 64) &&
            f.size <= 1024ULL * 1024 * 1024, "payload_entry");
    previous = f.path; total += f.size;
    Require(total <= 2ULL * 1024 * 1024 * 1024, "payload_total");
    Json::Value item; item["path"] = f.path; item["size"] = Json::UInt64(f.size);
    item["sha256"] = f.sha256; v.append(item);
  }
  std::string text = Encode(v);
  gchar* hash = g_compute_checksum_for_data(G_CHECKSUM_SHA256,
      reinterpret_cast<const guchar*>(text.data()), text.size());
  Require(hash != nullptr, "payload_hash"); std::string result(hash); g_free(hash); return result;
}
void Inventory(int fd, const std::string& prefix, std::vector<Payload>& out,
               std::set<std::pair<uint64_t, uint64_t>>& inodes, unsigned depth = 0) {
  Require(depth <= 32, "payload_depth");
  DIR* dir = Stream(fd);
  try {
    errno = 0;
    while (auto* entry = readdir(dir)) {
      std::string name = entry->d_name;
      if (name == "." || name == "..") continue;
      std::string path = prefix + name;
      Require(Relative(path), "payload_path");
      struct stat s{};
      Require(fstatat(fd, name.c_str(), &s, AT_SYMLINK_NOFOLLOW) == 0 &&
              !(s.st_mode & 0022) && (s.st_uid == 0 || s.st_uid == geteuid()), "unsafe_payload");
      if (S_ISDIR(s.st_mode)) {
        Fd child(openat(fd, name.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
        Inventory(child.n, path + "/", out, inodes, depth + 1);
      } else {
        Require(S_ISREG(s.st_mode) && s.st_nlink == 1 && out.size() < 16384, "payload_alias_or_type");
        Fd file(openat(fd, name.c_str(), O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC));
        struct stat pinned{};
        Require(fstat(file.n, &pinned) == 0 && pinned.st_dev == s.st_dev && pinned.st_ino == s.st_ino,
                "payload_replaced");
        out.push_back({path, static_cast<uint64_t>(s.st_size), Digest(file.n)});
        Require(inodes.insert({s.st_dev, s.st_ino}).second, "payload_inode_alias");
      }
      errno = 0;
    }
    Require(errno == 0, "payload_iteration"); closedir(dir);
  } catch (...) { closedir(dir); throw; }
}
Json::Value SystemJson(const std::string& path) {
  Fd f(open(path.c_str(), O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC));
  struct stat s{};
  Require(fstat(f.n, &s) == 0 && S_ISREG(s.st_mode) && !(s.st_mode & 0022) &&
          (s.st_uid == 0 || s.st_uid == geteuid()), "unsafe_system_record");
  return Parse(Read(f.n, 4 * 1024 * 1024));
}
Json::Value SystemJsonAt(int dir, const char* name) {
  Fd f(openat(dir, name, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC));
  struct stat s{};
  Require(fstat(f.n, &s) == 0 && S_ISREG(s.st_mode) && !(s.st_mode & 0022) &&
          (s.st_uid == 0 || s.st_uid == geteuid()), "unsafe_installed_record");
  return Parse(Read(f.n, 4 * 1024 * 1024));
}
std::string AppId(const Json::Value& value) {
  if (value.isString()) { auto id = value.asString(); Require(Decimal(id), "app_id"); return id; }
  Require(value.isUInt64() && value.asUInt64() > 0, "app_id"); return value.asString();
}
struct Registration {
  Identity identity;
  struct stat slot{};
  std::set<std::pair<uint64_t, uint64_t>> inodes;
};
Registration Registered(const NativePaths& paths, const std::string& root) {
  Require(root == "/userdisk/secondary/miniapp/data/mini_app/pkg" ||
          root == "/userdisk/miniapp/data/mini_app/pkg" ||
          root == "/userdata/miniapp/data/mini_app/pkg", "unsupported_package_root");
  Fd packages(Directory(paths.prefix + root, false));
  Json::Value registry;
  if (paths.registry.empty()) registry = SystemJsonAt(packages.n, "packages.json");
  else {
    Require(paths.registry.size() > 1 && paths.registry[0] == '/' &&
            Relative(paths.registry.substr(1)), "registry_path");
    auto slash = paths.registry.rfind('/');
    Fd registry_dir(Directory(paths.prefix + paths.registry.substr(0, slash), false));
    registry = SystemJsonAt(registry_dir.n, paths.registry.substr(slash + 1).c_str());
  }
  const auto& list = registry["packages"];
  Require(list.isArray(), "package_registry_schema");
  Json::Value selected; size_t matches = 0;
  for (const auto& record : list) {
    Require(record.isObject(), "package_registry_entry");
    if (AppId(record["appid"]) == kAppId) { selected = record; ++matches; }
  }
  Require(matches == 1, "registration_not_unique");
  std::string install = String(selected, "installPath");
  if (!install.empty() && install.back() == '/') install.pop_back();
  std::string base = root + "/" + kAppId;
  Require(install == base + "/a" || install == base + "/b", "registration_outside_slots");
  std::string slot = install.substr(install.size() - 1);
  Fd app(openat(packages.n, kAppId, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
  Fd dir(openat(app.n, slot.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
  Registration result; Require(fstat(dir.n, &result.slot) == 0, "slot_stat");
  Require(!(result.slot.st_mode & 0022) &&
          (result.slot.st_uid == 0 || result.slot.st_uid == geteuid()), "unsafe_slot_directory");
  Json::Value manifest = SystemJsonAt(dir.n, "manifest.json");
  Require(AppId(manifest["appid"]) == kAppId, "manifest_app");
  std::string version = String(manifest, "version"); Version(version);
  Require(String(selected, "version") == version, "registration_manifest_version");
  Fd assets(openat(dir.n, "assets", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
  Json::Value app_version = SystemJsonAt(assets.n, "browser-app.json");
  const auto& id = app_version.isMember("appId") ? app_version["appId"] : app_version["appid"];
  Require(AppId(id) == kAppId && String(app_version, "version") == version, "browser_app_identity");
  std::vector<Payload> files;
  Inventory(dir.n, "", files, result.inodes);
  result.identity = {kAppId, version, PayloadDigest(files), slot};
  return result;
}
bool AllReleased(const ReleaseFlags& f) {
  return f.browser_group_gone && f.gpu_group_gone && f.weston_group_gone &&
         f.owned_planes_released && f.owned_modules_released;
}
ReleaseFlags Releases(const Json::Value& c) {
  const auto& f = c["release"];
  for (const char* name : {"browser", "gpu", "weston", "planes", "modules"})
    Require(f[name].isBool(), "native_release_flag");
  return {f["browser"].asBool(), f["gpu"].asBool(), f["weston"].asBool(),
          f["planes"].asBool(), f["modules"].asBool()};
}
uint64_t Birth(const std::string& proc, int pid) {
  Fd file(open((proc + "/" + std::to_string(pid) + "/stat").c_str(), O_RDONLY | O_CLOEXEC));
  std::string text = Read(file.n); size_t end = text.rfind(')');
  Require(end != text.npos && end + 2 < text.size(), "process_stat");
  std::istringstream fields(text.substr(end + 2)); std::string field;
  for (int i = 3; i <= 22; ++i) {
    Require(static_cast<bool>(fields >> field), "process_stat_fields");
    if (i == 3) Require(field != "Z" && field != "X", "framework_exited");
  }
  Require(Decimal(field), "process_birth"); return std::stoull(field);
}
void CheckIdentity(const InstallIdentity& cohort, const NativePaths& paths, const Job& job) {
  Require(job.package_root == cohort.package_root &&
          (job.active_slot == "a" || job.active_slot == "b") &&
          Hex(job.current_payload_sha256, 64) &&
          job.target_payload_sha256 == PayloadDigest(job.payloads), "native_snapshot_missing");
  Require(job.framework.start_ticks == Birth(paths.proc, job.framework.pid), "framework_replaced");
  Fd framework(open((paths.proc + "/" + std::to_string(job.framework.pid) + "/exe").c_str(),
                    O_RDONLY | O_CLOEXEC));
  Fd cli(open((paths.prefix + "/bin/miniapp_cli").c_str(), O_RDONLY | O_NOFOLLOW | O_CLOEXEC));
  Require(Digest(framework.n) == cohort.framework_sha256 && Digest(cli.n) == cohort.cli_sha256,
          "cohort_binary_mismatch");
  for (const auto& file : cohort.system_files) {
    Require(file.path.size() > 1 && file.path[0] == '/' && Relative(file.path.substr(1)) &&
            Hex(file.sha256, 64) && file.size > 0, "cohort_implementation_file");
    Fd input(open((paths.prefix + file.path).c_str(), O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC));
    Require(Digest(input.n, -1, file.size) == file.sha256, "cohort_implementation_changed");
  }
  Fd board(open((paths.prefix + "/proc/device-tree/compatible").c_str(), O_RDONLY | O_CLOEXEC));
  Fd kernel(open((paths.prefix + "/proc/sys/kernel/osrelease").c_str(), O_RDONLY | O_CLOEXEC));
  std::string hardware = Read(board.n) + "\n" + Read(kernel.n);
  gchar* hash = g_compute_checksum_for_data(G_CHECKSUM_SHA256,
      reinterpret_cast<const guchar*>(hardware.data()), hardware.size());
  Require(hash != nullptr, "hardware_hash"); std::string digest(hash); g_free(hash);
  Require(digest == cohort.hardware_sha256, "hardware_cohort_mismatch");
}
}  // namespace

std::string Stage(const std::string& workdir, const Job& j, int amr_fd, int helper_fd) {
  Validate(j);
  if (j.safety == InstallSafety::kNoPackageReferences) {
    // No self exemption: the copied helper, AMR and journal must not themselves
    // retain paths/FDs inside any canonical tree that the full /proc scan checks.
    Require(!j.package_root.empty(), "native_snapshot_missing");
    const std::vector<std::string> roots = {j.package_root,
        "/userdisk/secondary/miniapp/data/mini_app/pkg", "/userdisk/miniapp/data/mini_app/pkg",
        "/userdata/miniapp/data/mini_app/pkg", "/systemdata/miniapp/data/mini_app/pkg"};
    for (const auto& root : roots) {
      const auto app = root + "/" + kAppId;
      Require(workdir != app && workdir.compare(0, app.size() + 1, app + "/") != 0,
              "unmapped_workspace_inside_package");
    }
  }
  Fd work(Directory(workdir));
  Fd updates(Subdir(work.n, "updates", true));
  Fd lock(openat(updates.n, kLockName, O_RDWR | O_CREAT | O_NOFOLLOW | O_CLOEXEC, 0600));
  Private(lock.n, false, 0600); Lock(lock.n);
  struct stat active{};
  if (fstatat(updates.n, kActiveName, &active, AT_SYMLINK_NOFOLLOW) == 0) {
    std::string stage = String(Load(updates.n, kActiveName), "stage");
    Require(stage == "complete" || stage == "error" || stage == "cancelled", "active_job_exists");
  } else Require(errno == ENOENT, "active_record_unreadable");
  Fd dir(Subdir(updates.n, j.job_id, true, true));
  Require(fsync(work.n) == 0 && fsync(updates.n) == 0, "directory_sync");
  Copy(dir.n, kPackageName, amr_fd, 0600, j.sha256, j.size);
  std::string helper_hash = Digest(helper_fd);
  Copy(dir.n, kHelperName, helper_fd, 0700, helper_hash);
  Json::Value v;
  v["kind"] = "pen-update-intent-v1"; v["appId"] = kAppId;
  v["safetyMode"] = j.safety == InstallSafety::kNoPackageReferences ?
      "no_package_references" : "retained_framework_ab";
  v["jobId"] = j.job_id; v["session"] = j.session;
  v["current"] = j.current; v["target"] = j.target;
  v["sha256"] = j.sha256; v["size"] = Json::UInt64(j.size);
  v["homeEpoch"] = Json::UInt64(j.home_epoch); v["helperSha256"] = helper_hash;
  v["packageRoot"] = j.package_root; v["activeSlot"] = j.active_slot;
  v["currentPayloadSha256"] = j.current_payload_sha256;
  v["targetPayloadSha256"] = j.target_payload_sha256;
  v["activeDevice"] = Json::UInt64(j.active_device); v["activeInode"] = Json::UInt64(j.active_inode);
  v["framework"]["pid"] = j.framework.pid;
  v["framework"]["startTicks"] = Json::UInt64(j.framework.start_ticks);
  v["payloads"] = Json::Value(Json::arrayValue);
  for (const auto& f : j.payloads) {
    Json::Value entry; entry["path"] = f.path; entry["size"] = Json::UInt64(f.size);
    entry["sha256"] = f.sha256; v["payloads"].append(entry);
  }
  v["consumers"] = Json::Value(Json::arrayValue);
  for (const auto& p : j.consumers) {
    Json::Value c; c["pid"] = p.pid; c["startTicks"] = Json::UInt64(p.start_ticks);
    v["consumers"].append(c);
  }
  Atomic(dir.n, kIntentName, v);
  Fd intent(File(dir.n, kIntentName));
  std::string hash = Digest(intent.n);
  Require(fsync(lock.n) == 0, "lock_sync");
  Atomic(dir.n, kControlName, Control(j, hash, "helper_ready"));
  Atomic(updates.n, kActiveName, Control(j, hash, "helper_ready"));
  return hash;
}

bool ConsumersGone(const Job& j) {
  for (const auto& p : j.consumers) {
    std::string path = "/proc/" + std::to_string(p.pid) + "/stat";
    int raw = open(path.c_str(), O_RDONLY | O_CLOEXEC);
    if (raw < 0) { if (errno == ENOENT) continue; return false; }
    Fd fd(raw);
    std::string stat = Read(fd.n, 8192);
    size_t end = stat.rfind(')');
    if (end == stat.npos || end + 2 >= stat.size()) return false;
    // A zombie cannot own mappings or descriptors. Any live PID, including a
    // reused identity, blocks: release must never depend on killing it.
    if (stat[end + 2] != 'Z' && stat[end + 2] != 'X') return false;
  }
  return true;
}

static bool References(int proc_fd, const std::vector<std::string>& roots, int retained_pid) {
  try {
    Require(!roots.empty(), "package_roots_required");
    for (const auto& root : roots)
      Require(root.size() > 1 && root[0] == '/' && root.back() != '/', "package_root_format");
    auto referenced = [&](const std::string& text) {
      for (const auto& root : roots) {
        size_t pos = 0;
        while ((pos = text.find(root, pos)) != text.npos) {
          size_t end = pos + root.size();
          if (end == text.size() || text[end] == '/' || text[end] == '\n' ||
              text[end] == ' ') return true;
          ++pos;
        }
      }
      return false;
    };
    auto link = [&](int dir, const char* name) {
      char path[8192];
      ssize_t n = readlinkat(dir, name, path, sizeof(path));
      if (n < 0 && errno == ENOENT) return false;
      Require(n >= 0 && n < static_cast<ssize_t>(sizeof(path)), "proc_link_unreadable");
      return referenced(std::string(path, n));
    };
    struct CloseDir { void operator()(DIR* d) const { closedir(d); } };
    using Dir = std::unique_ptr<DIR, CloseDir>;
    Dir processes(Stream(proc_fd));
    Require(processes != nullptr, "proc_unreadable");
    errno = 0;
    while (dirent* entry = readdir(processes.get())) {
      if (!Decimal(entry->d_name)) continue;
      if (retained_pid > 1 && std::to_string(retained_pid) == entry->d_name) continue;
      int raw = openat(proc_fd, entry->d_name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
      if (raw < 0 && errno == ENOENT) { errno = 0; continue; }
      Fd process(raw);
      int maps_raw = openat(process.n, "maps", O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
      if (maps_raw < 0 && errno == ENOENT) { errno = 0; continue; }
      Fd maps(maps_raw);
      // Kernel map names escape whitespace with octal sequences. Decode these
      // before checking roots, including deleted mappings. Reject ambiguity.
      std::string text = Read(maps.n, 16 * 1024 * 1024), decoded;
      for (size_t i = 0; i < text.size(); ++i) {
        if (text[i] == '\\') {
          Require(i + 3 < text.size(), "proc_escape");
          unsigned c = 0;
          for (size_t k = 1; k <= 3; ++k) {
            Require(text[i+k] >= '0' && text[i+k] <= '7', "proc_escape");
            c = c * 8 + text[i+k] - '0';
          }
          decoded.push_back(static_cast<char>(c)); i += 3;
        } else decoded.push_back(text[i]);
      }
      if (referenced(decoded) || link(process.n, "exe") || link(process.n, "cwd")) return false;
      int fds_raw = openat(process.n, "fd", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
      if (fds_raw < 0 && errno == ENOENT) { errno = 0; continue; }
      Fd fds_fd(fds_raw);
      Dir fds(Stream(fds_fd.n));
      Require(fds != nullptr, "proc_fds_unreadable");
      errno = 0;
      while (dirent* fd = readdir(fds.get())) {
        std::string name(fd->d_name);
        if (name == "." || name == "..") continue;
        if (link(dirfd(fds.get()), fd->d_name)) return false;
        errno = 0;
      }
      Require(errno == 0, "proc_fds_iteration");
      errno = 0;
    }
    Require(errno == 0, "proc_iteration");
    return true;
  } catch (...) { return false; }
}
bool NoPackageReferences(int proc_fd, const std::vector<std::string>& roots) {
  return References(proc_fd, roots, 0);
}

int Run(const std::string& workdir, const std::string& job_id,
        const std::string& session, const std::string& intent_hash, Platform& platform) {
  int result_dir = -1;
  int result_updates = -1;
  Job result_job;
  bool attempted = false;
  try {
    Require(Hex(job_id, 32) && Hex(session, 32) && Hex(intent_hash, 64), "argument_identity");
    Fd work(Directory(workdir));
    Fd updates(Subdir(work.n, "updates", false));
    Fd dir(Subdir(updates.n, job_id, false));
    Fd lock(File(updates.n, kLockName)); Lock(lock.n);
    Fd intent(File(dir.n, kIntentName));
    Require(Digest(intent.n) == intent_hash, "intent_digest_mismatch");
    Json::Value v = Parse(Read(intent.n)); Job j = Decode(v);
    Require(j.job_id == job_id && j.session == session, "wrong_native_session");
    result_dir = fcntl(dir.n, F_DUPFD_CLOEXEC, 0);
    result_updates = fcntl(updates.n, F_DUPFD_CLOEXEC, 0);
    Require(result_dir >= 0 && result_updates >= 0, "result_descriptor");
    result_job = j;
    CheckControl(dir.n, updates.n, j, intent_hash, "update_install");
    j.release = Releases(Load(dir.n, kControlName));
    result_job = j;
    platform.Bind(j);
    struct stat terminal{};
    Require(fstatat(dir.n, kResultName, &terminal, AT_SYMLINK_NOFOLLOW) != 0 &&
            errno == ENOENT, "result_already_terminal");
    Fd claim(openat(dir.n, "attempt", O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600));
    Require(fsync(claim.n) == 0 && fsync(dir.n) == 0, "attempt_sync");
    attempted = true;
    Fd helper(File(dir.n, kHelperName, 0700));
    Fd self(open("/proc/self/exe", O_RDONLY | O_CLOEXEC));
    Require(Digest(helper.n) == String(v, "helperSha256") &&
            Digest(self.n) == String(v, "helperSha256"), "helper_identity");
    // A sealed snapshot, not merely an open mutable file, pins the bytes for
    // the framework reader. Production admission must qualify /proc FD access
    // by that reader and its synchronous completion/lifetime contract.
    Fd amr(File(dir.n, kPackageName));
    Fd pinned(static_cast<int>(syscall(SYS_memfd_create, "pen-update.amr",
                                      MFD_CLOEXEC | MFD_ALLOW_SEALING)));
    Require(Digest(amr.n, pinned.n, j.size) == j.sha256 &&
            fcntl(pinned.n, F_ADD_SEALS, F_SEAL_WRITE | F_SEAL_GROW |
                  F_SEAL_SHRINK | F_SEAL_SEAL) == 0 &&
            Digest(pinned.n, -1, j.size) == j.sha256, "artifact_not_verified");
    Require(platform.Admitted(), "self_update_not_admitted");
    Require(Matches(platform.Installed(), j, false), "current_identity_mismatch");
    Unlock(lock.n);
    auto deadline = Clock::now() + std::chrono::seconds(10);
    for (;;) {
      Lock(lock.n); CheckControl(dir.n, updates.n, j, intent_hash, "update_install"); Unlock(lock.n);
      if (ConsumersGone(j) && platform.ReadyForHome(j)) break;
      Require(Clock::now() < deadline, "release_unproven");
      std::this_thread::sleep_for(std::chrono::milliseconds(50));
    }
    std::string home = platform.Home();
    Require(Decimal(home) && home != kAppId, "registry_home_not_unique");
    Lock(lock.n); CheckControl(dir.n, updates.n, j, intent_hash, "update_install"); Unlock(lock.n);
    Require(platform.Command({"start", home, "index"}, -1, 5000), "home_failed");
    // Allow Home/cancel to acquire the lock while CLI runs; recheck immediately
    // before the irreversible commit. Never hold the lock across install.
    Lock(lock.n); CheckControl(dir.n, updates.n, j, intent_hash, "update_install");
    Fd named_intent(File(dir.n, kIntentName));
    Fd named_amr(File(dir.n, kPackageName));
    struct stat original{}, named{};
    Require(fstat(amr.n, &original) == 0 && fstat(named_amr.n, &named) == 0 &&
            original.st_dev == named.st_dev && original.st_ino == named.st_ino &&
            Digest(named_intent.n) == intent_hash, "job_path_replaced");
    Require(ConsumersGone(j) && platform.Released(j),
            j.safety == InstallSafety::kNoPackageReferences ?
                "package_references_present_or_release_unproven" : "preinstall_changed");
    Require(Matches(platform.Installed(), j, false) &&
            Digest(amr.n, -1, j.size) == j.sha256 &&
            Digest(intent.n) == intent_hash, "preinstall_changed");
    Atomic(dir.n, kControlName, Control(j, intent_hash, "installing"));
    Atomic(updates.n, kActiveName, Control(j, intent_hash, "installing")); Unlock(lock.n);
    std::string fdpath = "/proc/" + std::to_string(getpid()) + "/fd/" + std::to_string(pinned.n);
    Require(platform.Command({"install", fdpath}, pinned.n, 120000), "install_failed_or_unconfirmed");
    Require(Matches(platform.Installed(), j, true), "installed_identity_unconfirmed");
    Lock(lock.n); CheckControl(dir.n, updates.n, j, intent_hash, "installing");
    Require(platform.Command({"start", kAppId, "index"}, -1, 5000), "relaunch_failed");
    Atomic(dir.n, kControlName, Control(j, intent_hash, "complete"));
    Atomic(updates.n, kActiveName, Control(j, intent_hash, "complete"));
    Json::Value r; r["status"] = "complete"; r["jobId"] = job_id; r["session"] = session;
    Atomic(dir.n, kResultName, r, false);
    close(result_dir); close(result_updates); return 0;
  } catch (const std::exception& e) {
    if (result_dir >= 0) {
      try {
        Json::Value r; r["status"] = "error"; r["error"] = e.what();
        r["jobId"] = job_id; r["session"] = session;
        Atomic(result_dir, kResultName, r, false);
      } catch (...) {}  // Preserve the AMR even when result persistence fails.
      if (attempted) {
        try {
          Fd lock(File(result_updates, kLockName)); Lock(lock.n);
          std::string stage = String(Load(result_dir, kControlName), "stage");
          Require(stage == "update_install" || stage == "installing", "terminal_or_cancelled");
          CheckControl(result_dir, result_updates, result_job, intent_hash, stage.c_str());
          Atomic(result_dir, kControlName, Control(result_job, intent_hash, "error"));
          Atomic(result_updates, kActiveName, Control(result_job, intent_hash, "error"));
        } catch (...) {} // Do not overwrite a newer native session/Home decision.
      }
      close(result_dir);
    }
    if (result_updates >= 0) close(result_updates);
    return 1;
  }
}

bool ExecuteCliFd(int executable_fd, const std::vector<std::string>& args,
                  unsigned timeout_ms) {
  if (!timeout_ms || timeout_ms > 120000 || args.empty()) return false;
  int pipes[2];
  if (pipe2(pipes, O_CLOEXEC | O_NONBLOCK) != 0) return false;
  Fd read_end(pipes[0]), write_end(pipes[1]);
  std::vector<char*> argv{const_cast<char*>("/bin/miniapp_cli")};
  for (const auto& a : args) {
    if (a.find('\0') != a.npos) return false;
    argv.push_back(const_cast<char*>(a.c_str()));
  }
  argv.push_back(nullptr);
  // This executor is for the one-shot helper, not a multithreaded embedder.
  if (prctl(PR_SET_CHILD_SUBREAPER, 1) != 0) return false;
  pid_t parent = getpid();
  pid_t child = fork();
  if (child < 0) return false;
  if (!child) {
    if (setpgid(0, 0) != 0 || prctl(PR_SET_PDEATHSIG, SIGKILL) != 0 ||
        getppid() != parent) _exit(125);
    int cli = fcntl(executable_fd, F_DUPFD_CLOEXEC, 10);
    if (cli < 0) _exit(125);
    int null = open("/dev/null", O_RDWR | O_CLOEXEC);
    if (null < 0 || dup2(null, 0) < 0 || dup2(write_end.n, 1) < 0 ||
        dup2(null, 2) < 0 || dup3(cli, 3, O_CLOEXEC) < 0) _exit(125);
    int stdout_flags = fcntl(1, F_GETFL);
    if (stdout_flags < 0 || fcntl(1, F_SETFL, stdout_flags & ~O_NONBLOCK) != 0) _exit(125);
    if (syscall(SYS_close_range, 4U, ~0U, 0) != 0) _exit(125);
    if (chdir("/") != 0) _exit(125);
    // Descendants inherit this filter and cannot escape the owned group by
    // daemonizing or moving into another namespace. No global sandbox changes.
    constexpr unsigned namespace_flags = CLONE_NEWNS | CLONE_NEWCGROUP | CLONE_NEWUTS |
        CLONE_NEWIPC | CLONE_NEWUSER | CLONE_NEWPID | CLONE_NEWNET;
#if defined(__aarch64__)
    constexpr unsigned audit_arch = AUDIT_ARCH_AARCH64;
#elif defined(__x86_64__)
    constexpr unsigned audit_arch = AUDIT_ARCH_X86_64;
#else
#error Unsupported installer architecture
#endif
    sock_filter filter[] = {
      BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(seccomp_data, arch)),
      BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, audit_arch, 1, 0),
      BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_KILL_PROCESS),
      BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(seccomp_data, nr)),
#if defined(__x86_64__)
      BPF_JUMP(BPF_JMP | BPF_JSET | BPF_K, 0x40000000U, 10, 0), // Deny x32 ABI.
#endif
      BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_setsid, 9, 0),
      BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_setpgid, 8, 0),
      BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_unshare, 7, 0),
      BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_setns, 6, 0),
      BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_clone3, 4, 0),
      BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_clone, 0, 2),
      BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(seccomp_data, args[0])),
      BPF_JUMP(BPF_JMP | BPF_JSET | BPF_K, namespace_flags, 2, 0),
      BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
      BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | ENOSYS), // libc clone fallback.
      BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | EPERM),
    };
    sock_fprog program{static_cast<unsigned short>(sizeof(filter) / sizeof(filter[0])), filter};
    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0 ||
        prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &program) != 0) _exit(125);
    char* env[] = {const_cast<char*>("PATH=/usr/bin:/bin"),
                   const_cast<char*>("HOME=/"), const_cast<char*>("LANG=C"),
                   const_cast<char*>("LC_ALL=C"), nullptr};
    fexecve(3, argv.data(), env);
    _exit(126);
  }
  setpgid(child, child);
  // Only this freshly created process group is ever signalled.
  std::string output;
  bool overflow = false, timed_out = false, done = false;
  int status = 0;
  auto deadline = Clock::now() + std::chrono::milliseconds(timeout_ms);
  while (!done) {
    char data[4096]; ssize_t n;
    while ((n = read(read_end.n, data, sizeof(data))) > 0) {
      if (output.size() + n <= 65536) output.append(data, n);
      else overflow = true;
      if (Clock::now() >= deadline) break;
    }
    siginfo_t info{};
    int ret = waitid(P_PID, child, &info, WEXITED | WNOHANG | WNOWAIT);
    if (ret == 0 && info.si_pid == child) { done = true; break; }
    if (ret < 0 && errno != EINTR) { overflow = true; break; }
    if (overflow || Clock::now() >= deadline) { timed_out = true; break; }
    std::this_thread::sleep_for(std::chrono::milliseconds(5));
  }
  // Keep the child unreaped until after signalling, pinning its group identity
  // against PID reuse. Cleanup descendants even on successful CLI exit.
  kill(-child, SIGKILL);
  pid_t reaped;
  do { reaped = waitpid(child, &status, 0); } while (reaped < 0 && errno == EINTR);
  int descendant;
  while (waitpid(-child, &descendant, 0) > 0 || errno == EINTR) { errno = 0; }
  // Drain bytes written immediately before exit.
  char data[4096]; ssize_t n;
  while ((n = read(read_end.n, data, sizeof(data))) > 0) {
    if (output.size() + n <= 65536) output.append(data, n); else overflow = true;
  }
  if (!done || reaped != child || timed_out || overflow ||
      !WIFEXITED(status) || WEXITSTATUS(status) != 0) return false;
  try {
    // Falcon CLI can prepend one command label. Do not scan arbitrary output
    // for JSON or accept a label belonging to another command.
    if (args[0] == "install" || args[0] == "start") {
      const auto lf = args[0] + ":\n";
      const auto crlf = args[0] + ":\r\n";
      if (output.compare(0, lf.size(), lf) == 0) output.erase(0, lf.size());
      else if (output.compare(0, crlf.size(), crlf) == 0) output.erase(0, crlf.size());
    }
    Json::Value reply = Parse(output);
    return reply["ret"].isInt() && reply["ret"].asInt() == 0;
  } catch (...) { return false; }
}

bool MiniappCommand(const std::vector<std::string>& args, int package_fd,
                    unsigned timeout_ms) {
  // Descriptor stays owned by Run for the full command/verification lifetime.
  if (args.empty() || (args[0] == "install" && package_fd < 0)) return false;
  int fd = open("/bin/miniapp_cli", O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
  if (fd < 0) return false;
  Fd cli(fd);
  struct stat s{};
  if (fstat(fd, &s) != 0 || !S_ISREG(s.st_mode) || s.st_uid != 0 ||
      (s.st_mode & 0022) || !(s.st_mode & 0111)) return false;
  return ExecuteCliFd(cli.n, args, timeout_ms);
}

NativePlatform::NativePlatform(Cohort cohort, NativePaths paths)
    : cohort_(std::move(cohort)), paths_(std::move(paths)) {
  if (!cohort_.registry_path.empty()) paths_.registry = cohort_.registry_path;
}
void NativePlatform::Bind(const Job& job) { job_ = job; }

Identity NativePlatform::Snapshot(Job& job) {
  Require(job.framework.pid > 1 && job.framework.start_ticks == Birth(paths_.proc, job.framework.pid),
          "framework_session_identity");
  job.target_payload_sha256 = PayloadDigest(job.payloads);
  bool manifest = false, app_version = false;
  for (const auto& f : job.payloads) {
    manifest |= f.path == "manifest.json";
    app_version |= f.path == "assets/browser-app.json";
  }
  Require(manifest && app_version, "target_identity_files_required");
  std::vector<std::string> roots = cohort_.package_root.empty() ? std::vector<std::string>{
      "/userdisk/secondary/miniapp/data/mini_app/pkg", "/userdisk/miniapp/data/mini_app/pkg",
      "/userdata/miniapp/data/mini_app/pkg"} : std::vector<std::string>{cohort_.package_root};
  Registration selected; size_t count = 0;
  for (const auto& root : roots) {
    struct stat exists{};
    const auto registry = paths_.registry.empty() ? root + "/packages.json" : paths_.registry;
    if (lstat((paths_.prefix + registry).c_str(), &exists) != 0) {
      Require(errno == ENOENT, "package_registry_unreadable"); continue;
    }
    // Multiple physical roots/registrations are not silently resolved by order.
    auto registration = Registered(paths_, root);
    selected = registration; job.package_root = root; ++count;
  }
  Require(count == 1 && selected.identity.version == job.current, "current_registration_identity");
  job.active_slot = selected.identity.slot;
  job.current_payload_sha256 = selected.identity.payload_sha256;
  job.active_device = selected.slot.st_dev; job.active_inode = selected.slot.st_ino;
  Bind(job); return selected.identity;
}

InstallAdmission NativePlatform::CheckAdmission() {
  auto qualification = CohortAdmission(cohort_);
  if (!qualification.allowed) return qualification;
  try {
    Require(job_.safety == InstallSafety::kRetainedFrameworkAB, "install_safety_mode");
    CheckIdentity(cohort_, paths_, job_);
    return {true, {}, {}};
  } catch (const std::exception& error) {
    return {false, error.what(), {}};
  } catch (...) {
    return {false, "admission_inspection_failed", {}};
  }
}
bool NativePlatform::Admitted() { return CheckAdmission().allowed; }

bool NativePlatform::Released(const Job& job) {
  try {
    Require(Admitted() && AllReleased(job.release) && ConsumersGone(job), "native_release_fence");
    auto current = Registered(paths_, job.package_root);
    Require(Matches(current.identity, job, false) &&
            static_cast<uint64_t>(current.slot.st_dev) == job.active_device &&
            static_cast<uint64_t>(current.slot.st_ino) == job.active_inode, "active_slot_changed");
    std::string app = paths_.prefix + job.package_root + "/" + kAppId;
    Fd root(Directory(app, false));
    std::string inactive = job.active_slot == "a" ? "b" : "a";
    struct stat s{};
    if (fstatat(root.n, inactive.c_str(), &s, AT_SYMLINK_NOFOLLOW) == 0) {
      Require(S_ISDIR(s.st_mode) && (s.st_dev != current.slot.st_dev || s.st_ino != current.slot.st_ino),
              "inactive_slot_alias");
      Fd target(openat(root.n, inactive.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
      std::vector<Payload> files; std::set<std::pair<uint64_t, uint64_t>> inodes;
      Inventory(target.n, "", files, inodes);
      for (const auto& inode : inodes)
        Require(current.inodes.count(inode) == 0, "cross_slot_inode_alias");
    } else Require(errno == ENOENT, "inactive_slot_unreadable");
    for (const auto& module : cohort_.owned_modules) {
      Require(Relative(module) && module.find('/') == module.npos, "owned_module_name");
      Require(lstat((paths_.prefix + "/sys/module/" + module).c_str(), &s) != 0 &&
              errno == ENOENT, "owned_module_still_loaded");
    }
    Require(job.framework.start_ticks == Birth(paths_.proc, job.framework.pid), "framework_replaced");
    Fd proc(Directory(paths_.proc, false));
    // The ONLY exemption is this pinned shared MiniApp, under the compiled
    // inactive-slot/unlink/SONAME contract. Foreign processes are never exempt.
    Require(References(proc.n, {job.package_root + "/" + kAppId}, job.framework.pid),
            "foreign_package_reference");
    Require(job.framework.start_ticks == Birth(paths_.proc, job.framework.pid), "framework_replaced");
    return true;
  } catch (...) { return false; }
}

std::string NativePlatform::Home() {
  Json::Value registry = SystemJson(paths_.prefix + "/etc/miniapp/resources/local_packages.json");
  Require(registry["PackageList"].isArray(), "home_registry_schema");
  std::set<std::string> ids; std::string home; size_t count = 0;
  for (const auto& entry : registry["PackageList"]) {
    Require(entry.isObject(), "home_registry_entry");
    std::string id = AppId(entry["id"]);
    Require(ids.insert(id).second, "duplicate_registry_id");
    if (entry["Category"] == "HOME") {
      Require(entry["SystemApp"].isBool() && entry["SystemApp"].asBool(), "home_not_system");
      home = id; ++count;
    }
  }
  Require(count == 1 && home != kAppId, "home_not_unique"); return home;
}

Identity NativePlatform::Installed() {
  auto registered = Registered(paths_, job_.package_root);
  if (registered.identity.version == job_.target) {
    Require(registered.identity.slot != job_.active_slot &&
            registered.identity.payload_sha256 == job_.target_payload_sha256 &&
            (static_cast<uint64_t>(registered.slot.st_dev) != job_.active_device ||
             static_cast<uint64_t>(registered.slot.st_ino) != job_.active_inode), "installed_payload_or_slot");
  } else Require(Matches(registered.identity, job_, false), "registered_current_changed");
  return registered.identity;
}
bool NativePlatform::Command(const std::vector<std::string>& a, int fd, unsigned ms) {
  if (paths_.command) return paths_.command(a, fd, ms);
  return MiniappCommand(a, fd, ms);
}

NoReferencesPlatform::NoReferencesPlatform(NoReferencesCohort cohort, NativePaths paths)
    : cohort_(std::move(cohort)), paths_(std::move(paths)) {
  if (!cohort_.registry_path.empty()) paths_.registry = cohort_.registry_path;
}
void NoReferencesPlatform::Bind(const Job& job) { job_ = job; }
InstallAdmission NoReferencesPlatform::CheckAdmission() {
  auto result = NoReferencesAdmission(cohort_);
  if (!result.allowed) return result;
  try {
    Require(job_.safety == InstallSafety::kNoPackageReferences, "install_safety_mode");
    CheckIdentity(cohort_, paths_, job_);
    return {true, {}, {}};
  } catch (const std::exception& error) { return {false, error.what(), {}}; }
  catch (...) { return {false, "admission_inspection_failed", {}}; }
}
bool NoReferencesPlatform::Admitted() { return CheckAdmission().allowed; }
Identity NoReferencesPlatform::Snapshot(Job& job) {
  job.safety = InstallSafety::kNoPackageReferences;
  // Reuse only registration/inventory observations, not A/B admission. Its four
  // retained-framework contract booleans remain false and are never consulted.
  Cohort facts; static_cast<InstallIdentity&>(facts) = cohort_;
  NativePlatform observer(facts, paths_);
  auto identity = observer.Snapshot(job); Bind(job); return identity;
}
bool NoReferencesPlatform::ReadyForHome(const Job& job) {
  try {
    Require(Admitted() && AllReleased(job.release) && ConsumersGone(job), "native_release_fence");
    auto current = Registered(paths_, job.package_root);
    Require(Matches(current.identity, job, false) &&
            static_cast<uint64_t>(current.slot.st_dev) == job.active_device &&
            static_cast<uint64_t>(current.slot.st_ino) == job.active_inode, "active_slot_changed");
    for (const auto& module : cohort_.owned_modules) {
      struct stat info{};
      Require(Relative(module) && module.find('/') == module.npos, "owned_module_name");
      Require(lstat((paths_.prefix + "/sys/module/" + module).c_str(), &info) != 0 &&
              errno == ENOENT, "owned_module_still_loaded");
    }
    return true;
  } catch (...) { return false; }
}
bool NoReferencesPlatform::Released(const Job& job) {
  try {
    Require(ReadyForHome(job), "native_release_fence");
    Fd proc(Directory(paths_.proc, false));
    // Deliberately no retained PID, self, deleted-map, FD or cwd exception.
    Require(NoPackageReferences(proc.n, {job.package_root + "/" + kAppId}),
            "package_references_present");
    Require(job.framework.start_ticks == Birth(paths_.proc, job.framework.pid), "framework_replaced");
    return true;
  } catch (...) { return false; }
}
std::string NoReferencesPlatform::Home() {
  Cohort facts; static_cast<InstallIdentity&>(facts) = cohort_;
  NativePlatform observer(facts, paths_); return observer.Home();
}
Identity NoReferencesPlatform::Installed() {
  auto current = Registered(paths_, job_.package_root);
  if (current.identity.version == job_.target)
    Require(current.identity.payload_sha256 == job_.target_payload_sha256, "installed_payload_unconfirmed");
  else Require(Matches(current.identity, job_, false), "registered_current_changed");
  return current.identity;
}
bool NoReferencesPlatform::Command(const std::vector<std::string>& args, int fd, unsigned ms) {
  if (args.empty() || !Admitted()) return false;
  if (args[0] == "install" && !Released(job_)) return false;
  if (paths_.command) return paths_.command(args, fd, ms);
  return MiniappCommand(args, fd, ms);
}

std::string PrepareIntent(const std::string& workdir, Job& job, int amr_fd, int helper_fd) {
  Validate(job);
  if (job.safety == InstallSafety::kNoPackageReferences) {
    NoReferencesPlatform platform(CompiledNoReferencesCohort()); platform.Snapshot(job);
  } else {
    NativePlatform platform(CompiledCohort()); platform.Snapshot(job);
  }
  return Stage(workdir, job, amr_fd, helper_fd);
}

InstallAdmission CheckInstallCapability() { return CohortAdmission(CompiledCohort()); }
InstallAdmission CheckNoReferencesInstallCapability() {
  return NoReferencesAdmission(CompiledNoReferencesCohort());
}

InstallAdmission CheckInstallAdmission(const Job& job) {
  if (job.safety == InstallSafety::kNoPackageReferences) {
    NoReferencesPlatform platform(CompiledNoReferencesCohort()); platform.Bind(job);
    return platform.CheckAdmission();
  }
  NativePlatform platform(CompiledCohort());
  platform.Bind(job);
  return platform.CheckAdmission();
}

InstallAdmission CheckInstallExit(const InstallExitState& exit) {
  if (exit.code != kInstallExitCode) return {false, "not_update_exit", {}};
  if (exit.home_cancelled) return {false, "update_cancelled_by_home", {}};
  if (!exit.exited_normally) return {false, "supervisor_exit_not_normal", {}};
  InstallAdmission result;
  if (!exit.release.browser_group_gone) result.missing.emplace_back("browser_group_gone");
  if (!exit.release.gpu_group_gone) result.missing.emplace_back("gpu_group_gone");
  if (!exit.release.weston_group_gone) result.missing.emplace_back("weston_group_gone");
  if (!exit.release.owned_planes_released) result.missing.emplace_back("owned_planes_released");
  if (!exit.release.owned_modules_released) result.missing.emplace_back("owned_modules_released");
  result.allowed = result.missing.empty();
  if (!result.allowed) result.reason = "teardown_not_complete";
  return result;
}

bool CommitAfterTeardown(const std::string& workdir, const Job& expected,
                         const std::string& digest, ReleaseFlags flags) {
  try {
    Require(AllReleased(flags) && Hex(expected.job_id, 32) && Hex(digest, 64), "teardown_not_complete");
    Fd work(Directory(workdir)); Fd updates(Subdir(work.n, "updates", false));
    Fd dir(Subdir(updates.n, expected.job_id, false)); Fd lock(File(updates.n, kLockName)); Lock(lock.n);
    Fd intent(File(dir.n, kIntentName)); Require(Digest(intent.n) == digest, "intent_changed");
    Job j = Decode(Parse(Read(intent.n)));
    Require(j.session == expected.session && j.home_epoch == expected.home_epoch, "stale_callback");
    CheckControl(dir.n, updates.n, j, digest, "helper_ready");
    Require(ConsumersGone(j), "consumers_still_alive"); j.release = flags;
    Atomic(dir.n, kControlName, Control(j, digest, "update_install"));
    Atomic(updates.n, kActiveName, Control(j, digest, "update_install")); return true;
  } catch (...) { return false; }
}
bool CancelOnHome(const std::string& workdir, const Job& expected, const std::string& digest) {
  try {
    Require(Hex(expected.job_id, 32) && Hex(digest, 64), "job_identity");
    Fd work(Directory(workdir)); Fd updates(Subdir(work.n, "updates", false));
    Fd dir(Subdir(updates.n, expected.job_id, false)); Fd lock(File(updates.n, kLockName)); Lock(lock.n);
    auto c = Load(dir.n, kControlName); std::string stage = String(c, "stage");
    Require(stage == "helper_ready" || stage == "update_install" || stage == "installing", "terminal_stage");
    CheckControl(dir.n, updates.n, expected, digest, stage.c_str());
    Require(expected.home_epoch != UINT64_MAX, "epoch_overflow");
    c["homeEpoch"] = Json::UInt64(expected.home_epoch + 1); c["stage"] = "cancelled";
    Atomic(dir.n, kControlName, c); Atomic(updates.n, kActiveName, c); return true;
  } catch (...) { return false; }
}

// The immutable intent selects the safety family, not evidence/permission.
// Each family independently uses ONLY its own reviewed compiled qualification.
class CompiledPlatform final : public Platform {
 public:
  void Bind(const Job& job) override {
    if (job.safety == InstallSafety::kNoPackageReferences)
      platform_ = std::make_unique<NoReferencesPlatform>(CompiledNoReferencesCohort());
    else platform_ = std::make_unique<NativePlatform>(CompiledCohort());
    platform_->Bind(job);
  }
  bool Admitted() override { return platform_ && platform_->Admitted(); }
  bool ReadyForHome(const Job& j) override { return platform_ && platform_->ReadyForHome(j); }
  bool Released(const Job& j) override { return platform_ && platform_->Released(j); }
  std::string Home() override { Require(platform_ != nullptr, "native_snapshot_missing"); return platform_->Home(); }
  Identity Installed() override { Require(platform_ != nullptr, "native_snapshot_missing"); return platform_->Installed(); }
  bool Command(const std::vector<std::string>& a, int fd, unsigned ms) override {
    return platform_ && platform_->Command(a, fd, ms);
  }
 private:
  std::unique_ptr<Platform> platform_;
};
}  // namespace pen_update

extern "C" int PenUpdateGetInstallCapabilityV1(PenUpdateInstallCapabilityV1* output,
                                               size_t output_size) {
  if (!output || output_size < sizeof(*output)) return -1;
  *output = {};
  output->abi_version = 1;
  output->struct_size = sizeof(*output);
  try {
    const auto capability = pen_update::CheckInstallCapability();
    if (capability.reason.size() >= sizeof(output->reason)) return -1;
    std::memcpy(output->reason, capability.reason.c_str(), capability.reason.size() + 1);
    static const char* const fields[] = {
        "evidence_sha256", "framework_sha256", "cli_sha256", "hardware_sha256",
        "package_root", "installer_loader_closure", "inactive_slot_only",
        "unlinks_old_inodes", "distinct_library_sonames", "synchronous_proc_fd_reader"};
    for (const auto& missing : capability.missing) {
      bool known = false;
      for (size_t i = 0; i < sizeof(fields) / sizeof(fields[0]); ++i) {
        if (missing == fields[i]) { output->missing_contracts |= uint32_t{1} << i; known = true; break; }
      }
      if (!known) return -1;
    }
    output->available = capability.allowed ? 1 : 0;
    return 0;
  } catch (...) {
    output->available = 0;
    std::strcpy(output->reason, "capability_inspection_failed");
    return -1;
  }
}

#ifndef PEN_UPDATE_INSTALL_NO_MAIN
int main(int argc, char** argv) {
  if (argc != 5) return 1;
  if (syscall(SYS_close_range, 3U, ~0U, 0) != 0) return 1;
  if (chdir("/") != 0) return 1;
  umask(0077);
  if (clearenv() != 0 || setenv("PATH", "/usr/bin:/bin", 1) != 0 ||
      setenv("HOME", "/", 1) != 0 || setenv("LANG", "C", 1) != 0 ||
      setenv("LC_ALL", "C", 1) != 0) return 1;
  pen_update::CompiledPlatform platform;
  return pen_update::Run(argv[1], argv[2], argv[3], argv[4], platform);
}
#endif
