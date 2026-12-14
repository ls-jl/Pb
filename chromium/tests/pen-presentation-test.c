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
#include "pen-presentation.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>

int main(void)
{
    assert(pen_refresh_60_supported(59820));
    assert(pen_refresh_60_supported(60000));
    assert(!pen_refresh_60_supported(0) && !pen_refresh_60_supported(50000) &&
           !pen_refresh_60_supported(90000));
    assert(!pen_active_refresh_millihz(&(drmModeModeInfo){0}));
    drmModeModeInfo mode = {.clock=80000,.htotal=1082,.vtotal=1236,.vrefresh=60};
    assert(pen_mode_refresh_millihz(&mode)==59820);
    mode.flags=DRM_MODE_FLAG_INTERLACE;
    assert(pen_mode_refresh_millihz(&mode)==119639);
    mode.flags=DRM_MODE_FLAG_DBLSCAN;
    assert(pen_mode_refresh_millihz(&mode)==29910);
    mode.flags=0;mode.vscan=2;
    assert(pen_mode_refresh_millihz(&mode)==29910);
    mode.clock=0;
    assert(pen_mode_refresh_millihz(&mode)==60000);
    mode.vrefresh=0;
    assert(pen_mode_refresh_millihz(&mode)==60000);
    mode.clock=UINT_MAX;mode.htotal=mode.vtotal=mode.vscan=USHRT_MAX;
    assert(pen_mode_refresh_millihz(&mode)==60000);
    struct pen_presentation_clock clock={0};uint64_t stamp=99;
    assert(pen_presentation_select(&clock,false,0,0,100,0,0,&stamp)==PEN_PRESENTATION_SOFTWARE && stamp==100);
    /* First vblank predates startup: do not move the published clock back. */
    assert(pen_presentation_select(&clock,true,1,95,110,30,0,&stamp)==PEN_PRESENTATION_SOFTWARE && stamp==110);
    assert(clock.old_samples==1 && clock.kernel_seen);
    assert(pen_presentation_select(&clock,true,2,120,125,30,115,&stamp)==PEN_PRESENTATION_DRM && stamp==120);
    assert(clock.hardware_frames==1);
    assert(pen_presentation_select(&clock,true,2,120,130,30,120,&stamp)==PEN_PRESENTATION_DRM && stamp==120);
    /* Failed/unsupported reads use the same-domain current clock. */
    assert(pen_presentation_select(&clock,false,0,0,140,30,0,&stamp)==PEN_PRESENTATION_SOFTWARE && stamp==140);
    assert(pen_presentation_select(&clock,true,3,135,145,30,0,&stamp)==PEN_PRESENTATION_SOFTWARE && stamp==145);
    uint64_t errors=clock.invalid_samples;
    const uint64_t samples[][3]={{4,200,150},{2,140,151},{3,141,152},{4,1,153},{4,0,154}};
    for (unsigned i=0;i<sizeof(samples)/sizeof(samples[0]);++i) {
        assert(pen_presentation_select(&clock,true,samples[i][0],samples[i][1],samples[i][2],30,0,&stamp)==PEN_PRESENTATION_SOFTWARE);
        assert(stamp==samples[i][2]);
    }
    assert(clock.invalid_samples==errors+5);
    assert(pen_presentation_select(&clock,true,4,160,165,30,0,&stamp)==PEN_PRESENTATION_DRM && stamp==160);
    assert(pen_presentation_select(&clock,true,5,170,175,30,171,&stamp)==PEN_PRESENTATION_SOFTWARE && stamp==175);
    assert(pen_presentation_select(&clock,true,6,180,176,30,0,&stamp)==PEN_PRESENTATION_SOFTWARE && stamp==176);
    assert(pen_presentation_select(&clock,false,0,0,175,30,0,&stamp)==PEN_PRESENTATION_ERROR && stamp==0);
    assert(pen_presentation_select(&clock,false,0,0,0,30,0,&stamp)==PEN_PRESENTATION_ERROR && stamp==0);
    puts("Presentation clock: exact mode metadata, monotonic kernel samples and truthful fallbacks passed");
    return 0;
}
