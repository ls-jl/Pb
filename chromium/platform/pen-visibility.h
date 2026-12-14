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
#ifndef PEN_VISIBILITY_H
#define PEN_VISIBILITY_H
#include <stdbool.h>
#include <stdint.h>
#include "pen-alpha-wire.h"
struct pen_kms;
struct pen_visibility;
struct pen_host_scene;
enum pen_visibility_state {
    PEN_VISIBLE_CLEAR, PEN_VISIBLE_COVERED, PEN_VISIBLE_CHANGED, PEN_VISIBLE_UNSUPPORTED, PEN_VISIBLE_IO_ERROR,
    PEN_VISIBLE_PENDING
};
struct pen_visibility_result {
    enum pen_visibility_state state; uint32_t fb; uint64_t elapsed_us;
    bool recheck; /* Completed/expired alpha only, not input authorization. */
    bool alpha_observed;
    bool copy_observed; /* Full-frame copy result, not an input grant. */
    struct pen_alpha_observation alpha;
    char failure[448]; /* Numeric first-failure diagnostics; no pixel/input data. */
};
enum pen_visibility_cost {
    PEN_VIS_SNAPSHOT, PEN_VIS_IMPORT, PEN_VIS_MAP, PEN_VIS_SYNC_START,
    PEN_VIS_SCAN, PEN_VIS_SYNC_END, PEN_VIS_CLOSE, PEN_VIS_COST_COUNT
};
struct pen_visibility_profile {
    uint64_t cost_us[PEN_VIS_COST_COUNT], minor_faults, major_faults;
    unsigned clock_errors;
    bool faults_valid;
};
struct pen_visibility *pen_visibility_create(const struct pen_kms *);
void pen_visibility_destroy(struct pen_visibility *);
bool pen_visibility_prepare_gpu(struct pen_visibility *);
struct pen_visibility_result pen_visibility_read(struct pen_visibility *);
struct pen_visibility_result pen_visibility_read_scene(struct pen_visibility *, const struct pen_host_scene *);
/* Optional bounded diagnostics; NULL preserves the normal untimed path. */
struct pen_visibility_result pen_visibility_read_profiled(struct pen_visibility *, const struct pen_host_scene *,
    struct pen_visibility_profile *);
/* Only explicit copy/CPU-reader capabilities enable readiness dispatch. One job owns
 * its source mapping/sync lease until a terminal result or safe destruction. */
bool pen_visibility_readiness(const struct pen_visibility *);
struct pen_visibility_result pen_visibility_submit(struct pen_visibility *,const struct pen_host_scene *,struct pen_visibility_profile *);
struct pen_visibility_result pen_visibility_complete(struct pen_visibility *,struct pen_visibility_profile *);
int pen_visibility_fd(const struct pen_visibility *);
uint64_t pen_visibility_deadline_ns(const struct pen_visibility *);
const char *pen_visibility_name(enum pen_visibility_state);
#endif
