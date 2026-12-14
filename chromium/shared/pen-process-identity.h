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
#include <cerrno>
#include <cstdint>
#include <dirent.h>
#include <grp.h>
#include <linux/capability.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <unistd.h>

namespace pen::security {
struct IdentityResult {
  const char* stage="not-started";
  int error=0;
  bool ok=false;
};
inline bool ApplicationUid(unsigned uid) {return uid>=50000 && uid<60000;}
inline IdentityResult InspectIdentity(unsigned uid) {
  IdentityResult result;
  uid_t real,effective,saved;gid_t gr,ge,gs;
  if(!ApplicationUid(uid) || getresuid(&real,&effective,&saved) || getresgid(&gr,&ge,&gs) ||
      real!=uid || effective!=uid || saved!=uid || gr!=uid || ge!=uid || gs!=uid || getgroups(0,nullptr)!=0)
    return {"credentials",errno?errno:EPERM,false};
  __user_cap_header_struct header{_LINUX_CAPABILITY_VERSION_3,0};
  __user_cap_data_struct caps[2]{};
  if(syscall(SYS_capget,&header,caps))return {"capget",errno,false};
  for(const auto& cap:caps)if(cap.effective || cap.permitted || cap.inheritable)
    return {"capabilities",EPERM,false};
  if(prctl(PR_GET_NO_NEW_PRIVS,0,0,0,0)!=1)return {"no-new-privileges",errno?errno:EPERM,false};
  for(int cap=0;cap<64;++cap) {
    const int present=prctl(PR_CAPBSET_READ,cap,0,0,0);
    if(present<0 && errno==EINVAL && cap>0)break;
    if(present!=0)return {"capability-bounding-set",present<0?errno:EPERM,false};
  }
  result.stage="nonroot-no-capabilities";result.ok=true;return result;
}
// Invoke only before browser threads start, or in the single-threaded child
// returned by the zygote. This is UID isolation, not a namespace/seccomp sandbox.
inline IdentityResult DropIdentity(unsigned uid) {
  if(!ApplicationUid(uid))return {"identity-range",EINVAL,false};
  if(geteuid()!=0)return InspectIdentity(uid);
  const pid_t parent=getppid();int death_signal=0;
  if(prctl(PR_GET_PDEATHSIG,&death_signal,0,0,0))return {"parent-death-query",errno,false};
  DIR* tasks=opendir("/proc/self/task");
  if(!tasks)return {"thread-inspection",errno,false};
  unsigned count=0;errno=0;
  while(const auto* entry=readdir(tasks))if(entry->d_name[0]!='.')++count;
  const int scan_error=errno;closedir(tasks);
  if(scan_error || count!=1)return {"identity-requires-single-thread",scan_error?scan_error:EBUSY,false};
  if(prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0))return {"no-new-privileges",errno,false};
  if(prctl(PR_CAP_AMBIENT,PR_CAP_AMBIENT_CLEAR_ALL,0,0,0))return {"ambient-capabilities",errno,false};
  for(int cap=0;cap<64;++cap) {
    const int present=prctl(PR_CAPBSET_READ,cap,0,0,0);
    if(present<0 && errno==EINVAL && cap>0)break;
    if(present<0 || prctl(PR_CAPBSET_DROP,cap,0,0,0))return {"drop-bounding-capabilities",errno,false};
  }
  if(prctl(PR_SET_KEEPCAPS,0,0,0,0))return {"keep-capabilities",errno,false};
  if(setgroups(0,nullptr) || setresgid(uid,uid,uid) || setresuid(uid,uid,uid))
    return {"drop-credentials",errno,false};
  // Credential transitions clear PDEATHSIG. Restore the owned launcher's
  // existing guard, without inventing a signal for an unguarded caller.
  if(prctl(PR_SET_PDEATHSIG,death_signal,0,0,0) || getppid()!=parent)
    return {"parent-death-guard",errno?errno:ESRCH,false};
  __user_cap_header_struct header{_LINUX_CAPABILITY_VERSION_3,0};
  __user_cap_data_struct empty[2]{};
  if(syscall(SYS_capset,&header,empty))return {"clear-capabilities",errno,false};
  if(prctl(PR_SET_DUMPABLE,0,0,0,0))return {"dumpable",errno,false};
  return InspectIdentity(uid);
}
} // namespace pen::security
