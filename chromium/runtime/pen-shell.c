// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
/* The Wayland shell owns views, not Chromium UI or DRM scanout storage. */
#include <libweston/libweston.h>
#include <libweston-desktop/libweston-desktop.h>
#include <libweston/plugin-registry.h>
#include "pen-frame-trace.h"
#include "pen-rotation-plugin.h"
#include "pen-rotation-animation.h"
#include <stdlib.h>
#include <errno.h>
#include <limits.h>

static int panel_width;
static int panel_height;
static int content_x;
static int content_y;

static int read_coordinate(const char *name, int minimum, int maximum)
{
    const char *value = getenv(name);
    if (!value || !*value) return INT_MIN;
    char *end;
    errno = 0;
    long number = strtol(value, &end, 10);
    if (errno || *end || number < minimum || number > maximum) return INT_MIN;
    return (int)number;
}

struct shell {
    struct weston_layer layer;
    struct weston_desktop *desktop;
    struct wl_list surfaces;
    struct wl_listener destroy;
    const struct pen_frame_trace_api *trace;
};

struct shell_surface {
    struct wl_list link;
    struct weston_desktop_surface *desktop;
    struct weston_view *view;
    struct weston_geometry geometry;
    int width, height;
    uint32_t geometry_epoch,ready_epoch;
    uint32_t reported_epoch;
    bool reported_resizing;
    struct weston_transform rotation;
    int rotation_degrees;
    double rotation_progress;
    bool rotation_linked;
};
static struct shell *geometry_shell;

static struct shell_surface *main_surface(void)
{
    if(!geometry_shell || wl_list_empty(&geometry_shell->surfaces))return NULL;
    struct shell_surface *entry;
    return wl_container_of(geometry_shell->surfaces.next,entry,link);
}
static bool geometry_idle(struct weston_compositor *compositor)
{
    (void)compositor;
    struct shell_surface *entry=main_surface();
    return entry && entry->view->is_mapped && !weston_desktop_surface_get_resizing(entry->desktop);
}
static void clear_rotation(struct shell_surface *entry)
{
    if(!entry->rotation_linked)return;
    wl_list_remove(&entry->rotation.link);wl_list_init(&entry->rotation.link);
    entry->rotation_linked=false;
    weston_view_geometry_dirty(entry->view);
}
static bool apply_rotation(struct shell_surface *entry,double progress)
{
    struct pen_rotation_pose pose;
    if(!pen_rotation_pose(panel_width,panel_height,entry->rotation_degrees,progress,&pose))return false;
    if(progress==1 || !entry->rotation_degrees){clear_rotation(entry);return true;}
    if(!entry->rotation_linked){
        wl_list_insert(&entry->view->geometry.transformation_list,&entry->rotation.link);
        entry->rotation_linked=true;
    }
    float x=entry->geometry.x+panel_width*.5f,y=entry->geometry.y+panel_height*.5f;
    weston_matrix_init(&entry->rotation.matrix);
    weston_matrix_translate(&entry->rotation.matrix,-x,-y,0);
    weston_matrix_scale(&entry->rotation.matrix,(float)pose.scale,(float)pose.scale,1);
    weston_matrix_rotate_xy(&entry->rotation.matrix,(float)cos(pose.radians),(float)sin(pose.radians));
    weston_matrix_translate(&entry->rotation.matrix,x,y,0);
    weston_view_geometry_dirty(entry->view);return true;
}
static bool geometry_prepare(struct weston_compositor *compositor,uint32_t epoch,int width,int height,int degrees)
{
    (void)compositor;
    struct shell_surface *entry=main_surface();
    struct pen_rotation_pose pose;
    if(!entry || !epoch || !pen_rotation_pose(width,height,degrees,0,&pose))return false;
    clear_rotation(entry);entry->rotation_degrees=degrees;entry->rotation_progress=0;
    panel_width=width;panel_height=height;
    entry->geometry_epoch=epoch;entry->ready_epoch=0;
    /* A fresh xdg configure/ack/commit is required even for a 180-degree turn
     * with unchanged dimensions. The committed resizing bit is not pending. */
    weston_desktop_surface_set_resizing(entry->desktop,true);
    weston_desktop_surface_set_size(entry->desktop,width,height);
    return true;
}
static bool geometry_ready(struct weston_compositor *compositor,uint32_t epoch)
{
    (void)compositor;struct shell_surface *entry=main_surface();
    return entry && epoch && entry->ready_epoch==epoch;
}
static void geometry_finish(struct weston_compositor *compositor,uint32_t epoch)
{
    (void)compositor;struct shell_surface *entry=main_surface();
    if(entry && entry->geometry_epoch==epoch){
        clear_rotation(entry);entry->rotation_degrees=0;entry->rotation_progress=1;
        weston_desktop_surface_set_resizing(entry->desktop,false);
    }
}
static bool geometry_animate(struct weston_compositor *compositor,uint32_t epoch,double progress)
{
    (void)compositor;struct shell_surface *entry=main_surface();
    if(!entry || !entry->view->is_mapped || entry->geometry_epoch!=epoch || entry->ready_epoch!=epoch ||
       !isfinite(progress) || progress<entry->rotation_progress || progress>1)return false;
    if(!apply_rotation(entry,progress))return false;
    entry->rotation_progress=progress;
    weston_view_schedule_repaint(entry->view);return true;
}

static void surface_no_memory(struct weston_desktop_surface *surface)
{
    struct wl_client *client = weston_desktop_client_get_client(weston_desktop_surface_get_client(surface));
    if (client) wl_client_post_no_memory(client);
    else weston_log("Pen shell: no memory for application view\n");
}

static void added(struct weston_desktop_surface *surface, void *data)
{
    struct shell *shell = data;
    struct shell_surface *entry = calloc(1, sizeof(*entry));
    if (!entry) { surface_no_memory(surface); return; }
    entry->view = weston_desktop_surface_create_view(surface);
    if (!entry->view) { free(entry); surface_no_memory(surface); return; }
    entry->desktop = surface;
    wl_list_init(&entry->rotation.link);
    wl_list_insert(shell->surfaces.prev, &entry->link);
    weston_desktop_surface_set_user_data(surface, entry);
    weston_desktop_surface_set_fullscreen(surface, true);
    weston_desktop_surface_set_activated(surface, true);
    weston_desktop_surface_set_size(surface, panel_width, panel_height);
}

static void removed(struct weston_desktop_surface *surface, void *data)
{
    struct shell_surface *entry = weston_desktop_surface_get_user_data(surface);
    if (!entry) return;
    weston_desktop_surface_set_user_data(surface, NULL);
    clear_rotation(entry);
    wl_list_remove(&entry->link);
    /* Unlink recursively retires libweston-desktop's child views, not the
     * shell-owned root. Clear ownership before emitting any destroy callbacks. */
    weston_desktop_surface_unlink_view(entry->view);
    weston_view_destroy(entry->view);
    free(entry);
}

static void committed(struct weston_desktop_surface *desktop, int32_t sx, int32_t sy, void *data)
{
    struct shell *shell = data;
    struct weston_surface *surface = weston_desktop_surface_get_surface(desktop);
    struct shell_surface *entry = weston_desktop_surface_get_user_data(desktop);
    struct weston_view *view = entry ? entry->view : NULL;
    if (!surface->width || !surface->height || !view)
        return;
    if (shell->trace) shell->trace->client_commit(surface->compositor, surface->width, surface->height);
    struct weston_geometry geometry = weston_desktop_surface_get_geometry(desktop);
    if(entry->geometry_epoch && (entry->reported_epoch!=entry->geometry_epoch ||
       entry->width!=surface->width || entry->height!=surface->height ||
       entry->reported_resizing!=weston_desktop_surface_get_resizing(desktop))) {
        entry->reported_epoch=entry->geometry_epoch;
        entry->reported_resizing=weston_desktop_surface_get_resizing(desktop);
        /* Pack only output dimensions, never client text or pointer positions. */
        uint32_t expected=((uint32_t)panel_width<<16)|(uint32_t)panel_height;
        uint32_t observed=((uint32_t)surface->width<<16)|(uint32_t)surface->height;
        weston_log("Pen local: event=weston stage=41 count=%u requested=%u observed=%u result=%u\n",
            entry->geometry_epoch,expected,observed,entry->reported_resizing);
    }
    bool full_damage = !view->is_mapped || !surface->is_mapped ||
        entry->width != surface->width || entry->height != surface->height ||
        entry->geometry.x != geometry.x || entry->geometry.y != geometry.y ||
        entry->geometry.width != geometry.width || entry->geometry.height != geometry.height ||
        view->geometry.x != content_x - geometry.x || view->geometry.y != content_y - geometry.y;
    weston_view_set_position(view, content_x - geometry.x, content_y - geometry.y);
    if(entry->geometry_epoch && entry->ready_epoch!=entry->geometry_epoch &&
       weston_desktop_surface_get_resizing(desktop) && surface->width==panel_width && surface->height==panel_height){
        entry->geometry=geometry;
        apply_rotation(entry,0);
    }
    if (!view->is_mapped) {
        weston_layer_entry_insert(&shell->layer.view_list, &view->layer_link);
        view->is_mapped = true;
        surface->is_mapped = true;
        struct weston_seat *seat;
        wl_list_for_each(seat, &surface->compositor->seat_list, link) {
            if (seat->keyboard_state && seat->keyboard_device_count)
                weston_seat_set_keyboard_focus(seat, weston_surface_get_main_surface(surface));
        }
    }
    weston_view_update_transform(view);
    weston_desktop_surface_propagate_layer(desktop);
    if (shell->trace && shell->trace->source_commit)
        shell->trace->source_commit(surface->compositor, surface, view);
    /* Core already retains wl_surface damage. Only shell geometry changes
     * require replacing it with a full repaint of this application surface. */
    if (full_damage) weston_surface_damage(surface);
    entry->geometry = geometry;
    entry->width = surface->width;
    entry->height = surface->height;
    if(entry->geometry_epoch && weston_desktop_surface_get_resizing(desktop) &&
       surface->width==panel_width && surface->height==panel_height)
        entry->ready_epoch=entry->geometry_epoch;
}

static void fullscreen(struct weston_desktop_surface *surface, bool enabled,
                       struct weston_output *output, void *data)
{
    weston_desktop_surface_set_fullscreen(surface, true);
    weston_desktop_surface_set_size(surface, panel_width, panel_height);
}

static void destroy(struct wl_listener *listener, void *data)
{
    struct shell *shell = wl_container_of(listener, shell, destroy);
    wl_list_remove(&shell->destroy.link);
    while (!wl_list_empty(&shell->surfaces)) {
        struct shell_surface *entry = wl_container_of(shell->surfaces.next, entry, link);
        removed(entry->desktop, shell);
    }
    weston_desktop_destroy(shell->desktop);
    if(geometry_shell==shell)geometry_shell=NULL;
    weston_layer_fini(&shell->layer);
    free(shell);
}

__attribute__((visibility("default")))
int wet_shell_init(struct weston_compositor *compositor, int *argc, char *argv[])
{
    panel_width = read_coordinate("CHROMIUM_PANEL_WIDTH", 64, 4096);
    panel_height = read_coordinate("CHROMIUM_PANEL_HEIGHT", 64, 4096);
    content_x = read_coordinate("CHROMIUM_CONTENT_X", 0, 4096);
    content_y = read_coordinate("CHROMIUM_CONTENT_Y", 0, 4096);
    if (panel_width == INT_MIN || panel_height == INT_MIN ||
        content_x == INT_MIN || content_y == INT_MIN) return -1;
    static const struct weston_desktop_api api = {
        .struct_size = sizeof(api), .surface_added = added, .surface_removed = removed,
        .committed = committed, .fullscreen_requested = fullscreen,
    };
    struct shell *shell = calloc(1, sizeof(*shell));
    if (!shell) return -1;
    wl_list_init(&shell->surfaces);
    shell->trace = weston_plugin_api_get(compositor, PEN_FRAME_TRACE_API, sizeof(*shell->trace));
    weston_layer_init(&shell->layer, compositor);
    weston_layer_set_position(&shell->layer, WESTON_LAYER_POSITION_NORMAL);
    shell->desktop = weston_desktop_create(compositor, &api, shell);
    if (!shell->desktop) {
        weston_layer_fini(&shell->layer);
        free(shell);
        return -1;
    }
    shell->destroy.notify = destroy;
    wl_signal_add(&compositor->destroy_signal, &shell->destroy);
    static const struct pen_shell_geometry_api geometry_api={
        geometry_idle,geometry_prepare,geometry_ready,geometry_finish,geometry_animate};
    if(weston_plugin_api_register(compositor,PEN_SHELL_GEOMETRY_API,&geometry_api,sizeof(geometry_api))) {
        destroy(&shell->destroy,NULL);return -1;
    }
    geometry_shell=shell;
    return 0;
}
