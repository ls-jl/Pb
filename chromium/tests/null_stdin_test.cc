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
// Actual Linux close/ownership implementation; only crash reporting is mocked.
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dirent.h>
#include <dlfcn.h>
#include <fcntl.h>
#include <initializer_list>
#include <signal.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/sysmacros.h>
#include <sys/wait.h>
#include <unistd.h>

#define NOINLINE __attribute__((noinline))
#define NO_SANITIZE(name)
#define RAW_LOG(level, message) ((void)0)
namespace base {
struct ScopedFD {};
namespace internal {
struct ScopedFDCloseTraits {
  static void Acquire(const ScopedFD&, int);
  static void Release(const ScopedFD&, int);
};
}
namespace debug { struct StackTrace { void Print() {} }; }
[[noreturn]] void ImmediateCrash() { std::abort(); }
bool IsFDOwned(int);
}
static int injected;
static int open_calls;
static int NodeOpen(const char* path, int flags) {
  ++open_calls;
  if (injected == 1) { errno = EACCES; return -1; }
  if (injected == 2) { injected = 0; errno = EINTR; return -1; }
  if (injected == 3) {
    injected = 0;
    assert(syscall(SYS_openat, AT_FDCWD, "/dev/zero", O_RDONLY, 0) == 0);
  }
  return static_cast<int>(syscall(SYS_openat, AT_FDCWD, path, flags, 0));
}
#define open NodeOpen
#include "null_stdin_actual.inc"
#undef open

static int Count() {
  DIR* directory = opendir("/proc/self/fd"); assert(directory);
  int count = 0;
  while (auto* entry = readdir(directory))
    if (entry->d_name[0] != '.') ++count;
  closedir(directory); return count;
}
static void Case(int mode) {
  base::subtle::ResetFDOwnership();
  assert(syscall(SYS_close, 0) == 0 || errno == EBADF);
  if (mode == 0) {
    assert(open("/dev/null", O_RDONLY) == 0);
    assert(close(0) == 0 && fcntl(0, F_GETFD) == -1 && errno == EBADF);
    return;
  }
  if (mode == 2 || mode == 3) {
    int pair[2]; assert(socketpair(AF_UNIX, SOCK_STREAM, 0, pair) == 0 && pair[0] == 0);
    if (mode == 3) base::internal::ScopedFDCloseTraits::Acquire({}, 0);
    assert(!base::subtle::PreserveNullStdin());
    assert(write(pair[1], "x", 1) == 1);
    char value; assert(read(0, &value, 1) == 1 && value == 'x');
    if (mode == 3) base::internal::ScopedFDCloseTraits::Release({}, 0);
    assert(close(0) == 0); close(pair[1]); return;
  }
  if (mode == 8) {
    assert(open("/dev/null", O_WRONLY) == 0);
    assert(!base::subtle::PreserveNullStdin());
    assert(close(0) == 0 && fcntl(0, F_GETFD) == -1); return;
  }
  if (mode == 9) {
    injected = 1; assert(!base::subtle::PreserveNullStdin());
    assert(errno == EACCES && fcntl(0, F_GETFD) == -1); return;
  }
  if (mode == 10) injected = 2;
  if (mode == 11) {
    int before = Count(); injected = 3;
    assert(!base::subtle::PreserveNullStdin());
    char value = 1; assert(read(0, &value, 1) == 1 && value == 0);
    assert(Count() == before + 1); close(0); return;
  }
  if (mode == 12) assert(open("/dev/null", O_RDONLY) == 0);
  assert(base::subtle::PreserveNullStdin());
  if (mode == 10) assert(open_calls == 2);
  if (mode != 12) assert(fcntl(0, F_GETFD) & FD_CLOEXEC);
  else assert(!(fcntl(0, F_GETFD) & FD_CLOEXEC));
  base::subtle::EnableFDOwnershipEnforcement(true);
  if (mode == 4) {
    base::internal::ScopedFDCloseTraits::Acquire({}, 0); close(0); assert(false);
  }
  if (mode == 5) {
    int fd = open("/dev/null", O_RDONLY); assert(fd > 2);
    base::internal::ScopedFDCloseTraits::Acquire({}, fd); close(fd); assert(false);
  }
  if (mode == 6) {
    base::subtle::ResetFDOwnership();
    assert(close(0) == 0 && fcntl(0, F_GETFD) == -1); return;
  }
  if (mode == 7) {
    assert(syscall(SYS_close, 0) == 0);
    int pair[2]; assert(socketpair(AF_UNIX, SOCK_STREAM, 0, pair) == 0 && pair[0] == 0);
    assert(close(0) == 0 && fcntl(0, F_GETFD) == -1); close(pair[1]); return;
  }
  const int count = Count();
  for (int i = 0; i < 1024; ++i) {
    assert(base::subtle::PreserveNullStdin());
    errno = ECHILD; assert(close(0) == 0 && errno == ECHILD);
    int fd = open("/dev/null", O_RDONLY); assert(fd > 2);
    assert(close(fd) == 0 && fcntl(fd, F_GETFD) == -1);
    assert(Count() == count);
  }
}
int main() {
  const rlimit limit{0, 0}; assert(setrlimit(RLIMIT_CORE, &limit) == 0);
  for (int mode = 0; mode <= 12; ++mode) {
    pid_t child = fork(); assert(child >= 0);
    if (!child) { Case(mode); _exit(0); }
    int status = 0; assert(waitpid(child, &status, 0) == child);
    if (mode == 4 || mode == 5) assert(WIFSIGNALED(status) && WTERMSIG(status) == SIGABRT);
    else assert(WIFEXITED(status) && WEXITSTATUS(status) == 0);
  }
  puts("Actual null-stdin/close policy: foreign close, owner aborts, pipes, fork reset, EINTR/open races and bounded FDs passed");
}
