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
#ifndef PEN_ADMISSION_H
#define PEN_ADMISSION_H
#include "pen-evdev.h"
#include <stdint.h>
struct pen_admission;
typedef void (*pen_admission_emit)(void *,enum pen_touch_event,int,double,double,
    const struct timespec *source,const struct timespec *delivery);
struct pen_admission *pen_admission_create(pen_admission_emit, void *);
void pen_admission_destroy(struct pen_admission *);
unsigned pen_admission_count(const struct pen_admission *);
int64_t pen_admission_oldest_us(const struct pen_admission *);
/* Retain paced timing for held contacts and delayed successor batches. */
bool pen_admission_needs_queue(const struct pen_admission *, const struct timespec *);
bool pen_admission_push(struct pen_admission *, enum pen_touch_event, int, double, double, const struct timespec *);
int64_t pen_admission_tick(struct pen_admission *, int64_t now_us, bool allowed);
void pen_admission_cancel(struct pen_admission *, const struct timespec *);
#endif
