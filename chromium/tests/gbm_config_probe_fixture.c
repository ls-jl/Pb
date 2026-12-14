// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
/* Controlled public GBM/device boundary; not vendor-driver validation. */
#define _GNU_SOURCE
#include <assert.h>
#include <drm_fourcc.h>
#include <errno.h>
#include <fcntl.h>
#include <gbm.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>

int probe_main(int, char **);
struct gbm_device { unsigned marker; };
struct gbm_bo { uint32_t width, height, format, flags; };
static struct gbm_device device = {1};
static struct gbm_bo buffer;
static unsigned opened, closed, created, destroyed, queried, attempts, live;
static unsigned modifier_attempts;
static const char *mode;

int __wrap_open(const char *path, int flags, ...)
{
    assert(!strcmp(path, "/dev/dri/card0") && flags == (O_RDWR | O_CLOEXEC | O_NOFOLLOW));
    ++opened;
    if (!strcmp(mode, "open-failed")) { errno = EACCES; return -1; }
    return 42;
}
int __wrap_fstat(int fd, struct stat *st)
{
    assert(fd == 42); memset(st, 0, sizeof(*st));
    st->st_mode = S_IFCHR; st->st_rdev = makedev(226, !strcmp(mode, "wrong-device") ? 1 : 0);
    return 0;
}
int __wrap_close(int fd) { assert(fd == 42 && !live); ++closed; return 0; }
struct gbm_device *gbm_create_device(int fd)
{
    assert(fd == 42); ++created;
    return !strcmp(mode, "create-failed") ? NULL : &device;
}
void gbm_device_destroy(struct gbm_device *value) { assert(value == &device && !live); ++destroyed; }
int gbm_device_is_format_supported(struct gbm_device *value, uint32_t format, uint32_t flags)
{
    assert(value == &device && !live); ++queried;
    assert(format == DRM_FORMAT_NV12 || format == DRM_FORMAT_ABGR8888);
    assert(flags == 1 || flags == 5 || flags == 17 || flags == 21);
    if (format == DRM_FORMAT_ABGR8888 || !strcmp(mode, "disagree")) return 1;
    return !(flags & GBM_BO_USE_LINEAR);
}
struct gbm_bo *gbm_bo_create(struct gbm_device *value, uint32_t width, uint32_t height, uint32_t format, uint32_t flags)
{
    assert(value == &device && !live); ++attempts;
    assert((width == 64 && height == 64) || (width == 640 && height == 480));
    if (format == DRM_FORMAT_NV12 && (!strcmp(mode, "disagree") || flags & GBM_BO_USE_LINEAR)) {
        errno = EINVAL; return NULL;
    }
    buffer = (struct gbm_bo){width, height, format, flags}; ++live; return &buffer;
}
uint32_t gbm_bo_get_stride(struct gbm_bo *bo) { assert(bo == &buffer && live == 1); return bo->width * (bo->format == DRM_FORMAT_ABGR8888 ? 4 : 1); }
void gbm_bo_destroy(struct gbm_bo *bo) { assert(bo == &buffer && live == 1); --live; }
struct gbm_bo *gbm_bo_create_with_modifiers(struct gbm_device *value, uint32_t width, uint32_t height,
    uint32_t format, const uint64_t *modifiers, const unsigned count)
{
    assert(value == &device && !live && count == 1 && modifiers && modifiers[0] == DRM_FORMAT_MOD_LINEAR);
    ++modifier_attempts;
    assert((width == 1 && height == 1) || (width == 2 && height == 2) ||
        (width == 64 && height == 64) || (width == 640 && height == 480));
    if (format == DRM_FORMAT_NV12 && width == 1) { errno = EINVAL; return NULL; }
    buffer = (struct gbm_bo){width, height, format, 0}; ++live; return &buffer;
}
uint64_t gbm_bo_get_modifier(struct gbm_bo *bo) { assert(bo == &buffer && live == 1); return DRM_FORMAT_MOD_LINEAR; }
int gbm_bo_get_plane_count(struct gbm_bo *bo) { assert(bo == &buffer && live == 1); return bo->format == DRM_FORMAT_NV12 ? 2 : 1; }
int main(int argc, char **argv)
{
    assert(argc == 2); mode = argv[1];
    char *good[] = {"config-probe", !strcmp(mode, "modifiers") ? "--offscreen-modifiers" : "--offscreen-configs"};
    int result = probe_main(!strcmp(mode, "bad-argv") ? 1 : 2, good);
    if (!strcmp(mode, "bad-argv")) assert(result == 2 && !opened);
    else if (!strcmp(mode, "open-failed")) assert(result == 3 && opened == 1 && !closed);
    else if (!strcmp(mode, "wrong-device")) assert(result == 3 && closed == 1 && !created);
    else if (!strcmp(mode, "create-failed")) assert(result == 4 && closed == 1 && created == 1 && !destroyed);
    else if (!strcmp(mode, "modifiers")) assert(result == 0 && closed == 1 && destroyed == 1 && !queried && !attempts && modifier_attempts == 8 && !live);
    else assert(result == 0 && closed == 1 && destroyed == 1 && queried == 16 && attempts == 16 && !live);
    return 0;
}
