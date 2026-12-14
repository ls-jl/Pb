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
 * Execute production capture callbacks with mocked Weston/GBM ownership.
 */
#include "../platform/pen-backend.c"
#include <assert.h>
#include <stdarg.h>

static int fake_prime, damages, finishes, removed, last_timeout;
static bool disable_failure;
static bool trace_allocation_failure;
static uint64_t input_trace_started, input_trace_stopped;
static unsigned input_trace_starts;
static uint64_t presentation_sequence, last_kernel_timestamp;
static int sequence_behavior, sequence_reads, presentation_exit;
static bool presentation_clock_bad;
static wl_event_loop_idle_func_t pending_idle;
static void *idle_data;
static bool reject_idle;
static bool present_failure;
static uint32_t releasable_fb;
static struct gbm_bo *releasable_bo;
static struct pen_kms *release_kms;
static unsigned freed_fbs,freed_bos,presented_finishes;
static unsigned damage_subtractions;
static int output_releases, head_releases, shutdowns;
static unsigned shm_queries;
static bool source_is_shm;
static char metadata_log[2048];
static struct linux_dmabuf_buffer source_dmabuf;
static bool source_has_dmabuf;
static unsigned dmabuf_queries;
static bool input_visible;
struct linux_dmabuf_buffer *linux_dmabuf_buffer_get(struct wl_resource *resource)
{
    assert(resource); ++dmabuf_queries;
    return source_has_dmabuf ? &source_dmabuf : NULL;
}
struct wl_shm_buffer *wl_shm_buffer_get(struct wl_resource *resource)
{
    assert(resource); ++shm_queries;
    return source_is_shm ? (struct wl_shm_buffer *)(uintptr_t)1 : NULL;
}
int pen_kms_present(struct pen_kms *kms, uint32_t fb, int fence)
{
    assert(kms->fd == 7 && fb && fence == -1);
    if(present_failure){errno=EBUSY;return -1;}
    kms->current_fb = fb; return 0;
}
int drmCrtcGetSequence(int fd, uint32_t crtc, uint64_t *sequence, uint64_t *timestamp)
{
    assert(fd == 7 && crtc == 68); ++sequence_reads;
    if (sequence_behavior == 2) { errno = EOPNOTSUPP; return -1; }
    *sequence = ++presentation_sequence;
    *timestamp = last_kernel_timestamp = monotonic_ns() + (sequence_behavior == 1 ? 1000000000u : 0);
    return 0;
}
void weston_compositor_read_presentation_clock(const struct weston_compositor *c, struct timespec *now)
{
    assert(c->presentation_clock == CLOCK_MONOTONIC);
    uint64_t stamp = presentation_clock_bad ? 1 : monotonic_ns();
    now->tv_sec = stamp / 1000000000u; now->tv_nsec = stamp % 1000000000u;
}
void weston_compositor_exit_with_code(struct weston_compositor *c, int code)
{ assert(c && code == 93); presentation_exit = code; }
pixman_bool_t pixman_region32_subtract(pixman_region32_t *dest, const pixman_region32_t *a, const pixman_region32_t *b)
{ assert(dest == a && b); ++damage_subtractions; return 1; }
int pen_kms_disable(struct pen_kms *kms)
{
    if (disable_failure) { errno = EBUSY; return -1; }
    kms->current_fb = 0;
    return 0;
}
int weston_log(const char *format, ...)
{
    va_list args; va_start(args, format);
    int count = vsnprintf(metadata_log, sizeof(metadata_log), format, args);
    va_end(args); return count;
}
int drmModeRmFB(int fd, uint32_t fb)
{ assert(fd==7 && releasable_fb && fb==releasable_fb && release_kms && release_kms->current_fb!=fb);++freed_fbs;return 0; }
int drmIoctl(int fd, unsigned long request, void *data)
{ (void)fd; (void)request; (void)data; assert(false); return -1; }
int pixman_image_unref(pixman_image_t *image) { (void)image; assert(false); return 0; }
void pixman_renderer_output_destroy(struct weston_output *output) { (void)output; assert(false); }
void gbm_surface_release_buffer(struct gbm_surface *surface, struct gbm_bo *bo)
{ assert(surface==(void *)(uintptr_t)3 && releasable_bo && bo==releasable_bo && release_kms && release_kms->current_fb!=releasable_fb);++freed_bos; }
void gbm_surface_destroy(struct gbm_surface *surface) { (void)surface; assert(false); }
int pen_input_create(struct weston_compositor *c, const struct pen_kms *kms, struct pen_input **input)
{ (void)c; (void)kms; *input = NULL; return 0; }
void pen_input_destroy(struct pen_input *input) { assert(!input); }
bool pen_input_trace_start(struct pen_input *input, uint64_t now)
{
    assert(!input && now); ++input_trace_starts;
    if (trace_allocation_failure) return false;
    input_trace_started = now;
    return true;
}
void pen_input_trace_stop(struct pen_input *input, uint64_t now)
{ assert(!input && now >= input_trace_started); input_trace_stopped = now; }

/* ASan retains the backend's static output API table. These entries are not
 * part of capture transport and must never execute in this harness. */
int pen_parent_hide(struct pen_parent *parent)
{ (void)parent;assert(false);return -1; }
int pen_parent_close(struct pen_parent *parent)
{ (void)parent;assert(false);return -1; }
int pen_parent_submit(struct pen_parent *parent,int fd,unsigned pitch,unsigned offset,
                      uint32_t epoch,uint32_t key,void *token)
{ (void)parent;(void)fd;(void)pitch;(void)offset;(void)epoch;(void)key;(void)token;assert(false);return -1; }
union gbm_bo_handle gbm_bo_get_handle(struct gbm_bo *bo)
{ (void)bo;assert(false);return (union gbm_bo_handle){.u32=0}; }
int pen_kms_dispatch(struct pen_kms *kms)
{ (void)kms; assert(false); return -1; }
int pen_kms_resume(struct pen_kms *kms)
{ (void)kms; assert(false); return -1; }
int pen_kms_display_active(struct pen_kms *kms)
{ (void)kms; assert(false); return -1; }
bool pen_rotation_can_present(const struct pen_rotation *rotation,uint32_t epoch)
{ assert(!rotation && !epoch); return true; }
void pen_rotation_presented(struct pen_rotation *rotation,uint32_t epoch)
{ assert(!rotation && !epoch); }
void pen_rotation_destroy(struct pen_rotation *rotation)
{ assert(!rotation); }
void pen_input_set_display_visible(struct pen_input *input, bool visible)
{ assert(!input); input_visible=visible; }
int wl_list_empty(const struct wl_list *list) { return list->next == list; }
void wl_list_insert(struct wl_list *list, struct wl_list *element)
{
    element->next = list->next; element->prev = list;
    list->next->prev = element; list->next = element;
}
void wl_list_init(struct wl_list *list) { list->next = list->prev = list; }
void wl_list_remove(struct wl_list *element)
{ element->next->prev = element->prev; element->prev->next = element->next; }
void weston_output_release(struct weston_output *base)
{
    struct pen_output *output = container_of(base, struct pen_output, base);
    struct pen_backend *b = backend(base->compositor);
    /* Core release detaches heads and unlinks the output without calling the
     * backend disable hook. Unknown scanout storage must survive this step. */
    assert(b->retain_scanout && output->renderer_initialized && !b->output);
    assert(output->gpu.bo && !output->finish_timer && !output->fence_source);
    struct weston_head *head, *next;
    wl_list_for_each_safe(head, next, &base->head_list, output_link) {
        wl_list_remove(&head->output_link); wl_list_init(&head->output_link);
        head->output = NULL;
    }
    wl_list_remove(&base->link); wl_list_init(&base->link);
    base->enabled = false;
    ++output_releases;
}
void weston_head_release(struct weston_head *head)
{
    assert(!head->output && wl_list_empty(&head->output_link));
    wl_list_remove(&head->compositor_link);
    ++head_releases;
}
void weston_compositor_shutdown(struct weston_compositor *c)
{
    struct weston_output *output, *next;
    wl_list_for_each_safe(output, next, &c->output_list, link) output->destroy(output);
    wl_list_for_each_safe(output, next, &c->pending_output_list, link) output->destroy(output);
    ++shutdowns;
}
void gbm_device_destroy(struct gbm_device *device) { (void)device; assert(false); }
void weston_head_init(struct weston_head *head, const char *name) { (void)head; (void)name; assert(false); }
void weston_head_set_monitor_strings(struct weston_head *head, const char *make, const char *model, const char *serial)
{ (void)head; (void)make; (void)model; (void)serial; assert(false); }
void weston_head_set_connection_status(struct weston_head *head, bool connected)
{ (void)head; (void)connected; assert(false); }
void weston_compositor_add_head(struct weston_compositor *c, struct weston_head *head)
{ (void)c; (void)head; assert(false); }

int wl_event_source_remove(struct wl_event_source *source)
{
    assert(source); ++removed; return 0;
}
int wl_event_source_timer_update(struct wl_event_source *source, int timeout)
{
    assert(source); last_timeout = timeout; return 0;
}
struct wl_event_loop *wl_display_get_event_loop(struct wl_display *display)
{ (void)display; return (struct wl_event_loop *)(uintptr_t)2; }
struct wl_event_source *wl_event_loop_add_idle(struct wl_event_loop *loop,
                                               wl_event_loop_idle_func_t fn,void *data)
{
    assert(loop && !pending_idle);
    if(reject_idle)return NULL;
    pending_idle=fn;idle_data=data;
    return (struct wl_event_source *)(uintptr_t)8;
}
void weston_output_damage(struct weston_output *output) { assert(output); ++damages; }
void weston_output_finish_frame(struct weston_output *output, const struct timespec *stamp, uint32_t flags)
{
    assert(output);
    if(stamp){
        struct pen_output *o=container_of(output,struct pen_output,base);
        struct pen_backend *b=backend(output->compositor);
        assert(output->repaint_status==REPAINT_AWAITING_COMPLETION && !flags);
        assert(stamp==&o->presented && !present_failure);
        if(b->use_gl)assert(o->gpu.fb==b->kms.current_fb && o->gpu.bo && !o->pending.bo);
        else assert(b->kms.current_fb==o->cpu[0].fb || b->kms.current_fb==o->cpu[1].fb);
        output->repaint_status=REPAINT_SCHEDULED;++presented_finishes;
    }else assert(flags == WP_PRESENTATION_FEEDBACK_INVALID);
    ++finishes;
}
int gbm_bo_get_fd(struct gbm_bo *bo) { assert(bo); return dup(fake_prime); }
uint32_t gbm_bo_get_stride_for_plane(struct gbm_bo *bo, int plane) { assert(bo && !plane); return 1088; }
uint32_t gbm_bo_get_offset(struct gbm_bo *bo, int plane) { assert(bo && !plane); return 0; }
int drmPrimeHandleToFD(int fd, uint32_t handle, uint32_t flags, int *prime)
{
    assert(fd == 7 && handle == 8 && flags == (DRM_CLOEXEC | DRM_RDWR));
    *prime = dup(fake_prime); return *prime < 0 ? -1 : 0;
}
int pixman_image_get_stride(pixman_image_t *image) { assert(image); return 1088; }

static struct pen_capture_message receive(int fd, bool expect_prime)
{
    struct pen_capture_message message;
    struct iovec io = { .iov_base = &message, .iov_len = sizeof(message) };
    union { struct cmsghdr alignment; char bytes[CMSG_SPACE(sizeof(int))]; } control = { 0 };
    struct msghdr header = { .msg_iov = &io, .msg_iovlen = 1,
        .msg_control = control.bytes, .msg_controllen = sizeof(control.bytes) };
    assert(recvmsg(fd, &header, MSG_CMSG_CLOEXEC) == sizeof(message));
    struct cmsghdr *item = CMSG_FIRSTHDR(&header);
    if (expect_prime) {
        assert(item && item->cmsg_level == SOL_SOCKET && item->cmsg_type == SCM_RIGHTS);
        int prime; memcpy(&prime, CMSG_DATA(item), sizeof(prime));
        assert(prime >= 0 && (fcntl(prime, F_GETFD) & FD_CLOEXEC)); close(prime);
    } else assert(!item);
    return message;
}

static void presentation_callbacks(void)
{
    struct pen_backend backend = { .kms = { .fd = 7, .crtc = 68, .mode = {.vrefresh=60} }, .kernel_clock = true };
    struct weston_compositor c = { .backend = &backend.base, .presentation_clock = CLOCK_MONOTONIC };
    struct pen_output output = { .base = { .compositor = &c, .repaint_status=REPAINT_AWAITING_COMPLETION },
        .mode = { .refresh = 60000 }, .prefer_60hz=true,
        .finish_timer = (struct wl_event_source *)(uintptr_t)1, .fence_fd = -1 };
    struct pen_frame frame = { .fb = 200 };
    assert(!present(&output, &frame));
    assert(input_visible);
    assert(output.presentation.hardware_frames == 1 && output.presentation.reported_ns == last_kernel_timestamp);
    assert(backend.kms.current_fb == 200 && !presentation_exit);
    assert(output.finish_idle && pending_idle && idle_data==&output);
    unsigned completed=presented_finishes;
    output.cpu[0].fb=200;
    pending_idle(idle_data);pending_idle=NULL;
    assert(!output.finish_idle && presented_finishes==completed+1);
    reject_idle=true;last_timeout=0;
    assert(!present(&output,&frame) && !output.finish_idle && !pending_idle && last_timeout==1);
    reject_idle=false;
    backend.kms.mode.vrefresh=50;last_timeout=0;
    assert(!present(&output,&frame) && !output.finish_idle && !pending_idle && last_timeout==1);
    backend.kms.mode.vrefresh=60;output.prefer_60hz=false;last_timeout=0;
    assert(!present(&output,&frame) && !output.finish_idle && !pending_idle && last_timeout==1);
    sequence_behavior = 1; frame.fb = 201;
    assert(!present(&output, &frame));
    assert(output.presentation.invalid_samples == 1 && output.presentation.reported_ns < last_kernel_timestamp);
    assert(backend.kms.current_fb == 201 && !presentation_exit);
    sequence_behavior = 2;
    assert(!present(&output, &frame));
    assert(backend.sequence_disabled && output.presentation.query_errors == 1);
    int reads = sequence_reads;
    assert(!present(&output, &frame) && sequence_reads == reads);
    backend.kernel_clock = false;
    assert(!present(&output, &frame) && sequence_reads == reads);
    presentation_clock_bad = true; frame.fb = 202;
    assert(present(&output, &frame) < 0 && presentation_exit == 93);
    assert(backend.kms.current_fb == 202); /* Still owned, not prematurely freed. */
    puts("Production present callbacks: kernel/fallback clocks and retained commit ownership passed");
}

static void retained_shutdown(void)
{
    for (int fault = 0; fault < 3; ++fault) {
        struct pen_backend *b = calloc(1, sizeof(*b));
        struct pen_output *output = calloc(1, sizeof(*output));
        struct weston_head *head = calloc(1, sizeof(*head));
        assert(b && output && head);
        struct weston_compositor c = { .backend = &b->base };
        wl_list_init(&c.head_list); wl_list_init(&c.output_list); wl_list_init(&c.pending_output_list);
        b->kms.fd = 7; b->kms.current_fb = 100; b->use_gl = true; b->output = output;
        b->gbm = (struct gbm_device *)(uintptr_t)1;
        output->base.compositor = &c; output->base.destroy = destroy_output;
        output->base.enabled = true;
        output->renderer_initialized = true;
        output->refresh_dir=output->refresh_watch=-1;
        output->capture_server = output->capture_client = output->fence_fd = -1;
        output->gpu.bo = (struct gbm_bo *)(uintptr_t)1;
        output->pending.bo = fault == 1 ? (struct gbm_bo *)(uintptr_t)2 : NULL;
        output->gpu_fault = fault == 2;
        output->finish_timer = (struct wl_event_source *)(uintptr_t)3;
        wl_list_init(&output->base.head_list);
        wl_list_insert(&c.output_list, &output->base.link);
        head->output = &output->base;
        wl_list_insert(&output->base.head_list, &head->output_link);
        wl_list_insert(&c.head_list, &head->compositor_link);
        disable_failure = fault == 0;
        int releases = output_releases, heads = head_releases;
        destroy_backend(&c);
        assert(b->retain_scanout && !b->output && output_releases == releases + 1);
        assert(head_releases == heads + 1 && wl_list_empty(&c.head_list));
        assert(wl_list_empty(&c.output_list) && wl_list_empty(&c.pending_output_list));
        assert(output->gpu.bo && output->renderer_initialized);
        assert(b->kms.current_fb == (fault == 0 ? 100 : 0));
        /* The process exit owns these quarantined allocations. Free only the
         * harness records, never their fake BO/GBM resources. */
        free(output); free(b);
    }
    assert(shutdowns == 3);
    puts("Production retained shutdown: core heads/outputs released without freeing uncertain scanout");
}

static void completion_ownership(void)
{
    for(unsigned test=0;test<6;++test){
        bool gpu=test!=2 && test!=3;
        struct pen_backend b={.kms={.fd=7,.crtc=68,.current_fb=100},.use_gl=gpu};
        struct weston_compositor c={.backend=&b.base,.presentation_clock=CLOCK_MONOTONIC};
        struct pen_output o={.base={.compositor=&c,
            .repaint_status=(test==1 || test==2)?REPAINT_SCHEDULED:REPAINT_AWAITING_COMPLETION},
            .mode={.refresh=60000},.finish_timer=(void *)(uintptr_t)1,.fence_fd=-1,
            .surface=(void *)(uintptr_t)3};
        if(gpu){
            o.gpu=(struct pen_frame){.fb=100,.bo=(void *)(uintptr_t)1};
            o.pending=(struct pen_frame){.fb=200,.bo=(void *)(uintptr_t)2};
        }else o.cpu[0].fb=200;
        releasable_fb=100;releasable_bo=(void *)(uintptr_t)1;release_kms=&b.kms;
        freed_fbs=freed_bos=0;last_timeout=-1;
        unsigned old=presented_finishes;
        if(test==5)o.presentation.reported_ns=monotonic_ns();
        presentation_exit=0;presentation_clock_bad=test==5;present_failure=test==4;
        unsigned damage_before=damage_subtractions;
        int result=present(&o,gpu?&o.pending:&o.cpu[0]);
        /* Damage may have arrived after render/fence submission. Completion
         * owns the prepared FB, not newer compositor damage. */
        assert(damage_subtractions==damage_before);
        if(test>=4){
            assert(result<0 && presentation_exit==93 && presented_finishes==old && last_timeout==-1);
            assert(b.kms.current_fb==(test==4?100u:200u));
            assert((test==4?o.pending.bo:o.gpu.bo)==(void *)(uintptr_t)2);
        }else{
            /* The supported path defers completion. Advance core as the real
             * repaint caller does, then execute the actual finish callback;
             * neither CPU nor GPU may report an uncommitted target. */
            assert(!result && presented_finishes==old && last_timeout==1);
            if(o.base.repaint_status==REPAINT_SCHEDULED)o.base.repaint_status=REPAINT_AWAITING_COMPLETION;
            assert(finish_frame(&o)==1 && presented_finishes==old+1);
            assert(o.base.repaint_status==REPAINT_SCHEDULED);
        }
        assert(freed_fbs==(gpu && test!=4?1u:0u) && freed_bos==freed_fbs);
    }
    releasable_fb=0;releasable_bo=NULL;release_kms=NULL;
    present_failure=presentation_clock_bad=false;presentation_exit=0;
    puts("Production completion callbacks: CPU/GPU defer once, committed ownership is verified and failures retain scanout");
}

int main(void)
{
    fake_prime = open("/dev/null", O_RDONLY | O_CLOEXEC);
    assert(fake_prime >= 0);
    struct weston_compositor c = { 0 };
    struct pen_backend b = { .use_gl = true, .kms = { .fd = 7, .current_fb = 100,
        .plane = 75, .width = 266, .height = 960, .format = DRM_FORMAT_XRGB8888 } };
    c.backend = &b.base;
    struct pen_output output = { .base = { .compositor = &c, .repaint_status = REPAINT_AWAITING_COMPLETION }, .capture_client = -1,
        .capture_server = -1,
        .gpu = { .bo = (struct gbm_bo *)(uintptr_t)1, .fb = 100 } };
    int pair[2]; assert(!socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, pair));
    output.capture_client = pair[0];
    output.capture_timer = (struct wl_event_source *)(uintptr_t)1;
    output.capture_client_source = (struct wl_event_source *)(uintptr_t)2;
    struct pen_capture_message request = { .magic = PEN_CAPTURE_MAGIC, .version = 1, .op = PEN_CAPTURE_HOLD };
    assert(send(pair[1], &request, sizeof(request), 0) == sizeof(request));
    capture_command(pair[0], 0, &output);
    struct pen_capture_message reply = receive(pair[1], true);
    assert(!reply.error && reply.fb == 100 && reply.plane == 75 && reply.pitch == 1088);
    assert(output.capturing && output.capture_serial == 1 && last_timeout == 2000);
    output.capture_deferred = true;
    reply.op = PEN_CAPTURE_RELEASE;
    assert(send(pair[1], &reply, sizeof(reply), 0) == sizeof(reply));
    capture_command(pair[0], 0, &output);
    receive(pair[1], false);
    assert(!output.capturing && !output.capture_deferred && output.capture_client == -1);
    assert(damages == 1 && finishes == 1 && removed == 2);
    close(pair[1]);
    /* Disconnect / expiry restores a deferred cycle without freeing scanout. */
    assert(!socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, pair));
    output.capture_client = pair[0]; output.capturing = output.capture_deferred = true;
    capture_expired(&output);
    assert(damages == 2 && finishes == 2 && b.kms.current_fb == 100);
    close(pair[1]);
    /* A retained BO is not sufficient: only the actual scanout FB is readable. */
    assert(!socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, pair));
    output.capture_client = pair[0]; output.gpu.fb = 99;
    assert(send(pair[1], &request, sizeof(request), 0) == sizeof(request));
    capture_command(pair[0], 0, &output); reply = receive(pair[1], false);
    assert(reply.error == ENOENT && !output.capturing && b.kms.current_fb == 100);
    output.gpu.fb = 100; close(pair[1]);
    /* No completed FB or an in-flight GPU render cannot be leased. */
    assert(!socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, pair));
    output.capture_client = pair[0]; output.pending.bo = (struct gbm_bo *)(uintptr_t)1;
    assert(send(pair[1], &request, sizeof(request), 0) == sizeof(request));
    capture_command(pair[0], 0, &output);
    reply = receive(pair[1], false);
    assert(reply.error == EBUSY && !output.capturing && b.kms.current_fb == 100);
    close(pair[1]);
    output.capturing = output.capture_deferred = true;
    output.base.repaint_status = REPAINT_NOT_SCHEDULED;
    capture_close(&output);
    assert(damages == 2 && finishes == 2 && !output.capturing && !output.capture_deferred);
    /* Stats neither lease a buffer nor disturb an in-flight/deferred frame. */
    pen_frame_record(&output.metrics,1000000000,1000001000);
    pen_frame_record(&output.metrics,1030000000,1030001000);
    assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair));
    output.capture_client=pair[0];request.op=PEN_CAPTURE_STATS;
    assert(send(pair[1],&request,sizeof(request),0)==sizeof(request));
    capture_command(pair[0],0,&output);
    struct pen_frame_stats statistics;
    assert(recv(pair[1],&statistics,sizeof(statistics),MSG_TRUNC)==sizeof(statistics));
    assert(statistics.op==PEN_CAPTURE_STATS && statistics.commits==2 && statistics.interval_count==2 && statistics.clock_ticks>0);
    assert(statistics.intervals_ns[1]==30000000 && statistics.commit_total_ns==2000);
    assert(!output.capturing && output.capture_client==-1 && b.kms.current_fb==100);
    assert(output.pending.bo && damages==2 && finishes==2);
    close(pair[1]);
    /* Timing controls never lease/export a framebuffer or restart a repaint. */
    b.output = &output; output.base.width = 960; output.base.height = 266;
    trace_allocation_failure = true;
    assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair));
    output.capture_client=pair[0];request.op=PEN_CAPTURE_TRACE_START;
    assert(send(pair[1],&request,sizeof(request),0)==sizeof(request));
    capture_command(pair[0],0,&output);reply=receive(pair[1],false);close(pair[1]);
    assert(reply.error==ENOMEM && output.trace && !output.trace->active && !input_trace_started);
    trace_allocation_failure = false;
    assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair));
    output.capture_client=pair[0];request.op=PEN_CAPTURE_TRACE_START;
    assert(send(pair[1],&request,sizeof(request),0)==sizeof(request));
    capture_command(pair[0],0,&output);reply=receive(pair[1],false);close(pair[1]);
    assert(!reply.error && output.trace && output.trace->active && output.pending.bo);
    assert(input_trace_started==output.trace->started_ns && input_trace_starts==2);
    trace_client_commit(&c,32,32);assert(!output.trace->client_serial);
    trace_client_commit(&c,960,266);assert(output.trace->client_serial==1);
    assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair));
    output.capture_client=pair[0];request.op=PEN_CAPTURE_TRACE_START;
    assert(send(pair[1],&request,sizeof(request),0)==sizeof(request));
    capture_command(pair[0],0,&output);reply=receive(pair[1],false);close(pair[1]);
    assert(reply.error==EBUSY && output.trace->client_serial==1);
    assert(input_trace_starts==2);
    assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair));
    output.capture_client=pair[0];request.op=PEN_CAPTURE_TRACE_READ;
    assert(send(pair[1],&request,sizeof(request),0)==sizeof(request));
    capture_command(pair[0],0,&output);
    struct pen_trace_chunk trace;
    assert(recv(pair[1],&trace,sizeof(trace),MSG_TRUNC)==sizeof(trace) && trace.error==EBUSY);
    close(pair[1]);
    uint64_t now=output.trace->client_ns+10;
    pen_trace_begin(output.trace,now,now-1);
    output.trace->pending.render_done_ns=now+1;output.trace->pending.fence_armed_ns=now+2;
    output.trace->pending.fence_ready_ns=now+3;output.trace->pending.atomic_begin_ns=now+4;
    output.trace->pending.atomic_done_ns=now+5;pen_trace_finish(output.trace,now+6);
    assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair));
    output.capture_client=pair[0];request.op=PEN_CAPTURE_TRACE_STOP;
    assert(send(pair[1],&request,sizeof(request),0)==sizeof(request));
    capture_command(pair[0],0,&output);reply=receive(pair[1],false);close(pair[1]);
    assert(!reply.error && !output.trace->active);
    assert(input_trace_stopped==output.trace->stopped_ns);
    assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair));
    output.capture_client=pair[0];request.op=PEN_CAPTURE_TRACE_READ;request.serial=0;
    assert(send(pair[1],&request,sizeof(request),0)==sizeof(request));
    capture_command(pair[0],0,&output);
    assert(recv(pair[1],&trace,sizeof(trace),MSG_TRUNC)==sizeof(trace));close(pair[1]);
    assert(!trace.error && trace.count==1 && trace.total==1 && trace.records[0].client_serial==1);
    assert(output.pending.bo && !output.capturing && b.kms.current_fb==100 && damages==2 && finishes==2);
    capture_close(&output);assert(!output.trace);
    /* Output teardown must stop the gate trace as well as frame tracing. */
    assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair));
    output.capture_client=pair[0];request.op=PEN_CAPTURE_TRACE_START;
    assert(send(pair[1],&request,sizeof(request),0)==sizeof(request));
    capture_command(pair[0],0,&output);reply=receive(pair[1],false);close(pair[1]);
    assert(!reply.error && output.trace->active);
    input_trace_stopped=0;
    capture_close(&output);
    assert(!output.trace && input_trace_stopped>=input_trace_started);
    /* Retaining uncertain scanout/GPU storage does not retain callbacks into
     * a compositor that is being destroyed. Do not signal a rendering fence
     * or free a BO merely to make the shutdown case appear successful. */
    for (int fault = 0; fault < 3; ++fault) {
        b.kms.current_fb = 100; b.retain_scanout = false;
        disable_failure = fault == 0;
        output.renderer_initialized = true;
        output.refresh_dir=output.refresh_watch=-1;
        output.pending.bo = fault == 2 ? NULL : (struct gbm_bo *)(uintptr_t)1;
        output.gpu_fault = fault == 2;
        output.finish_timer = (struct wl_event_source *)(uintptr_t)3;
        output.fence_source = (struct wl_event_source *)(uintptr_t)4;
        output.fence_timer = (struct wl_event_source *)(uintptr_t)5;
        int fence = dup(fake_prime); assert(fence >= 0); output.fence_fd = fence;
        int before = removed;
        assert(disable(&output.base) < 0 && b.retain_scanout && output.renderer_initialized);
        assert(!output.finish_timer && !output.fence_source && !output.fence_timer);
        assert(output.fence_fd == -1 && fcntl(fence, F_GETFD) < 0 && errno == EBADF);
        assert(removed == before + 3 && output.gpu.bo);
        assert(fault == 2 || output.pending.bo);
        assert(b.kms.current_fb == (fault == 0 ? 100 : 0));
    }
    retained_shutdown();
    close(fake_prime);
    presentation_callbacks();
    completion_ownership();
    /* Run the real metadata callbacks; inspection must be absent outside the
     * explicit trace, capped within it and must not own/close source FDs. */
    struct weston_compositor source_c = {0};
    struct pen_backend source_b = {0};
    struct pen_output source_output = {0};
    struct pen_frame_trace source_trace = {0};
    source_c.backend = &source_b.base; source_b.output = &source_output;
    source_output.base.compositor = &source_c;
    source_output.base.width = 960; source_output.base.height = 266;
    source_output.trace = &source_trace;
    trace_source_commit(&source_c, (void *)(uintptr_t)1, (void *)(uintptr_t)2);
    assert(!shm_queries && !source_trace.source_samples);
    int metadata_fd = open("/dev/null", O_RDONLY | O_CLOEXEC); assert(metadata_fd >= 0);
    struct weston_buffer buffer = { .width = 960, .height = 266,
        .resource = (struct wl_resource *)(uintptr_t)1 };
    struct weston_surface s = { .width = 960, .height = 266, .acquire_fence_fd = metadata_fd };
    pixman_region32_init(&s.opaque);
    s.buffer_ref.buffer = &buffer;
    s.buffer_viewport.buffer.scale = 1;
    s.buffer_viewport.buffer.src_width = wl_fixed_from_int(-1);
    s.buffer_viewport.surface.width = s.buffer_viewport.surface.height = -1;
    struct weston_view view = { .surface = &s, .alpha = 1.0f, .output_mask = 1 };
    pen_trace_start(&source_trace, 100, true);
    trace_source_commit(&source_c, &s, &view);
    assert(!shm_queries); /* No matching client commit yet. */
    pen_trace_client(&source_trace, 101);
    s.height = 32; trace_source_commit(&source_c, &s, &view); s.height = 266;
    assert(!shm_queries);
    trace_source_commit(&source_c, &s, &view);
    assert(source_trace.source_samples == 1 && shm_queries == 1);
    assert(strstr(metadata_log, "client=1 surface=960x266 buffer=960x266") &&
        strstr(metadata_log, "resource=1 shm=0 layout=unknown acquire=1") &&
        strstr(metadata_log, "viewport_source=0"));
    assert(s.buffer_ref.buffer == &buffer && s.acquire_fence_fd == metadata_fd);
    assert(fcntl(metadata_fd, F_GETFD) >= 0);
    source_is_shm = true;
    trace_source_commit(&source_c, &s, &view);
    assert(shm_queries == 1 && source_trace.source_samples == 1); /* Same phase does not sample again. */
    pen_trace_client(&source_trace, UINT64_C(5000000100));
    source_is_shm = false;
    source_has_dmabuf = true;
    source_dmabuf.attributes = (struct dmabuf_attributes){ .width = 960, .height = 266,
        .n_planes = 1, .format = DRM_FORMAT_ARGB8888, .stride = { 3840 }, .modifier = { DRM_FORMAT_MOD_LINEAR } };
    pixman_region32_union_rect(&s.opaque, &s.opaque, 0, 0, 960, 266);
    trace_source_commit(&source_c, &s, &view);
    assert(strstr(metadata_log, "shm=0 layout=attributes") && strstr(metadata_log, "dmabuf=1 planes=1"));
    assert(strstr(metadata_log, "stride0=3840 offset0=0 modifier0=0") && strstr(metadata_log, "opaque_full=1"));
    assert(strstr(metadata_log, "phase=1 elapsed_ns=5000000000"));
    pen_trace_client(&source_trace, UINT64_C(8000000100));
    buffer.resource = NULL;
    trace_source_commit(&source_c, &s, &view);
    assert(strstr(metadata_log, "resource=0 shm=0") && shm_queries == 2);
    trace_source_commit(&source_c, (void *)(uintptr_t)1, (void *)(uintptr_t)2);
    assert(source_trace.source_samples == 3 && shm_queries == 2);
    wl_list_init(&source_output.base.paint_node_z_order_list);
    struct weston_view hidden = { .output_mask = 2 };
    struct weston_paint_node first = { .view = &view }, second = { .view = &hidden };
    view.plane = &source_c.primary_plane;
    wl_list_insert(&source_output.base.paint_node_z_order_list, &first.z_order_link);
    wl_list_insert(&source_output.base.paint_node_z_order_list, &second.z_order_link);
    pen_trace_start(&source_trace, 100, true); pen_trace_client(&source_trace, 101);
    pen_trace_begin(&source_trace, 101, 101);
    trace_scene(&source_output);
    assert(strstr(metadata_log, "visible=1 primary=1"));
    source_output.base.id = 32;
    trace_scene(&source_output); assert(source_trace.scene_samples == 1);
    source_output.base.id = 0;
    hidden.output_mask = 1;
    pen_trace_begin(&source_trace, 101, 101);
    trace_scene(&source_output);
    assert(source_trace.scene_samples == 1);
    pen_trace_begin(&source_trace, UINT64_C(5000000100), 101);
    trace_scene(&source_output);
    assert(strstr(metadata_log, "visible=2 primary=1"));
    pen_trace_begin(&source_trace, UINT64_C(8000000100), 101);
    trace_scene(&source_output);
    trace_scene(&source_output); assert(source_trace.scene_samples == 3);
    pen_trace_start(&source_trace, 200, true);
    assert(!source_trace.source_samples && !source_trace.scene_samples);
    assert(!source_trace.source_sample_mask && !source_trace.scene_sample_mask);
    pen_trace_client(&source_trace, 201);
    buffer.resource = (struct wl_resource *)(uintptr_t)1;
    source_is_shm = true; source_has_dmabuf = false;
    trace_source_commit(&source_c, &s, &view);
    assert(strstr(metadata_log, "shm=1 layout=unknown") && strstr(metadata_log, "dmabuf=0"));
    /* Invalid plane counts are reported but never index the attribute arrays. */
    buffer.resource = (struct wl_resource *)(uintptr_t)1;
    source_is_shm = false; source_has_dmabuf = true;
    for (int planes = -1; planes <= MAX_DMABUF_PLANES + 1; ++planes) {
        pen_trace_start(&source_trace, 200, true); pen_trace_client(&source_trace, 201);
        source_dmabuf.attributes.n_planes = planes;
        trace_source_commit(&source_c, &s, &view);
        assert(strstr(metadata_log, planes >= 1 && planes <= MAX_DMABUF_PLANES ? "layout=attributes" : "layout=unknown"));
    }
    pen_trace_stop(&source_trace, 201);
    unsigned before_queries = shm_queries + dmabuf_queries;
    trace_source_commit(&source_c, (void *)(uintptr_t)1, (void *)(uintptr_t)2);
    assert(shm_queries + dmabuf_queries == before_queries);
    pixman_region32_fini(&s.opaque);
    close(metadata_fd);
    puts("Production capture lease and bounded source/scene callbacks passed: off/stop guards, caps, metadata and no FD ownership change");
    return 0;
}
