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
#ifndef PEN_BROWSER_PEN_CAMERA_ORIENTATION_H_
#define PEN_BROWSER_PEN_CAMERA_ORIENTATION_H_

#include <optional>
#include <string_view>

namespace pen {
struct CameraOrientationProfile {
  std::optional<int> width, height, direction, touch_direction, touch_x, touch_y;
  std::string_view touch;
};

// A reported-hardware compatibility rule, not an optically measured calibration.
// Use original framework geometry, never the current browser rotation/viewport.
inline const char* CameraStreamMirrorProfile(const CameraOrientationProfile& p) {
  if (p.direction != 270 || p.touch_direction != 270 || p.touch_y != 0) return nullptr;
  if (p.width == 960 && p.height == 266 && p.touch_x == 113 &&
      p.touch == "/dev/input/by-path/hyn_ts") return "orange";
  if (p.width == 936 && p.height == 280 && p.touch_x == 0 &&
      p.touch == "/dev/input/by-path/sitronix_ts_spi") return "y02";
  return nullptr;
}
}  // namespace pen
#endif
