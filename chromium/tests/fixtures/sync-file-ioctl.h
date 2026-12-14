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
 * Host ownership tests use eventfd only for readiness. This explicit mock
 * supplies the separate sync_file ioctl status; it does not emulate GPU work.
 */
#ifndef PEN_TEST_SYNC_FILE_IOCTL_H
#define PEN_TEST_SYNC_FILE_IOCTL_H
#include <assert.h>
#include <errno.h>
#include <linux/sync_file.h>
#include <string.h>
#include <sys/ioctl.h>

static int test_sync_status = 1, test_sync_error;
static unsigned test_sync_queries;
static int test_sync_file_ioctl(int fd, unsigned long request, struct sync_file_info *info)
{
    assert(fd >= 0 && request == SYNC_IOC_FILE_INFO);
    const struct sync_file_info zero = { 0 };
    assert(!memcmp(info, &zero, sizeof(zero)));
    ++test_sync_queries;
    if (test_sync_error) { errno = test_sync_error; return -1; }
    info->status = test_sync_status;
    info->num_fences = 1;
    return 0;
}
#endif
