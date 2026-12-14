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

#include "BrowserProcessIdentity.h"
#include <map>
#include <string>

namespace browser {
namespace process {

// The helper is exec'd by posix_spawn; no C++ or allocator work runs in a
// forked copy of the multithreaded MiniApp process.
bool spawnSupervisor(const std::string& runtime, const std::string& workdir,
    const std::string& log, const std::string& url,
    const std::map<std::string, std::string>& environment,
    Identity& identity, std::string& error);
// Archive bounded owned log tails and the receipt as one atomic private JSON
// bundle before any truncation/consumption. No raw bytes leave local storage.
bool preservePreviousRun(const std::string& workdir, bool consumeReceipt,
    std::string& receipt, std::string& error);
bool requestSupervisorStop(const Identity& identity);
bool requestSessionStop(const Identity& identity, const std::string& session);
bool newSessionId(std::string& id);
bool writeSessionValue(const std::string& workdir, const std::string& name,
    const std::string& value);
std::string readSessionValue(const std::string& workdir, const std::string& name);
bool keyboardResponseSessionMatches(const std::string& workdir, const std::string& session);
bool setSessionVisibility(const std::string& workdir, const std::string& session, bool visible);

} // namespace process
} // namespace browser
