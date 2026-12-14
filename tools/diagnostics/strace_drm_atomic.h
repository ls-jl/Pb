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
 * Read-only DRM_MODE_ATOMIC argument decoder for a private strace 4.20 build.
 * Layout follows Linux include/uapi/drm/drm_mode.h, never driver-private ABI.
 * The caller supplies strace's stopped-tracee reader and output functions.
 */
#ifndef PB_STRACE_DRM_ATOMIC_H
#define PB_STRACE_DRM_ATOMIC_H
#include <stdint.h>

struct pb_drm_atomic {
    uint32_t flags, count_objs;
    uint64_t objs_ptr, count_props_ptr, props_ptr, prop_values_ptr;
    uint64_t reserved, user_data;
};

static int pb_drm_atomic_decode(struct tcb *tcp, unsigned code, kernel_ulong_t arg)
{
    if (code != 0xc03864bcU) return 0;
    struct pb_drm_atomic call;
    uint32_t objects[64], counts[64], properties[512];
    uint64_t values[512];
    unsigned total = 0;
    tprints(", ");
    if (umoven(tcp, arg, sizeof(call), &call)) {
        tprints("{\"pb_atomic_error\":\"unreadable_header\"}");
        return RVAL_IOCTL_DECODED;
    }
    tprintf("{\"pb_atomic_flags\":%u,\"count_objs\":%u", call.flags, call.count_objs);
    if (call.count_objs > 64) {
        tprints(",\"pb_atomic_error\":\"object_limit\"}");
        return RVAL_IOCTL_DECODED;
    }
    if (call.count_objs && (umoven(tcp, call.objs_ptr, call.count_objs * 4, objects) ||
        umoven(tcp, call.count_props_ptr, call.count_objs * 4, counts))) {
        tprints(",\"pb_atomic_error\":\"unreadable_objects\"}");
        return RVAL_IOCTL_DECODED;
    }
    for (unsigned i = 0; i < call.count_objs; ++i) {
        if (counts[i] > 512 - total) {
            tprints(",\"pb_atomic_error\":\"property_limit\"}");
            return RVAL_IOCTL_DECODED;
        }
        total += counts[i];
    }
    if (total && (umoven(tcp, call.props_ptr, total * 4, properties) ||
        umoven(tcp, call.prop_values_ptr, total * 8, values))) {
        tprints(",\"pb_atomic_error\":\"unreadable_properties\"}");
        return RVAL_IOCTL_DECODED;
    }
    tprints(",\"objects\":[");
    unsigned at = 0;
    for (unsigned i = 0; i < call.count_objs; ++i) {
        tprintf("%s{\"id\":%u,\"properties\":[", i ? "," : "", objects[i]);
        for (unsigned j = 0; j < counts[i]; ++j, ++at)
            tprintf("%s{\"id\":%u,\"value\":%llu}", j ? "," : "", properties[at],
                    (unsigned long long)values[at]);
        tprints("]}");
    }
    tprints("]}");
    return RVAL_IOCTL_DECODED;
}
#endif
