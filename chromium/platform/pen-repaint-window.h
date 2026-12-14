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
#ifndef PEN_REPAINT_WINDOW_H
#define PEN_REPAINT_WINDOW_H
#include <stdbool.h>
#include <string.h>

#if defined(PEN_REPAINT_WINDOW_TRIAL) && PEN_REPAINT_WINDOW_TRIAL != 7 && PEN_REPAINT_WINDOW_TRIAL != 11 && PEN_REPAINT_WINDOW_TRIAL != 13
#error Only the isolated 7/11/13 millisecond repaint trial is supported
#endif
#if defined(PEN_KMS_FLIP_COMPLETION_TRIAL) && PEN_KMS_FLIP_COMPLETION_TRIAL != 1
#error Only the explicit flip-event trial is supported
#endif
#if defined(PEN_PARENT_SURFACE_TRIAL) && PEN_PARENT_SURFACE_TRIAL != 1
#error Only the explicit parent-compositor trial is supported
#endif

static inline bool pen_repaint_trial_authorized(const char *diagnostics,const char *lease)
{
#if defined(PEN_REPAINT_WINDOW_TRIAL) || defined(PEN_KMS_FLIP_COMPLETION_TRIAL) || defined(PEN_PARENT_SURFACE_TRIAL)
    if(!diagnostics || strcmp(diagnostics,"1") || !lease || !*lease)return false;
    unsigned seconds=0,digits=0;
    for(const char *p=lease;*p;++p){
        if(*p<'0' || *p>'9' || ++digits>4)return false;
        seconds=seconds*10+(unsigned)(*p-'0');
    }
    return seconds>=15 && seconds<=3600;
#else
    (void)diagnostics;(void)lease;return true;
#endif
}

static inline int pen_repaint_window(int upstream,bool gpu)
{
#ifdef PEN_REPAINT_WINDOW_TRIAL
    return gpu?PEN_REPAINT_WINDOW_TRIAL:upstream;
#else
    (void)gpu;return upstream;
#endif
}
#endif
