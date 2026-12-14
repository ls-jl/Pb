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
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>

struct gbm_device;
struct gbm_bo;
struct counts { unsigned modern_create,legacy_create,modern_fd,legacy_fd,flags,single_fd,plane_count; };
#define DEVICE ((struct gbm_device *)(uintptr_t)0x1234)
#define BO ((struct gbm_bo *)(uintptr_t)0x5678)

#ifdef FAKE_GBM_FOREIGN
struct gbm_bo *gbm_bo_create_with_modifiers2(struct gbm_device *d,uint32_t w,uint32_t h,
    uint32_t f,const uint64_t *m,unsigned n,uint32_t flags)
{ (void)d;(void)w;(void)h;(void)f;(void)m;(void)n;(void)flags;abort(); }
int gbm_bo_get_fd_for_plane(struct gbm_bo *bo,int plane)
{ (void)bo;(void)plane;abort(); }
int gbm_bo_get_fd(struct gbm_bo *bo) { (void)bo;abort(); }
int gbm_bo_get_plane_count(struct gbm_bo *bo) { (void)bo;abort(); }
#elif defined(FAKE_GBM_VENDOR)
static atomic_uint modern_create,legacy_create,modern_fd,legacy_fd,seen_flags,single_fd,plane_count;
struct counts fake_counts(void)
{
    return (struct counts){atomic_load(&modern_create),atomic_load(&legacy_create),
        atomic_load(&modern_fd),atomic_load(&legacy_fd),atomic_load(&seen_flags),
        atomic_load(&single_fd),atomic_load(&plane_count)};
}
#if FAKE_GBM_VENDOR != 3
static void arguments(struct gbm_device *device,uint32_t width,uint32_t height,
                      uint32_t format,const uint64_t *modifiers,unsigned count)
{
    assert(device==DEVICE && width==64 && height==32 && format==0x34325241);
    assert(modifiers && modifiers[0]==0 && count==1);
}
struct gbm_bo *gbm_bo_create_with_modifiers(struct gbm_device *d,uint32_t w,uint32_t h,
    uint32_t f,const uint64_t *m,unsigned n)
{
    arguments(d,w,h,f,m,n);atomic_fetch_add(&legacy_create,1);return BO;
}
#if FAKE_GBM_VENDOR < 3
int gbm_bo_get_fd_per_plane(struct gbm_bo *bo,int plane)
{ assert(bo==BO && plane==2);atomic_fetch_add(&legacy_fd,1);return 42; }
#endif
#endif
#if FAKE_GBM_VENDOR >= 4
int gbm_bo_get_fd(struct gbm_bo *bo)
{
    assert(bo==BO);atomic_fetch_add(&single_fd,1);
    if(FAKE_GBM_VENDOR==5){errno=EIO;return -1;}
    return 126;
}
#if FAKE_GBM_VENDOR != 6
int gbm_bo_get_plane_count(struct gbm_bo *bo)
{
    assert(bo==BO);atomic_fetch_add(&plane_count,1);
    return FAKE_GBM_VENDOR==7?2:FAKE_GBM_VENDOR==8?0:1;
}
#endif
#endif
#if FAKE_GBM_VENDOR == 1 || FAKE_GBM_VENDOR == 2
struct gbm_bo *gbm_bo_create_with_modifiers2(struct gbm_device *d,uint32_t w,uint32_t h,
    uint32_t f,const uint64_t *m,unsigned n,uint32_t flags)
{
    arguments(d,w,h,f,m,n);atomic_fetch_add(&modern_create,1);atomic_store(&seen_flags,flags);
    if(FAKE_GBM_VENDOR==2){errno=EINVAL;return NULL;}
    return BO;
}
int gbm_bo_get_fd_for_plane(struct gbm_bo *bo,int plane)
{
    assert(bo==BO && plane==2);atomic_fetch_add(&modern_fd,1);
    if(FAKE_GBM_VENDOR==2){errno=EIO;return -1;}
    return 84;
}
#endif
#else
extern struct counts fake_counts(void);
extern struct gbm_bo *gbm_bo_create_with_modifiers2(struct gbm_device *,uint32_t,uint32_t,
    uint32_t,const uint64_t *,unsigned,uint32_t);
extern int gbm_bo_get_fd_for_plane(struct gbm_bo *,int);
static int variant;
static void *call(void *unused)
{
    (void)unused;uint64_t modifier=0;errno=0;
    struct gbm_bo *bo=gbm_bo_create_with_modifiers2(DEVICE,64,32,0x34325241,&modifier,1,0x11);
    if(variant<2 || variant>=4)assert(bo==BO);
    else assert(!bo && errno==(variant==2?EINVAL:ENOSYS));
    errno=0;int fd=gbm_bo_get_fd_for_plane(BO,variant>=4?0:2);
    if(variant<2)assert(fd==(variant==1?84:42));
    else if(variant==4)assert(fd==126);
    else assert(fd==-1 && errno==(variant==2 || variant==5?EIO:variant>=7?ENOTSUP:ENOSYS));
    if(variant==4 || variant==5 || variant>=7) {
        errno=0;assert(gbm_bo_get_fd_for_plane(BO,-1)==-1 && errno==EINVAL);
        errno=0;assert(gbm_bo_get_fd_for_plane(BO,1)==-1 && errno==EINVAL);
        errno=0;assert(gbm_bo_get_fd_for_plane(NULL,0)==-1 && errno==EINVAL);
    }
    return NULL;
}
int main(int argc,char **argv)
{
    assert(argc==2);variant=atoi(argv[1]);assert(variant>=0 && variant<=8);
    pthread_t threads[16];
    for(unsigned i=0;i<16;++i)assert(!pthread_create(&threads[i],NULL,call,NULL));
    for(unsigned i=0;i<16;++i)assert(!pthread_join(threads[i],NULL));
    struct counts c=fake_counts();
    assert(c.legacy_create==((variant==0 || variant>=4)?16u:0u) && c.legacy_fd==(variant==0?16u:0u));
    assert(c.modern_create==((variant==1 || variant==2)?16u:0u));
    assert(c.modern_fd==c.modern_create);
    assert(c.flags==((variant==1 || variant==2)?0x11u:0u));
    assert(c.single_fd==((variant==4 || variant==5)?16u:0u));
    assert(c.plane_count==((variant==4 || variant==5 || variant>=7)?16u:0u));
}
#endif
