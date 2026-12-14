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
/*
 * Opaque host-test boundary only; NOT a vendor ABI definition or device SDK.
 * Pixel/sync tests never call RGA. The ARM64 probe requires pinned official
 * headers and validates real copied pixels on hardware separately.
 */
#ifndef PEN_TEST_RGA_ABI_H
#define PEN_TEST_RGA_ABI_H
#include <stdint.h>
typedef uint32_t rga_buffer_handle_t;
typedef struct {uint64_t opaque[12];} rga_buffer_t;
typedef struct {uint32_t width,height,format;} im_handle_param_t;
typedef int IM_STATUS;
#define RK_FORMAT_BGRA_8888 0x300
#define IM_STATUS_SUCCESS 1
rga_buffer_handle_t importbuffer_fd(int,im_handle_param_t *);
rga_buffer_t wrapbuffer_handle_t(rga_buffer_handle_t,int,int,int,int,int);
int releasebuffer_handle(rga_buffer_handle_t);
IM_STATUS imcopy_t(rga_buffer_t,rga_buffer_t,int);
#endif
