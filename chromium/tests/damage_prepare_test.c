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
 * Real repaint body and pixman; renderer/fence/driver boundaries are mocked.
 */
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <time.h>
#include <pixman.h>
#include "../platform/pen-frame-trace.h"
#define container_of(pointer,type,member) ((type *)((char *)(pointer)-offsetof(type,member)))

struct weston_output;
struct renderer { void (*repaint_output)(struct weston_output *, pixman_region32_t *); };
struct weston_compositor { struct renderer *renderer; struct { pixman_region32_t damage; } primary_plane; };
struct weston_output { struct weston_compositor *compositor; int x,y,width,height; struct timespec next_repaint; };
struct pen_frame { uint32_t fb; void *image; };
struct pen_output {
    struct weston_output base;
    bool capturing,capture_deferred;
    struct pen_frame_trace *trace;
    struct pen_frame cpu[3];
    struct {bool used,released;struct pen_frame frame;} parent_leases[3];
    void *rotation, *finish_timer;
    bool frame_invalid, gl_damage_initialized;
    struct timespec presented;
    uint32_t geometry_epoch;
};
struct pen_backend { bool use_gl,parent_mode;uint32_t parent_last_fb;struct { uint32_t current_fb; } kms; };
static struct pen_backend instance;
static bool fail_prepare;
static unsigned gl_prepares,cpu_prepares,commits,failures;
static bool rotation_ready=true;
static unsigned deferred;
static bool pen_rotation_repaint(void *rotation) { assert(!rotation); return rotation_ready; }
static uint32_t pen_rotation_frame_epoch(void *rotation) { assert(!rotation); return 7; }
static int wl_event_source_timer_update(void *timer,int delay)
{ assert(!timer && delay==16); ++deferred; return 0; }
static struct pen_backend *backend(struct weston_compositor *c) { assert(c); return &instance; }
static void weston_compositor_read_presentation_clock(struct weston_compositor *c,struct timespec *now)
{ assert(c && now); *now=(struct timespec){1,0}; }
static void trace_scene(struct pen_output *output) { (void)output; assert(false); }
static uint64_t monotonic_ns(void) { return 1; }
static int paint_gl_frame(struct pen_output *output,pixman_region32_t *damage)
{
    assert(output && damage && pixman_region32_contains_point(damage,11,11,NULL));
    assert(!pixman_region32_contains_point(damage,70,60,NULL));
    ++gl_prepares; return fail_prepare ? -1 : 0;
}
static void pixman_renderer_output_set_buffer(struct weston_output *base,void *image)
{ assert(base && image == (void *)(uintptr_t)2); }
static void presentation_failed(struct pen_output *output) { assert(output); ++failures; }
static int present(struct pen_output *output,struct pen_frame *frame)
{ assert(output && frame->fb == 2); ++commits; return 0; }
static void render(struct weston_output *output,pixman_region32_t *damage)
{ assert(output && pixman_region32_contains_point(damage,90,70,NULL)); ++cpu_prepares; }
#include "repaint.inc"

int main(void)
{
    struct renderer renderer = { render };
    struct weston_compositor compositor = { .renderer = &renderer };
    pixman_region32_init(&compositor.primary_plane.damage);
    struct pen_output output = { .base = { &compositor,0,0,100,80,{0} },
        .cpu = { {1,(void *)(uintptr_t)1},{2,(void *)(uintptr_t)2},{3,(void *)(uintptr_t)3} } };
    pixman_region32_t snapshot,expected;
    pixman_region32_init_rect(&snapshot,10,10,20,20);
    pixman_region32_init(&expected);
    for (unsigned scenario=0; scenario<4; ++scenario) {
        instance.use_gl = scenario != 1; instance.kms.current_fb = 1;
        fail_prepare = scenario == 2;
        output.capturing = scenario == 3; output.capture_deferred = false;
        pixman_region32_copy(&compositor.primary_plane.damage,&snapshot);
        /* Another output/occluded area is outside this prepared snapshot. */
        pixman_region32_union_rect(&compositor.primary_plane.damage,
            &compositor.primary_plane.damage,70,60,10,10);
        pixman_region32_copy(&expected,&compositor.primary_plane.damage);
        if (scenario < 2) pixman_region32_subtract(&expected,&expected,&snapshot);
        unsigned before = commits;
        assert(repaint(&output.base,&snapshot,NULL) == (fail_prepare ? -1 : 0));
        assert(commits == before + (scenario == 1));
        assert(pixman_region32_equal(&compositor.primary_plane.damage,&expected));
        assert(output.capture_deferred == (scenario == 3));
        /* This arrives while the GPU fence is pending. The actual completion
         * body is separately exercised in pen-capture-test.c, with an oracle
         * rejecting any completion-time damage subtraction. */
        pixman_region32_union_rect(&compositor.primary_plane.damage,
            &compositor.primary_plane.damage,5,50,8,8);
        assert(pixman_region32_contains_point(&compositor.primary_plane.damage,6,51,NULL));
    }
    assert(gl_prepares == 2 && cpu_prepares == 1 && commits == 1 && failures == 1);
    instance.use_gl=false;instance.parent_mode=true;instance.parent_last_fb=1;
    output.capturing=false;
    for(unsigned state=0;state<3;++state) {
        output.parent_leases[0].used=true;
        output.parent_leases[0].released=false;
        output.parent_leases[0].frame.fb=1;
        output.parent_leases[1].used=state!=0;
        output.parent_leases[1].released=state==2;
        output.parent_leases[1].frame.fb=2;
        output.parent_leases[2].used=state!=0;
        output.parent_leases[2].released=false;
        output.parent_leases[2].frame.fb=3;
        pixman_region32_copy(&compositor.primary_plane.damage,&snapshot);
        const unsigned before=commits;
        const int result=repaint(&output.base,&snapshot,NULL);
        assert(result==(state==1?-1:0));
        assert(commits==before+(state!=1));
        assert(pixman_region32_not_empty(&compositor.primary_plane.damage)==(state==1));
        if(state==1)assert(errno==ENOBUFS);
    }
    assert(gl_prepares==2 && cpu_prepares==3 && commits==3 && failures==2);
    instance.parent_mode=false;
    rotation_ready=false; output.capturing=false;
    pixman_region32_copy(&compositor.primary_plane.damage,&snapshot);
    assert(repaint(&output.base,&snapshot,NULL)==0);
    assert(deferred==1 && output.frame_invalid && !output.gl_damage_initialized);
    assert(pixman_region32_equal(&compositor.primary_plane.damage,&snapshot));
    assert(gl_prepares==2 && cpu_prepares==3 && commits==3 && failures==2);
    assert(output.geometry_epoch==7);
    pixman_region32_fini(&snapshot); pixman_region32_fini(&expected);
    pixman_region32_fini(&compositor.primary_plane.damage);
    return 0;
}
