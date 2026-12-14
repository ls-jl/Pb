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
 * AGPL section 7, Covered Pb Code only: LICENSES/Pb-Mali-Linking-Exception-1.0.txt
 * Uses Weston's windowed-output ABI for configuration, but presents to KMS.
 * No DRM launcher, VT, udev seat enumeration or primary-plane state is used.
 */
#define _GNU_SOURCE
#include "pen-kms.h"
#include "../shared/pen-drm-device.h"
#include "../shared/pen-plane-release.h"
#include "../shared/pen-display-lease.h"
#include "pen-fence.h"
#include "pen-acquire-fences.h"
#include "pen-source-sync-trace.h"
#include "pen-capture.h"
#include "pen-frame-metrics.h"
#include "pen-frame-trace.h"
#include "pen-presentation.h"
#include "pen-repaint-window.h"
#include "pen-input.h"
#include "pen-rotation.h"
#ifdef PEN_RGA_OUTPUT_TRIAL
#include "pen-rga-output.h"
#include "libweston-internal.h"
#endif
#include <errno.h>
#include <fcntl.h>
#include <gbm.h>
#include <limits.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/inotify.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>
#include <drm_fourcc.h>
#include <xf86drm.h>
#include <libweston/backend-headless.h>
#include <libweston/windowed-output-api.h>
#include "pixman-renderer.h"
#include "pen-output-fence.h"
#include "renderer-gl/gl-renderer.h"
#include "linux-dmabuf.h"
#include "pen-weston-feedback.h"
#include "pen-parent.h"
#include "../shared/pen-parent-wire.h"

/* Protocol setup is exported by the pinned libweston-10. */
int linux_dmabuf_setup(struct weston_compositor *compositor);
int linux_explicit_synchronization_setup(struct weston_compositor *compositor);

#define container_of(ptr, type, member) ((type *)((char *)(ptr) - offsetof(type, member)))

struct pen_frame {
    uint32_t fb, handle, pitch;
#ifdef PEN_RGA_OUTPUT_TRIAL
    int dma_fd;
#endif
    size_t bytes;
    void *map;
    pixman_image_t *image;
    struct gbm_bo *bo;
};
struct pen_parent_frame {
    struct pen_frame frame;
    bool used,presented,released,cpu;
};

struct pen_backend {
    struct weston_backend base;
    struct weston_compositor *compositor;
    struct pen_kms kms;
    struct gbm_device *gbm;
    struct gl_renderer_interface *gl;
    bool use_gl, output_created, retain_scanout, kernel_clock, sequence_disabled;
    struct pen_input *input;
    struct pen_output *output;
    int display_dir;
    uint32_t generation;
    struct pen_touch_lease display_lease;
    struct wl_event_source *display_timer;
    bool display_allowed;
    unsigned display_reason;
    struct pen_parent *parent;
    bool parent_mode;
    uint32_t parent_last_fb;
#ifdef PEN_RGA_OUTPUT_TRIAL
    bool rga_enabled;
    struct pen_rga_output rga;
#endif
};

struct pen_output {
    struct weston_output base;
    struct weston_mode mode;
    struct pen_frame cpu[3], gpu, pending;
    struct pen_rotation *rotation;
    uint32_t geometry_epoch;
    struct gbm_surface *surface;
    struct wl_event_source *finish_timer, *finish_idle, *refresh_source;
    int refresh_dir, refresh_watch;
    bool prefer_60hz;
    bool frame_invalid;
    struct wl_event_source *kms_source,*kms_timer;
    struct pen_frame *kms_frame;
    uint64_t kms_started;
    struct pen_frame *parent_frame;
    struct pen_parent_frame parent_leases[3],*parent_active;
    uint64_t parent_started;
    struct wl_event_source *fence_source, *fence_timer;
    int fence_fd;
    struct pen_acquire_fences acquire_fences;
    struct timespec presented;
    struct pen_presentation_clock presentation;
    struct pen_frame_metrics metrics;
    struct pen_frame_trace *trace;
    bool renderer_initialized, gpu_fault, gl_damage_initialized, output_fence_fallback;
    bool output_fence_checked, output_fence_eligible;
    struct pen_output_fence_api output_fence_api;
    uint64_t gl_full_frames, gl_damage_frames;
    int capture_server, capture_client;
    uint32_t capture_serial;
    bool capturing, capture_deferred;
    struct wl_event_source *capture_source, *capture_client_source, *capture_timer;
#ifdef PEN_RGA_OUTPUT_TRIAL
    struct pen_rga_source source;
    uint64_t rga_frames, gl_frames, rga_copy_ns, rga_unsupported;
#endif
};

static void capture_close(struct pen_output *output);
static int display_refresh(void *data);

static uint64_t monotonic_ns(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now)) return 0;
    return (uint64_t)now.tv_sec * 1000000000u + now.tv_nsec;
}

static struct pen_backend *backend(struct weston_compositor *c)
{
    return container_of(c->backend, struct pen_backend, base);
}

static void trace_client_commit(struct weston_compositor *c, int32_t width, int32_t height)
{
    if (!c->backend) return;
    struct pen_output *output = backend(c)->output;
    if (!output || !output->trace || !output->trace->active ||
        width != output->base.width || height != output->base.height) return;
    pen_trace_client(output->trace, monotonic_ns());
}

static void trace_source_commit(struct weston_compositor *c, struct weston_surface *s, struct weston_view *view)
{
    if (!c->backend) return;
    struct pen_output *output = backend(c)->output;
    struct pen_frame_trace *trace = output ? output->trace : NULL;
    if (!trace || !trace->active || trace->source_samples >= 3) return;
    unsigned phase;
    if (!pen_trace_sample_phase(trace, trace->client_ns, trace->source_sample_mask, &phase)) return;
    if (!s || !view || view->surface != s || s->width != output->base.width ||
        s->height != output->base.height || !trace->client_serial) return;
    ++trace->source_samples;
    trace->source_sample_mask |= 1u << phase;
    const struct weston_buffer *buffer = s->buffer_ref.buffer;
    bool resource = buffer && buffer->resource;
    bool shm = resource && wl_shm_buffer_get(buffer->resource);
    const struct linux_dmabuf_buffer *dmabuf = resource ? linux_dmabuf_buffer_get(buffer->resource) : NULL;
    bool layout = dmabuf && dmabuf->attributes.n_planes >= 1 && dmabuf->attributes.n_planes <= MAX_DMABUF_PLANES;
    const struct dmabuf_attributes *attrs = layout ? &dmabuf->attributes : NULL;
    pixman_box32_t bounds = { 0, 0, s->width, s->height };
    bool opaque_full = pixman_region32_contains_rectangle(&s->opaque, &bounds) == PIXMAN_REGION_IN;
    struct pen_source_sync_observation sync = pen_source_sync_observe(s->acquire_fence_fd);
    /* Scalar metadata only: no FD duplication, waiting, mapping or retention.
     * Kernel query success does not prove consumer completion or ownership. */
    weston_log("Pen source sample: client=%llu surface=%dx%d buffer=%dx%d resource=%d shm=%d layout=%s acquire=%d scale=%d buffer_transform=%u viewport_source=%d viewport_destination=%dx%d opaque=%d view=%.3f,%.3f alpha=%.3f view_transform=%d phase=%u elapsed_ns=%llu dmabuf=%d planes=%d format=%u flags=%u stride0=%u offset0=%u modifier0=%llu dmabuf_size=%dx%d opaque_full=%d acquire_queried=%d acquire_status=%d acquire_fences=%u acquire_errno=%d release_ref=%d buffer_busy=%u\n",
        (unsigned long long)trace->client_serial, s->width, s->height,
        buffer ? buffer->width : 0, buffer ? buffer->height : 0, resource, shm, attrs ? "attributes" : "unknown",
        s->acquire_fence_fd >= 0, s->buffer_viewport.buffer.scale,
        s->buffer_viewport.buffer.transform,
        s->buffer_viewport.buffer.src_width != wl_fixed_from_int(-1),
        s->buffer_viewport.surface.width, s->buffer_viewport.surface.height,
        s->is_opaque, view->geometry.x, view->geometry.y, view->alpha, view->transform.enabled,
        phase, (unsigned long long)(trace->client_ns - trace->started_ns), dmabuf != NULL,
        dmabuf ? dmabuf->attributes.n_planes : 0, attrs ? attrs->format : 0, attrs ? attrs->flags : 0,
        attrs ? attrs->stride[0] : 0, attrs ? attrs->offset[0] : 0,
        (unsigned long long)(attrs ? attrs->modifier[0] : 0),
        attrs ? attrs->width : 0, attrs ? attrs->height : 0, opaque_full,
        sync.queried, sync.status, sync.fences, sync.error,
        s->buffer_release_ref.buffer_release != NULL, buffer ? buffer->busy_count : 0);
}

static void trace_scene(struct pen_output *output)
{
    struct pen_frame_trace *trace = output->trace;
    if (!trace || !trace->active || trace->scene_samples >= 3 || output->base.id >= 32) return;
    const struct pen_frame_timing *timing = pen_trace_current(trace);
    unsigned phase;
    if (!timing || !pen_trace_sample_phase(trace, timing->repaint_ns, trace->scene_sample_mask, &phase)) return;
    ++trace->scene_samples;
    trace->scene_sample_mask |= 1u << phase;
    struct weston_paint_node *node;
    unsigned visible = 0, primary = 0;
    wl_list_for_each(node, &output->base.paint_node_z_order_list, z_order_link) {
        if (!(node->view->output_mask & (1u << output->base.id))) continue;
        ++visible;
        primary += node->view->plane == &output->base.compositor->primary_plane;
    }
    weston_log("Pen scene sample: frame=%llu client=%llu output=%dx%d transform=%u visible=%u primary=%u phase=%u elapsed_ns=%llu\n",
        (unsigned long long)(timing ? timing->serial : 0),
        (unsigned long long)(timing ? timing->client_serial : 0), output->base.width,
        output->base.height, output->base.transform, visible, primary, phase,
        (unsigned long long)(timing->repaint_ns - trace->started_ns));
}

static int env_number(const char *name, int minimum, int maximum, int *result)
{
    const char *value = getenv(name);
    char *end;
    if (!value || !*value) { errno = EINVAL; return -1; }
    errno = 0;
    long number = strtol(value, &end, 10);
    if (errno || *end || number < minimum || number > maximum) { errno = EINVAL; return -1; }
    *result = (int)number;
    return 0;
}

static void frame_free(struct pen_output *output, struct pen_frame *frame)
{
    struct pen_backend *b = backend(output->base.compositor);
    if (frame->fb && frame->fb == b->kms.current_fb) return;
    if (frame->image) pixman_image_unref(frame->image);
    if (frame->map) munmap(frame->map, frame->bytes);
    if (frame->fb) drmModeRmFB(b->kms.fd, frame->fb);
    if (frame->bo) gbm_surface_release_buffer(output->surface, frame->bo);
#ifdef PEN_RGA_OUTPUT_TRIAL
    if (frame->handle && frame->dma_fd >= 0) close(frame->dma_fd);
#endif
    if (frame->handle) {
        struct drm_mode_destroy_dumb destroy = { .handle = frame->handle };
        drmIoctl(b->kms.fd, DRM_IOCTL_MODE_DESTROY_DUMB, &destroy);
    }
    memset(frame, 0, sizeof(*frame));
}

static int frame_create(struct pen_output *output, struct pen_frame *frame)
{
    struct pen_backend *b = backend(output->base.compositor);
#ifdef PEN_RGA_OUTPUT_TRIAL
    frame->dma_fd=-1;
#endif
    struct drm_mode_create_dumb create = {
        .width = b->kms.width, .height = b->kms.height, .bpp = 32
    };
    if (drmIoctl(b->kms.fd, DRM_IOCTL_MODE_CREATE_DUMB, &create)) return -1;
    frame->handle = create.handle;
    frame->bytes = create.size;
    frame->pitch = create.pitch;
    uint32_t handles[4] = { create.handle }, pitches[4] = { create.pitch }, offsets[4] = { 0 };
    if (drmModeAddFB2(b->kms.fd, create.width, create.height, b->kms.format,
                      handles, pitches, offsets, &frame->fb, 0)) goto fail;
#ifdef PEN_RGA_OUTPUT_TRIAL
    if (b->rga_enabled) {
        if (drmPrimeHandleToFD(b->kms.fd,create.handle,DRM_CLOEXEC|DRM_RDWR,&frame->dma_fd)) goto fail;
        /* Device-to-device output is never CPU mapped or modified. */
        return 0;
    }
#endif
    struct drm_mode_map_dumb map = { .handle = create.handle };
    if (drmIoctl(b->kms.fd, DRM_IOCTL_MODE_MAP_DUMB, &map)) goto fail;
    frame->map = mmap(NULL, frame->bytes, PROT_READ | PROT_WRITE, MAP_SHARED, b->kms.fd, map.offset);
    if (frame->map == MAP_FAILED) { frame->map = NULL; goto fail; }
    memset(frame->map, 0, frame->bytes);
    frame->image = pixman_image_create_bits(b->kms.format == DRM_FORMAT_XRGB8888
        ? PIXMAN_x8r8g8b8 : PIXMAN_a8r8g8b8, create.width, create.height,
        frame->map, create.pitch);
    if (!frame->image) goto fail;
    return 0;
fail:
    frame_free(output, frame);
    return -1;
}

static int gpu_prepare_failed(unsigned stage)
{
    int error = errno;
    weston_log("Pen GPU op=prepare stage=%u errno=%d\n", stage, error);
    errno = error;
    return -1;
}

static int frame_from_gbm(struct pen_output *output, struct pen_frame *frame)
{
    struct pen_backend *b = backend(output->base.compositor);
    errno = 0;
    frame->bo = gbm_surface_lock_front_buffer(output->surface);
    if (!frame->bo) return gpu_prepare_failed(1);
    if (gbm_bo_get_width(frame->bo) != (uint32_t)b->kms.width ||
        gbm_bo_get_height(frame->bo) != (uint32_t)b->kms.height ||
        gbm_bo_get_format(frame->bo) != b->kms.format || gbm_bo_get_plane_count(frame->bo) != 1) {
        errno = EPROTO;
        return gpu_prepare_failed(2);
    }
    uint32_t handles[4] = { gbm_bo_get_handle(frame->bo).u32 };
    uint32_t pitches[4] = { gbm_bo_get_stride_for_plane(frame->bo, 0) };
    uint32_t offsets[4] = { gbm_bo_get_offset(frame->bo, 0) };
    frame->pitch=pitches[0];
    uint64_t modifier = gbm_bo_get_modifier(frame->bo);
    if (modifier != DRM_FORMAT_MOD_INVALID && modifier != DRM_FORMAT_MOD_LINEAR) {
        errno = ENOTSUP;
        return gpu_prepare_failed(3);
    }
    if (drmModeAddFB2(b->kms.fd, b->kms.width, b->kms.height, b->kms.format,
                      handles, pitches, offsets, &frame->fb, 0)) return gpu_prepare_failed(4);
    return 0;
}

static int finish_frame(void *data)
{
    struct pen_output *output = data;
    struct pen_backend *b=backend(output->base.compositor);
    /* A blocking CPU commit happens inside core's repaint callback. Advance
     * rotation here, after core clears repaint_needed, so animation damage
     * survives and schedules the next frame even for a static document. */
    if(!b->use_gl && !b->parent_mode && !output->frame_invalid)
        pen_rotation_presented(output->rotation,output->geometry_epoch);
    if (pen_trace_current(output->trace)) pen_trace_finish(output->trace, monotonic_ns());
    if(output->frame_invalid)
        weston_presentation_feedback_discard_list(&output->base.feedback_list);
    weston_output_finish_frame(&output->base, &output->presented,
        output->frame_invalid?WP_PRESENTATION_FEEDBACK_INVALID:0);
    return 1;
}

static void finish_frame_idle(void *data)
{
    struct pen_output *output = data;
    output->finish_idle = NULL;
    finish_frame(output);
}

static void refresh_preference(struct pen_output *output)
{
    if (output->refresh_dir < 0) return;
    int fd = openat(output->refresh_dir, "prefer-60hz", O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    if (fd < 0) return;
    char value = '\0';
    struct stat st;
    if (!fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_uid==geteuid() &&
        (st.st_mode&0777)==0600 && st.st_size==1 && read(fd,&value,1)==1 &&
        (value=='0' || value=='1'))
        output->prefer_60hz = value=='1';
    close(fd);
}

static int refresh_changed(int fd,uint32_t mask,void *data)
{
    struct pen_output *output = data;
    if(mask&(WL_EVENT_ERROR|WL_EVENT_HANGUP)) {
        wl_event_source_remove(output->refresh_source);
        output->refresh_source=NULL;
        close(output->refresh_watch);
        output->refresh_watch=-1;
        return 0;
    }
    char records[4096];
    for(unsigned i=0;i<4 && read(fd,records,sizeof(records))>0;++i){}
    refresh_preference(output);
    return 0;
}

static void refresh_setup(struct pen_output *output)
{
    const char *directory=getenv("XDG_RUNTIME_DIR");
    if(!directory || directory[0]!='/')return;
    int fd=open(directory,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    struct stat st;
    if(fd<0)return;
    if(fstat(fd,&st) || st.st_uid!=geteuid() || (st.st_mode&0777)!=0700){close(fd);return;}
    output->refresh_dir=fd;
    refresh_preference(output);
    int status=openat(fd,"display-rate-millihz",O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if(status>=0) {
        int32_t rate=pen_active_refresh_millihz(&backend(output->base.compositor)->kms.mode);
        char value[16];
        int length=snprintf(value,sizeof(value),"%d",rate);
        if(length<1 || length>=(int)sizeof(value) || write(status,value,(size_t)length)!=length)
            unlinkat(fd,"display-rate-millihz",0);
        close(status);
    }
    output->refresh_watch=inotify_init1(IN_NONBLOCK|IN_CLOEXEC);
    if(output->refresh_watch<0)return;
    if(inotify_add_watch(output->refresh_watch,directory,IN_MOVED_TO|IN_CLOSE_WRITE)>=0)
        output->refresh_source=wl_event_loop_add_fd(
            wl_display_get_event_loop(output->base.compositor->wl_display),
            output->refresh_watch,WL_EVENT_READABLE,refresh_changed,output);
    if(!output->refresh_source){close(output->refresh_watch);output->refresh_watch=-1;}
}

static bool use_60hz_pacing(struct pen_output *output)
{
    return output->prefer_60hz &&
        pen_refresh_60_supported(pen_active_refresh_millihz(&backend(output->base.compositor)->kms.mode));
}

static int start_repaint(struct weston_output *base)
{
    struct pen_output *output = container_of(base, struct pen_output, base);
    struct timespec now;
    struct pen_backend *b=backend(base->compositor);
    uint64_t selected, sequence=0, stamp=0;
    bool anchored=use_60hz_pacing(output) && b->kernel_clock && !b->sequence_disabled &&
        !drmCrtcGetSequence(b->kms.fd,b->kms.crtc,&sequence,&stamp);
    weston_compositor_read_presentation_clock(base->compositor, &now);
    // Seed a new repaint loop from the current physical vblank if available,
    // but keep INVALID because no frame has been submitted.
    if (pen_presentation_select(&output->presentation, anchored, sequence, stamp,
            (uint64_t)now.tv_sec * 1000000000u + now.tv_nsec,
            UINT64_C(2000000000000)/(uint32_t)output->mode.refresh, 0, &selected) == PEN_PRESENTATION_ERROR)
        return -1;
    now.tv_sec=selected/1000000000u;now.tv_nsec=selected%1000000000u;
    weston_output_finish_frame(base, &now, WP_PRESENTATION_FEEDBACK_INVALID);
    return 0;
}

static void cancel_fence_sources(struct pen_output *output)
{
    if (output->fence_source) { wl_event_source_remove(output->fence_source); output->fence_source = NULL; }
    if (output->fence_timer) { wl_event_source_remove(output->fence_timer); output->fence_timer = NULL; }
    if (output->fence_fd >= 0) { close(output->fence_fd); output->fence_fd = -1; }
    pen_acquire_fences_clear(&output->acquire_fences);
}

static void presentation_failed(struct pen_output *output)
{
    int error = errno;
    output->gpu_fault = backend(output->base.compositor)->use_gl;
    cancel_fence_sources(output);
    weston_log("Pen GPU op=present stage=0 errno=%d\n", error);
    weston_log("Pen cooperative presentation failed; retaining owned FB until shutdown: %s\n", strerror(error));
    errno = error;
    weston_compositor_exit_with_code(output->base.compositor, 93);
}

static void log_kms_failure(const struct pen_kms *kms, const char *operation)
{
    int error = errno;
    weston_log("Pen KMS failure: op=%s stage=%s errno=%d plane=%u expected_fb=%u expected_crtc=%u observed=%d observed_fb=%llu observed_crtc=%llu\n",
        operation, kms->failure_stage ? kms->failure_stage : "unknown", error,
        kms->plane, kms->current_fb, kms->current_fb ? kms->crtc : 0, kms->observed_plane,
        (unsigned long long)kms->observed_fb, (unsigned long long)kms->observed_crtc);
    errno = error;
}

static int complete_present(struct pen_output *output, struct pen_frame *frame,uint64_t commit_started,bool visible)
{
    struct weston_output *base = &output->base;
    struct pen_backend *b = backend(base->compositor);
    struct pen_frame_timing *timing = pen_trace_current(output->trace);
    output->frame_invalid=!visible;
    uint64_t committed = monotonic_ns();
    if (timing) timing->atomic_done_ns = committed;
    if(visible)pen_frame_record(&output->metrics, commit_started, committed);
    if (b->use_gl) {
        frame_free(output, &output->gpu);
        if (frame->bo) {
            output->gpu = *frame;
            memset(frame, 0, sizeof(*frame));
        }
    }
    if(!visible) {
        weston_compositor_read_presentation_clock(base->compositor,&output->presented);
        int delay=(1000000+output->mode.refresh-1)/output->mode.refresh;
        wl_event_source_timer_update(output->finish_timer,delay);
        return 0;
    }
    if(b->use_gl)pen_rotation_presented(output->rotation,output->geometry_epoch);
#ifdef PEN_RGA_OUTPUT_TRIAL
    uint64_t total=output->rga_frames+output->gl_frames;
    if(b->rga_enabled && (total<=2 || total%120==0))
        weston_log("Pen RGA output: rga=%llu gl=%llu unsupported=%llu copy_avg_ns=%llu fb=%u\n",
            (unsigned long long)output->rga_frames,(unsigned long long)output->gl_frames,
            (unsigned long long)output->rga_unsupported,
            (unsigned long long)(output->rga_frames?output->rga_copy_ns/output->rga_frames:0),frame->fb?frame->fb:b->kms.current_fb);
#endif
    uint64_t sequence = 0, timestamp = 0, selected = 0;
    bool queried = false;
    if (visible && b->kernel_clock && !b->sequence_disabled) {
        queried = !drmCrtcGetSequence(b->kms.fd, b->kms.crtc, &sequence, &timestamp);
        if (!queried) {
            ++output->presentation.query_errors;
            if (errno == ENOSYS || errno == ENOTTY || errno == EOPNOTSUPP) b->sequence_disabled = true;
        }
    }
    struct timespec now;
    weston_compositor_read_presentation_clock(base->compositor, &now);
    uint64_t max_age = UINT64_C(2000000000000) / (uint32_t)output->mode.refresh;
    enum pen_presentation_source source = pen_presentation_select(&output->presentation, queried,
        sequence, timestamp, (uint64_t)now.tv_sec * 1000000000u + now.tv_nsec, max_age, commit_started, &selected);
    if (source == PEN_PRESENTATION_ERROR) { errno = EPROTO; presentation_failed(output); return -1; }
    output->presented.tv_sec = selected / 1000000000u;
    output->presented.tv_nsec = selected % 1000000000u;
    const bool pace60=use_60hz_pacing(output);
    uint64_t frames = output->presentation.hardware_frames + output->presentation.software_frames;
    if (frames <= 2 || frames % 120 == 0)
        weston_log("Pen presentation: source=%s hardware=%llu software=%llu invalid=%llu old=%llu query_errors=%llu nominal_millihz=%d cadence=%s\n",
            source == PEN_PRESENTATION_DRM ? "drm-sequence" : "software",
            (unsigned long long)output->presentation.hardware_frames,
            (unsigned long long)output->presentation.software_frames,
            (unsigned long long)output->presentation.invalid_samples,
            (unsigned long long)output->presentation.old_samples,
            (unsigned long long)output->presentation.query_errors, output->mode.refresh,
            pace60 ? "60hz-priority" : "system");
    // Complete in this event-loop turn after the blocking commit, instead of
    // adding a millisecond timer boundary to each refresh. Never finish inline
    // inside Weston's repaint callback.
    if (pace60)
        output->finish_idle=wl_event_loop_add_idle(
            wl_display_get_event_loop(base->compositor->wl_display),finish_frame_idle,output);
    if (!output->finish_idle) wl_event_source_timer_update(output->finish_timer, 1);
    return 0;
}

static void parent_retire(void *data,void *token)
{
    struct pen_backend *b=data;
    struct pen_parent_frame *lease=token;
    if(!b->output || !lease || !lease->used)return;
    lease->released=true;
    if(lease->presented){if(!lease->cpu)frame_free(b->output,&lease->frame);memset(lease,0,sizeof(*lease));}
}
static void parent_done(void *data,int result,int visible,uint64_t stamp)
{
    struct pen_backend *b=data;
    struct pen_output *output=b->output;
    if(!output)return;
    if(result){presentation_failed(output);return;}
    struct pen_parent_frame *lease=output->parent_active;
    if(!lease){errno=EPROTO;presentation_failed(output);return;}
    output->parent_frame=NULL;output->parent_active=NULL;
    lease->presented=true;if(lease->released)parent_retire(b,lease);
    if(!visible){output->frame_invalid=true;
        weston_compositor_read_presentation_clock(b->compositor,&output->presented);
        wl_event_source_timer_update(output->finish_timer,17);return;}
    const uint64_t now=monotonic_ns();
    if(!stamp || stamp>now || now-stamp>2000000000ULL){errno=EPROTO;presentation_failed(output);return;}
    output->frame_invalid=false;
    output->presented=(struct timespec){.tv_sec=stamp/1000000000ULL,.tv_nsec=stamp%1000000000ULL};
    pen_rotation_presented(output->rotation,output->geometry_epoch);
    pen_frame_record(&output->metrics,output->parent_started,stamp);
    output->finish_idle=wl_event_loop_add_idle(wl_display_get_event_loop(b->compositor->wl_display),finish_frame_idle,output);
    if(!output->finish_idle)wl_event_source_timer_update(output->finish_timer,1);
}

static void cancel_kms_sources(struct pen_output *output)
{
    if(output->kms_source){wl_event_source_remove(output->kms_source);output->kms_source=NULL;}
    if(output->kms_timer){wl_event_source_remove(output->kms_timer);output->kms_timer=NULL;}
}
static int kms_ready(int fd,uint32_t mask,void *data)
{
    (void)fd;
    struct pen_output *output=data;
    struct pen_backend *b=backend(output->base.compositor);
    int status=(mask&(WL_EVENT_ERROR|WL_EVENT_HANGUP))?-1:pen_kms_dispatch(&b->kms);
    if(status<0){cancel_kms_sources(output);presentation_failed(output);return 0;}
    if(status && output->kms_frame) {
        struct pen_frame *frame=output->kms_frame;
        output->kms_frame=NULL;cancel_kms_sources(output);
        complete_present(output,frame,output->kms_started,true);
    }
    return 0;
}
static int kms_timeout(void *data)
{
    struct pen_output *output=data;
    cancel_kms_sources(output);errno=ETIMEDOUT;presentation_failed(output);return 0;
}
static bool display_current(struct pen_backend *b,uint64_t now)
{
    return b->kms.placement==PEN_UNDERLAY ||
        (b->display_allowed && pen_touch_fresh(b->display_lease.observed_ns,now));
}
static int withdraw_scanout(struct pen_backend *b)
{
    pen_input_set_display_visible(b->input,false);
    if(b->parent)return pen_parent_hide(b->parent);
    if(b->kms.current_fb && pen_kms_disable(&b->kms))return -1;
    if(b->output && b->output->kms_frame) {
        struct pen_frame *frame=b->output->kms_frame;
        b->output->kms_frame=NULL;cancel_kms_sources(b->output);
        complete_present(b->output,frame,b->output->kms_started,false);
    }
    return 0;
}
static int present(struct pen_output *output,struct pen_frame *frame)
{
    struct pen_backend *b=backend(output->base.compositor);
    if(!pen_rotation_can_present(output->rotation,output->geometry_epoch)) {
        /* Called only after all source/output fences passed. Retain the old
         * scanout; retire this cancelled candidate, never the live GPU BO. */
        if(frame==&output->pending)frame_free(output,frame);
        output->frame_invalid=true;
        weston_compositor_read_presentation_clock(output->base.compositor,&output->presented);
        wl_event_source_timer_update(output->finish_timer,1);
        return 0;
    }
    uint64_t start=monotonic_ns();
    if(output->kms_frame){errno=EBUSY;presentation_failed(output);return -1;}
    if(!display_current(b,start)) {
        if(display_refresh(b)<0)return -1;
        if(!display_current(b,monotonic_ns())) {
            if(!b->parent_mode)return complete_present(output,frame,start,false);
            if(frame->bo)frame_free(output,frame);
            output->frame_invalid=true;
            weston_compositor_read_presentation_clock(b->compositor,&output->presented);
            wl_event_source_timer_update(output->finish_timer,17);return 0;
        }
    }
    struct pen_frame_timing *timing=pen_trace_current(output->trace);
    if(timing)timing->atomic_begin_ns=start;
    if(b->parent) {
        if(output->parent_frame){errno=EBUSY;presentation_failed(output);return -1;}
        struct pen_parent_frame *lease=NULL;
        for(unsigned i=0;i<3;++i)if(!output->parent_leases[i].used){lease=&output->parent_leases[i];break;}
        if(!lease){errno=ENOBUFS;presentation_failed(output);return -1;}
        int fd=-1;unsigned offset=0;
        if(frame->bo){fd=gbm_bo_get_fd(frame->bo);offset=gbm_bo_get_offset(frame->bo,0);}
        else if(drmPrimeHandleToFD(b->kms.fd,frame->handle,DRM_CLOEXEC|DRM_RDWR,&fd))fd=-1;
        lease->frame=*frame;lease->used=true;lease->cpu=!frame->bo;
        output->parent_frame=&lease->frame;output->parent_active=lease;output->parent_started=start;
        uint32_t key=frame->bo?gbm_bo_get_handle(frame->bo).u32:frame->handle;
        int result=fd<0?-1:pen_parent_submit(b->parent,fd,frame->pitch,offset,output->geometry_epoch,key,lease);
        if(fd>=0)close(fd);
        if(result){output->parent_frame=NULL;output->parent_active=NULL;memset(lease,0,sizeof(*lease));presentation_failed(output);return -1;}
        b->parent_last_fb=frame->fb;
        if(frame->bo)memset(frame,0,sizeof(*frame));
        return 0;
    }
    int result=pen_kms_present(&b->kms,frame->fb,-1);
    if(result<0){
        if(errno==EAGAIN && b->kms.failure_stage && !strcmp(b->kms.failure_stage,"crtc-inactive")) {
            if(withdraw_scanout(b)){log_kms_failure(&b->kms,"withdraw");presentation_failed(output);return -1;}
            b->display_allowed=false;
            return complete_present(output,frame,start,false);
        }
        log_kms_failure(&b->kms,"present");presentation_failed(output);return -1;
    }
    if(b->kms.placement==PEN_UNDERLAY)pen_input_set_display_visible(b->input,true);
    if(!result)return complete_present(output,frame,start,true);
    output->kms_frame=frame;output->kms_started=start;
    struct wl_event_loop *loop=wl_display_get_event_loop(output->base.compositor->wl_display);
    output->kms_source=wl_event_loop_add_fd(loop,b->kms.fd,WL_EVENT_READABLE,kms_ready,output);
    output->kms_timer=wl_event_loop_add_timer(loop,kms_timeout,output);
    if(!output->kms_source || !output->kms_timer || wl_event_source_timer_update(output->kms_timer,100)) {
        cancel_kms_sources(output);presentation_failed(output);return -1;
    }
    return 0;
}

static int display_refresh(void *data)
{
    struct pen_backend *b=data;
    struct pen_display_lease lease={0};
    const char *session=getenv("CHROMIUM_SESSION_ID");
    bool got=b->display_dir>=0 && pen_display_read(b->display_dir,&lease);
    /* A renewal may arrive during the read. Validate against a later clock,
     * not a timestamp captured before the newly published lease existed. */
    uint64_t now=monotonic_ns();
    bool valid=got && now &&
        pen_display_accept(&lease,&b->display_lease,session,b->generation,now);
    if(valid)b->display_lease=lease.focus;
    bool allowed=valid && pen_display_granted(&lease);
    unsigned reason=valid?lease.focus.reason:0;
    if(allowed) {
        int active=pen_kms_display_active(&b->kms);
        if(active<0){log_kms_failure(&b->kms,"monitor");pen_input_set_display_visible(b->input,false);
            if(b->output)presentation_failed(b->output);
            return -1;}
        if(!active){allowed=false;reason=PEN_FOCUS_POWER;}
    }
    if(allowed && !b->display_allowed && !b->parent_mode && pen_kms_resume(&b->kms)) {
        if(errno==EAGAIN && b->kms.failure_stage &&
            (!strcmp(b->kms.failure_stage,"crtc-inactive") || !strcmp(b->kms.failure_stage,"resume-host-pending"))) {
            allowed=false;reason=PEN_FOCUS_POWER;
        } else {
            log_kms_failure(&b->kms,"resume");pen_input_set_display_visible(b->input,false);
            if(b->output)presentation_failed(b->output);
            return -1;
        }
    }
    if(!allowed) {
        if(withdraw_scanout(b)) {
            log_kms_failure(&b->kms,"withdraw");
            b->retain_scanout=true;
            if(b->output)presentation_failed(b->output);
            return -1;
        }
    }
    if(allowed!=b->display_allowed || reason!=b->display_reason) {
        weston_log("Pen display lease: allowed=%d reason=%u generation=%u\n",allowed,
            reason,b->generation);
        b->display_reason=reason;
        b->display_allowed=allowed;
        pen_input_set_display_visible(b->input,allowed);
        if(allowed && b->output && b->output->renderer_initialized)weston_output_damage(&b->output->base);
    }
    pen_input_set_display_visible(b->input,allowed);
    if(b->display_timer)wl_event_source_timer_update(b->display_timer,50);
    return 0;
}

static int fence_timeout(void *data)
{
    errno = ETIMEDOUT;
    presentation_failed(data);
    return 0;
}

static int paint_gl_frame(struct pen_output *output, pixman_region32_t *damage);

static int fence_ready(int fd, uint32_t mask, void *data)
{
    (void)mask;
    struct pen_output *output = data;
    enum pen_fence_state state = pen_fence_state(fd);
    if (state == PEN_FENCE_FAILED) {
        presentation_failed(output);
        return 0;
    }
    if (state != PEN_FENCE_READY) return 0;
    int waiting = -1;
    state = pen_acquire_fences_check(&output->acquire_fences, &waiting);
    if (state == PEN_FENCE_FAILED) { presentation_failed(output); return 0; }
    if (state == PEN_FENCE_WAITING) {
        int next = fcntl(waiting, F_DUPFD_CLOEXEC, 3);
        if (next < 0) { presentation_failed(output); return 0; }
        wl_event_source_remove(output->fence_source);
        close(output->fence_fd);
        output->fence_fd = next;
        output->fence_source = wl_event_loop_add_fd(
            wl_display_get_event_loop(output->base.compositor->wl_display),
            next, WL_EVENT_READABLE, fence_ready, output);
        if (!output->fence_source) presentation_failed(output);
        /* Keep the original deadline: changing source fences never buys
         * another two seconds or repeatedly polls a readable output fence. */
        return 0;
    }
    struct pen_frame_timing *timing = pen_trace_current(output->trace);
    if (timing) timing->fence_ready_ns = monotonic_ns();
    cancel_fence_sources(output);
#ifdef PEN_RGA_OUTPUT_TRIAL
    struct pen_backend *b=backend(output->base.compositor);
    if(output->source.state==PEN_RGA_HELD) {
        if(!output->source.buffer.buffer || !output->source.release.buffer_release) {
            if(!pen_rga_source_discard_ready(&output->source)){presentation_failed(output);return 0;}
            weston_output_finish_frame(&output->base,NULL,WP_PRESENTATION_FEEDBACK_INVALID);
            weston_output_damage(&output->base);return 0;
        }
        if(!output->cpu[0].fb && (frame_create(output,&output->cpu[0]) || frame_create(output,&output->cpu[1]))) {
            presentation_failed(output);return 0;
        }
        unsigned slot=output->cpu[0].fb==b->kms.current_fb?1:0;
        struct pen_frame *target=&output->cpu[slot];
        uint64_t start=monotonic_ns();
        enum pen_rga_copy_result copied=pen_rga_output_copy(&b->rga,&output->source,slot,target->dma_fd,
            b->kms.width,b->kms.height,target->pitch,b->kms.format,output->base.transform);
        if(copied==PEN_RGA_COPY_UNSUPPORTED) {
            ++output->rga_unsupported;
            if(!pen_rga_source_discard_ready(&output->source) || paint_gl_frame(output,NULL))presentation_failed(output);
        } else if(copied==PEN_RGA_COPY_OK) {
            ++output->rga_frames;output->rga_copy_ns+=monotonic_ns()-start;
            if(!pen_rga_source_release_done(&output->source))presentation_failed(output);
            else present(output,target);
        } else presentation_failed(output);
        return 0;
    }
#endif
    present(output, &output->pending);
    return 0;
}

static int watch_fence(struct pen_output *output)
{
    struct wl_event_loop *loop=wl_display_get_event_loop(output->base.compositor->wl_display);
    output->fence_source=wl_event_loop_add_fd(loop,output->fence_fd,WL_EVENT_READABLE,fence_ready,output);
    output->fence_timer=wl_event_loop_add_timer(loop,fence_timeout,output);
    return !output->fence_source || !output->fence_timer || wl_event_source_timer_update(output->fence_timer,2000)?-1:0;
}

static int collect_acquire_fences(struct pen_output *output)
{
    struct weston_output *base=&output->base;
    struct weston_paint_node *node;
    wl_list_for_each(node, &base->paint_node_z_order_list, z_order_link) {
        /* Core may already have dropped buffer_ref during damage flush; the
         * GL renderer keeps its own texture/reference until its release fence. */
        if (node->view->plane != &base->compositor->primary_plane ||
            node->surface->acquire_fence_fd < 0) continue;
        pixman_region32_t visible;
        pixman_region32_init(&visible);
        bool valid = pixman_region32_intersect(&visible, &node->view->transform.boundingbox, &base->region) &&
                     pixman_region32_subtract(&visible, &visible, &node->view->clip);
        bool sampled = pixman_region32_not_empty(&visible);
        pixman_region32_fini(&visible);
        if (!valid) { errno = ENOMEM; return -1; }
        /* EGL buffer-age repair may paint outside this call's input damage.
         * Capture every potentially sampled primary surface, not just the
         * newly damaged region. eglWaitSync alone does not report GPU errors. */
        if (sampled && pen_acquire_fences_add(&output->acquire_fences, node->surface->acquire_fence_fd)) return -1;
    }
    return 0;
}

static int paint_gl_frame(struct pen_output *output, pixman_region32_t *damage)
{
    struct weston_output *base=&output->base;
    struct pen_backend *b=backend(base->compositor);
    if(output->pending.bo || output->gpu_fault || output->acquire_fences.count){errno=EBUSY;return -1;}
    if(collect_acquire_fences(output))return gpu_prepare_failed(5);
    pixman_region32_t region;
    pixman_region32_init_rect(&region,base->x,base->y,base->width,base->height);
    pixman_box32_t bounds={base->x,base->y,base->x+base->width,base->y+base->height};
    bool partial=false;
    /* Weston owns EGL buffer-age history and repairs unknown/reused targets.
     * First paint and asynchronous fallback have no trusted current snapshot. */
    if(output->gl_damage_initialized && damage && pixman_region32_not_empty(damage)) {
        pixman_region32_intersect(&region,&region,damage);
        int count=0;
        pixman_box32_t *rects=pixman_region32_rectangles(&region,&count);
        uint64_t area=0;
        if(count<=16)for(int i=0;i<count;++i)
            area+=(uint64_t)(rects[i].x2-rects[i].x1)*(rects[i].y2-rects[i].y1);
        /* Small UI updates benefit from scissoring; mostly changed scrolling
         * surfaces and fragmented damage keep the qualified full-frame path. */
        partial=count>0 && count<=16 && area<=(uint64_t)base->width*base->height/2;
        if(!partial)pixman_region32_reset(&region,&bounds);
    }
    base->compositor->renderer->repaint_output(base,&region);
    pixman_region32_fini(&region);
    if(!output->output_fence_checked) {
        output->output_fence_checked=true;
        output->output_fence_eligible=pen_output_fence_api_load(&output->output_fence_api) &&
            pen_output_fence_candidate(&output->output_fence_api);
    }
    EGLDisplay display=output->output_fence_eligible?output->output_fence_api.display():EGL_NO_DISPLAY;
    EGLContext context=output->output_fence_eligible?output->output_fence_api.context():EGL_NO_CONTEXT;
    struct pen_frame_timing *timing=pen_trace_current(output->trace);
    if(timing)timing->render_done_ns=monotonic_ns();
    if(frame_from_gbm(output,&output->pending))return -1;
    output->fence_fd=b->gl->create_fence_fd(base);
    if(output->fence_fd<0 && output->output_fence_eligible) {
        output->fence_fd=pen_output_fence(&output->output_fence_api,display,context);
        if(output->fence_fd>=0 && !output->output_fence_fallback) {
            output->output_fence_fallback=true;
            weston_log("Pen GPU op=prepare stage=8 result=1\n");
        }
    }
    if(output->fence_fd<0){if(!output->output_fence_eligible)errno=ENOTSUP;return gpu_prepare_failed(6);}
    if(watch_fence(output))return gpu_prepare_failed(7);
    output->gl_damage_initialized=true;
    if(partial)++output->gl_damage_frames;else ++output->gl_full_frames;
    uint64_t prepared=output->gl_full_frames+output->gl_damage_frames;
    if(prepared<=2 || prepared%120==0)
        weston_log("Pen GL damage prepared: full=%llu partial=%llu (EGL age repair follows)\n",
            (unsigned long long)output->gl_full_frames,(unsigned long long)output->gl_damage_frames);
    if(timing)timing->fence_armed_ns=monotonic_ns();
#ifdef PEN_RGA_OUTPUT_TRIAL
    if(b->rga_enabled)++output->gl_frames;
#endif
    return 0;
}

#ifdef PEN_RGA_OUTPUT_TRIAL
static void assign_rga_planes(struct weston_output *base, void *unused)
{
    (void)unused;
    struct pen_output *output=container_of(base,struct pen_output,base);
    struct weston_paint_node *node,*only=NULL;unsigned count=0;
    wl_list_for_each(node,&base->paint_node_z_order_list,z_order_link) {
        weston_view_move_to_plane(node->view,&base->compositor->primary_plane);
        node->view->psf_flags=0;
        if(base->id<32 && (node->view->output_mask&(1u<<base->id))){only=node;++count;}
    }
    if(output->capturing || output->gpu_fault || count!=1 || base->scale!=1 ||
        base->transform>WL_OUTPUT_TRANSFORM_270)return;
    if(output->source.state!=PEN_RGA_EMPTY || output->pending.bo || output->fence_fd>=0){errno=EBUSY;presentation_failed(output);return;}
    struct weston_view *view=only->view;struct weston_surface *s=only->surface;
    pixman_box32_t bounds={0,0,base->width,base->height};
    if(base->x || base->y || view->geometry.x || view->geometry.y || view->geometry.scissor_enabled ||
        view->transform.enabled || view->alpha!=1 ||
        s->width!=base->width || s->height!=base->height || s->desired_protection!=WESTON_HDCP_DISABLE ||
        s->buffer_viewport.buffer.scale!=1 || s->buffer_viewport.buffer.transform!=WL_OUTPUT_TRANSFORM_NORMAL ||
        s->buffer_viewport.buffer.src_width!=wl_fixed_from_int(-1) || s->buffer_viewport.surface.width!=-1 ||
        pixman_region32_contains_rectangle(&s->opaque,&bounds)!=PIXMAN_REGION_IN)return;
    if(pen_rga_source_retain(&output->source,s,base->width,base->height)<0)presentation_failed(output);
}
#endif

static int repaint(struct weston_output *base, pixman_region32_t *damage, void *unused)
{
    (void)unused;
    struct pen_output *output = container_of(base, struct pen_output, base);
    struct pen_backend *b = backend(base->compositor);
    struct pen_frame *frame;
    if (output->capturing) { output->capture_deferred = true; return 0; }
    if(!pen_rotation_repaint(output->rotation)) {
        /* Keep current_fb scanning; do not swap a cleared or old-size frame. */
        output->frame_invalid=true;
        weston_compositor_read_presentation_clock(base->compositor,&output->presented);
        wl_event_source_timer_update(output->finish_timer,16);
        output->gl_damage_initialized=false;
        return 0;
    }
    output->geometry_epoch=pen_rotation_frame_epoch(output->rotation);
    if (output->trace && output->trace->active) {
        uint64_t before = monotonic_ns();
        struct timespec native;
        weston_compositor_read_presentation_clock(base->compositor, &native);
        uint64_t after = monotonic_ns();
        uint64_t target = base->next_repaint.tv_sec < 0 ? 0 :
            (uint64_t)base->next_repaint.tv_sec * 1000000000u + base->next_repaint.tv_nsec;
        uint64_t native_now = native.tv_sec < 0 ? 0 : (uint64_t)native.tv_sec * 1000000000u + native.tv_nsec;
        uint64_t translated;
        if (!pen_trace_target(target, native_now, before, after, &translated)) ++output->trace->clock_errors;
        pen_trace_begin(output->trace, before, translated);
        trace_scene(output);
    }
    if (b->use_gl) {
        int result;
#ifdef PEN_RGA_OUTPUT_TRIAL
        if(output->source.state==PEN_RGA_HELD) {
            output->fence_fd=fcntl(output->source.fence,F_DUPFD_CLOEXEC,3);
            result=output->fence_fd<0?-1:watch_fence(output);
        } else
#endif
        result=paint_gl_frame(output,damage);
        if(result)goto fail;
        /* Consume this preparation's damage before yielding to its fence.
         * Later surface/view damage belongs to the next repaint. */
        pixman_region32_subtract(&base->compositor->primary_plane.damage,
                                &base->compositor->primary_plane.damage, damage);
        return 0;
    } else {
        frame = output->cpu[0].fb == (b->parent_mode?b->parent_last_fb:b->kms.current_fb) ? &output->cpu[1] : &output->cpu[0];
        if(b->parent_mode){
            frame=NULL;
            for(unsigned i=0;i<3;++i){
                bool held=false;
                for(unsigned j=0;j<3;++j)if(output->parent_leases[j].used && !output->parent_leases[j].released &&
                    output->parent_leases[j].frame.fb==output->cpu[i].fb)held=true;
                if(!held){frame=&output->cpu[i];break;}
            }
            if(!frame){errno=ENOBUFS;presentation_failed(output);return -1;}
        }
        pixman_renderer_output_set_buffer(base, frame->image);
    }
    /* Alternating targets never assume valid buffer-age damage history. */
    pixman_region32_t full;
    pixman_region32_init_rect(&full, base->x, base->y, base->width, base->height);
    base->compositor->renderer->repaint_output(base, &full);
    pixman_region32_fini(&full);
    struct pen_frame_timing *timing = pen_trace_current(output->trace);
    if (timing) {
        timing->render_done_ns = monotonic_ns();
        if (!b->use_gl) timing->fence_armed_ns = timing->fence_ready_ns = timing->render_done_ns;
    }
    pixman_region32_subtract(&base->compositor->primary_plane.damage,
                            &base->compositor->primary_plane.damage, damage);
    return present(output, frame);
fail:
    presentation_failed(output);
    return -1;
}

static int disable(struct weston_output *base)
{
    struct pen_output *output = container_of(base, struct pen_output, base);
    struct pen_backend *b = backend(base->compositor);
    if (!output->renderer_initialized) return 0;
    pen_rotation_destroy(output->rotation);output->rotation=NULL;
    cancel_kms_sources(output);
    capture_close(output);
    /* Failed disable retains storage, not callbacks into a dying compositor. */
    if (output->finish_timer) { wl_event_source_remove(output->finish_timer); output->finish_timer = NULL; }
    if (output->finish_idle) { wl_event_source_remove(output->finish_idle); output->finish_idle = NULL; }
    if (output->refresh_source) { wl_event_source_remove(output->refresh_source); output->refresh_source = NULL; }
    if (output->refresh_watch>=0) {close(output->refresh_watch);output->refresh_watch=-1;}
    if (output->refresh_dir>=0) {close(output->refresh_dir);output->refresh_dir=-1;}
    cancel_fence_sources(output);
    if(b->parent){
        output->parent_frame=NULL;output->parent_active=NULL;
        for(unsigned i=0;i<3;++i)if(output->parent_leases[i].used){
            output->parent_leases[i].presented=true;
            if(output->parent_leases[i].released)parent_retire(b,&output->parent_leases[i]);
        }
        int result=pen_parent_close(b->parent);b->parent=NULL;
        if(result){b->retain_scanout=true;weston_log("Pen parent compositor drain failed; retaining frame leases\n");return -1;}
        frame_free(output,&output->pending);
    }
    if (!b->parent_mode && pen_kms_disable(&b->kms)) {
        log_kms_failure(&b->kms, "disable");
        b->retain_scanout = true;
        weston_log("Pen plane disable failed; retaining live buffers until process exit\n");
        return -1;
    }
    if(output->kms_frame) {
        output->kms_frame=NULL;
        /* Its rendering fences were already checked before KMS submission. */
        frame_free(output,&output->pending);
    }
    if (output->pending.bo || output->gpu_fault
#ifdef PEN_RGA_OUTPUT_TRIAL
        || output->source.state!=PEN_RGA_EMPTY || !pen_rga_output_close(&b->rga)
#endif
    ) {
        b->retain_scanout = true;
        weston_log("Pen retaining uncompleted GPU buffers until process exit\n");
        return -1;
    }
    if (b->use_gl) {
        b->gl->output_destroy(base);
        frame_free(output, &output->gpu);
        gbm_surface_destroy(output->surface);
        output->surface = NULL;
#ifdef PEN_RGA_OUTPUT_TRIAL
        for(int i=0;i<2;++i)frame_free(output,&output->cpu[i]);
#endif
    } else {
        pixman_renderer_output_destroy(base);
        for (int i = 0; i < 3; ++i) frame_free(output, &output->cpu[i]);
    }
    output->renderer_initialized = false;
    return 0;
}

static void destroy_output(struct weston_output *base)
{
    struct pen_output *output = container_of(base, struct pen_output, base);
    bool retained = disable(base) < 0;
    backend(base->compositor)->output = NULL;
    /* Core release does not disable KMS or destroy renderer/GBM storage. Even
     * quarantined buffers must not leave live heads or repaint bookkeeping in
     * a compositor that is being destroyed. Keep their allocation until exit. */
    weston_output_release(base);
    if (!retained) free(output);
}

static void capture_release(struct pen_output *output, bool resume)
{
    if (output->capture_client_source) {
        wl_event_source_remove(output->capture_client_source); output->capture_client_source = NULL;
    }
    if (output->capture_timer) { wl_event_source_remove(output->capture_timer); output->capture_timer = NULL; }
    if (output->capture_client >= 0) { close(output->capture_client); output->capture_client = -1; }
    bool was_capturing = output->capturing;
    output->capturing = false;
    /* Core consumed damage when the backend deferred a repaint. Restore it
     * before completing that cycle, otherwise static clients can stall. */
    if (was_capturing && resume) weston_output_damage(&output->base);
    if (output->capture_deferred) {
        output->capture_deferred = false;
        if (resume && output->base.repaint_status == REPAINT_AWAITING_COMPLETION)
            weston_output_finish_frame(&output->base, NULL, WP_PRESENTATION_FEEDBACK_INVALID);
    }
}

static int capture_expired(void *data)
{
    capture_release(data, true);
    return 0;
}

static int capture_send(int socket, struct pen_capture_message *message, int fd)
{
    struct iovec io = { .iov_base = message, .iov_len = sizeof(*message) };
    union { struct cmsghdr alignment; char bytes[CMSG_SPACE(sizeof(int))]; } control = { 0 };
    struct msghdr header = { .msg_iov = &io, .msg_iovlen = 1 };
    if (fd >= 0) {
        header.msg_control = control.bytes; header.msg_controllen = sizeof(control.bytes);
        struct cmsghdr *item = CMSG_FIRSTHDR(&header);
        item->cmsg_level = SOL_SOCKET; item->cmsg_type = SCM_RIGHTS; item->cmsg_len = CMSG_LEN(sizeof(int));
        memcpy(CMSG_DATA(item), &fd, sizeof(fd));
    }
    return sendmsg(socket, &header, MSG_NOSIGNAL) == sizeof(*message) ? 0 : -1;
}

static int capture_command(int fd, uint32_t mask, void *data)
{
    struct pen_output *output = data;
    struct pen_backend *b = backend(output->base.compositor);
    struct pen_capture_message request;
    ssize_t size = recv(fd, &request, sizeof(request), MSG_TRUNC);
    if (size < 0 && (errno == EAGAIN || errno == EINTR)) return 0;
    if ((mask & (WL_EVENT_HANGUP | WL_EVENT_ERROR)) || size != sizeof(request) ||
        request.magic != PEN_CAPTURE_MAGIC || request.version != 1) {
        capture_release(output, true); return 0;
    }
    if (request.op == PEN_CAPTURE_RELEASE && output->capturing && request.serial == output->capture_serial) {
        request.error = 0;
        capture_send(fd, &request, -1);
        capture_release(output, true);
        return 0;
    }
    if (request.op == PEN_CAPTURE_STATS && !output->capturing) {
        struct pen_frame_stats reply = pen_frame_snapshot(&output->metrics, monotonic_ns());
        long ticks = sysconf(_SC_CLK_TCK);
        if (!reply.sampled_ns || ticks <= 0 || (unsigned long)ticks > UINT32_MAX) reply.error = EIO;
        else reply.clock_ticks = (uint32_t)ticks;
        send(fd, &reply, sizeof(reply), MSG_NOSIGNAL);
        capture_release(output, false);
        return 0;
    }
    if ((request.op == PEN_CAPTURE_TRACE_START || request.op == PEN_CAPTURE_TRACE_STOP ||
         request.op == PEN_CAPTURE_TRACE_READ) && !output->capturing) {
        if (request.op == PEN_CAPTURE_TRACE_READ) {
            struct pen_trace_chunk reply = { .magic = PEN_CAPTURE_MAGIC, .version = 1,
                .op = PEN_CAPTURE_TRACE_READ, .error = ENOENT };
            if (output->trace) {
                reply = pen_trace_snapshot(output->trace, request.serial);
                if (output->trace->active) reply.error = EBUSY;
            }
            send(fd, &reply, sizeof(reply), MSG_NOSIGNAL);
        } else {
            request.error = 0;
#ifdef PEN_RGA_OUTPUT_TRIAL
            if(b->rga_enabled && request.op==PEN_CAPTURE_TRACE_START) {
                request.error=ENOTSUP;capture_send(fd,&request,-1);capture_release(output,false);return 0;
            }
#endif
            if (request.op == PEN_CAPTURE_TRACE_START) {
                if (output->trace && output->trace->active) request.error = EBUSY;
                else {
                    if (!output->trace) output->trace = calloc(1, sizeof(*output->trace));
                    if (!output->trace) request.error = ENOMEM;
                    else {
                        uint64_t now = monotonic_ns();
                        if (!pen_input_trace_start(b->input, now)) request.error = ENOMEM;
                        else pen_trace_start(output->trace, now, b->use_gl);
                    }
                }
            } else if (!output->trace || !output->trace->active) request.error = ENOENT;
            else {
                uint64_t now = monotonic_ns();
                pen_trace_stop(output->trace, now);
                pen_input_trace_stop(b->input, now);
            }
            capture_send(fd, &request, -1);
        }
        capture_release(output, false);
        return 0;
    }
    request.error = EBUSY;
    int prime = -1;
    if (request.op == PEN_CAPTURE_HOLD && !output->capturing && !output->pending.bo &&
        !output->gpu_fault && b->kms.current_fb
#ifdef PEN_RGA_OUTPUT_TRIAL
        && output->source.state==PEN_RGA_EMPTY
#endif
    ) {
        if (output->gpu.fb==b->kms.current_fb && output->gpu.bo) {
            prime = gbm_bo_get_fd(output->gpu.bo);
            request.pitch = gbm_bo_get_stride_for_plane(output->gpu.bo, 0);
            request.offset = gbm_bo_get_offset(output->gpu.bo, 0);
        } else {
            struct pen_frame *frame = output->cpu[0].fb == b->kms.current_fb ? &output->cpu[0] : &output->cpu[1];
            if(frame->fb!=b->kms.current_fb)errno=ENOENT;
            else if(!drmPrimeHandleToFD(b->kms.fd, frame->handle, DRM_CLOEXEC | DRM_RDWR, &prime))
                request.pitch = frame->image?(uint32_t)pixman_image_get_stride(frame->image):frame->pitch;
            request.offset = 0;
        }
        if (prime >= 0) {
            request.error = 0;
            request.serial = ++output->capture_serial;
            request.plane = b->kms.plane; request.fb = b->kms.current_fb;
            request.width = b->kms.width; request.height = b->kms.height; request.format = b->kms.format;
            output->capturing = true;
            wl_event_source_timer_update(output->capture_timer, 2000);
        } else request.error = errno;
    }
    int sent = capture_send(fd, &request, prime);
    if (prime >= 0) close(prime);
    if (sent || request.error) capture_release(output, true);
    return 0;
}

static int capture_accept(int fd, uint32_t mask, void *data)
{
    (void)mask;
    struct pen_output *output = data;
    int client = accept4(fd, NULL, NULL, SOCK_CLOEXEC | SOCK_NONBLOCK);
    if (client < 0) return 0;
    struct ucred peer;
    socklen_t length = sizeof(peer);
    if (output->capture_client >= 0 || getsockopt(client, SOL_SOCKET, SO_PEERCRED, &peer, &length) ||
        peer.uid != geteuid()) { close(client); return 0; }
    output->capture_client = client;
    output->capture_timer = wl_event_loop_add_timer(
        wl_display_get_event_loop(output->base.compositor->wl_display), capture_expired, output);
    if (!output->capture_timer || wl_event_source_timer_update(output->capture_timer, 2000)) {
        capture_release(output, true); return 0;
    }
    output->capture_client_source = wl_event_loop_add_fd(
        wl_display_get_event_loop(output->base.compositor->wl_display), client,
        WL_EVENT_READABLE, capture_command, output);
    if (!output->capture_client_source) capture_release(output, true);
    return 0;
}

static int capture_open(struct pen_output *output)
{
    const char *path = getenv("CHROMIUM_CAPTURE_SOCKET");
    if (!path) return 0;
    const char *directory = getenv("CHROMIUM_CAPTURE_DIRECTORY");
    if (!directory) directory = getenv("CHROMIUM_VAR_DIR");
    struct stat owner;
    struct sockaddr_un address = { .sun_family = AF_UNIX };
    if (!directory || path[0] != '/' || strlen(path) >= sizeof(address.sun_path) ||
        strncmp(path, directory, strlen(directory)) || strcmp(path + strlen(directory), "/capture.sock")) return -1;
    if (lstat(directory, &owner) || !S_ISDIR(owner.st_mode) || owner.st_uid != geteuid() || (owner.st_mode & 0777) != 0700) return -1;
    strcpy(address.sun_path, path);
    output->capture_server = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC | SOCK_NONBLOCK, 0);
    if (output->capture_server < 0 || bind(output->capture_server, (void *)&address, sizeof(address)) ||
        chmod(path, 0600) || listen(output->capture_server, 1)) return -1;
    struct wl_event_loop *loop = wl_display_get_event_loop(output->base.compositor->wl_display);
    output->capture_source = wl_event_loop_add_fd(loop, output->capture_server, WL_EVENT_READABLE, capture_accept, output);
    return output->capture_source ? 0 : -1;
}

static void capture_close(struct pen_output *output)
{
    if (output->trace && output->trace->active) {
        uint64_t now = monotonic_ns();
        pen_trace_stop(output->trace, now);
        pen_input_trace_stop(backend(output->base.compositor)->input, now);
    }
    capture_release(output, false);
    if (output->capture_source) { wl_event_source_remove(output->capture_source); output->capture_source = NULL; }
    if (output->capture_server >= 0) {
        close(output->capture_server); output->capture_server = -1;
        /* The diagnostic workdir is session-owned; never unlink a foreign socket. */
    }
    free(output->trace); output->trace = NULL;
}

static bool rotation_idle(void *data)
{
    struct pen_output *output=data;
    return !output->capturing && !output->pending.bo && output->fence_fd<0 && !output->kms_frame && !output->parent_frame &&
        !backend(output->base.compositor)->kms.pending;
}
static int enable(struct weston_output *base)
{
    struct pen_output *output = container_of(base, struct pen_output, base);
    struct pen_backend *b = backend(base->compositor);
    if (base->current_mode->width != b->kms.width || base->current_mode->height != b->kms.height) return -1;
#ifdef PEN_RGA_OUTPUT_TRIAL
    /* Disable releases imports before closing their exported target FDs. A
     * later enable must recreate the validated context, not use cleared APIs. */
    if (b->rga_enabled && !b->rga.library &&
        pen_rga_output_open(&b->rga, getenv("CHROMIUM_RGA_OUTPUT_ROOT"))) return -1;
#endif
    if (b->use_gl) {
        output->surface = gbm_surface_create(b->gbm, b->kms.width, b->kms.height,
            b->kms.format, GBM_BO_USE_SCANOUT | GBM_BO_USE_RENDERING);
        /* Mali's dummy GBM rejects LINEAR surface flags. Every locked BO is
         * independently checked for linear layout before it can reach KMS. */
        if (!output->surface) {
            weston_log("Pen GBM surface allocation failed: %s\n", strerror(errno));
            return -1;
        }
        struct gl_renderer_output_options options = {
            .window_for_legacy = (EGLNativeWindowType)output->surface,
            .window_for_platform = output->surface,
            .drm_formats = &b->kms.format, .drm_formats_count = 1
        };
        if (b->gl->output_window_create(base, &options)) {
            weston_log("Pen EGL output creation failed\n");
            gbm_surface_destroy(output->surface); output->surface = NULL; return -1;
        }
        output->gl_damage_initialized = false;
    } else {
        if (frame_create(output, &output->cpu[0]) || frame_create(output, &output->cpu[1]) ||
            (b->parent_mode && frame_create(output,&output->cpu[2]))) {
            for (int i = 0; i < 3; ++i) frame_free(output, &output->cpu[i]);
            return -1;
        }
        const struct pixman_renderer_output_options options = { .use_shadow = false };
        if (pixman_renderer_output_create(base, &options)) {
            for (int i = 0; i < 3; ++i) frame_free(output, &output->cpu[i]);
            return -1;
        }
    }
    output->renderer_initialized = true;
    if(b->use_gl && !pen_input_prepare_gpu(b->input)) {
        weston_log("Pen GPU visibility context preparation failed\n");disable(base);return -1;
    }
    output->finish_timer = wl_event_loop_add_timer(
        wl_display_get_event_loop(base->compositor->wl_display), finish_frame, output);
    if (!output->finish_timer) { disable(base); return -1; }
    refresh_setup(output);
    if (capture_open(output)) { disable(base); return -1; }
    base->start_repaint_loop = start_repaint;
    base->repaint = repaint;
    output->rotation=pen_rotation_create(base,b->input,rotation_idle,output);
#ifdef PEN_RGA_OUTPUT_TRIAL
    if(b->rga_enabled)base->assign_planes=assign_rga_planes;
#endif
    return 0;
}

static struct weston_output *create_output(struct weston_compositor *c, const char *name)
{
    struct pen_backend *b = backend(c);
    if (b->output_created) return NULL;
    struct pen_output *output = calloc(1, sizeof(*output));
    if (!output) return NULL;
    b->output_created = true;
    b->output = output;
    output->fence_fd = -1;
    output->refresh_dir=output->refresh_watch=-1;
    output->prefer_60hz=true;
#ifdef PEN_RGA_OUTPUT_TRIAL
    pen_rga_source_init(&output->source);
#endif
    output->capture_server = output->capture_client = -1;
    weston_output_init(&output->base, c, name);
    output->base.destroy = destroy_output;
    output->base.disable = disable;
    output->base.enable = enable;
    weston_compositor_add_pending_output(&output->base, c);
    return &output->base;
}

static int set_size(struct weston_output *base, int width, int height)
{
    struct pen_output *output = container_of(base, struct pen_output, base);
    if (base->current_mode || base->scale != 1) return -1;
    output->mode.flags = WL_OUTPUT_MODE_CURRENT | WL_OUTPUT_MODE_PREFERRED;
    output->mode.width = width;
    output->mode.height = height;
    output->mode.refresh = pen_mode_refresh_millihz(&backend(base->compositor)->kms.mode);
    wl_list_insert(&base->mode_list, &output->mode.link);
    base->current_mode = &output->mode;
    return 0;
}

static int create_head(struct weston_compositor *c, const char *name)
{
    if (!wl_list_empty(&c->head_list)) return -1;
    struct weston_head *head = calloc(1, sizeof(*head));
    if (!head) return -1;
    weston_head_init(head, name);
    weston_head_set_monitor_strings(head, "Pen", "Cooperative overlay", NULL);
    weston_head_set_connection_status(head, true);
    weston_compositor_add_head(c, head);
    return 0;
}

static void destroy_backend(struct weston_compositor *c)
{
    struct pen_backend *b = backend(c);
    if(b->display_timer){wl_event_source_remove(b->display_timer);b->display_timer=NULL;}
    if(b->display_dir>=0){close(b->display_dir);b->display_dir=-1;}
    pen_input_destroy(b->input);
    b->input = NULL;
    weston_compositor_shutdown(c);
    struct weston_head *head, *next;
    wl_list_for_each_safe(head, next, &c->head_list, compositor_link) {
        weston_head_release(head); free(head);
    }
    if (b->retain_scanout) return;
    if (b->gbm) gbm_device_destroy(b->gbm);
    const bool plane_released=b->kms.current_fb==0;
    const bool closed=close(b->kms.fd)==0;
    pen_write_plane_release(getenv("XDG_RUNTIME_DIR"),getenv("CHROMIUM_SESSION_ID"),
                            getenv("CHROMIUM_PLATFORM_GENERATION"),plane_released && closed);
    free(b);
}

WL_EXPORT int weston_backend_init(struct weston_compositor *c, struct weston_backend_config *base)
{
    if (!base || base->struct_version != WESTON_HEADLESS_BACKEND_CONFIG_VERSION ||
        base->struct_size != sizeof(struct weston_headless_backend_config)) return -1;
    struct weston_headless_backend_config *config = (void *)base;
    if (config->use_gl == config->use_pixman) return -1;
    struct pen_backend *b = calloc(1, sizeof(*b));
    if (!b) return -1;
    b->kms.fd = -1;
    b->display_dir=-1;
    b->display_reason=UINT_MAX;
#if defined(PEN_REPAINT_WINDOW_TRIAL) || defined(PEN_KMS_FLIP_COMPLETION_TRIAL) || defined(PEN_PARENT_SURFACE_TRIAL)
    if(!pen_repaint_trial_authorized(getenv("CHROMIUM_PEN_DIAGNOSTICS"),getenv("CHROMIUM_TEST_TIMEOUT"))) {
        errno=EPERM;goto fail;
    }
#endif
    int width, height, x, y;
    if (env_number("CHROMIUM_SCANOUT_WIDTH", 64, 4096, &width) ||
        env_number("CHROMIUM_SCANOUT_HEIGHT", 64, 4096, &height) ||
        env_number("CHROMIUM_SCANOUT_X", 0, 4096, &x) ||
        env_number("CHROMIUM_SCANOUT_Y", 0, 4096, &y)) goto fail;
    const char *device = getenv("CHROMIUM_DRM_DEVICE");
    if (!pen_drm_device_valid(device)) goto fail;
    b->kms.fd = open(device, O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    if (b->kms.fd < 0) goto fail;
    const char *connector=getenv("CHROMIUM_DRM_CONNECTOR");
    uint32_t crtc_hint=0;
    struct pen_panel_mm panel={0};
    if (connector) {
        crtc_hint=pen_kms_connector_crtc(b->kms.fd,connector,&panel);
        if (!crtc_hint) goto fail;
    }
    enum pen_display_preset preset=PEN_DISPLAY_AUTO;
    const char *requested=getenv("CHROMIUM_DISPLAY_PRESET");
    if(requested && strcmp(requested,"auto")) {
        int timeout;
        if(!getenv("CHROMIUM_PEN_DIAGNOSTICS") || strcmp(getenv("CHROMIUM_PEN_DIAGNOSTICS"),"1") ||
            env_number("CHROMIUM_TEST_TIMEOUT",1,3600,&timeout))goto fail;
        if(!strcmp(requested,"upper-atomic"))preset=PEN_DISPLAY_UPPER_ATOMIC;
        else if(!strcmp(requested,"upper-legacy"))preset=PEN_DISPLAY_UPPER_LEGACY;
        else goto fail;
    }
    uint64_t probe_start=monotonic_ns();
    const char *first_stage=NULL;int first_error=0;
#ifdef PEN_PARENT_SURFACE_TRIAL
    b->parent_mode=getenv("CHROMIUM_PARENT_SOCKET")!=NULL;
#endif
    if(b->parent_mode && pen_kms_parent_geometry(&b->kms,b->kms.fd,crtc_hint,width,height,x,y))goto fail;
    while(!b->parent_mode && pen_kms_open_mode(&b->kms,b->kms.fd,crtc_hint,width,height,x,y,preset)) {
        int error=errno;uint64_t now=monotonic_ns();
        if(!first_stage) {
            first_stage=b->kms.first_failure_stage?b->kms.first_failure_stage:b->kms.failure_stage;
            first_error=b->kms.first_failure_stage?b->kms.first_error:error;
        }
        if(!probe_start || !now || now<probe_start || now-probe_start>=1500000000ULL ||
            b->kms.pending || (error!=EAGAIN && error!=EBUSY && error!=EACCES && error!=EPERM)) {
            weston_log("Pen display capability: stage=%s errno=%d reason=%s first_errno=%d\n",
                b->kms.failure_stage?b->kms.failure_stage:"selection",error,
                b->kms.first_failure_stage?b->kms.first_failure_stage:"none",b->kms.first_error);
            goto fail;
        }
        usleep(50000);
    }
    if(first_stage){b->kms.first_failure_stage=first_stage;b->kms.first_error=first_error;}
#ifdef PEN_KMS_FLIP_COMPLETION_TRIAL
    if(pen_kms_enable_flip_events(&b->kms)){log_kms_failure(&b->kms,"flip-capability");goto fail;}
#endif
    weston_log("Pen display capability: placement=%s submission=%s primary_format=%u completion=%s reason=%s first_errno=%d\n",
        b->kms.placement==PEN_UNDERLAY?"underlay":"upper",b->kms.submission==PEN_ATOMIC?"atomic":"legacy",
        b->kms.primary_format,b->kms.flip_event_property?"page-flip-event":
            b->kms.submission==PEN_ATOMIC?"blocking-commit":"crtc-vblank",
        b->kms.first_failure_stage?b->kms.first_failure_stage:"none",b->kms.first_error);
    weston_log("Pen display capability: plane=%u role=%u\n",b->kms.plane,b->kms.selected_type);
    const unsigned dpi=pen_kms_navigation_dpi(&b->kms.mode,panel);
    const char *ipc=getenv("XDG_RUNTIME_DIR");
    if(ipc && ipc[0]=='/' && getenv("CHROMIUM_SESSION_ID") && getenv("CHROMIUM_PLATFORM_GENERATION")) {
        int dir=open(ipc,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        struct stat st;
        if(dir>=0 && !fstat(dir,&st) && st.st_uid==geteuid() && (st.st_mode&0777)==0700) {
            int fd=openat(dir,"display-capability",O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
            if(fd>=0) {
                char value[256];
                int size=snprintf(value,sizeof(value),"%s %s %u %u %u %u %u\n",getenv("CHROMIUM_SESSION_ID"),
                    getenv("CHROMIUM_PLATFORM_GENERATION"),b->kms.plane,b->kms.crtc,
                    b->kms.placement,b->kms.submission,b->kms.format);
                if(size<1 || size>=(int)sizeof(value) || write(fd,value,(size_t)size)!=size)
                    unlinkat(dir,"display-capability",0);
                close(fd);
            }
        }
        if(dir>=0)close(dir);
    }
    if (dpi && ipc && ipc[0]=='/') {
        int dir=open(ipc,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        struct stat st;
        if (dir>=0 && !fstat(dir,&st) && st.st_uid==geteuid() && (st.st_mode&0777)==0700) {
            int fd=openat(dir,"navigation-dpi",O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
            if (fd>=0) {
                char value[8];
                int length=snprintf(value,sizeof(value),"%u",dpi);
                if (length<1 || length>=(int)sizeof(value) || write(fd,value,(size_t)length)!=length)
                    unlinkat(dir,"navigation-dpi",0);
                close(fd);
            }
        }
        if (dir>=0) close(dir);
    }
    b->compositor = c;
    b->use_gl = config->use_gl;
    c->repaint_msec=pen_repaint_window(c->repaint_msec,b->use_gl);
    if(b->parent_mode)c->repaint_msec=pen_parent_repaint_window(c->repaint_msec,pen_mode_refresh_millihz(&b->kms.mode));
#ifdef PEN_REPAINT_WINDOW_TRIAL
    weston_log("Pen repaint window trial: configured=%d effective=%d gpu=%d\n",
        PEN_REPAINT_WINDOW_TRIAL,c->repaint_msec,b->use_gl);
#endif
    b->base.destroy = destroy_backend;
    b->base.create_output = create_output;
    c->backend = &b->base;
    uint64_t monotonic = 0;
    b->kernel_clock = !drmGetCap(b->kms.fd, DRM_CAP_TIMESTAMP_MONOTONIC, &monotonic) && monotonic == 1;
    if (b->kernel_clock ? weston_compositor_set_presentation_clock(c, CLOCK_MONOTONIC) :
            weston_compositor_set_presentation_clock_software(c)) goto fail_renderer;
    weston_log("Pen presentation clock: domain=%d kernel_monotonic=%d\n", c->presentation_clock, b->kernel_clock);
    if (b->use_gl) {
        b->gbm = gbm_create_device(b->kms.fd);
        b->gl = weston_load_module("gl-renderer.so", "gl_renderer_interface");
        if (!b->gbm || !b->gl) goto fail_renderer;
        const struct gl_renderer_display_options options = {
            .egl_platform = EGL_PLATFORM_GBM_KHR, .egl_native_display = b->gbm,
            .egl_surface_type = EGL_WINDOW_BIT,
            .drm_formats = &b->kms.format, .drm_formats_count = 1
        };
        if (b->gl->display_create(c, &options)) goto fail_renderer;
    } else if (pixman_renderer_init(c)) goto fail_renderer;
    if (c->renderer->import_dmabuf && linux_dmabuf_setup(c)) goto fail_renderer;
    if ((c->capabilities & WESTON_CAP_EXPLICIT_SYNC) && linux_explicit_synchronization_setup(c)) goto fail_renderer;
#ifdef PEN_RGA_OUTPUT_TRIAL
    const char *rga_root=getenv("CHROMIUM_RGA_OUTPUT_ROOT");
    if(b->use_gl && rga_root) {
        if(pen_rga_output_open(&b->rga,rga_root))goto fail_renderer;
        b->rga_enabled=true;weston_log("Pen RGA output candidate enabled; unsupported scenes use GL\n");
    }
#endif
    static const struct weston_windowed_output_api api = { set_size, create_head };
    if (weston_plugin_api_register(c, WESTON_WINDOWED_OUTPUT_API_NAME, &api, sizeof(api))) goto fail_renderer;
    static const struct pen_frame_trace_api trace_api = {
        .client_commit = trace_client_commit, .source_commit = trace_source_commit
    };
    if (weston_plugin_api_register(c, PEN_FRAME_TRACE_API, &trace_api, sizeof(trace_api))) goto fail_renderer;
    if (pen_input_create(c, &b->kms, &b->input)) goto fail_renderer;
    if(b->kms.placement==PEN_UPPER_OVERLAY) {
        const char *var=getenv("CHROMIUM_VAR_DIR"),*gen=getenv("CHROMIUM_PLATFORM_GENERATION");
        char identity[64];
        if(!var || !gen || !getenv("CHROMIUM_SESSION_ID") ||
            snprintf(identity,sizeof(identity),"%s:%s",getenv("CHROMIUM_SESSION_ID"),gen)>=(int)sizeof(identity))goto fail_renderer;
        b->generation=pen_display_generation(identity,getenv("CHROMIUM_SESSION_ID"));
        if(!b->generation)goto fail_renderer;
        b->display_dir=open(var,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        struct stat st;
        if(b->display_dir<0 || fstat(b->display_dir,&st) || st.st_uid!=geteuid() || (st.st_mode&0022))goto fail_renderer;
        pen_input_set_display_visible(b->input,false);
        b->display_timer=wl_event_loop_add_timer(wl_display_get_event_loop(c->wl_display),display_refresh,b);
        if(!b->display_timer || wl_event_source_timer_update(b->display_timer,1))goto fail_renderer;
    }
    if(b->parent_mode) {
        int rotation;
        if(env_number("CHROMIUM_PARENT_ROTATION",0,270,&rotation) || rotation%90)goto fail_renderer;
        b->parent=pen_parent_open(wl_display_get_event_loop(c->wl_display),getenv("CHROMIUM_PARENT_SOCKET"),
            getenv("CHROMIUM_SESSION_ID"),b->generation,width,height,(unsigned)rotation,parent_done,parent_retire,b);
        if(!b->parent)goto fail_renderer;
        weston_log("Pen parent compositor ready: plane=none protocol=dmabuf+presentation slots=3\n");
    }
    weston_log("Pen cooperative backend: crtc=%u plane=%u zpos=%llu scanout=%dx%d+%d+%d renderer=%s input=%s; foreground arbitration not yet accepted\n",
        b->kms.crtc, b->kms.plane, (unsigned long long)b->kms.zpos, width, height, x, y,
        b->use_gl ? "gpu" : "cpu", b->input ? "diagnostic" : "off");
    return 0;
fail_renderer:
    if(b->parent){pen_parent_close(b->parent);b->parent=NULL;}
#ifdef PEN_RGA_OUTPUT_TRIAL
    if(b->rga_enabled && !pen_rga_output_close(&b->rga))b->retain_scanout=true;
#endif
    pen_input_destroy(b->input);
    weston_compositor_shutdown(c);
    if (b->gbm) gbm_device_destroy(b->gbm);
    c->backend = NULL;
fail:
    weston_log("Pen cooperative backend unavailable: %s\n", strerror(errno));
    if(b->display_timer)wl_event_source_remove(b->display_timer);
    if(b->display_dir>=0)close(b->display_dir);
    if (b->kms.fd >= 0) close(b->kms.fd);
    free(b);
    return -1;
}
