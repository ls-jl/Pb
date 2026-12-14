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
#include <stdarg.h>
#include <time.h>
#include <sys/ioctl.h>
static int copy_test_ioctl(int,unsigned long,...);
static int copy_test_clock(clockid_t,struct timespec *);
#define ioctl copy_test_ioctl
#define clock_gettime copy_test_clock
#define PEN_VIS_COPY_ABI "fixtures/rga-copy-abi.h"
#define main probe_main
#include "pen-visibility-copy-probe.c"
#undef main
#undef ioctl
#undef clock_gettime
static unsigned starts,ends,clocks,fail_clock;
static bool fail_start,fail_end,backwards;
static int copy_test_ioctl(int fd,unsigned long request,...)
{
    assert(fd==111 && request==DMA_BUF_IOCTL_SYNC);
    va_list args;va_start(args,request);struct dma_buf_sync *sync=va_arg(args,struct dma_buf_sync *);va_end(args);
    if(sync->flags==(DMA_BUF_SYNC_START|DMA_BUF_SYNC_READ)){++starts;if(!fail_start)return 0;}
    else {assert(sync->flags==(DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ));++ends;if(!fail_end)return 0;}
    errno=EIO;return -1;
}
static int copy_test_clock(clockid_t id,struct timespec *time)
{
    assert(id==CLOCK_MONOTONIC);++clocks;
    *time=(struct timespec){10,(backwards && clocks==2?0:(long)clocks)*10000};
    if(clocks==fail_clock){errno=EIO;return -1;}return 0;
}
static void reset(void){starts=ends=clocks=fail_clock=0;fail_start=fail_end=backwards=false;}
static void scan_cases(void)
{
    const long page=sysconf(_SC_PAGESIZE);assert(page>=4096);
    uint8_t *area=mmap(NULL,(size_t)page*2,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    assert(area!=MAP_FAILED && !mprotect(area+page,(size_t)page,PROT_NONE));
    for(uint32_t width=1;width<=257;++width){
        uint32_t *row=(void *)(area+page-width*4);uint32_t expected=0;
        for(uint32_t x=0;x<width;++x){row[x]=pattern(x,width,true);expected|=row[x];}
        assert(scan_full((uint8_t*)row,width*4,width,1)==expected);
        row[width-1]|=0x01000000u;
        assert(scan_full((uint8_t*)row,width*4,width,1)==(expected|0x01000000u));
    }
    assert(!munmap(area,(size_t)page*2));
    uint32_t pixels[4*3];memset(pixels,0xff,sizeof(pixels));
    for(unsigned y=0;y<3;++y)for(unsigned x=0;x<3;++x)pixels[y*4+x]=pattern(x,y,true);
    uint32_t combined=scan_full((uint8_t*)pixels,16,3,3);assert(!(combined&0xff000000u));
    pixels[10]|=0x80000000u;assert(scan_full((uint8_t*)pixels,16,3,3)==(combined|0x80000000u));
    uint32_t copied[9];struct scan_result result;
    reset();assert(scan_read(111,(uint8_t*)pixels,16,3,3,&result,(uint8_t*)copied,NULL));
    assert(starts==1 && ends==1 && clocks==5 && result.scan_ns==10000 && result.sync_ns==20000);
    for(unsigned y=0;y<3;++y)for(unsigned x=0;x<3;++x)assert(copied[y*3+x]==pixels[y*4+x]);
    reset();assert(scan_read(111,(uint8_t*)pixels,16,3,3,&result,NULL,(uint8_t*)copied) && result.equal);
    copied[8]^=0x01000000u;
    reset();assert(scan_read(111,(uint8_t*)pixels,16,3,3,&result,NULL,(uint8_t*)copied) && !result.equal);
    assert(starts==1 && ends==1);
    for(unsigned fault=0;fault<8;++fault){
        reset();if(fault==0)fail_start=true;else if(fault==1)fail_end=true;
        else if(fault<7)fail_clock=fault-1;else backwards=true;
        assert(!scan_read(111,(uint8_t*)pixels,16,3,3,&result,NULL,NULL));
        assert(starts==(fault!=2) && ends==(fault!=0 && fault!=2));
    }
}
int main(void)
{
    struct heap_buffer b={.fd=-1};int value;
    assert(!geometry(0,100,&b) && !geometry(16,15,&b) && !geometry(UINT32_MAX,16,&b));
    assert(!geometry(4096,1025,&b) && geometry(4096,1024,&b) && b.bytes==16777216);
    assert(geometry(19,16,&b) && b.pitch==128 && b.bytes==4096);
    for(const char **p=(const char *[]) {"","-1","+1","1x"," 1","2147483648",NULL};*p;++p)
        assert(!decimal(*p,&value,1,INT32_MAX));
    assert(decimal("16",&value,1,16) && value==16 && !decimal("17",&value,1,16));
    scan_cases();
    puts("Actual copy-probe scan/sync/parser tests passed; opaque RGA boundary is not hardware/ABI acceptance");
    return 0;
}
