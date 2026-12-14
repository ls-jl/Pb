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
 * Actual backend GL body and pixman; controlled driver/fence boundaries.
 */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <errno.h>
#include <pixman.h>
#include "../platform/pen-output-fence.h"

struct weston_output;
struct renderer { void (*repaint_output)(struct weston_output *, pixman_region32_t *); };
struct weston_compositor { struct renderer *renderer; };
struct weston_output { struct weston_compositor *compositor; int x,y,width,height; };
struct pen_frame { void *bo; };
struct pen_output {
    struct weston_output base;
    struct pen_frame pending;
    bool gpu_fault, gl_damage_initialized;
    uint64_t gl_full_frames, gl_damage_frames;
    void *trace;
    int fence_fd;
    struct { size_t count; } acquire_fences;
    struct pen_output_fence_api output_fence_api;
    bool output_fence_checked, output_fence_eligible, output_fence_fallback;
};
struct gl { int (*create_fence_fd)(struct weston_output *); };
struct pen_backend { struct gl *gl; };
struct pen_frame_timing { uint64_t render_done_ns,fence_armed_ns; };
static struct pen_backend instance;
static pixman_region32_t observed;
static unsigned renders,imports,watches;
static bool import_error,fence_error,watch_error;
static bool region_failure;
static bool collector_error;
static unsigned collectors;
static int gpu_prepare_failed(unsigned stage)
{ assert(stage>=5 && stage<=7); return -1; }
/* Source collection/ownership has its own actual-callback/pixman test. This
 * boundary keeps this harness focused on damage handoff and paint ordering. */
static int collect_acquire_fences(struct pen_output *output)
{ assert(!output->acquire_fences.count); ++collectors; return collector_error ? -1 : 0; }
static struct pen_backend *backend(struct weston_compositor *c) { assert(c); return &instance; }
static struct pen_frame_timing *pen_trace_current(void *trace) { assert(!trace); return NULL; }
static uint64_t monotonic_ns(void) { return 1; }
static int frame_from_gbm(struct pen_output *output,struct pen_frame *frame)
{ assert(frame==&output->pending); ++imports; if(import_error)return -1; frame->bo=(void *)(uintptr_t)1; return 0; }
static int watch_fence(struct pen_output *output)
{ assert(output->fence_fd==42); ++watches; return watch_error ? -1 : 0; }
static int fence(struct weston_output *base) { assert(base); return fence_error ? -1 : 42; }
static void render(struct weston_output *output,pixman_region32_t *damage)
{ assert(output); ++renders; pixman_region32_copy(&observed,damage); }
static int __attribute__((unused)) weston_log(const char *format,...) { assert(format); return 0; }
static pixman_bool_t intersect(pixman_region32_t *dest,pixman_region32_t *a,pixman_region32_t *b)
{
    if(region_failure){pixman_region32_clear(dest);return 0;}
    return pixman_region32_intersect(dest,a,b);
}
#define pixman_region32_intersect intersect
#include "actual.inc"
#undef pixman_region32_intersect

int main(void)
{
    struct renderer renderer={render};
    struct weston_compositor compositor={&renderer};
    struct gl gl={fence}; instance.gl=&gl;
    struct pen_output output={.base={&compositor,10,20,100,80},.fence_fd=-1};
    pixman_region32_t damage,original,full,expected;
    pixman_region32_init(&observed);
    pixman_region32_init_rect(&damage,15,25,8,6);
    pixman_region32_init(&original); pixman_region32_copy(&original,&damage);
    pixman_region32_init_rect(&full,10,20,100,80);
    pixman_region32_init(&expected);
    assert(!prepare(&output,&damage));
    assert(pixman_region32_equal(&observed,&full)); /* New renderer always full. */
    output.pending.bo=NULL;
    assert(!prepare(&output,&damage));
    assert(pixman_region32_equal(&observed,&original));
    assert(pixman_region32_equal(&damage,&original));
    assert(renders==2 && imports==2 && watches==2 && output.fence_fd==42);
    assert(output.gl_full_frames==1 && output.gl_damage_frames==1);
    output.pending.bo=NULL;
    assert(!prepare(&output,NULL)); /* Asynchronous RGA fallback has no current snapshot. */
    assert(pixman_region32_equal(&observed,&full));
    output.pending.bo=NULL;
    pixman_region32_clear(&damage);
    assert(!prepare(&output,&damage));
    assert(pixman_region32_equal(&observed,&full));
    output.pending.bo=NULL;
    pixman_region32_union_rect(&damage,&damage,0,0,30,40);
    intersect(&expected,&full,&damage);
    assert(!prepare(&output,&damage));
    assert(pixman_region32_equal(&observed,&expected));
    output.pending.bo=NULL;
    pixman_region32_clear(&damage);
    pixman_region32_union_rect(&damage,&damage,10,20,75,80);
    assert(!prepare(&output,&damage));
    assert(pixman_region32_equal(&observed,&full)); /* Large scrolling update. */
    output.pending.bo=NULL;
    pixman_region32_clear(&damage);
    for(int i=0;i<20;++i)pixman_region32_union_rect(&damage,&damage,12+i*3,22+i*2,1,1);
    assert(!prepare(&output,&damage));
    assert(pixman_region32_equal(&observed,&full)); /* Fragment processing stays bounded. */
    output.pending.bo=NULL; region_failure=true;
    assert(!prepare(&output,&damage));
    assert(pixman_region32_equal(&observed,&full)); /* Failed region construction is not a partial frame. */
    region_failure=false;
    unsigned before=renders;
    assert(prepare(&output,&damage)==-1 && errno==EBUSY && renders==before);
    output.pending.bo=NULL; output.gpu_fault=true;
    assert(prepare(&output,&damage)==-1 && renders==before);
    output.gpu_fault=false;
    unsigned before_collectors=collectors;
    output.acquire_fences.count=1;
    assert(prepare(&output,&damage)==-1 && errno==EBUSY && renders==before && collectors==before_collectors);
    output.acquire_fences.count=0; collector_error=true;
    assert(prepare(&output,&damage)==-1 && renders==before && collectors==before_collectors+1);
    collector_error=false;
    for(unsigned scenario=0;scenario<3;++scenario) {
        output.pending.bo=NULL; output.gl_damage_initialized=false;
        import_error=scenario==0; fence_error=scenario==1; watch_error=scenario==2;
        assert(prepare(&output,&damage)==-1 && !output.gl_damage_initialized);
    }
    pixman_region32_fini(&observed); pixman_region32_fini(&damage);
    pixman_region32_fini(&original); pixman_region32_fini(&full); pixman_region32_fini(&expected);
    return 0;
}
