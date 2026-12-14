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
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

static int test_open(const char *, int, ...);
static int test_close(int);
static ssize_t test_read(int, void *, size_t);
static ssize_t test_write(int, const void *, size_t);
static int test_stat(int, struct stat *);
static int test_ioctl(int, unsigned long, ...);
static int test_sleep(const struct timespec *, struct timespec *);
#define open test_open
#define close test_close
#define read test_read
#define write test_write
#define fstat test_stat
#define ioctl test_ioctl
#define nanosleep test_sleep
#define main diagnostic_main
#include "../../tools/diagnostics/evdev_wake_key.c"
#undef main
#undef open
#undef close
#undef read
#undef write
#undef fstat
#undef ioctl
#undef nanosleep

static const char *power, *name;
static int character, supported, held, writes, sleeps, open_calls;
static int short_write, wake_on_release, stop_while_held, awake;
static int sleep_on_release;
static int values[4];
static void reset(void)
{
    power = "4\n"; name = "rk805 pwrkey";
    character = supported = wake_on_release = 1;
    held = writes = sleeps = open_calls = short_write = stop_while_held = awake = sleep_on_release = 0;
    interrupted = 0;
}
static int test_open(const char *path, int flags, ...)
{
    assert(!strcmp(path, "/sys/class/backlight/test/bl_power"));
    assert(flags == (O_RDONLY | O_CLOEXEC));
    ++open_calls; return 4;
}
static int test_close(int fd) { assert(fd == 4); return 0; }
static ssize_t test_read(int fd, void *data, size_t size)
{
    assert(fd == 4);
    const char *text = awake ? "0\n" : power;
    size_t count = strlen(text); if (count > size) count = size;
    memcpy(data, text, count); return (ssize_t)count;
}
static int test_stat(int fd, struct stat *info)
{
    assert(fd == 3); memset(info, 0, sizeof(*info));
    info->st_mode = character ? S_IFCHR : S_IFREG; return 0;
}
static int test_ioctl(int fd, unsigned long request, ...)
{
    assert(fd == 3); va_list args; va_start(args, request); void *out = va_arg(args, void *); va_end(args);
    if (request == EVIOCGNAME(128)) { snprintf(out, 128, "%s", name); return (int)strlen(name) + 1; }
    unsigned bits = sizeof(unsigned long) * 8;
    size_t bytes = (KEY_CNT / bits + 1) * sizeof(unsigned long);
    assert(request == EVIOCGBIT(EV_KEY, bytes) || request == EVIOCGKEY(bytes));
    int value = request == EVIOCGBIT(EV_KEY, bytes) ? supported : held;
    if (value) ((unsigned long *)out)[KEY_POWER / bits] |= 1UL << (KEY_POWER % bits);
    return 0;
}
static ssize_t test_write(int fd, const void *data, size_t size)
{
    assert(fd == 3 && size == 2 * sizeof(struct input_event) && writes < 4);
    const struct input_event *events = data;
    assert(events[0].type == EV_KEY && events[0].code == KEY_POWER);
    assert(events[1].type == EV_SYN && events[1].code == SYN_REPORT);
    values[writes++] = events[0].value;
    if (writes == short_write) return (ssize_t)sizeof(struct input_event);
    if (!events[0].value && wake_on_release) {
        if (sleep_on_release) power = "4\n";
        else awake = 1;
    }
    return (ssize_t)size;
}
static int test_sleep(const struct timespec *delay, struct timespec *remaining)
{
    assert(delay->tv_nsec == 60000000 || delay->tv_nsec == 20000000); ++sleeps;
    if (stop_while_held && writes == 1) {
        stop(SIGTERM); if (remaining) *remaining = *delay; errno = EINTR; return -1;
    }
    return 0;
}
int main(void)
{
    const char *path = "/sys/class/backlight/test/bl_power";
    reset(); assert(!wake(3, path) && writes == 2 && values[0] == 1 && values[1] == 0);
    reset(); power = "0\n"; assert(!wake(3, path) && !writes);
    const char *invalid[] = {"", "3\n", "4garbage", "99999999999999999999999999999999"};
    for (unsigned i = 0; i < sizeof(invalid) / sizeof(*invalid); ++i) {
        reset(); power = invalid[i]; assert(wake(3, path) && !writes);
    }
    reset(); character = 0; assert(wake(3, path) && !writes && !open_calls);
    reset(); name = "adc-keys"; assert(wake(3, path) && !writes && !open_calls);
    reset(); supported = 0; assert(wake(3, path) && !writes && !open_calls);
    reset(); held = 1; assert(wake(3, path) && !writes && !open_calls);
    for (int index = 1; index <= 2; ++index) {
        reset(); short_write = index; assert(wake(3, path) && writes == 2 && values[1] == 0);
    }
    reset(); stop_while_held = 1; assert(wake(3, path) && writes == 2 && values[1] == 0);
    reset(); wake_on_release = 0; assert(wake(3, path) && writes == 2 && sleeps == 101);
    reset(); power = "0\n"; sleep_on_release = 1;
    assert(!transition(3, path, 4) && writes == 2 && values[0] == 1 && values[1] == 0);
    reset(); assert(!transition(3, path, 4) && !writes);
    reset(); assert(transition(3, path, 2) && !writes && !open_calls);
    reset(); power = "0\n"; sleep_on_release = 1; short_write = 1;
    assert(transition(3, path, 4) && writes == 2 && values[1] == 0);
    reset(); power = "0\n"; sleep_on_release = 1; stop_while_held = 1;
    assert(transition(3, path, 4) && writes == 2 && values[1] == 0);
    reset(); power = "0\n"; sleep_on_release = 1; wake_on_release = 0;
    assert(transition(3, path, 4) && writes == 2 && sleeps == 101);
    puts("Verified wake key: no toggling awake screen, no settings writes, bounded deadline and paired release passed");
    return 0;
}
