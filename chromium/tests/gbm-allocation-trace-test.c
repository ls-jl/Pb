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
#include <assert.h>
#include <errno.h>
#include <gbm.h>
#include <pthread.h>
#include <stdint.h>
#include <string.h>

#define INVALID_MODIFIER UINT64_C(0x00ffffffffffffff)
#define AR24 UINT32_C(0x34325241)
#define AB24 UINT32_C(0x34324241)

#ifdef PEN_TRACE_VENDOR
struct gbm_bo { uint32_t width, height, format; };
static _Thread_local struct gbm_bo result;

struct gbm_bo *gbm_bo_create(struct gbm_device *d, uint32_t w, uint32_t h, uint32_t f, uint32_t flags)
{
    assert(d == (void *)1 && flags == 9);
    if (!w) { errno = ENOMEM; return NULL; }
    result = (struct gbm_bo){w, h, f}; errno = EBUSY; return &result;
}
struct gbm_bo *gbm_bo_create_with_modifiers(struct gbm_device *d, uint32_t w, uint32_t h,
    uint32_t f, const uint64_t *modifiers, const unsigned count)
{
    assert(d == (void *)1 && count && modifiers[0] == 0);
    return gbm_bo_create(d, w, h, f, 9);
}
struct gbm_bo *gbm_bo_import(struct gbm_device *d, uint32_t type, void *data, uint32_t flags)
{
    assert(d == (void *)1 && flags == 9);
    if (type == GBM_BO_IMPORT_FD) {
        const struct gbm_import_fd_data *p = data;
        result = (struct gbm_bo){p->width,p->height,p->format};
    } else if (type == GBM_BO_IMPORT_FD_MODIFIER) {
        const struct gbm_import_fd_modifier_data *p = data;
        result = (struct gbm_bo){p->width,p->height,p->format};
    } else { assert(type == 123 && !data); errno = EINVAL; return NULL; }
    errno = EBUSY; return &result;
}
uint64_t gbm_bo_get_modifier(struct gbm_bo *bo) { assert(bo == &result); errno = ERANGE; return INVALID_MODIFIER; }
int gbm_bo_get_plane_count(struct gbm_bo *bo) { assert(bo == &result); return 1; }
uint32_t gbm_bo_get_width(struct gbm_bo *bo) { return bo->width; }
uint32_t gbm_bo_get_height(struct gbm_bo *bo) { return bo->height; }
uint32_t gbm_bo_get_format(struct gbm_bo *bo) { return bo->format; }
uint32_t gbm_bo_get_stride(struct gbm_bo *bo) { return bo->width * 4; }
uint32_t gbm_bo_get_offset(struct gbm_bo *bo, int plane) { assert(bo && plane == 0); return 0; }
#else
static void *thread(void *arg)
{
    (void)arg;
    for (unsigned i = 0; i < 32; ++i) {
        struct gbm_bo *bo = gbm_bo_create((void *)1, 64, 32, AR24, 9);
        assert(bo && errno == EBUSY);
    }
    return NULL;
}
int main(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "threads")) {
        pthread_t threads[8];
        for (unsigned i = 0; i < 8; ++i) assert(!pthread_create(&threads[i], NULL, thread, NULL));
        for (unsigned i = 0; i < 8; ++i) assert(!pthread_join(threads[i], NULL));
        return 0;
    }
    assert(gbm_bo_create((void *)1, 64, 32, AR24, 9) && errno == EBUSY);
    const uint64_t modifiers[] = {0, INVALID_MODIFIER};
    assert(gbm_bo_create_with_modifiers((void *)1, 568, 1210, AB24, modifiers, 2) && errno == EBUSY);
    struct gbm_import_fd_data input = {.fd=99,.width=31,.height=19,.stride=124,.format=AR24};
    assert(gbm_bo_import((void *)1, GBM_BO_IMPORT_FD, &input, 9) && errno == EBUSY);
    struct gbm_import_fd_modifier_data modified = {.width=72,.height=34,.format=AB24,.num_fds=1,.modifier=INVALID_MODIFIER};
    assert(gbm_bo_import((void *)1, GBM_BO_IMPORT_FD_MODIFIER, &modified, 9) && errno == EBUSY);
    assert(!gbm_bo_create((void *)1, 0, 32, AR24, 9) && errno == ENOMEM);
    assert(!gbm_bo_import((void *)1, 123, NULL, 9) && errno == EINVAL);
    uint64_t many[12] = {0};
    assert(gbm_bo_create_with_modifiers((void *)1, 11, 22, AB24, many, 12) && errno == EBUSY);
    for (unsigned i = 0; i < 100; ++i) assert(gbm_bo_create((void *)1, 64, 32, AR24, 9) && errno == EBUSY);
    return 0;
}
#endif
