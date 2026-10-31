// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_BROWSER_MPP_OUTPUT_H_
#define PEN_BROWSER_MPP_OUTPUT_H_

#include "base/command_line.h"
#include "pen_vpu_factory_policy.h"

namespace pen {
inline bool MppEncoderRequested() {
  const auto* command=base::CommandLine::ForCurrentProcess();
  return command->HasSwitch("pen-runtime") && command->HasSwitch("pen-mpp-encode") &&
      !command->HasSwitch("disable-accelerated-video-encode");
}
inline bool MppSharedMemoryOutput() {
  const auto* command = base::CommandLine::ForCurrentProcess();
  return command->HasSwitch("pen-runtime") &&
      command->GetSwitchValueASCII("pen-mpp-output") == "shm" &&
      !command->HasSwitch("disable-accelerated-video-decode");
}
inline bool MppContextFreeDecoderAllowed(bool has_context, bool decode,
                                        bool encode,
                                        bool video_gpu_buffers = false,
                                        bool stream_gpu_buffers = false) {
  return VpuContextFreeAllowed(MppSharedMemoryOutput(), has_context, decode,
                              encode, video_gpu_buffers, stream_gpu_buffers,
                              MppEncoderRequested());
}
}
#endif
