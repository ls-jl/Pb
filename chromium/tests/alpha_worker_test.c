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
/*
 * Actual worker process/mapping/protocol, only the DMA ioctl is mocked for
 * host memfd tests. The delivered ARM64 worker has none of these hooks.
 */
#define _GNU_SOURCE
#include <stdarg.h>
#include <time.h>
int alpha_test_clock(clockid_t,struct timespec *);
#define ioctl alpha_test_ioctl
#define clock_gettime alpha_test_clock
#include "../platform/pen-alpha-worker.c"
#undef ioctl
#undef clock_gettime
int alpha_test_clock(clockid_t id,struct timespec *stamp)
{
    static unsigned mono,cpu;
    unsigned nth=id==CLOCK_MONOTONIC?++mono:++cpu;
    const char *fault=getenv(id==CLOCK_MONOTONIC?"ALPHA_TEST_MONO_FAIL":"ALPHA_TEST_CPU_FAIL");
    if(fault && nth==strtoul(fault,NULL,10)){errno=EIO;return -1;}
    int result=clock_gettime(id,stamp);
    if(!result && id==CLOCK_THREAD_CPUTIME_ID && nth==2){
        if(getenv("ALPHA_TEST_CPU_BACKWARDS"))*stamp=(struct timespec){0};
        if(getenv("ALPHA_TEST_CPU_EXCESS"))stamp->tv_sec+=10;
    }
    return result;
}
int alpha_test_ioctl(int fd,unsigned long request,...)
{
#ifdef ALPHA_CLIENT_FIXTURE
    if(getenv("ALPHA_CLIENT_SECRET") || getenv("LD_PRELOAD") || fcntl(70,F_GETFD)!=-1 || errno!=EBADF)abort();
#endif
    (void)fd;
    va_list args;va_start(args,request);struct dma_buf_sync *sync=va_arg(args,void *);va_end(args);
    if(request!=DMA_BUF_IOCTL_SYNC || !(sync->flags&DMA_BUF_SYNC_READ) ||
        (sync->flags&DMA_BUF_SYNC_WRITE))abort();
    bool ending=(sync->flags&DMA_BUF_SYNC_END)!=0;
    const char *path=getenv("ALPHA_TEST_SYNC_LOG");
    if(path){
        int out=open(path,O_WRONLY|O_APPEND|O_CREAT|O_CLOEXEC,0600);char mark=ending?'E':'S';
        if(out<0 || write(out,&mark,1)!=1)abort();
        close(out);
    }
    const char *failure=getenv("ALPHA_TEST_FAIL");
    if(failure && ((!ending && !strcmp(failure,"start")) || (ending && !strcmp(failure,"end")))){errno=EIO;return -1;}
    if(!ending && getenv("ALPHA_TEST_DELAY")){
        struct timespec delay={0,80000000};while(nanosleep(&delay,&delay) && errno==EINTR){}
    }
    return 0;
}
