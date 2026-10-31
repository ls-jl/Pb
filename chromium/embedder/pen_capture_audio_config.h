// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_CAPTURE_AUDIO_CONFIG_H_
#define PEN_CAPTURE_AUDIO_CONFIG_H_
#include <string>
#include <string_view>
namespace pen {
inline bool CaptureLaunchAllowed(std::string_view source, bool diagnostic, bool probe,
    bool audio, bool camera, bool controlled) {
  if (source.empty()) return !(probe || audio || camera) || diagnostic;
  return source == "system" && controlled && !probe && (audio || camera);
}
inline bool CaptureCameraDevice(std::string_view value) {
  if (value.substr(0, 10) != "/dev/video") return false;
  auto index = value.substr(10);
  if (index.empty() || index.size() > 3 || (index.size() > 1 && index.front() == '0')) return false;
  unsigned number = 0;
  for (char byte : index) {
    if (byte < '0' || byte > '9') return false;
    number = number * 10 + static_cast<unsigned>(byte - '0');
  }
  return number <= 255;
}
inline bool CaptureAudioDevice(std::string_view value) {
  if (value.substr(0, 7) != "plughw:") return false;
  auto separator = value.find(',', 7);
  if (separator == std::string_view::npos) return false;
  auto card = value.substr(7, separator - 7), device = value.substr(separator + 1);
  auto valid = [](std::string_view part) {
    if (part.empty() || part.size() > 2 || part.front() < '0' || part.front() > '9') return false;
    unsigned index = part.front() - '0';
    if (part.size() == 2) {
      if (!index || part.back() < '0' || part.back() > '9') return false;
      index = index * 10 + part.back() - '0';
    }
    return index < 16;
  };
  return valid(card) && valid(device);
}
}  // namespace pen
#endif
