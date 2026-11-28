/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_GPU_UPLOAD_RECLAIM_POLICY_H_
#define PEN_GPU_UPLOAD_RECLAIM_POLICY_H_
#include "pen-diagnostic-profile.h"

namespace pen {
inline constexpr char kGpuUploadReclaimMarker[] = "completed-tokens-v1\n";
inline bool GpuUploadReclaimLaunchAllowed(bool trial, bool diagnostics,
    bool capture, bool input, int timeout, std::string_view work,
    bool other_experiment, bool gpu_auto) {
  return !trial || (diagnostics && capture && input && timeout >= 15 &&
      timeout <= 900 && IsIsolatedDiagnosticProfile(work) &&
      !other_experiment && gpu_auto);
}
}  // namespace pen
#endif
