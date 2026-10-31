// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "../runtime/pen-shared-memory.h"
#include <cassert>
#include <limits>

int main() {
  assert(pen::SharedMemoryTmpfsUsable(TMPFS_MAGIC,4096,8192,true));
  assert(!pen::SharedMemoryTmpfsUsable(TMPFS_MAGIC,4096,8191,true));
  assert(!pen::SharedMemoryTmpfsUsable(0xef53,4096,8192,true));
  assert(!pen::SharedMemoryTmpfsUsable(TMPFS_MAGIC,4096,8192,false));
  assert(!pen::SharedMemoryTmpfsUsable(TMPFS_MAGIC,0,8192,true));
  assert(pen::SharedMemoryTmpfsUsable(TMPFS_MAGIC,3000,11185,true));
  assert(!pen::SharedMemoryTmpfsUsable(TMPFS_MAGIC,3000,11184,true));
  assert(pen::SharedMemoryTmpfsUsable(TMPFS_MAGIC,std::numeric_limits<uint64_t>::max(),1,true));
  assert(!pen::SharedMemoryTmpfsUsable(TMPFS_MAGIC,std::numeric_limits<uint64_t>::max(),0,true));
}
