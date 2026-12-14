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
#include "../shared/pen-calibration-helper.h"
#include <assert.h>
#include <fcntl.h>
#include <float.h>
#include <signal.h>
#include <stdlib.h>
#include <string.h>

static volatile sig_atomic_t interrupted;
static void interrupt_wait(int number) { (void)number; interrupted = 1; }

int main(int argc, char **argv)
{
    if (argc == 8) {
        if (!strcmp(argv[1], "delay")) usleep(100000);
        FILE *out = fopen(getenv("PEN_CAL_TEST_OUTPUT"), "wb");
        assert(out);
        for (int i = 0; i < argc; ++i)
            assert(fwrite(argv[i], 1, strlen(argv[i]) + 1, out) == strlen(argv[i]) + 1);
        assert(!fclose(out));
        if (!strcmp(argv[1], "signal")) raise(SIGTERM);
        return !strcmp(argv[1], "exit:7") ? 7 : 0;
    }
    assert(argc == 4);
    const char *helper = argv[1], *output = argv[2], *marker = argv[3];
    assert(!setenv("PEN_CAL_TEST_OUTPUT", output, 1));
    const float matrix[6] = {1, 0.5f, -1.25f, 0.125f, 0, 1};
    char device[4096];
    assert(snprintf(device, sizeof(device), "/dev/a'; touch %s; echo '", marker) > 0);
    int status = pen_calibration_helper_exec(helper, device, matrix);
    assert(WIFEXITED(status) && WEXITSTATUS(status) == 0);
    assert(access(marker, F_OK) != 0);
    FILE *in = fopen(output, "rb");
    assert(in);
    char bytes[8192];
    size_t length = fread(bytes, 1, sizeof(bytes), in);
    assert(!ferror(in) && !fclose(in));
    const char *expected[8] = {helper, device, "1.000000", "0.500000", "-1.250000", "0.125000", "0.000000", "1.000000"};
    size_t offset = 0;
    for (unsigned i = 0; i < 8; ++i) {
        assert(offset + strlen(expected[i]) + 1 <= length);
        assert(!strcmp(bytes + offset, expected[i]));
        offset += strlen(expected[i]) + 1;
    }
    assert(offset == length);
    status = pen_calibration_helper_exec(helper, "exit:7", matrix);
    assert(WIFEXITED(status) && WEXITSTATUS(status) == 7);
    status = pen_calibration_helper_exec(helper, "signal", matrix);
    assert(WIFSIGNALED(status) && WTERMSIG(status) == SIGTERM);
    struct sigaction action = {.sa_handler = interrupt_wait};
    sigemptyset(&action.sa_mask);
    assert(!sigaction(SIGALRM, &action, NULL));
    ualarm(10000, 0);
    status = pen_calibration_helper_exec(helper, "delay", matrix);
    assert(interrupted && WIFEXITED(status) && WEXITSTATUS(status) == 0);
    assert(pen_calibration_helper_exec(NULL, device, matrix) == -1 && errno == EINVAL);
    assert(pen_calibration_helper_exec("", device, matrix) == -1 && errno == EINVAL);
    assert(pen_calibration_helper_exec(helper, NULL, matrix) == -1 && errno == EINVAL);
    assert(pen_calibration_helper_exec(helper, device, NULL) == -1 && errno == EINVAL);
    assert(pen_calibration_helper_exec("/nonexistent/pen-calibration-helper", device, matrix) == -1 && errno == ENOENT);
    const float huge[6] = {FLT_MAX, -FLT_MAX, FLT_MAX, -FLT_MAX, FLT_MAX, -FLT_MAX};
    status = pen_calibration_helper_exec(helper, "huge", huge);
    assert(WIFEXITED(status) && WEXITSTATUS(status) == 0);
    puts("Calibration argv/status/signal/EINTR/no-shell cases passed");
    return 0;
}
