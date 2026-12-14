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
#include <signal.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <string.h>

static int fault, link_reads, exe_reads, clock_fault, clock_reads;
static unsigned first_count;
static ssize_t controlled_readlink(int directory, const char *name, char *buffer, size_t size)
{
    if (!strcmp(name, "exe")) {
        ++exe_reads;
        if (fault == 5 && exe_reads == 2) {
            const char changed[] = "/changed/executable";
            assert(size >= sizeof(changed));
            memcpy(buffer, changed, sizeof(changed)-1);
            return sizeof(changed)-1;
        }
    } else {
        ++link_reads;
        if ((fault == 1 && link_reads == 1) || fault == 2) { errno=ENOENT; return -1; }
        if (fault == 3) { errno=EACCES; return -1; }
        if (fault == 4) return (ssize_t)size;
        if (fault == 6 && link_reads == (int)first_count+1) {
            const char changed[] = "/changed/mapping";
            assert(size >= sizeof(changed));
            memcpy(buffer,changed,sizeof(changed)-1);
            return sizeof(changed)-1;
        }
        if (fault == 7) { errno=EIO; return -1; }
    }
    return readlinkat(directory,name,buffer,size);
}
static int controlled_clock(clockid_t id, struct timespec *now)
{
    ++clock_reads;
    if (clock_fault == 1) { errno=EIO;return -1; }
    int result=clock_gettime(id,now);
    if (!result && clock_fault == 2 && clock_reads > 1) ++now->tv_sec;
    return result;
}
#define MAP_READLINKAT controlled_readlink
#define MAP_CLOCK controlled_clock
#define PROC_MAP_NO_MAIN
#include "../../tools/diagnostics/pen_proc_map_snapshot.c"

static uint64_t child_birth(pid_t child)
{
    char path[64],data[4096];snprintf(path,sizeof(path),"/proc/%d/stat",child);
    FILE *file=fopen(path,"r");assert(file && fgets(data,sizeof(data),file));assert(!fclose(file));
    char *context,*next=strtok_r(strrchr(data,')')+2," \n",&context);
    for (unsigned i=4;i<=22;++i) next=strtok_r(NULL," \n",&context);
    uint64_t birth;assert(next && decimal(next,&birth) && birth);return birth;
}
static unsigned own_fds(void)
{
    DIR *d=opendir("/proc/self/fd");assert(d);unsigned count=0;struct dirent *e;
    while ((e=readdir(d))) count+=e->d_name[0]!='.';
    assert(!closedir(d));return count;
}
int main(void)
{
    uint64_t a,b;
    assert(range("abcd-ffff",&a,&b) && a==0xabcd && b==0xffff);
    const char *bad[]={"0-0","1-0","-1","1-","1-2-3","G-ff","1-10000000000000000"};
    for (unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);++i) assert(!range(bad[i],&a,&b));
    assert(!decimal("1;exit",&a) && !decimal("18446744073709551616",&a));
    int ready[2],control[2];assert(!pipe(ready) && !pipe(control));
    pid_t parent=getpid(),child=fork();assert(child>=0);
    if (!child) {
        assert(!prctl(PR_SET_PDEATHSIG,SIGKILL) && getppid()==parent);
        assert(!prctl(PR_SET_NAME,"map ) unit"));close(ready[0]);close(control[1]);
        assert(write(ready[1],"r",1)==1);char byte;assert(read(control[0],&byte,1)==1);_exit(0);
    }
    close(ready[1]);close(control[0]);char byte,exe[PATH_MAX];assert(read(ready[0],&byte,1)==1);
    ssize_t n=readlink("/proc/self/exe",exe,sizeof(exe)-1);assert(n>0 && n<(ssize_t)sizeof(exe)-1);exe[n]=0;
    uint64_t birth=child_birth(child),duration;unsigned retries=0,baseline=own_fds();
    struct census *result=calloc(1,sizeof(*result));assert(result);
    assert(!snapshot((unsigned)child,birth,exe,result,&retries,&duration));
    first_count=result->count;assert(first_count && !retries && duration<BUDGET_NS);clear(result);
    for (unsigned i=0;i<32;++i) {
        assert(!snapshot((unsigned)child,birth,exe,result,&retries,&duration));
        assert(result->count==first_count && own_fds()==baseline);clear(result);
    }
    for (int mode=1;mode<=7;++mode) {
        fault=mode;link_reads=exe_reads=0;
        int status=snapshot((unsigned)child,birth,exe,result,&retries,&duration);
        if (mode==1 || mode==6) { assert(!status && retries==1);clear(result); }
        else {
            assert(status==-1 && !result->count && !result->bytes);
            assert(errno==(mode==2?ENOENT:mode==3?EACCES:mode==4?EOVERFLOW:mode==5?ESTALE:EIO));
            if (mode==2) assert(link_reads==3);
            if (mode==3 || mode==4 || mode==7) assert(link_reads==1);
        }
        assert(own_fds()==baseline);
    }
    fault=0;
    for (int mode=1;mode<=2;++mode) {
        clock_fault=mode;clock_reads=0;
        assert(snapshot((unsigned)child,birth,exe,result,&retries,&duration)==-1);
        assert(errno==(mode==1?EIO:ETIMEDOUT) && !result->count && own_fds()==baseline);
    }
    clock_fault=0;
    assert(snapshot((unsigned)child,birth+1,exe,result,&retries,&duration)==-1 && errno==ESTALE);
    assert(snapshot((unsigned)child,birth,"/wrong/exe",result,&retries,&duration)==-1 && errno==ESTALE);
    assert(!kill(child,SIGSTOP));int status;
    assert(waitpid(child,&status,WUNTRACED)==child && WIFSTOPPED(status));
    assert(snapshot((unsigned)child,birth,exe,result,&retries,&duration)==-1 && errno==ESTALE);
    assert(!kill(child,SIGCONT) && write(control[1],"x",1)==1);
    assert(waitpid(child,&status,0)==child && WIFEXITED(status) && !WEXITSTATUS(status));
    assert(snapshot((unsigned)child,birth,exe,result,&retries,&duration)==-1);
    clear(result);free(result);close(ready[0]);close(control[1]);
    puts("Native map-files: actual identity, consistent censuses, churn/error deadlines and cleanup passed");
    return 0;
}
