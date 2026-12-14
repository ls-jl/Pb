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
#pragma once
#include "../../shared/pen-process-identity.h"
#include <cstdlib>
#include <fcntl.h>
#include <signal.h>
#include <sys/stat.h>

namespace pen::isolation {
enum class Role : unsigned { Browser, Renderer, Worker };

struct Principal {
  Role role;
  unsigned slot;
  bool operator==(const Principal&) const = default;
};

// Issued by the single-threaded trusted launcher. Not parsed from renderer
// arguments. The launcher must reserve this UID range until all children exit.
struct Assignment {
  unsigned first_uid;
  uint64_t generation;
  static constexpr unsigned kSlots = 16;
  unsigned uid(Principal p) const {
    if (!generation || p.slot >= kSlots || !security::ApplicationUid(first_uid) ||
        !security::ApplicationUid(first_uid + 2*kSlots)) return 0;
    unsigned index;
    switch (p.role) {
      case Role::Browser: if (p.slot) return 0; index=0; break;
      case Role::Renderer: index=1+p.slot; break;
      case Role::Worker: index=1+kSlots+p.slot; break;
      default: return 0;
    }
    return first_uid + index;
  }
};

struct ReadGrant {
  Principal recipient;
  unsigned first_uid;
  uint64_t generation;
  int fd;
  dev_t device;
  ino_t inode;
  bool Matches(const Assignment& owner, Principal role) const {
    struct stat s{};
    const int flags = fcntl(fd, F_GETFL);
    return owner.uid(role) && first_uid == owner.first_uid &&
           recipient == role && generation == owner.generation &&
           fd >= 3 && flags >= 0 && !(flags & O_PATH) && (flags & O_ACCMODE) == O_RDONLY &&
           !fstat(fd,&s) && S_ISREG(s.st_mode) && s.st_nlink == 1 &&
           s.st_dev == device && s.st_ino == inode && !(s.st_mode & 0022);
  }
};

// Pre-thread child only. On any failure the caller must immediately _exit.
// No inherited console, directory, socket or file except the selected grant
// and the one-way status pipe. No exec or command interface here.
inline security::IdentityResult EnterRole(const Assignment& owner, Principal role,
                                          pid_t parent, int report, const ReadGrant* grant) {
  struct stat st{};
  if (!owner.uid(role) || parent <= 1 || getppid() != parent ||
      report < 3 || fstat(report, &st) || !S_ISFIFO(st.st_mode) ||
      (fcntl(report, F_GETFL) & O_ACCMODE) != O_WRONLY ||
      (grant && !grant->Matches(owner, role))) return {"grant", EINVAL, false};
  if (prctl(PR_SET_PDEATHSIG, SIGKILL,0,0,0) || getppid() != parent ||
      chdir("/") || clearenv()) return {"prepare", EPERM, false};
  umask(0077);
  DIR* fds = opendir("/proc/self/fd");
  if (!fds) return {"fd-scan",errno,false};
  int error = 0;
  for (;;) {
    errno = 0;
    auto* e = readdir(fds);
    if (!e) { error = errno; break; }
    if (e->d_name[0] == '.') continue;
    char* end = nullptr;
    long fd = strtol(e->d_name,&end,10);
    if (errno || *end || fd<0 || fd>INT32_MAX) { error = EINVAL; break; }
    if (fd == dirfd(fds) || fd == report || (grant && fd == grant->fd)) continue;
    if (close(static_cast<int>(fd))) { error=errno; break; }
  }
  if (closedir(fds) || error) return {"fd-close",error ? error : errno,false};
  auto result = security::DropIdentity(owner.uid(role));
  if (!result.ok) return result;
  if (getppid()!=parent || prctl(PR_GET_DUMPABLE)!=0 ||
      (grant && !grant->Matches(owner, role))) return {"verify",EPERM,false};
  return result;
}
}  // namespace pen::isolation
