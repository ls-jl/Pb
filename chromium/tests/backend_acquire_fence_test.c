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
 * Compile the actual backend callbacks with explicit Wayland/KMS boundaries.
 * Eventfds supply readiness only; the sync-file ioctl is mocked separately.
 */
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/sync_file.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/eventfd.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include <pixman.h>
#include <wayland-util.h>

static int consumer_fd, source_status, source_error;
static unsigned queries;
static int sync_ioctl(int fd, unsigned long request, struct sync_file_info *info)
{
    const struct sync_file_info zero = { 0 };
    assert(fd >= 0 && request == SYNC_IOC_FILE_INFO && !memcmp(info, &zero, sizeof(zero)));
    ++queries;
    if (fd != consumer_fd && source_error) { errno = source_error; return -1; }
    info->status = fd == consumer_fd ? 1 : source_status;
    info->num_fences = 1;
    return 0;
}
#define ioctl sync_ioctl
#include "pen-acquire-fences.h"
#undef ioctl

#define WL_EVENT_READABLE 1u
struct wl_event_source { int fd; bool removed; };
struct wl_event_loop { int unused; };
struct weston_plane { int unused; };
struct weston_compositor { void *wl_display; struct weston_plane primary_plane; };
struct weston_output {
    struct weston_compositor *compositor;
    struct wl_list paint_node_z_order_list;
    pixman_region32_t region;
};
struct weston_surface { int acquire_fence_fd; struct { void *buffer; } buffer_ref; };
struct weston_view {
    struct weston_plane *plane;
    struct { pixman_region32_t boundingbox; } transform;
    pixman_region32_t clip;
};
struct weston_paint_node {
    struct wl_list z_order_link;
    struct weston_view *view;
    struct weston_surface *surface;
};
struct pen_frame { void *bo; uint32_t fb; };
struct pen_frame_timing { uint64_t fence_ready_ns; };
struct pen_backend { bool use_gl; };
struct pen_output {
    struct weston_output base;
    bool gpu_fault;
    int fence_fd;
    struct wl_event_source *fence_source, *fence_timer;
    struct pen_acquire_fences acquire_fences;
    struct pen_frame pending;
    void *trace;
};
static struct pen_backend instance = { .use_gl = true };
static struct weston_compositor compositor;
static struct wl_event_loop loop;
static struct wl_event_source sources[8];
static unsigned source_count, presents;
static int exit_code;
static bool watch_failure;
struct pen_backend *backend(struct weston_compositor *c) { assert(c == &compositor); return &instance; }
int wl_event_source_remove(struct wl_event_source *s) { assert(s && !s->removed); s->removed = true; return 0; }
struct wl_event_loop *wl_display_get_event_loop(void *display) { (void)display; return &loop; }
struct wl_event_source *wl_event_loop_add_fd(struct wl_event_loop *l, int fd, uint32_t mask,
    int (*callback)(int,uint32_t,void*), void *data)
{
    assert(l == &loop && fd >= 0 && mask == WL_EVENT_READABLE && callback && data);
    if (watch_failure) { errno = ENOMEM; return NULL; }
    assert(source_count < sizeof(sources) / sizeof(sources[0]));
    sources[source_count] = (struct wl_event_source){ .fd = fd };
    return &sources[source_count++];
}
void weston_log(const char *format, ...) { assert(format); }
void weston_compositor_exit_with_code(struct weston_compositor *c, int code) { assert(c == &compositor); exit_code = code; }
struct pen_frame_timing *pen_trace_current(void *trace) { (void)trace; return NULL; }
uint64_t monotonic_ns(void) { return 42; }
int present(struct pen_output *output, struct pen_frame *frame)
{ assert(!output->gpu_fault && frame == &output->pending && frame->fb == 123); ++presents; return 0; }

static bool intersect_failure, subtract_failure;
pixman_bool_t test_intersect(pixman_region32_t *dst, const pixman_region32_t *a, const pixman_region32_t *b)
{
    if (intersect_failure) { pixman_region32_clear(dst); return 0; }
    return pixman_region32_intersect(dst,a,b);
}
pixman_bool_t test_subtract(pixman_region32_t *dst, const pixman_region32_t *a, const pixman_region32_t *b)
{
    if (subtract_failure) { pixman_region32_clear(dst); return 0; }
    return pixman_region32_subtract(dst,a,b);
}
#define pixman_region32_intersect test_intersect
#define pixman_region32_subtract test_subtract
#include "backend-acquire-callbacks.inc"
#undef pixman_region32_intersect
#undef pixman_region32_subtract

static int setup(struct pen_output *output, bool ready)
{
    memset(output, 0, sizeof(*output));
    memset(sources, 0, sizeof(sources));
    presents = source_count = 0; exit_code = 0; watch_failure = false;
    source_status = 1; source_error = 0;
    consumer_fd = eventfd(1, EFD_CLOEXEC | EFD_NONBLOCK);
    int source = eventfd(ready, EFD_CLOEXEC | EFD_NONBLOCK);
    assert(consumer_fd >= 0 && source >= 0);
    output->base.compositor = &compositor;
    output->fence_fd = consumer_fd;
    output->pending = (struct pen_frame){ .bo = (void *)(uintptr_t)1, .fb = 123 };
    output->fence_source = &sources[source_count++];
    output->fence_timer = &sources[source_count++];
    assert(!pen_acquire_fences_add(&output->acquire_fences, source));
    return source;
}
static void retained(const struct pen_output *output)
{
    assert(exit_code == 93 && !presents && output->gpu_fault);
    assert(output->pending.bo == (void *)(uintptr_t)1 && output->pending.fb == 123);
    assert(!output->fence_source && !output->fence_timer && output->fence_fd == -1);
    assert(!output->acquire_fences.count);
}
static void failed_source(void)
{
    struct pen_output output;
    int source = setup(&output, true);
    source_status = -EIO;
    fence_ready(output.fence_fd, WL_EVENT_READABLE, &output);
    retained(&output);
    assert(fcntl(source,F_GETFD) >= 0); close(source);
    source = setup(&output, true); source_error = ENOTTY;
    fence_ready(output.fence_fd, WL_EVENT_READABLE, &output);
    retained(&output); close(source);
}
static void ordinary_output(void)
{
    struct pen_output output;
    int source = setup(&output,true);
    pen_acquire_fences_clear(&output.acquire_fences);
    unsigned before = queries;
    fence_ready(output.fence_fd,WL_EVENT_READABLE,&output);
    assert(presents == 1 && !exit_code && !output.gpu_fault && queries == before + 1);
    assert(!output.fence_source && !output.fence_timer && output.fence_fd == -1);
    close(source);
}
static void deferred_source(void)
{
    for (unsigned reason = 0; reason < 3; ++reason) {
        struct pen_output output;
        int source = setup(&output, reason != 0);
        if (reason == 1) source_status = 0;
        if (reason == 2) source_error = EINTR;
        struct wl_event_source *deadline = output.fence_timer;
        int previous = output.fence_fd;
        fence_ready(previous, WL_EVENT_READABLE, &output);
        assert(!presents && !exit_code && !output.gpu_fault);
        assert(output.fence_fd != previous && output.fence_fd >= 0);
        assert(output.fence_timer == deadline && !deadline->removed && output.acquire_fences.count == 1);
        assert(fcntl(previous,F_GETFD) < 0 && errno == EBADF);
        assert(output.pending.fb == 123 && output.pending.bo);
        if (reason == 0) assert(!eventfd_write(source,1));
        source_status = 1; source_error = 0;
        fence_ready(output.fence_fd, WL_EVENT_READABLE, &output);
        assert(presents == 1 && !exit_code && !output.gpu_fault);
        assert(deadline->removed && !output.acquire_fences.count && output.fence_fd == -1);
        close(source);
    }
}
static void timeout_and_watch_failure(void)
{
    struct pen_output output;
    int source = setup(&output, false);
    fence_ready(output.fence_fd, WL_EVENT_READABLE, &output);
    fence_timeout(&output); retained(&output); close(source);
    source = setup(&output, false); watch_failure = true;
    fence_ready(output.fence_fd, WL_EVENT_READABLE, &output);
    retained(&output); close(source);
}
static void bounded_ownership(void)
{
    struct pen_acquire_fences set = { 0 };
    int source = eventfd(1,EFD_CLOEXEC|EFD_NONBLOCK), waiting = -1;
    assert(source >= 0 && !pen_acquire_fences_add(&set,-1));
    assert(pen_acquire_fences_check(&set,&waiting) == PEN_FENCE_READY && waiting == -1);
    for (unsigned i = 0; i < PEN_ACQUIRE_FENCE_LIMIT; ++i) {
        assert(!pen_acquire_fences_add(&set,source));
        assert(fcntl(set.fds[i],F_GETFD) & FD_CLOEXEC);
    }
    assert(pen_acquire_fences_add(&set,source) == -1 && errno == EOVERFLOW);
    close(source); source_status = 1; source_error = 0;
    assert(pen_acquire_fences_check(&set,&waiting) == PEN_FENCE_READY);
    int owned[PEN_ACQUIRE_FENCE_LIMIT]; memcpy(owned,set.fds,sizeof(owned));
    pen_acquire_fences_clear(&set);
    for (unsigned i = 0; i < PEN_ACQUIRE_FENCE_LIMIT; ++i) assert(fcntl(owned[i],F_GETFD) < 0);
    assert(pen_acquire_fences_add(&set,source) == -1 && !set.count);
}
#ifdef PEN_TEST_COLLECTOR
static void collect_after_core_flush(void)
{
    struct pen_output output = { 0 };
    output.base.compositor = &compositor;
    wl_list_init(&output.base.paint_node_z_order_list);
    pixman_region32_init_rect(&output.base.region,0,0,100,100);
    struct weston_plane other;
    int source = eventfd(1,EFD_CLOEXEC|EFD_NONBLOCK);
    assert(source >= 0);
    struct weston_surface surfaces[5] = { 0 };
    struct weston_view views[5] = { 0 };
    struct weston_paint_node nodes[5] = { 0 };
    for (unsigned i = 0; i < 5; ++i) {
        /* GL still owns a texture/reference after core buffer_ref is dropped. */
        surfaces[i].acquire_fence_fd = i == 4 ? -1 : source;
        views[i].plane = i == 2 ? &other : &compositor.primary_plane;
        pixman_region32_init_rect(&views[i].transform.boundingbox,i == 3 ? 200 : 0,0,100,100);
        pixman_region32_init(&views[i].clip);
        if (i == 1) pixman_region32_union_rect(&views[i].clip,&views[i].clip,0,0,100,100);
        nodes[i].view = &views[i]; nodes[i].surface = &surfaces[i];
        wl_list_insert(&output.base.paint_node_z_order_list,&nodes[i].z_order_link);
    }
    for (unsigned fault = 0; fault < 2; ++fault) {
        intersect_failure = fault == 0; subtract_failure = fault == 1;
        assert(collect_acquire_fences(&output) == -1 && errno == ENOMEM);
        pen_acquire_fences_clear(&output.acquire_fences);
    }
    intersect_failure = subtract_failure = false;
    assert(!collect_acquire_fences(&output));
    assert(output.acquire_fences.count == 1);
    close(source);
    int waiting = -1;
    assert(pen_acquire_fences_check(&output.acquire_fences,&waiting) == PEN_FENCE_READY);
    pen_acquire_fences_clear(&output.acquire_fences);
    for (unsigned i = 0; i < 5; ++i) {
        pixman_region32_fini(&views[i].transform.boundingbox);
        pixman_region32_fini(&views[i].clip);
    }
    pixman_region32_fini(&output.base.region);
}
#endif
int main(void)
{
    failed_source(); ordinary_output(); deferred_source(); timeout_and_watch_failure(); bounded_ownership();
#ifdef PEN_TEST_COLLECTOR
    collect_after_core_flush();
#endif
    assert(queries);
    puts("Actual backend callbacks: source-fence failure/deferral, unchanged deadline, retained output and bounded FD ownership passed (GPU/Wayland syscalls mocked)");
}
