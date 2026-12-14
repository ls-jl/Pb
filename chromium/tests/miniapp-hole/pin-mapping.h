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
#include <dlfcn.h>

// Promote this mapping to NODELETE, then give the loader its reference back.
// The SDK can close its own handle without leaving a callback pointing at
// unmapped code, and need not run an endless check-unload polling loop.
static inline bool pin_mapping(void* symbol)
{
    Dl_info info = {};
    if (!symbol || !dladdr(symbol, &info) || !info.dli_fname) return false;
    void* handle = dlopen(info.dli_fname, RTLD_NOW | RTLD_NOLOAD | RTLD_NODELETE);
    if (!handle) return false;
    return dlclose(handle) == 0;
}
