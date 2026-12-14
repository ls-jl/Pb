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
 * Read-only visibility evidence for the pinned linear, unscaled MiniApp plane.
 * Unsupported layouts fail closed; this never changes any DRM object.
 */
#define _GNU_SOURCE
#include "pen-visibility.h"
#include "pen-visibility-scan.h"
#include "pen-visibility-copy.h"
#include "pen-kms.h"
#include "pen-drm-uapi.h"
#include "pen-gpu-loader.h"
#include "../shared/pen-host-scene.h"
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <linux/dma-buf.h>
#include <drm_fourcc.h>
#include <xf86drm.h>

enum property { TYPE, FB, CRTC, ZPOS, ROTATION, SX, SY, SW, SH, DX, DY, DW, DH, PROPERTY_COUNT };
static const char *const names[] = {
    "type", "FB_ID", "CRTC_ID", "zpos", "rotation", "SRC_X", "SRC_Y", "SRC_W", "SRC_H",
    "CRTC_X", "CRTC_Y", "CRTC_W", "CRTC_H"
};
struct plane { uint32_t id; uint64_t value[PROPERTY_COUNT]; unsigned present; };
struct schema { uint32_t id, count, ids[128]; int8_t fields[128]; };
struct mapping { uint32_t fb, pitch, offset; int prime; size_t bytes; uint8_t *pixels; bool linear; };
struct pending_read {
    struct mapping map;
    struct plane before;
    struct pen_host_scene scene;
    struct pen_visibility_profile profile;
    uint64_t started_us,retire_deadline;
    bool active,synced,profiling,has_scene;
};
struct pen_visibility {
    const struct pen_kms *kms; struct schema schemas[16]; unsigned schemas_count;
    struct pen_visibility_copy *copy;
    struct pen_copy_client *alpha;
    struct pen_gpu_module gpu;
    uint64_t gpu_sequence,gpu_deadline,gpu_resource_deadline,gpu_last;
    bool gpu_draining;
    uint64_t alpha_reads,alpha_ns,alpha_max_ns;
    struct pending_read job;
};

static uint64_t micros(void)
{
    struct timespec now = {0};
    if (clock_gettime(CLOCK_MONOTONIC, &now) || now.tv_sec < 0) return 0;
    return (uint64_t)now.tv_sec * 1000000 + now.tv_nsec / 1000;
}

static uint64_t profile_start(const struct pen_visibility_profile *profile)
{ return profile ? micros() : 0; }

static void profile_end(struct pen_visibility_profile *profile, enum pen_visibility_cost cost, uint64_t begin)
{
    if (!profile) return;
    uint64_t end = micros();
    if (!begin || end < begin) ++profile->clock_errors;
    else profile->cost_us[cost] += end - begin;
}

static int inspect(struct pen_visibility *guard, uint32_t id, struct plane *plane)
{
    int fd = guard->kms->fd;
    memset(plane, 0, sizeof(*plane)); plane->id = id;
    drmModeObjectProperties *props = drmModeObjectGetProperties(fd, id, DRM_MODE_OBJECT_PLANE);
    if (!props) return -1;
    if (props->count_props > 128) { drmModeFreeObjectProperties(props); return -1; }
    struct schema *schema = NULL;
    for (unsigned i = 0; i < guard->schemas_count; ++i)
        if (guard->schemas[i].id == id) schema = &guard->schemas[i];
    if (!schema) {
        if (guard->schemas_count == 16) { drmModeFreeObjectProperties(props); return -1; }
        schema = &guard->schemas[guard->schemas_count++]; schema->id = id;
    }
    bool discover = schema->count != props->count_props ||
        memcmp(schema->ids, props->props, props->count_props * sizeof(uint32_t));
    for (uint32_t i = 0; i < props->count_props; ++i) {
        if (discover) {
            drmModePropertyRes *prop = drmModeGetProperty(fd, props->props[i]);
            if (!prop) { schema->count = 0; drmModeFreeObjectProperties(props); return -1; }
            schema->fields[i] = -1;
            for (unsigned j = 0; j < PROPERTY_COUNT; ++j)
                if (!strcmp(prop->name, names[j])) schema->fields[i] = j;
            drmModeFreeProperty(prop);
        }
        if (schema->fields[i] >= 0) {
            unsigned j = schema->fields[i];
            plane->value[j] = props->prop_values[i]; plane->present |= 1u << j;
        }
    }
    schema->count = props->count_props;
    memcpy(schema->ids, props->props, schema->count * sizeof(uint32_t));
    drmModeFreeObjectProperties(props);
    return 0;
}

static enum pen_visibility_state snapshot(struct pen_visibility *guard, struct plane *primary)
{
    const struct pen_kms *kms = guard->kms;
    drmModePlaneRes *planes = drmModeGetPlaneResources(kms->fd);
    if (!planes) return PEN_VISIBLE_IO_ERROR;
    enum pen_visibility_state state = PEN_VISIBLE_UNSUPPORTED;
    unsigned found = 0;
    if (planes->count_planes > 128) goto done;
    for (uint32_t i = 0; i < planes->count_planes; ++i) {
        struct plane plane;
        if (inspect(guard, planes->planes[i], &plane)) { state = PEN_VISIBLE_IO_ERROR; goto done; }
        if (!(plane.present & (1u << CRTC)) || !(plane.present & (1u << FB))) goto done;
        if (plane.value[CRTC] != kms->crtc || !plane.value[FB] || plane.id == kms->plane) continue;
        if (!(plane.present & (1u << ZPOS))) goto done;
        if (plane.value[ZPOS] <= kms->zpos) continue;
        /* Additional covering video/cursor planes cannot be proved transparent. */
        if (!(plane.present & (1u << TYPE)) || plane.value[TYPE] != DRM_PLANE_TYPE_PRIMARY || ++found != 1) goto done;
        *primary = plane;
    }
    if (found != 1 || primary->present != (1u << PROPERTY_COUNT) - 1 ||
        primary->value[ROTATION] != DRM_MODE_ROTATE_0 || primary->value[SX] || primary->value[SY] ||
        primary->value[DX] || primary->value[DY] ||
        primary->value[SW] != (uint64_t)kms->mode.hdisplay << 16 ||
        primary->value[SH] != (uint64_t)kms->mode.vdisplay << 16 ||
        primary->value[DW] != kms->mode.hdisplay || primary->value[DH] != kms->mode.vdisplay) goto done;
    state = PEN_VISIBLE_CLEAR;
done:
    drmModeFreePlaneResources(planes);
    return state;
}

static void mapping_close(struct mapping *map)
{
    if (map->pixels) munmap(map->pixels, map->bytes);
    if (map->prime >= 0) close(map->prime);
    memset(map, 0, sizeof(*map)); map->prime = -1;
}

static void close_profiled(struct mapping *map, struct pen_visibility_profile *profile)
{
    uint64_t begin = profile_start(profile);
    mapping_close(map);
    profile_end(profile, PEN_VIS_CLOSE, begin);
}

static bool mapping_import(struct pen_visibility *guard, uint32_t id, struct mapping *map,
    struct pen_visibility_profile *profile, bool map_pixels)
{
    uint64_t begin = profile_start(profile);
    drmModeFB2 *fb = drmModeGetFB2(guard->kms->fd, id);
    if (!fb) { profile_end(profile, PEN_VIS_IMPORT, begin); return false; }
    bool valid = fb->width == guard->kms->mode.hdisplay && fb->height == guard->kms->mode.vdisplay &&
        fb->width <= 4096 && fb->height <= 4096 && fb->pixel_format == DRM_FORMAT_ARGB8888 &&
        (fb->modifier == DRM_FORMAT_MOD_LINEAR || fb->modifier == DRM_FORMAT_MOD_INVALID) &&
        fb->handles[0] && !fb->handles[1] && !fb->handles[2] && !fb->handles[3] &&
        fb->pitches[0] >= fb->width * 4 && fb->pitches[0] <= 65536 &&
        !(fb->pitches[0] % 4) && !(fb->offsets[0] % 4);
    if (valid) {
        map->bytes = (size_t)fb->offsets[0] + (size_t)fb->pitches[0] * fb->height;
        valid = map->bytes <= 64u * 1024 * 1024 &&
            !drmPrimeHandleToFD(guard->kms->fd, fb->handles[0], DRM_CLOEXEC | DRM_RDWR, &map->prime);
    }
    /* GETFB2 transfers fresh GEM handle references even though we only read. */
    for (unsigned i = 0; i < 4; ++i) {
        bool duplicate = false;
        for (unsigned j = 0; j < i; ++j) duplicate |= fb->handles[j] == fb->handles[i];
        if (fb->handles[i] && !duplicate) pen_drm_close_handle(guard->kms->fd, fb->handles[i]);
    }
    profile_end(profile, PEN_VIS_IMPORT, begin);
    if (valid && map_pixels) {
        begin = profile_start(profile);
        map->pixels = mmap(NULL, map->bytes, PROT_READ, MAP_SHARED, map->prime, 0);
        profile_end(profile, PEN_VIS_MAP, begin);
        if (map->pixels == MAP_FAILED) { map->pixels = NULL; valid = false; }
    }
    if (valid) {
        map->fb = id; map->pitch = fb->pitches[0]; map->offset = fb->offsets[0];
        map->linear = fb->modifier == DRM_FORMAT_MOD_LINEAR;
    }
    drmModeFreeFB2(fb);
    if (!valid) close_profiled(map, profile);
    return valid;
}

static bool mapping_open(struct pen_visibility *guard, uint32_t id, struct mapping *map,
    struct pen_visibility_profile *profile)
{
    return mapping_import(guard, id, map, profile, !guard->gpu.owner);
}

struct pen_visibility *pen_visibility_create(const struct pen_kms *kms)
{
    if (!kms || kms->fd < 0 || kms->x < 0 || kms->y < 0 || kms->width < 1 || kms->height < 1 ||
        kms->width > kms->mode.hdisplay || kms->height > kms->mode.vdisplay ||
        kms->x > kms->mode.hdisplay - kms->width || kms->y > kms->mode.vdisplay - kms->height) return NULL;
    struct pen_visibility *guard = calloc(1, sizeof(*guard));
    if (guard) {
        guard->kms = kms;
        const char *root=getenv("CHROMIUM_VISIBILITY_COPY_ROOT");
        const char *reader=getenv("CHROMIUM_VISIBILITY_READER_ROOT");
        const char *gpu=getenv("CHROMIUM_VISIBILITY_GPU_ROOT");
        if(gpu && *gpu) {
            if((root && *root) || (reader && *reader) || !pen_gpu_module_open(&guard->gpu,gpu)) {free(guard);return NULL;}
            fputs("Pen GPU visibility: gpu-v1 module loaded; dedicated-context scan required\n",stderr);
        }
        if(reader && *reader){
            if(root && *root){free(guard);return NULL;}
            guard->alpha=pen_copy_client_create_alpha(reader);
            if(!guard->alpha){free(guard);return NULL;}
        }
        if(root && *root){
            guard->copy=pen_visibility_copy_create(root,kms->mode.hdisplay,kms->mode.vdisplay);
            if(!guard->copy){free(guard);return NULL;}
        }
    }
    return guard;
}

bool pen_visibility_prepare_gpu(struct pen_visibility *guard)
{
    bool ready=guard && (!guard->gpu.owner || guard->gpu.api->prepare(guard->gpu.owner));
    if(guard && guard->gpu.owner)fprintf(stderr,"Pen GPU visibility: context_prepared=%d\n",ready);
    return ready;
}

static void gpu_shutdown_drain(struct pen_visibility *guard)
{
    if(!guard->gpu.owner || !guard->job.active)return;
    bool ignored=false;
    int state=guard->gpu.api->complete(guard->gpu.owner,guard->gpu_sequence,&ignored);
    if(state!=PEN_GPU_READ_PENDING)return;
    uint64_t now=micros();int fd=guard->gpu.api->fd(guard->gpu.owner);
    if(fd<0 || !now || now>UINT64_MAX/1000 || now*1000>=guard->gpu_resource_deadline)return;
    uint64_t remaining=(guard->gpu_resource_deadline-now*1000+999999)/1000000;
    if(remaining>200)remaining=200;
    struct pollfd item={.fd=fd,.events=POLLIN};
    /* Shutdown only: no input decision is exposed, even for a late result.
     * A still-pending/error fence remains quarantined by module_close(). */
    if(poll(&item,1,(int)remaining)>0)
        guard->gpu.api->complete(guard->gpu.owner,guard->gpu_sequence,&ignored);
}

void pen_visibility_destroy(struct pen_visibility *guard)
{
    if (!guard) return;
    gpu_shutdown_drain(guard);
    if(!pen_gpu_module_close(&guard->gpu)) {
        fputs("Pen GPU reader: completion/disposal unknown; retaining source until process exit\n",stderr);_exit(96);
    }
    bool alpha_enabled=guard->alpha!=NULL;
    if(!pen_copy_client_destroy(guard->alpha)){
        fputs("Pen alpha reader: exit unconfirmed; retaining unknown source until process exit\n",stderr);_exit(96);
    }
    if(alpha_enabled)fprintf(stderr,"Pen alpha reader: reads=%llu scan_total_ns=%llu scan_max_ns=%llu\n",
        (unsigned long long)guard->alpha_reads,(unsigned long long)guard->alpha_ns,(unsigned long long)guard->alpha_max_ns);
    if(!pen_visibility_copy_destroy(guard->copy)){
        fputs("Pen visibility copy: worker exit unconfirmed; refusing unsafe teardown\n",stderr);
        _exit(96);
    }
    if(guard->job.active){
        if(guard->job.synced){
            struct dma_buf_sync sync={.flags=DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ};
            ioctl(guard->job.map.prime,DMA_BUF_IOCTL_SYNC,&sync);
        }
        mapping_close(&guard->job.map);
    }
    free(guard);
}

static enum pen_visibility_state snapshot_profiled(struct pen_visibility *guard, struct plane *plane,
    struct pen_visibility_profile *profile)
{
    uint64_t begin = profile_start(profile);
    enum pen_visibility_state state = snapshot(guard, plane);
    profile_end(profile, PEN_VIS_SNAPSHOT, begin);
    return state;
}
static enum pen_visibility_state scan_alpha(const struct pen_kms *kms,const uint8_t *pixels,uint32_t pitch,
    const struct pen_host_scene *scene)
{
    const struct pen_host_rect *hint=scene && scene->state==PEN_HOST_CLEAR && scene->opacity_count==1?&scene->reserved[0]:NULL;
    for(int y=kms->y;y<kms->y+kms->height;++y){
        const uint32_t *row=(const void *)(pixels+(size_t)y*pitch);
        int first=kms->x,end=kms->x+kms->width;
        int skip_first=hint && hint->x>first?hint->x:first;
        int skip_end=hint && hint->x+hint->width<end?hint->x+hint->width:end;
        uint32_t combined=hint && y>=hint->y && y<hint->y+hint->height && skip_first<skip_end?
            row_pixels(row,first,skip_first)|row_pixels(row,skip_end,end):row_pixels(row,first,end);
        if(combined&0xff000000u)return PEN_VISIBLE_COVERED;
    }
    return PEN_VISIBLE_CLEAR;
}
static bool same_object(struct pen_visibility *guard,const struct mapping *map,struct pen_visibility_profile *profile)
{
    struct mapping check={.prime=-1};struct stat a,b;
    /* A fresh export establishes identity without mapping or reading a second
     * source. FB_ID is only a numeric name and may already have been reused. */
    bool same=mapping_import(guard,map->fb,&check,profile,false) && !fstat(map->prime,&a) && !fstat(check.prime,&b) &&
        a.st_ino && a.st_ino==b.st_ino && a.st_dev==b.st_dev && map->pitch==check.pitch && map->offset==check.offset && map->linear==check.linear;
    close_profiled(&check,profile);return same;
}
static void describe_failure(const struct pen_visibility *guard,struct pen_visibility_result *result)
{
    const struct pen_copy_failure *failure=guard->alpha?pen_copy_client_failure(guard->alpha):pen_visibility_copy_failure(guard->copy);
    if(result->state==PEN_VISIBLE_IO_ERROR && failure)
        snprintf(result->failure,sizeof(result->failure),
            "backend=%s reason=%s sequence=%llu sent_ns=%llu observed_ns=%llu deadline_ns=%llu resource_deadline_ns=%llu worker_ns=%llu bytes=%lld fds=%u errno=%d socket_events=%d process_events=%d",
            guard->alpha?"cpu-alpha":"rga-copy",failure->reason,(unsigned long long)failure->sequence,(unsigned long long)failure->sent_ns,
            (unsigned long long)failure->observed_ns,(unsigned long long)failure->deadline_ns,
            (unsigned long long)failure->resource_deadline_ns,
            (unsigned long long)failure->worker_ns,(long long)failure->reply_bytes,failure->reply_fds,
            failure->error,failure->socket_events,failure->process_events);
}
static struct pen_visibility_result finish_pending(struct pen_visibility *guard,enum pen_visibility_state state,
    struct pen_visibility_profile *out)
{
    struct pending_read *job=&guard->job;
    struct pen_visibility_profile *profile=job->profiling?&job->profile:NULL;
    struct pen_visibility_result result={.state=state,.fb=job->map.fb};
    if(job->synced){
        uint64_t begin=profile_start(profile);
        struct dma_buf_sync sync={.flags=DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ};
        if(ioctl(job->map.prime,DMA_BUF_IOCTL_SYNC,&sync))result.state=PEN_VISIBLE_IO_ERROR;
        profile_end(profile,PEN_VIS_SYNC_END,begin);job->synced=false;
    }
    if(result.state==PEN_VISIBLE_CLEAR){
        struct plane after;
        result.state=snapshot_profiled(guard,&after,profile);
        if(result.state==PEN_VISIBLE_CLEAR && (memcmp(&job->before,&after,sizeof(after)) || !same_object(guard,&job->map,profile)))
            result.state=PEN_VISIBLE_CHANGED;
    }
    close_profiled(&job->map,profile);
    uint64_t ended=micros();
    if(job->started_us && ended>=job->started_us)result.elapsed_us=ended-job->started_us;
    else {result.state=PEN_VISIBLE_IO_ERROR;if(profile)++profile->clock_errors;}
    describe_failure(guard,&result);
    if(out)*out=job->profile;
    if(guard->gpu.owner && (guard->gpu_sequence<=2 || !(guard->gpu_sequence%120)))
        fprintf(stderr,"Pen GPU visibility: sequence=%llu terminal=%d read_us=%llu\n",
            (unsigned long long)guard->gpu_sequence,result.state,(unsigned long long)result.elapsed_us);
    job->active=false;return result;
}
bool pen_visibility_readiness(const struct pen_visibility *guard)
{return guard && (guard->copy || guard->alpha || guard->gpu.owner);}
int pen_visibility_fd(const struct pen_visibility *guard)
{
    if(!guard || !guard->job.active)return -1;
    if(guard->gpu.owner)return guard->gpu.api->fd(guard->gpu.owner);
    if(guard->alpha){int fd=pen_copy_client_fd(guard->alpha);return fd>=0?fd:pen_copy_client_retirement_fd(guard->alpha);}
    return pen_visibility_copy_fd(guard->copy);
}
uint64_t pen_visibility_deadline_ns(const struct pen_visibility *guard)
{
    if(!guard || !guard->job.active)return 0;
    if(guard->gpu.owner)return guard->gpu_draining?guard->gpu_resource_deadline:guard->gpu_deadline;
    return guard->job.retire_deadline?guard->job.retire_deadline:guard->alpha?
        pen_copy_client_deadline_ns(guard->alpha):pen_visibility_copy_deadline_ns(guard->copy);
}
static struct pen_visibility_result pending_outcome(struct pen_visibility *guard,enum pen_copy_outcome outcome,struct pen_visibility_profile *out)
{
    if(outcome==PEN_COPY_PENDING)return (struct pen_visibility_result){.state=PEN_VISIBLE_PENDING};
    if(outcome==PEN_COPY_RETIRING){
        uint64_t now=micros();
        if(!now || now>UINT64_MAX/1000-200000) _exit(96);
        if(!guard->job.retire_deadline)guard->job.retire_deadline=(now+200000)*1000;
        if(now*1000>=guard->job.retire_deadline){
            fputs("Pen visibility copy: retirement deadline exceeded; retaining unknown buffers until process exit\n",stderr);_exit(96);
        }
        return (struct pen_visibility_result){.state=PEN_VISIBLE_PENDING};
    }
    if(outcome==PEN_COPY_EXPIRED){
        /* Use CHANGED internally to distinguish a successful parent READ END
         * and clock sample from a real I/O failure. The decision stays denied. */
        struct pen_visibility_result result=finish_pending(guard,PEN_VISIBLE_CHANGED,out);
        result.recheck=result.state==PEN_VISIBLE_CHANGED;
        result.state=PEN_VISIBLE_IO_ERROR;
        describe_failure(guard,&result);
        return result;
    }
    return finish_pending(guard,PEN_VISIBLE_IO_ERROR,out);
}
struct pen_visibility_result pen_visibility_submit(struct pen_visibility *guard,const struct pen_host_scene *scene,struct pen_visibility_profile *out)
{
    if(out)memset(out,0,sizeof(*out));
    if(!pen_visibility_readiness(guard))return (struct pen_visibility_result){.state=PEN_VISIBLE_UNSUPPORTED};
    struct pending_read *job=&guard->job;
    if(job->active)return (struct pen_visibility_result){.state=PEN_VISIBLE_PENDING};
    memset(job,0,sizeof(*job));job->active=true;job->map.prime=-1;
    job->started_us=micros();job->profiling=out!=NULL;
    if(scene){job->scene=*scene;job->has_scene=true;}
    struct pen_visibility_profile *profile=out?&job->profile:NULL;
    enum pen_visibility_state state=snapshot_profiled(guard,&job->before,profile);
    if(state!=PEN_VISIBLE_CLEAR)return finish_pending(guard,state,out);
    if(!job->started_us || !mapping_open(guard,job->before.value[FB],&job->map,profile))
        return finish_pending(guard,PEN_VISIBLE_IO_ERROR,out);
    uint64_t begin=profile_start(profile);
    struct dma_buf_sync sync={.flags=DMA_BUF_SYNC_START|DMA_BUF_SYNC_READ};
    int status=ioctl(job->map.prime,DMA_BUF_IOCTL_SYNC,&sync);
    profile_end(profile,PEN_VIS_SYNC_START,begin);
    if(status)return finish_pending(guard,PEN_VISIBLE_IO_ERROR,out);
    job->synced=true;
    begin=profile_start(profile);
    if(guard->gpu.owner) {
        if(!job->map.linear || guard->gpu_sequence==UINT64_MAX)return finish_pending(guard,PEN_VISIBLE_UNSUPPORTED,out);
        const struct pen_kms *kms=guard->kms;
        struct pen_alpha_request request={.magic=PEN_ALPHA_MAGIC,.version=PEN_ALPHA_VERSION,
            .sequence=++guard->gpu_sequence,.width=kms->mode.hdisplay,.height=kms->mode.vdisplay,
            .pitch=job->map.pitch,.offset=job->map.offset,.format=PEN_COPY_FORMAT,.x=kms->x,.y=kms->y,.w=kms->width,.h=kms->height};
        if(scene && scene->state==PEN_HOST_CLEAR && scene->opacity_count==1) {
            request.skip_x=scene->reserved[0].x;request.skip_y=scene->reserved[0].y;
            request.skip_w=scene->reserved[0].width;request.skip_h=scene->reserved[0].height;
        }
        uint64_t now=micros();
        if(!now || now<guard->gpu_last || now>UINT64_MAX/1000-200000)return finish_pending(guard,PEN_VISIBLE_IO_ERROR,out);
        guard->gpu_last=now;
        uint64_t budget=guard->gpu_sequence==1?200000:30000;
        guard->gpu_deadline=(now+budget)*1000;
        guard->gpu_resource_deadline=(now+(guard->gpu_sequence==1?200000:100000))*1000;
        guard->gpu_draining=false;
        int state=guard->gpu.api->begin(guard->gpu.owner,job->map.prime,&request);
        profile_end(profile,PEN_VIS_SCAN,begin);
        if(state!=PEN_GPU_READ_PENDING && state!=PEN_GPU_READ_ERROR) {fputs("Pen GPU reader: submit completion unknown\n",stderr);_exit(96);}
        if(state!=PEN_GPU_READ_PENDING)return finish_pending(guard,PEN_VISIBLE_IO_ERROR,out);
        return (struct pen_visibility_result){.state=PEN_VISIBLE_PENDING};
    }
    if(guard->alpha){
        if(!job->map.linear)return finish_pending(guard,PEN_VISIBLE_UNSUPPORTED,out);
        const struct pen_kms *kms=guard->kms;
        struct pen_alpha_request request={.width=kms->mode.hdisplay,.height=kms->mode.vdisplay,
            .pitch=job->map.pitch,.offset=job->map.offset,.format=PEN_COPY_FORMAT,
            .x=kms->x,.y=kms->y,.w=kms->width,.h=kms->height};
        if(scene && scene->state==PEN_HOST_CLEAR && scene->opacity_count==1){
            request.skip_x=scene->reserved[0].x;request.skip_y=scene->reserved[0].y;
            request.skip_w=scene->reserved[0].width;request.skip_h=scene->reserved[0].height;
        }
        enum pen_copy_outcome outcome=pen_copy_client_submit_alpha(guard->alpha,job->map.prime,&request);
        profile_end(profile,PEN_VIS_SCAN,begin);
        return pending_outcome(guard,outcome,out);
    }
    if(!job->map.linear || job->map.offset){
        profile_end(profile,PEN_VIS_SCAN,begin);return finish_pending(guard,PEN_VISIBLE_UNSUPPORTED,out);
    }
    enum pen_copy_outcome outcome=pen_visibility_copy_submit(guard->copy,job->map.prime,job->map.pitch);
    profile_end(profile,PEN_VIS_SCAN,begin);
    return pending_outcome(guard,outcome,out);
}
struct pen_visibility_result pen_visibility_complete(struct pen_visibility *guard,struct pen_visibility_profile *out)
{
    if(out)memset(out,0,sizeof(*out));
    if(!guard || !guard->job.active)return (struct pen_visibility_result){.state=PEN_VISIBLE_IO_ERROR};
    struct pending_read *job=&guard->job;
    struct pen_visibility_profile *profile=job->profiling?&job->profile:NULL;
    if(guard->gpu.owner) {
        uint64_t begin=profile_start(profile),now=micros();
        if(!now || now<guard->gpu_last || now>UINT64_MAX/1000) {fputs("Pen GPU reader: invalid completion clock\n",stderr);_exit(96);}
        guard->gpu_last=now;
        bool covered=false;int state=guard->gpu.api->complete(guard->gpu.owner,guard->gpu_sequence,&covered);
        profile_end(profile,PEN_VIS_SCAN,begin);
        if(state!=PEN_GPU_READ_PENDING && state!=PEN_GPU_READ_READY && state!=PEN_GPU_READ_ERROR) {fputs("Pen GPU reader: fence/resource completion unknown\n",stderr);_exit(96);}
        uint64_t ended=micros();
        if(!ended || ended<now || ended>UINT64_MAX/1000) {fputs("Pen GPU reader: invalid result clock\n",stderr);_exit(96);}
        guard->gpu_last=ended;
        bool expired=ended*1000>=guard->gpu_deadline;
        if(state==PEN_GPU_READ_PENDING) {
            if(ended*1000>=guard->gpu_resource_deadline) {fputs("Pen GPU reader: resource deadline exceeded\n",stderr);_exit(96);}
            if(expired)guard->gpu_draining=true;
            return (struct pen_visibility_result){.state=PEN_VISIBLE_PENDING};
        }
        if(state!=PEN_GPU_READ_READY)return finish_pending(guard,PEN_VISIBLE_IO_ERROR,out);
        struct pen_visibility_result result=finish_pending(guard,expired?PEN_VISIBLE_CHANGED:covered?PEN_VISIBLE_COVERED:PEN_VISIBLE_CLEAR,out);
        if(expired){result.recheck=result.state==PEN_VISIBLE_CHANGED;result.state=PEN_VISIBLE_IO_ERROR;}
        return result;
    }
    if(guard->alpha){
        struct pen_alpha_reply reply;
        uint64_t begin=profile_start(profile);
        enum pen_copy_outcome outcome=pen_copy_client_complete_alpha(guard->alpha,&reply);
        profile_end(profile,PEN_VIS_SCAN,begin);
        if(outcome!=PEN_COPY_READY){
            struct pen_visibility_result result=pending_outcome(guard,outcome,out);
            const struct pen_alpha_observation *row=pen_copy_client_alpha_observation(guard->alpha);
            if(outcome==PEN_COPY_EXPIRED && row){result.alpha_observed=true;result.alpha=*row;}
            return result;
        }
        if(guard->alpha_reads==UINT64_MAX || guard->alpha_ns>UINT64_MAX-reply.scan_ns)
            return finish_pending(guard,PEN_VISIBLE_IO_ERROR,out);
        ++guard->alpha_reads;guard->alpha_ns+=reply.scan_ns;
        if(reply.scan_ns>guard->alpha_max_ns)guard->alpha_max_ns=reply.scan_ns;
        struct pen_visibility_result result=finish_pending(guard,reply.covered?PEN_VISIBLE_COVERED:PEN_VISIBLE_CLEAR,out);
        const struct pen_alpha_observation *row=pen_copy_client_alpha_observation(guard->alpha);
        if(row){result.alpha_observed=true;result.alpha=*row;}
        return result;
    }
    const uint8_t *pixels=NULL;uint32_t pitch=0;
    uint64_t begin=profile_start(profile);
    enum pen_copy_outcome outcome=pen_visibility_copy_complete(guard->copy,&pixels,&pitch);
    if(outcome!=PEN_COPY_READY){
        profile_end(profile,PEN_VIS_SCAN,begin);
        struct pen_visibility_result result=pending_outcome(guard,outcome,out);
        result.copy_observed=outcome==PEN_COPY_EXPIRED;
        return result;
    }
    enum pen_visibility_state state=scan_alpha(guard->kms,pixels,pitch,job->has_scene?&job->scene:NULL);
    if(!pen_visibility_copy_end(guard->copy))state=PEN_VISIBLE_IO_ERROR;
    profile_end(profile,PEN_VIS_SCAN,begin);
    struct pen_visibility_result result=finish_pending(guard,state,out);result.copy_observed=true;return result;
}

struct pen_visibility_result pen_visibility_read_profiled(struct pen_visibility *guard, const struct pen_host_scene *scene,
    struct pen_visibility_profile *profile)
{
    uint64_t started = micros();
    struct pen_visibility_result result = { .state = PEN_VISIBLE_IO_ERROR };
    struct mapping map = { .prime = -1 };
    if (profile) memset(profile, 0, sizeof(*profile));
    if (!guard || guard->job.active || guard->alpha || guard->gpu.owner) return result;
    struct plane before, after;
    result.state = snapshot_profiled(guard, &before, profile);
    if (result.state != PEN_VISIBLE_CLEAR) goto done;
    result.fb = before.value[FB];
    /* Do not cache by FB_ID: the framework may destroy/reuse that numeric ID. */
    if (!mapping_open(guard, result.fb, &map, profile)) { result.state = PEN_VISIBLE_UNSUPPORTED; goto done; }
    struct dma_buf_sync sync = { .flags = DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ };
    uint64_t begin = profile_start(profile);
    int status = ioctl(map.prime, DMA_BUF_IOCTL_SYNC, &sync);
    profile_end(profile, PEN_VIS_SYNC_START, begin);
    if (status) { result.state = PEN_VISIBLE_IO_ERROR; goto done; }
    const struct pen_kms *kms = guard->kms;
    struct rusage faults_before, faults_after;
    bool faults = profile && !getrusage(RUSAGE_THREAD, &faults_before);
    begin = profile_start(profile);
    const uint8_t *pixels=map.pixels+map.offset;uint32_t pitch=map.pitch;bool copied=false;
    if(guard->copy && map.linear && !map.offset){
        const uint8_t *target=NULL;uint32_t target_pitch=0;
        enum pen_copy_outcome outcome=pen_visibility_copy_begin(guard->copy,map.prime,map.pitch,&target,&target_pitch);
        if(outcome!=PEN_COPY_READY){result.state=PEN_VISIBLE_IO_ERROR;goto end_sync;}
        pixels=target;pitch=target_pitch;copied=true;result.copy_observed=true;
    }else if(guard->copy){result.state=PEN_VISIBLE_UNSUPPORTED;goto end_sync;}
    result.state=scan_alpha(kms,pixels,pitch,scene);
end_sync:
    if(copied && !pen_visibility_copy_end(guard->copy))result.state=PEN_VISIBLE_IO_ERROR;
    profile_end(profile, PEN_VIS_SCAN, begin);
    if (faults && !getrusage(RUSAGE_THREAD, &faults_after) &&
        faults_after.ru_minflt >= faults_before.ru_minflt && faults_after.ru_majflt >= faults_before.ru_majflt) {
        profile->faults_valid = true;
        profile->minor_faults = faults_after.ru_minflt - faults_before.ru_minflt;
        profile->major_faults = faults_after.ru_majflt - faults_before.ru_majflt;
    }
    sync.flags = DMA_BUF_SYNC_END | DMA_BUF_SYNC_READ;
    begin = profile_start(profile);
    status = ioctl(map.prime, DMA_BUF_IOCTL_SYNC, &sync);
    profile_end(profile, PEN_VIS_SYNC_END, begin);
    if (status) result.state = PEN_VISIBLE_IO_ERROR;
    if (result.state != PEN_VISIBLE_CLEAR) goto done;
    result.state = snapshot_profiled(guard, &after, profile);
    if (result.state == PEN_VISIBLE_CLEAR && memcmp(&before, &after, sizeof(before))) result.state = PEN_VISIBLE_CHANGED;
    if(result.state==PEN_VISIBLE_CLEAR){
        if(!same_object(guard,&map,profile))result.state=PEN_VISIBLE_CHANGED;
    }
done:
    close_profiled(&map, profile);
    uint64_t ended = micros();
    if (started && ended >= started) result.elapsed_us = ended - started;
    else if (profile) ++profile->clock_errors;
    return result;
}

struct pen_visibility_result pen_visibility_read_scene(struct pen_visibility *guard, const struct pen_host_scene *scene)
{
    return pen_visibility_read_profiled(guard, scene, NULL);
}

struct pen_visibility_result pen_visibility_read(struct pen_visibility *guard)
{
    return pen_visibility_read_scene(guard, NULL);
}

const char *pen_visibility_name(enum pen_visibility_state state)
{
    static const char *const values[] = { "clear", "covered", "changed", "unsupported", "io-error", "pending" };
    return (unsigned)state < sizeof(values) / sizeof(values[0]) ? values[state] : "unknown";
}
