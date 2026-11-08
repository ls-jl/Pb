// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Reviewed removable allocator for development; not public-release acceptance.
#ifndef PEN_SYSTEM_HEAP_PROFILE_H_
#define PEN_SYSTEM_HEAP_PROFILE_H_
#include "pen-mali-profile.h"
namespace pen::gpu {
inline constexpr char kSystemHeapMarker[]="native-experiment-v1\n";
inline constexpr char kSystemHeapBoard[]="rockchip,rk3562-y02-v10";
inline constexpr char kSystemHeapBoot[]="a168ae4d4ae635b45f35bf86bba747d8056c24bc1d964620daa10a19fcae3cf0";
inline constexpr char kSystemHeapName[]="pen_system_heap";
inline constexpr char kSystemHeapSha[]="0c77a264547142c4f6a9f34df7b7976c02a605be7abefd1967b2309549e0cf98";
inline constexpr char kSystemHeapNote[]="757d8e4730a126a0e02a7bb1df071f30774cc9db76f64377241a89b39213ddca";
inline constexpr char kSystemHeapReceiptSha[]="1ae93870ca8c916bae4d244f605184f6aa767dfbce357b56a2f15ce403d87067";
inline constexpr bool SystemHeapSessionAllowed(bool marked,bool nativeOwner,bool maliExperiment,
    bool stockOwner,bool diagnostics,unsigned long long timeout,bool conflictingOwner,
    bool developmentG29=false) {
  return !marked || (nativeOwner && stockOwner && !conflictingOwner &&
      ((developmentG29 && !maliExperiment) ||
       (!developmentG29 && maliExperiment && diagnostics && timeout>=15 && timeout<=900)));
}
}  // namespace pen::gpu
#endif
