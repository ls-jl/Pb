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
inline constexpr char kSystemHeapReceiptSha[]="6472b6138670759c6475bdc5d49712dc7c8b36b51fc2e56565e62fe447cac2ea";
inline constexpr char kSystemHeapAuditSha[]="f552c654ddd93271000a75c3342b5d22e1d6c97363d0fe5ec46657395713bf26";
inline constexpr bool SystemHeapSessionAllowed(bool marked,bool nativeOwner,bool maliExperiment,
    bool stockOwner,bool diagnostics,unsigned long long timeout,bool conflictingOwner,
    bool developmentG29=false) {
  return !marked || (nativeOwner && stockOwner && !conflictingOwner &&
      ((developmentG29 && !maliExperiment) ||
       (!developmentG29 && maliExperiment && diagnostics && timeout>=15 && timeout<=900)));
}
}  // namespace pen::gpu
#endif
