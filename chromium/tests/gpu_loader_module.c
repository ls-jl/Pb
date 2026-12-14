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
#include "../platform/pen-gpu-reader.h"
#include <stdlib.h>
#ifndef PEN_GPU_FIXTURE_ABI
#define PEN_GPU_FIXTURE_ABI PEN_GPU_READER_ABI
#endif
static void *create(void){return malloc(1);}
static bool prepare(void *p){return p!=NULL;}
static int begin(void *p,int fd,const struct pen_alpha_request *r){(void)p;(void)fd;(void)r;return PEN_GPU_READ_ERROR;}
static int complete(void *p,uint64_t seq,bool *covered){(void)p;(void)seq;*covered=false;return PEN_GPU_READ_ERROR;}
static int fd(const void *p){(void)p;return -1;}
static bool destroy(void *p){free(p);return true;}
const struct pen_gpu_reader_api pen_gpu_reader_v1={PEN_GPU_FIXTURE_ABI,sizeof(struct pen_gpu_reader_api),create,prepare,begin,complete,fd,destroy};
