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
#include "BrowserFrameworkMeb.h"

namespace browser { namespace framework {
// Firmware 91e23dce... shares the verified MEB ABI. These four complete
// functions differ only in 25 ADDs addressing identical read-only strings.
// tools/diagnostics/verify_framework_y02.py checks both pinned ELFs; no vendor
// code or runtime instruction masking is included here.
inline const MebSymbol* y02Symbol(const char* name, uintptr_t original) {
  static const MebSymbol overrides[] = {
    {"_ZN7greenui13WindowManager18dispatchTouchEventENS_11MotionEventE",0x666aa0,0x6654a0,0x300,UINT64_C(0x494859b5e3162288)},
    {"_ZN7greenui15TopSwipeGesture12onTouchEventERNS_11MotionEventE",0x66b2d0,0x669cd0,0x334,UINT64_C(0x7e3481ee89cd0794)},
    {"_ZN7greenui18BottomSwipeGesture12onTouchEventERNS_11MotionEventE",0x6682b0,0x666cb0,0x538,UINT64_C(0x115add8dc49b86ae)},
    {"_ZN7greenui20LeftSwipeBackGesture12onTouchEventERNS_11MotionEventE",0x66ad50,0x669750,0x4f8,UINT64_C(0xc5b00117661bef5c)},
  };
  for (const auto& symbol : overrides)
    if (original == symbol.original && !std::strcmp(name, symbol.name)) return &symbol;
  return mebSymbol(name, original);
}
} }
