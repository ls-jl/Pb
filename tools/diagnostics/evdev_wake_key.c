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
 * Explicit diagnostic only: one verified short display-power transition.
 * Default is wake-only; --sleep must be explicitly requested.
 * Never writes backlight sysfs, grabs input, changes settings or holds a key.
 */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

static volatile sig_atomic_t interrupted;
static void stop(int signal_number) { interrupted = signal_number; }

static int display_power(const char *path)
{
    char text[32], *end;
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return -1;
    ssize_t size = read(fd, text, sizeof(text) - 1);
    close(fd);
    if (size <= 0 || size == (ssize_t)sizeof(text) - 1) return -1;
    text[size] = 0;
    errno = 0;
    long value = strtol(text, &end, 10);
    if (errno || end == text) return -1;
    while (*end == ' ' || *end == '\n' || *end == '\r' || *end == '\t') ++end;
    return !*end && (value == 0 || value == 4) ? (int)value : -1;
}

static int verified_power_key(int fd)
{
    struct stat info;
    char name[128] = {0};
    const unsigned bits = sizeof(unsigned long) * 8;
    unsigned long keys[KEY_CNT / (sizeof(unsigned long) * 8) + 1] = {0};
    unsigned long held[KEY_CNT / (sizeof(unsigned long) * 8) + 1] = {0};
    if (fstat(fd, &info) || !S_ISCHR(info.st_mode) ||
        ioctl(fd, EVIOCGNAME(sizeof(name)), name) <= 0) return 0;
    name[sizeof(name) - 1] = 0;
    return !strcmp(name, "rk805 pwrkey") &&
        ioctl(fd, EVIOCGBIT(EV_KEY, sizeof(keys)), keys) >= 0 &&
        (keys[KEY_POWER / bits] & (1UL << (KEY_POWER % bits))) &&
        ioctl(fd, EVIOCGKEY(sizeof(held)), held) >= 0 &&
        !(held[KEY_POWER / bits] & (1UL << (KEY_POWER % bits)));
}

static int send_key(int fd, int value)
{
    struct input_event events[2] = {
        {.type = EV_KEY, .code = KEY_POWER, .value = value},
        {.type = EV_SYN, .code = SYN_REPORT}
    };
    ssize_t size;
    do { size = write(fd, events, sizeof(events)); } while (size < 0 && errno == EINTR);
    return size == (ssize_t)sizeof(events);
}

static int transition(int fd, const char *power, int target)
{
    if (target != 0 && target != 4) return 1;
    if (!verified_power_key(fd)) return 1;
    int before = display_power(power);
    if (before == target) {
        puts(target == 0 ? "{\"already_awake\":true,\"key_events\":0}" :
            "{\"already_asleep\":true,\"key_events\":0}");
        return 0;
    }
    if (before != (target == 0 ? 4 : 0) || interrupted) return 1;
    int pressed = send_key(fd, 1);
    if (pressed) {
        struct timespec delay = {.tv_nsec = 60000000};
        while (!interrupted && nanosleep(&delay, &delay) && errno == EINTR) {}
    }
    // Also attempt release after a short/error write; never leave our key down.
    int released = send_key(fd, 0);
    if (!pressed || !released || interrupted) return 1;
    for (unsigned i = 0; i < 100 && !interrupted; ++i) {
        if (display_power(power) == target) {
            puts(target == 0 ? "{\"already_awake\":false,\"key_events\":2,\"released\":true,\"awake\":true}" :
                "{\"already_asleep\":false,\"key_events\":2,\"released\":true,\"asleep\":true}");
            return 0;
        }
        struct timespec delay = {.tv_nsec = 20000000};
        nanosleep(&delay, NULL);
    }
    return 1;
}

static int wake(int fd, const char *power) { return transition(fd, power, 0); }

int main(int argc, char **argv)
{
    if ((argc != 3 && (argc != 4 || strcmp(argv[3], "--sleep"))) ||
        strncmp(argv[1], "/dev/input/by-path/", 19) ||
        strncmp(argv[2], "/sys/class/backlight/", 21)) {
        fprintf(stderr, "usage: %s VERIFIED_POWER_KEY BACKLIGHT_BL_POWER [--sleep]\n", argv[0]);
        return 2;
    }
    struct sigaction action = {0};
    action.sa_handler = stop;
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGINT, &action, NULL) || sigaction(SIGTERM, &action, NULL)) return 1;
    int fd = open(argv[1], O_WRONLY | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) return 1;
    int result = argc == 4 ? transition(fd, argv[2], 4) : wake(fd, argv[2]);
    close(fd);
    if (result) fprintf(stderr, "Display transition failed or refused; no forced display/settings change\n");
    return result;
}
