// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "../platform/audio/pen_audio_policy.h"
#include <cassert>
int main() {
  for (unsigned flags=0;flags<32;++flags)
    assert(pen::AudioSingleOutputAllowed(flags&1,flags&2,flags&4,flags&8,flags&16)==(flags==31));
}
