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
#ifndef PEN_BROWSER_EXIT_H_
#define PEN_BROWSER_EXIT_H_
#include <string>
namespace pen {
void RequestExitCode(int);
int RequestedExitCode();
bool WriteSessionFile(const std::string& workdir, const std::string& name, const std::string& value);
// The browser publishes this only after Wayland reports successful presentation.
// The supervisor alone promotes it to the public, session-only ready marker.
inline std::string PresentationReceipt(const std::string& session, unsigned generation, long browser_pid) {
  return session + "\n" + std::to_string(generation) + "\n" + std::to_string(browser_pid);
}
}  // namespace pen
#endif
