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
#ifndef PEN_TIME_H
#define PEN_TIME_H
#include <stdbool.h>
#include <stdint.h>
#include <time.h>

static inline bool pen_time_to_ns(const struct timespec *time,uint64_t *value)
{
    *value=0;
    if(time->tv_sec<0 || time->tv_nsec<0 || time->tv_nsec>=1000000000L ||
        (uint64_t)time->tv_sec>(UINT64_MAX-(uint64_t)time->tv_nsec)/1000000000u)return false;
    uint64_t ns=(uint64_t)time->tv_sec*1000000000u+(uint64_t)time->tv_nsec;
    if(ns<1000)return false; /* Input deadlines use positive microseconds. */
    *value=ns;return true;
}
static inline bool pen_time_now(struct timespec *time,uint64_t *value)
{
    struct timespec sample={0};*time=sample;*value=0;
    if(clock_gettime(CLOCK_MONOTONIC,&sample) || !pen_time_to_ns(&sample,value))return false;
    *time=sample;return true;
}
static inline struct timespec pen_time_stamp(uint64_t ns)
{ return (struct timespec){ns/1000000000u,ns%1000000000u}; }
#endif
