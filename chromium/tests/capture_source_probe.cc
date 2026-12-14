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
// Read-only source discovery. Never opens capture streams or changes routing.
#include "../platform/media/pen-capture-discovery.h"
#include <cstdio>
int main() {
  auto sources=pen::SystemCaptureSources();
  // Paths are built from validated numeric node/card identifiers, not labels.
  std::printf("{\"query_only\":true,\"supported\":%s,\"audio\":\"%s\",\"camera\":\"%s\",\"ambiguous_audio\":%s,\"ambiguous_camera\":%s}\n",
      sources.supported?"true":"false",sources.audio.c_str(),sources.camera.c_str(),
      sources.ambiguous_audio?"true":"false",sources.ambiguous_camera?"true":"false");
  return 0;
}
