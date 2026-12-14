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
 * External NORMAL reset control, not an EGL client or an ownership manager.
 *
 * Build with MALI_USE_CSF=0 and the unmodified UAPI headers from normal kit
 * ed7490d1ec047da89258fbefe42e0bcfdc84774e2b91056a967fd077cf129b7c,
 * upstream acdf68dc443a7c9a68be769abc6cf4d85617f283. The parent verifies the
 * kit/ELF/loaded cohort and measured serial/boot before launching this actor.
 *
 * ROOT WORK OWNER_PID BIRTH BOOT MODULE_INODE TRIAL SERIAL BUDGET_MS
 * ROOT is the owner runtime; WORK is its actual session directory. SERIAL is
 * an allowlist selector, NOT a hardware identity measurement. On setup success,
 * creates one ioctl-only monitor context: VERSION_CHECK 11.37, then SET_FLAGS with
 * BASE_CONTEXT_SYSTEM_MONITOR_SUBMIT_DISABLED. No userspace GPU allocation,
 * job submission, GL, Mali DSO, foreign-FD discovery or FD duplication here.
 * This IS a Mali kernel context (and creates kernel-owned context resources).
 * Its disjoint increment occurs before the baseline. The parent keeps the
 * owner/browser/Weston alive, excludes concurrent resets/system PM, and
 * independently verifies browser/Weston frames. Pins below are checked against
 * the native root-owned journal and live module device/inodes, not independent
 * hashing of executing kernel text. Parent verifies actual module/source bytes.
 *
 * Normal g17-reset-refs (patches through 0038) exposes reset, not reset_status.
 * "1\n" invokes trigger_reset and kbase_reset_gpu_wait_result: success means
 * NOT_PENDING; a terminal FAILED returns a negative PM error/EIO without proving
 * retirement. Disjoint counts also include context/job/soft-stop events, not
 * just resets. They must advance by >= 2, not exactly 2, for an active client.
 * Runtime PM status is read separately; it is NOT reset/retirement status.
 * Never infer retirement from any result, counter, timeout or process exit.
 * A request may coalesce with an already pending reset; counter increments
 * alone cannot establish physical reset attribution or presentation recovery.
 *
 * One invocation attempts at most one write, including short/error/EINTR cases.
 * BUDGET_MS (1..10000) and a 501-sample cap bound userspace work only. Any kernel
 * syscall, notably the synchronous write and final FD closure, can block. The
 * flushed write-enter marker is not an ACK; parent must wait for actual exit.
 * monitor_contexts_created counts successful SET_FLAGS returns. Setup errors
 * may have allocated partial kernel resources; only kernel cleanup owns those.
 * monitor_closed means close returned zero, not that module removal is safe.
 * No release, retry, kill, unload, reboot, fault gate or admission change.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <limits.h>
#include <linux/magic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/utsname.h>
#include <sys/vfs.h>
#include <time.h>
#include <poll.h>
#include <unistd.h>
#if !defined(MALI_USE_CSF) || MALI_USE_CSF
#error "Use the source-bound normal JM UAPI with MALI_USE_CSF=0"
#endif
#include <mali_kbase_ioctl.h>
#include <mali_base_common_kernel.h>
_Static_assert(BASE_UK_VERSION_MAJOR == 11 && BASE_UK_VERSION_MINOR == 37, "Unexpected normal JM UAPI");

static const char *const modules[] = {"pen_gpu_power", "pen_gpu_platform", "bifrost_kbase"};
/* Repaired normal-cohort pins, never diagnostic-profile pins. */
static const char *const hashes[] = {
    "fca8cae862dc1992a3b9e9dd4102f6210bc87283ef71ddd63b8157d22f8fdd31",
    "f0b1d53bb1fffc14ba80dc3e8c860f8a84ead7ee2bbc5a2c94d39387e0d7562a",
    "f7c960b7c201be3b7c84389dc63e3e16d40f8db50a765521d164c2400d169670"};
static const char *const notes[] = {
    "091df77898116b3cb0d097a2e238bfc5c966828ecc26afb23156f2b60dcbb3cc",
    "eb39c69fbb5b217e0fb9530c022aaa5d127b72eb0b6d59b0d99c9a179e79eaa5",
    "62073683d2a7a17ddc8b4a13889ecd5ee1a0dcba715b6b26c9de9de438443045"};

struct inputs {
    const char *root, *work, *pid, *birth, *boot, *inode, *trial, *serial;
    int counter_fd;
    uint64_t budget;
    char session[33], generation[11];
    bool reset_status_checked, reset_status_available;
};
struct result {
    const char *phase;
    bool attempted, before_valid, after_valid;
    uint32_t before, after;
    char pm_before[16], pm_after[16];
    ssize_t written;
    int write_error;
    unsigned monitor_contexts_created;
    bool monitor_setup_attempted, monitor_closed;
    int monitor_close_error;
    unsigned samples;
};

static bool decimal(const char *text, uint64_t *number)
{
    if (!text || !*text || (text[0] == '0' && text[1])) return false;
    for (const char *p = text; *p; ++p)
        if (*p < '0' || *p > '9') return false;
    errno = 0;
    char *end;
    *number = strtoull(text, &end, 10);
    return !errno && !*end;
}

static bool hex(const char *text, size_t length)
{
    return strlen(text) == length && strspn(text, "0123456789abcdef") == length;
}

static bool uuid(const char *text)
{
    if (strlen(text) != 36) return false;
    for (unsigned i = 0; i < 36; ++i) {
        if (i == 8 || i == 13 || i == 18 || i == 23) {
            if (text[i] != '-') return false;
        } else if (!strchr("0123456789abcdef", text[i])) return false;
    }
    return true;
}

static bool absolute(const char *path)
{
    size_t length = strlen(path);
    if (length < 2 || length > PATH_MAX - 96 || path[0] != '/' || path[length - 1] == '/') return false;
    if (strspn(path, "/abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-") != length) return false;
    const char *at = path + 1;
    while (*at) {
        size_t size = strcspn(at, "/");
        if (!size || (size == 1 && at[0] == '.') || (size == 2 && !strncmp(at, "..", 2))) return false;
        at += size;
        if (*at) ++at;
    }
    return true;
}

/* Runtime/work and debugfs paths cannot traverse symlinked components. */
static int open_absolute(const char *path, int flags)
{
    char copy[PATH_MAX];
    if (!absolute(path)) { errno = EINVAL; return -1; }
    strcpy(copy, path + 1);
    int directory = open("/", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (directory < 0) return -1;
    char *context, *part = strtok_r(copy, "/", &context);
    while (part) {
        char *next = strtok_r(NULL, "/", &context);
        int fd = openat(directory, part, (next ? O_RDONLY | O_DIRECTORY : flags) | O_CLOEXEC | O_NOFOLLOW);
        int error = errno;
        if (close(directory) && fd >= 0) { error = errno; close(fd); fd = -1; }
        if (fd < 0) { errno = error; return -1; }
        directory = fd;
        part = next;
    }
    return directory;
}

static bool safe_directory(const char *path)
{
    int fd = open_absolute(path, O_RDONLY | O_DIRECTORY);
    if (fd < 0) return false;
    struct stat st;
    bool ok = !fstat(fd, &st);
    if (ok && (!S_ISDIR(st.st_mode) || st.st_uid != 0 || (st.st_mode & 0022))) { errno = EPERM; ok = false; }
    if (close(fd)) ok = false;
    if (!ok && !errno) errno = EPERM;
    return ok;
}

static bool text_file(const char *path, char *data, size_t capacity, bool secure)
{
    int fd = secure ? open_absolute(path, O_RDONLY | O_NONBLOCK) :
        open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) return false;
    struct stat st;
    bool ok = !fstat(fd, &st);
    if (ok && (!S_ISREG(st.st_mode) || st.st_uid != 0 || (st.st_mode & 0022))) { errno = EPERM; ok = false; }
    size_t used = 0;
    bool ended = false;
    for (unsigned attempt = 0; ok && attempt < 16 && used < capacity - 1; ++attempt) {
        ssize_t count = read(fd, data + used, capacity - 1 - used);
        if (count < 0) { ok = false; break; }
        if (!count) { ended = true; break; }
        if (memchr(data + used, 0, (size_t)count)) { errno = EPROTO; ok = false; break; }
        used += (size_t)count;
    }
    if (close(fd)) ok = false;
    data[used] = 0;
    if (!ok) { if (!errno) errno = EPROTO; return false; }
    if (!ended || !used) { errno = EPROTO; return false; }
    return true;
}

static bool equals(const char *path, const char *expected, bool secure)
{
    char data[4096];
    if (!text_file(path, data, sizeof(data), secure)) return false;
    if (strcmp(data, expected)) { errno = ESTALE; return false; }
    return true;
}

static bool owner_process(const struct inputs *in)
{
    char path[PATH_MAX], data[4096], expected[PATH_MAX];
    snprintf(path, sizeof(path), "/proc/%s/exe", in->pid);
    ssize_t length = readlink(path, data, sizeof(data) - 1);
    if (length < 0) return false;
    data[length] = 0;
    snprintf(expected, sizeof(expected), "%s/libexec/pen-gpu-owner", in->root);
    if (length == (ssize_t)sizeof(data) - 1 || strcmp(data, expected)) { errno = ESTALE; return false; }
    snprintf(path, sizeof(path), "/proc/%s/stat", in->pid);
    if (!text_file(path, data, sizeof(data), false)) return false;
    snprintf(expected, sizeof(expected), "%s (", in->pid);
    char *end = strrchr(data, ')');
    if (strncmp(data, expected, strlen(expected)) || !end || end[1] != ' ') { errno = EPROTO; return false; }
    char *context, *field = strtok_r(end + 2, " \n", &context);
    if (!field || strlen(field) != 1 || !strchr("RSDI", field[0])) { errno = ESTALE; return false; }
    for (unsigned i = 4; field && i <= 22; ++i) field = strtok_r(NULL, " \n", &context);
    if (!field || strcmp(field, in->birth)) { errno = ESTALE; return false; }
    return true;
}

static bool owner_journal(struct inputs *in)
{
    static const char *const keys[] = {"version", "boot", "session", "generation", "pid", "birth", "trial",
        "phase", "operation", "borrowed", "uncertain", "reason", "module0", "module1", "module2"};
    char path[PATH_MAX], data[4096], *values[15];
    snprintf(path, sizeof(path), "%s/gpu-owner-state", in->work);
    if (!text_file(path, data, sizeof(data), true)) return false;
    if (strncmp(data, "[owner]\n", 8)) { errno = EPROTO; return false; }
    char *at = data + 8;
    for (unsigned i = 0; i < 15; ++i) {
        size_t size = strlen(keys[i]);
        if (strncmp(at, keys[i], size) || at[size] != '=') { errno = EPROTO; return false; }
        values[i] = at + size + 1;
        char *end = strchr(values[i], '\n');
        if (!end) { errno = EPROTO; return false; }
        *end = 0;
        at = end + 1;
    }
    uint64_t generation;
    if (*at || strcmp(values[0], "1") || strcmp(values[1], in->boot) || !hex(values[2], 32) ||
        !decimal(values[3], &generation) || !generation || generation > UINT_MAX ||
        strcmp(values[4], in->pid) || strcmp(values[5], in->birth) || strcmp(values[6], in->trial) ||
        strcmp(values[7], "ready") || strcmp(values[8], "-1") || strcmp(values[9], "0") ||
        strcmp(values[10], "0") || strcmp(values[11], "stock-admitted") ||
        (in->session[0] && (strcmp(in->session, values[2]) || strcmp(in->generation, values[3])))) {
        errno = ESTALE; return false;
    }
    for (unsigned i = 0; i < 3; ++i) {
        struct stat st;
        snprintf(path, sizeof(path), "/sys/module/%s", modules[i]);
        if (lstat(path, &st)) return false;
        char expected[256];
        snprintf(expected, sizeof(expected), "%s:%" PRIu64 ":%" PRIu64 ":%s", hashes[i],
            (uint64_t)st.st_dev, (uint64_t)st.st_ino, notes[i]);
        uint64_t inode;
        if (!S_ISDIR(st.st_mode) || strcmp(values[12 + i], expected) ||
            (i == 2 && (!decimal(in->inode, &inode) || inode != st.st_ino))) { errno = ESTALE; return false; }
        snprintf(path, sizeof(path), "/sys/module/%s/initstate", modules[i]);
        if (!equals(path, "live\n", false)) return false;
    }
    strcpy(in->session, values[2]);
    strcpy(in->generation, values[3]);
    snprintf(path, sizeof(path), "%s/gpu-owner-ready", in->work);
    char ready[128];
    snprintf(ready, sizeof(ready), "%s\n%s\n%s\ngpu", in->session, in->generation, in->pid);
    if (!equals(path, ready, true)) return false;
    snprintf(path, sizeof(path), "%s/browser-session", in->work);
    return equals(path, in->session, true);
}

static bool identity(struct inputs *in)
{
    struct utsname info;
    if (geteuid() != 0 || uname(&info) || strcmp(info.machine, "aarch64") || strcmp(info.release, "5.10.160")) {
        errno = EPERM; return false;
    }
    char expected[128];
    snprintf(expected, sizeof(expected), "%s\n", in->boot);
    if (!equals("/proc/sys/kernel/random/boot_id", expected, false) || !owner_process(in) || !owner_journal(in)) return false;
    snprintf(expected, sizeof(expected), "pen-mali-%s\n", in->trial);
    if (!equals("/sys/bus/platform/devices/ff320000.gpu/driver_override", expected, false)) return false;
    struct stat node, counter;
    if (lstat("/dev/mali0", &node)) return false;
    if (!S_ISCHR(node.st_mode) || node.st_uid != 0) { errno = ESTALE; return false; }
    if (in->counter_fd >= 0 && (fstat(in->counter_fd, &counter) || !S_ISCHR(counter.st_mode) ||
        counter.st_rdev != node.st_rdev || counter.st_ino != node.st_ino || counter.st_dev != node.st_dev)) {
        errno = ESTALE; return false;
    }
    /* A different cohort/status interface must not silently weaken this guard. */
    int status = open_absolute("/sys/kernel/debug/mali0/reset_status", O_RDONLY | O_NONBLOCK);
    if (status >= 0) {
        in->reset_status_checked = in->reset_status_available = true;
        close(status); errno = EPROTO; return false;
    }
    if (errno != ENOENT) return false;
    in->reset_status_checked = true;
    errno = 0;
    return true;
}

static bool monitor(struct inputs *in, struct result *out)
{
    out->phase = "monitor-open";
    in->counter_fd = open("/dev/mali0", O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    if (in->counter_fd < 0 || !identity(in)) return false;
    out->phase = "monitor-version";
    struct kbase_ioctl_version_check version = {BASE_UK_VERSION_MAJOR, BASE_UK_VERSION_MINOR};
    errno = 0;
    if (ioctl(in->counter_fd, KBASE_IOCTL_VERSION_CHECK, &version) != 0) { if (!errno) errno = EIO; return false; }
    if (version.major != BASE_UK_VERSION_MAJOR || version.minor != BASE_UK_VERSION_MINOR) { errno = EPROTO; return false; }
    out->phase = "monitor-flags";
    struct kbase_ioctl_set_flags flags = {.create_flags = BASE_CONTEXT_SYSTEM_MONITOR_SUBMIT_DISABLED};
    out->monitor_setup_attempted = true;
    errno = 0;
    if (ioctl(in->counter_fd, KBASE_IOCTL_SET_FLAGS, &flags) != 0) { if (!errno) errno = EIO; return false; }
    out->monitor_contexts_created = 1;
    return identity(in);
}

static bool sample(struct inputs *in, uint32_t *counter, char pm[16])
{
    char data[64];
    if (!text_file("/sys/bus/platform/devices/ff320000.gpu/power/runtime_status", data, sizeof(data), false)) return false;
    if (strcmp(data, "active\n") && strcmp(data, "suspended\n") && strcmp(data, "resuming\n") && strcmp(data, "suspending\n")) {
        errno = EPROTO; return false;
    }
    data[strlen(data) - 1] = 0;
    strcpy(pm, data);
    struct kbase_ioctl_disjoint_query query = {0};
    errno = 0;
    if (ioctl(in->counter_fd, KBASE_IOCTL_DISJOINT_QUERY, &query) != 0) { if (!errno) errno = EIO; return false; }
    *counter = query.counter;
    return true;
}

static bool now_ms(uint64_t *value)
{
    struct timespec stamp;
    if (clock_gettime(CLOCK_MONOTONIC, &stamp)) return false;
    if (stamp.tv_sec < 0 || stamp.tv_nsec < 0 || stamp.tv_nsec >= 1000000000L || (uint64_t)stamp.tv_sec > UINT64_MAX / 1000 - 1) {
        errno = EPROTO; return false;
    }
    *value = (uint64_t)stamp.tv_sec * 1000 + (uint64_t)stamp.tv_nsec / 1000000;
    return true;
}

static bool within(uint64_t began, uint64_t budget)
{
    uint64_t now;
    if (!now_ms(&now)) return false;
    if (now < began || now - began >= budget) { errno = ETIMEDOUT; return false; }
    return true;
}

static bool run(struct inputs *in, struct result *out)
{
    uint64_t began;
    out->phase = "preflight";
    if (!now_ms(&began) || !safe_directory(in->root) || !safe_directory(in->work)) return false;
    char path[PATH_MAX];
    snprintf(path, sizeof(path), "%s/gpu-kernel-policy", in->root);
    if (!equals(path, "stock-owned-development-v1\n", true)) return false;
    snprintf(path, sizeof(path), "%s/gpu-owner-protocol", in->root);
    if (!equals(path, "native-v1\n", true) || !identity(in) || !within(began, in->budget) || !monitor(in, out)) return false;
    out->phase = "before";
    if (!sample(in, &out->before, out->pm_before)) return false;
    out->before_valid = true;
    if (strcmp(out->pm_before, "active") || out->before > UINT32_MAX - 2) { errno = EBUSY; return false; }
    out->phase = "reset-open";
    int fd = open_absolute("/sys/kernel/debug/mali0/reset", O_WRONLY);
    if (fd < 0) return false;
    struct stat st;
    struct statfs fs;
    errno = 0;
    bool ok = !fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_uid == 0 && (st.st_mode & 07777) == 0644 &&
        !fstatfs(fd, &fs) && fs.f_type == DEBUGFS_MAGIC;
    if (!ok && !errno) errno = EPERM;
    if (ok) out->phase = "before-write";
    if (ok) ok = identity(in) && within(began, in->budget);
    if (ok) {
        fprintf(stderr, "RESET_CONTROL write-enter: one synchronous reset; kernel syscall may block; no retry\n");
        if (fflush(stderr)) ok = false;
    }
    if (ok) {
        out->attempted = true;
        errno = 0;
        out->written = write(fd, "1\n", 2);
        out->write_error = out->written < 0 ? errno : 0;
        ok = out->written == 2;
    }
    int error = errno;
    if (!ok && !error) error = EIO;
    if (close(fd)) { if (ok) error = errno; ok = false; }
    /* Post-read is best effort even after an error; never turn that into success. */
    for (unsigned n = 0; out->attempted && n < 501; ++n) {
        out->phase = ok ? "after" : "write-or-close-error";
        if (!identity(in)) return false;
        ++out->samples;
        if (!sample(in, &out->after, out->pm_after)) return false;
        out->after_valid = true;
        if (!ok) { errno = error; return false; }
        if (!within(began, in->budget)) return false;
        if (out->after < out->before || out->after - out->before > INT32_MAX) { errno = EPROTO; return false; }
        if (out->after - out->before >= 2 && !strcmp(out->pm_after, "active")) {
            if (!identity(in) || !within(began, in->budget)) return false;
            out->phase = "complete";
            return true;
        }
        if (poll(NULL, 0, 20) < 0 && errno != EINTR) return false;
    }
    errno = out->attempted && ok ? ETIMEDOUT : error;
    return false;
}

int main(int argc, char **argv)
{
    uint64_t pid, birth, inode, budget;
    if (argc != 10 || !absolute(argv[1]) || !absolute(argv[2]) || !decimal(argv[3], &pid) || pid <= 1 || pid > INT_MAX ||
        !decimal(argv[4], &birth) || !birth || !uuid(argv[5]) || !decimal(argv[6], &inode) || !inode ||
        !hex(argv[7], 16) || (strcmp(argv[8], "MEB0400008900794") && strcmp(argv[8], "MEA2300009007113")) ||
        !decimal(argv[9], &budget) || !budget || budget > 10000) {
        fprintf(stderr, "usage: pen-gpu-reset-control ROOT WORK OWNER_PID BIRTH BOOT MODULE_INODE TRIAL SERIAL BUDGET_MS\n");
        return 2;
    }
    struct inputs in = {.root = argv[1], .work = argv[2], .pid = argv[3], .birth = argv[4], .boot = argv[5],
        .inode = argv[6], .trial = argv[7], .serial = argv[8], .counter_fd = -1, .budget = budget};
    struct result out = {.phase = "arguments", .written = -1};
    errno = 0;
    bool success = run(&in, &out);
    int error = success ? 0 : errno ? errno : EIO;
    if (in.counter_fd >= 0) {
        fprintf(stderr, "RESET_CONTROL monitor-close-enter: kernel syscall may block; not an owner-release ACK\n");
        bool flushed = !fflush(stderr);
        errno = 0;
        out.monitor_closed = close(in.counter_fd) == 0;
        out.monitor_close_error = out.monitor_closed ? 0 : errno;
        in.counter_fd = -1;
        if (success && (!out.monitor_closed || !flushed)) {
            success = false; error = out.monitor_close_error ? out.monitor_close_error : EIO;
            out.phase = "monitor-close-error";
        }
        if (success && !identity(&in)) { success = false; error = errno ? errno : ESTALE; out.phase = "after-monitor-close"; }
    }
    char before[32] = "null", after[32] = "null";
    if (out.before_valid) snprintf(before, sizeof(before), "%" PRIu32, out.before);
    if (out.after_valid) snprintf(after, sizeof(after), "%" PRIu32, out.after);
    printf("{\"kind\":\"normal-gpu-reset-control-v1\",\"success\":%s,\"phase\":\"%s\",\"errno\":%d,"
        "\"owner_pid\":%s,\"owner_birth\":\"%s\",\"boot\":\"%s\",\"module_inode\":\"%s\",\"trial\":\"%s\",\"serial_selector\":\"%s\","
        "\"attempted\":%s,\"write_return\":%zd,\"write_errno\":%d,\"before\":%s,\"after\":%s,"
        "\"runtime_pm_before\":\"%s\",\"runtime_pm_after\":\"%s\",\"samples\":%u,"
        "\"counter_source\":\"monitor-context-disjoint-query\",\"monitor_contexts_created\":%u,"
        "\"monitor_setup_attempted\":%s,\"monitor_closed\":%s,\"monitor_close_errno\":%d,"
        "\"reset_status_checked\":%s,\"reset_status_available\":%s,\"retirement_known\":false,\"kernel_syscall_may_block\":true}\n",
        success ? "true" : "false", out.phase, error, in.pid, in.birth, in.boot, in.inode, in.trial, in.serial,
        out.attempted ? "true" : "false", out.written, out.write_error, before, after, out.pm_before, out.pm_after, out.samples,
        out.monitor_contexts_created, out.monitor_setup_attempted ? "true" : "false", out.monitor_closed ? "true" : "false", out.monitor_close_error,
        in.reset_status_checked ? "true" : "false", in.reset_status_available ? "true" : "false");
    if (fflush(stdout) || ferror(stdout)) return 1;
    return success ? 0 : 1;
}
