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
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <limits.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ptrace.h>
#include <sys/uio.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <elf.h>
#if defined(__x86_64__)
#include <sys/user.h>
#endif

#define STACK_DEPTH 48
#define STACK_WINDOW UINT64_C(1048576)
#ifndef STACK_PTRACE
#define STACK_PTRACE ptrace
#endif
#ifndef STACK_READ
#define STACK_READ process_vm_readv
#endif
static volatile sig_atomic_t interrupted;
static void interrupt_handler(int signal) { (void)signal;interrupted=1; }
static uint64_t now_ns(void)
{
    struct timespec t;if(clock_gettime(CLOCK_MONOTONIC,&t))return 0;
    return (uint64_t)t.tv_sec*1000000000u+(uint64_t)t.tv_nsec;
}
static bool decimal(const char *s,uint64_t *v)
{
    if(!s || !*s)return false;
    for(const char *p=s;*p;++p)if(*p<'0'||*p>'9')return false;
    char *end;errno=0;*v=strtoull(s,&end,10);return !errno && !*end;
}
static int identity(int process,uint64_t birth,const char *exe,bool traced,char *state)
{
    char data[4096],path[PATH_MAX];int fd=openat(process,"stat",O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    if(fd<0)return -1;
    ssize_t n;do{n=read(fd,data,sizeof(data)-1);}while(n<0 && errno==EINTR);
    int error=n<0?errno:0;if(close(fd) && !error)error=errno;
    if(error){errno=error;return -1;}
    if(n<=0 || n==(ssize_t)sizeof(data)-1){errno=EPROTO;return -1;}
    data[n]=0;char *end=strrchr(data,')'),*context=NULL;
    if(!end || end[1]!=' '){errno=EPROTO;return -1;}
    char *token=strtok_r(end+2," \t\r\n",&context);
    if(!token || strlen(token)!=1 || strchr("ZTXx",token[0]) || (token[0]=='t' && !traced)){
        errno=ESTALE;return -1;
    }
    *state=token[0];
    for(unsigned field=4;field<=22;++field){token=strtok_r(NULL," \t\r\n",&context);if(!token){errno=EPROTO;return -1;}}
    uint64_t value;if(!decimal(token,&value) || value!=birth){errno=ESTALE;return -1;}
    n=readlinkat(process,"exe",path,sizeof(path)-1);
    if(n<0)return -1;
    if(n==(ssize_t)sizeof(path)-1){errno=EOVERFLOW;return -1;}
    path[n]=0;if(strcmp(path,exe)){errno=ESTALE;return -1;}return 0;
}
struct stack_sample {
    uint64_t began,stopped,finished,current_pc,link_pc,pc[STACK_DEPTH];
    unsigned count,depth[STACK_DEPTH],foreign;
    char state;
    const char *unwind;
};
static uint64_t library_current_pc(const struct stack_sample *sample,uint64_t begin,uint64_t end)
{
    return begin<=sample->current_pc && sample->current_pc<end?sample->current_pc:0;
}
static bool process_title(char *command,size_t length,const char *exe,bool gpu)
{
    size_t prefix=strlen(exe);
    if(length<=prefix || memcmp(command,exe,prefix) || (command[prefix] && command[prefix]!=' ') || command[length-1])return false;
    // Chromium's Linux setproctitle merges argv into one space-separated
    // display string. The caller separately binds session, PID birth and role;
    // this only cross-checks its canonical title, never discovers another PID.
    for(size_t i=0;i<length;++i)if(!command[i])command[i]=' ';
    command[length-1]=0;
    char *context,*token=strtok_r(command," \t\r\n",&context);unsigned types=0,matched=0;
    while(token){
        if(!strncmp(token,"--type=",7)){++types;matched+=!strcmp(token,gpu?"--type=gpu-process":"--type=renderer");}
        token=strtok_r(NULL," \t\r\n",&context);
    }
    return types==1 && matched==1;
}
static bool renderer_title(char *command,size_t length,const char *exe)
{ return process_title(command,length,exe,false); }
static bool owned_executable(const char *exe)
{
    const char a[]="/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269/a/assets/browser-runtime/pen_browser";
    const char b[]="/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269/b/assets/browser-runtime/pen_browser";
    return exe && (!strcmp(exe,a) || !strcmp(exe,b));
}
static int capture(pid_t pid,int process,uint64_t birth,const char *exe,uint64_t code_begin,uint64_t code_end,struct stack_sample *out)
{
    struct stack_sample sample={0};int error=0,status=0,signal=0;bool seized=false,stopped=false;
    if(identity(process,birth,exe,false,&sample.state))return -1;
    sample.began=now_ns();if(!sample.began){errno=EIO;return -1;}
    if(STACK_PTRACE(PTRACE_SEIZE,pid,0,0))return -1;
    seized=true;
    if(STACK_PTRACE(PTRACE_INTERRUPT,pid,0,0)){error=errno;goto done;}
    for(;;){
        pid_t result=waitpid(pid,&status,__WALL|WNOHANG);
        if(result==pid){
            if(!WIFSTOPPED(status)){error=ESRCH;goto done;}
            stopped=true;
            if((unsigned)status>>16!=PTRACE_EVENT_STOP || WSTOPSIG(status)!=SIGTRAP){
                signal=WSTOPSIG(status);error=EINTR;goto done;
            }
            break;
        }
        if(result<0){if(errno==EINTR && !interrupted)continue;error=errno;goto done;}
        uint64_t now=now_ns();
        if(interrupted || !now || now<sample.began || now-sample.began>UINT64_C(50000000)){
            error=interrupted?EINTR:ETIMEDOUT;goto done;
        }
        struct timespec delay={.tv_nsec=100000};if(nanosleep(&delay,NULL) && errno!=EINTR){error=errno;goto done;}
    }
    sample.stopped=now_ns();char state;
    if(!sample.stopped || identity(process,birth,exe,true,&state)){error=errno?errno:EIO;goto done;}
    uint64_t pc,sp,fp;
#if defined(__aarch64__)
    uint64_t regs[34];struct iovec io={regs,sizeof(regs)};
    if(STACK_PTRACE(PTRACE_GETREGSET,pid,(void *)(uintptr_t)NT_PRSTATUS,&io) || io.iov_len!=sizeof(regs)){
        error=errno?errno:EPROTO;goto done;
    }
    pc=regs[32];sp=regs[31];fp=regs[29];sample.link_pc=regs[30];
#elif defined(__x86_64__)
    struct user_regs_struct regs;
    if(STACK_PTRACE(PTRACE_GETREGS,pid,0,&regs)){error=errno;goto done;}
    pc=regs.rip;sp=regs.rsp;fp=regs.rbp;
#else
#error Unsupported stack observer architecture
#endif
    if(!pc || !sp){error=EPROTO;goto done;}
    sample.current_pc=pc;
    if(code_begin<=pc && pc<code_end){sample.pc[sample.count]=pc;sample.depth[sample.count++]=0;}
    else ++sample.foreign;
    sample.unwind="depth_limit";
    for(unsigned depth=1;depth<STACK_DEPTH;++depth){
        uint64_t now=now_ns();
        if(!now || now<sample.stopped || now-sample.stopped>UINT64_C(5000000)){error=ETIMEDOUT;goto done;}
        if(!fp){sample.unwind="end";break;}
        if(fp<sp || fp-sp>STACK_WINDOW-16 || fp%sizeof(uint64_t)){
            sample.unwind="invalid_frame_pointer";break;
        }
        uint64_t frame[2];struct iovec local={frame,sizeof(frame)},remote={(void *)(uintptr_t)fp,sizeof(frame)};
        ssize_t size=STACK_READ(pid,&local,1,&remote,1,0);
        if(size!=(ssize_t)sizeof(frame)){sample.unwind="unavailable_frame_memory";break;}
        if(!frame[1]){sample.unwind="end";break;}
        if(code_begin<=frame[1] && frame[1]<code_end){sample.pc[sample.count]=frame[1];sample.depth[sample.count++]=depth;}
        else ++sample.foreign;
        if(frame[0] && frame[0]<=fp){sample.unwind="nonincreasing_frame_pointer";break;}
        fp=frame[0];
    }
done:
    // Never leave an interrupted sample's thread traced/stopped. If the initial
    // wait failed, finish only the interrupt we requested before detaching.
    if(seized && !stopped && error!=ESRCH){
        uint64_t until=now_ns()+UINT64_C(50000000);
        for(unsigned retry=0;retry<500 && now_ns()<until;++retry){
            pid_t result=waitpid(pid,&status,__WALL|WNOHANG);
            if(result==pid){
                if(WIFSTOPPED(status)){
                    stopped=true;
                    signal=((unsigned)status>>16)==PTRACE_EVENT_STOP && WSTOPSIG(status)==SIGTRAP?0:WSTOPSIG(status);
                }
                break;
            }
            if(result<0 && errno!=EINTR)break;
            struct timespec delay={.tv_nsec=100000};nanosleep(&delay,NULL);
        }
    }
    if(seized && stopped && STACK_PTRACE(PTRACE_DETACH,pid,0,(void *)(uintptr_t)signal) && !error)error=errno;
    if(seized && !stopped && error!=ESRCH){
        // Exiting the tracer automatically detaches; CLI must fail, not sample
        // another target or claim complete cleanup in this exceptional case.
        error=ETIMEDOUT;
    }
    sample.finished=now_ns();
    if(!error && (!sample.finished || sample.finished<sample.stopped || sample.stopped<sample.began))error=EIO;
    if(error){errno=error;return -1;}
    *out=sample;return 0;
}
#ifndef PROC_STACK_NO_MAIN
int main(int argc,char **argv)
{
    uint64_t pid,birth,count,period,code_begin,code_end,library_begin=0,library_end=0;
    bool gpu=argc>1 && !strcmp(argv[argc-1],"--gpu-process");
    if(gpu)--argc;
    bool link=argc>1 && !strcmp(argv[argc-1],"--link-register");
    if(link)--argc;
    if(link && !gpu)return 2;
    if((argc!=8 && argc!=10) || !decimal(argv[1],&pid) || pid<=1 || pid>INT_MAX || !decimal(argv[2],&birth) || !birth ||
        !owned_executable(argv[3]) || !decimal(argv[4],&count) || count<1 || count>400 ||
        !decimal(argv[5],&period) || period<20 || period>100 || count*period>20000 ||
        !decimal(argv[6],&code_begin) || !decimal(argv[7],&code_end) || code_begin<4096 ||
        code_end<=code_begin || code_end-code_begin>UINT64_C(536870912))return 2;
    if(argc==10 && (!decimal(argv[8],&library_begin) || !decimal(argv[9],&library_end) || library_begin<4096 ||
        library_end<=library_begin || library_end-library_begin>UINT64_C(67108864) ||
        (library_begin<code_end && code_begin<library_end)))return 2;
    struct sigaction action={.sa_handler=interrupt_handler};sigemptyset(&action.sa_mask);
    if(sigaction(SIGINT,&action,NULL) || sigaction(SIGTERM,&action,NULL))return 1;
    char path[64];snprintf(path,sizeof(path),"/proc/%u",(unsigned)pid);
    int process=open(path,O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);if(process<0)return 1;
    char command[32768];int fd=openat(process,"cmdline",O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    if(fd<0){close(process);return 1;}
    ssize_t length=read(fd,command,sizeof(command));int close_status=close(fd);
    if(length<=0 || length==(ssize_t)sizeof(command) || close_status){close(process);return 1;}
    if(!(gpu?process_title(command,(size_t)length,argv[3],true):renderer_title(command,(size_t)length,argv[3]))){close(process);return 1;}
    struct stack_sample *samples=calloc((size_t)count,sizeof(*samples));if(!samples){close(process);return 1;}
    uint64_t began=now_ns();int error=began?0:EIO;
    for(unsigned i=0;i<count && !error;++i){
        if(interrupted){error=EINTR;break;}
        if(capture((pid_t)pid,process,birth,argv[3],code_begin,code_end,&samples[i])){error=errno;break;}
        if(i+1<count){
            // Bounded deterministic jitter avoids always probing the same
            // nominal refresh phase. This is not an unbiased CPU-time profiler.
            int jitter=(int)((i*17u+11u)%21u)-10;
            uint64_t target=began+((uint64_t)(i+1)*period+(int64_t)jitter)*1000000u;
            struct timespec deadline={.tv_sec=(time_t)(target/1000000000u),.tv_nsec=(long)(target%1000000000u)};
            int status=clock_nanosleep(CLOCK_MONOTONIC,TIMER_ABSTIME,&deadline,NULL);
            if(status)error=status;
        }
    }
    if(close(process) && !error)error=errno;
    if(error){fprintf(stderr,"owned stack sampling failed: %s\n",strerror(error));free(samples);return 1;}
    printf("{\"version\":%u,\"complete\":true,\"pid\":%u,\"birth\":\"%" PRIu64 "\",\"period_ms\":%u,\"code_begin\":\"%" PRIu64 "\",\"code_end\":\"%" PRIu64 "\"",(gpu?3u:1u)+(argc==10?1u:0u)+(link?2u:0u),(unsigned)pid,birth,(unsigned)period,code_begin,code_end);
    if(gpu)printf(",\"process_type\":\"gpu-process\"");
    if(argc==10)printf(",\"library_begin\":\"%" PRIu64 "\",\"library_end\":\"%" PRIu64 "\"",library_begin,library_end);
    printf(",\"samples\":[");
    for(unsigned i=0;i<count;++i){
        const struct stack_sample *s=&samples[i];
        printf("%s{\"began_ns\":%" PRIu64 ",\"stopped_ns\":%" PRIu64 ",\"finished_ns\":%" PRIu64 ",\"pre_state\":\"%c\",\"unwind\":\"%s\",\"foreign\":%u,\"pcs\":[",i?",":"",s->began,s->stopped,s->finished,s->state,s->unwind,s->foreign);
        for(unsigned j=0;j<s->count;++j)printf("%s{\"pc\":\"%016" PRIx64 "\",\"depth\":%u}",j?",":"",s->pc[j],s->depth[j]);
        printf("]");
        if(link){
            if(code_begin+4<=s->link_pc && s->link_pc<code_end && !(s->link_pc%4))
                printf(",\"code_link_pc\":\"%016" PRIx64 "\"",s->link_pc);
            else printf(",\"code_link_pc\":null");
        }
        if(argc==10){
            uint64_t pc=library_current_pc(s,library_begin,library_end);
            if(pc)printf(",\"library_current_pc\":\"%016" PRIx64 "\"",pc);
            else printf(",\"library_current_pc\":null");
        }
        printf("}");
    }
    printf("]}\n");free(samples);return 0;
}
#endif
