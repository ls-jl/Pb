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
#include <cstring>
#include <sys/stat.h>

inline int firmwareFixtureStat(const char* path, struct stat* out, bool different_alias = false) {
    const bool alias = !std::strcmp(path, "/verified/libfalcon.so");
    if (!alias && std::strcmp(path, "/usr/lib/libfalcon.so")) return -1;
    *out = {};
    out->st_mode = S_IFREG | 0755;
    out->st_dev = 7;
    out->st_ino = alias && different_alias ? 43 : 42;
    return 0;
}
