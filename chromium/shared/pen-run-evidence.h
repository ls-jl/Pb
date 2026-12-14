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
#ifndef PEN_RUN_EVIDENCE_H_
#define PEN_RUN_EVIDENCE_H_

#include <algorithm>
#include <cerrno>
#include <cstdint>
#include <ctime>
#include <fcntl.h>
#include <linux/fs.h>
#include <string>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>
#include "pen-run-log.h"

namespace pen {
namespace run_evidence {
constexpr size_t kLogBytes = 64 * 1024;
constexpr size_t kReceiptBytes = 4096;
constexpr size_t kBundleBytes = 272 * 1024;

inline int OpenDirectory(const std::string& path) {
  if (path.empty() || path[0] != '/' || path.size() >= 4096 ||
      path.find('\0') != std::string::npos || path.find_first_of("\r\n") != std::string::npos) return -1;
  int fd = open("/", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
  size_t offset = 1;
  while (fd >= 0 && offset < path.size()) {
    const auto end = path.find('/', offset);
    const auto part = path.substr(offset, end == std::string::npos ? end : end - offset);
    if (part == "." || part == "..") { close(fd); return -1; }
    if (!part.empty()) {
      int next = openat(fd, part.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
      close(fd); fd = next;
    }
    if (end == std::string::npos) break;
    offset = end + 1;
  }
  struct stat info{};
  if (fd >= 0 && (fstat(fd, &info) || info.st_uid != geteuid() ||
      (info.st_mode & 07777) != 0700)) { close(fd); return -1; }
  return fd;
}

inline bool OwnedRegular(const struct stat& info) {
  return S_ISREG(info.st_mode) && info.st_uid == geteuid() &&
      info.st_nlink == 1 && (info.st_mode & 07777) == 0600 && info.st_size >= 0;
}

inline bool ReadOwned(int directory, const char* name, size_t limit, bool tail,
    std::string& value, struct stat& info, bool& exists) {
  value.clear(); info = {}; exists = false;
  int fd = openat(directory, name, O_RDONLY | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK);
  if (fd < 0) return errno == ENOENT;
  exists = true;
  bool ok = !fstat(fd, &info) && OwnedRegular(info) &&
      (tail || static_cast<uint64_t>(info.st_size) <= limit);
  const off_t start = tail && info.st_size > static_cast<off_t>(limit) ? info.st_size - limit : 0;
  if (ok) ok = lseek(fd, start, SEEK_SET) >= 0;
  if (ok) value.resize(static_cast<size_t>(std::min<off_t>(info.st_size, limit)));
  size_t used = 0;
  while (ok && used < value.size()) {
    ssize_t count = read(fd, &value[used], value.size() - used);
    if (count < 0 && errno == EINTR) continue;
    if (count <= 0) ok = false;
    else used += static_cast<size_t>(count);
  }
  close(fd);
  return ok;
}

inline std::string HexBytes(const std::string& value) {
  constexpr char digits[] = "0123456789abcdef";
  std::string encoded; encoded.reserve(value.size() * 2);
  for (unsigned char byte : value) { encoded += digits[byte >> 4]; encoded += digits[byte & 15]; }
  return encoded;
}

// Callers serialize archival and ensure the source generation's children have
// stopped. The host uses browser-host.lock; the supervisor owns session.lock.
enum class PublishMode { kReplace, kIfAbsent };
inline bool Publish(int directory, const char* name, const std::string& value,
    PublishMode mode = PublishMode::kReplace) {
  const std::string target(name);
  if ((target != "browser-exit.json" && target != "browser.previous-run.json" &&
       target != "browser.unreceipted-run.json") || value.size() > kBundleBytes ||
      (target == "browser-exit.json" && value.size() > kReceiptBytes)) return false;
  constexpr char stage[] = ".browser.previous-run.tmp";
  struct stat info{};
  if (!fstatat(directory, name, &info, AT_SYMLINK_NOFOLLOW)) {
    if (!OwnedRegular(info)) return false;
  } else if (errno != ENOENT) return false;
  if (!fstatat(directory, stage, &info, AT_SYMLINK_NOFOLLOW)) {
    if (!OwnedRegular(info) || unlinkat(directory, stage, 0)) return false;
  } else if (errno != ENOENT) return false;
  int fd = openat(directory, stage, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
  if (fd < 0) return false;
  bool ok = true;
  size_t used = 0;
  while (used < value.size()) {
    ssize_t count = write(fd, value.data() + used, value.size() - used);
    if (count < 0 && errno == EINTR) continue;
    if (count <= 0) { ok = false; break; }
    used += static_cast<size_t>(count);
  }
  if (ok) ok = !fsync(fd);
  close(fd);
  if (ok && mode == PublishMode::kIfAbsent) {
    // Another owner can publish a specific exit while this fallback is being
    // written. Never replace it, even after an earlier missing-file check.
    // A link/unlink publication would leave two links after a crash between
    // those operations, contradicting our single-link recovery requirement.
    const bool published = syscall(SYS_renameat2, directory, stage, directory,
        name, RENAME_NOREPLACE) == 0;
    ok = published || errno == EEXIST;
    if (!published && unlinkat(directory, stage, 0)) ok = false;
    if (fsync(directory)) ok = false;
  } else {
    if (ok) ok = !renameat(directory, stage, directory, name) && !fsync(directory);
    if (!ok) unlinkat(directory, stage, 0);
  }
  return ok;
}

inline bool Preserve(const std::string& workdir, bool consume_receipt,
    std::string& receipt, std::string& error, const std::string& fallback = {}) {
  receipt.clear();
  if (fallback.size() > kReceiptBytes) { error = "invalid fallback receipt"; return false; }
  int directory = OpenDirectory(workdir);
  if (directory < 0) { error = "cannot open private evidence directory"; return false; }
  struct stat receipt_info{}, app_info{}, weston_info{}, prior_info{};
  bool has_receipt = false, has_app = false, has_weston = false, has_prior = false;
  std::string app, weston, prior;
  bool ok = ReadOwned(directory, "browser-exit.json", kReceiptBytes, false, receipt, receipt_info, has_receipt);
  // Never replace an existing receipt (including its byte format) with a
  // reconstructed one. Fallbacks are only for a known unreceipted generation.
  if (ok && !has_receipt) receipt = fallback;
  run_log::Journal(workdir).WithEvidence(kLogBytes, [&](const std::string& journal, bool legacy) {
    if (ok && legacy) {
      ok = ReadOwned(directory, "chromium.log", kLogBytes, true, app, app_info, has_app)
          && ReadOwned(directory, "weston.log", kLogBytes, true, weston, weston_info, has_weston)
          && ReadOwned(directory, "browser.previous-run.json", kBundleBytes, false, prior, prior_info, has_prior);
      if (!journal.empty()) { app = journal; has_app = true; }
    }
    if (ok && (!receipt.empty() || has_receipt || has_app || has_weston)) {
      const auto observed = has_receipt ? receipt_info.st_mtime : receipt.empty() ? 0 : std::time(nullptr);
      const std::string bundle = "{\"schema\":1,\"receipt_time\":" + std::to_string(observed) +
          ",\"receipt\":\"" + HexBytes(receipt) + "\",\"app\":\"" + HexBytes(app) +
          "\",\"weston\":\"" + HexBytes(weston) + "\"}";
      ok = Publish(directory, has_receipt || !receipt.empty() || !has_prior ?
          "browser.previous-run.json" : "browser.unreceipted-run.json", bundle);
    }
  });
  if (ok && consume_receipt && has_receipt) {
    struct stat current{};
    ok = !fstatat(directory, "browser-exit.json", &current, AT_SYMLINK_NOFOLLOW)
        && current.st_dev == receipt_info.st_dev && current.st_ino == receipt_info.st_ino
        && current.st_size == receipt_info.st_size
        && current.st_mtim.tv_sec == receipt_info.st_mtim.tv_sec
        && current.st_mtim.tv_nsec == receipt_info.st_mtim.tv_nsec
        && !unlinkat(directory, "browser-exit.json", 0) && !fsync(directory);
  }
  close(directory);
  if (!ok) { receipt.clear(); error = "previous-run evidence was not safely archived"; }
  return ok;
}

inline bool PreserveRestart(const std::string& workdir, const std::string& session,
    unsigned generation, int result, bool presented, bool cleaned, bool restart,
    std::string& error) {
  if (!restart) return true;
  if (!cleaned || !generation || session.size() != 32 ||
      session.find_first_not_of("0123456789abcdef") != std::string::npos ||
      result < 0 || result > 255 || (result != 73 && result != 75 && presented)) {
    error = "generation is not eligible for evidence-preserving restart";
    return false;
  }
  const std::string fallback = "{\"reason\":\"" +
      std::string(result == 73 || result == 75 ? "controlled_restart" : "start_failed") +
      "\",\"code\":" + std::to_string(result) + ",\"session\":\"" + session +
      "\",\"generation\":" + std::to_string(generation) +
      ",\"everReady\":" + (presented ? "true" : "false") + "}";
  std::string receipt;
  return Preserve(workdir, true, receipt, error, fallback);
}
}  // namespace run_evidence
}  // namespace pen
#endif  // PEN_RUN_EVIDENCE_H_
