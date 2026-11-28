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
inline constexpr char kSystemHeapSha[]="0c77a264547142c4f6a9f34df7b7976c02a605be7abefd1967b2309549e0cf98";
inline constexpr char kSystemHeapNote[]="757d8e4730a126a0e02a7bb1df071f30774cc9db76f64377241a89b39213ddca";
inline constexpr char kSystemHeapReceiptSha[]="2097acc4e42dadfb183b79db991042c715a6cc9457eafbdfca5d676067dd7176";
inline constexpr bool SystemHeapSessionAllowed(bool marked,bool nativeOwner,bool maliExperiment,
    bool stockOwner,bool diagnostics,unsigned long long timeout,bool conflictingOwner,
    bool developmentG29=false) {
  return !marked || (nativeOwner && stockOwner && !conflictingOwner &&
      ((developmentG29 && !maliExperiment) ||
       (!developmentG29 && maliExperiment && diagnostics && timeout>=15 && timeout<=900)));
}
}  // namespace pen::gpu
#endif
