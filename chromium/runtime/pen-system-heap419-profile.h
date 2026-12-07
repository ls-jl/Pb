// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#pragma once
#include <string_view>
namespace pen::gpu {
inline constexpr char kSystemHeap419Marker[]="legacy419-owner-v1\n";
inline constexpr char kSystemHeap419Name[]="pen_system_heap419";
inline constexpr char kSystemHeap419Sha[]="3cc3318654141f5e12dffcc92f21c814fe392b2240edf26db7051a6ce7ec3c72";
inline constexpr char kSystemHeap419Note[]="b713c386eda6d9b8d1577893f3c41b57c7ea8b8c86bcb1fa2bd8cc983259dfed";
inline constexpr char kSystemHeap419ReceiptSha[]="568ca73d08a282a4bd0c50712bd84cc6d7bb6e5d46e4ffd3b77c8f1a2c029be6";
enum class SystemHeapKind { Unsupported, V510, V419 };
inline constexpr SystemHeapKind SelectSystemHeap(std::string_view release,
    std::string_view machine,long pageSize,bool legacy419) {
  if(machine!="aarch64" || pageSize!=4096)return SystemHeapKind::Unsupported;
  if(release=="5.10.160")return SystemHeapKind::V510;
  if(release=="4.19.161" && legacy419)return SystemHeapKind::V419;
  return SystemHeapKind::Unsupported;
}
}  // namespace pen::gpu
