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
// Real supervisor/child/wait code; the executable roles below replace hardware.
#define PEN_SUPERVISOR_HOST_TEST 1
#define PEN_BROWSER_PM_DIAGNOSTIC 1
#define main pen_supervisor_entry
#include "../runtime/pen-supervisor.cc"
#undef main
#include <cassert>
#include <fstream>
#include <poll.h>
#include <sys/socket.h>
#include <sys/un.h>

static int readFailure=0;static bool directoryFailure=false,waitForSpawnExit=false;
static pid_t readFailurePid=-1;
static unsigned statReads=0;
extern "C" ssize_t __real_read(int,void*,size_t);
extern "C" struct dirent* __real_readdir(DIR*);
extern "C" int __real_posix_spawn(pid_t*,const char*,const posix_spawn_file_actions_t*,const posix_spawnattr_t*,char* const[],char* const[]);
extern "C" int __wrap_posix_spawn(pid_t* pid,const char* file,const posix_spawn_file_actions_t* actions,
    const posix_spawnattr_t* attributes,char* const args[],char* const environment[]) {
  const int result=__real_posix_spawn(pid,file,actions,attributes,args,environment);
  if(!result && waitForSpawnExit) {
    siginfo_t info{};int observed;
    do {observed=waitid(P_PID,*pid,&info,WEXITED|WNOWAIT);}while(observed<0 && errno==EINTR);
    assert(!observed && info.si_pid==*pid);  // Actual unreaped immediate child exit.
  }
  return result;
}
extern "C" ssize_t __wrap_read(int fd,void* data,size_t size) {
  if(readFailurePid>1) {
    char target[128];
    const std::string link="/proc/self/fd/"+std::to_string(fd);
    const auto length=readlink(link.c_str(),target,sizeof(target));
    const std::string expected="/proc/"+std::to_string(readFailurePid)+"/stat";
    if(length==static_cast<ssize_t>(expected.size()) && !std::memcmp(target,expected.data(),expected.size())) {
      ++statReads;
      if(readFailure==1) {errno=EIO;return -1;}
      if(readFailure==2) {assert(size>=3);std::memcpy(data,"bad",3);return 3;}
    }
  }
  return __real_read(fd,data,size);
}
extern "C" struct dirent* __wrap_readdir(DIR* directory) {
  if(directoryFailure) {errno=EIO;return nullptr;}
  return __real_readdir(directory);
}

namespace {
void store(const std::string& directory,const char* name,const std::string& value) {
  const auto path=directory+"/"+name;std::ofstream output(path);output<<value;output.close();
  assert(output.good() && !chmod(path.c_str(),0600));
}
void event(const std::string& work,const std::string& value) {
  int fd=open((work+"/events").c_str(),O_WRONLY|O_CREAT|O_APPEND|O_CLOEXEC,0600);
  const auto line=value+"\n";assert(fd>=0 && write(fd,line.data(),line.size())==static_cast<ssize_t>(line.size()));close(fd);
}
unsigned generation(const std::string& work) {
  std::map<std::string,std::string> fields;assert(pen::diagnostic::BrowserJournal(readPrivate(work,"gpu-owner-state"),fields));
  return static_cast<unsigned>(std::stoul(fields["generation"]));
}
int ownerRole(int argc,char** argv) {
  assert(argc==5);const std::string work=argv[2],session=argv[3],epoch=argv[4];
  const std::string pid=std::to_string(getpid());pen::ProcessStamp self;assert(pen::ReadProcessStamp(getpid(),self));
  std::string journal="[owner]\nversion=1\nboot="+pen::diagnostic::BrowserText("/proc/sys/kernel/random/boot_id")+
    "\nsession="+session+"\ngeneration="+epoch+"\npid="+pid+"\nbirth="+std::to_string(self.birth)+
    "\ntrial="+std::string(16,'c')+"\nphase=ready\noperation=-1\nborrowed=0\nuncertain=0\nreason=stock-admitted\n";
  for(unsigned n=0;n<3;++n)journal+="module"+std::to_string(n)+"="+pen::gpu::kModules[n].sha+
    ":9:"+std::to_string(31+n)+":"+pen::gpu::kModules[n].note+"\n";
  store(work,"gpu-owner-state",journal);store(work,"gpu-profile","gpu");
  store(work,"gpu-owner-ready",session+"\n"+epoch+"\n"+pid+"\ngpu");
  event(work,"owner-ready-"+epoch);
  char command[8];const auto count=read(STDIN_FILENO,command,sizeof(command));
  const std::string value(command,count>0?static_cast<size_t>(count):0);
  event(work,"owner-command-"+epoch+":"+value.substr(0,value.find('\n')));
  if(value!="stop\n")return 93;
  store(work,"gpu-owner-exit",session+"\n"+epoch+"\n"+pid+"\nreleased");return 0;
}
volatile sig_atomic_t fixtureTerminated=0;
int westonRole() {
  signal(SIGTERM,[](int){fixtureTerminated=1;});const std::string work=getenv("CHROMIUM_VAR_DIR");
  const auto epoch=std::to_string(generation(work));
  int fd=socket(AF_UNIX,SOCK_STREAM,0);assert(fd>=0);
  sockaddr_un address{};address.sun_family=AF_UNIX;
  const std::string path=std::string(getenv("XDG_RUNTIME_DIR"))+"/pen-chromium";
  assert(path.size()<sizeof(address.sun_path));std::memcpy(address.sun_path,path.c_str(),path.size()+1);
  assert(!bind(fd,reinterpret_cast<sockaddr*>(&address),sizeof(address)));
  while(!fixtureTerminated)usleep(1000);
  event(work,"weston-stop-"+epoch);close(fd);unlink(path.c_str());return 0;
}
int browserRole() {
  signal(SIGTERM,[](int){fixtureTerminated=1;});const std::string work=getenv("CHROMIUM_VAR_DIR");
  const auto epoch=generation(work);const std::string session=getenv("CHROMIUM_SESSION_ID");
  store(getenv("XDG_RUNTIME_DIR"),"browser-ready",pen::PresentationReceipt(session,epoch,getpid()));
  event(work,"browser-ready-"+std::to_string(epoch));
  while(!fixtureTerminated) {
    if(epoch==1 && readPrivate(work,"stub-browser-exit")=="75") {event(work,"browser-natural-exit-1");return 75;}
    struct pollfd fd={pen::kControlDescriptor,POLLIN|POLLHUP,0};
    if(poll(&fd,1,5)>0) {
      pen::ControlMessage message{};const auto count=read(fd.fd,message.data(),message.size());
      if(count>0) {
        assert(count==static_cast<ssize_t>(message.size()) && message==pen::StopMessage(session,epoch));
        event(work,"browser-stop-"+std::to_string(epoch));return 0;
      }
    }
  }
  event(work,"browser-term-"+std::to_string(epoch));return 0;
}
void await(const std::string& directory,const char* name) {
  const auto until=Clock::now()+std::chrono::seconds(5);
  while(readPrivate(directory,name).empty()) {assert(Clock::now()<until);usleep(1000);}
}
void send(const std::string& path,const std::string& value) {
  int fd=open(path.c_str(),O_WRONLY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC);
  assert(fd>=0 && write(fd,value.data(),value.size())==static_cast<ssize_t>(value.size()));close(fd);
}
int actor(int argc,char** argv) {
  pen::diagnostic::BrowserOptions options;assert(pen::diagnostic::ParseBrowserOptions(argc,argv,options));
  if(getenv("PM_STUB_INSTANT"))return 6;
  signal(SIGTERM,[](int){_exit(88);});
  assert(!mkdir(options.operation.c_str(),0700));
  const auto fifo=options.operation+"/pm-device-control";assert(!mkfifo(fifo.c_str(),0600));
  int control=open(fifo.c_str(),O_RDWR|O_CLOEXEC);assert(control>=0);
  int held=open(options.operation.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);assert(held>=0);
  pen::ProcessStamp self;struct stat pipe{};assert(pen::ReadProcessStamp(getpid(),self) && !fstat(control,&pipe));
  store(options.operation,"pm-device-test-ready","session="+options.session+"\ngeneration="+options.generation+
    "\noperation_dir="+options.operation+"\nactor_pid="+std::to_string(getpid())+"\nactor_birth="+std::to_string(self.birth)+
    "\nsupervisor_pid="+std::to_string(getppid())+"\ncontrol_device="+std::to_string(pipe.st_dev)+
    "\ncontrol_inode="+std::to_string(pipe.st_ino)+"\nphase=ready\n");
  store(options.operation,"stub-ready","1");
  char bytes[8];const auto count=read(control,bytes,sizeof(bytes));close(control);
  if(!pen::diagnostic::BrowserSameDirectory(held,options.operation,true)) {close(held);return 3;}
  close(held);
  if(count!=3 || std::string(bytes,3)!="go\n") {
    store(options.operation,"stub-cancelled","1");event(options.work,"pm-cancelled");return 1;
  }
  store(options.operation,"stub-running","1");
  if(getenv("PM_STUB_ORPHAN")) {
    const pid_t probe=fork();assert(probe>=0);
    if(probe) return 0;
  }
  usleep(getenv("PM_FULL_SESSION")?450000:180000);store(options.operation,"stub-returned","1");event(options.work,"pm-returned");return 0;
}
void one(const std::string& root,const std::string& work,const char* mode) {
  assert(!mkdir(work.c_str(),0700));
  const std::string session(32,'a'),operation(32,'b');
  const auto op=work+"/pm-"+operation;
  Environment envs=inherited();
  if(std::string(mode)=="orphan")envs["PM_STUB_ORPHAN"]="1";
  if(std::string(mode)=="instant")envs["PM_STUB_INSTANT"]="1";
  Child owner;assert(spawn(owner,root+"/libexec/pen-gpu-owner",{},envs));
  pen::ProcessStamp stamp;assert(pen::ReadProcessStamp(owner.pid,stamp));
  std::string journal="[owner]\nversion=1\nboot="+pen::diagnostic::BrowserText("/proc/sys/kernel/random/boot_id")+
    "\nsession="+session+"\ngeneration=1\npid="+std::to_string(owner.pid)+"\nbirth="+std::to_string(stamp.birth)+
    "\ntrial="+std::string(16,'c')+"\nphase=ready\noperation=-1\nborrowed=0\nuncertain=0\nreason=stock-admitted\n";
  for(unsigned n=0;n<3;++n)journal+="module"+std::to_string(n)+"="+pen::gpu::kModules[n].sha+
    ":9:"+std::to_string(31+n)+":"+pen::gpu::kModules[n].note+"\n";
  store(work,"browser-session",session);store(work,"gpu-owner-state",journal);
  store(work,"gpu-owner-ready",gpuOwnerAck(session,1,owner.pid,"gpu"));
  BrowserPmChild child(root,work,session,1);
  const auto request=[&](const char* generation) {
    store(work,"browser-pm.request","version=1\nsession="+session+"\ngeneration="+generation+
      "\noperation="+operation+"\nmode=devices\n");
  };
  request("2");assert(child.Poll(owner,envs));assert(access(op.c_str(),F_OK) && errno==ENOENT);
  request("1");
  waitForSpawnExit=std::string(mode)=="instant";
  const bool accepted=child.Poll(owner,envs);waitForSpawnExit=false;
  if(std::string(mode)=="instant") {
    assert(!accepted && child.Join() && !child.Poll(owner,envs));
    assert(access(op.c_str(),F_OK) && errno==ENOENT);assert(finish(owner));return;
  }
  assert(accepted);await(op,"stub-ready");
  assert(child.Poll(owner,envs));  // Hold the authenticated original FIFO before replacement.
  int foreignControl=-1;
  if(std::string(mode)=="alias") {
    const auto foreign=work+"/foreign";
    assert(!rename(op.c_str(),(op+"-moved").c_str()) && !mkdir(foreign.c_str(),0700));
    assert(!mkfifo((foreign+"/pm-device-control").c_str(),0600));
    foreignControl=open((foreign+"/pm-device-control").c_str(),O_RDWR|O_NONBLOCK|O_CLOEXEC);
    assert(foreignControl>=0 && !symlink(foreign.c_str(),op.c_str()));
  }
  if(std::string(mode)=="fifo-alias") {
    const auto fifo=op+"/pm-device-control";
    assert(!rename(fifo.c_str(),(fifo+"-moved").c_str()) && !mkfifo(fifo.c_str(),0600));
    foreignControl=open(fifo.c_str(),O_RDWR|O_NONBLOCK|O_CLOEXEC);assert(foreignControl>=0);
  }
  const auto started=Clock::now();
  const bool cancel=std::string(mode)=="cancel" || foreignControl>=0;
  if(!cancel) {send(op+"/pm-device-control","go\n");await(op,"stub-running");}
  if(std::string(mode)=="completed") {
    std::map<std::string,std::string> ready;
    assert(parseBrowserPmFields(readPrivate(op,"pm-device-test-ready"),ready,4096));
    const auto pid=static_cast<pid_t>(std::stol(ready["actor_pid"]));
    await(op,"stub-returned");
    const auto deadline=Clock::now()+std::chrono::seconds(2);
    while(!kill(pid,0) && Clock::now()<deadline) {assert(child.Poll(owner,envs));usleep(1000);}
    assert(kill(pid,0)<0 && errno==ESRCH);  // Reaped without stopping the live consumers.
  }
  if(std::string(mode)=="unwaitable") {
    const pid_t foreign=fork();assert(foreign>=0);
    if(!foreign) {_exit(child.Join()?90:91);}
    usleep(250000);int status=0;assert(waitpid(foreign,&status,WNOHANG)==0);
    // This is a no-hardware test fork, never a deployed supervisor/PM actor.
    assert(!kill(foreign,SIGKILL) && waitpid(foreign,&status,0)==foreign);
    assert(WIFSIGNALED(status));
  }
  stopping=1;assert(child.Join());stopping=0;
  if(cancel) {
    if(std::string(mode)!="alias")assert(!readPrivate(op,"stub-cancelled").empty());
    if(foreignControl>=0) {char byte;assert(read(foreignControl,&byte,1)<0 && errno==EAGAIN);close(foreignControl);}
  } else {
    assert(!readPrivate(op,"stub-returned").empty());
    assert(Clock::now()-started>=std::chrono::milliseconds(150));
  }
  assert(child.Join());
  assert(child.Poll(owner,envs)==!cancel);
  assert(finish(owner));
}
pid_t waitableLeader() {
  const pid_t pid=fork();assert(pid>=0);
  if(!pid)_exit(setpgid(0,0)?3:0);
  siginfo_t info{};int result;
  do {result=waitid(P_PID,pid,&info,WEXITED|WNOWAIT);}while(result<0 && errno==EINTR);
  assert(!result && info.si_pid==pid && info.si_code==CLD_EXITED && info.si_status==0);
  assert(getpgid(pid)==pid);
  return pid;
}
void groupObservationCases() {
  const pid_t owned=waitableLeader(),unrelated=waitableLeader();
  assert(owned!=unrelated);
  // Both groups contain only pinned zombie leaders. A healthy own stat is
  // clear, but an unknown own stat must still block resource release.
  readFailurePid=owned;statReads=0;
  assert(!groupBusy(owned) && statReads==1);
  for(int mode:{1,2}) {
    readFailure=mode;statReads=0;GroupObservation observed;
    assert(groupBusy(owned,&observed) && statReads==1);
    assert(observed.pid==owned && !std::strcmp(observed.stage,mode==1?"read":"parse"));
    assert(observed.error==(mode==1?EIO:EINVAL) && observed.count==(mode==1?-1:3));
    readFailure=0;
  }
  // The old INT_MAX assertion injected into arbitrary nonmembers. Instead,
  // prove a second real group is filtered without reading its poisoned stat.
  readFailurePid=unrelated;
  for(int mode:{1,2}) {
    readFailure=mode;statReads=0;
    assert(getpgid(unrelated)==unrelated && !groupBusy(owned) && statReads==0);
    readFailure=0;
  }
  readFailurePid=-1;
  for(pid_t pid:{owned,unrelated}) {
    int status=-1;pid_t result;
    do {result=waitpid(pid,&status,0);}while(result<0 && errno==EINTR);
    assert(result==pid && WIFEXITED(status) && WEXITSTATUS(status)==0);
  }
}
}
int main(int argc,char** argv) {
  const std::string name=argv[0];
  if(name.substr(name.rfind('/')+1)=="pen-gpu-owner") {
    if(getenv("PM_FULL_SESSION"))return ownerRole(argc,argv);
    for(;;)pause();
  }
  if(name.substr(name.rfind('/')+1)=="weston")return westonRole();
  if(name.substr(name.rfind('/')+1)=="pen_browser")return browserRole();
  if(name.substr(name.rfind('/')+1)=="pm-device-test")return actor(argc,argv);
  if(argc==2 && std::string(argv[1])=="full") {char url[]="about:blank";char* args[]={argv[0],url,nullptr};return pen_supervisor_entry(2,args);}
  assert(argc==2 && !prctl(PR_SET_CHILD_SUBREAPER,1));signal(SIGPIPE,SIG_IGN);
  groupObservationCases();
  directoryFailure=true;assert(groupBusy(INT_MAX));directoryFailure=false;
  BrowserPmRequest parsed;
  const std::string request="version=1\nsession="+std::string(32,'a')+"\ngeneration=1\noperation="+
    std::string(32,'b')+"\nmode=devices\n";
  assert(parseBrowserPmRequest(request,parsed));
  for(const auto& bad:{request+"mode=deep\n",request+"foreign=1\n",std::string("bad"),
      std::string(request).replace(request.find("devices"),7,"other")})assert(!parseBrowserPmRequest(bad,parsed));
  const std::string root=std::string(argv[1])+"/runtime";
  for(const char* mode:{"cancel","alias","fifo-alias","running","completed","instant","orphan","unwaitable"})one(root,std::string(argv[1])+"/"+mode,mode);
  return 0;
}
