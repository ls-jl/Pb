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
#include "../embedder/pen_vpu_factory_policy.h"
#include <cassert>

int main() {
  for (unsigned flags = 0; flags < 64; ++flags) {
    const bool shared = flags & 1;
    const bool context = flags & 2;
    const bool decode = flags & 4;
    const bool encode = flags & 8;
    const bool video = flags & 16;
    const bool stream = flags & 32;
    // Only the explicit CPU-frame decoder state is valid; no GPU API follows.
    assert(pen::VpuContextFreeAllowed(shared, context, decode, encode,
                                      video, stream) == (flags == 5));
    assert(pen::VpuContextFreeAllowed(shared,context,decode,encode,video,stream,true)==
        (flags==5 || flags==13));
  }
  static_assert(pen::VpuContextFreeAllowed(true, false, true, false));
  static_assert(!pen::VpuContextFreeAllowed(false, false, true, false));
}
