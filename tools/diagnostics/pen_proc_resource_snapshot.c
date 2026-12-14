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
#include <inttypes.h>
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#ifndef RESOURCE_CLOCK
#define RESOURCE_CLOCK clock_gettime
#endif
#ifndef RESOURCE_READLINKAT
#define RESOURCE_READLINKAT readlinkat
#endif
#define RESOURCE_LIMIT 64
#define RESOURCE_BUDGET_NS UINT64_C(2000000000)
static const char *const memory_names[] = { "Pss", "Rss", "Swap", "SwapPss",
    "Pss_Anon", "Pss_File", "Pss_Shmem", "Private_Clean", "Private_Dirty", "Anonymous" };
struct resource_identity { uint64_t birth, ticks; char state; };
struct resource_row {
    unsigned pid; int directory, image; unsigned fields;
    struct resource_identity before, after;
    struct stat image_stat;
    uint64_t memory[sizeof(memory_names) / sizeof(memory_names[0])];
    char role[33], executable[PATH_MAX];
};
struct resource_snapshot {
    struct resource_row rows[RESOURCE_LIMIT]; unsigned count, listed, foreign;
    uint64_t begin, end, available, swap_free; long clock_ticks;
};

static bool resource_decimal(const char *text, uint64_t *value)
{
    if (!text || !*text || (*text == '0' && text[1])) return false;
    for (const char *p = text; *p; ++p) if (*p < '0' || *p > '9') return false;
    errno = 0; char *end;
    unsigned long long result = strtoull(text, &end, 10);
    if (errno || *end) return false;
    *value = result; return true;
}

static uint64_t resource_now(void)
{
    struct timespec now;
    if (RESOURCE_CLOCK(CLOCK_MONOTONIC, &now) || now.tv_sec < 0 || now.tv_nsec < 0 || now.tv_nsec >= 1000000000) return 0;
    return (uint64_t)now.tv_sec * UINT64_C(1000000000) + (uint64_t)now.tv_nsec;
}

static int resource_read(int directory, const char *name, char *data, size_t capacity)
{
    int fd = openat(directory, name, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) return -1;
    size_t used = 0; int failure = 0;
    while (used < capacity) {
        ssize_t n = read(fd, data + used, capacity - used);
        if (n < 0 && errno == EINTR) continue;
        if (n < 0) { failure = errno; break; }
        if (!n) break;
        used += (size_t)n;
    }
    if (used == capacity) failure = EOVERFLOW;
    if (close(fd) && !failure) failure = errno;
    if (failure) { errno = failure; return -1; }
    data[used] = 0; return (int)used;
}

static int resource_stat_parse(char *data, unsigned pid, struct resource_identity *result)
{
    char *begin = strchr(data, '('), *end = strrchr(data, ')');
    if (!begin || begin == data || !end || end < begin || end[1] != ' ') { errno = EPROTO; return -1; }
    char *number_end = begin;
    while (number_end > data && number_end[-1] == ' ') --number_end;
    char saved = *number_end; *number_end = 0;
    uint64_t number; bool matches = resource_decimal(data, &number) && number == pid;
    *number_end = saved;
    if (!matches) { errno = EPROTO; return -1; }
    char *context, *token = strtok_r(end + 2, " \t\n\r", &context);
    if (!token || strlen(token) != 1 || !strchr("RSDI", token[0])) { errno = ESTALE; return -1; }
    struct resource_identity value = { .state = token[0] }; uint64_t user = 0, system = 0;
    for (unsigned field = 4; field <= 22; ++field) {
        token = strtok_r(NULL, " \t\n\r", &context);
        if (!token) { errno = EPROTO; return -1; }
        if ((field == 14 && !resource_decimal(token, &user)) ||
            (field == 15 && !resource_decimal(token, &system)) ||
            (field == 22 && (!resource_decimal(token, &value.birth) || !value.birth))) { errno = EPROTO; return -1; }
    }
    if (UINT64_MAX - user < system) { errno = EOVERFLOW; return -1; }
    value.ticks = user + system; *result = value; return 0;
}

static int resource_identity_read(int directory, unsigned pid, struct resource_identity *result)
{
    char data[4097]; int size = resource_read(directory, "stat", data, sizeof(data) - 1);
    if (size <= 0 || memchr(data, 0, (size_t)size)) { if (size >= 0) errno = EPROTO; return -1; }
    return resource_stat_parse(data, pid, result);
}

static int resource_counters(char *data, const char *const *names, unsigned count, uint64_t *values, unsigned *mask)
{
    *mask = 0; char *context;
    for (char *line = strtok_r(data, "\n", &context); line; line = strtok_r(NULL, "\n", &context)) {
        char *colon = strchr(line, ':'); if (!colon) continue;
        *colon = 0;
        for (unsigned i = 0; i < count; ++i) {
            if (strcmp(line, names[i])) continue;
            char *number = colon + 1; while (*number == ' ' || *number == '\t') ++number;
            char *end = number; while (*end >= '0' && *end <= '9') ++end;
            char saved = *end; *end = 0; uint64_t value;
            bool valid = resource_decimal(number, &value); *end = saved;
            while (*end == ' ' || *end == '\t') ++end;
            if (!valid || strcmp(end, "kB") || (*mask & (1u << i))) { errno = EPROTO; return -1; }
            values[i] = value; *mask |= 1u << i;
        }
    }
    return 0;
}

static int resource_type(const char *arg, char *role, unsigned *types)
{
    if (strncmp(arg, "--type=", 7)) return 0;
    const char *kind = arg + 7; size_t length = strlen(kind);
    if (++*types > 1 || !length || length > 32) { errno = EPROTO; return -1; }
    for (const char *p = kind; *p; ++p) if (!((*p >= 'a' && *p <= 'z') || *p == '-')) { errno = EPROTO; return -1; }
    strcpy(role, !strcmp(kind, "gpu-process") ? "gpu" : kind); return 0;
}

static int resource_role(int directory, const char *relative, const char *executable, char *role)
{
    if (strcmp(relative, "pen_browser")) {
        const char *value = !strcmp(relative, "weston") ? "weston" : !strcmp(relative, "browser-supervisor") ?
            "supervisor" : !strcmp(relative, "libexec/pen-vis-copy") ? "visibility-copy" : "visibility-reader";
        strcpy(role, value); return 0;
    }
    char data[32769]; int size = resource_read(directory, "cmdline", data, sizeof(data) - 1);
    if (size <= 0) { if (!size) errno = EPROTO; return -1; }
    if (data[size - 1]) { errno = EPROTO; return -1; }
    strcpy(role, "browser"); unsigned types = 0;
    size_t executable_size = strlen(executable), first_size = strlen(data);
    // Chromium SetProcessTitleFromCommandLine flattens argv into its first
    // string. Recognize only the verified image prefix, never arbitrary text.
    if (first_size > executable_size && !strncmp(data, executable, executable_size) && data[executable_size] == ' ') {
        for (size_t i = first_size + 1; i < (size_t)size; ++i) if (data[i]) { errno = EPROTO; return -1; }
        char *context;
        for (char *token = strtok_r(data + executable_size + 1, " \t", &context); token;
            token = strtok_r(NULL, " \t", &context)) if (resource_type(token, role, &types)) return -1;
        return 0;
    }
    for (size_t offset = 0; offset < (size_t)size; offset += strlen(data + offset) + 1) {
        if (resource_type(data + offset, role, &types)) return -1;
    }
    return 0;
}

static bool resource_same_file(const struct stat *a, const struct stat *b)
{
    return a->st_dev == b->st_dev && a->st_ino == b->st_ino && a->st_size == b->st_size &&
        a->st_mtim.tv_sec == b->st_mtim.tv_sec && a->st_mtim.tv_nsec == b->st_mtim.tv_nsec &&
        a->st_ctim.tv_sec == b->st_ctim.tv_sec && a->st_ctim.tv_nsec == b->st_ctim.tv_nsec;
}

static int resource_image(int directory, char *data, size_t capacity)
{
    ssize_t size = RESOURCE_READLINKAT(directory, "exe", data, capacity - 1);
    if (size < 0) return -1;
    if ((size_t)size == capacity - 1) { errno = EOVERFLOW; return -1; }
    data[size] = 0; return 0;
}

static void resource_clear(struct resource_snapshot *snapshot)
{
    for (unsigned i = 0; i < snapshot->count; ++i) {
        if (snapshot->rows[i].directory >= 0) close(snapshot->rows[i].directory);
        if (snapshot->rows[i].image >= 0) close(snapshot->rows[i].image);
    }
    snapshot->count = 0;
}

static int resource_collect(int proc, int root, const char *runtime, const unsigned *pids, unsigned count,
    struct resource_snapshot *snapshot)
{
    memset(snapshot, 0, sizeof(*snapshot)); snapshot->listed = count;
    snapshot->begin = resource_now(); snapshot->clock_ticks = sysconf(_SC_CLK_TCK);
    if (!snapshot->begin || snapshot->clock_ticks <= 0) { errno = EIO; return -1; }
    if (!count || count > RESOURCE_LIMIT) { errno = EINVAL; return -1; }
    int failure = 0;
    for (unsigned i = 0; i < count; ++i) {
        for (unsigned j = 0; j < i; ++j) if (pids[i] == pids[j]) { failure = EINVAL; goto done; }
        char number[32]; snprintf(number, sizeof(number), "%u", pids[i]);
        int directory = openat(proc, number, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
        if (directory < 0) { failure = errno; goto done; }
        char executable[PATH_MAX];
        if (resource_image(directory, executable, sizeof(executable))) { failure = errno; close(directory); goto done; }
        size_t prefix = strlen(runtime);
        if (strncmp(executable, runtime, prefix) || executable[prefix] != '/') {
            close(directory); ++snapshot->foreign; continue;
        }
        const char *relative = executable + prefix + 1;
        if (strcmp(relative, "pen_browser") && strcmp(relative, "weston") && strcmp(relative, "browser-supervisor") &&
            strcmp(relative, "libexec/pen-vis-copy") && strcmp(relative, "libexec/pen-alpha-reader")) {
            failure = EPROTO; close(directory); goto done;
        }
        struct resource_row *row = &snapshot->rows[snapshot->count++];
        row->directory = directory; row->image = -1; row->pid = pids[i]; strcpy(row->executable, executable);
        row->image = openat(root, relative, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
        struct stat mapped;
        if (row->image < 0 || fstat(row->image, &row->image_stat) ||
            !S_ISREG(row->image_stat.st_mode) || fstatat(directory, "exe", &mapped, 0) ||
            !resource_same_file(&row->image_stat, &mapped)) { failure = errno ? errno : ESTALE; goto done; }
        if (resource_identity_read(directory, row->pid, &row->before) || resource_role(directory, relative, row->executable, row->role)) {
            failure = errno; goto done;
        }
        char memory[8193]; int length = resource_read(directory, "smaps_rollup", memory, sizeof(memory) - 1);
        if (length <= 0 || memchr(memory, 0, (size_t)length) ||
            resource_counters(memory, memory_names, sizeof(memory_names) / sizeof(memory_names[0]), row->memory, &row->fields) ||
            (row->fields & 15) != 15) { failure = length < 0 ? errno : EPROTO; goto done; }
        uint64_t now = resource_now();
        if (!now || now < snapshot->begin || now - snapshot->begin >= RESOURCE_BUDGET_NS) { failure = ETIMEDOUT; goto done; }
    }
    {
        const char *const names[] = { "MemAvailable", "SwapFree" }; uint64_t values[2]; unsigned fields;
        char data[8193]; int length = resource_read(proc, "meminfo", data, sizeof(data) - 1);
        if (length <= 0 || memchr(data, 0, (size_t)length) ||
            resource_counters(data, names, 2, values, &fields) || fields != 3) { failure = length < 0 ? errno : EPROTO; goto done; }
        snapshot->available = values[0]; snapshot->swap_free = values[1];
    }
    for (unsigned i = 0; i < snapshot->count; ++i) {
        struct resource_row *row = &snapshot->rows[i]; struct stat mapped, held; char executable[PATH_MAX], role[33];
        if (resource_identity_read(row->directory, row->pid, &row->after) ||
            resource_image(row->directory, executable, sizeof(executable)) ||
            resource_role(row->directory, row->executable + strlen(runtime) + 1, row->executable, role) ||
            fstatat(row->directory, "exe", &mapped, 0) || fstat(row->image, &held)) { failure = errno; goto done; }
        if (row->before.birth != row->after.birth || row->after.ticks < row->before.ticks ||
            strcmp(row->executable, executable) || strcmp(row->role, role) || !resource_same_file(&row->image_stat, &mapped) ||
            !resource_same_file(&row->image_stat, &held)) { failure = ESTALE; goto done; }
    }
    snapshot->end = resource_now();
    if (!snapshot->end || snapshot->end <= snapshot->begin || snapshot->end - snapshot->begin >= RESOURCE_BUDGET_NS)
        failure = ETIMEDOUT;
done:
    if (failure) { resource_clear(snapshot); errno = failure; return -1; }
    return 0;
}

#ifndef RESOURCE_NO_MAIN
static void resource_print(const char *runtime, const unsigned *pids, const struct resource_snapshot *snapshot)
{
    printf("{\"version\":1,\"atomic\":false,\"complete\":true,\"identity_passes\":2,\"selection\":\"caller-pid-list\",\"runtime_hex\":\"");
    for (const unsigned char *p = (const unsigned char *)runtime; *p; ++p) printf("%02x", *p);
    printf("\",\"begin_ns\":%" PRIu64 ",\"end_ns\":%" PRIu64 ",\"clock_ticks\":%ld,\"foreign\":%u,\"listed_pids\":[",
        snapshot->begin, snapshot->end, snapshot->clock_ticks, snapshot->foreign);
    for (unsigned i = 0; i < snapshot->listed; ++i) printf("%s%u", i ? "," : "", pids[i]);
    printf("],\"system\":{\"MemAvailable\":%" PRIu64 ",\"SwapFree\":%" PRIu64 "},\"processes\":[", snapshot->available, snapshot->swap_free);
    for (unsigned i = 0; i < snapshot->count; ++i) {
        const struct resource_row *row = &snapshot->rows[i];
        printf("%s{\"pid\":%u,\"birth\":\"%" PRIu64 "\",\"ticks\":%" PRIu64 ",\"state\":\"%c\",\"role\":\"%s\",\"memory_kb\":{",
            i ? "," : "", row->pid, row->after.birth, row->after.ticks, row->after.state, row->role);
        bool first = true;
        for (unsigned n = 0; n < sizeof(memory_names) / sizeof(memory_names[0]); ++n) if (row->fields & (1u << n)) {
            printf("%s\"%s\":%" PRIu64, first ? "" : ",", memory_names[n], row->memory[n]); first = false;
        }
        printf("}}");
    }
    printf("]}\n");
}

int main(int argc, char **argv)
{
    if (argc < 3 || argc > RESOURCE_LIMIT + 2 || argv[1][0] != '/' || strlen(argv[1]) >= PATH_MAX) return 2;
    char canonical[PATH_MAX];
    if (!realpath(argv[1], canonical) || strcmp(canonical, argv[1]) || !strcmp(canonical, "/")) return 2;
    unsigned pids[RESOURCE_LIMIT];
    for (int i = 2; i < argc; ++i) {
        uint64_t value;
        if (!resource_decimal(argv[i], &value) || !value || value > INT_MAX) return 2;
        pids[i - 2] = (unsigned)value;
    }
    int root = open(canonical, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    int proc = open("/proc", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    struct resource_snapshot *snapshot = calloc(1, sizeof(*snapshot)); struct stat before, after;
    int result = 1;
    if (root >= 0 && proc >= 0 && snapshot && !fstat(root, &before) &&
        !resource_collect(proc, root, canonical, pids, (unsigned)(argc - 2), snapshot)) {
        if (!stat(canonical, &after) && before.st_dev == after.st_dev && before.st_ino == after.st_ino) {
            resource_print(canonical, pids, snapshot);
            result = ferror(stdout) || fflush(stdout) ? 1 : 0;
        } else errno = ESTALE;
    }
    int saved = errno;
    if (snapshot) { resource_clear(snapshot); free(snapshot); }
    if (root >= 0) close(root);
    if (proc >= 0) close(proc);
    if (result) { fprintf(stderr, "Resource snapshot unavailable errno=%d\n", saved); return 75; }
    return 0;
}
#endif
