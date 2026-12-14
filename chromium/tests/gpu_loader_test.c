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
#define _GNU_SOURCE
#include "../platform/pen-gpu-loader.h"
#include <assert.h>
#include <stdlib.h>
int main(int argc,char **argv)
{
    assert(argc==3);
    struct pen_gpu_module module={0};
    bool loaded=pen_gpu_module_open(&module,argv[1]);
    assert(loaded==(atoi(argv[2])!=0));
    if(loaded)assert(module.api && module.owner && module.library);
    else assert(!module.api && !module.owner && !module.library);
    assert(pen_gpu_module_close(&module));
    return 0;
}
