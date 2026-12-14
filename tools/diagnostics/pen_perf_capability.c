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
#include <errno.h>
#include <linux/perf_event.h>
#include <stdio.h>
#include <sys/syscall.h>
#include <unistd.h>

#ifndef PEN_PERF_OPEN
#define PEN_PERF_OPEN syscall
#endif
#ifndef PEN_PERF_CLOSE
#define PEN_PERF_CLOSE close
#endif

int main(int argc,char** argv)
{
    (void)argv;
    if(argc!=1)return 2;
    struct perf_event_attr attr={0};
    attr.size=sizeof(attr);
    attr.type=PERF_TYPE_SOFTWARE;
    attr.config=PERF_COUNT_SW_CPU_CLOCK;
    attr.disabled=1;
    attr.exclude_kernel=1;
    attr.exclude_hv=1;
    attr.exclude_guest=1;
    // Self only, disabled, no mmap/ioctl/read/sample or target-process access.
    long fd=PEN_PERF_OPEN(SYS_perf_event_open,&attr,0,-1,-1,PERF_FLAG_FD_CLOEXEC);
    int error=fd<0?errno:0;
    int close_error=fd>=0&&PEN_PERF_CLOSE((int)fd)?errno:0;
    printf("{\"kind\":\"disabled_self_perf_capability\",\"available\":%s,\"errno\":%d,"
        "\"closed\":%s,\"close_errno\":%d,\"enabled\":false,\"sampled\":false}\n",
        fd>=0?"true":"false",error,close_error?"false":"true",close_error);
    return close_error?1:0;
}
