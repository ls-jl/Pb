/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#include "pen-kms.h"

#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <drm_fourcc.h>
#include <xf86drm.h>

static const char *const property_names[PEN_PROPERTY_COUNT] = {
    "FB_ID", "CRTC_ID", "SRC_X", "SRC_Y", "SRC_W", "SRC_H",
    "CRTC_X", "CRTC_Y", "CRTC_W", "CRTC_H", "zpos", "IN_FENCE_FD"
};

struct plane_info {
    uint32_t id, possible_crtcs, type, fb, crtc;
    uint32_t properties[PEN_PROPERTY_COUNT];
    uint64_t zpos, min_zpos, max_zpos;
    bool has_zpos, mutable_zpos, xrgb, argb;
};

static const char *connector_type_name(uint32_t type)
{
    static const char *const names[] = {
        [DRM_MODE_CONNECTOR_VGA] = "VGA", [DRM_MODE_CONNECTOR_DVII] = "DVI-I",
        [DRM_MODE_CONNECTOR_DVID] = "DVI-D", [DRM_MODE_CONNECTOR_DVIA] = "DVI-A",
        [DRM_MODE_CONNECTOR_Composite] = "Composite", [DRM_MODE_CONNECTOR_SVIDEO] = "SVIDEO",
        [DRM_MODE_CONNECTOR_LVDS] = "LVDS", [DRM_MODE_CONNECTOR_Component] = "Component",
        [DRM_MODE_CONNECTOR_9PinDIN] = "DIN", [DRM_MODE_CONNECTOR_DisplayPort] = "DP",
        [DRM_MODE_CONNECTOR_HDMIA] = "HDMI-A", [DRM_MODE_CONNECTOR_HDMIB] = "HDMI-B",
        [DRM_MODE_CONNECTOR_TV] = "TV", [DRM_MODE_CONNECTOR_eDP] = "eDP",
        [DRM_MODE_CONNECTOR_VIRTUAL] = "Virtual", [DRM_MODE_CONNECTOR_DSI] = "DSI",
        [DRM_MODE_CONNECTOR_DPI] = "DPI", [DRM_MODE_CONNECTOR_WRITEBACK] = "Writeback",
        [DRM_MODE_CONNECTOR_SPI] = "SPI",
#ifdef DRM_MODE_CONNECTOR_USB
        [DRM_MODE_CONNECTOR_USB] = "USB",
#endif
    };
    return type < sizeof(names)/sizeof(*names) ? names[type] : NULL;
}

static int inspect_plane(int fd, uint32_t id, struct plane_info *info)
{
    drmModePlane *plane = drmModeGetPlane(fd, id);
    drmModeObjectProperties *props = drmModeObjectGetProperties(fd, id, DRM_MODE_OBJECT_PLANE);
    if (!plane || !props) {
        drmModeFreePlane(plane);
        drmModeFreeObjectProperties(props);
        return -1;
    }
    memset(info, 0, sizeof(*info));
    info->id = id;
    info->type = UINT32_MAX;
    info->possible_crtcs = plane->possible_crtcs;
    for (uint32_t i = 0; i < plane->count_formats; ++i) {
        info->xrgb |= plane->formats[i] == DRM_FORMAT_XRGB8888;
        info->argb |= plane->formats[i] == DRM_FORMAT_ARGB8888;
    }
    for (uint32_t i = 0; i < props->count_props; ++i) {
        drmModePropertyRes *prop = drmModeGetProperty(fd, props->props[i]);
        if (!prop) goto fail;
        uint64_t value = props->prop_values[i];
        if (!strcmp(prop->name, "type")) info->type = (uint32_t)value;
        for (int j = 0; j < PEN_PROPERTY_COUNT; ++j) {
            if (strcmp(prop->name, property_names[j])) continue;
            info->properties[j] = prop->prop_id;
            if (j == PEN_FB) info->fb = (uint32_t)value;
            if (j == PEN_CRTC) info->crtc = (uint32_t)value;
            if (j == PEN_ZPOS) {
                info->has_zpos = true;
                info->zpos = info->min_zpos = info->max_zpos = value;
                if (!(prop->flags & DRM_MODE_PROP_IMMUTABLE) &&
                    (prop->flags & DRM_MODE_PROP_RANGE) && prop->count_values == 2) {
                    info->mutable_zpos = true;
                    info->min_zpos = prop->values[0];
                    info->max_zpos = prop->values[1];
                }
            }
        }
        drmModeFreeProperty(prop);
    }
    drmModeFreePlane(plane);
    drmModeFreeObjectProperties(props);
    return 0;
fail:
    drmModeFreePlane(plane);
    drmModeFreeObjectProperties(props);
    return -1;
}

/* Resolve the sysfs connector against the already-open card. Current avoids
 * probing outputs or changing their modes during the MiniApp session. */
uint32_t pen_kms_connector_crtc(int fd, const char *name, struct pen_panel_mm *panel)
{
    if (panel) *panel=(struct pen_panel_mm){0};
    drmModeRes *res=drmModeGetResources(fd);
    if (!res) return 0;
    uint32_t crtc=0;
    for (int i=0;i<res->count_connectors;++i) {
        drmModeConnector *c=drmModeGetConnectorCurrent(fd,res->connectors[i]);
        if (!c) continue;
        const char *type=connector_type_name(c->connector_type);
        char connector[64];
        bool match=type && snprintf(connector,sizeof(connector),"%s-%u",type,c->connector_type_id)>0 &&
            !strcmp(connector,name);
        if (match && c->connection==DRM_MODE_CONNECTED && c->encoder_id) {
            drmModeEncoder *encoder=drmModeGetEncoder(fd,c->encoder_id);
            if (encoder) {
                crtc=encoder->crtc_id;
                if (panel && crtc && (c->connector_type==DRM_MODE_CONNECTOR_DSI ||
                    c->connector_type==DRM_MODE_CONNECTOR_eDP ||
                    c->connector_type==DRM_MODE_CONNECTOR_LVDS ||
                    c->connector_type==DRM_MODE_CONNECTOR_DPI))
                    *panel=(struct pen_panel_mm){c->mmWidth,c->mmHeight};
                drmModeFreeEncoder(encoder);
            }
        }
        drmModeFreeConnector(c);
        if (match) break;
    }
    drmModeFreeResources(res);
    return crtc;
}

unsigned pen_kms_navigation_dpi(const drmModeModeInfo *mode, struct pen_panel_mm panel)
{
    if (!panel.width || !panel.height) return 0;
    double x=25.4*mode->hdisplay/panel.width, y=25.4*mode->vdisplay/panel.height;
    double high=x>y?x:y, low=x>y?y:x;
    if (low<100 || high>650 || high>low*1.15) return 0;
    return (unsigned)((x+y)/2+0.5);
}

int pen_kms_open(struct pen_kms *kms, int fd, uint32_t hint,
                 int width, int height, int x, int y)
{
    memset(kms, 0, sizeof(*kms));
    kms->fd = fd;
    if (width < 64 || height < 64 || width > 4096 || height > 4096 || x < 0 || y < 0) {
        errno = EINVAL;
        return -1;
    }
    if (drmSetClientCap(fd, DRM_CLIENT_CAP_UNIVERSAL_PLANES, 1) ||
        drmSetClientCap(fd, DRM_CLIENT_CAP_ATOMIC, 1)) return -1;
    drmModeRes *res = drmModeGetResources(fd);
    if (!res) return -1;
    int pipe = -1, active_count = 0;
    for (int i = 0; i < res->count_crtcs; ++i) {
        drmModeCrtc *crtc = drmModeGetCrtc(fd, res->crtcs[i]);
        if (!crtc) goto fail_res;
        if (crtc->mode_valid && (!hint || crtc->crtc_id == hint)) {
            ++active_count;
            pipe = i;
            kms->crtc = crtc->crtc_id;
            kms->mode = crtc->mode;
        }
        drmModeFreeCrtc(crtc);
    }
    if (active_count != 1 || pipe < 0 || pipe >= 32 ||
        width > kms->mode.hdisplay || height > kms->mode.vdisplay ||
        x > kms->mode.hdisplay - width || y > kms->mode.vdisplay - height) {
        errno = EINVAL;
        goto fail_res;
    }
    drmModePlaneRes *planes = drmModeGetPlaneResources(fd);
    if (!planes) goto fail_res;
    /* A bounded snapshot, rather than assuming primary zpos is always 1. */
    if (!planes->count_planes || planes->count_planes > 128) {
        errno = EOVERFLOW;
        goto fail_planes;
    }
    struct plane_info entries[128];
    uint64_t min_occupied_z = UINT64_MAX;
    bool occupied = false;
    for (uint32_t i = 0; i < planes->count_planes; ++i) {
        if (inspect_plane(fd, planes->planes[i], &entries[i])) goto fail_planes;
        struct plane_info *entry = &entries[i];
        if (entry->crtc != kms->crtc || !entry->fb) continue;
        /* Missing zpos cannot prove that we are below MiniApp. */
        if (!entry->has_zpos) { errno = ENOTSUP; goto fail_planes; }
        occupied = true;
        if (entry->zpos < min_occupied_z) min_occupied_z = entry->zpos;
    }
    if (!occupied) { errno = ENODEV; goto fail_planes; }
    for (uint32_t i = 0; i < planes->count_planes; ++i) {
        struct plane_info *entry = &entries[i];
        if (entry->type != DRM_PLANE_TYPE_OVERLAY || entry->crtc || entry->fb ||
            !(entry->possible_crtcs & (1u << pipe)) || !entry->has_zpos ||
            entry->min_zpos >= min_occupied_z || (!entry->xrgb && !entry->argb)) continue;
        bool complete = true;
        for (int j = PEN_FB; j <= PEN_DST_H; ++j) complete &= entry->properties[j] != 0;
        if (!complete) continue;
        kms->plane = entry->id;
        kms->format = entry->xrgb ? DRM_FORMAT_XRGB8888 : DRM_FORMAT_ARGB8888;
        kms->mutable_zpos = entry->mutable_zpos;
        kms->zpos = entry->min_zpos;
        memcpy(kms->properties, entry->properties, sizeof(kms->properties));
        kms->width = width; kms->height = height; kms->x = x; kms->y = y;
        drmModeFreePlaneResources(planes);
        drmModeFreeResources(res);
        return 0;
    }
    errno = ENOSPC;
fail_planes:
    drmModeFreePlaneResources(planes);
fail_res:
    drmModeFreeResources(res);
    return -1;
}

static int still_owned(struct pen_kms *kms)
{
    /* Property IDs are immutable for this open DRM object. Read fresh values,
     * not their names/format metadata, on every present and disable. */
    kms->failure_stage = "plane-read";
    drmModeObjectProperties *props = drmModeObjectGetProperties(kms->fd, kms->plane, DRM_MODE_OBJECT_PLANE);
    if (!props) return -1;
    kms->failure_stage = "plane-properties";
    uint64_t fb = 0, owner = 0;
    bool found_fb = false, found_owner = false;
    if (!kms->properties[PEN_FB] || !kms->properties[PEN_CRTC] ||
        kms->properties[PEN_FB] == kms->properties[PEN_CRTC] || props->count_props > 128) {
        errno = EPROTO;
        goto invalid;
    }
    for (uint32_t i = 0; i < props->count_props; ++i) {
        if (props->props[i] == kms->properties[PEN_FB]) {
            if (found_fb) { errno = EPROTO; goto invalid; }
            fb = props->prop_values[i];found_fb = true;
        } else if (props->props[i] == kms->properties[PEN_CRTC]) {
            if (found_owner) { errno = EPROTO; goto invalid; }
            owner = props->prop_values[i];found_owner = true;
        }
    }
    if (!found_fb || !found_owner) { errno = ENOTSUP; goto invalid; }
    drmModeFreeObjectProperties(props);
    kms->observed_fb = fb; kms->observed_crtc = owner; kms->observed_plane = true;
    kms->failure_stage = "plane-ownership";
    if (fb != kms->current_fb || owner != (kms->current_fb ? kms->crtc : 0)) {
        errno = EBUSY;
        return -1;
    }
    kms->failure_stage = "crtc-read";
    drmModeCrtc *crtc = drmModeGetCrtc(kms->fd, kms->crtc);
    if (!crtc) return -1;
    bool unchanged = crtc->mode_valid && !memcmp(&crtc->mode, &kms->mode, sizeof(kms->mode));
    drmModeFreeCrtc(crtc);
    if (!unchanged) { kms->failure_stage = "crtc-mode"; errno = ESTALE; return -1; }
    return 0;
invalid:
    drmModeFreeObjectProperties(props);
    return -1;
}

static int add(drmModeAtomicReq *req, struct pen_kms *kms, int property, uint64_t value)
{
    if (!kms->properties[property]) { errno = ENOTSUP; return -1; }
    return drmModeAtomicAddProperty(req, kms->plane, kms->properties[property], value) < 0 ? -1 : 0;
}

static drmModeAtomicReq *present_request(struct pen_kms *kms, uint32_t fb, int fence)
{
    if (!fb) { kms->failure_stage = "framebuffer"; errno = EINVAL; return NULL; }
    if (still_owned(kms)) return NULL;
    kms->failure_stage = "request-allocate";
    drmModeAtomicReq *req = drmModeAtomicAlloc();
    if (!req) return NULL;
    kms->failure_stage = "request-properties";
    int ret = add(req, kms, PEN_FB, fb) | add(req, kms, PEN_CRTC, kms->crtc);
    const uint64_t values[] = {0, 0, (uint64_t)kms->width << 16,
        (uint64_t)kms->height << 16, (uint64_t)kms->x, (uint64_t)kms->y,
        (uint64_t)kms->width, (uint64_t)kms->height};
    for (int i = PEN_SRC_X; i <= PEN_DST_H; ++i) ret |= add(req, kms, i, values[i - PEN_SRC_X]);
    if (kms->mutable_zpos) ret |= add(req, kms, PEN_ZPOS, kms->zpos);
    if (fence >= 0) ret |= add(req, kms, PEN_FENCE, (uint64_t)(int64_t)fence);
    if (ret) { int error = errno; drmModeAtomicFree(req); errno = error; return NULL; }
    return req;
}

int pen_kms_present(struct pen_kms *kms, uint32_t fb, int fence)
{
    kms->failure_stage = NULL; kms->observed_plane = false;
    drmModeAtomicReq *req = present_request(kms, fb, fence);
    if (!req) return -1;
    int ret = 0;
    if (!kms->tested) {
        kms->failure_stage = "atomic-test";
        ret = drmModeAtomicCommit(kms->fd, req, DRM_MODE_ATOMIC_TEST_ONLY, NULL);
    }
    /* Blocking commit confirms replacement before the previous FB is released. */
    if (!ret) {
        kms->failure_stage = "atomic-present";
        ret = drmModeAtomicCommit(kms->fd, req, 0, NULL);
    }
    if (!ret) { kms->tested = true; kms->current_fb = fb; kms->failure_stage = NULL; }
    int error = errno;
    drmModeAtomicFree(req);
    errno = error;
    return ret;
}

int pen_kms_disable(struct pen_kms *kms)
{
    kms->failure_stage = NULL; kms->observed_plane = false;
    if (!kms->current_fb) return 0;
    if (still_owned(kms)) return -1;
    kms->failure_stage = "request-allocate";
    drmModeAtomicReq *req = drmModeAtomicAlloc();
    if (!req) return -1;
    kms->failure_stage = "request-properties";
    int ret = add(req, kms, PEN_FB, 0) | add(req, kms, PEN_CRTC, 0);
    if (!ret) {
        kms->failure_stage = "atomic-disable";
        ret = drmModeAtomicCommit(kms->fd, req, 0, NULL);
    }
    if (!ret) { kms->current_fb = 0; kms->failure_stage = NULL; }
    int error = errno;
    drmModeAtomicFree(req);
    errno = error;
    return ret;
}
