// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_CAPTURE_DISCOVERY_H_
#define PEN_CAPTURE_DISCOVERY_H_
#include "../embedder/pen_capture_audio_config.h"
#include "../shared/pen-capture-route.h"
#include <algorithm>
#include <cstdint>
#include <linux/videodev2.h>
#include <vector>

namespace pen {
struct CaptureSources {
  bool supported = false;
  bool ambiguous_audio = false, ambiguous_camera = false;
  std::string audio, camera;
};

inline bool CaptureRK3562(std::string_view compatible) {
  if (compatible.empty() || compatible.size() >= 8192 || compatible.back() != '\0') return false;
  bool found = false; unsigned count = 0;
  for (size_t at = 0; at < compatible.size();) {
    size_t end = compatible.find('\0', at);
    if (end == at || end - at > 128 || ++count > 64) return false;
    found |= compatible.substr(at, end - at) == "rockchip,rk3562";
    at = end + 1;
  }
  return found;
}

template<size_t N> bool CaptureIdentity(const unsigned char (&field)[N], const char* expected) {
  size_t size = std::strlen(expected);
  return size < N && field[size] == 0 && !std::memcmp(field, expected, size);
}

// QUERYCAP/G_FMT only: no pixel reads, controls, format negotiation or streaming.
template<class Ioctl> bool CaptureCurrentISP(int fd, Ioctl call) {
  auto query = [&](unsigned long request, void* data) {
    for (unsigned attempt = 0; attempt < 4; ++attempt) {
      if (call(fd, request, data) >= 0) return true;
      if (errno != EINTR) return false;
    }
    return false;
  };
  v4l2_capability cap{};
  if (!query(VIDIOC_QUERYCAP, &cap) || !CaptureIdentity(cap.driver, "rkisp_v8") ||
      !CaptureIdentity(cap.card, "rkisp_selfpath") ||
      !CaptureIdentity(cap.bus_info, "platform:rkisp-vir1")) return false;
  const uint32_t capabilities = cap.capabilities & V4L2_CAP_DEVICE_CAPS ? cap.device_caps : cap.capabilities;
  if ((capabilities & (V4L2_CAP_VIDEO_CAPTURE_MPLANE | V4L2_CAP_STREAMING)) !=
      (V4L2_CAP_VIDEO_CAPTURE_MPLANE | V4L2_CAP_STREAMING)) return false;
  v4l2_format format{}; format.type = V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE;
  if (!query(VIDIOC_G_FMT, &format) || format.type != V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE) return false;
  const auto& image = format.fmt.pix_mp;
  const auto& plane = image.plane_fmt[0];
  // Six 16MiB buffers stay below the backend's independent 128MiB pool bound.
  return image.pixelformat == V4L2_PIX_FMT_NV12 && image.field == V4L2_FIELD_NONE && image.num_planes == 1 &&
      image.width >= 64 && image.width <= 4096 && !(image.width % 2) &&
      image.height >= 64 && image.height <= 4096 && !(image.height % 2) &&
      plane.bytesperline >= image.width && plane.bytesperline <= 65536 &&
      plane.sizeimage >= uint64_t(plane.bytesperline) * image.height * 3 / 2 &&
      plane.sizeimage <= 16 * 1024 * 1024;
}

inline bool ProbeCaptureISP(const std::string& path) {
  int fd = open(path.c_str(), O_RDONLY | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW);
  struct stat info{};
  bool valid = fd >= 0 && !fstat(fd, &info) && S_ISCHR(info.st_mode) &&
      CaptureCurrentISP(fd, [](int descriptor, unsigned long request, void* data) {
        return ioctl(descriptor, request, data);
      });
  if (fd >= 0) close(fd);
  return valid;
}

template<class Probe> CaptureSources DiscoverCaptureSources(std::string_view compatible,
    std::string_view pcm, const std::vector<std::string>& nodes, Probe probe) {
  CaptureSources result;
  if (!(result.supported = CaptureRK3562(compatible))) return result;
  for (unsigned card = 0; card < 16; ++card) {
    for (unsigned device = 0; device < 16; ++device) {
      if (!CaptureRoutePDM(pcm, card, device)) continue;
      if (!result.audio.empty()) result.ambiguous_audio = true;
      result.audio = "plughw:" + std::to_string(card) + "," + std::to_string(device);
    }
  }
  if (result.ambiguous_audio) result.audio.clear();
  // A partial directory traversal cannot prove a unique source.
  if (nodes.size() > 64) return result;
  for (const auto& name : nodes) {
    const std::string path = "/dev/" + name;
    if (!CaptureCameraDevice(path) || !probe(path)) continue;
    if (!result.camera.empty()) result.ambiguous_camera = true;
    result.camera = path;
  }
  if (result.ambiguous_camera) result.camera.clear();
  return result;
}

inline CaptureSources SystemCaptureSources() {
  const auto compatible = CaptureRouteRead("/proc/device-tree/compatible");
  if (!CaptureRK3562(compatible)) return {};
  std::vector<std::string> names;
  DIR* directory = opendir("/sys/class/video4linux");
  if (directory) {
    bool complete = false;
    for (unsigned entries = 0; entries < 256; ++entries) {
      errno = 0;
      auto* entry = readdir(directory);
      if (!entry) { complete = !errno; break; }
      const std::string name(entry->d_name);
      if (CaptureCameraDevice("/dev/" + name)) names.push_back(name);
      if (names.size() > 64) break;
    }
    closedir(directory);
    if (!complete) names.assign(65, "");
  }
  std::sort(names.begin(), names.end());
  return DiscoverCaptureSources(compatible, CaptureRouteRead("/proc/asound/pcm"), names, ProbeCaptureISP);
}
}  // namespace pen
#endif
