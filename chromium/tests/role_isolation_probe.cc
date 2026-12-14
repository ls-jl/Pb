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
// Bounded native integration test. The only files opened are our fixtures.
#include "../platform/isolation/role-launch.h"
#include <cstdio>
#include <ctime>
#include <sys/wait.h>
#include <sys/socket.h>
#include <cstddef>
#include <cstring>
#include <sys/un.h>

using namespace pen::isolation;
namespace {
constexpr unsigned kFirst=58720;
constexpr Principal kPrincipals[]={{Role::Browser,0},{Role::Renderer,0},
                                  {Role::Renderer,1},{Role::Worker,0}};
constexpr unsigned kRoles=sizeof(kPrincipals)/sizeof(Principal);
constexpr unsigned kLoops=50000;
constexpr const char* kNames[]={"browser","page-a","page-b","worker"};
uint64_t Now() {
  timespec t{};
  if (clock_gettime(CLOCK_MONOTONIC,&t)) std::abort();
  return static_cast<uint64_t>(t.tv_sec)*1000000000+t.tv_nsec;
}
struct Sample {
  uint64_t start_ns,work_ns;
  unsigned mask,uid,checksum;
  bool pipe_only,read_only,network_socket;
};
bool Run(const char* dir, unsigned slot, bool split, unsigned round, int grantfd,
         int secret, Sample& result) {
  int channel[2];
  if (pipe2(channel,O_CLOEXEC)) return false;
  const pid_t parent=getpid();
  const uint64_t start=Now();
  const pid_t pid=fork();
  if (!pid) {
    alarm(5);
    const Assignment owner{kFirst,round+1};
    const Principal role=kPrincipals[slot];
    struct stat st{};
    if(fstat(grantfd,&st)) _exit(9);
    ReadGrant grant{role,kFirst,owner.generation,grantfd,st.st_dev,st.st_ino};
    if (grant.Matches({kFirst,round+2},role) ||
        grant.Matches(owner,kPrincipals[(slot+1)%kRoles])) _exit(10);
    // The control uses the identical cleanup path, with a common test UID.
    if (!split) { grant.recipient=kPrincipals[0]; }
    const auto status=EnterRole(owner,grant.recipient,parent,channel[1],&grant);
    if (!status.ok) _exit(11);
    Sample s{};
    s.start_ns=Now()-start;
    s.uid=geteuid();
    s.pipe_only=fcntl(secret,F_GETFD)<0 && errno==EBADF &&
        fcntl(channel[0],F_GETFD)<0 && errno==EBADF;
    char value=0;
    s.read_only=pread(grantfd,&value,1,0)==1 && value=='R' &&
        pwrite(grantfd,"X",1,0)==-1 && errno==EBADF;
    for(unsigned i=0;i<kRoles;++i) {
      char path[192];
      snprintf(path,sizeof(path),"%s/%s",dir,kNames[i]);
      int fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
      if(fd<0) {
        if(errno!=EACCES) _exit(12);
      } else {
        if(read(fd,&value,1)!=1 || value!=static_cast<char>('a'+i)) _exit(13);
        close(fd);
        s.mask|=1u<<i;
      }
    }
    int sock=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
    s.network_socket=sock>=0;
    if(sock>=0)close(sock); // no connect, no external traffic
    const uint64_t work=Now();
    for(unsigned i=0;i<kLoops;++i) {
      if(pread(grantfd,&value,1,0)!=1) _exit(14);
      s.checksum+=value;
    }
    s.work_ns=Now()-work;
    _exit(write(channel[1],&s,sizeof(s))==sizeof(s)?0:15);
  }
  close(channel[1]);
  int status=0;
  const bool ok=pid>0 && waitpid(pid,&status,0)==pid &&
      WIFEXITED(status) && WEXITSTATUS(status)==0 &&
      read(channel[0],&result,sizeof(result))==sizeof(result);
  close(channel[0]);
  if (!ok) std::fprintf(stderr,"child failed: %d\n",status);
  return ok && result.mask==(split?1u<<slot:15u) &&
      result.uid==Assignment{kFirst,round+1}.uid(kPrincipals[split?slot:0]) && result.pipe_only &&
      result.read_only && result.checksum==kLoops*'R';
}

bool Trial(const char* path,int dir) {
  for(unsigned i=0;i<=kRoles;++i) {
    const int fd=openat(dir,i==kRoles?"grant":kNames[i],
        O_CREAT|O_EXCL|O_CLOEXEC|O_WRONLY|O_NOFOLLOW,0600);
    const char c=i==kRoles?'R':static_cast<char>('a'+i);
    if(fd<0 || write(fd,&c,1)!=1 || close(fd))return false;
  }
  int grant=openat(dir,"grant",O_CLOEXEC|O_RDONLY|O_NOFOLLOW);
  if(grant<0 || fchmod(dir,0711))return false;
  for(unsigned round=0;round<6;++round) {
    for(unsigned pass=0;pass<2;++pass) {
      const bool split=(round+pass)%2;
      for(unsigned i=0;i<kRoles;++i) {
        const unsigned id=Assignment{kFirst,round+1}.uid(kPrincipals[split?i:0]);
        if(fchownat(dir,kNames[i],id,id,AT_SYMLINK_NOFOLLOW))return false;
      }
      for(unsigned i=0;i<kRoles;++i) {
        Sample s{};
        if(!Run(path,i,split,round,grant,dir,s))return false;
        std::printf("%u %u %u %u %u %llu %llu %u\n",round,split,i,s.uid,s.mask,
            static_cast<unsigned long long>(s.start_ns),
            static_cast<unsigned long long>(s.work_ns),s.network_socket);
      }
    }
  }
  return close(grant)==0;
}
}
int main() {
  if(getuid()!=0 || geteuid()!=0)return 2;
  // A process-scoped lock with no persistent filesystem entry.
  int lock=socket(AF_UNIX,SOCK_DGRAM|SOCK_CLOEXEC,0);
  sockaddr_un addr{};
  addr.sun_family=AF_UNIX;
  constexpr char label[]="pb-role-test-58720";
  memcpy(addr.sun_path+1,label,sizeof(label)-1);
  if(lock<0 || bind(lock,reinterpret_cast<sockaddr*>(&addr),
                    offsetof(sockaddr_un,sun_path)+sizeof(label))) return 6;
  umask(0077);
  char path[]="/tmp/pb-roles-XXXXXX";
  if(!mkdtemp(path))return 3;
  int dir=open(path,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
  if(dir<0)return 4;
  bool ok=Trial(path,dir);
  for(const char* name:kNames)if(unlinkat(dir,name,0))ok=false;
  if(unlinkat(dir,"grant",0)||close(dir)||rmdir(path))ok=false;
  return ok?0:5;
}
