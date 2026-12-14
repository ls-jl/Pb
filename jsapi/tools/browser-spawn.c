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
#include <fcntl.h>
#include <signal.h>
#include <stdlib.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <unistd.h>

int main(int argc, char **argv)
{
    if (argc != 4 || argv[2][0] != '/') return 125;
    char *end = NULL;
    long parent = strtol(argv[1], &end, 10);
    if (!end || *end || parent <= 1 || getppid() != parent) return 125;
    /* This is a fresh, single-threaded executable, not a forked MiniApp. */
    if (prctl(PR_SET_PDEATHSIG, SIGTERM) || getppid() != parent || setsid() < 0
        || chdir(argv[2])) return 126;
    sigset_t empty;
    sigemptyset(&empty);
    if (sigprocmask(SIG_SETMASK, &empty, NULL)) return 126;
    struct sigaction action = { .sa_handler = SIG_DFL };
    sigemptyset(&action.sa_mask);
    for (int signal = 1; signal < NSIG; ++signal) {
        if (signal != SIGKILL && signal != SIGSTOP) sigaction(signal, &action, NULL);
    }
    /* A failed optional log reader must not terminate the browser session. */
    action.sa_handler = SIG_IGN;
    if (sigaction(SIGPIPE, &action, NULL)) return 126;
    if (getppid() != parent) return 126;
    int closed = 0;
#ifdef SYS_close_range
    closed = syscall(SYS_close_range, 3u, ~0u, 0u) == 0;
#endif
    if (!closed) {
        struct rlimit limit;
        if (getrlimit(RLIMIT_NOFILE, &limit) || limit.rlim_max == RLIM_INFINITY) return 126;
        for (rlim_t fd = 3; fd < limit.rlim_max; ++fd) close((int)fd);
    }
    execl("./browser-supervisor", "browser-supervisor", argv[3], (char *)NULL);
    return 127;
}
