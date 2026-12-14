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
