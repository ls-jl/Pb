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

#include <dlfcn.h>
#include <errno.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

struct gbm_bo;
struct gbm_device;

typedef struct gbm_bo *(*CreateWithModifiersFn)(struct gbm_device *, uint32_t,
                                                uint32_t, uint32_t,
                                                const uint64_t *, unsigned int);
typedef struct gbm_bo *(*CreateWithModifiers2Fn)(struct gbm_device *, uint32_t,
                                                uint32_t, uint32_t,
                                                const uint64_t *, unsigned int, uint32_t);
typedef int (*GetFdPerPlaneFn)(struct gbm_bo *, int);
typedef int (*GetBoIntFn)(struct gbm_bo *);
typedef struct gbm_device *(*CreateDeviceFn)(int);
typedef void (*DestroyDeviceFn)(struct gbm_device *);
typedef int (*DeviceGetFdFn)(struct gbm_device *);

struct DeviceFDEntry {
    struct gbm_device *device;
    int fd;
    int owned;
    struct DeviceFDEntry *next;
};

static pthread_mutex_t device_fd_lock = PTHREAD_MUTEX_INITIALIZER;
static struct DeviceFDEntry *device_fds;
static CreateDeviceFn create_device;
static DestroyDeviceFn destroy_device;
static DeviceGetFdFn get_device_fd;
static pthread_once_t device_once = PTHREAD_ONCE_INIT;

static void resolve_device_functions(void)
{
    create_device = (CreateDeviceFn)dlsym(RTLD_NEXT, "gbm_create_device");
    destroy_device = (DestroyDeviceFn)dlsym(RTLD_NEXT, "gbm_device_destroy");
    get_device_fd = (DeviceGetFdFn)dlsym(RTLD_NEXT, "gbm_device_get_fd");
}

/* Entry access and fallback acquisition are serialized by device_fd_lock.
 * As with GBM's borrowed-fd API, callers must not use a device during destroy. */
static struct DeviceFDEntry *find_device_fd(struct gbm_device *device)
{
    struct DeviceFDEntry *entry;

    for (entry = device_fds; entry; entry = entry->next) {
        if (entry->device == device)
            return entry;
    }
    return NULL;
}

struct gbm_device *gbm_create_device(int fd)
{
    struct DeviceFDEntry *entry;
    struct gbm_device *device;

    pthread_once(&device_once, resolve_device_functions);
    if (!create_device || !destroy_device) {
        errno = ENOSYS;
        return NULL;
    }
    /* Reserve cleanup bookkeeping before creating any vendor resource. */
    entry = malloc(sizeof(*entry));
    if (!entry) {
        errno = ENOMEM;
        return NULL;
    }

    device = create_device(fd);
    if (!device) {
        int error = errno;
        free(entry);
        errno = error;
        return NULL;
    }
    pthread_mutex_lock(&device_fd_lock);
    *entry = (struct DeviceFDEntry){ device, fd, 0, device_fds };
    device_fds = entry;
    pthread_mutex_unlock(&device_fd_lock);
    return device;
}

int gbm_device_get_fd(struct gbm_device *device)
{
    static int logged;
    struct DeviceFDEntry *entry;
    int fd;

    pthread_once(&device_once, resolve_device_functions);
    if (!device) {
        errno = EINVAL;
        return -1;
    }
    pthread_mutex_lock(&device_fd_lock);
    entry = find_device_fd(device);
    if (entry) {
        fd = entry->fd;
        pthread_mutex_unlock(&device_fd_lock);
        return fd;
    }
    if (!get_device_fd || !destroy_device) {
        pthread_mutex_unlock(&device_fd_lock);
        errno = ENOSYS;
        return -1;
    }
    entry = malloc(sizeof(*entry));
    if (!entry) {
        pthread_mutex_unlock(&device_fd_lock);
        errno = ENOMEM;
        return -1;
    }

    /*
     * This vendor GBM returns a fresh F_DUPFD_CLOEXEC descriptor on every
     * call, unlike Mesa's borrowed-fd API. Keep exactly one owned fallback for
     * devices not created through this wrapper. Reserve its entry first and
     * hold the lock through creation/publication so no duplicate loses an owner.
     */
    fd = get_device_fd(device);
    if (fd < 0) {
        int error = errno;
        pthread_mutex_unlock(&device_fd_lock);
        free(entry);
        errno = error;
        return -1;
    }
    *entry = (struct DeviceFDEntry){ device, fd, 1, device_fds };
    device_fds = entry;
    if (!logged) {
        logged = 1;
        fprintf(stderr, "mali-gbm-compat: gbm_device_get_fd=borrowed\n");
    }
    pthread_mutex_unlock(&device_fd_lock);
    return fd;
}

void gbm_device_destroy(struct gbm_device *device)
{
    struct DeviceFDEntry **link;
    struct DeviceFDEntry *entry = NULL;

    pthread_once(&device_once, resolve_device_functions);
    if (!destroy_device) {
        errno = ENOSYS;
        return;
    }
    pthread_mutex_lock(&device_fd_lock);
    for (link = &device_fds; *link; link = &(*link)->next) {
        if ((*link)->device == device) {
            entry = *link;
            *link = entry->next;
            break;
        }
    }
    pthread_mutex_unlock(&device_fd_lock);
    destroy_device(device);
    if (entry && entry->owned)
        close(entry->fd);
    free(entry);
}

/* Prefer native standard entry points. Only old blobs need name translation;
 * overriding a newer implementation can lose flags or hide its export API. */
static CreateWithModifiers2Fn native_create_with_modifiers2;
static CreateWithModifiersFn legacy_create_with_modifiers;
static GetFdPerPlaneFn native_get_fd_for_plane, legacy_get_fd_per_plane;
static GetBoIntFn single_get_fd, single_plane_count;
static pthread_once_t modifiers_once = PTHREAD_ONCE_INIT;
static pthread_once_t plane_fd_once = PTHREAD_ONCE_INIT;

static void *vendor_symbol(const char *name)
{
    /* Never borrow a same-named Mesa function for an opaque Mali BO. The
     * GPU profile already loads this pinned vendor; do not load a fallback. */
    void *vendor = dlopen("libmali.so.1", RTLD_NOW | RTLD_NOLOAD | RTLD_LOCAL);
    if (!vendor) return NULL;
    void *symbol = dlsym(vendor, name);
    dlclose(vendor);
    return symbol;
}

static void resolve_modifiers(void)
{
    native_create_with_modifiers2 = (CreateWithModifiers2Fn)vendor_symbol(
        "gbm_bo_create_with_modifiers2");
    if (!native_create_with_modifiers2)
        legacy_create_with_modifiers = (CreateWithModifiersFn)vendor_symbol(
            "gbm_bo_create_with_modifiers");
}

static void resolve_plane_fd(void)
{
    native_get_fd_for_plane = (GetFdPerPlaneFn)vendor_symbol(
        "gbm_bo_get_fd_for_plane");
    if (!native_get_fd_for_plane)
        legacy_get_fd_per_plane = (GetFdPerPlaneFn)vendor_symbol(
            "gbm_bo_get_fd_per_plane");
    if (!native_get_fd_for_plane && !legacy_get_fd_per_plane) {
        single_get_fd = (GetBoIntFn)vendor_symbol("gbm_bo_get_fd");
        single_plane_count = (GetBoIntFn)vendor_symbol("gbm_bo_get_plane_count");
    }
}

struct gbm_bo *gbm_bo_create_with_modifiers2(struct gbm_device *device,
                                             uint32_t width,
                                             uint32_t height,
                                             uint32_t format,
                                             const uint64_t *modifiers,
                                             unsigned int count,
                                             uint32_t flags)
{
    pthread_once(&modifiers_once, resolve_modifiers);
    if (native_create_with_modifiers2)
        return native_create_with_modifiers2(device, width, height, format, modifiers, count, flags);
    if (!legacy_create_with_modifiers) {
        fprintf(stderr, "mali-gbm-compat: gbm_bo_create_with_modifiers missing\n");
        errno = ENOSYS;
        return NULL;
    }
    return legacy_create_with_modifiers(device, width, height, format, modifiers, count);
}

int gbm_bo_get_fd_for_plane(struct gbm_bo *bo, int plane)
{
    pthread_once(&plane_fd_once, resolve_plane_fd);
    if (native_get_fd_for_plane)
        return native_get_fd_for_plane(bo, plane);
    if (legacy_get_fd_per_plane)
        return legacy_get_fd_per_plane(bo, plane);
    if (!single_get_fd || !single_plane_count) {
        fprintf(stderr, "mali-gbm-compat: GBM plane export API missing\n");
        errno = ENOSYS;
        return -1;
    }
    if (!bo || plane != 0) {
        errno = EINVAL;
        return -1;
    }
    /* Old Wayland Mali exports only the whole BO. It is equivalent to plane
     * zero only after the same vendor confirms a single-plane allocation. */
    if (single_plane_count(bo) != 1) {
        errno = ENOTSUP;
        return -1;
    }
    return single_get_fd(bo);
}
