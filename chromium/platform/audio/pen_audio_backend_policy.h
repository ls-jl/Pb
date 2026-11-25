// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_BROWSER_PLATFORM_AUDIO_BACKEND_POLICY_H_
#define PEN_BROWSER_PLATFORM_AUDIO_BACKEND_POLICY_H_

namespace pen {

// Callers must gate this policy to production Linux builds with ALSA support.
constexpr bool UsePenAlsaProfile(bool pen_runtime,
                                 bool utility_audio,
                                 bool default_alsa_device) {
  return pen_runtime && utility_audio && default_alsa_device;
}

}  // namespace pen

#endif  // PEN_BROWSER_PLATFORM_AUDIO_BACKEND_POLICY_H_
