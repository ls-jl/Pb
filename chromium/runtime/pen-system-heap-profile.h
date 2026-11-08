// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Reviewed removable allocator for development; not public-release acceptance.
#ifndef PEN_SYSTEM_HEAP_PROFILE_H_
#define PEN_SYSTEM_HEAP_PROFILE_H_
#include "pen-mali-profile.h"
#include <string_view>
namespace pen::gpu {
inline constexpr char kSystemHeapMarker[]="native-experiment-v1\n";
struct SystemHeapTarget { const char* compatible; const char* boot; bool owned; };
// All stock-owner targets need an explicit allocator policy. A false entry
// requires a firmware heap; it never authorizes loading this module.
inline constexpr SystemHeapTarget kSystemHeapTargets[] = {
  {"rockchip,rk3562-orange-v10","7a18773f0b319a9d67a5768ec04607b5d52976c27f6ad3b102a6fde8989c63c9",true},
  {"rockchip,rk3562-y02-v10","a168ae4d4ae635b45f35bf86bba747d8056c24bc1d964620daa10a19fcae3cf0",true},
};
inline constexpr bool SystemHeapTargetAllowed(std::string_view compatible,std::string_view boot) {
  for(const auto& target:kSystemHeapTargets)
    if(compatible==target.compatible && boot==target.boot)return target.owned;
  return false;
}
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
