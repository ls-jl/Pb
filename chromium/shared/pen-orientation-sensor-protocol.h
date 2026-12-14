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
 * Sensor errors share the existing bounded packet channel, not SIGCHLD ownership.
 */
#ifndef PEN_ORIENTATION_SENSOR_PROTOCOL_H
#define PEN_ORIENTATION_SENSOR_PROTOCOL_H
#include "pen-orientation.h"
#define PEN_ORIENTATION_SAMPLE_ERROR UINT32_C(0x80000000)
static inline unsigned pen_orientation_sensor_for_exit(int code)
{
    return code==3?PEN_SENSOR_BUSY:code==4?PEN_SENSOR_CONTROL_FAILED:
        code==5?PEN_SENSOR_READ_FAILED:code==6?PEN_SENSOR_RESTORE_FAILED:PEN_SENSOR_HELPER_FAILED;
}
static inline unsigned pen_orientation_sample_error(const struct pen_orientation_sample *sample)
{
    if(!(sample->valid&PEN_ORIENTATION_SAMPLE_ERROR))return 0;
    unsigned status=sample->valid&~PEN_ORIENTATION_SAMPLE_ERROR;
    return status>=PEN_SENSOR_BUSY && status<=PEN_SENSOR_HELPER_FAILED?status:PEN_SENSOR_HELPER_FAILED;
}
#endif
