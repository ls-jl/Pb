/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>

struct gbm_device;
struct gbm_bo;
struct counts { unsigned modern_create,legacy_create,modern_fd,legacy_fd,flags; };
#define DEVICE ((struct gbm_device *)(uintptr_t)0x1234)
#define BO ((struct gbm_bo *)(uintptr_t)0x5678)

#ifdef FAKE_GBM_FOREIGN
struct gbm_bo *gbm_bo_create_with_modifiers2(struct gbm_device *d,uint32_t w,uint32_t h,
    uint32_t f,const uint64_t *m,unsigned n,uint32_t flags)
{ (void)d;(void)w;(void)h;(void)f;(void)m;(void)n;(void)flags;abort(); }
int gbm_bo_get_fd_for_plane(struct gbm_bo *bo,int plane)
{ (void)bo;(void)plane;abort(); }
#elif defined(FAKE_GBM_VENDOR)
static atomic_uint modern_create,legacy_create,modern_fd,legacy_fd,seen_flags;
struct counts fake_counts(void)
{
    return (struct counts){atomic_load(&modern_create),atomic_load(&legacy_create),
        atomic_load(&modern_fd),atomic_load(&legacy_fd),atomic_load(&seen_flags)};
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
int gbm_bo_get_fd_per_plane(struct gbm_bo *bo,int plane)
{ assert(bo==BO && plane==2);atomic_fetch_add(&legacy_fd,1);return 42; }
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
    if(variant<2)assert(bo==BO);
    else assert(!bo && errno==(variant==2?EINVAL:ENOSYS));
    errno=0;int fd=gbm_bo_get_fd_for_plane(BO,2);
    if(variant<2)assert(fd==(variant==1?84:42));
    else assert(fd==-1 && errno==(variant==2?EIO:ENOSYS));
    return NULL;
}
int main(int argc,char **argv)
{
    assert(argc==2);variant=atoi(argv[1]);assert(variant>=0 && variant<=3);
    pthread_t threads[16];
    for(unsigned i=0;i<16;++i)assert(!pthread_create(&threads[i],NULL,call,NULL));
    for(unsigned i=0;i<16;++i)assert(!pthread_join(threads[i],NULL));
    struct counts c=fake_counts();
    assert(c.legacy_create==(variant==0?16u:0u) && c.legacy_fd==(variant==0?16u:0u));
    assert(c.modern_create==((variant==1 || variant==2)?16u:0u));
    assert(c.modern_fd==c.modern_create);
    assert(c.flags==((variant==1 || variant==2)?0x11u:0u));
}
#endif
