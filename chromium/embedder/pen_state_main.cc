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
#include "pen_exit.h"
#include <cstdio>
#include <span>
int main(int argc,char** argv) {
  if(argc!=4) return 2;
  // The C entry-point ABI supplies exactly argc pointers. Keep that one
  // trusted boundary explicit; subsequent indexing is checked through span.
#if defined(__clang__)
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wunsafe-buffer-usage"
#endif
  auto arguments=std::span<char*>(argv,static_cast<size_t>(argc));
#if defined(__clang__)
#pragma clang diagnostic pop
#endif
  return pen::WriteSessionFile(arguments[1],arguments[2],arguments[3])?0:1;
}
