// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#pragma once

#include <cstdint>
#include <linux/magic.h>

namespace pen {
inline bool SharedMemoryTmpfsUsable(uint64_t type, uint64_t block_size,
    uint64_t available_blocks, bool writable) {
  constexpr uint64_t minimum = 32 * 1024 * 1024;
  return type == TMPFS_MAGIC && writable && block_size &&
      available_blocks >= minimum / block_size + (minimum % block_size != 0);
}
}
