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
