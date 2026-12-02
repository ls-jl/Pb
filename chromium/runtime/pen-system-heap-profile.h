// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Reviewed removable allocator for development; not public-release acceptance.
#ifndef PEN_SYSTEM_HEAP_PROFILE_H_
#define PEN_SYSTEM_HEAP_PROFILE_H_
#include "pen-mali-profile.h"
#include <string_view>
namespace pen::gpu {
inline constexpr char kSystemHeapMarker[]="native-experiment-v1\n";
// Module identity is pinned; firmware eligibility is derived independently by
// pen-kernel-admission.h. It is not inherited from a board/boot GPU allowlist.
inline constexpr char kSystemHeapName[]="pen_system_heap";
inline constexpr char kSystemHeapSha[]="50ca842ae3bf6e6512609af47d92c4133e4a17e1af7eae384afe63d6e139c22f";
inline constexpr char kSystemHeapNote[]="28b31ab6e41fc9e4d909f7c84c66e3d99aab7952ef56f40c85acdeaad0fdf2e1";
inline constexpr char kSystemHeapReceiptSha[]="8e83d1ed2a020813c8736b16deabaca910f7529afbb551e34a13cf680f1ef2c3";
inline constexpr bool SystemHeapSessionAllowed(bool marked,bool nativeOwner,bool maliExperiment,
    bool stockOwner,bool diagnostics,unsigned long long timeout,bool conflictingOwner,
    bool developmentG29=false) {
  return !marked || (nativeOwner && stockOwner && !conflictingOwner &&
      ((developmentG29 && !maliExperiment) ||
       (!developmentG29 && maliExperiment && diagnostics && timeout>=15 && timeout<=900)));
}
}  // namespace pen::gpu
#endif
