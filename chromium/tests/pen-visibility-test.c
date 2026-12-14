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
 * Real visibility reader with fake read-only DRM and an actual mapped file.
 */
#define _GNU_SOURCE
#include <assert.h>
#include <dirent.h>
#include <fcntl.h>
#include <poll.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <xf86drm.h>
#include <xf86drmMode.h>
#include "../platform/pen-alpha-scan.h"
int visibility_ioctl(int, unsigned long, ...);
int visibility_usage(int,struct rusage *);
int visibility_clock(clockid_t,struct timespec *);
void *visibility_mmap(void *,size_t,int,int,int,off_t);
void visibility_exit(int) __attribute__((noreturn));
#define _exit visibility_exit
#define ioctl visibility_ioctl
#define getrusage visibility_usage
#define clock_gettime visibility_clock
#define mmap visibility_mmap
#define pen_visibility_copy_create fixture_copy_create
#define pen_visibility_copy_begin fixture_copy_begin
#define pen_visibility_copy_end fixture_copy_end
#define pen_visibility_copy_destroy fixture_copy_destroy
#define pen_copy_client_create_alpha fixture_alpha_create
#define pen_copy_client_submit_alpha fixture_alpha_submit
#define pen_copy_client_complete_alpha fixture_alpha_complete
#define pen_copy_client_destroy fixture_alpha_destroy
#define pen_copy_client_fd fixture_alpha_fd
#define pen_copy_client_retirement_fd fixture_alpha_retirement_fd
#define pen_copy_client_deadline_ns fixture_alpha_deadline
#define pen_copy_client_failure fixture_alpha_failure
#define pen_copy_client_alpha_observation fixture_alpha_observation
#include "../platform/pen-visibility.c"
#undef ioctl
#undef getrusage
#undef clock_gettime
#undef mmap
#undef _exit
#undef pen_visibility_copy_create
#undef pen_visibility_copy_begin
#undef pen_visibility_copy_end
#undef pen_visibility_copy_destroy

static int pixel_fd, snapshots, handles_closed, sync_start, sync_end;
static bool occupied, changed, failed, scale, sync_failure;
static bool usage_failure;
static bool clock_failure;
static uint64_t clock_offset_ns;
static unsigned usage_reads;
static uint32_t format = DRM_FORMAT_ARGB8888;
static uint64_t modifier=DRM_FORMAT_MOD_LINEAR;
static unsigned copy_reads,copy_ends;
static bool copy_end_failure;
static bool copy_create_failure;
static enum pen_copy_outcome copy_outcome=PEN_COPY_READY;
static uint8_t copied_pixels[16*64];
static unsigned mapping_reads;
static unsigned framebuffer_imports, pixel_mappings;
static bool identity_lookup_failure, identity_export_failure;
static bool identity_override;
static uint32_t identity_pitch=64;
static uint64_t identity_modifier=DRM_FORMAT_MOD_LINEAR;
static int recycled_fd=-1;
static bool copy_deferred;
static int async_source;
struct pen_copy_client {int source;struct pen_alpha_request request;};
static enum pen_copy_outcome alpha_outcome=PEN_COPY_READY;
static unsigned alpha_submits;
const struct pen_copy_failure *pen_visibility_copy_failure(const struct pen_visibility_copy *c)
{(void)c;return NULL;}
static struct pen_copy_failure alpha_failure;
const struct pen_copy_failure *fixture_alpha_failure(const struct pen_copy_client *c)
{return c && alpha_failure.reason?&alpha_failure:NULL;}
const struct pen_alpha_observation *fixture_alpha_observation(const struct pen_copy_client *c)
{(void)c;return NULL;}
struct pen_copy_client *fixture_alpha_create(const char *root)
{assert(!strcmp(root,"/sealed/runtime"));return calloc(1,sizeof(struct pen_copy_client));}
enum pen_copy_outcome fixture_alpha_submit(struct pen_copy_client *c,int source,const struct pen_alpha_request *request)
{c->source=source;c->request=*request;++alpha_submits;return PEN_COPY_PENDING;}
enum pen_copy_outcome fixture_alpha_complete(struct pen_copy_client *c,struct pen_alpha_reply *reply)
{
    if(alpha_outcome!=PEN_COPY_READY)return alpha_outcome;
    uint8_t pixels[16*64];assert(pread(c->source,pixels,sizeof(pixels),0)==sizeof(pixels));
    *reply=(struct pen_alpha_reply){.covered=pen_alpha_covered(&c->request,pixels),.scan_ns=1000};return PEN_COPY_READY;
}
bool fixture_alpha_destroy(struct pen_copy_client *c){free(c);return true;}
int fixture_alpha_fd(const struct pen_copy_client *c){return c->source;}
int fixture_alpha_retirement_fd(const struct pen_copy_client *c){return c->source;}
uint64_t fixture_alpha_deadline(const struct pen_copy_client *c){(void)c;return UINT64_MAX;}
struct pen_visibility_copy *fixture_copy_create(const char *root,uint32_t width,uint32_t height)
{assert(!strcmp(root,"/sealed/runtime") && width==16 && height==16);return copy_create_failure?NULL:(void *)1;}
enum pen_copy_outcome fixture_copy_begin(struct pen_visibility_copy *c,int fd,uint32_t pitch,const uint8_t **pixels,uint32_t *out_pitch)
{
    assert(c==(void*)1 && fd>=0 && pitch==64);++copy_reads;
    if(copy_outcome==PEN_COPY_READY){assert(pread(fd,copied_pixels,sizeof(copied_pixels),0)==sizeof(copied_pixels));*pixels=copied_pixels;*out_pitch=pitch;}
    return copy_outcome;
}
bool fixture_copy_end(struct pen_visibility_copy *c){assert(c==(void*)1);++copy_ends;return !copy_end_failure;}
bool fixture_copy_destroy(struct pen_visibility_copy *c){assert(!c || c==(void*)1);return true;}
enum pen_copy_outcome pen_visibility_copy_submit(struct pen_visibility_copy *c,int fd,uint32_t pitch)
{assert(c==(void*)1 && fd>=0 && pitch==64);async_source=fd;return PEN_COPY_PENDING;}
enum pen_copy_outcome pen_visibility_copy_complete(struct pen_visibility_copy *c,const uint8_t **pixels,uint32_t *pitch)
{return copy_deferred?PEN_COPY_PENDING:fixture_copy_begin(c,async_source,64,pixels,pitch);}
int pen_visibility_copy_fd(const struct pen_visibility_copy *c){assert(c==(void*)1);return async_source;}
uint64_t pen_visibility_copy_deadline_ns(const struct pen_visibility_copy *c){assert(c==(void*)1);return UINT64_MAX;}
int visibility_clock(clockid_t id,struct timespec *time)
{
    assert(id==CLOCK_MONOTONIC);
    if(clock_failure){errno=EIO;return -1;}
    int status=clock_gettime(id,time);
    if(!status){time->tv_sec+=clock_offset_ns/1000000000;time->tv_nsec+=clock_offset_ns%1000000000;
        if(time->tv_nsec>=1000000000){++time->tv_sec;time->tv_nsec-=1000000000;}}
    return status;
}
int visibility_usage(int who,struct rusage *usage)
{
    assert(who==RUSAGE_THREAD);++usage_reads;
    if(usage_failure)return -1;
    memset(usage,0,sizeof(*usage));usage->ru_minflt=usage_reads;return 0;
}

drmModePlaneRes *drmModeGetPlaneResources(int fd)
{
    assert(fd == 7); ++snapshots;
    if (failed) return NULL;
    drmModePlaneRes *r = calloc(1,sizeof(*r)); assert(r);
    r->count_planes = occupied ? 3 : 2;
    r->planes = calloc(r->count_planes,sizeof(uint32_t)); assert(r->planes);
    r->planes[0]=54; r->planes[1]=75; if (occupied) r->planes[2]=89;
    return r;
}
void drmModeFreePlaneResources(drmModePlaneRes *r) { if(r) {free(r->planes); free(r);} }
drmModeObjectProperties *drmModeObjectGetProperties(int fd, uint32_t id, uint32_t type)
{
    assert(fd == 7 && type == DRM_MODE_OBJECT_PLANE);
    drmModeObjectProperties *r = calloc(1,sizeof(*r)); assert(r);
    r->count_props=PROPERTY_COUNT;
    r->props=calloc(PROPERTY_COUNT,sizeof(uint32_t)); r->prop_values=calloc(PROPERTY_COUNT,sizeof(uint64_t));
    assert(r->props && r->prop_values);
    for(unsigned i=0;i<PROPERTY_COUNT;++i) r->props[i]=i+1;
    uint64_t *v=r->prop_values;
    v[TYPE]=id==54 ? DRM_PLANE_TYPE_PRIMARY : DRM_PLANE_TYPE_OVERLAY;
    v[FB]=id==54 ? (changed && snapshots > 1 ? 43 : 42) : id==75 ? 100 : 200;
    v[CRTC]=68; v[ZPOS]=id==75 ? 0 : 3; v[ROTATION]=DRM_MODE_ROTATE_0;
    v[SW]=16u<<16; v[SH]=16u<<16; v[DW]=scale ? 15 : 16; v[DH]=16;
    return r;
}
void drmModeFreeObjectProperties(drmModeObjectProperties *r)
{ if(r) {free(r->props); free(r->prop_values); free(r);} }
drmModePropertyRes *drmModeGetProperty(int fd, uint32_t id)
{
    assert(fd==7 && id>=1 && id<=PROPERTY_COUNT);
    drmModePropertyRes *r=calloc(1,sizeof(*r)); assert(r); strcpy(r->name,names[id-1]); return r;
}
void drmModeFreeProperty(drmModePropertyRes *r) { free(r); }
drmModeFB2 *drmModeGetFB2(int fd,uint32_t id)
{
    assert(fd==7 && id==42);
    ++mapping_reads;
    if(mapping_reads>1 && identity_lookup_failure)return NULL;
    ++framebuffer_imports;
    drmModeFB2 *fb=calloc(1,sizeof(*fb)); assert(fb);
    fb->fb_id=id; fb->width=fb->height=16;
    fb->pitches[0]=identity_override && mapping_reads>1?identity_pitch:64; fb->handles[0]=5;
    fb->pixel_format=format;
    fb->modifier=identity_override && mapping_reads>1?identity_modifier:modifier;return fb;
}
void drmModeFreeFB2(drmModeFB2 *fb) { free(fb); }
int drmPrimeHandleToFD(int fd,uint32_t handle,uint32_t flags,int *prime)
{
    assert(fd==7 && handle==5 && flags==(DRM_CLOEXEC|DRM_RDWR));
    if(mapping_reads>1 && identity_export_failure){errno=EIO;return -1;}
    *prime=dup(recycled_fd>=0 && mapping_reads>1?recycled_fd:pixel_fd);
    return *prime<0 ? -1 : 0;
}
void *visibility_mmap(void *address,size_t bytes,int protection,int flags,int fd,off_t offset)
{
    ++pixel_mappings;
    return mmap(address,bytes,protection,flags,fd,offset);
}
int visibility_ioctl(int fd,unsigned long request,...)
{
    if(request==DRM_IOCTL_GEM_CLOSE) {
        va_list args; va_start(args,request); struct drm_gem_close *close=va_arg(args,void *); va_end(args);
        assert(fd==7 && close->handle==5 && !close->pad);
        ++handles_closed; return 0;
    }
    assert(fd>=0 && request==DMA_BUF_IOCTL_SYNC);
    va_list args; va_start(args,request); struct dma_buf_sync *sync=va_arg(args,void *); va_end(args);
    assert(sync->flags & DMA_BUF_SYNC_READ);
    if(sync->flags & DMA_BUF_SYNC_END) {++sync_end; return sync_failure ? -1 : 0;}
    ++sync_start; return 0;
}
static unsigned descriptors(void)
{
    DIR *dir=opendir("/proc/self/fd"); assert(dir);
    unsigned n=0; while(readdir(dir)) ++n; closedir(dir); return n;
}
static enum pen_visibility_state read_state(struct pen_visibility *guard)
{ snapshots=0;mapping_reads=0; return pen_visibility_read(guard).state; }

static struct {int fd,state;bool pending;struct pen_alpha_request request;} gpu_fixture={.fd=-1};
static struct pen_visibility *exit_guard;
static int gpu_begin(void *p,int source,const struct pen_alpha_request *r)
{
    assert(p==&gpu_fixture && !gpu_fixture.pending);
    gpu_fixture.fd=dup(source);assert(gpu_fixture.fd>=0);gpu_fixture.pending=true;gpu_fixture.request=*r;
    return PEN_GPU_READ_PENDING;
}
static int gpu_complete(void *p,uint64_t sequence,bool *covered)
{
    assert(p==&gpu_fixture && sequence==gpu_fixture.request.sequence && gpu_fixture.pending);
    if(gpu_fixture.state==PEN_GPU_READ_READY || gpu_fixture.state==PEN_GPU_READ_ERROR) {
        uint8_t bytes[16*64];assert(pread(gpu_fixture.fd,bytes,sizeof(bytes),0)==sizeof(bytes));
        *covered=pen_alpha_covered(&gpu_fixture.request,bytes);
        close(gpu_fixture.fd);gpu_fixture.fd=-1;gpu_fixture.pending=false;
    }
    return gpu_fixture.state;
}
static int gpu_fd(const void *p){assert(p==&gpu_fixture);return gpu_fixture.fd;}
static bool gpu_destroy(void *p){assert(p==&gpu_fixture);return !gpu_fixture.pending;}
static bool gpu_prepare(void *p){assert(p==&gpu_fixture);return true;}
static const struct pen_gpu_reader_api gpu_api={PEN_GPU_READER_ABI,sizeof(gpu_api),NULL,gpu_prepare,gpu_begin,gpu_complete,gpu_fd,gpu_destroy};
void visibility_exit(int code)
{
    if(exit_guard) {
        assert(code==96 && exit_guard->job.active && exit_guard->job.synced && gpu_fixture.pending);
        assert(fcntl(exit_guard->job.map.prime,F_GETFD)>=0 && fcntl(gpu_fixture.fd,F_GETFD)>=0);
    }
    _exit(code);
}
static void gpu_cases(const struct pen_kms *kms)
{
    unsigned fds=descriptors();
    for(unsigned fault=0;fault<12;++fault) {
        struct pen_visibility *g=pen_visibility_create(kms);assert(g);
        g->gpu=(struct pen_gpu_module){.owner=&gpu_fixture,.api=&gpu_api};
        assert(pen_visibility_prepare_gpu(g));
        snapshots=mapping_reads=0;gpu_fixture.state=PEN_GPU_READ_PENDING;
        assert(pen_visibility_readiness(g));
        assert(pen_visibility_submit(g,NULL,NULL).state==PEN_VISIBLE_PENDING);
        assert(g->job.active && g->job.synced && !g->job.map.pixels);
        assert(pen_visibility_fd(g)>=0 && pen_visibility_deadline_ns(g));
        if(fault>=10) {
            gpu_fixture.state=PEN_GPU_READ_READY;
            if(fault==11)clock_offset_ns=201000000;
            pen_visibility_destroy(g);clock_offset_ns=0;
            assert(descriptors()==fds && sync_start==sync_end && !gpu_fixture.pending);
            continue;
        }
        if(fault>=5) {
            pid_t child=fork();assert(child>=0);
            if(!child) {
                exit_guard=g;
                if(fault==5)gpu_fixture.state=PEN_GPU_READ_UNSAFE;
                if(fault==6)clock_offset_ns=201000000;
                if(fault==7) {pen_visibility_destroy(g);_exit(1);}
                if(fault==8)clock_failure=true;
                if(fault==9)gpu_fixture.state=7;
                pen_visibility_complete(g,NULL);_exit(1);
            }
            int status;assert(waitpid(child,&status,0)==child && WIFEXITED(status) && WEXITSTATUS(status)==96);
        }
        if(fault==1)changed=true;
        if(fault==2)sync_failure=true;
        if(fault==3) {
            gpu_fixture.state=PEN_GPU_READ_READY;
            assert(pen_visibility_complete(g,NULL).state==PEN_VISIBLE_CLEAR);
            assert(pen_visibility_submit(g,NULL,NULL).state==PEN_VISIBLE_PENDING);
            gpu_fixture.state=PEN_GPU_READ_PENDING;clock_offset_ns=40000000;
            int ends=sync_end;
            assert(pen_visibility_complete(g,NULL).state==PEN_VISIBLE_PENDING && g->gpu_draining);
            assert(sync_end==ends && g->job.active && gpu_fixture.fd>=0);
            assert(pen_visibility_deadline_ns(g)==g->gpu_resource_deadline);
        }
        gpu_fixture.state=fault==4?PEN_GPU_READ_ERROR:PEN_GPU_READ_READY;
        struct pen_visibility_result result=pen_visibility_complete(g,NULL);
        assert(result.state==(fault==1?PEN_VISIBLE_CHANGED:fault>=2 && fault<=4?PEN_VISIBLE_IO_ERROR:PEN_VISIBLE_CLEAR));
        assert(result.recheck==(fault==3));
        assert(!g->job.active && !gpu_fixture.pending);
        changed=sync_failure=false;clock_offset_ns=0;
        pen_visibility_destroy(g);assert(descriptors()==fds && sync_start==sync_end);
    }
}

int main(void)
{
    unsetenv("CHROMIUM_VISIBILITY_COPY_ROOT");
    unsetenv("CHROMIUM_VISIBILITY_READER_ROOT");
    char path[]="/tmp/pen-alpha-XXXXXX";
    pixel_fd=mkstemp(path); assert(pixel_fd>=0); unlink(path);
    assert(!ftruncate(pixel_fd,16*64));
    struct pen_kms kms={.fd=7,.crtc=68,.plane=75,.zpos=0,.x=4,.y=4,.width=8,.height=8};
    kms.mode.hdisplay=kms.mode.vdisplay=16;
    struct pen_visibility *guard=pen_visibility_create(&kms); assert(guard);
    unsigned fds=descriptors();
    assert(read_state(guard)==PEN_VISIBLE_CLEAR);
    /* Numeric FB properties can remain identical while their GEM object is
     * replaced. The direct reader must not admit its old transparent pixels. */
    recycled_fd=memfd_create("direct-fb-recycled",MFD_CLOEXEC);
    assert(recycled_fd>=0 && !ftruncate(recycled_fd,16*64));
    uint8_t blocked=255;
    assert(pwrite(recycled_fd,&blocked,1,4*64+4*4+3)==1);
    assert(read_state(guard)==PEN_VISIBLE_CHANGED);
    close(recycled_fd);recycled_fd=-1;
    for(unsigned fault=0;fault<4;++fault) {
        identity_override=true;
        if(fault==0)identity_lookup_failure=true;
        if(fault==1)identity_export_failure=true;
        if(fault==2)identity_pitch=68;
        if(fault==3)identity_modifier=DRM_FORMAT_MOD_INVALID;
        unsigned maps=pixel_mappings;
        assert(read_state(guard)==PEN_VISIBLE_CHANGED);
        assert(pixel_mappings==maps+1 && descriptors()==fds);
        identity_lookup_failure=identity_export_failure=false;
        identity_override=false;
        identity_pitch=64;identity_modifier=DRM_FORMAT_MOD_LINEAR;
    }
    uint8_t alpha=255;
    assert(pwrite(pixel_fd,&alpha,1,3)==1); assert(read_state(guard)==PEN_VISIBLE_CLEAR);
    assert(pwrite(pixel_fd,&alpha,1,4*64+4*4+3)==1); assert(read_state(guard)==PEN_VISIBLE_COVERED);
    alpha=0; assert(pwrite(pixel_fd,&alpha,1,4*64+4*4+3)==1);
    struct pen_host_scene scene = {.state=PEN_HOST_CLEAR,.count=2,.opacity_count=1,
        .reserved={{4,4,2,2},{10,4,2,2}}};
    alpha=255; assert(pwrite(pixel_fd,&alpha,1,4*64+4*4+3)==1);
    snapshots=0;
    assert(pen_visibility_read_scene(guard,&scene).state==PEN_VISIBLE_CLEAR);
    assert(pwrite(pixel_fd,&alpha,1,4*64+10*4+3)==1);
    snapshots=0;
    assert(pen_visibility_read_scene(guard,&scene).state==PEN_VISIBLE_COVERED);
    alpha=0;
    assert(pwrite(pixel_fd,&alpha,1,4*64+4*4+3)==1);
    assert(pwrite(pixel_fd,&alpha,1,4*64+10*4+3)==1);
    changed=true; assert(read_state(guard)==PEN_VISIBLE_CHANGED); changed=false;
    occupied=true; assert(read_state(guard)==PEN_VISIBLE_UNSUPPORTED); occupied=false;
    scale=true; assert(read_state(guard)==PEN_VISIBLE_UNSUPPORTED); scale=false;
    format=DRM_FORMAT_XRGB8888; assert(read_state(guard)==PEN_VISIBLE_UNSUPPORTED); format=DRM_FORMAT_ARGB8888;
    sync_failure=true; assert(read_state(guard)==PEN_VISIBLE_IO_ERROR); sync_failure=false;
    failed=true; assert(read_state(guard)==PEN_VISIBLE_IO_ERROR); failed=false;
    for(int i=0;i<100;++i) assert(read_state(guard)==PEN_VISIBLE_CLEAR);
    assert(sync_start==sync_end && handles_closed==(int)framebuffer_imports && descriptors()==fds);
    assert(!usage_reads); /* Ordinary reads must not collect profiler samples. */
    struct pen_visibility_profile profile;
    snapshots=0;
    struct pen_visibility_result result=pen_visibility_read_profiled(guard,NULL,&profile);
    assert(result.state==PEN_VISIBLE_CLEAR && !profile.clock_errors && profile.faults_valid);
    assert(profile.minor_faults==1 && !profile.major_faults && usage_reads==2);
    uint64_t total=0;for(unsigned i=0;i<PEN_VIS_COST_COUNT;++i)total+=profile.cost_us[i];
    assert(total<=result.elapsed_us);
    usage_failure=true;snapshots=0;
    assert(pen_visibility_read_profiled(guard,NULL,&profile).state==PEN_VISIBLE_CLEAR && !profile.faults_valid);
    usage_failure=false;occupied=true;snapshots=0;
    assert(pen_visibility_read_profiled(guard,NULL,&profile).state==PEN_VISIBLE_UNSUPPORTED);
    assert(!profile.faults_valid && !profile.cost_us[PEN_VIS_SCAN]);occupied=false;
    clock_failure=true;snapshots=0;
    result=pen_visibility_read_profiled(guard,NULL,&profile);
    assert(result.state==PEN_VISIBLE_CLEAR && profile.clock_errors>0 && !result.elapsed_us);
    clock_failure=false;
    assert(sync_start==sync_end && descriptors()==fds);
    pen_visibility_destroy(guard);
    assert(!setenv("CHROMIUM_VISIBILITY_COPY_ROOT","/sealed/runtime",1));
    copy_create_failure=true;assert(!pen_visibility_create(&kms));copy_create_failure=false;
    guard=pen_visibility_create(&kms);assert(guard && guard->copy);
    assert(read_state(guard)==PEN_VISIBLE_CLEAR && copy_reads==1 && copy_ends==1);
    alpha=255;assert(pwrite(pixel_fd,&alpha,1,11*64+11*4+3)==1);
    assert(read_state(guard)==PEN_VISIBLE_COVERED && copy_reads==2 && copy_ends==2);
    copy_outcome=PEN_COPY_DISABLED;assert(read_state(guard)==PEN_VISIBLE_IO_ERROR && copy_ends==2);
    copy_outcome=PEN_COPY_RETIRING;assert(read_state(guard)==PEN_VISIBLE_IO_ERROR && copy_ends==2);
    copy_outcome=PEN_COPY_READY;alpha=0;assert(pwrite(pixel_fd,&alpha,1,11*64+11*4+3)==1);
    copy_end_failure=true;assert(read_state(guard)==PEN_VISIBLE_IO_ERROR && copy_ends==3);copy_end_failure=false;
    changed=true;assert(read_state(guard)==PEN_VISIBLE_CHANGED);changed=false;
    recycled_fd=memfd_create("numeric-fb-recycled",MFD_CLOEXEC);assert(recycled_fd>=0 && !ftruncate(recycled_fd,16*64));
    assert(read_state(guard)==PEN_VISIBLE_CHANGED);close(recycled_fd);recycled_fd=-1;
    unsigned reads=copy_reads;modifier=DRM_FORMAT_MOD_INVALID;
    assert(read_state(guard)==PEN_VISIBLE_UNSUPPORTED && copy_reads==reads);modifier=DRM_FORMAT_MOD_LINEAR;
    assert(sync_start==sync_end && descriptors()==fds);
    for(unsigned fault=0;fault<8;++fault){
        snapshots=mapping_reads=0;copy_deferred=true;
        int starts=sync_start,ends=sync_end;unsigned reads=copy_reads;
        assert(pen_visibility_readiness(guard));
        assert(pen_visibility_submit(guard,NULL,&profile).state==PEN_VISIBLE_PENDING);
        assert(guard->job.active && sync_start==starts+1 && sync_end==ends);
        assert(pen_visibility_submit(guard,NULL,NULL).state==PEN_VISIBLE_PENDING && snapshots==1);
        assert(pen_visibility_read(guard).state==PEN_VISIBLE_IO_ERROR && snapshots==1);
        assert(pen_visibility_complete(guard,&profile).state==PEN_VISIBLE_PENDING && copy_reads==reads);
        assert(pen_visibility_fd(guard)>=0 && pen_visibility_deadline_ns(guard)==UINT64_MAX);
        copy_deferred=false;
        if(fault==1)changed=true;
        if(fault==2){recycled_fd=memfd_create("async-fb-recycled",MFD_CLOEXEC);assert(recycled_fd>=0 && !ftruncate(recycled_fd,16*64));}
        if(fault==3)sync_failure=true;
        if(fault==4){copy_outcome=PEN_COPY_RETIRING;
            assert(pen_visibility_complete(guard,&profile).state==PEN_VISIBLE_PENDING && guard->job.active && sync_end==ends);
            copy_outcome=PEN_COPY_DISABLED;
        }
        if(fault==5){
            pen_visibility_destroy(guard);assert(sync_start==sync_end && descriptors()==fds);
            guard=pen_visibility_create(&kms);assert(guard);continue;
        }
        if(fault==6)occupied=true;
        if(fault==7)clock_failure=true;
        enum pen_visibility_state expected=!fault?PEN_VISIBLE_CLEAR:fault<=2?PEN_VISIBLE_CHANGED:fault==6?PEN_VISIBLE_UNSUPPORTED:PEN_VISIBLE_IO_ERROR;
        struct pen_visibility_result copy_result=pen_visibility_complete(guard,&profile);
        assert(copy_result.state==expected && !guard->job.active && copy_result.copy_observed==(fault!=4));
        assert(sync_start==sync_end && descriptors()==fds+(recycled_fd>=0) && pen_visibility_fd(guard)==-1);
        changed=sync_failure=occupied=clock_failure=false;copy_outcome=PEN_COPY_READY;
        if(recycled_fd>=0){close(recycled_fd);recycled_fd=-1;}
    }
    assert(pen_visibility_submit(guard,NULL,NULL).state==PEN_VISIBLE_PENDING);
    copy_outcome=PEN_COPY_EXPIRED;
    struct pen_visibility_result copy_expired=pen_visibility_complete(guard,NULL);
    assert(copy_expired.state==PEN_VISIBLE_IO_ERROR && copy_expired.recheck && copy_expired.copy_observed && !guard->job.active);
    copy_outcome=PEN_COPY_READY;
    reads=copy_reads;modifier=DRM_FORMAT_MOD_INVALID;
    assert(pen_visibility_submit(guard,NULL,NULL).state==PEN_VISIBLE_UNSUPPORTED && !guard->job.active && copy_reads==reads);
    modifier=DRM_FORMAT_MOD_LINEAR;
    pen_visibility_destroy(guard);unsetenv("CHROMIUM_VISIBILITY_COPY_ROOT");
    assert(!setenv("CHROMIUM_VISIBILITY_READER_ROOT","/sealed/runtime",1));
    for(unsigned fault=0;fault<8;++fault){
        guard=pen_visibility_create(&kms);assert(guard && guard->alpha && !guard->copy);
        snapshots=mapping_reads=0;
        int starts=sync_start,ends=sync_end;
        assert(pen_visibility_read(guard).state==PEN_VISIBLE_IO_ERROR && !snapshots);
        assert(pen_visibility_submit(guard,NULL,&profile).state==PEN_VISIBLE_PENDING);
        assert(guard->job.active && sync_start==starts+1 && sync_end==ends);
        assert(pen_visibility_submit(guard,NULL,NULL).state==PEN_VISIBLE_PENDING && snapshots==1);
        assert(guard->alpha->request.x==4 && guard->alpha->request.y==4 && guard->alpha->request.w==8);
        assert(pen_visibility_fd(guard)>=0 && pen_visibility_deadline_ns(guard)==UINT64_MAX);
        if(fault==1)changed=true;
        if(fault==2){recycled_fd=memfd_create("reader-fb-recycled",MFD_CLOEXEC);assert(recycled_fd>=0 && !ftruncate(recycled_fd,16*64));}
        if(fault==3)sync_failure=true;
        if(fault==4){alpha_outcome=PEN_COPY_RETIRING;
            assert(pen_visibility_complete(guard,&profile).state==PEN_VISIBLE_PENDING && sync_end==ends && guard->job.active);
            alpha_failure=(struct pen_copy_failure){.reason="deadline-before-receive",.sequence=19,
                .sent_ns=100000000,.observed_ns=132000000,.deadline_ns=130000000,.reply_bytes=-1,
                .socket_events=POLLIN};
            alpha_outcome=PEN_COPY_DISABLED;
        }
        if(fault==5){pen_visibility_destroy(guard);assert(sync_start==sync_end && descriptors()==fds);continue;}
        if(fault==6)occupied=true;
        if(fault==7){alpha=255;assert(pwrite(pixel_fd,&alpha,1,4*64+4*4+3)==1);}
        enum pen_visibility_state expected=!fault?PEN_VISIBLE_CLEAR:fault<=2?PEN_VISIBLE_CHANGED:
            fault==6?PEN_VISIBLE_UNSUPPORTED:fault==7?PEN_VISIBLE_COVERED:PEN_VISIBLE_IO_ERROR;
        struct pen_visibility_result completed=pen_visibility_complete(guard,&profile);
        assert(completed.state==expected && !guard->job.active);
        if(fault==4){
            assert(strstr(completed.failure,"reason=deadline-before-receive sequence=19"));
            assert(strstr(completed.failure,"sent_ns=100000000 observed_ns=132000000 deadline_ns=130000000"));
            assert(strstr(completed.failure,"bytes=-1 fds=0 errno=0 socket_events=1 process_events=0"));
        }else assert(!completed.failure[0]);
        assert(sync_start==sync_end && descriptors()==fds+(recycled_fd>=0));
        pen_visibility_destroy(guard);changed=sync_failure=occupied=false;alpha_outcome=PEN_COPY_READY;
        memset(&alpha_failure,0,sizeof(alpha_failure));
        if(recycled_fd>=0){close(recycled_fd);recycled_fd=-1;}
        alpha=0;assert(pwrite(pixel_fd,&alpha,1,4*64+4*4+3)==1);
    }
    guard=pen_visibility_create(&kms);assert(guard);snapshots=mapping_reads=0;
    assert(pen_visibility_submit(guard,NULL,NULL).state==PEN_VISIBLE_PENDING);
    int expired_starts=sync_start,expired_ends=sync_end;
    alpha_outcome=PEN_COPY_EXPIRED;
    alpha_failure=(struct pen_copy_failure){.reason="deadline-after-receive",.sequence=20};
    struct pen_visibility_result expired_result=pen_visibility_complete(guard,NULL);
    assert(expired_result.state==PEN_VISIBLE_IO_ERROR && expired_result.recheck && !guard->job.active);
    assert(sync_start==expired_starts && sync_end==expired_ends+1);
    int old_snapshots=snapshots;unsigned old_imports=mapping_reads;
    alpha_outcome=PEN_COPY_READY;memset(&alpha_failure,0,sizeof(alpha_failure));
    assert(pen_visibility_submit(guard,NULL,NULL).state==PEN_VISIBLE_PENDING);
    assert(snapshots>old_snapshots && mapping_reads>old_imports);
    assert(pen_visibility_complete(guard,NULL).state==PEN_VISIBLE_CLEAR);
    assert(pen_visibility_submit(guard,NULL,NULL).state==PEN_VISIBLE_PENDING);
    alpha_outcome=PEN_COPY_EXPIRED;sync_failure=true;
    expired_result=pen_visibility_complete(guard,NULL);
    assert(expired_result.state==PEN_VISIBLE_IO_ERROR && !expired_result.recheck && !guard->job.active);
    sync_failure=false;alpha_outcome=PEN_COPY_READY;
    pen_visibility_destroy(guard);
    guard=pen_visibility_create(&kms);assert(guard);snapshots=mapping_reads=0;
    unsigned submitted=alpha_submits;modifier=DRM_FORMAT_MOD_INVALID;
    assert(pen_visibility_submit(guard,NULL,NULL).state==PEN_VISIBLE_UNSUPPORTED && alpha_submits==submitted);
    modifier=DRM_FORMAT_MOD_LINEAR;pen_visibility_destroy(guard);
    assert(!setenv("CHROMIUM_VISIBILITY_COPY_ROOT","/sealed/runtime",1));assert(!pen_visibility_create(&kms));
    unsetenv("CHROMIUM_VISIBILITY_COPY_ROOT");unsetenv("CHROMIUM_VISIBILITY_READER_ROOT");
    gpu_cases(&kms);close(pixel_fd);
    puts("Production visibility reader passed: alpha ROI, owner change, scaling, covering planes, sync failure and no FD/GEM leak");
}
