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

#include <string>
#include <vector>

namespace pen::platform {
struct MediaCapabilities {
  bool enabled, cpu_package, gpu_compositing, direct_decoder, shm_decoder;
  bool cached_shm, experimental_hevc, h264_encoder;
};

struct MediaLaunch {
  enum class Decoder { Disabled, Legacy, DmaBuf, SharedMemory };
  Decoder decoder;
  bool cached_shm, hevc, encoder;

  static MediaLaunch Select(const MediaCapabilities& c) {
    auto decoder = Decoder::Disabled;
    if (c.enabled) {
      if (c.direct_decoder && c.gpu_compositing) decoder = Decoder::DmaBuf;
      else if (c.direct_decoder && c.shm_decoder) decoder = Decoder::SharedMemory;
      else if (!c.direct_decoder && !c.cpu_package) decoder = Decoder::Legacy;
    }
    const bool direct = decoder == Decoder::DmaBuf || decoder == Decoder::SharedMemory;
    // SHM is an explicit decoder-only package capability. It must not confer
    // hardware encoding, or advertise anything before the engine's real probe.
    return {decoder, decoder == Decoder::SharedMemory && c.cached_shm,
            direct && c.experimental_hevc, c.enabled && c.h264_encoder && c.gpu_compositing};
  }

  void AppendMppArguments(const std::string& root, std::vector<std::string>& args) const {
    if (decoder == Decoder::DmaBuf || decoder == Decoder::SharedMemory)
      args.push_back("--pen-direct-mpp="+root+"/lib/libpen_mpp.so.1");
    if (decoder == Decoder::SharedMemory) args.emplace_back("--pen-mpp-output=shm");
    if (decoder == Decoder::Disabled) args.emplace_back("--disable-accelerated-video-decode");
    if (cached_shm) args.emplace_back("--pen-mpp-cpu-cacheable");
    if (hevc) args.emplace_back("--pen-mpp-hevc");
    if (encoder) {
      args.emplace_back("--pen-mpp-encode");
      args.push_back("--pen-direct-mpp-encoder="+root+"/lib/libpen_mpp_encoder.so.2");
    }
  }
};

// These are verified endpoints, not document grants. Chromium independently
// asks for permission before opening either endpoint for a web page.
inline void AppendCaptureArguments(bool system, const std::string& mic,
                                   const std::string& camera, std::vector<std::string>& args) {
  if (system && (!mic.empty() || !camera.empty())) args.emplace_back("--pen-capture-source=system");
  if (!camera.empty()) args.push_back("--pen-camera-current-format="+camera);
  if (!mic.empty()) {
    args.emplace_back("--pen-capture-audio");
    args.push_back("--alsa-input-device="+mic);
  }
}
}  // namespace pen::platform
