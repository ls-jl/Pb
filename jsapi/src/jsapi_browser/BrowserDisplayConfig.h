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

namespace browser {
namespace display {

bool parseJsonIntField(const std::string& text, const std::string& key, int& value);
std::string parseJsonStringField(const std::string& text, const std::string& key);
int normalizeRotationValue(int value, int fallback);
struct DrmOutput {
    std::string device, connector, mode, error;
};
DrmOutput currentDrmOutput(const std::string& drmRoot = "/sys/class/drm",
    const std::string& debugRoot = "/sys/kernel/debug/dri");
std::string currentDrmModeSpec();
// -1 means unavailable or ambiguous; only a single readable backlight is used.
int currentDisplayPower(const std::string& backlightRoot = "/sys/class/backlight", bool* available = nullptr);

} // namespace display
} // namespace browser
