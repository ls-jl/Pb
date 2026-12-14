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
/* Host process boundary, deliberately contains no GPU or module operations. */
#define _POSIX_C_SOURCE 200809L
#include <time.h>
#include <string.h>
int main(int argc,char **argv) {
    if(argc!=2)return 2;
    if(!strcmp(argv[1],"/dev/dri/card3"))return 11;
    if(strcmp(argv[1],"/dev/dri/card2"))return 2;
    struct timespec delay={.tv_nsec=80000000};nanosleep(&delay,0);return 0;
}
