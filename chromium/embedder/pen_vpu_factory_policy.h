// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_BROWSER_VPU_FACTORY_POLICY_H_
#define PEN_BROWSER_VPU_FACTORY_POLICY_H_

namespace pen {
// Context-free factories expose CPU frames and explicitly opted-in VPU encode,
// never GPU APIs. Legacy callers retain decoder-only admission.
constexpr bool VpuContextFreeAllowed(bool shared_memory, bool has_context,
                                     bool decode, bool encode,
                                     bool video_gpu_buffers = false,
                                     bool stream_gpu_buffers = false,
                                     bool native_encode = false) {
  return shared_memory && !has_context && decode && (!encode || native_encode) &&
      !video_gpu_buffers && !stream_gpu_buffers;
}
}
#endif
