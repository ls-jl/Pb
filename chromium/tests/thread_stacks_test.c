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
#include <assert.h>
#include <errno.h>
#include <stdarg.h>
#include <stdint.h>
#include <sys/ptrace.h>
#include <sys/prctl.h>
#include <sys/uio.h>
#include <signal.h>
#include <string.h>
#include <unistd.h>
#if defined(__x86_64__)
#include <sys/user.h>
#endif

static int register_error,unreadable,unreadable_reads,notify=-1;
static long observed_ptrace(enum __ptrace_request request,pid_t pid,void *address,void *data)
{
    if(request==PTRACE_GETREGS || request==PTRACE_GETREGSET){
        if(notify>=0){assert(write(notify,"r",1)==1);for(;;)pause();}
        if(register_error){errno=EIO;return -1;}
    }
    long result=ptrace(request,pid,address,data);
    // A syscall may have no usable frame pointer. Normalize only this copied
    // register sample so the memory-fault case actually reaches STACK_READ.
    if(!result && unreadable){
#if defined(__x86_64__)
        if(request==PTRACE_GETREGS){
            struct user_regs_struct *regs=data;
            regs->rbp=(regs->rsp+7)&~UINT64_C(7);
        }
#elif defined(__aarch64__)
        if(request==PTRACE_GETREGSET){
            struct iovec *io=data;uint64_t *regs=io->iov_base;
            assert(io->iov_len==34*sizeof(*regs));regs[29]=regs[31];
        }
#endif
    }
    return result;
}
static ssize_t observed_read(pid_t pid,const struct iovec *local,unsigned long n,const struct iovec *remote,unsigned long m,unsigned long flags)
{
    if(unreadable){++unreadable_reads;errno=EFAULT;return -1;}
    return process_vm_readv(pid,local,n,remote,m,flags);
}
#define STACK_PTRACE observed_ptrace
#define STACK_READ observed_read
#define PROC_STACK_NO_MAIN
#include "../../tools/diagnostics/pen_thread_stacks.c"

static uint64_t birth_of(pid_t pid,char *state)
{
    char path[64],raw[4096];snprintf(path,sizeof(path),"/proc/%d/stat",pid);
    FILE *f=fopen(path,"r");assert(f && fgets(raw,sizeof(raw),f));assert(!fclose(f));
    char *context,*field=strtok_r(strrchr(raw,')')+2," \n",&context);assert(field);*state=field[0];
    for(unsigned i=4;i<=22;++i)field=strtok_r(NULL," \n",&context);
    uint64_t birth;assert(field && decimal(field,&birth));return birth;
}
static void running(pid_t pid)
{
    char state;birth_of(pid,&state);assert(state!='T' && state!='t' && state!='Z');
}
__attribute__((noinline)) static unsigned busy(unsigned depth)
{
    volatile unsigned value=depth;
    if(depth)value+=busy(depth-1);
    return value;
}
extern char _start,_etext;
int main(void)
{
    struct stack_sample boundary={.current_pc=4096};
    assert(library_current_pc(&boundary,4096,8192)==4096);
    assert(!library_current_pc(&boundary,4097,8192));
    boundary.current_pc=8192;assert(!library_current_pc(&boundary,4096,8192));
    char merged[]="/owned/pen_browser --type=renderer --safe=1";
    char separated[]="/owned/pen_browser\0--type=renderer\0--safe=1";
    char duplicate[]="/owned/pen_browser --type=renderer --type=gpu-process";
    char misleading[]="/owned/pen_browser --url=https://x/--type=renderer";
    assert(renderer_title(merged,sizeof(merged),"/owned/pen_browser"));
    assert(renderer_title(separated,sizeof(separated),"/owned/pen_browser"));
    assert(!renderer_title(duplicate,sizeof(duplicate),"/owned/pen_browser"));
    assert(!renderer_title(misleading,sizeof(misleading),"/owned/pen_browser"));
    char gpu[]="/owned/pen_browser\0--type=gpu-process\0--safe=1";
    char wrong_role[]="/owned/pen_browser --type=renderer";
    char duplicate_gpu[]="/owned/pen_browser --type=gpu-process --type=gpu-process";
    assert(process_title(gpu,sizeof(gpu),"/owned/pen_browser",true));
    assert(!process_title(wrong_role,sizeof(wrong_role),"/owned/pen_browser",true));
    assert(!process_title(duplicate_gpu,sizeof(duplicate_gpu),"/owned/pen_browser",true));
    assert(owned_executable("/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269/a/assets/browser-runtime/pen_browser"));
    assert(owned_executable("/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269/b/assets/browser-runtime/pen_browser"));
    assert(!owned_executable("/userdisk/secondary/miniapp/data/mini_app/pkg/8001779591038449/a/assets/browser-runtime/pen_browser"));
    assert(!owned_executable("/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269/a/assets/browser-runtime/../pen_browser"));
    interrupt_handler(0);assert(interrupted);interrupted=0;
    int ready[2],control[2];assert(!pipe(ready) && !pipe(control));pid_t parent=getpid(),child=fork();assert(child>=0);
    if(!child){
        assert(!prctl(PR_SET_PDEATHSIG,SIGKILL) && getppid()==parent);
        assert(!prctl(PR_SET_PTRACER,PR_SET_PTRACER_ANY));
        close(ready[0]);close(control[1]);assert(!fcntl(control[0],F_SETFL,O_NONBLOCK));
        assert(write(ready[1],"r",1)==1);char byte;
        for(;;){if(read(control[0],&byte,1)==1)break;assert(errno==EAGAIN);for(unsigned i=0;i<64;++i)busy(16);}
        _exit(0);
    }
    close(ready[1]);close(control[0]);char byte,exe[PATH_MAX],path[64],state;
    assert(read(ready[0],&byte,1)==1);ssize_t n=readlink("/proc/self/exe",exe,sizeof(exe)-1);assert(n>0);exe[n]=0;
    uint64_t birth=birth_of(child,&state);snprintf(path,sizeof(path),"/proc/%d",child);
    int process=open(path,O_RDONLY|O_DIRECTORY|O_CLOEXEC);assert(process>=0);
    struct stack_sample sample={0};
    unsigned resolved=0;
    for(unsigned i=0;i<32;++i){
        assert(!capture(child,process,birth,exe,(uintptr_t)&_start,(uintptr_t)&_etext,&sample));
        assert(sample.count<=STACK_DEPTH && sample.count+sample.foreign);
        assert(sample.current_pc && library_current_pc(&sample,1,UINT64_MAX)==sample.current_pc);
        resolved+=sample.count>0;
        for(unsigned j=1;j<sample.count;++j)assert(sample.depth[j]>sample.depth[j-1]);
        assert(sample.finished>=sample.stopped && sample.stopped>=sample.began);running(child);
    }
    assert(resolved);
    assert(capture(child,process,birth+1,exe,1,UINT64_MAX,&sample)==-1 && errno==ESTALE);running(child);
    assert(capture(child,process,birth,"/wrong/exe",1,UINT64_MAX,&sample)==-1 && errno==ESTALE);running(child);
    register_error=1;
    assert(capture(child,process,birth,exe,1,UINT64_MAX,&sample)==-1 && errno==EIO);running(child);register_error=0;
    unreadable=1;unreadable_reads=0;
    assert(!capture(child,process,birth,exe,1,UINT64_MAX,&sample));
    assert(!strcmp(sample.unwind,"unavailable_frame_memory") && unreadable_reads==1);running(child);unreadable=0;
    assert(!kill(child,SIGSTOP));int status;
    assert(waitpid(child,&status,WUNTRACED)==child && WIFSTOPPED(status));
    assert(capture(child,process,birth,exe,1,UINT64_MAX,&sample)==-1 && errno==ESTALE);
    assert(!kill(child,SIGCONT));
    int observed[2];assert(!pipe(observed));pid_t tracer=fork();assert(tracer>=0);
    if(!tracer){
        assert(!prctl(PR_SET_PDEATHSIG,SIGKILL));close(observed[0]);notify=observed[1];
        capture(child,process,birth,exe,1,UINT64_MAX,&sample);_exit(2);
    }
    close(observed[1]);assert(read(observed[0],&byte,1)==1);
    assert(!kill(tracer,SIGKILL));assert(waitpid(tracer,&status,0)==tracer && WIFSIGNALED(status));
    for(unsigned i=0;i<100;++i){birth_of(child,&state);if(state!='t')break;usleep(1000);}
    running(child);close(observed[0]);
    assert(write(control[1],"x",1)==1);assert(waitpid(child,&status,0)==child && WIFEXITED(status));
    assert(capture(child,process,birth,exe,1,UINT64_MAX,&sample)==-1);
    close(process);close(ready[0]);close(control[1]);
    puts("Actual thread sampler: canonical merged/argv title, identity, frame walks, failures, original stop and tracer death passed");return 0;
}
