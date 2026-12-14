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
 * Bounded read-only activity evidence, never a grab, injector or latency probe.
 */
#define _POSIX_C_SOURCE 200809L
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

enum { MAX_DEVICES = 4, MAX_KINDS = 16 };
struct event_kind {
    uint16_t type, code;
    int value_class;
    uint64_t count;
};
struct activity {
    int fd;
    uint64_t records, meaningful, contacts, keys, dropped;
    struct event_kind kinds[MAX_KINDS];
    unsigned kind_count;
    uint64_t kind_overflow;
};
static volatile sig_atomic_t stopped;
static void stop(int signal) { (void)signal; stopped = 1; }

static int64_t monotonic_ns(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now)) return -1;
    return (int64_t)now.tv_sec * 1000000000 + now.tv_nsec;
}

static bool valid_source(const char *name, const char *path)
{
    if (!*name || strlen(name) >= 128 || strncmp(path, "/dev/input/by-path/", 19) ||
        !path[19] || strchr(path + 19, '/') || strlen(path) > 255) return false;
    for (const unsigned char *p = (const unsigned char *)name; *p; ++p)
        if (!(isalnum(*p) || *p == ' ' || *p == '-' || *p == '_' || *p == '.')) return false;
    for (const unsigned char *p = (const unsigned char *)path + 19; *p; ++p)
        if (!(isalnum(*p) || *p == '-' || *p == '_' || *p == '.')) return false;
    return strcmp(path + 19, ".") && strcmp(path + 19, "..");
}

static int open_source(const char *name, const char *path)
{
    if (!valid_source(name, path)) return -1;
    int fd = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) return -1;
    struct stat info;
    char actual[128] = {0};
    int length = ioctl(fd, EVIOCGNAME(sizeof(actual)), actual);
    if (fstat(fd, &info) || !S_ISCHR(info.st_mode) || length <= 0 ||
        length > (int)sizeof(actual) || !memchr(actual, 0, sizeof(actual)) || strcmp(actual, name)) {
        close(fd); return -1;
    }
    return fd;
}

static int account(struct activity *value, const struct input_event *event)
{
    if (++value->records > 1000000) return -1;
    if (event->type == EV_SYN) {
        if (event->code == SYN_DROPPED) { ++value->dropped; return -1; }
        return 0;
    }
    if (event->type == EV_KEY || event->type == EV_ABS) {
        ++value->meaningful;
        /* Record classes, never coordinates, pressure or tracking IDs. Keys
         * retain release/press/repeat; tracking IDs retain only active/inactive. */
        int classification = -1;
        if (event->type == EV_KEY)
            classification = event->value >= 0 && event->value <= 2 ? event->value : 3;
        else if (event->code == ABS_MT_TRACKING_ID)
            classification = event->value >= 0 ? 1 : 0;
        unsigned index;
        for (index = 0; index < value->kind_count; ++index)
            if (value->kinds[index].type == event->type && value->kinds[index].code == event->code &&
                value->kinds[index].value_class == classification) break;
        if (index < MAX_KINDS) {
            if (index == value->kind_count) {
                value->kinds[index] = (struct event_kind){event->type, event->code, classification, 0};
                ++value->kind_count;
            }
            ++value->kinds[index].count;
        } else ++value->kind_overflow;
    }
    if (event->type == EV_KEY && event->value == 1) ++value->keys;
    if (event->type == EV_ABS && event->code == ABS_MT_TRACKING_ID && event->value >= 0) ++value->contacts;
    return 0;
}

static int read_events(struct activity *value)
{
    struct input_event events[32];
    ssize_t size = read(value->fd, events, sizeof(events));
    if (size < 0 && (errno == EAGAIN || errno == EINTR)) return 0;
    if (size <= 0 || size % sizeof(events[0])) return -1;
    for (size_t i = 0; i < (size_t)size / sizeof(events[0]); ++i)
        if (account(value, &events[i])) return -1;
    return 0;
}

int main(int argc, char **argv)
{
    if (argc < 4 || argc > 2 + 2 * MAX_DEVICES || argc % 2) return 2;
    char *end;
    errno = 0;
    long seconds = strtol(argv[1], &end, 10);
    if (errno || !*argv[1] || *end || seconds < 1 || seconds > 600) return 2;
    int count = (argc - 2) / 2;
    for (int i = 0; i < count; ++i)
        if (!valid_source(argv[2 + i * 2], argv[3 + i * 2])) return 2;
    struct activity values[MAX_DEVICES] = {0};
    struct pollfd polls[MAX_DEVICES] = {0};
    for (int i = 0; i < count; ++i) values[i].fd = -1;
    int result = 3;
    for (int i = 0; i < count; ++i) {
        values[i].fd = open_source(argv[2 + i * 2], argv[3 + i * 2]);
        if (values[i].fd < 0) goto done;
        struct stat current;
        if (fstat(values[i].fd, &current)) goto done;
        for (int j = 0; j < i; ++j) {
            struct stat previous;
            if (fstat(values[j].fd, &previous) || current.st_rdev == previous.st_rdev) goto done;
        }
        polls[i] = (struct pollfd){ .fd = values[i].fd, .events = POLLIN };
    }
    struct sigaction action = { .sa_handler = stop };
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGINT, &action, NULL) || sigaction(SIGTERM, &action, NULL)) goto done;
    int64_t began = monotonic_ns();
    if (began < 0) goto done;
    printf("{\"ready\":true,\"devices\":%d,\"monotonic_ns\":%lld,\"read_only\":true,\"accounting_version\":2}\n", count, (long long)began);
    fflush(stdout);
    for (;;) {
        int64_t now = monotonic_ns();
        if (now < began) goto done;
        if (stopped) { result = 4; break; }
        int64_t remaining = (int64_t)seconds * 1000000000 - (now - began);
        if (remaining <= 0) { result = 0; break; }
        int ready = poll(polls, (nfds_t)count, (int)((remaining + 999999) / 1000000));
        if (ready < 0 && errno == EINTR) continue;
        if (ready < 0) goto done;
        for (int i = 0; i < count; ++i) {
            if (polls[i].revents & (POLLERR | POLLHUP | POLLNVAL)) goto done;
            if ((polls[i].revents & POLLIN) && read_events(&values[i])) goto done;
        }
    }
    printf("{\"complete\":%s,\"ended_ns\":%lld,\"sources\":[", result ? "false" : "true", (long long)monotonic_ns());
    for (int i = 0; i < count; ++i) {
        printf("%s{\"name\":\"%s\",\"records\":%llu,\"meaningful\":%llu,\"contacts\":%llu,\"keys\":%llu,\"dropped\":%llu,\"kind_overflow\":%llu,\"kinds\":[",
            i ? "," : "", argv[2 + i * 2], (unsigned long long)values[i].records,
            (unsigned long long)values[i].meaningful, (unsigned long long)values[i].contacts,
            (unsigned long long)values[i].keys, (unsigned long long)values[i].dropped,
            (unsigned long long)values[i].kind_overflow);
        for (unsigned j = 0; j < values[i].kind_count; ++j) {
            const struct event_kind *kind = &values[i].kinds[j];
            printf("%s{\"type\":%u,\"code\":%u,\"value_class\":%d,\"count\":%llu}", j ? "," : "",
                (unsigned)kind->type, (unsigned)kind->code, kind->value_class, (unsigned long long)kind->count);
        }
        printf("]}");
    }
    puts("]}");
done:
    for (int i = 0; i < count; ++i) if (values[i].fd >= 0) close(values[i].fd);
    if (result) fprintf(stderr, "activity observation incomplete status=%d errno=%d\n", result, errno);
    return result;
}
