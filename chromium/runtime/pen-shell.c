/* The Wayland shell owns views, not Chromium UI or DRM scanout storage. */
#include <libweston/libweston.h>
#include <libweston-desktop/libweston-desktop.h>
#include <libweston/plugin-registry.h>
#include "pen-frame-trace.h"
#include "pen-rotation-plugin.h"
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
static bool geometry_prepare(struct weston_compositor *compositor,uint32_t epoch,int width,int height)
{
    (void)compositor;
    struct shell_surface *entry=main_surface();
    if(!entry || !epoch || width<64 || height<64)return false;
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
    if(entry && entry->geometry_epoch==epoch)weston_desktop_surface_set_resizing(entry->desktop,false);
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
    bool full_damage = !view->is_mapped || !surface->is_mapped ||
        entry->width != surface->width || entry->height != surface->height ||
        entry->geometry.x != geometry.x || entry->geometry.y != geometry.y ||
        entry->geometry.width != geometry.width || entry->geometry.height != geometry.height ||
        view->geometry.x != content_x - geometry.x || view->geometry.y != content_y - geometry.y;
    weston_view_set_position(view, content_x - geometry.x, content_y - geometry.y);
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
        geometry_idle,geometry_prepare,geometry_ready,geometry_finish};
    if(weston_plugin_api_register(compositor,PEN_SHELL_GEOMETRY_API,&geometry_api,sizeof(geometry_api))) {
        destroy(&shell->destroy,NULL);return -1;
    }
    geometry_shell=shell;
    return 0;
}
