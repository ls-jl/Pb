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
 * Execute pinned Weston's real history helpers with real pixman and mock EGL.
 */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <pixman.h>
#define BUFFER_DAMAGE_COUNT 2
#define EGL_FALSE 0
#define EGL_BUFFER_AGE_EXT 0x313d
typedef int EGLint;
typedef unsigned EGLBoolean;
enum gl_border_status { BORDER_ALL_DIRTY=15, BORDER_SIZE_CHANGED=16 };
struct gl_output_state {
    void *egl_surface;
    bool swap_behavior_is_preserved;
    unsigned buffer_damage_index;
    uint32_t border_damage[BUFFER_DAMAGE_COUNT];
    pixman_region32_t buffer_damage[BUFFER_DAMAGE_COUNT];
};
struct gl_renderer { bool has_egl_buffer_age,has_egl_partial_update; void *egl_display; };
struct weston_compositor { struct gl_renderer *renderer; };
struct weston_output { struct weston_compositor *compositor; pixman_region32_t region; struct gl_output_state *state; };
static int age;
static bool query_failure;
static struct gl_output_state *get_output_state(struct weston_output *o) { return o->state; }
static struct gl_renderer *get_renderer(struct weston_compositor *c) { return c->renderer; }
static EGLBoolean eglQuerySurface(void *display,void *surface,EGLint key,EGLint *result)
{ (void)display; (void)surface; assert(key==EGL_BUFFER_AGE_EXT); if(query_failure)return EGL_FALSE; *result=age;return 1; }
static void weston_log(const char *message) { assert(message); }
static void gl_renderer_print_egl_error_state(void) {}
#include "actual.inc"

int main(void)
{
    struct gl_renderer renderer={.has_egl_buffer_age=true};
    struct weston_compositor compositor={&renderer};
    struct gl_output_state go={0};
    struct weston_output output={.compositor=&compositor,.state=&go};
    pixman_region32_init_rect(&output.region,0,0,100,80);
    for(unsigned i=0;i<BUFFER_DAMAGE_COUNT;++i)pixman_region32_init(&go.buffer_damage[i]);
    pixman_region32_t previous,expected,change;
    pixman_region32_init(&previous);pixman_region32_init(&expected);
    pixman_region32_init_rect(&change,4,5,6,7);
    for(unsigned step=0;step<20;++step) {
        unsigned before=go.buffer_damage_index;
        output_rotate_damage(&output,&change,0);
        assert(go.buffer_damage_index==(before+1)%BUFFER_DAMAGE_COUNT);
        assert(pixman_region32_equal(&go.buffer_damage[go.buffer_damage_index],&change));
        pixman_region32_translate(&change,1,1);
        for(age=0;age<=5;++age) {
            uint32_t border=0;pixman_region32_clear(&previous);pixman_region32_clear(&expected);
            output_get_damage(&output,&previous,&border);
            if(age==0 || age>3) {
                assert(border==BORDER_ALL_DIRTY && pixman_region32_equal(&previous,&output.region));
            } else {
                for(int i=0;i<age-1;++i)
                    pixman_region32_union(&expected,&expected,&go.buffer_damage[(go.buffer_damage_index+i)%BUFFER_DAMAGE_COUNT]);
                assert(!border && pixman_region32_equal(&previous,&expected));
            }
        }
    }
    age=2;go.border_damage[go.buffer_damage_index]=BORDER_SIZE_CHANGED;
    uint32_t border=0;pixman_region32_clear(&previous);
    output_get_damage(&output,&previous,&border);
    assert((border&BORDER_ALL_DIRTY)==BORDER_ALL_DIRTY && pixman_region32_equal(&previous,&output.region));
    query_failure=true;border=0;pixman_region32_clear(&previous);
    output_get_damage(&output,&previous,&border);
    assert(border==BORDER_ALL_DIRTY && pixman_region32_equal(&previous,&output.region));
    query_failure=false;renderer.has_egl_buffer_age=false;
    border=0;pixman_region32_clear(&previous);output_get_damage(&output,&previous,&border);
    assert(border==BORDER_ALL_DIRTY && pixman_region32_equal(&previous,&output.region));
    go.swap_behavior_is_preserved=true;border=0;pixman_region32_clear(&previous);
    output_get_damage(&output,&previous,&border);
    assert(!border && !pixman_region32_not_empty(&previous));
    renderer.has_egl_partial_update=true;age=1;border=0;
    output_get_damage(&output,&previous,&border);
    assert(!border && !pixman_region32_not_empty(&previous));
    for(unsigned i=0;i<BUFFER_DAMAGE_COUNT;++i)pixman_region32_fini(&go.buffer_damage[i]);
    pixman_region32_fini(&previous);pixman_region32_fini(&expected);
    pixman_region32_fini(&change);pixman_region32_fini(&output.region);
    return 0;
}
