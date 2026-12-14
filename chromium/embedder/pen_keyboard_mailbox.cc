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
#include "pen_keyboard_mailbox.h"

#include <cerrno>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <utility>
#include <string_view>

namespace pen {
namespace {
bool SafeId(const std::string& id) {
  if (id.empty() || id.size() > 96) return false;
  for (char c : id)
    if (!(c >= 'a' && c <= 'z') && !(c >= 'A' && c <= 'Z') &&
        !(c >= '0' && c <= '9') && c != '_' && c != '-') return false;
  return true;
}
bool Private(int fd, bool directory) {
  struct stat st;
  return fd >= 0 && fstat(fd, &st) == 0 && st.st_uid == geteuid() &&
      (directory ? S_ISDIR(st.st_mode) : S_ISREG(st.st_mode)) &&
      (st.st_mode & 0777) == (directory ? 0700 : 0600) &&
      (directory || st.st_nlink == 1);
}
int Child(int parent, const char* name) {
  if (mkdirat(parent, name, 0700) != 0 && errno != EEXIST) return -1;
  int fd = openat(parent, name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
  if (!Private(fd, true)) { if (fd >= 0) close(fd); return -1; }
  return fd;
}
bool Sync(int fd) {
  int result;
  do { result = fsync(fd); } while (result < 0 && errno == EINTR);
  return result == 0;
}
}  // namespace
KeyboardMailbox::KeyboardMailbox(std::string workdir) : workdir_(std::move(workdir)) {}
KeyboardMailbox::~KeyboardMailbox() {
  for (int fd : {status_, responses_, requests_, root_}) if (fd >= 0) close(fd);
}
bool KeyboardMailbox::Prepare() {
  if (root_ >= 0) return requests_ >= 0 && responses_ >= 0 && status_ >= 0;
  int workdir = open(workdir_.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
  if (!Private(workdir, true)) { if (workdir >= 0) close(workdir); return false; }
  int root = Child(workdir, "keyboard");
  close(workdir);
  if (root < 0) return false;
  int requests = Child(root, "requests");
  int responses = Child(root, "responses");
  int status = Child(root, "status");
  if (requests < 0 || responses < 0 || status < 0) {
    for (int fd : {status, responses, requests, root}) if (fd >= 0) close(fd);
    return false;
  }
  root_ = root;
  requests_ = requests;
  responses_ = responses;
  status_ = status;
  return true;
}
bool KeyboardMailbox::Publish(int directory, const std::string& name,
                              const std::string& payload) {
  if (payload.size() > 131072) return false;
  const std::string temporary = name + ".publish";
  int fd = openat(directory, temporary.c_str(),
                  O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
  if (fd < 0) return false;
  size_t offset = 0;
  while (offset < payload.size()) {
    auto remaining = std::string_view(payload).substr(offset);
    ssize_t count = write(fd, remaining.data(), remaining.size());
    if (count < 0 && errno == EINTR) continue;
    if (count <= 0) break;
    offset += static_cast<size_t>(count);
  }
  bool ok = offset == payload.size() && Sync(fd);
  close(fd);
  if (ok) ok = renameat(directory, temporary.c_str(), directory, name.c_str()) == 0;
  if (ok) ok = Sync(directory);
  unlinkat(directory, temporary.c_str(), 0);
  return ok;
}
bool KeyboardMailbox::Open(const std::string& id, const std::string& payload) {
  if (!SafeId(id) || id == current_id_ || !Prepare()) return false;
  // A failed terminal write must remain owned, but must not disable the
  // keyboard permanently after storage recovers. Finish it before a new open.
  if (!current_id_.empty() && (!completion_ || !FlushCompletion())) return false;
  struct stat st;
  // A foreign/live request is not ours to supersede.
  if (fstatat(requests_, "current.json", &st, AT_SYMLINK_NOFOLLOW) == 0 || errno != ENOENT)
    return false;
  current_id_ = id;
  return Publish(requests_, "current.json", payload);
}
KeyboardMailbox::Reply KeyboardMailbox::Claim(const std::string& name, Reply::Kind kind) {
  const std::string claimed = name + ".reading";
  // Claim before reading: an atomic producer overwrite cannot be lost by a
  // read-then-unlink race. There is only one consumer on this task runner.
  struct stat st;
  if (fstatat(responses_, claimed.c_str(), &st, AT_SYMLINK_NOFOLLOW) == 0)
    return {Reply::kError, {}};
  if (renameat(responses_, name.c_str(), responses_, claimed.c_str()) != 0)
    return {errno == ENOENT ? Reply::kNone : Reply::kError, {}};
  int fd = openat(responses_, claimed.c_str(), O_RDONLY | O_NONBLOCK | O_NOFOLLOW | O_CLOEXEC);
  std::string payload;
  bool ok = Private(fd, false);
  char chunk[4096];
  while (ok) {
    ssize_t count = read(fd, chunk, sizeof(chunk));
    if (count < 0 && errno == EINTR) continue;
    if (count == 0) break;
    if (count < 0 || payload.size() + count > 131072) { ok = false; break; }
    payload.append(chunk, static_cast<size_t>(count));
  }
  if (fd >= 0) close(fd);
  unlinkat(responses_, claimed.c_str(), 0);
  return {ok ? kind : Reply::kError, std::move(payload)};
}
KeyboardMailbox::Reply KeyboardMailbox::Poll(const std::string& id) {
  if (!SafeId(id) || id != current_id_) return {Reply::kError, {}};
  for (const auto& entry : {std::pair(".cancel", Reply::kCancel),
                            std::pair(".ok", Reply::kConfirm),
                            std::pair(".update", Reply::kUpdate)}) {
    auto reply = Claim(id + entry.first, entry.second);
    if (reply.kind != Reply::kNone) return reply;
  }
  return {};
}
bool KeyboardMailbox::Complete(const std::string& id, const std::string& payload) {
  if (!SafeId(id) || id != current_id_ || payload.size() > 131072 || !Prepare() ||
      (completion_ && *completion_ != payload)) return false;
  completion_ = payload;
  return FlushCompletion();
}
bool KeyboardMailbox::FlushCompletion() {
  if (!completion_ || current_id_.empty()) return false;
  if (!completion_published_) {
    if (!Publish(status_, current_id_ + ".json", *completion_)) return false;
    completion_published_ = true;
  }
  auto remove = [](int directory, const std::string& name) {
    return unlinkat(directory, name.c_str(), 0) == 0 || errno == ENOENT;
  };
  if (!remove(requests_, "current.json")) return false;
  for (const char* suffix : {".update", ".ok", ".cancel", ".update.reading", ".ok.reading", ".cancel.reading"})
    if (!remove(responses_, current_id_ + suffix)) return false;
  if (!Sync(responses_) || !Sync(requests_)) return false;
  current_id_.clear();
  completion_.reset();
  completion_published_ = false;
  return true;
}
}  // namespace pen
