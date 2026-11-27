// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_RUNTIME_FIRMWARE_MALI_H_
#define PEN_RUNTIME_FIRMWARE_MALI_H_

#include <string>
#include <string_view>

namespace pen::gpu {
struct FirmwareLibrary {
  const char* soname;
  const char* file;
  const char* sha256;
};

// A measured Wayland/GBM stack, not a board allowlist. No firmware binary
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

inline bool FirmwareMaliReceipt(std::string_view receipt, std::string_view identity) {
  return !identity.empty() && receipt.substr(0, identity.size()) == identity &&
      receipt.substr(identity.size()) == kFirmwareMaliReady;
}

template <class Match>
bool FirmwareMaliAllowed(bool borrowed, bool heapAbsent, bool developmentG29,
                         long pageSize, Match match) {
  if (!borrowed || !heapAbsent || !developmentG29 || pageSize != 4096)
    return false;
  for (const auto& library : kFirmwareMali)
    if (!match(library))
      return false;
  return true;
}

inline std::string FirmwareMaliPreload(const std::string& root) {
  std::string result = root + "/gpu/mali/lib/libpen-mali-gbm-compat.so";
  for (const auto& library : kFirmwareMali)
    result += std::string(":") + library.soname;
  return result;
}
}  // namespace pen::gpu

#endif
