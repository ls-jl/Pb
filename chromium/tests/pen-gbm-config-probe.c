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
 * Finite offscreen allocation query. No DRM master, FB, plane, EGL or modules.
 * Reported support/allocation is not import, render, map or scanout acceptance.
 */
#define _GNU_SOURCE
#include <drm_fourcc.h>
#include <errno.h>
#include <fcntl.h>
#include <gbm.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>

int main(int argc, char **argv)
{
    bool modifiers = argc == 2 && !strcmp(argv[1], "--offscreen-modifiers");
    if (argc != 2 || (!modifiers && strcmp(argv[1], "--offscreen-configs"))) return 2;
    int fd = open("/dev/dri/card0", O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) return 3;
    struct stat st;
    if (fstat(fd, &st) || !S_ISCHR(st.st_mode) || major(st.st_rdev) != 226 || minor(st.st_rdev) != 0) {
        close(fd); return 3;
    }
    struct gbm_device *device = gbm_create_device(fd);
    if (!device) { close(fd); return 4; }
    const uint32_t formats[] = {DRM_FORMAT_ABGR8888, DRM_FORMAT_NV12};
    const uint32_t flags[] = {GBM_BO_USE_SCANOUT,
        GBM_BO_USE_SCANOUT | GBM_BO_USE_RENDERING,
        GBM_BO_USE_SCANOUT | GBM_BO_USE_LINEAR,
        GBM_BO_USE_SCANOUT | GBM_BO_USE_RENDERING | GBM_BO_USE_LINEAR};
    const uint32_t sizes[][2] = {{64, 64}, {640, 480}};
    bool first = true;
    printf("{\"version\":%u,\"offscreen\":true,\"rows\":[", modifiers ? 2u : 1u);
    if (modifiers) {
        const uint64_t linear = DRM_FORMAT_MOD_LINEAR;
        const uint32_t shapes[][2] = {{1, 1}, {2, 2}, {64, 64}, {640, 480}};
        for (unsigned f = 0; f < 2; ++f) {
            for (unsigned s = 0; s < 4; ++s) {
                errno = 0;
                struct gbm_bo *bo = gbm_bo_create_with_modifiers(device, shapes[s][0], shapes[s][1], formats[f], &linear, 1);
                int saved_errno = errno;
                printf("%s{\"api\":\"modifiers\",\"format\":%u,\"width\":%u,\"height\":%u,"
                       "\"flags_known\":false,\"requested_modifier\":%" PRIu64 ",\"allocated\":%s,"
                       "\"allocation_errno\":%d,\"returned_modifier\":%" PRIu64 ",\"planes\":%d,\"stride\":%u}",
                       first ? "" : ",", formats[f], shapes[s][0], shapes[s][1], linear,
                       bo ? "true" : "false", saved_errno, bo ? gbm_bo_get_modifier(bo) : 0,
                       bo ? gbm_bo_get_plane_count(bo) : 0, bo ? gbm_bo_get_stride(bo) : 0);
                first = false;
                if (bo) gbm_bo_destroy(bo);
            }
        }
    } else {
        for (unsigned f = 0; f < 2; ++f) {
            for (unsigned s = 0; s < 2; ++s) {
                for (unsigned u = 0; u < 4; ++u) {
                    errno = 0;
                    int supported = gbm_device_is_format_supported(device, formats[f], flags[u]);
                    int support_errno = errno;
                    errno = 0;
                    struct gbm_bo *bo = gbm_bo_create(device, sizes[s][0], sizes[s][1], formats[f], flags[u]);
                    int allocation_errno = errno;
                    uint32_t stride = bo ? gbm_bo_get_stride(bo) : 0;
                    printf("%s{\"format\":%u,\"width\":%u,\"height\":%u,\"flags\":%u,"
                           "\"declared_support\":%d,\"support_errno\":%d,\"allocated\":%s,"
                           "\"allocation_errno\":%d,\"stride\":%u}", first ? "" : ",",
                           formats[f], sizes[s][0], sizes[s][1], flags[u], supported,
                           support_errno, bo ? "true" : "false", allocation_errno, stride);
                    first = false;
                    if (bo) gbm_bo_destroy(bo);
                }
            }
        }
    }
    gbm_device_destroy(device);
    close(fd);
    printf("]}\n");
    return ferror(stdout) ? 5 : 0;
}
