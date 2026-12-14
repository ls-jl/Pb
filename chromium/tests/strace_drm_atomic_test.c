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
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint64_t kernel_ulong_t;
struct tcb { int unused; };
#define RVAL_IOCTL_DECODED 1
static char output[65536];
static size_t used;
struct region { const void *at; size_t size; };
static struct region regions[8];
static unsigned nregions, reads;
static void tprints(const char *s)
{
    size_t n = strlen(s); assert(n < sizeof(output) - used);
    memcpy(output + used, s, n + 1); used += n;
}
static void tprintf(const char *fmt, ...)
{
    va_list ap; va_start(ap, fmt);
    int n = vsnprintf(output + used, sizeof(output) - used, fmt, ap);
    va_end(ap); assert(n >= 0 && (size_t)n < sizeof(output) - used); used += n;
}
static int umoven(struct tcb *tcp, uint64_t address, unsigned size, void *out)
{
    (void)tcp; ++reads;
    for (unsigned i = 0; i < nregions; ++i) {
        uintptr_t start = (uintptr_t)regions[i].at;
        if (address >= start && address - start <= regions[i].size &&
            size <= regions[i].size - (address - start)) {
            memcpy(out, (const void *)(uintptr_t)address, size); return 0;
        }
    }
    return -1;
}
#include "../../tools/diagnostics/strace_drm_atomic.h"
static void add(const void *p, size_t n) { assert(nregions < 8); regions[nregions++] = (struct region){p,n}; }
static void reset(void) { used = reads = 0; output[0] = 0; }
int main(void)
{
    struct tcb tcp = {0};
    uint32_t objects[64] = {66,31}, counts[64] = {2,1}, props[512] = {1,2,3};
    uint64_t values[512] = {0,65,UINT64_MAX};
    struct pb_drm_atomic call = {0x201,2,(uintptr_t)objects,(uintptr_t)counts,
        (uintptr_t)props,(uintptr_t)values,0,0};
    _Static_assert(sizeof(call) == 56, "DRM atomic UAPI layout");
    add(&call,sizeof(call)); add(objects,sizeof(objects)); add(counts,sizeof(counts));
    add(props,sizeof(props)); add(values,sizeof(values));
    assert(!pb_drm_atomic_decode(&tcp,0,(uintptr_t)&call) && !reads && !used);
    assert(pb_drm_atomic_decode(&tcp,0xc03864bcU,(uintptr_t)&call) == RVAL_IOCTL_DECODED);
    assert(strstr(output,"\"pb_atomic_flags\":513,\"count_objs\":2"));
    assert(strstr(output,"{\"id\":66,\"properties\":[{\"id\":1,\"value\":0},{\"id\":2,\"value\":65}]}"));
    assert(strstr(output,"{\"id\":31,\"properties\":[{\"id\":3,\"value\":18446744073709551615}]}"));
    assert(values[2] == UINT64_MAX && counts[0] == 2 && call.flags == 0x201);
    reset(); call.count_objs = 65;
    pb_drm_atomic_decode(&tcp,0xc03864bcU,(uintptr_t)&call);
    assert(strstr(output,"object_limit") && reads == 1);
    reset(); call.count_objs = 2; counts[0] = 512; counts[1] = UINT32_MAX;
    pb_drm_atomic_decode(&tcp,0xc03864bcU,(uintptr_t)&call);
    assert(strstr(output,"property_limit") && reads == 3);
    reset(); call.count_objs = 0; call.objs_ptr = call.count_props_ptr = 0;
    pb_drm_atomic_decode(&tcp,0xc03864bcU,(uintptr_t)&call);
    assert(strstr(output,"\"objects\":[]") && reads == 1);
    reset(); pb_drm_atomic_decode(&tcp,0xc03864bcU,1);
    assert(strstr(output,"unreadable_header") && reads == 1);
    reset(); call.count_objs = 1; call.objs_ptr = 1;
    pb_drm_atomic_decode(&tcp,0xc03864bcU,(uintptr_t)&call);
    assert(strstr(output,"unreadable_objects"));
    reset(); call.objs_ptr = (uintptr_t)objects; call.count_props_ptr = (uintptr_t)counts;
    counts[0] = 1; call.prop_values_ptr = 1;
    pb_drm_atomic_decode(&tcp,0xc03864bcU,(uintptr_t)&call);
    assert(strstr(output,"unreadable_properties"));
    reset(); call.count_objs = 64; call.prop_values_ptr = (uintptr_t)values;
    for (unsigned i = 0; i < 64; ++i) { objects[i] = i + 1; counts[i] = 8; }
    pb_drm_atomic_decode(&tcp,0xc03864bcU,(uintptr_t)&call);
    assert(strstr(output,"\"id\":64,\"properties\":") && !strstr(output,"pb_atomic_error"));
    puts("DRM atomic decoder bounds and read-only checks passed");
    return 0;
}
