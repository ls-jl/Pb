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
#ifndef PEN_CAPTURE_DISCOVERY_H_
#define PEN_CAPTURE_DISCOVERY_H_
#include "../../embedder/pen_capture_audio_config.h"
#include "../../shared/pen-capture-route.h"
#include <algorithm>
#include <cstdint>
#include <linux/media.h>
#include <linux/videodev2.h>
#include <map>
#include <set>
#include <sys/sysmacros.h>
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
template<class Ioctl> bool CaptureCurrentISP(int fd, Ioctl call, bool topology_verified = false) {
  auto query = [&](unsigned long request, void* data) {
    for (unsigned attempt = 0; attempt < 4; ++attempt) {
      if (call(fd, request, data) >= 0) return true;
      if (errno != EINTR) return false;
    }
    return false;
  };
  v4l2_capability cap{};
  if (!query(VIDIOC_QUERYCAP, &cap)) return false;
  if (!topology_verified && (!CaptureIdentity(cap.driver, "rkisp_v8") ||
      !CaptureIdentity(cap.card, "rkisp_selfpath") ||
      !CaptureIdentity(cap.bus_info, "platform:rkisp-vir1"))) return false;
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

inline bool ProbeCaptureISP(const std::string& path, bool topology_verified = false, dev_t identity = 0) {
  int fd = open(path.c_str(), O_RDONLY | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW);
  struct stat info{};
  bool valid = fd >= 0 && !fstat(fd, &info) && S_ISCHR(info.st_mode) &&
      (!topology_verified || info.st_rdev == identity) &&
      CaptureCurrentISP(fd, [](int descriptor, unsigned long request, void* data) {
        return ioctl(descriptor, request, data);
      }, topology_verified);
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

inline std::set<dev_t> MediaCaptureEndpoints(const std::vector<media_v2_entity>& entities,
    const std::vector<media_v2_interface>& interfaces, const std::vector<media_v2_pad>& pads,
    const std::vector<media_v2_link>& links) {
  // MEDIA_ENT_F_PROC_VIDEO_ISP uses this v2 wire value; Bullseye headers predate the name.
  constexpr uint32_t kMediaFunctionIsp = MEDIA_ENT_F_BASE + 0x4009;
  std::map<uint32_t, uint32_t> functions, pad_entities, interface_entities;
  std::multimap<uint32_t, uint32_t> upstream;
  for (const auto& e : entities)
    if (!functions.emplace(uint32_t(e.id), uint32_t(e.function)).second) return {};
  for (const auto& pad : pads)
    if (!pad_entities.emplace(uint32_t(pad.id), uint32_t(pad.entity_id)).second) return {};
  for (const auto& link : links) {
    if (!(link.flags & MEDIA_LNK_FL_ENABLED)) continue;
    if ((link.flags & MEDIA_LNK_FL_LINK_TYPE) == MEDIA_LNK_FL_INTERFACE_LINK) {
      if (!interface_entities.emplace(uint32_t(link.source_id), uint32_t(link.sink_id)).second) return {};
    } else if ((link.flags & MEDIA_LNK_FL_LINK_TYPE) == MEDIA_LNK_FL_DATA_LINK) {
      auto src = pad_entities.find(uint32_t(link.source_id));
      auto sink = pad_entities.find(uint32_t(link.sink_id));
      if (src == pad_entities.end() || sink == pad_entities.end()) return {};
      upstream.emplace(sink->second, src->second);
    }
  }
  std::set<dev_t> endpoints;
  for (const auto& i : interfaces) {
    if (i.intf_type != MEDIA_INTF_T_V4L_VIDEO || !i.devnode.major) continue;
    const auto start = interface_entities.find(uint32_t(i.id));
    if (start == interface_entities.end()) continue;
    std::set<std::pair<uint32_t, bool>> visited;
    std::vector<std::pair<uint32_t, bool>> walk{{start->second, false}};
    std::set<uint32_t> sensors;
    bool through_isp = false;
    for (size_t pos = 0; pos < walk.size(); ++pos) {
      const auto [id, saw_isp] = walk[pos];
      if (!visited.emplace(id, saw_isp).second) continue;
      const auto function = functions.find(id);
      if (function == functions.end()) return {};
      const bool isp = saw_isp || function->second == kMediaFunctionIsp;
      if (function->second == MEDIA_ENT_F_CAM_SENSOR) {
        sensors.insert(id);
        through_isp |= isp;
      }
      const auto [first, last] = upstream.equal_range(id);
      for (auto it = first; it != last; ++it) walk.emplace_back(it->second, isp);
    }
    if (through_isp && sensors.size() == 1)
      endpoints.insert(makedev(i.devnode.major, i.devnode.minor));
  }
  return endpoints;
}
inline std::set<dev_t> SystemMediaCaptureEndpoints() {
  DIR* nodes = opendir("/dev");
  if (!nodes) return {};
  std::set<dev_t> endpoints;
  bool complete = false;
  for (unsigned entries = 0, media = 0; entries < 4096; ++entries) {
    errno = 0;
    auto* entry = readdir(nodes);
    if (!entry) { complete = !errno; break; }
    const std::string_view name(entry->d_name);
    unsigned index;
    if (name.substr(0, 5) != "media" || !CaptureRouteNumber(name.substr(5), index)) continue;
    if (++media > 32) break;
    const int fd = openat(dirfd(nodes), entry->d_name, O_RDONLY | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) break;
    media_v2_topology topology{};
    struct stat st{};
    const bool readable = !fstat(fd, &st) && S_ISCHR(st.st_mode) &&
        !ioctl(fd, MEDIA_IOC_G_TOPOLOGY, &topology) && topology.num_entities <= 256 &&
        topology.num_interfaces <= 256 && topology.num_pads <= 1024 && topology.num_links <= 2048;
    if (!readable) { close(fd); break; }
    std::vector<media_v2_entity> entities(topology.num_entities);
    std::vector<media_v2_interface> interfaces(topology.num_interfaces);
    std::vector<media_v2_pad> pads(topology.num_pads);
    std::vector<media_v2_link> links(topology.num_links);
    const auto version = topology.topology_version;
    topology.ptr_entities = reinterpret_cast<uintptr_t>(entities.data());
    topology.ptr_interfaces = reinterpret_cast<uintptr_t>(interfaces.data());
    topology.ptr_pads = reinterpret_cast<uintptr_t>(pads.data());
    topology.ptr_links = reinterpret_cast<uintptr_t>(links.data());
    const bool stable = !ioctl(fd, MEDIA_IOC_G_TOPOLOGY, &topology) &&
        topology.topology_version == version && topology.num_entities == entities.size() &&
        topology.num_interfaces == interfaces.size() && topology.num_pads == pads.size() &&
        topology.num_links == links.size();
    close(fd);
    if (!stable) break;
    const auto connected = MediaCaptureEndpoints(entities, interfaces, pads, links);
    endpoints.insert(connected.begin(), connected.end());
  }
  closedir(nodes);
  return complete ? endpoints : std::set<dev_t>{};
}

inline CaptureSources SystemCaptureSources() {
  const auto compatible = CaptureRouteRead("/proc/device-tree/compatible");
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
  const auto pcm = CaptureRouteRead("/proc/asound/pcm");
  auto result = DiscoverCaptureSources(compatible, pcm, names,
      [](const std::string& path) { return ProbeCaptureISP(path); });
  if (!result.ambiguous_camera && result.camera.empty() && names.size() <= 64) {
    const auto endpoints = SystemMediaCaptureEndpoints();
    std::map<dev_t, std::string> candidates;
    for (const auto& name : names) {
      const std::string path = "/dev/" + name;
      struct stat info{};
      if (CaptureCameraDevice(path) && !lstat(path.c_str(), &info) && S_ISCHR(info.st_mode) &&
          endpoints.count(info.st_rdev) && ProbeCaptureISP(path, true, info.st_rdev))
        candidates.emplace(info.st_rdev, path);
    }
    result.ambiguous_camera = candidates.size() > 1;
    if (candidates.size() == 1) result.camera = candidates.begin()->second;
  }
  std::vector<std::string> physical;
  for (unsigned card = 0; card < 16; ++card) {
    for (unsigned device = 0; device < 16; ++device) {
      if (CaptureRoutePhysicalPDM(pcm, card, device))
        physical.push_back("plughw:" + std::to_string(card) + "," + std::to_string(device));
    }
  }
  if (!physical.empty()) {
    result.ambiguous_audio = physical.size() > 1 ||
        (!result.audio.empty() && result.audio != physical.front()) || result.ambiguous_audio;
    result.audio = result.ambiguous_audio ? std::string() : physical.front();
  }
  result.supported = result.supported || !result.audio.empty() || result.ambiguous_audio ||
      !result.camera.empty() || result.ambiguous_camera;
  return result;
}
}  // namespace pen
#endif
