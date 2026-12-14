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
#pragma once
#include <string_view>
namespace pen::gpu {
inline constexpr char kSystemHeap419Marker[]="legacy419-owner-v1\n";
inline constexpr char kSystemHeap419Name[]="pen_system_heap419";
inline constexpr char kSystemHeap419Sha[]="fecbbd2e1a27234ff66277119c98e3cee3076f1f87219c5727f201e500da3b89";
inline constexpr char kSystemHeap419Note[]="0e64b8739ada04a4eabed38b70c740b8810070cc543c8b6a318166187fd5dcc3";
inline constexpr char kSystemHeap419ReceiptSha[]="0d88959199f50693a9fc90cd0ee0316c1daff25f2252d19b8343ca4de00855c8";
inline constexpr char kSystemHeap419AuditSha[]="5f60cdb978a88bab64c9d14e112eaa5d6594bb52949fc58bd72946db9adf2e7c";
enum class SystemHeapKind { Unsupported, V510, V419 };
inline constexpr SystemHeapKind SelectSystemHeap(std::string_view release,
    std::string_view machine,long pageSize,bool legacy419) {
  if(machine!="aarch64" || pageSize!=4096)return SystemHeapKind::Unsupported;
  if(release=="5.10.160")return SystemHeapKind::V510;
  if(release=="4.19.161" && legacy419)return SystemHeapKind::V419;
  return SystemHeapKind::Unsupported;
}
}  // namespace pen::gpu
