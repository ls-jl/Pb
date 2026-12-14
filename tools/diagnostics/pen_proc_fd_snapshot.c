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
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/stat.h>

#define MAX_FDS 8192
#define MAX_DMA_OBJECTS 512
#define SNAPSHOT_BUDGET_NS UINT64_C(250000000)
#ifndef PROC_FD_READLINKAT
#define PROC_FD_READLINKAT readlinkat
#endif
#ifndef PROC_FD_CLOCK
#define PROC_FD_CLOCK clock_gettime
#endif
#ifndef PROC_FD_FSTATAT
#define PROC_FD_FSTATAT fstatat
#endif

struct dma_identity { unsigned fd; uint64_t device, inode, bytes; };

struct fd_snapshot {
    unsigned count;
    unsigned dma;
    unsigned mpp;
    unsigned retries;
    uint64_t duration_ns;
    struct dma_identity objects[MAX_DMA_OBJECTS];
};

/* This standalone observer is single-threaded. Never expose partial counts
 * as a snapshot; error metadata only explains which bounded check failed. */
static struct { const char *phase; unsigned attempts; bool owner_checked; } last_failure;

static uint64_t monotonic_ns(void)
{
    struct timespec now;
    if (PROC_FD_CLOCK(CLOCK_MONOTONIC, &now))
        return 0;
    return (uint64_t)now.tv_sec * UINT64_C(1000000000) + (uint64_t)now.tv_nsec;
}

static bool decimal(const char *value, uint64_t *number)
{
    if (!value || !*value)
        return false;
    for (const char *p = value; *p; ++p) {
        if (*p < '0' || *p > '9')
            return false;
    }
    errno = 0;
    char *end;
    unsigned long long parsed = strtoull(value, &end, 10);
    if (errno || *end)
        return false;
    *number = (uint64_t)parsed;
    return true;
}

static int identity(int directory, uint64_t birth, const char *executable)
{
    char data[4096];
    int fd = openat(directory, "stat", O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0)
        return -1;
    ssize_t size;
    do { size = read(fd, data, sizeof(data) - 1); } while (size < 0 && errno == EINTR);
    int saved = errno;
    if (close(fd) && size >= 0)
        return -1;
    errno = saved;
    if (size <= 0 || size == (ssize_t)sizeof(data) - 1) {
        if (size >= 0) errno = EPROTO;
        return -1;
    }
    data[size] = 0;
    char *end = strrchr(data, ')');
    if (!end || end[1] != ' ') {
        errno = EPROTO;
        return -1;
    }
    char *state = end + 2, *context = NULL;
    char *token = strtok_r(state, " \t\r\n", &context);
    if (!token || strlen(token) != 1 || strchr("ZTXxt", token[0])) {
        errno = ESTALE;
        return -1;
    }
    for (unsigned field = 4; field <= 22; ++field) {
        token = strtok_r(NULL, " \t\r\n", &context);
        if (!token) { errno = EPROTO; return -1; }
    }
    uint64_t observed;
    if (!decimal(token, &observed) || observed != birth) {
        errno = ESTALE;
        return -1;
    }
    char path[PATH_MAX];
    ssize_t length = PROC_FD_READLINKAT(directory, "exe", path, sizeof(path) - 1);
    if (length < 0)
        return -1;
    if ((size_t)length == sizeof(path) - 1) { errno = EOVERFLOW; return -1; }
    path[length] = 0;
    if (strcmp(path, executable)) { errno = ESTALE; return -1; }
    return 0;
}

static bool dma_target(const char *target)
{
    size_t length = strlen(target), suffix = strlen(" (deleted)");
    if (length >= suffix && !strcmp(target + length - suffix, " (deleted)"))
        length -= suffix;
    return (length == strlen("anon_inode:dmabuf") && !strncmp(target, "anon_inode:dmabuf", length))
        || (length == strlen("anon_inode:[dmabuf]") && !strncmp(target, "anon_inode:[dmabuf]", length))
        || (length == strlen("/dmabuf") && !strncmp(target, "/dmabuf", length))
        || (length >= strlen("/dmabuf:") && !strncmp(target, "/dmabuf:", strlen("/dmabuf:")));
}

static int compare_fd(const void *a, const void *b)
{
    unsigned x = *(const unsigned *)a, y = *(const unsigned *)b;
    return (x > y) - (x < y);
}

static int compare_object(const void *a, const void *b)
{
    const struct dma_identity *x = a, *y = b;
    return (x->fd > y->fd) - (x->fd < y->fd);
}

static int scan_fds(int process, struct fd_snapshot *result, uint64_t deadline, bool details)
{
    int fd = openat(process, "fd", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0)
        return -1;
    DIR *directory = fdopendir(fd);
    if (!directory) { int saved = errno; close(fd); errno = saved; return -1; }
    unsigned numbers[MAX_FDS];
    struct fd_snapshot current = {0};
    int failure = 0;
    for (;;) {
        errno = 0;
        struct dirent *entry = readdir(directory);
        if (!entry) { failure = errno; break; }
        if (!strcmp(entry->d_name, ".") || !strcmp(entry->d_name, ".."))
            continue;
        uint64_t number;
        if (!decimal(entry->d_name, &number) || number > INT_MAX) { failure = EPROTO; break; }
        if (current.count == MAX_FDS) { failure = EOVERFLOW; break; }
        char target[PATH_MAX];
        ssize_t length = PROC_FD_READLINKAT(dirfd(directory), entry->d_name, target, sizeof(target) - 1);
        if (length < 0) { failure = errno; break; }
        if ((size_t)length == sizeof(target) - 1) { failure = EOVERFLOW; break; }
        target[length] = 0;
        numbers[current.count++] = (unsigned)number;
        if (dma_target(target)) {
            if (details) {
                if (current.dma == MAX_DMA_OBJECTS) { failure = EOVERFLOW; break; }
                struct stat before, after;
                if (PROC_FD_FSTATAT(dirfd(directory), entry->d_name, &before, 0)) { failure = errno; break; }
                char again[PATH_MAX];
                ssize_t repeat = PROC_FD_READLINKAT(dirfd(directory), entry->d_name, again, sizeof(again) - 1);
                if (repeat < 0) { failure = errno; break; }
                if ((size_t)repeat == sizeof(again) - 1) { failure = EOVERFLOW; break; }
                again[repeat] = 0;
                if (PROC_FD_FSTATAT(dirfd(directory), entry->d_name, &after, 0)) { failure = errno; break; }
                if (strcmp(target, again) || before.st_dev != after.st_dev || before.st_ino != after.st_ino
                    || before.st_size != after.st_size) { failure = ENOENT; break; }
                if (!after.st_ino || after.st_size <= 0) { failure = EPROTO; break; }
                current.objects[current.dma] = (struct dma_identity){ (unsigned)number,
                    (uint64_t)after.st_dev, (uint64_t)after.st_ino, (uint64_t)after.st_size };
            }
            ++current.dma;
        }
        current.mpp += !strcmp(target, "/dev/mpp_service");
        uint64_t now = monotonic_ns();
        if (!now || now >= deadline) { failure = ETIMEDOUT; break; }
    }
    if (closedir(directory) && !failure)
        failure = errno;
    if (!failure) {
        qsort(numbers, current.count, sizeof(numbers[0]), compare_fd);
        for (unsigned i = 1; i < current.count; ++i) {
            if (numbers[i] == numbers[i - 1]) { failure = ENOENT; break; }
        }
    }
    if (failure) { errno = failure; return -1; }
    if (!current.count) { errno = EPROTO; return -1; }
    if (details) qsort(current.objects, current.dma, sizeof(current.objects[0]), compare_object);
    *result = current;
    return 0;
}

static bool same_snapshot(const struct fd_snapshot *a, const struct fd_snapshot *b)
{
    if (a->count != b->count || a->dma != b->dma || a->mpp != b->mpp) return false;
    for (unsigned i = 0; i < a->dma; ++i) {
        const struct dma_identity *x = &a->objects[i], *y = &b->objects[i];
        if (x->fd != y->fd || x->device != y->device || x->inode != y->inode || x->bytes != y->bytes) return false;
    }
    return true;
}

static int snapshot_process_details(unsigned pid, uint64_t birth, const char *executable, struct fd_snapshot *result, bool details)
{
    last_failure.phase="arguments";last_failure.attempts=0;last_failure.owner_checked=false;
    if (pid <= 1 || pid > INT_MAX || !birth || !executable || executable[0] != '/' || !result) {
        errno = EINVAL;
        return -1;
    }
    uint64_t began = monotonic_ns();
    last_failure.phase="clock";
    if (!began) { errno = EIO; return -1; }
    char path[64];
    snprintf(path, sizeof(path), "/proc/%u", pid);
    int process = open(path, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    last_failure.phase="process_open";
    if (process < 0)
        return -1;
    struct fd_snapshot current = {0};
    int failure = 0;
    for (unsigned attempt = 0; attempt < 3; ++attempt) {
        last_failure.attempts=attempt+1;last_failure.owner_checked=false;last_failure.phase="identity_before";
        if (identity(process, birth, executable)) { failure = errno; break; }
        const char *scan_phase="scan";
        int scanned = scan_fds(process, &current, began + SNAPSHOT_BUDGET_NS, details);
        int scan_error = errno;
        if (!scanned && details) {
            scan_phase="scan_consistency";
            struct fd_snapshot second = {0};
            scanned = scan_fds(process, &second, began + SNAPSHOT_BUDGET_NS, true);
            scan_error = errno;
            if (!scanned && !same_snapshot(&current, &second)) { scanned = -1; scan_error = ENOENT; }
        }
        last_failure.phase="identity_after";
        if (identity(process, birth, executable)) { failure = errno; break; }
        last_failure.owner_checked=true;last_failure.phase=scan_phase;
        if (!scanned) {
            current.retries = attempt;
            current.duration_ns = monotonic_ns() - began;
            if (current.duration_ns >= SNAPSHOT_BUDGET_NS) {failure = ETIMEDOUT;last_failure.phase="budget";}
            break;
        }
        failure = scan_error;
        if (scan_error != ENOENT || attempt == 2)
            break;
        /* Spread the final retry across a video-frame phase instead of making
         * all three scans inside the same short close/open burst. The attempt
         * count, complete-census rule and total250ms budget are unchanged. */
        struct timespec delay = { .tv_sec = 0, .tv_nsec = attempt ? 16000000 : 2000000 };
        last_failure.phase="retry_wait";
        if (nanosleep(&delay, NULL)) { failure = errno; break; }
        failure = 0;
    }
    if (close(process) && !failure) {failure = errno;last_failure.phase="process_close";}
    if (failure) { errno = failure; return -1; }
    *result = current;
    return 0;
}

static int snapshot_process(unsigned pid, uint64_t birth, const char *executable, struct fd_snapshot *result)
{
    return snapshot_process_details(pid, birth, executable, result, false);
}

#ifndef PROC_FD_NO_MAIN
int main(int argc, char **argv)
{
    uint64_t pid, birth;
    bool details = argc == 5 && !strcmp(argv[4], "--dma-objects");
    if ((argc != 4 && !details) || !decimal(argv[1], &pid) || pid <= 1 || pid > INT_MAX
        || !decimal(argv[2], &birth) || !birth || argv[3][0] != '/') {
        fprintf(stderr, "usage: pen-proc-fds PID BIRTH ABSOLUTE_EXECUTABLE [--dma-objects]\n");
        return 2;
    }
    struct fd_snapshot result;
    if ((details ? snapshot_process_details((unsigned)pid, birth, argv[3], &result, true)
                 : snapshot_process((unsigned)pid, birth, argv[3], &result))) {
        int error = errno;
        printf("{\"kind\":\"proc-fd-snapshot-error\",\"version\":1,\"pid\":%u,\"birth\":\"%" PRIu64 "\","
               "\"complete\":false,\"errno\":%d,\"phase\":\"%s\",\"attempts\":%u,\"owner_checked\":%s}\n",
               (unsigned)pid,birth,error,last_failure.phase?last_failure.phase:"unknown",last_failure.attempts,
               last_failure.owner_checked?"true":"false");
        fprintf(stderr, "proc-fd snapshot failed: %s\n", strerror(error));
        return error == ENOENT ? 75 : 1;
    }
    printf("{\"version\":%u,\"pid\":%u,\"birth\":\"%" PRIu64 "\",\"complete\":true,"
        "\"atomic\":false,\"fd_count\":%u,\"named_dma_buf_fds\":%u,\"mpp_fds\":%u,"
        "\"retries\":%u,\"duration_ns\":%" PRIu64,
        details ? 2u : 1u, (unsigned)pid, birth, result.count, result.dma, result.mpp, result.retries, result.duration_ns);
    if (details) {
        printf(",\"consistent_passes\":2,\"dma_objects\":[");
        for (unsigned i = 0; i < result.dma; ++i) {
            const struct dma_identity *object = &result.objects[i];
            printf("%s{\"fd\":%u,\"device\":\"%" PRIu64 "\",\"inode\":\"%" PRIu64 "\",\"bytes\":%" PRIu64 "}",
                i ? "," : "", object->fd, object->device, object->inode, object->bytes);
        }
        printf("]");
    }
    puts("}");
    return 0;
}
#endif
