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
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "../shared/pen-display-lease.h"
#include <atomic>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <string>
static uint64_t clock_ns;
static bool advance_on_read;
static uint64_t nowNs(){return clock_ns;}
[[maybe_unused]] static uint64_t now(){return nowNs()/1000000;}
static bool fixture_display_read(int directory,pen_display_lease* lease) {
 bool result=pen_display_read(directory,lease);
 if(result && advance_on_read)clock_ns=lease->focus.observed_ns+1;
 return result;
}
struct Probe {
 std::string session=std::string(32,'a');int directory=-1;
 bool stop=false,invalidGeneration=false;
 uint32_t acceptedGeneration=0;
 struct {uint32_t generation=7;} hello;
 pen_touch_lease acceptedLease{};
 std::atomic<uint64_t> leaseChecks{0},leaseRejections{0},futureLeaseRejections{0},expiredLeaseRejections{0};
 std::string readSmall(const char* name) {
  if(std::string(name)=="browser-stop.request")return stop?session:std::string();
  assert(std::string(name)=="display-generation");return session+(invalidGeneration?":8":":7");
 }
#define pen_display_read fixture_display_read
PRODUCTION_ALLOWED
#undef pen_display_read
};
static void publish(Probe& p,uint32_t sequence,unsigned reason,uint64_t observed) {
 pen_display_lease lease{};lease.generation=7;
 assert(pen_touch_issue(&lease.focus,p.session.c_str(),1,sequence,reason,observed));
 unlinkat(p.directory,"display-lease",0);
 int fd=openat(p.directory,"display-lease",O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0600);
 assert(fd>=0 && write(fd,&lease,sizeof(lease))==(ssize_t)sizeof(lease));close(fd);
}
int main() {
 char path[]="/tmp/pb-parent-snapshot-XXXXXX";assert(mkdtemp(path));
 Probe p;p.directory=open(path,O_RDONLY|O_DIRECTORY|O_CLOEXEC);assert(p.directory>=0);
 clock_ns=1000000000;assert(!p.allowed());
 publish(p,1,PEN_FOCUS_CLEAR,clock_ns+789);advance_on_read=true;
 assert(p.allowed() && !p.futureLeaseRejections && !p.expiredLeaseRejections);
 advance_on_read=false;assert(p.allowed());
 ++clock_ns;publish(p,2,PEN_FOCUS_PANEL,clock_ns);assert(!p.allowed());
 ++clock_ns;publish(p,3,PEN_FOCUS_CLEAR,clock_ns);assert(p.allowed());
 clock_ns+=PEN_TOUCH_LEASE_NS;assert(!p.allowed() && p.expiredLeaseRejections==1);
 publish(p,4,PEN_FOCUS_CLEAR,clock_ns+1);assert(!p.allowed() && p.futureLeaseRejections==1);
 ++clock_ns;assert(p.allowed());
 p.invalidGeneration=true;assert(!p.allowed());p.invalidGeneration=false;
 p.stop=true;assert(!p.allowed());p.stop=false;
 publish(p,3,PEN_FOCUS_CLEAR,clock_ns);assert(!p.allowed());
 unlinkat(p.directory,"display-lease",0);close(p.directory);assert(!rmdir(path));
}
