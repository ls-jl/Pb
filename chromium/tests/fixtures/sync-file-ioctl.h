/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
