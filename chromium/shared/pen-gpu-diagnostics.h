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
 * Private startup evidence. Never used for GPU admission or module ownership.
 */
#ifndef PEN_GPU_DIAGNOSTICS_H
#define PEN_GPU_DIAGNOSTICS_H
#include "pen-launch-input.h"
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#define PEN_GPU_EVENTS 24
#define PEN_GPU_DIAGNOSTICS_VERSION 2
enum pen_gpu_actor { PEN_GPU_SUPERVISOR, PEN_GPU_OWNER, PEN_GPU_PROBE, PEN_GPU_ACTORS };
enum pen_gpu_mode { PEN_GPU_MODE_UNKNOWN, PEN_GPU_MODE_OFF, PEN_GPU_MODE_AUTO, PEN_GPU_MODE_REQUIRED };
enum pen_gpu_result { PEN_GPU_PENDING, PEN_GPU_ACTIVE, PEN_GPU_OFF, PEN_GPU_UNAVAILABLE, PEN_GPU_FALLBACK };
enum pen_gpu_route { PEN_GPU_ROUTE_UNKNOWN, PEN_GPU_BORROWED, PEN_GPU_OWNED };
enum pen_gpu_stage {
    PEN_GPU_CONFIG, PEN_GPU_PAGE_LAYOUT, PEN_GPU_SELECT_ROUTE, PEN_GPU_OWNER_ADMIT,
    PEN_GPU_BOOT_OPEN, PEN_GPU_BOOT_STAT, PEN_GPU_BOOT_TYPE, PEN_GPU_BOOT_READ, PEN_GPU_BOOT_HASH,
    PEN_GPU_HEAP, PEN_GPU_LOAD, PEN_GPU_PROBE_START, PEN_GPU_PROBE_RESULT,
    PEN_GPU_DRM_OPEN, PEN_GPU_GBM_DEVICE, PEN_GPU_EGL_INIT, PEN_GPU_EGL_CONFIG, PEN_GPU_EGL_CONTEXT,
    PEN_GPU_GLES, PEN_GPU_GBM_ALLOC, PEN_GPU_LAYOUT, PEN_GPU_EXPORT, PEN_GPU_MAP, PEN_GPU_PRIME,
    PEN_GPU_FB, PEN_GPU_PROBE_CLEANUP, PEN_GPU_OWNER_CLEANUP,
    PEN_GPU_WESTON, PEN_GPU_FIRST_FRAME, PEN_GPU_RETRY_CPU, PEN_GPU_GENERATION_END, PEN_GPU_PROFILE,
    PEN_GPU_KERNEL_FEATURES, PEN_GPU_PACKAGED_USERLAND, PEN_GPU_FIRMWARE_USERLAND, PEN_GPU_RETRY_FIRMWARE,
    PEN_GPU_STAGES
};
enum pen_gpu_status { PEN_GPU_OK=1, PEN_GPU_FAILED, PEN_GPU_TIMEOUT, PEN_GPU_RETAINED, PEN_GPU_CANCELLED };
enum pen_gpu_code_type { PEN_GPU_NO_CODE, PEN_GPU_ERRNO, PEN_GPU_EGL, PEN_GPU_EXIT };
struct pen_gpu_event {
    uint32_t stage, status, code_type, code, ms;
};
struct pen_gpu_record {
    uint32_t version, generation, actor, count;
    uint32_t requested, result, route, connector;
    char session[32];
    uint32_t boot_slot;
    uint64_t boot_device;
    char boot_sha256[64];
    struct pen_gpu_event events[PEN_GPU_EVENTS];
};
struct pen_gpu_trace {
    struct pen_gpu_record record;
    const char *work;
    struct pen_launch_input *meter;
    uint64_t since;
};
static inline uint64_t pen_gpu_now(void)
{
    struct timespec t;
    return clock_gettime(CLOCK_MONOTONIC,&t)?0:(uint64_t)t.tv_sec*1000000000ULL+t.tv_nsec;
}
static inline void pen_gpu_filename(char *name, size_t size, unsigned actor, unsigned generation)
{
    snprintf(name,size,"gpu-startup-v2-%u-%u",actor,generation==1?1u:2u);
}
static inline bool pen_gpu_id(const char *s)
{
    return s && strlen(s)==32 && strspn(s,"0123456789abcdef")==32;
}
static inline void pen_gpu_trace_open(struct pen_gpu_trace *t,const char *work,const char *session,
    unsigned generation,unsigned actor)
{
    char meter[4096];
    if(!work || *work!='/' || !pen_gpu_id(session) || !generation || actor>=PEN_GPU_ACTORS)return;
    int size=snprintf(meter,sizeof(meter),"%s/launch-input.v1",work);
    if(size<0 || (size_t)size>=sizeof(meter))return;
    t->meter=pen_launch_map(meter);
    if(!t->meter)return;
    t->record.version=PEN_GPU_DIAGNOSTICS_VERSION;t->record.generation=generation;t->record.actor=actor;
    memcpy(t->record.session,session,32);
    t->work=work;t->since=pen_gpu_now();
}
static inline void pen_gpu_trace_close(struct pen_gpu_trace *t)
{
    if(t->meter)munmap(t->meter,sizeof(*t->meter));
    t->meter=NULL;
}
static inline void pen_gpu_trace_event(struct pen_gpu_trace *t,unsigned stage,unsigned status,unsigned type,int code)
{
    if(!t->meter)return;
    const int saved_errno=errno;
    uint64_t now=pen_gpu_now();
    if(!pen_launch_active(t->meter,now) || !t->since || now<t->since || now-t->since>60000000000ULL ||
        t->record.count>=PEN_GPU_EVENTS){errno=saved_errno;return;}
    struct pen_gpu_event *e=&t->record.events[t->record.count++];
    e->stage=stage;e->status=status;e->code_type=code>0 && code<=65535?type:0;
    e->code=e->code_type?(uint32_t)code:0;e->ms=(uint32_t)((now-t->since)/1000000);
    int dir=open(t->work,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(dir<0){errno=saved_errno;return;}
    struct stat st;
    if(!fstat(dir,&st) && st.st_uid==geteuid() && (st.st_mode&0777)==0700){
        char name[40],scratch[80];
        pen_gpu_filename(name,sizeof(name),t->record.actor,t->record.generation);
        snprintf(scratch,sizeof(scratch),".%s-%ld-%u",name,(long)getpid(),t->record.count);
        int fd=openat(dir,scratch,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
        if(fd>=0){
            ssize_t n;
            do{n=write(fd,&t->record,sizeof(t->record));}while(n<0 && errno==EINTR);
            if(close(fd)==0 && n==(ssize_t)sizeof(t->record))renameat(dir,scratch,dir,name);
            unlinkat(dir,scratch,0);
        }
    }
    close(dir);
    errno=saved_errno;
}
#endif
