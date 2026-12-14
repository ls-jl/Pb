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
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <xf86drm.h>
#include <xf86drmMode.h>
#include <drm_fourcc.h>
#include <drm_mode.h>

static int property(int fd, uint32_t object, uint32_t type, const char *name,
                    uint32_t *id, uint64_t *value, uint32_t *flags)
{
    drmModeObjectProperties *properties = drmModeObjectGetProperties(fd, object, type);
    if (!properties) return -1;
    int found = -1;
    for (uint32_t i = 0; i < properties->count_props; ++i) {
        drmModePropertyRes *item = drmModeGetProperty(fd, properties->props[i]);
        if (item && !strcmp(item->name, name)) {
            if (id) *id = item->prop_id;
            if (value) *value = properties->prop_values[i];
            if (flags) *flags = item->flags;
            found = 0;
        }
        if (item) drmModeFreeProperty(item);
        if (found == 0) break;
    }
    drmModeFreeObjectProperties(properties);
    return found;
}

static int add(int fd, drmModeAtomicReq *request, uint32_t plane,
               const char *name, uint64_t value)
{
    uint32_t id;
    if (property(fd, plane, DRM_MODE_OBJECT_PLANE, name, &id, NULL, NULL)) {
        errno = ENOENT;
        return -1;
    }
    return drmModeAtomicAddProperty(request, plane, id, value) < 0 ? -1 : 0;
}

int main(int argc, char **argv)
{
    if (argc != 2 || strncmp(argv[1], "/dev/dri/card", 13)) return 2;
    int fd = open(argv[1], O_RDWR | O_CLOEXEC);
    if (fd < 0) {
        printf("{\"test_only\":true,\"passed\":false,\"stage\":\"open\",\"errno\":%d,"
               "\"physical_hole_verified\":false}\n", errno);
        return 3;
    }
    const char *stage = "capabilities";
    int passed = 0, error = 0, master = drmIsMaster(fd);
    uint32_t selected = 0, primary = 0, crtc_id = 0, crtc_index = 0, fb = 0;
    uint64_t primary_zpos = 0, overlay_zpos = 0;
    uint32_t width = 0, height = 0;
    struct drm_mode_create_dumb dumb = {0};
    drmModeRes *resources = NULL;
    drmModePlaneRes *planes = NULL;
    drmModeAtomicReq *request = NULL;
    if (drmSetClientCap(fd, DRM_CLIENT_CAP_UNIVERSAL_PLANES, 1) ||
        drmSetClientCap(fd, DRM_CLIENT_CAP_ATOMIC, 1)) goto done;
    resources = drmModeGetResources(fd);
    if (!resources) goto done;
    stage = "active_crtc";
    for (int i = 0; i < resources->count_crtcs && i < 32; ++i) {
        drmModeCrtc *crtc = drmModeGetCrtc(fd, resources->crtcs[i]);
        if (crtc && crtc->mode_valid) {
            crtc_id = crtc->crtc_id;
            crtc_index = (uint32_t)i;
            width = crtc->mode.hdisplay;
            height = crtc->mode.vdisplay;
        }
        if (crtc) drmModeFreeCrtc(crtc);
        if (crtc_id) break;
    }
    if (!crtc_id) { errno = ENODEV; goto done; }
    stage = "unused_overlay";
    planes = drmModeGetPlaneResources(fd);
    if (!planes) goto done;
    for (uint32_t i = 0; i < planes->count_planes; ++i) {
        drmModePlane *plane = drmModeGetPlane(fd, planes->planes[i]);
        if (!plane) continue;
        uint64_t type = UINT64_MAX, owner = 0, current_fb = 0;
        property(fd, plane->plane_id, DRM_MODE_OBJECT_PLANE, "type", NULL, &type, NULL);
        property(fd, plane->plane_id, DRM_MODE_OBJECT_PLANE, "CRTC_ID", NULL, &owner, NULL);
        property(fd, plane->plane_id, DRM_MODE_OBJECT_PLANE, "FB_ID", NULL, &current_fb, NULL);
        if (type == DRM_PLANE_TYPE_PRIMARY && owner == crtc_id && current_fb) {
            primary = plane->plane_id;
            property(fd, primary, DRM_MODE_OBJECT_PLANE, "zpos", NULL, &primary_zpos, NULL);
        }
        int argb = 0;
        for (uint32_t j = 0; j < plane->count_formats; ++j)
            argb |= plane->formats[j] == DRM_FORMAT_ARGB8888;
        if (type == DRM_PLANE_TYPE_OVERLAY && !owner && !current_fb && argb &&
            (plane->possible_crtcs & (1u << crtc_index)) &&
            (!selected || plane->plane_id < selected)) selected = plane->plane_id;
        drmModeFreePlane(plane);
    }
    if (!selected || !primary) { errno = ENODEV; goto done; }
    stage = "create_dumb";
    dumb.width = width; dumb.height = height; dumb.bpp = 32;
    if (drmIoctl(fd, DRM_IOCTL_MODE_CREATE_DUMB, &dumb)) goto done;
    uint32_t handles[4] = {dumb.handle, 0, 0, 0};
    uint32_t pitches[4] = {dumb.pitch, 0, 0, 0}, offsets[4] = {0};
    stage = "addfb";
    if (drmModeAddFB2(fd, width, height, DRM_FORMAT_ARGB8888,
                      handles, pitches, offsets, &fb, 0)) goto done;
    stage = "atomic_properties";
    request = drmModeAtomicAlloc();
    if (!request) { errno = ENOMEM; goto done; }
    if (add(fd, request, selected, "FB_ID", fb) ||
        add(fd, request, selected, "CRTC_ID", crtc_id) ||
        add(fd, request, selected, "SRC_X", 0) ||
        add(fd, request, selected, "SRC_Y", 0) ||
        add(fd, request, selected, "SRC_W", (uint64_t)width << 16) ||
        add(fd, request, selected, "SRC_H", (uint64_t)height << 16) ||
        add(fd, request, selected, "CRTC_X", 0) ||
        add(fd, request, selected, "CRTC_Y", 0) ||
        add(fd, request, selected, "CRTC_W", width) ||
        add(fd, request, selected, "CRTC_H", height)) goto done;
    uint32_t zpos_id = 0, zpos_flags = 0;
    if (!property(fd, selected, DRM_MODE_OBJECT_PLANE, "zpos", &zpos_id, &overlay_zpos, &zpos_flags)) {
        drmModePropertyRes *zpos = drmModeGetProperty(fd, zpos_id);
        if (zpos && !(zpos_flags & DRM_MODE_PROP_IMMUTABLE) &&
            (zpos_flags & DRM_MODE_PROP_RANGE) && zpos->count_values >= 2) {
            overlay_zpos = zpos->values[0];
            if (drmModeAtomicAddProperty(request, selected, zpos_id, overlay_zpos) < 0) {
                drmModeFreeProperty(zpos);
                goto done;
            }
        }
        if (zpos) drmModeFreeProperty(zpos);
    }
    stage = "atomic_test_only";
    if (drmModeAtomicCommit(fd, request, DRM_MODE_ATOMIC_TEST_ONLY, NULL)) goto done;
    passed = 1;
done:
    error = passed ? 0 : errno;
    if (request) drmModeAtomicFree(request);
    if (fb) drmModeRmFB(fd, fb);
    if (dumb.handle) {
        struct drm_mode_destroy_dumb destroy = {.handle = dumb.handle};
        drmIoctl(fd, DRM_IOCTL_MODE_DESTROY_DUMB, &destroy);
    }
    if (planes) drmModeFreePlaneResources(planes);
    if (resources) drmModeFreeResources(resources);
    close(fd);
    printf("{\"test_only\":true,\"passed\":%s,\"stage\":\"%s\",\"errno\":%d,"
           "\"drm_master\":%s,\"crtc\":%u,\"primary_plane\":%u,\"overlay_plane\":%u,"
           "\"primary_zpos\":%llu,\"overlay_zpos\":%llu,\"envelope\":\"%ux%u\","
           "\"physical_hole_verified\":false}\n",
           passed ? "true" : "false", stage, error, master ? "true" : "false",
           crtc_id, primary, selected, (unsigned long long)primary_zpos,
           (unsigned long long)overlay_zpos, width, height);
    return passed ? 0 : 3;
}
