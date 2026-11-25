// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_BROWSER_PLATFORM_AUDIO_POLICY_H_
#define PEN_BROWSER_PLATFORM_AUDIO_POLICY_H_
namespace pen {
constexpr bool AudioSingleOutputAllowed(bool native_runtime, bool audio_service,
                                        bool alsa, bool default_pcm,
                                        bool single_requested) {
  return native_runtime && audio_service && alsa && default_pcm && single_requested;
}
}
#endif
