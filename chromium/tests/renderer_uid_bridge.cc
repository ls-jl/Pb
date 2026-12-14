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
// Local headless research harness only. Each receiver is unprivileged before
// accepting a request. The trusted parent never parses IPC or loads a module.
#include "../platform/isolation/role-launch.h"
#include <algorithm>
#include <array>
#include <cstdio>
#include <cstring>
#include <poll.h>
#include <string>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/sysmacros.h>
#include <sys/wait.h>
#include <sys/signalfd.h>
#include <vector>
#ifdef PB_PREWARM_SEED
#include "content/public/app/content_main.h"
#include "pen_browser/pen_main_delegate.h"
#include "pen_browser/pen_exit.h"
#endif

namespace {
using namespace pen::isolation;
constexpr Assignment ids{58720,1};
constexpr unsigned browser = 58720;
#ifndef PB_TRIAL_SLOTS
#define PB_TRIAL_SLOTS 8
#endif
constexpr int slots = PB_TRIAL_SLOTS;
static_assert(slots>=2 && slots<=8);
constexpr int maxfds = 24;
struct Packet {
  int count;
  int targets[maxfds];
  char args[32768];
};
struct Message {
  Packet packet{};
  iovec io{&packet,sizeof(packet)};
  alignas(cmsghdr) char control[CMSG_SPACE(sizeof(int)*maxfds)]{};
  msghdr msg{};
  Message() {
    msg.msg_iov=&io;
    msg.msg_iovlen=1;
    msg.msg_control=control;
    msg.msg_controllen=sizeof(control);
  }
};
void check(bool ok, const char* stage) {
  if(!ok) {
    dprintf(2,"uid trial failed at %s errno=%d\n",stage,errno);
    _exit(78);
  }
}
std::string& trial_root() {
  static std::string* const path=new std::string;
  return *path;
}
sockaddr_un address{};
bool allowed(int fd) {
  const auto& root=trial_root();
  // Content descriptor keys plus base::GlobalDescriptors::kBaseDescriptor.
  // Excludes console, host log, directories and the supervisor's sockets.
  struct stat st{};
  if(fstat(fd,&st)) return false;
  if(fd==203) return S_ISCHR(st.st_mode) && st.st_rdev==makedev(1,9) &&
      (fcntl(fd,F_GETFL)&O_ACCMODE)==O_RDONLY;
  if(fd==103) {
    struct stat blob{};
    return S_ISREG(st.st_mode) && (fcntl(fd,F_GETFL)&O_ACCMODE)==O_RDONLY &&
        !lstat((root+"/runtime/snapshot_blob.bin").c_str(),&blob) &&
        blob.st_dev==st.st_dev && blob.st_ino==st.st_ino;
  }
  if(fd==3 || fd==4 || fd==5) return S_ISSOCK(st.st_mode);
  return fd>=6 && fd<=10 && S_ISREG(st.st_mode) && st.st_nlink==0;
}
void check_files(unsigned uid) {
  const auto& root=trial_root();
  for(unsigned i=browser;i<=browser+slots;++i) {
    const auto file=root+(i==browser?"/work":"/slot-"+std::to_string(i))+"/control";
    const int fd=open(file.c_str(),O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    if(i!=uid) {
      check(fd<0 && errno==EACCES,"foreign file");
    } else {
      char buf[5];
      check(fd>=0 && read(fd,buf,5)==5 && !memcmp(buf,"test\n",5),"owned file");
      close(fd);
    }
  }
  dprintf(2,"uid-files pid=%d uid=%u own=1 denied=%d\n",getpid(),uid,slots);
}
#ifndef PB_PREWARM_SEED
int proxy(int argc,char** argv) {
  const auto& root=trial_root();
  check(pen::security::InspectIdentity(browser).ok,"proxy identity");
  check(argc>=3 && argv[1]==root+"/runtime/pen_seed","engine");
  check_files(browser);
  Message m;
  size_t at=0;
  for(int i=2;i<argc;i++) {
    const size_t n=strlen(argv[i])+1;
    check(n<=sizeof(m.packet.args)-at,"argv size");
    memcpy(m.packet.args+at,argv[i],n);
    at+=n;
  }
  for(int i=3;i<204;i++) {
    if(fcntl(i,F_GETFD)<0)continue;
    if(!allowed(i)) {
      struct stat info{};
      fstat(i,&info);
      dprintf(2,"unexpected renderer descriptor %d mode=%o bytes=%lld\n",i,
              info.st_mode,static_cast<long long>(info.st_size));
      return 78;
    }
    check(m.packet.count<maxfds,"fd count");
    m.packet.targets[m.packet.count++]=i;
  }
  check(m.packet.count>0,"no descriptors");
  const size_t bytes=sizeof(int)*m.packet.count;
  m.msg.msg_controllen=CMSG_SPACE(bytes);
  auto* c=CMSG_FIRSTHDR(&m.msg);
  c->cmsg_type=SCM_RIGHTS;
  c->cmsg_level=SOL_SOCKET;
  c->cmsg_len=CMSG_LEN(bytes);
  memcpy(CMSG_DATA(c),m.packet.targets,bytes);
  int s=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0);
  check(s>=0 && !connect(s,reinterpret_cast<sockaddr*>(&address),sizeof(address)),"connect");
  check(sendmsg(s,&m.msg,MSG_NOSIGNAL)==sizeof(Packet),"handoff");
  for(int i=0;i<m.packet.count;i++)close(m.packet.targets[i]);
  int status=78;
  return recv(s,&status,sizeof(status),0)==sizeof(status)?status:78;
}
#endif

#ifdef PB_PREWARM_SEED
int run_content(int argc, const char** argv) {
  pen::MainDelegate delegate;
  content::ContentMainParams params(&delegate);
  params.argc = argc;
  params.argv = argv;
  int result = content::ContentMain(std::move(params));
  return result == 0 && pen::RequestedExitCode() ? pen::RequestedExitCode() : result;
}
#endif

void renderer(int peer, unsigned uid, pid_t parent) {
  const auto& root=trial_root();
  check(!prctl(PR_SET_PDEATHSIG,SIGKILL) && getppid()==parent,"renderer lifetime");
  Message m;
  const auto n=recvmsg(peer,&m.msg,MSG_CMSG_CLOEXEC);
  check(n==sizeof(Packet) && !(m.msg.msg_flags&(MSG_TRUNC|MSG_CTRUNC)) &&
        m.packet.count>0 && m.packet.count<=maxfds,"receive");
  auto* c=CMSG_FIRSTHDR(&m.msg);
  check(c && c->cmsg_type==SCM_RIGHTS && c->cmsg_level==SOL_SOCKET &&
        c->cmsg_len==CMSG_LEN(m.packet.count*sizeof(int)) && !CMSG_NXTHDR(&m.msg,c),"rights");
  int temp[maxfds];
  bool mojo=false,entropy=false;
  for(int i=0;i<m.packet.count;i++) {
    int fd;
    memcpy(&fd,CMSG_DATA(c)+i*sizeof(int),sizeof(int));
    temp[i]=fcntl(fd,F_DUPFD_CLOEXEC,220);
    check(temp[i]>=0,"hold descriptor");
    close(fd);
  }
  close(peer);
  for(int i=0;i<m.packet.count;i++) {
    int to=m.packet.targets[i];
    check(to>=3 && to<=203 && (!i || to>m.packet.targets[i-1]) &&
          dup2(temp[i],to)==to && allowed(to),"descriptor policy");
    close(temp[i]);
    mojo|=to==5;
    entropy|=to==203;
  }
  check(mojo && entropy,"required handles");
  const std::string exe=root+"/runtime/pen_seed";
  std::vector<std::string> args{exe};
  int types=0,identities=0;
  for(size_t at=0;at<sizeof(m.packet.args) && m.packet.args[at];) {
    const size_t room=sizeof(m.packet.args)-at;
    const size_t len=strnlen(m.packet.args+at,room);
    check(len<room && args.size()<256,"argv");
    std::string arg(m.packet.args+at,len);
    at+=len+1;
    check(arg.starts_with("--") && arg!="--","switch");
    if(arg.starts_with("--type")) {check(arg=="--type=renderer","role"); ++types;}
    if(arg.starts_with("--pen-process-uid")) {
      check(arg=="--pen-process-uid=58720","original identity");
      ++identities;
      arg="--pen-process-uid="+std::to_string(uid);
    }
    args.push_back(arg);
  }
  check(types==1 && identities==1,"renderer identity");
  std::vector<char*> av;
  for(auto& arg:args) av.push_back(arg.data());
  av.push_back(nullptr);
  const auto home=root+"/slot-"+std::to_string(uid);
  check(!chdir(home.c_str()) && !clearenv(),"private cwd");
  for(const char* key:{"HOME","XDG_RUNTIME_DIR","TMPDIR"})
    check(!setenv(key,home.c_str(),1),"private environment");
  check(!setenv("LD_LIBRARY_PATH",(root+"/runtime/lib").c_str(),1) &&
        !setenv("FONTCONFIG_FILE",(root+"/runtime/fonts.conf").c_str(),1) &&
        !setenv("FONTCONFIG_PATH",(root+"/runtime").c_str(),1),"runtime environment");
  check_files(uid);
#ifdef PB_PREWARM_SEED
  check(pen::security::InspectIdentity(uid).ok,"prewarm credentials");
  const int final_argc=static_cast<int>(args.size());
  std::vector<const char*> content_argv(av.begin(),av.end());
  dprintf(2,"uid-prewarm renderer=%d uid=%u\n",getpid(),uid);
  _exit(run_content(final_argc,content_argv.data()));
#else
  execv(exe.c_str(),av.data());
  check(false,"renderer exec");
#endif
}

void receive(int listener,unsigned slot,pid_t parent) {
  alarm(115);
  const auto uid=ids.uid({Role::Renderer,slot});
  check(!prctl(PR_SET_PDEATHSIG,SIGKILL) && getppid()==parent &&
        pen::security::DropIdentity(uid).ok,"slot identity");
  int peer=accept4(listener,nullptr,nullptr,SOCK_CLOEXEC);
  check(peer>=0,"accept");
  close(listener);
  ucred cred{};
  socklen_t len=sizeof(cred);
  check(!getsockopt(peer,SOL_SOCKET,SO_PEERCRED,&cred,&len) &&
        len==sizeof(cred) && cred.uid==browser && cred.gid==browser,"browser peer");
  const auto owner=getpid();
  sigset_t mask,old;
  sigemptyset(&mask);
  sigaddset(&mask,SIGCHLD);
  check(!sigprocmask(SIG_BLOCK,&mask,&old),"sigmask");
  int signal_fd=signalfd(-1,&mask,SFD_CLOEXEC);
  check(signal_fd>=0,"child monitor");
  pid_t child=fork();
  if(child==0) {
    close(signal_fd);
    check(!sigprocmask(SIG_SETMASK,&old,nullptr),"child mask");
    renderer(peer,uid,owner);
    _exit(78);
  }
  check(child>0,"spawn");
  dprintf(2,"uid-link proxy=%d renderer=%d uid=%u\n",cred.pid,child,uid);
  int status=0;
  for(;;) {
    const pid_t done=waitpid(child,&status,WNOHANG);
    if(done==child)break;
    check(done==0,"wait");
    // The child still owns the unread launch packet. Watch only for hangup.
    pollfd p[]={{peer,0,0},{signal_fd,POLLIN,0}};
    int ready=poll(p,2,-1);
    if(ready<0 && errno==EINTR)continue;
    if(ready<0 || (p[0].revents & (POLLHUP|POLLERR|POLLNVAL))) {
      kill(child,SIGKILL);
      waitpid(child,&status,0);
      break;
    }
  }
  int code=WIFEXITED(status)?WEXITSTATUS(status):78;
  dprintf(2,"uid-exit renderer=%d status=%d\n",child,status);
  send(peer,&code,sizeof(code),MSG_NOSIGNAL);
  _exit(0);
}
}

int main(int argc,char** argv) {
#ifdef PB_PREWARM_SEED
  std::vector<const char*> original(argv,argv+argc+1);
  if(argc<2 || strcmp(argv[1],"--pb-renderer-seed")) {
    return run_content(argc,original.data());
  }
  check(getuid()==0 && geteuid()==0,"seed owner");
  original.erase(original.begin()+1);
  check(std::count_if(original.begin(),original.end()-1,[](const char* s) {
    return !strcmp(s,"--pen-process-uid=58720");
  })==1 && !strcmp(original[1],"--pen-runtime"),"browser credentials");
#endif
  auto& root=trial_root();
  char self[4096];
  check(realpath("/proc/self/exe",self),"self");
  root=std::string(self).substr(0,std::string(self).rfind('/'));
#ifdef PB_PREWARM_SEED
  check(root.ends_with("/runtime"),"seed runtime");
  root.resize(root.size()-8);
#endif
  check(root.starts_with("/userdisk/secondary/pb-isolate-") && root.size()<90,"trial root");
  address.sun_family=AF_UNIX;
  snprintf(address.sun_path,sizeof(address.sun_path),"%s/renderer.sock",root.c_str());
#ifndef PB_PREWARM_SEED
  if(geteuid()!=0)return proxy(argc,argv);
  check(argc==1 && getuid()==0,"pool arguments");
#endif
  int listener=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0);
  check(listener==3 && !bind(listener,reinterpret_cast<sockaddr*>(&address),sizeof(address)) &&
        !chown(address.sun_path,browser,browser) && !chmod(address.sun_path,0600) &&
        !listen(listener,slots),"private listener");
  pid_t owner=getpid();
  for(unsigned i=0;i<slots;i++) {
    const pid_t child=fork();
    if(!child)receive(listener,i,owner);
    check(child>0,"slot creation");
  }
  close(listener);
#ifdef PB_PREWARM_SEED
  // Single-threaded pre-Content fork: no Profile or network state exists yet.
  // The parent itself becomes the browser. No separate resident seed image.
  return run_content(argc-1,original.data());
#else
  check(pen::security::DropIdentity(ids.uid({Role::Worker,0})).ok,"pool drop");
  dprintf(2,"uid-pool ready\n");
  while(wait(nullptr)>0) {}
#endif
}
