// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
