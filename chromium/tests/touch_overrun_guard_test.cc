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
#define main overrun_main
#include "../../tools/diagnostics/pen_touch_overrun.cc"
#undef main
#include <cassert>
#include <sys/prctl.h>

static void delay(unsigned ms)
{ struct timespec time={ms/1000,static_cast<long>(ms%1000)*1000000};while(nanosleep(&time,&time) && errno==EINTR){} }
static bool wait_state(pid_t pid,bool value)
{
    for(unsigned i=0;i<100;++i){if(stopped(pid)==value)return true;delay(2);}
    return false;
}
int main()
{
    char name[]="overrun",*args[]={name,nullptr};assert(overrun_main(1,args)==2);
    assert(!owned_process(getpid(),1,"/bin/false","aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"));
    char path[]="/tmp/touch-overrun-private-XXXXXX";int authority=mkstemp(path);assert(authority>=0);
    assert(write(authority,"1",1)==1 && private_value(path,"1"));
    assert(!private_value(path,"bad") && !fchmod(authority,0644) && !private_value(path,"1"));
    assert(!fchmod(authority,0600));std::string link=std::string(path)+".link";
    assert(!symlink(path,link.c_str()) && !private_value(link.c_str(),"1"));
    assert(!unlink(link.c_str()) && !unlink(path));close(authority);
    int nullfd=open("/dev/null",O_RDONLY|O_CLOEXEC);assert(nullfd>=0);
    struct input_absinfo axis;int x,slot;assert(!idle_touch(nullfd,axis,x,slot));close(nullfd);
    int old=0;assert(!prctl(PR_GET_CHILD_SUBREAPER,&old));assert(!prctl(PR_SET_CHILD_SUBREAPER,1));
    pid_t parent=getpid(),target=fork();assert(target>=0);
    if(!target){if(prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=parent)_exit(2);for(;;)pause();}
    int process=syscall(SYS_pidfd_open,target,0);assert(process>=0);
    {
        ResumeGuard guard(process);assert(guard.Arm() && guard.Stop());assert(wait_state(target,true));
        assert(guard.Finish() && wait_state(target,false));
    }
    {
        ResumeGuard guard(process);assert(guard.Arm());delay(190);
        assert(guard.Stop());delay(40);assert(!stopped(target));
        assert(!guard.Finish()); // Late STOP after watchdog expiry still resumes.
    }
    int ready[2];assert(!pipe2(ready,O_CLOEXEC));pid_t controller=fork();assert(controller>=0);
    if(!controller) {
        close(ready[0]);ResumeGuard guard(process);
        if(!guard.Arm() || !guard.Stop() || !wait_state(target,true))_exit(2);
        char value='1';if(write(ready[1],&value,1)!=1)_exit(2);
        for(;;)pause();
    }
    close(ready[1]);struct pollfd p={.fd=ready[0],.events=POLLIN,.revents=0};assert(poll(&p,1,1000)>0);
    char value=0;assert(read(ready[0],&value,1)==1 && value=='1');close(ready[0]);
    assert(!kill(controller,SIGKILL));int status;assert(waitpid(controller,&status,0)==controller && WIFSIGNALED(status));
    assert(wait_state(target,false));
    assert(!syscall(SYS_pidfd_send_signal,process,SIGTERM,nullptr,0));
    assert(waitpid(target,&status,0)==target);close(process);
    // The orphaned guardian belongs to this test subreaper, not host init.
    pid_t guardian=waitpid(-1,&status,0);assert(guardian>0 && WIFEXITED(status));
    assert(waitpid(-1,&status,WNOHANG)<0 && errno==ECHILD);
    assert(!prctl(PR_SET_CHILD_SUBREAPER,old));
    puts("Owned pidfd watchdog: normal, late STOP and controller SIGKILL all resume; no child remains");
}
