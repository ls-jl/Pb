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
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <sys/mman.h>
#include <sys/stat.h>

static int fault, numeric_reads, exe_reads, clock_fault, clock_reads;
static int objects_mode, stat_reads;
static ssize_t controlled_readlink(int directory, const char *name, char *buffer, size_t size)
{
    if (!strcmp(name, "exe")) {
        ++exe_reads;
        if (fault == 5 && exe_reads == 2) {
            const char changed[] = "/changed/executable";
            assert(size >= sizeof(changed));
            memcpy(buffer, changed, sizeof(changed) - 1);
            return sizeof(changed) - 1;
        }
    }
    if (name[0] >= '0' && name[0] <= '9') {
        ++numeric_reads;
        if ((fault == 1 && numeric_reads == 1) || (fault == 6 && numeric_reads <= 2) || fault == 2) { errno = ENOENT; return -1; }
        if (fault == 3) { errno = EACCES; return -1; }
        if (fault == 4) return (ssize_t)size;
    }
    ssize_t length = readlinkat(directory, name, buffer, size);
    // A real memfd/dup pair supplies Unix identity semantics at the syscall
    // boundary; this is not represented as real DMA-BUF hardware evidence.
    if (objects_mode && length > 0 && (size_t)length >= strlen("/memfd:proc-fd-object")
        && !memcmp(buffer, "/memfd:proc-fd-object", strlen("/memfd:proc-fd-object"))) {
        const char tag[] = "/dmabuf:controlled-unit";
        assert(size >= sizeof(tag));
        memcpy(buffer, tag, sizeof(tag) - 1);
        return sizeof(tag) - 1;
    }
    return length;
}
static int controlled_stat(int directory, const char *name, struct stat *value, int flags)
{
    ++stat_reads;
    if (objects_mode == 2) { errno = EACCES; return -1; }
    int result = fstatat(directory, name, value, flags);
    if (!result && objects_mode == 3 && stat_reads % 2 == 0) ++value->st_ino;
    if (!result && objects_mode == 4 && ((stat_reads - 1) / 6) % 2) value->st_ino += 100;
    return result;
}
static int controlled_clock(clockid_t id, struct timespec *now)
{
    ++clock_reads;
    if (clock_fault == 1) { errno = EIO; return -1; }
    int result = clock_gettime(id, now);
    if (!result && clock_fault == 2 && clock_reads > 1) ++now->tv_sec;
    return result;
}
#define PROC_FD_READLINKAT controlled_readlink
#define PROC_FD_CLOCK controlled_clock
#define PROC_FD_FSTATAT controlled_stat
#define PROC_FD_NO_MAIN
#include "../../tools/diagnostics/pen_proc_fd_snapshot.c"

static uint64_t child_birth(pid_t child)
{
    char path[64], data[4096];
    snprintf(path, sizeof(path), "/proc/%d/stat", child);
    FILE *file = fopen(path, "r");
    assert(file && fgets(data, sizeof(data), file));
    assert(!fclose(file));
    char *context, *next = strtok_r(strrchr(data, ')') + 2, " \n", &context);
    for (unsigned i = 4; i <= 22; ++i)
        next = strtok_r(NULL, " \n", &context);
    uint64_t birth;
    assert(next && decimal(next, &birth) && birth);
    return birth;
}

static unsigned own_fds(void)
{
    DIR *directory = opendir("/proc/self/fd");
    assert(directory);
    unsigned count = 0;
    struct dirent *entry;
    while ((entry = readdir(directory)))
        count += entry->d_name[0] != '.';
    assert(!closedir(directory));
    return count;
}

int main(void)
{
    assert(dma_target("/dmabuf:") && dma_target("/dmabuf:frame (deleted)"));
    assert(dma_target("anon_inode:[dmabuf]") && dma_target("/dmabuf (deleted)"));
    assert(!dma_target("/dmabuf-fake") && !dma_target("socket:[dmabuf]"));
    uint64_t parsed;
    assert(decimal("123", &parsed) && parsed == 123);
    assert(!decimal("-1", &parsed) && !decimal("1;exit", &parsed));
    assert(!decimal("18446744073709551616", &parsed));
    int ready[2], control[2];
    assert(!pipe(ready) && !pipe(control));
    pid_t parent = getpid(), child = fork();
    assert(child >= 0);
    if (!child) {
        assert(!prctl(PR_SET_PDEATHSIG, SIGKILL));
        assert(getppid() == parent);
        assert(!prctl(PR_SET_NAME, "proc fd ) unit"));
        close(ready[0]); close(control[1]);
        int held = open("/dev/null", O_RDONLY);
        assert(held >= 0 && dup(held) >= 0);
        int a = memfd_create("proc-fd-object-a", MFD_CLOEXEC);
        int b = memfd_create("proc-fd-object-b", MFD_CLOEXEC);
        assert(a >= 0 && b >= 0 && !ftruncate(a, 8192) && !ftruncate(b, 12288) && dup(a) >= 0);
        assert(write(ready[1], "r", 1) == 1);
        char byte;
        assert(read(control[0], &byte, 1) == 1);
        _exit(0);
    }
    close(ready[1]); close(control[0]);
    char byte, executable[4096];
    assert(read(ready[0], &byte, 1) == 1);
    ssize_t size = readlink("/proc/self/exe", executable, sizeof(executable) - 1);
    assert(size > 0 && size < (ssize_t)sizeof(executable) - 1);
    executable[size] = 0;
    uint64_t birth = child_birth(child);
    unsigned baseline = own_fds();
    struct fd_snapshot result, untouched;
    assert(!snapshot_process((unsigned)child, birth, executable, &result));
    assert(result.count >= 5 && !result.retries && !result.dma && !result.mpp);
    unsigned count = result.count;
    objects_mode = 1; stat_reads = 0;
    assert(!snapshot_process_details((unsigned)child, birth, executable, &result, true));
    assert(result.dma == 3 && result.count == count && own_fds() == baseline);
    unsigned aliases = 0;
    for (unsigned i = 0; i < result.dma; ++i) {
        assert(result.objects[i].inode && (result.objects[i].bytes == 8192 || result.objects[i].bytes == 12288));
        for (unsigned j = 0; j < i; ++j)
            aliases += result.objects[i].device == result.objects[j].device && result.objects[i].inode == result.objects[j].inode;
    }
    assert(aliases == 1);
    for (int mode = 2; mode <= 4; ++mode) {
        objects_mode = mode; stat_reads = 0;
        memset(&result, 0x5a, sizeof(result)); untouched = result;
        assert(snapshot_process_details((unsigned)child, birth, executable, &result, true) == -1);
        assert(errno == (mode == 2 ? EACCES : ENOENT));
        assert(!memcmp(&result, &untouched, sizeof(result)) && own_fds() == baseline);
    }
    objects_mode = 0;
    for (unsigned i = 0; i < 64; ++i) {
        assert(!snapshot_process((unsigned)child, birth, executable, &result));
        assert(result.count == count && own_fds() == baseline);
    }
    fault = 1; numeric_reads = 0;
    assert(!snapshot_process((unsigned)child, birth, executable, &result) && result.retries == 1);
    fault = 6; numeric_reads = 0;
    assert(!snapshot_process((unsigned)child, birth, executable, &result) && result.retries == 2);
    assert(result.duration_ns >= UINT64_C(18000000) && result.duration_ns < SNAPSHOT_BUDGET_NS);
    for (int mode = 2; mode <= 4; ++mode) {
        fault = mode; numeric_reads = 0;
        memset(&result, 0x5a, sizeof(result)); untouched = result;
        assert(snapshot_process((unsigned)child, birth, executable, &result) == -1);
        assert(errno == (mode == 2 ? ENOENT : mode == 3 ? EACCES : EOVERFLOW));
        assert(!strcmp(last_failure.phase,"scan") && last_failure.owner_checked);
        assert(last_failure.attempts==(mode==2?3u:1u));
        assert(!memcmp(&result, &untouched, sizeof(result)) && own_fds() == baseline);
        if (mode == 2) assert(numeric_reads == 3);
        else assert(numeric_reads == 1);
    }
    fault = 0;
    for (int mode = 1; mode <= 2; ++mode) {
        clock_fault = mode; clock_reads = 0;
        memset(&result, 0x5a, sizeof(result)); untouched = result;
        assert(snapshot_process((unsigned)child, birth, executable, &result) == -1);
        assert(errno == (mode == 1 ? EIO : ETIMEDOUT));
        assert(!memcmp(&result, &untouched, sizeof(result)) && own_fds() == baseline);
    }
    clock_fault = 0; fault = 5; exe_reads = 0;
    assert(snapshot_process((unsigned)child, birth, executable, &result) == -1 && errno == ESTALE);
    assert(own_fds() == baseline);
    fault = 0;
    assert(snapshot_process((unsigned)child, birth + 1, executable, &result) == -1 && errno == ESTALE);
    assert(!strcmp(last_failure.phase,"identity_before") && !last_failure.owner_checked);
    assert(snapshot_process((unsigned)child, birth, "/wrong/exe", &result) == -1 && errno == ESTALE);
    assert(!kill(child, SIGSTOP));
    int status;
    assert(waitpid(child, &status, WUNTRACED) == child && WIFSTOPPED(status));
    assert(snapshot_process((unsigned)child, birth, executable, &result) == -1 && errno == ESTALE);
    assert(!kill(child, SIGCONT));
    assert(write(control[1], "x", 1) == 1);
    assert(waitpid(child, &status, 0) == child && WIFEXITED(status) && !WEXITSTATUS(status));
    assert(snapshot_process((unsigned)child, birth, executable, &result) == -1);
    close(ready[0]); close(control[1]);
    puts("Native proc-FD: strict identity, complete scans, bounded churn, errors and FD cleanup passed");
    return 0;
}
