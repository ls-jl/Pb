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
 * Production shell callbacks; protocol/rendering boundaries are instrumented.
 */
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
static bool fail_allocation;
static void *shell_calloc(size_t count, size_t bytes)
{
    if (fail_allocation) { fail_allocation = false; return NULL; }
    return calloc(count, bytes);
}
#define calloc shell_calloc
#include "../runtime/pen-shell.c"
#undef calloc

struct weston_desktop { struct weston_desktop_api api; void *data; };
struct weston_desktop_surface {
    struct weston_surface surface;
    struct weston_view *root, *child;
    void *data;
    bool unlinked;
    bool resizing,pending_resizing;
    int width, height;
    struct weston_geometry geometry;
};
static struct weston_desktop *desktop;
static int live_views, destroyed_views, no_memory, layer_finis, protocol_destroys;
static bool fail_view, fail_desktop;
static bool enable_trace;
static const struct pen_shell_geometry_api *geometry_api;
static unsigned client_commits, source_commits;
static unsigned full_damages;
static void client_commit(struct weston_compositor *c, int32_t width, int32_t height)
{ assert(c && width == 960 && height == 266); ++client_commits; }
static void source_commit(struct weston_compositor *c, struct weston_surface *surface, struct weston_view *view)
{
    assert(c && view->surface == surface && view->is_mapped && surface->is_mapped);
    assert(client_commits == source_commits + 1); ++source_commits;
}
static const struct pen_frame_trace_api trace_api = { .client_commit = client_commit, .source_commit = source_commit };

struct weston_desktop *weston_desktop_create(struct weston_compositor *c,
    const struct weston_desktop_api *api, void *data)
{
    assert(c && api->surface_added && api->surface_removed);
    if (fail_desktop) return NULL;
    desktop = calloc(1, sizeof(*desktop)); assert(desktop);
    desktop->api = *api; desktop->data = data;
    return desktop;
}
void weston_desktop_destroy(struct weston_desktop *d)
{ assert(d == desktop); ++protocol_destroys; free(d); desktop = NULL; }
const void *weston_plugin_api_get(struct weston_compositor *c, const char *name, size_t bytes)
{ assert(c && !strcmp(name, "pen_frame_trace_v2") && bytes == sizeof(trace_api)); return enable_trace ? &trace_api : NULL; }
int weston_plugin_api_register(struct weston_compositor *c,const char *name,const void *api,size_t bytes)
{
    assert(c && !strcmp(name,PEN_SHELL_GEOMETRY_API) && bytes==sizeof(*geometry_api));
    geometry_api=api;return 0;
}
bool weston_desktop_surface_get_resizing(struct weston_desktop_surface *d) {return d->resizing;}
void weston_desktop_surface_set_resizing(struct weston_desktop_surface *d,bool value) {d->pending_resizing=value;}
void weston_layer_init(struct weston_layer *layer, struct weston_compositor *c)
{
    layer->compositor = c; wl_list_init(&layer->link);
    wl_list_init(&layer->view_list.link); layer->view_list.layer = layer;
}
void weston_layer_set_position(struct weston_layer *layer, enum weston_layer_position position)
{ assert(layer->compositor && position == WESTON_LAYER_POSITION_NORMAL); }
void weston_layer_fini(struct weston_layer *layer)
{
    /* Mirrors pinned core's warning condition; make it a failing assertion. */
    assert(wl_list_empty(&layer->view_list.link)); ++layer_finis;
}
void weston_layer_entry_insert(struct weston_layer_entry *list, struct weston_layer_entry *entry)
{ wl_list_insert(&list->link, &entry->link); entry->layer = list->layer; }
static struct weston_view *new_view(struct weston_desktop_surface *d)
{
    struct weston_view *view = calloc(1, sizeof(*view)); assert(view);
    view->surface = &d->surface; wl_list_init(&view->layer_link.link); ++live_views;
    wl_list_init(&view->geometry.transformation_list);
    return view;
}
struct weston_view *weston_desktop_surface_create_view(struct weston_desktop_surface *d)
{
    assert(!d->root);
    if (fail_view) return NULL;
    return d->root = new_view(d);
}
void weston_view_destroy(struct weston_view *view)
{
    assert(wl_list_empty(&view->geometry.transformation_list));
    struct weston_desktop_surface *d = wl_container_of(view->surface, d, surface);
    if (view == d->root) { assert(d->unlinked && !d->child); d->root = NULL; }
    else { assert(view == d->child); d->child = NULL; }
    wl_list_remove(&view->layer_link.link); --live_views; ++destroyed_views; free(view);
}
void weston_desktop_surface_unlink_view(struct weston_view *view)
{
    struct weston_desktop_surface *d = wl_container_of(view->surface, d, surface);
    assert(view == d->root && !d->unlinked); d->unlinked = true;
    /* libweston-desktop recursively owns child views; shell must not free them
     * again by iterating a stale copy of the layer's next pointer. */
    if (d->child) weston_view_destroy(d->child);
}
void weston_desktop_surface_set_user_data(struct weston_desktop_surface *d, void *data) { d->data = data; }
void *weston_desktop_surface_get_user_data(struct weston_desktop_surface *d) { return d->data; }
struct weston_surface *weston_desktop_surface_get_surface(struct weston_desktop_surface *d) { return &d->surface; }
void weston_desktop_surface_set_fullscreen(struct weston_desktop_surface *d, bool enabled) { assert(d && enabled); }
void weston_desktop_surface_set_activated(struct weston_desktop_surface *d, bool enabled) { assert(d && enabled); }
void weston_desktop_surface_set_size(struct weston_desktop_surface *d, int32_t width, int32_t height)
{ d->width = width; d->height = height; }
struct weston_geometry weston_desktop_surface_get_geometry(struct weston_desktop_surface *d)
{ assert(d); return d->geometry; }
void weston_view_set_position(struct weston_view *view, float x, float y)
{
    assert(view);
    struct weston_desktop_surface *d = wl_container_of(view->surface, d, surface);
    assert(x == content_x - d->geometry.x && y == content_y - d->geometry.y);
    view->geometry.x = x; view->geometry.y = y;
}
void weston_view_update_transform(struct weston_view *view) { assert(view); }
void weston_view_geometry_dirty(struct weston_view *view) { assert(view); }
void weston_view_schedule_repaint(struct weston_view *view) { assert(view); }
void weston_desktop_surface_propagate_layer(struct weston_desktop_surface *d) { assert(d->root); }
void weston_surface_damage(struct weston_surface *surface) { assert(surface); ++full_damages; }
struct weston_surface *weston_surface_get_main_surface(struct weston_surface *surface) { return surface; }
void weston_seat_set_keyboard_focus(struct weston_seat *seat, struct weston_surface *surface)
{ (void)seat; (void)surface; assert(false); }
struct weston_desktop_client *weston_desktop_surface_get_client(struct weston_desktop_surface *d)
{ assert(d); return (struct weston_desktop_client *)(uintptr_t)1; }
struct wl_client *weston_desktop_client_get_client(struct weston_desktop_client *client)
{ assert(client); return (struct wl_client *)(uintptr_t)2; }
void wl_client_post_no_memory(struct wl_client *client) { assert(client); ++no_memory; }
int weston_log(const char *format, ...) { assert(format); return 0; }

static void init(struct weston_compositor *c)
{
    wl_signal_init(&c->destroy_signal); wl_list_init(&c->seat_list);
    assert(!wet_shell_init(c, NULL, NULL) && desktop);
}
static void shutdown_shell(struct weston_compositor *c)
{
    assert(!wl_list_empty(&c->destroy_signal.listener_list));
    struct wl_listener *listener = wl_container_of(c->destroy_signal.listener_list.next, listener, link);
    listener->notify(listener, c);
    assert(wl_list_empty(&c->destroy_signal.listener_list) && !desktop && !live_views);
}
static void surface(struct weston_compositor *c, struct weston_desktop_surface *d, bool mapped, bool child)
{
    d->surface.compositor = c; d->surface.width = 960; d->surface.height = 266;
    d->geometry = (struct weston_geometry){3,5,960,266};
    desktop->api.surface_added(d, desktop->data);
    assert(d->data && d->root && d->width == 960 && d->height == 266);
    if (mapped) {
        desktop->api.committed(d, 0, 0, desktop->data); assert(d->root->is_mapped);
        if (child) {
            d->child = new_view(d);
            weston_layer_entry_insert(&d->root->layer_link, &d->child->layer_link);
        }
    }
}

int main(void)
{
    assert(!setenv("CHROMIUM_PANEL_WIDTH", "960", 1));
    assert(!setenv("CHROMIUM_PANEL_HEIGHT", "266", 1));
    assert(!setenv("CHROMIUM_CONTENT_X", "0", 1));
    assert(!setenv("CHROMIUM_CONTENT_Y", "0", 1));
    struct weston_compositor c = {0};
    init(&c);
    struct weston_desktop_surface a = {0}, b = {0}, unmapped = {0};
    surface(&c, &a, true, true); surface(&c, &b, true, false); surface(&c, &unmapped, false, false);
    struct weston_desktop_api api = desktop->api; void *old_data = desktop->data;
    shutdown_shell(&c);
    assert(!a.data && !b.data && !unmapped.data && destroyed_views == 4);
    api.surface_removed(&a, old_data); api.committed(&a, 0, 0, old_data);
    assert(destroyed_views == 4); /* Late removal/commit must not dereference freed user-data. */

    enable_trace = true;
    init(&c); struct weston_desktop_surface normal = {0};
    surface(&c, &normal, true, false);
    assert(client_commits == 1 && source_commits == 1);
    desktop->api.surface_removed(&normal, desktop->data);
    assert(!normal.data && !normal.root);
    desktop->api.surface_removed(&normal, desktop->data);
    shutdown_shell(&c);
    enable_trace = false;

    init(&c);struct weston_desktop_surface rotate={0};surface(&c,&rotate,true,false);
    assert(geometry_api && geometry_api->idle(&c));
    assert(geometry_api->prepare(&c,7,960,266,-180));
    desktop->api.committed(&rotate,0,0,desktop->data);
    assert(!geometry_api->ready(&c,7)); /* Old same-size commit is not an ack. */
    rotate.resizing=rotate.pending_resizing;
    desktop->api.committed(&rotate,0,0,desktop->data);
    assert(geometry_api->ready(&c,7) && !geometry_api->ready(&c,6));
    struct shell_surface *animated=rotate.data;
    assert(animated->rotation_linked && animated->rotation_progress==0);
    assert(!geometry_api->animate(&c,6,.5));
    assert(geometry_api->animate(&c,7,.5));
    assert(!geometry_api->animate(&c,7,.4) && !geometry_api->animate(&c,7,NAN));
    struct weston_vector center={.f={483,138,0,1}};
    weston_matrix_transform(&animated->rotation.matrix,&center);
    assert(fabs(center.f[0]-483)<.001 && fabs(center.f[1]-138)<.001);
    for(unsigned frame=51;frame<100;++frame){
        assert(geometry_api->animate(&c,7,frame/100.));
        struct weston_matrix inverse;
        assert(!weston_matrix_invert(&inverse,&animated->rotation.matrix));
        for(int x=0;x<2;++x)for(int y=0;y<2;++y){
            struct weston_vector corner={.f={3+(x?959.5f:.5f),5+(y?265.5f:.5f),0,1}};
            weston_matrix_transform(&inverse,&corner);
            assert(corner.f[0]>=3 && corner.f[0]<=963 && corner.f[1]>=5 && corner.f[1]<=271);
        }
    }
    assert(geometry_api->animate(&c,7,1) && !animated->rotation_linked);
    geometry_api->finish(&c,7);assert(!rotate.pending_resizing);
    assert(!geometry_api->idle(&c)); /* ACK alone leaves the committed bit set. */
    /* The no-op configure must request a real client frame without a click. */
    rotate.resizing=rotate.pending_resizing;
    desktop->api.committed(&rotate,0,0,desktop->data);
    assert(geometry_api->idle(&c));
    assert(geometry_api->prepare(&c,8,266,960,-90));
    rotate.resizing=true;
    desktop->api.committed(&rotate,0,0,desktop->data);
    assert(!geometry_api->ready(&c,8)); /* An ack with the old buffer is insufficient. */
    rotate.surface.width=266;rotate.surface.height=960;
    desktop->api.committed(&rotate,0,0,desktop->data);
    assert(geometry_api->ready(&c,8));
    assert(animated->rotation_linked); /* Destroy in the middle of a rotation. */
    shutdown_shell(&c);

    init(&c); struct weston_desktop_surface partial = {0};
    unsigned before_damage = full_damages;
    surface(&c, &partial, true, false);
    assert(full_damages == ++before_damage);
    desktop->api.committed(&partial, 0, 0, desktop->data);
    assert(full_damages == before_damage); /* Client's damage stays incremental. */
    partial.surface.width = 800;
    desktop->api.committed(&partial, 0, 0, desktop->data);
    assert(full_damages == ++before_damage);
    desktop->api.committed(&partial, 0, 0, desktop->data);
    assert(full_damages == before_damage);
    partial.geometry.x = 7; partial.geometry.y = 11;
    desktop->api.committed(&partial, 0, 0, desktop->data);
    assert(full_damages == ++before_damage);
    partial.geometry.width = 798; partial.geometry.height = 264;
    desktop->api.committed(&partial, 0, 0, desktop->data);
    assert(full_damages == ++before_damage);
    content_x = 13;
    desktop->api.committed(&partial, 0, 0, desktop->data);
    assert(full_damages == ++before_damage);
    content_x = 0;
    desktop->api.committed(&partial, 0, 0, desktop->data);
    assert(full_damages == ++before_damage);
    wl_list_remove(&partial.root->layer_link.link);
    wl_list_init(&partial.root->layer_link.link);
    partial.root->is_mapped = false; partial.surface.is_mapped = false;
    desktop->api.committed(&partial, 0, 0, desktop->data);
    assert(full_damages == ++before_damage && partial.root->is_mapped);
    shutdown_shell(&c);

    init(&c);
    for (int failure = 0; failure < 2; ++failure) {
        struct weston_desktop_surface oom = { .surface = { .compositor = &c } };
        fail_view = failure == 1; fail_allocation = failure == 0;
        int before = no_memory;
        desktop->api.surface_added(&oom, desktop->data);
        assert(!oom.data && !oom.root && !live_views && no_memory == before + 1);
        desktop->api.surface_removed(&oom, desktop->data);
        desktop->api.committed(&oom, 0, 0, desktop->data);
    }
    fail_view = false; shutdown_shell(&c);
    fail_desktop = true; assert(wet_shell_init(&c, NULL, NULL) < 0 && !desktop);
    fail_desktop = false; fail_allocation = true;
    assert(wet_shell_init(&c, NULL, NULL) < 0 && !desktop);
    const char *names[] = {"CHROMIUM_PANEL_WIDTH", "CHROMIUM_PANEL_HEIGHT", "CHROMIUM_CONTENT_X", "CHROMIUM_CONTENT_Y"};
    const char *values[] = {"960", "266", "0", "0"};
    for (unsigned i = 0; i < sizeof(names)/sizeof(names[0]); ++i) {
        unsetenv(names[i]); assert(wet_shell_init(&c, NULL, NULL) < 0 && !desktop);
        setenv(names[i], values[i], 1);
    }
    assert(protocol_destroys == 5 && layer_finis == 6);
    puts("Production shell: live/unmapped/child teardown, stale callbacks, allocation failures and explicit geometry passed");
    return 0;
}
