/* Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#include <stdint.h>
#include <mpp_buffer.h>

/* MPP documents allocation flags in the high bits of its C enum argument.
 * Keep that conversion in C: storing those bits in a C++ enum is outside the
 * enum's declared value range and is rejected by enum sanitization. */
int pen_buffer_group_create(void** group, uint32_t flags)
{
    return mpp_buffer_group_get(group, (MppBufferType)flags,
                               MPP_BUFFER_INTERNAL, "pen_mpp", __func__);
}
