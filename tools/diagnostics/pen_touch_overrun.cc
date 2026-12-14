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
// Explicit current-app diagnostic: idle coordinates only, never grab/unbind input.
#define _GNU_SOURCE 1
#include "../../chromium/shared/pen-process-stamp.h"
#include <linux/input.h>
#include <poll.h>
#include <signal.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <cstdio>
#include <cstring>

static std::string read_bounded(const std::string& path,size_t limit)
{
    int fd=open(path.c_str(),O_RDONLY|O_CLOEXEC|O_NONBLOCK);if(fd<0)return {};
    std::string result;char bytes[1024];bool ok=true;
    for(;;) {
        ssize_t n=read(fd,bytes,sizeof(bytes));
        if(n<0 && errno==EINTR)continue;
        if(n<0){ok=false;break;}if(!n)break;
        if(result.size()+static_cast<size_t>(n)>limit){ok=false;break;}
        result.append(bytes,n);
    }
    close(fd);return ok?result:std::string();
}
static bool stopped(pid_t pid)
{ return read_bounded("/proc/"+std::to_string(pid)+"/status",8192).find("\nState:\tT")!=std::string::npos; }

class ResumeGuard {
 public:
    explicit ResumeGuard(int pidfd):pidfd_(pidfd) {}
    ResumeGuard(const ResumeGuard&)=delete;
    ~ResumeGuard(){Finish();}
    bool Arm() {
        int pipe[2];if(pipe2(pipe,O_CLOEXEC))return false;
        child_=fork();
        if(child_<0){close(pipe[0]);close(pipe[1]);return false;}
        if(!child_) {
            // Single-threaded diagnostic child: no C++ allocation after fork.
            close(pipe[1]);struct pollfd p={.fd=pipe[0],.events=POLLIN,.revents=0};
            struct timespec now={};bool expired=clock_gettime(CLOCK_MONOTONIC,&now)!=0;
            int64_t end=static_cast<int64_t>(now.tv_sec)*1000+now.tv_nsec/1000000+150;
            for(;;) {
                if(clock_gettime(CLOCK_MONOTONIC,&now))expired=true;
                int64_t left=end-(static_cast<int64_t>(now.tv_sec)*1000+now.tv_nsec/1000000);
                if(left<=0)expired=true;
                int ready=poll(&p,1,expired?10:static_cast<int>(left));
                if(ready>0) {
                    int resumed=syscall(SYS_pidfd_send_signal,pidfd_,SIGCONT,nullptr,0);
                    close(pipe[0]);_exit(!expired && !resumed?0:1);
                }
                if(ready<0 && errno==EINTR)continue;
                expired=true;
                // Keep restoring until EOF: a descheduled parent may issue
                // STOP after the first deadline. Never exit before that STOP.
                syscall(SYS_pidfd_send_signal,pidfd_,SIGCONT,nullptr,0);
            }
        }
        close(pipe[0]);done_=pipe[1];return true;
    }
    bool Stop(){return child_>0 && !syscall(SYS_pidfd_send_signal,pidfd_,SIGSTOP,nullptr,0);}
    bool Finish() {
        if(child_<=0)return true;
        bool resumed=!syscall(SYS_pidfd_send_signal,pidfd_,SIGCONT,nullptr,0);
        close(done_);done_=-1;int status=0;pid_t result;
        do{result=waitpid(child_,&status,0);}while(result<0 && errno==EINTR);
        bool ok=resumed && result==child_ && WIFEXITED(status) && WEXITSTATUS(status)==0;
        child_=-1;return ok;
    }
 private:
    int pidfd_,done_=-1;pid_t child_=-1;
};

static bool private_value(const char* path,const std::string& expected)
{
    int fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);if(fd<0)return false;
    struct stat st;char bytes[128];ssize_t count=-1;
    if(!fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_uid==geteuid() &&
        (st.st_mode&0777)==0600 && st.st_size==static_cast<off_t>(expected.size()) && expected.size()<sizeof(bytes)) {
        do{count=read(fd,bytes,sizeof(bytes));}while(count<0 && errno==EINTR);
    }
    close(fd);return count>=0 && std::string(bytes,count)==expected;
}
static bool owned_process(uint32_t pid,uint64_t birth,const char* executable,const char* session)
{
    const std::string runtime="/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269/a/assets/browser-runtime/weston";
    pen::ProcessStamp stamp;char target[4096];std::string proc="/proc/"+std::to_string(pid);
    ssize_t size=readlink((proc+"/exe").c_str(),target,sizeof(target));
    if(runtime!=executable || !pen::ReadProcessStamp(pid,stamp) || stamp.birth!=birth ||
        size<=0 || static_cast<size_t>(size)>=sizeof(target) || std::string(target,size)!=runtime)return false;
    std::string environment=read_bounded(proc+"/environ",65536);
    std::string needle="CHROMIUM_SESSION_ID="+std::string(session)+'\0';
    environment.insert(environment.begin(),'\0');
    return environment.find('\0'+needle)!=std::string::npos;
}
static bool idle_touch(int fd,struct input_absinfo& axis,int& x,int& slot)
{
    struct stat st;struct input_absinfo slots;
    int ids[11]={ABS_MT_TRACKING_ID},xs[11]={ABS_MT_POSITION_X};
    if(fstat(fd,&st) || !S_ISCHR(st.st_mode) || ioctl(fd,EVIOCGABS(ABS_MT_SLOT),&slots) ||
        slots.minimum || slots.maximum<1 || slots.maximum>=10 || slots.value<0 || slots.value>slots.maximum ||
        ioctl(fd,EVIOCGABS(ABS_MT_POSITION_X),&axis) || axis.minimum>=axis.maximum ||
        ioctl(fd,EVIOCGMTSLOTS((slots.maximum+2)*sizeof(int)),ids) ||
        ioctl(fd,EVIOCGMTSLOTS((slots.maximum+2)*sizeof(int)),xs))return false;
    for(int i=1;i<=slots.maximum+1;++i)if(ids[i]>=0)return false;
    slot=slots.value;x=xs[1];return x>=axis.minimum && x<=axis.maximum;
}
static bool packet(int fd,const struct input_event* events,size_t count)
{
    ssize_t n;do{n=write(fd,events,count*sizeof(*events));}while(n<0 && errno==EINTR);
    return n==static_cast<ssize_t>(count*sizeof(*events));
}
int main(int argc,char** argv)
{
    uint64_t pid=0,birth=0,last_up=0;
    const std::string work="/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269/data/browser/chromium/";
    if(argc!=9 || std::string(argv[1])!="/dev/input/by-path/hyn_ts" ||
        !pen::StampNumber(argv[2],pid) || pid<=1 || pid>2147483647 ||
        !pen::StampNumber(argv[3],birth) || !birth || !pen::StampNumber(argv[8],last_up) || !last_up || strlen(argv[6])!=32 ||
        strspn(argv[6],"0123456789abcdef")!=32 || argv[5]!=work+"browser-session" ||
        argv[7]!=work+"input-enabled" || !private_value(argv[5],argv[6]) || !private_value(argv[7],"1") ||
        !owned_process(pid,birth,argv[4],argv[6])) {
        fprintf(stderr,"Touch overrun refused: argv, private session or owned-Weston identity\n");return 2;
    }
    int process=syscall(SYS_pidfd_open,pid,0);if(process<0){perror("pidfd_open");return 2;}
    if(!owned_process(pid,birth,argv[4],argv[6])){close(process);return 2;}
    int reader=open(argv[1],O_RDONLY|O_NONBLOCK|O_CLOEXEC);
    int writer=open(argv[1],O_WRONLY|O_NONBLOCK|O_CLOEXEC);
    struct input_absinfo axis;int x=0,slot=0;
    if(reader<0 || writer<0 || !idle_touch(reader,axis,x,slot)) {
        if(reader>=0)close(reader);
        if(writer>=0)close(writer);
        close(process);fprintf(stderr,"Touch overrun refused: unavailable device or active contacts\n");return 2;
    }
    int other=x<axis.maximum?x+1:x-1;unsigned sent=0,dropped=0;
    bool ok=true,resumed=false;uint64_t began=0,ended=0;
    {
        ResumeGuard guard(process);
        began=pen::RendererMonotonicUs();
        ok=began>=last_up && began-last_up<=300000 && guard.Arm() && guard.Stop();
        while(ok && !stopped(pid)) {
            uint64_t now=pen::RendererMonotonicUs();if(!now || now-began>30000){ok=false;break;}
            struct timespec delay={0,1000000};nanosleep(&delay,nullptr);
        }
        for(unsigned i=0;ok && i<4096;++i) {
            if((i%128==0 && (!private_value(argv[7],"1") || !private_value(argv[5],argv[6]))) ||
                pen::RendererMonotonicUs()-began>100000){ok=false;break;}
            struct input_event events[]={{.time={},.type=EV_ABS,.code=ABS_MT_SLOT,.value=0},
                {.time={},.type=EV_ABS,.code=ABS_MT_POSITION_X,.value=i%2?x:other},
                {.time={},.type=EV_SYN,.code=SYN_REPORT,.value=0}};
            ok=packet(writer,events,3);sent+=ok;
        }
        if(sent) {
            struct input_event restore[]={{.time={},.type=EV_ABS,.code=ABS_MT_SLOT,.value=0},
                {.time={},.type=EV_ABS,.code=ABS_MT_POSITION_X,.value=x},
                {.time={},.type=EV_ABS,.code=ABS_MT_SLOT,.value=slot},{.time={},.type=EV_SYN,.code=SYN_REPORT,.value=0}};
            ok=packet(writer,restore,4) && ok;
        }
        resumed=guard.Finish();ended=pen::RendererMonotonicUs();
        ok=ok && began && ended>=began;
    }
    struct input_event events[128];
    for(unsigned batch=0;batch<128;++batch) {
        ssize_t n=read(reader,events,sizeof(events));if(n<0 && errno==EINTR){--batch;continue;}
        if(n<0 && errno==EAGAIN)break;
        if(n<=0 || n%sizeof(events[0])){ok=false;break;}
        for(size_t i=0;i<static_cast<size_t>(n)/sizeof(events[0]);++i)
            dropped+=events[i].type==EV_SYN && events[i].code==SYN_DROPPED;
    }
    struct input_absinfo after;int last_x=0,last_slot=0;
    bool idle=idle_touch(reader,after,last_x,last_slot);
    bool restored=idle && last_x==x && last_slot==slot;
    close(reader);close(writer);close(process);
    printf("{\"frames\":%u,\"observer_dropped\":%u,\"resumed\":%s,\"idle_after\":%s,\"axes_restored\":%s,\"elapsed_us\":%llu,\"up_age_us\":%llu,\"complete\":%s}\n",
        sent,dropped,resumed?"true":"false",idle?"true":"false",restored?"true":"false",static_cast<unsigned long long>(ended-began),
        static_cast<unsigned long long>(began-last_up),
        ok && resumed && restored && sent==4096 && dropped?"true":"false");
    return ok && resumed && restored && sent==4096 && dropped?0:1;
}
