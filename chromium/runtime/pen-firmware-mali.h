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
#ifndef PEN_RUNTIME_FIRMWARE_MALI_H_
#define PEN_RUNTIME_FIRMWARE_MALI_H_

#include <cstddef>
#include <string>
#include <string_view>

namespace pen::gpu {
struct FirmwareLibrary {
  const char* soname;
  const char* file;
  const char* sha256;
};

// Measured Wayland/GBM stacks, not a board allowlist. No firmware binary
// is included in the runtime, and this does not permit loading a module.
inline constexpr FirmwareLibrary kFirmwareMali[] = {
    {"/usr/lib/libmali_hook.so.1", "/usr/lib/libmali_hook.so.1.9.0",
     "c6a06ee7f2232d3bd1e36f74df1f0332b7f0f4c19c90af32a3e1be143ff27a76"},
    {"/usr/lib/libmali.so.1", "/usr/lib/libmali.so.1.9.0",
     "090aef4ea351f88667a839e910c77c8daeb766a0d8d86d440b383a65ff284ca7"},
    {"/usr/lib/libgbm.so.1", "/usr/lib/libgbm.so.1",
     "3a6500953e33741f0d0b80ebf57daac95f546ba909950201bd6a84802786d2c4"},
    {"/usr/lib/libEGL.so.1", "/usr/lib/libEGL.so.1",
     "67a28c4f732e247e865da7406e6dda043f591c16500be85a7d42db43b73a9808"},
    {"/usr/lib/libGLESv2.so.2", "/usr/lib/libGLESv2.so.2",
     "67ff688cc4f941a32d9067400fde9b4e520d66e921b657adefe7d8304a02b474"},
};
inline constexpr char kFirmwareMaliReady[] = "gpu-firmware-mali-g13";
inline constexpr FirmwareLibrary kFirmwareMaliR25[] = {
    {"/usr/lib/libmali.so.1", "/usr/lib/libmali.so.1.9.0",
     "bb63705fb873644dff634685b5495498eddd11461624e0bbdb50850d9a4f40e1"},
    {"/usr/lib/libgbm.so.1", "/usr/lib/libgbm.so.1",
     "070a61fbc9cc30e3938aaa4735fa889c5f73712e2d36562dfe9cb442cc503d4a"},
    {"/usr/lib/libEGL.so.1", "/usr/lib/libEGL.so.1",
     "59e4936428dc37ddfaaa68648adbcef77f49baf9fb92338a9c1a3a58596e9b54"},
    {"/usr/lib/libGLESv2.so.2", "/usr/lib/libGLESv2.so.2",
     "f38ece7ab0446d205b2424e10773d53a9c72ab8e78f94abaa42659206e70be57"},
};
struct FirmwareMaliStack {
  const char* ready;
  const char* launcher;
  const FirmwareLibrary* libraries;
  size_t count;
};
inline constexpr FirmwareMaliStack kFirmwareMaliStacks[] = {
    {kFirmwareMaliReady, "--firmware-mali-g13", kFirmwareMali,
     sizeof(kFirmwareMali) / sizeof(*kFirmwareMali)},
    {"gpu-firmware-mali-r25", "--firmware-mali-r25", kFirmwareMaliR25,
     sizeof(kFirmwareMaliR25) / sizeof(*kFirmwareMaliR25)},
};

inline const FirmwareMaliStack* FirmwareMaliFromReceipt(std::string_view receipt,
                                                       std::string_view identity) {
  if(identity.empty() || receipt.substr(0,identity.size())!=identity)return nullptr;
  for(const auto& stack:kFirmwareMaliStacks)
    if(receipt.substr(identity.size())==stack.ready)return &stack;
  return nullptr;
}

template <class Match>
const FirmwareMaliStack* SelectFirmwareMali(long pageSize,Match match) {
  if(pageSize!=4096)return nullptr;
  for(const auto& stack:kFirmwareMaliStacks) {
    bool compatible=true;
    for(size_t i=0;i<stack.count;++i)if(!match(stack.libraries[i])){compatible=false;break;}
    if(compatible)return &stack;
  }
  return nullptr;
}

inline std::string FirmwareMaliPreload(const std::string& root,
                                      const FirmwareMaliStack& stack=kFirmwareMaliStacks[0]) {
  std::string result = root + "/gpu/mali/lib/libpen-mali-gbm-compat.so";
  for (size_t i=0;i<stack.count;++i)
    result += std::string(":") + stack.libraries[i].soname;
  return result;
}
}  // namespace pen::gpu

#endif
