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
 * Control-only, sealed DIAGNOSTIC cohort. No Mali FD/context, EGL, GL or jobs.
 * ROOT WORK PID BIRTH BOOT MODULE_INODE TRIAL SERIAL BUDGET_MS (1..10000).
 * Link the existing GLib checksum API, not a Mali DSO. Parent verifies the
 * runtime JSON descriptor, ABI, measured device/boot and consumer ownership;
 * this actor hashes the actual sealed owner receipt/ELF, source manifest and
 * live module notes. SERIAL is an allowlist selector, not hardware measurement.
 *
 * Source-bound patches 0039/0040: ONE write("1\n") to reset_fault itself starts
 * reset and waits for its result. Expected -1/EIO is not retirement. Initial
 * fault/status must be 0/0, then consumed fault=2 and status=2 (failed-retained)
 * or 3 (failed-retired). Only 2/3 is observation success. NEVER write reset,
 * re-arm, retry a write, release resources, unload, reboot or kill a process.
 *
 * Debugfs FDs pin driver code and can prevent unload. Keep the pair only for
 * bounded observation, then close BOTH exactly once, even after errors. There
 * is no release ACK until actual actor exit/control closure AND all consumers'
 * real kernel closure and the native owner's independent return checks. A
 * retirement snapshot never grants storage release authorization.
 * Status 3 is published BEFORE the reset worker's final module_put; it is not
 * evidence that all module references have already gone away.
 * DEFINE_DEBUGFS_ATTRIBUTE uses no_llseek. Only ESPIPE permits a fresh same-
 * inode open before closing the old FD, while the peer control FD stays held.
 *
 * Deadlines/sample/read caps bound userspace only. Kernel open/read/write/seek/
 * close may block indefinitely; stderr write-enter/close-enter are NOT ACKs.
 * Post-fault owner ready/removing/complete states are allowed, never a new
 * owner/session/cohort. Do not demand ready or live sysfs after control close.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <glib.h>
#include <inttypes.h>
#include <limits.h>
#include <linux/magic.h>
#include <poll.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/utsname.h>
#include <sys/vfs.h>
#include <time.h>
#include <unistd.h>

static const char policy[] = "stock-owned-diagnostic-fault-v1\n";
static const char *const modules[] = {"pen_gpu_power", "pen_gpu_platform", "bifrost_kbase"};
static const char *const hashes[] = {
    "fca8cae862dc1992a3b9e9dd4102f6210bc87283ef71ddd63b8157d22f8fdd31",
    "f0b1d53bb1fffc14ba80dc3e8c860f8a84ead7ee2bbc5a2c94d39387e0d7562a",
    "e9c380d4a8ae88b5547a5a37af2aaf7690b3ca513912ef0f6619a230a3a1f4b3"};
static const char *const notes[] = {
    "091df77898116b3cb0d097a2e238bfc5c966828ecc26afb23156f2b60dcbb3cc",
    "eb39c69fbb5b217e0fb9530c022aaa5d127b72eb0b6d59b0d99c9a179e79eaa5",
    "3c7c1887bd337581d90dba8cec6facc4ee3284628bc273d534b85537bab6ac65"};
static const char source_sha[] = "5dd3af9cb6f33f9ff791e26709c87eb462979c8878b0e3de76d8715cd1e1127d";
static const char owner_sha[] = "3879820347f18f40b752fa4d1e7088cde6bf4a4780863aed60adbf9c65c0ccb0";
static const char receipt_sha[] = "953790d3876e46b84cf4483f515f6a8908d0acc2ac4fe8e3017374357e99b97a";
static const char fault_path[] = "/sys/kernel/debug/mali0/reset_fault";
static const char status_path[] = "/sys/kernel/debug/mali0/reset_status";

struct inputs {
    const char *root, *work, *pid, *birth, *boot, *inode, *trial, *serial;
    uint64_t budget, began;
    char session[33], generation[11], owned[3][256];
    struct stat module_info[3];
    bool released[3], stopping;
};
struct result {
    const char *phase;
    int initial_fault, initial_status, fault, status, write_error, close_error;
    int fault_fd, status_fd;
    struct stat fault_info, status_info;
    ssize_t written;
    unsigned samples, opened, close_attempts, closed;
    bool attempted, retirement, reopening;
};

static bool decimal(const char *value, uint64_t *number)
{
    if (!value || !*value || (value[0] == '0' && value[1])) return false;
    for (const char *p = value; *p; ++p) if (*p < '0' || *p > '9') return false;
    errno = 0;
    char *end;
    *number = strtoull(value, &end, 10);
    return !errno && !*end;
}

static bool hex(const char *value, size_t length)
{
    return strlen(value) == length && strspn(value, "0123456789abcdef") == length;
}

static bool uuid(const char *value)
{
    if (strlen(value) != 36) return false;
    for (unsigned i = 0; i < 36; ++i) {
        if (i == 8 || i == 13 || i == 18 || i == 23) { if (value[i] != '-') return false; }
        else if (!strchr("0123456789abcdef", value[i])) return false;
    }
    return true;
}

static bool absolute(const char *path)
{
    size_t length = strlen(path);
    if (length < 2 || length > PATH_MAX - 128 || path[0] != '/' || path[length - 1] == '/' ||
        strspn(path, "/abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-") != length) return false;
    for (const char *at = path + 1; *at;) {
        size_t size = strcspn(at, "/");
        if (!size || (size == 1 && *at == '.') || (size == 2 && !strncmp(at, "..", 2))) return false;
        at += size;
        if (*at) ++at;
    }
    return true;
}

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
    int error = errno;
    if (close(fd)) { if (ok) error = errno; ok = false; }
    errno = error;
    return ok;
}

static unsigned char *file_data(const char *path, size_t limit, size_t *size, bool secure, mode_t mode)
{
    *size = 0;
    int fd = secure ? open_absolute(path, O_RDONLY | O_NONBLOCK) : open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) return NULL;
    struct stat st;
    bool ok = !fstat(fd, &st);
    if (ok && (!S_ISREG(st.st_mode) || st.st_uid != 0 || (st.st_mode & 0022) ||
        (mode && (st.st_mode & 07777) != mode))) { errno = EPERM; ok = false; }
    unsigned char *bytes = ok ? malloc(limit + 1) : NULL;
    if (ok && !bytes) { errno = ENOMEM; ok = false; }
    bool ended = false;
    for (size_t n = 0; ok && n < limit / 4096 + 16 && *size <= limit; ++n) {
        size_t remaining = limit + 1 - *size;
        ssize_t count = read(fd, bytes + *size, remaining < 4096 ? remaining : 4096);
        if (count < 0) { ok = false; break; }
        if (!count) { ended = true; break; }
        *size += (size_t)count;
    }
    if (ok && (!ended || !*size || *size > limit)) { errno = EOVERFLOW; ok = false; }
    int error = errno;
    if (close(fd)) { if (ok) error = errno; ok = false; }
    if (!ok) { free(bytes); bytes = NULL; }
    else bytes[*size] = 0;
    errno = error;
    return bytes;
}

static bool text_file(const char *path, char *data, size_t capacity, bool secure, mode_t mode)
{
    size_t size;
    unsigned char *bytes = file_data(path, capacity - 1, &size, secure, mode);
    if (!bytes) return false;
    bool ok = !memchr(bytes, 0, size);
    if (ok) memcpy(data, bytes, size + 1);
    else errno = EPROTO;
    free(bytes);
    return ok;
}

static bool equals(const char *path, const char *expected, bool secure, mode_t mode)
{
    char data[4096];
    if (!text_file(path, data, sizeof(data), secure, mode)) return false;
    if (strcmp(data, expected)) { errno = ESTALE; return false; }
    return true;
}

static bool hash_file(const char *path, const char *expected, size_t limit)
{
    size_t size;
    unsigned char *bytes = file_data(path, limit, &size, true, 0);
    if (!bytes) return false;
    gchar *digest = g_compute_checksum_for_data(G_CHECKSUM_SHA256, bytes, size);
    bool ok = digest && !strcmp(digest, expected);
    g_free(digest);free(bytes);
    if (!ok) errno = EKEYREJECTED;
    return ok;
}

static bool owner_process(const struct inputs *in, bool absent_ok)
{
    char path[PATH_MAX], data[4096], expected[PATH_MAX];
    snprintf(path, sizeof(path), "/proc/%s/exe", in->pid);
    ssize_t length = readlink(path, data, sizeof(data) - 1);
    if (length < 0) return absent_ok && errno == ENOENT;
    data[length] = 0;
    snprintf(expected, sizeof(expected), "%s/libexec/pen-gpu-owner", in->root);
    if (length == (ssize_t)sizeof(data) - 1 || strcmp(data, expected)) { errno = ESTALE; return false; }
    snprintf(path, sizeof(path), "/proc/%s/stat", in->pid);
    if (!text_file(path, data, sizeof(data), false, 0)) return absent_ok && errno == ENOENT;
    snprintf(expected, sizeof(expected), "%s (", in->pid);
    char *end = strrchr(data, ')');
    if (strncmp(data, expected, strlen(expected)) || !end || end[1] != ' ') { errno = EPROTO; return false; }
    char *context, *field = strtok_r(end + 2, " \n", &context);
    if (!field || strlen(field) != 1 || !strchr("RSDI", field[0])) { errno = ESTALE; return false; }
    for (unsigned i = 4; field && i <= 22; ++i) field = strtok_r(NULL, " \n", &context);
    if (!field || strcmp(field, in->birth)) { errno = ESTALE; return false; }
    return true;
}

static bool journal(struct inputs *in, bool before)
{
    static const char *const keys[] = {"version", "boot", "session", "generation", "pid", "birth", "trial",
        "phase", "operation", "borrowed", "uncertain", "reason", "module0", "module1", "module2"};
    char path[PATH_MAX], data[4096], *value[15];
    snprintf(path, sizeof(path), "%s/gpu-owner-state", in->work);
    if (!text_file(path, data, sizeof(data), true, 0600)) return false;
    if (strncmp(data, "[owner]\n", 8)) { errno = EPROTO; return false; }
    char *at = data + 8;
    for (unsigned i = 0; i < 15; ++i) {
        size_t size = strlen(keys[i]);
        if (strncmp(at, keys[i], size) || at[size] != '=') { errno = EPROTO; return false; }
        value[i] = at + size + 1;
        char *end = strchr(value[i], '\n');
        if (!end) { errno = EPROTO; return false; }
        *end = 0;at = end + 1;
    }
    uint64_t generation, operation;
    bool ready = !strcmp(value[7], "ready"), complete = !strcmp(value[7], "complete");
    bool removing = !strcmp(value[7], "removing");
    if (*at || strcmp(value[0], "1") || strcmp(value[1], in->boot) || !hex(value[2], 32) ||
        !decimal(value[3], &generation) || !generation || generation > UINT_MAX ||
        strcmp(value[4], in->pid) || strcmp(value[5], in->birth) || strcmp(value[6], in->trial) ||
        strcmp(value[9], "0") || strcmp(value[10], "0") ||
        (in->session[0] && (strcmp(in->session, value[2]) || strcmp(in->generation, value[3]))) ||
        (before && (!ready || strcmp(value[8], "-1") || strcmp(value[10], "0") || strcmp(value[11], "stock-admitted"))) ||
        (!before && (!ready && !complete && !removing)) ||
        (!before && in->stopping && ready) ||
        (!before && strcmp(value[8], "-1") && (!removing || !decimal(value[8], &operation) || operation > 2))) {
        errno = ESTALE;return false;
    }
    for (unsigned i = 0; i < 3; ++i) {
        if (before) {
            struct stat st;
            snprintf(path, sizeof(path), "/sys/module/%s", modules[i]);
            if (lstat(path, &st)) return false;
            in->module_info[i] = st;
            snprintf(in->owned[i], sizeof(in->owned[i]), "%s:%" PRIu64 ":%" PRIu64 ":%s", hashes[i],
                (uint64_t)st.st_dev, (uint64_t)st.st_ino, notes[i]);
            uint64_t inode;
            if (!S_ISDIR(st.st_mode) || strcmp(value[12 + i], in->owned[i]) ||
                (i == 2 && (!decimal(in->inode, &inode) || inode != st.st_ino))) { errno = ESTALE;return false; }
            snprintf(path, sizeof(path), "/sys/module/%s/notes/.note.gnu.build-id", modules[i]);
            if (!hash_file(path, notes[i], 256)) return false;
            snprintf(path, sizeof(path), "/sys/module/%s/initstate", modules[i]);
            if (!equals(path, "live\n", false, 0)) return false;
        } else if (!strcmp(value[12 + i], hashes[i]) && !ready) in->released[i] = true;
        else if (in->released[i] || strcmp(value[12 + i], in->owned[i])) { errno = ESTALE;return false; }
        if (!before) {
            struct stat st;
            snprintf(path, sizeof(path), "/sys/module/%s", modules[i]);
            if (!lstat(path, &st)) {
                if (in->released[i] || !S_ISDIR(st.st_mode) || st.st_dev != in->module_info[i].st_dev ||
                    st.st_ino != in->module_info[i].st_ino) { errno = ESTALE;return false; }
            } else if (errno != ENOENT || (!in->released[i] && !removing)) return false;
            if (complete && !in->released[i]) { errno = ESTALE;return false; }
        }
    }
    if (!before && !ready) in->stopping = true;
    strcpy(in->session, value[2]);strcpy(in->generation, value[3]);
    snprintf(path, sizeof(path), "%s/browser-session", in->work);
    if (!equals(path, in->session, true, 0600)) return false;
    if (before) {
        char ready_text[128];
        snprintf(ready_text, sizeof(ready_text), "%s\n%s\n%s\ngpu", in->session, in->generation, in->pid);
        snprintf(path, sizeof(path), "%s/gpu-owner-ready", in->work);
        if (!equals(path, ready_text, true, 0600)) return false;
    }
    return owner_process(in, !before && complete);
}

static bool identity(struct inputs *in, bool before)
{
    struct utsname info;
    if (geteuid() != 0 || uname(&info) || strcmp(info.machine, "aarch64") || strcmp(info.release, "5.10.160")) { errno = EPERM;return false; }
    char expected[128];
    snprintf(expected, sizeof(expected), "%s\n", in->boot);
    if (!equals("/proc/sys/kernel/random/boot_id", expected, false, 0) || !journal(in, before)) return false;
    if (!before) return true;
    snprintf(expected, sizeof(expected), "pen-mali-%s\n", in->trial);
    return equals("/sys/bus/platform/devices/ff320000.gpu/driver_override", expected, false, 0);
}

static bool bundle(const struct inputs *in)
{
    char path[PATH_MAX];
    snprintf(path, sizeof(path), "%s/gpu-kernel-policy", in->root);
    if (!equals(path, policy, true, 0)) return false;
    snprintf(path, sizeof(path), "%s/gpu-owner-protocol", in->root);
    if (!equals(path, "native-v1\n", true, 0)) return false;
    snprintf(path, sizeof(path), "%s/share/licenses/pen-gpu-kernel/SOURCE-MANIFEST.json", in->root);
    if (!hash_file(path, source_sha, 131072)) return false;
    snprintf(path, sizeof(path), "%s/share/licenses/pen-gpu-kernel/OWNER-BUILD.json", in->root);
    if (!hash_file(path, receipt_sha, 8192)) return false;
    snprintf(path, sizeof(path), "%s/libexec/pen-gpu-owner", in->root);
    return hash_file(path, owner_sha, 1048576);
}

static bool now_ms(uint64_t *value)
{
    struct timespec stamp;
    if (clock_gettime(CLOCK_MONOTONIC, &stamp)) return false;
    if (stamp.tv_sec < 0 || stamp.tv_nsec < 0 || stamp.tv_nsec >= 1000000000L || (uint64_t)stamp.tv_sec > UINT64_MAX / 1000 - 1) { errno = EPROTO;return false; }
    *value = (uint64_t)stamp.tv_sec * 1000 + (uint64_t)stamp.tv_nsec / 1000000;
    return true;
}

static bool within(const struct inputs *in)
{
    uint64_t now;
    if (!now_ms(&now)) return false;
    if (now < in->began || now - in->began >= in->budget) { errno = ETIMEDOUT;return false; }
    return true;
}

static bool close_control(int *handle, struct result *out)
{
    int fd = *handle;*handle = -1;
    if (fd < 0) return true;
    ++out->close_attempts;
    if (!close(fd)) { ++out->closed;return true; }
    if (!out->close_error) out->close_error = errno;
    return false;
}

static bool control(const char *path, int flags, mode_t mode, struct stat *info, int *handle, struct result *out)
{
    if (out->opened >= 2048) { errno = EOVERFLOW;return false; }
    int fd = *handle = open_absolute(path, flags);
    if (fd < 0) return false;
    ++out->opened;
    struct statfs fs;
    bool ok = !fstat(fd, info);
    if (ok && (!S_ISREG(info->st_mode) || info->st_uid != 0 || (info->st_mode & 07777) != mode)) { errno = EPERM;ok = false; }
    if (ok) ok = !fstatfs(fd, &fs);
    if (ok && fs.f_type != DEBUGFS_MAGIC) { errno = EPERM;ok = false; }
    return ok;
}

static bool rewind_control(struct result *out, bool fault)
{
    int *handle = fault ? &out->fault_fd : &out->status_fd;
    int peer = fault ? out->status_fd : out->fault_fd;
    off_t offset = lseek(*handle, 0, SEEK_SET);
    if (offset == 0) return true;
    if (offset != (off_t)-1) { errno = EPROTO;return false; }
    if (errno != ESPIPE) return false;
    if (peer < 0) { errno = ESTALE;return false; }
    if (!out->reopening) {
        fprintf(stderr, "FAULT_CONTROL reopen-enter: ESPIPE; same-inode replacement with peer pin held; kernel open/close may block\n");
        out->reopening = true;
        if (fflush(stderr)) return false;
    }
    const struct stat *original = fault ? &out->fault_info : &out->status_info;
    struct stat fresh_info;
    int fresh = -1;
    bool ok = control(fault ? fault_path : status_path, fault ? O_RDWR : O_RDONLY,
        fault ? 0600 : 0400, &fresh_info, &fresh, out);
    if (ok && (fresh_info.st_dev != original->st_dev || fresh_info.st_ino != original->st_ino)) { errno = ESTALE;ok = false; }
    if (!ok) {
        int error = errno;
        close_control(&fresh, out);
        errno = error;
        return false;
    }
    int old = *handle;
    *handle = fresh;
    return close_control(&old, out);
}

static bool value(struct result *out, bool fault, int *number)
{
    if (!rewind_control(out, fault)) return false;
    char bytes[8];
    ssize_t count = read(fault ? out->fault_fd : out->status_fd, bytes, sizeof(bytes));
    if (count < 0) return false;
    if (count != 2 || bytes[1] != '\n' || bytes[0] < '0' || bytes[0] > '3') { errno = EPROTO;return false; }
    *number = bytes[0] - '0';
    return true;
}

static bool pair(struct result *out)
{
    return value(out, true, &out->fault) && value(out, false, &out->status);
}

static bool current_controls(const struct result *out)
{
    struct stat a, b;
    if (lstat(fault_path, &a) || lstat(status_path, &b)) return false;
    if (a.st_dev != out->fault_info.st_dev || a.st_ino != out->fault_info.st_ino ||
        b.st_dev != out->status_info.st_dev || b.st_ino != out->status_info.st_ino ||
        !S_ISREG(a.st_mode) || !S_ISREG(b.st_mode) || a.st_uid != 0 || b.st_uid != 0 ||
        (a.st_mode & 07777) != 0600 || (b.st_mode & 07777) != 0400 || a.st_dev != b.st_dev) { errno = ESTALE;return false; }
    return true;
}

static bool run(struct inputs *in, struct result *out)
{
    out->phase = "preflight";
    if (!now_ms(&in->began) || !safe_directory(in->root) || !safe_directory(in->work) || !bundle(in) || !identity(in, true)) return false;
    out->phase = "control-open";
    if (!control(fault_path, O_RDWR, 0600, &out->fault_info, &out->fault_fd, out)) return false;
    if (!control(status_path, O_RDONLY, 0400, &out->status_info, &out->status_fd, out)) return false;
    out->phase = "initial";
    if (!pair(out)) return false;
    out->initial_fault = out->fault;out->initial_status = out->status;
    if (out->fault || out->status) { errno = EBUSY;return false; }
    out->phase = "before-write";
    if (!bundle(in) || !identity(in, true) || !current_controls(out) || !pair(out) || !within(in)) return false;
    if (out->fault || out->status) { errno = EBUSY;return false; }
    if (!rewind_control(out, true)) return false;
    fprintf(stderr, "FAULT_CONTROL write-enter: one reset_fault write starts reset; kernel syscall may block; no retry\n");
    if (fflush(stderr)) return false;
    out->attempted = true;
    errno = 0;
    out->written = write(out->fault_fd, "1\n", 2);
    out->write_error = out->written < 0 ? errno : 0;
    bool expected = out->written == -1 && out->write_error == EIO;
    out->phase = expected ? "observe" : "unexpected-write-result";
    for (unsigned n = 0; n < 501; ++n) {
        ++out->samples;
        if (!pair(out)) return false;
        if (out->fault == 2 && out->status == 3) out->retirement = true;
        /* No optional IO after status 3 while debugfs pins remain held. */
        if (out->status == 3) {
            if (!expected || !out->retirement) { errno = out->write_error && !expected ? out->write_error : EPROTO;return false; }
            out->phase = "retirement-observed";return true;
        }
        if (!expected) { errno = out->write_error ? out->write_error : EPROTO;return false; }
        if (!within(in)) return false;
        if (out->fault != 2 || (out->status != 2 && out->status != 3)) { errno = EPROTO;return false; }
        if (!identity(in, false)) return false;
        if (n == 500) break;
        if (poll(NULL, 0, 20) < 0 && errno != EINTR) return false;
    }
    errno = ETIMEDOUT;
    return false;
}

static bool close_controls(struct result *out)
{
    bool ok = true;
    if (out->status_fd >= 0 || out->fault_fd >= 0) {
        fprintf(stderr, "FAULT_CONTROL close-enter: drop diagnostic FD pins; kernel close may block; not a release ACK\n");
        if (fflush(stderr)) ok = false;
    }
    int *fds[] = {&out->status_fd, &out->fault_fd};
    for (unsigned i = 0; i < 2; ++i) {
        if (!close_control(fds[i], out)) ok = false;
    }
    return ok && out->closed == out->opened;
}

int main(int argc, char **argv)
{
    uint64_t pid, birth, inode, budget;
    struct inputs in = {.root = "", .work = "", .pid = "", .birth = "", .boot = "", .inode = "", .trial = "", .serial = ""};
    struct result out = {.phase = "arguments", .initial_fault = -1, .initial_status = -1,
        .fault = -1, .status = -1, .fault_fd = -1, .status_fd = -1, .written = -1};
    bool valid = argc == 10 && absolute(argv[1]) && absolute(argv[2]) && decimal(argv[3], &pid) && pid > 1 && pid <= INT_MAX &&
        decimal(argv[4], &birth) && birth && uuid(argv[5]) && decimal(argv[6], &inode) && inode && hex(argv[7], 16) &&
        (!strcmp(argv[8], "MEB0400008900794") || !strcmp(argv[8], "MEA2300009007113")) && decimal(argv[9], &budget) && budget && budget <= 10000;
    if (valid) in = (struct inputs){.root = argv[1], .work = argv[2], .pid = argv[3], .birth = argv[4], .boot = argv[5],
        .inode = argv[6], .trial = argv[7], .serial = argv[8], .budget = budget};
    else fprintf(stderr, "usage: pen-gpu-fault-control ROOT WORK PID BIRTH BOOT MODULE_INODE TRIAL SERIAL BUDGET_MS\n");
    errno = 0;
    bool success = valid && run(&in, &out);
    int error = !valid ? EINVAL : success ? 0 : errno ? errno : EIO;
    bool closed = close_controls(&out);
    if (success && !closed) { success = false;error = out.close_error ? out.close_error : EIO;out.phase = "control-close-error"; }
    if (success) {
        bool matched = false;
        /* A pre-exit journal snapshot can race real reverse removal. Only
         * ENOENT warrants a fresh record; never relax a mismatched identity. */
        for (unsigned n = 0; n < 3; ++n) {
            if (!within(&in)) break;
            if (identity(&in, false)) { matched = within(&in);break; }
            if (errno != ENOENT) break;
        }
        if (!matched) { success = false;error = errno ? errno : ESTALE;out.phase = "after-control-close"; }
    }
    if (success) out.phase = "complete";
    printf("{\"kind\":\"diagnostic-gpu-fault-control-v1\",\"success\":%s,\"phase\":\"%s\",\"errno\":%d,"
        "\"owner_pid\":%s,\"owner_birth\":\"%s\",\"boot\":\"%s\",\"module_inode\":\"%s\",\"trial\":\"%s\",\"serial_selector\":\"%s\","
        "\"session\":\"%s\",\"generation\":\"%s\",\"attempted\":%s,\"write_return\":%zd,\"write_errno\":%d,"
        "\"initial_fault\":%d,\"initial_status\":%d,\"fault\":%d,\"status\":%d,\"samples\":%u,"
        "\"control_fds_closed\":%s,\"control_fds_opened\":%u,\"control_fds_close_attempts\":%u,\"control_close_errno\":%d,"
        "\"retirement_observed\":%s,\"storage_release_authorized\":false,\"kernel_syscall_may_block\":true,\"contexts_created\":0}\n",
        success ? "true" : "false", out.phase, error, valid ? in.pid : "null", in.birth, in.boot, in.inode, in.trial, in.serial,
        in.session, in.generation, out.attempted ? "true" : "false", out.written, out.write_error,
        out.initial_fault, out.initial_status, out.fault, out.status, out.samples,
        closed ? "true" : "false", out.opened, out.close_attempts, out.close_error, out.retirement ? "true" : "false");
    if (fflush(stdout) || ferror(stdout)) return 1;
    return !valid ? 2 : success ? 0 : 1;
}
