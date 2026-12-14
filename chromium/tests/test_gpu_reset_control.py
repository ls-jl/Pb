# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute the complete C actor with explicit, fail-closed syscall providers.

No device IO or ARM build. UAPI headers come verbatim from the pinned normal
source kit's Git snapshot, not a handwritten ioctl number or a fake EGL client.
Override PEN_GPU_NORMAL_SOURCE_KIT to the same verified kit at another path.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
import sys

PROJECT = Path(__file__).resolve().parents[2]
ACTOR = PROJECT / 'tools/diagnostics/pen_gpu_reset_control.c'
sys.path.insert(0, str(PROJECT/'chromium'))
from gpu_owner_inputs import source_pins
from native_gpu_reset_control import normal_source_headers
KIT = Path(os.environ['PEN_GPU_NORMAL_SOURCE_KIT']) if os.environ.get('PEN_GPU_NORMAL_SOURCE_KIT') else None
MANIFEST_SHA = source_pins()['manifest_sha256']
REVISION = 'acdf68dc443a7c9a68be769abc6cf4d85617f283'
BOOT = '414fcdfb-9beb-47b1-bbd0-3f6e3d5b3a0c'
ARGS = ['/trial', '/trial/work', '123', '456', BOOT, '103', 'a' * 16,
        'MEB0400008900794', '1000']
WRAPS = ('open', 'openat', 'close', 'read', 'write', 'fstat', 'fstatfs', 'lstat',
         'readlink', 'ioctl', 'clock_gettime', 'poll', 'geteuid', 'uname')

BOUNDARY = r'''
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <limits.h>
#include <linux/magic.h>
#include <mali_kbase_ioctl.h>
#include <mali_base_common_kernel.h>
#include <poll.h>
#include <stdarg.h>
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

static const char *hashes[] = {@HASHES@};
static const char *notes[] = {@NOTES@};
static const char *modules[] = {"pen_gpu_power", "pen_gpu_platform", "bifrost_kbase"};
static const char boot[] = "414fcdfb-9beb-47b1-bbd0-3f6e3d5b3a0c";
static const char trial[] = "aaaaaaaaaaaaaaaa";
static const char session[] = "11111111111111111111111111111111";
static struct { bool used; char path[PATH_MAX]; size_t offset; } files[128];
static unsigned writes, queries, polls, stat_reads, opens, status_reads;
static unsigned versions, setups, monitor_closes;
static bool monitor_opened;
static uint64_t milliseconds = 1000;
static bool is(const char *name) { const char *value = getenv("RESET_CASE"); return value && !strcmp(value, name); }

static void unexpected(const char *message, const char *path)
{
    fprintf(stderr, "UNEXPECTED boundary %s: %s\n", message, path ? path : "");
    abort();
}

static bool directory(const char *path)
{
    const char *allowed[] = {"/", "/trial", "/trial/work", "/sys", "/sys/kernel",
        "/sys/kernel/debug", "/sys/kernel/debug/mali0"};
    for (unsigned i = 0; i < sizeof(allowed) / sizeof(allowed[0]); ++i)
        if (!strcmp(path, allowed[i])) return true;
    return false;
}

static size_t contents(const char *path, char data[8192])
{
    if (!strcmp(path, "/trial/gpu-kernel-policy"))
        return (size_t)sprintf(data, "%s\n", is("diagnostic_policy") ? "stock-owned-diagnostic-fault-v1" : "stock-owned-development-v1");
    if (!strcmp(path, "/trial/gpu-owner-protocol")) return (size_t)sprintf(data, "native-v1\n");
    if (!strcmp(path, "/trial/work/browser-session")) return (size_t)sprintf(data, "%s", is("session") ? "bad" : session);
    if (!strcmp(path, "/trial/work/gpu-owner-ready"))
        return (size_t)sprintf(data, "%s\n7\n123\n%s", session, is("ready") ? "cpu-fallback" : "gpu");
    if (!strcmp(path, "/proc/sys/kernel/random/boot_id"))
        return (size_t)sprintf(data, "%s\n", is("boot") ? "00000000-0000-0000-0000-000000000000" : boot);
    if (!strcmp(path, "/proc/123/stat")) {
        size_t at = (size_t)sprintf(data, "123 (name with ) spaces) %c", is("zombie") ? 'Z' : 'S');
        for (unsigned i = 4; i < 22; ++i) at += (size_t)sprintf(data + at, " 0");
        return at + (size_t)sprintf(data + at, " %s 0\n",
            is("birth") || (is("identity_before_write") && stat_reads >= 4) ||
            (is("identity_after_write") && writes) ? "457" : "456");
    }
    if (!strcmp(path, "/trial/work/gpu-owner-state")) {
        size_t at = (size_t)sprintf(data,
            "[owner]\nversion=1\nboot=%s\nsession=%s\ngeneration=7\npid=123\nbirth=456\ntrial=%s\n"
            "phase=%s\noperation=-1\nborrowed=%d\nuncertain=%d\nreason=stock-admitted\n",
            boot, session, trial, is("retained") ? "retained" : "ready", is("borrowed"), is("uncertain"));
        for (unsigned i = 0; i < 3; ++i)
            at += (size_t)sprintf(data + at, "module%u=%s:7:%u:%s\n", i,
                is("module_hash") ? notes[i] : hashes[i], 101 + i,
                is("module_note") ? hashes[i] : notes[i]);
        if (is("journal_duplicate")) at += (size_t)sprintf(data + at, "phase=ready\n");
        if (is("journal_truncated")) --at;
        if (is("journal_nul")) data[at / 2] = 0;
        return at;
    }
    if (!strcmp(path, "/sys/bus/platform/devices/ff320000.gpu/driver_override"))
        return (size_t)sprintf(data, "pen-mali-%s\n", is("override") ? "bbbbbbbbbbbbbbbb" : trial);
    if (!strcmp(path, "/sys/bus/platform/devices/ff320000.gpu/power/runtime_status")) {
        const char *pm = "active";
        if (is("pm_bad") || (is("pm_bad_after") && writes)) pm = "unknown";
        if (is("pm_suspended") || (is("pm_suspended_after") && writes)) pm = "suspended";
        if (is("pm_transition") && writes && polls < 2) pm = "resuming";
        return (size_t)sprintf(data, "%s\n", pm);
    }
    for (unsigned i = 0; i < 3; ++i) {
        char expected[128];
        snprintf(expected, sizeof(expected), "/sys/module/%s/initstate", modules[i]);
        if (!strcmp(path, expected)) return (size_t)sprintf(data, "%s\n", is("module_going") ? "going" : "live");
    }
    if (!strcmp(path, "/sys/kernel/debug/mali0/reset_status")) {
        ++status_reads;
        return (size_t)sprintf(data, "3\n");
    }
    unexpected("read path", path);
    return 0;
}

static int opened(const char *path, int flags)
{
    ++opens;
    assert((flags & (O_CLOEXEC | O_NOFOLLOW)) == (O_CLOEXEC | O_NOFOLLOW));
    if (!strcmp(path, "/dev/mali0")) {
        assert((flags & O_ACCMODE) == O_RDWR && !monitor_opened);
        if (is("monitor_open")) { errno = EACCES; return -1; }
        monitor_opened = true;
        return 8;
    }
    if (!strcmp(path, "/sys/kernel/debug/mali0/reset_status") && !is("status_present")) {
        errno = is("status_eacces") ? EACCES : ENOENT;
        return -1;
    }
    if ((is("root_symlink") && !strcmp(path, "/trial")) ||
        (is("reset_parent_symlink") && !strcmp(path, "/sys/kernel/debug/mali0"))) { errno = ELOOP; return -1; }
    if (is("reset_open") && !strcmp(path, "/sys/kernel/debug/mali0/reset")) { errno = EACCES; return -1; }
    bool reset = !strcmp(path, "/sys/kernel/debug/mali0/reset");
    if (reset) assert((flags & O_ACCMODE) == O_WRONLY);
    else assert((flags & O_ACCMODE) == O_RDONLY);
    if (flags & O_DIRECTORY) assert(directory(path));
    else if (!reset && strcmp(path, "/sys/kernel/debug/mali0/reset_status")) { char bytes[8192]; (void)contents(path, bytes); }
    for (unsigned i = 0; i < 128; ++i) {
        if (files[i].used) continue;
        files[i].used = true; files[i].offset = 0;
        assert(strlen(path) < sizeof(files[i].path));
        strcpy(files[i].path, path);
        return (int)i + 100;
    }
    unexpected("FD limit", path);
    return -1;
}

static unsigned slot(int fd)
{
    assert(fd >= 100 && fd < 228 && files[fd - 100].used);
    return (unsigned)(fd - 100);
}
int __wrap_open(const char *path, int flags, ...) { return opened(path, flags); }
int __wrap_openat(int directory_fd, const char *part, int flags, ...)
{
    unsigned i = slot(directory_fd);
    assert(!strchr(part, '/') && strcmp(part, ".") && strcmp(part, ".."));
    char path[PATH_MAX];
    int length = snprintf(path, sizeof(path), "%s%s%s", files[i].path,
        !strcmp(files[i].path, "/") ? "" : "/", part);
    assert(length > 0 && (size_t)length < sizeof(path));
    return opened(path, flags);
}
int __wrap_close(int fd)
{
    if (fd == 8) {
        assert(monitor_opened && !monitor_closes);
        monitor_opened = false; ++monitor_closes;
        if (is("monitor_close")) { errno = EIO; return -1; }
        return 0;
    }
    unsigned i = slot(fd);
    bool fail = is("reset_close") && writes && !strcmp(files[i].path, "/sys/kernel/debug/mali0/reset");
    files[i].used = false;
    if (fail) { errno = EIO; return -1; }
    return 0;
}
ssize_t __wrap_read(int fd, void *buffer, size_t size)
{
    unsigned i = slot(fd);
    if (is("read_error")) { errno = EIO; return -1; }
    if (is("read_eintr")) { errno = EINTR; return -1; }
    if (!files[i].offset && !strcmp(files[i].path, "/proc/123/stat")) ++stat_reads;
    char data[8192];
    size_t length = contents(files[i].path, data);
    assert(files[i].offset <= length);
    size_t count = length - files[i].offset;
    if (count > size) count = size;
    if (is("read_fragments") && count > 256) count = 256;
    if (is("read_dribble") && count > 1) count = 1;
    memcpy(buffer, data + files[i].offset, count);
    files[i].offset += count;
    return (ssize_t)count;
}
ssize_t __wrap_write(int fd, const void *buffer, size_t size)
{
    unsigned i = slot(fd);
    assert(!strcmp(files[i].path, "/sys/kernel/debug/mali0/reset"));
    assert(size == 2 && !memcmp(buffer, "1\n", 2) && !writes);
    ++writes;
    if (is("write_short")) return 1;
    if (is("write_zero")) return 0;
    if (is("write_eio") || is("write_eintr")) { errno = is("write_eio") ? EIO : EINTR; return -1; }
    if (is("write_slow")) milliseconds += 1001;
    return 2;
}
int __wrap_fstat(int fd, struct stat *st)
{
    memset(st, 0, sizeof(*st));
    st->st_uid = 0;
    if (fd == 8) {
        assert(monitor_opened);
        st->st_mode = is("fd_regular") ? S_IFREG | 0600 : S_IFCHR | 0600;
        st->st_dev = 1; st->st_ino = is("fd_inode") ? 501 : 500; st->st_rdev = is("fd_device") ? 223 : 222;
        if (is("fd_closed")) { errno = EBADF; return -1; }
        return 0;
    }
    unsigned i = slot(fd);
    bool reset = !strcmp(files[i].path, "/sys/kernel/debug/mali0/reset");
    st->st_mode = directory(files[i].path) ? S_IFDIR | 0700 : S_IFREG | (reset ? 0644 : 0400);
    if (reset && is("reset_mode")) st->st_mode |= 0020;
    if (reset && is("reset_type")) st->st_mode = S_IFCHR | 0644;
    if (reset && is("reset_uid")) st->st_uid = 1;
    if (is("unsafe_work") && !strcmp(files[i].path, "/trial/work")) st->st_mode |= 0002;
    if (is("unsafe_journal") && !strcmp(files[i].path, "/trial/work/gpu-owner-state")) st->st_mode |= 0020;
    return 0;
}
int __wrap_lstat(const char *path, struct stat *st)
{
    memset(st, 0, sizeof(*st));
    if (!strcmp(path, "/dev/mali0")) {
        st->st_mode = S_IFCHR | 0600; st->st_dev = 1; st->st_ino = 500; st->st_rdev = 222;
        if (is("node_symlink")) st->st_mode = S_IFLNK | 0777;
        return 0;
    }
    for (unsigned i = 0; i < 3; ++i) {
        char expected[128];
        snprintf(expected, sizeof(expected), "/sys/module/%s", modules[i]);
        if (strcmp(path, expected)) continue;
        st->st_mode = S_IFDIR | 0755; st->st_dev = 7; st->st_ino = 101 + i;
        if (is("module_inode")) ++st->st_ino;
        return 0;
    }
    unexpected("lstat path", path);
    return -1;
}
int __wrap_fstatfs(int fd, struct statfs *fs)
{
    unsigned i = slot(fd);
    assert(!strcmp(files[i].path, "/sys/kernel/debug/mali0/reset"));
    memset(fs, 0, sizeof(*fs));
    fs->f_type = is("reset_filesystem") ? SYSFS_MAGIC : DEBUGFS_MAGIC;
    return 0;
}
ssize_t __wrap_readlink(const char *path, char *buffer, size_t capacity)
{
    assert(!strcmp(path, "/proc/123/exe"));
    const char *value = is("exe") ? "/trial/libexec/pen-gpu-owner (deleted)" : "/trial/libexec/pen-gpu-owner";
    size_t size = strlen(value);
    assert(size < capacity); memcpy(buffer, value, size);
    return (ssize_t)size;
}
int __wrap_ioctl(int fd, unsigned long request, ...)
{
    assert(fd == 8 && monitor_opened);
    va_list args; va_start(args, request);
    void *argument = va_arg(args, void *);
    va_end(args);
    if (request == KBASE_IOCTL_VERSION_CHECK) {
        assert(!versions && !setups && !queries); ++versions;
        struct kbase_ioctl_version_check *version = argument;
        assert(version->major == 11 && version->minor == 37);
        if (is("version_error")) { errno = EIO; return -1; }
        if (is("version_mismatch")) version->minor = 36;
        return 0;
    }
    if (request == KBASE_IOCTL_SET_FLAGS) {
        assert(versions == 1 && !setups && !queries); ++setups;
        struct kbase_ioctl_set_flags *flags = argument;
        assert(flags->create_flags == BASE_CONTEXT_SYSTEM_MONITOR_SUBMIT_DISABLED);
        if (is("flags_error")) { errno = EIO; return -1; }
        return 0;
    }
    assert(request == KBASE_IOCTL_DISJOINT_QUERY && versions == 1 && setups == 1);
    struct kbase_ioctl_disjoint_query *query = argument;
    ++queries;
    if (is("counter_error") || (is("counter_error_after") && writes)) { errno = EIO; return -1; }
    if (is("counter_bad_return")) return 1;
    query->counter = is("counter_wrap") ? UINT32_MAX : 20;
    if (writes) {
        query->counter = is("counter_decrease") ? 19 : is("counter_huge") ? UINT32_MAX :
            (is("counter_stuck") || is("frozen_clock") || is("poll_error")) ? 20 : is("counter_one") ? 21 :
            (is("counter_delayed") || is("poll_eintr")) && polls < 2 ? 20 + polls : is("busy_counter") ? 27 : 22;
    }
    return 0;
}
int __wrap_clock_gettime(clockid_t clock, struct timespec *stamp)
{
    assert(clock == CLOCK_MONOTONIC);
    if (is("clock_error")) { errno = EIO; return -1; }
    if (!is("frozen_clock")) ++milliseconds;
    stamp->tv_sec = (time_t)(milliseconds / 1000);
    stamp->tv_nsec = (long)(milliseconds % 1000) * 1000000;
    return 0;
}
int __wrap_poll(struct pollfd *fds, nfds_t count, int timeout)
{
    assert(!fds && !count && timeout == 20);
    ++polls;
    if (!is("frozen_clock")) milliseconds += (unsigned)timeout;
    if (is("poll_error")) { errno = EIO; return -1; }
    if (is("poll_eintr")) { errno = EINTR; return -1; }
    return 0;
}
uid_t __wrap_geteuid(void) { return is("uid") ? 1 : 0; }
int __wrap_uname(struct utsname *info)
{
    memset(info, 0, sizeof(*info));
    strcpy(info->machine, is("arch") ? "x86_64" : "aarch64");
    strcpy(info->release, is("kernel") ? "5.10.161" : "5.10.160");
    return 0;
}
__attribute__((destructor)) static void trace(void)
{
    for (unsigned i = 0; i < 128; ++i) assert(!files[i].used);
    assert(!monitor_opened);
    fprintf(stderr, "BOUNDARY {\"writes\":%u,\"queries\":%u,\"polls\":%u,\"opens\":%u,\"status_reads\":%u,"
        "\"versions\":%u,\"setups\":%u,\"monitor_closes\":%u}\n",
        writes, queries, polls, opens, status_reads, versions, setups, monitor_closes);
}
'''


class ResetControl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert KIT is not None, 'Set PEN_GPU_NORMAL_SOURCE_KIT to the reviewed normal source kit'
        manifest_bytes = (KIT / 'SOURCE-MANIFEST.json').read_bytes()
        assert hashlib.sha256(manifest_bytes).hexdigest() == MANIFEST_SHA, 'Not the pinned NORMAL source kit'
        manifest, headers = normal_source_headers(KIT)
        assert manifest['target'] == 'g17-reset-refs' and manifest['diagnostic_only'] is False
        assert manifest['upstream']['revision'] == REVISION
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        for name in ('mali_kbase_ioctl.h', 'jm/mali_kbase_jm_ioctl.h', 'mali_base_common_kernel.h'):
            data = headers[name]
            target = cls.root / name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(data)
        profile = (PROJECT / 'chromium/runtime/pen-gpu-stock-profile.h').read_text()
        pins = re.findall(r'\{"(?:pen_gpu_power|pen_gpu_platform|bifrost_kbase)","([0-9a-f]{64})",\s*"([0-9a-f]{64})"\}', profile)
        assert len(pins) == 3
        cls.pins = pins
        boundary = BOUNDARY.replace('@HASHES@', ','.join(json.dumps(row[0]) for row in pins))
        boundary = boundary.replace('@NOTES@', ','.join(json.dumps(row[1]) for row in pins))
        (cls.root / 'boundary.c').write_text(boundary)
        cls.binary = cls.root / 'control'
        subprocess.run(['cc', '-std=c11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-DMALI_USE_CSF=0',
            '-I' + str(cls.root), str(ACTOR), str(cls.root / 'boundary.c'),
            *('-Wl,--wrap=' + name for name in WRAPS), '-o', str(cls.binary)], check=True, timeout=60)

    def execute(self, case='normal', args=None):
        result = subprocess.run([str(self.binary), *(ARGS if args is None else args)],
            capture_output=True, text=True, timeout=10,
            env=dict(os.environ, RESET_CASE=case, ASAN_OPTIONS='detect_leaks=1:abort_on_error=1',
                     UBSAN_OPTIONS='halt_on_error=1'))
        self.assertIn(result.returncode, (0, 1, 2), result.stdout + result.stderr)
        self.assertNotIn('Sanitizer', result.stderr)
        trace = re.search(r'^BOUNDARY (.+)$', result.stderr, re.M)
        self.assertIsNotNone(trace, result.stderr)
        return result, json.loads(result.stdout) if result.stdout else None, json.loads(trace[1])

    def test_source_binding_and_actual_normal_interface(self):
        actor = ACTOR.read_text()
        for digest, note in self.pins:
            self.assertIn(digest, actor)
            self.assertIn(note, actor)
        # The C source's historical source-kit comment is provenance, not a
        # live pin. Admission above verifies the current kit's full closure.
        self.assertEqual(hashlib.sha256((KIT/'SOURCE-MANIFEST.json').read_bytes()).hexdigest(),
                         source_pins()['manifest_sha256'])
        for number in ('0021', '0038'):
            patch = next((KIT / 'chromium/driver-patches').glob(number + '-*'))
            relative = patch.relative_to(KIT).as_posix()
            self.assertEqual(hashlib.sha256(patch.read_bytes()).hexdigest(), manifest_file(relative)['sha256'])
        self.assertFalse(any((KIT / 'chromium/driver-patches').glob('0039-*')))
        upstream = subprocess.run(['git', '--git-dir=' + str(KIT / 'reference.git'), 'show',
            REVISION + ':drivers/gpu/arm/bifrost/mali_kbase_core_linux.c'], capture_output=True,
            check=True, timeout=30).stdout.decode()
        self.assertIn('debugfs_create_file("reset", 0644,', upstream)
        self.assertNotIn('debugfs_create_file("reset_status"', upstream)
        self.assertIn('query->counter = kbase_disjoint_event_get(kctx->kbdev);', upstream)
        self.assertRegex(upstream, r'\{ 11, 15 \},\s*/\* SYSTEM_MONITOR \*/')
        handshake = upstream[upstream.index('static int kbase_api_handshake('):
                             upstream.index('static int kbase_api_handshake_dummy(')]
        self.assertIn('if (!mali_kbase_supports_system_monitor(kbase_file_get_api_version(kfile)))', handshake)
        self.assertIn('kbase_file_create_kctx(kfile,', handshake)
        flags = upstream[upstream.index('static int kbase_api_set_flags('):
                         upstream.index('static int kbase_api_job_submit(')]
        self.assertIn('if (mali_kbase_supports_system_monitor(api_version))', flags)
        self.assertIn('kbase_file_create_kctx(kfile, flags->create_flags)', flags)
        jm = subprocess.run(['git', '--git-dir=' + str(KIT / 'reference.git'), 'show',
            REVISION + ':drivers/gpu/arm/bifrost/context/backend/mali_kbase_context_jm.c'],
            capture_output=True, check=True, timeout=30).stdout.decode()
        self.assertRegex(jm, r'if \(\(flags & BASE_CONTEXT_SYSTEM_MONITOR_SUBMIT_DISABLED\) == 0\)\s*'
                         r'kbase_ctx_flag_clear\(kctx, KCTX_SUBMIT_DISABLED\);')
        wait_patch = next((KIT / 'chromium/driver-patches').glob('0021-*')).read_text()
        self.assertIn('return kbase_reset_gpu_wait_result(kbdev);', wait_patch)
        self.assertIn('return error < 0 ? error : -EIO;', wait_patch)

    def test_success_exactly_one_reset_no_gl_or_retirement_claim(self):
        for case in ('normal', 'busy_counter', 'counter_delayed', 'pm_transition', 'read_fragments', 'poll_eintr'):
            with self.subTest(case=case):
                result, receipt, trace = self.execute(case)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertTrue(receipt['success'])
                self.assertEqual(receipt['phase'], 'complete')
                self.assertEqual(receipt['before'], 20)
                self.assertGreaterEqual(receipt['after'], 22)
                self.assertEqual(receipt['write_return'], 2)
                self.assertEqual(receipt['write_errno'], 0)
                self.assertEqual(trace['writes'], 1)
                self.assertEqual(trace['status_reads'], 0)
                self.assertEqual(trace['versions'], 1)
                self.assertEqual(trace['setups'], 1)
                self.assertEqual(trace['monitor_closes'], 1)
                self.assertEqual(receipt['monitor_contexts_created'], 1)
                self.assertTrue(receipt['monitor_closed'])
                self.assertEqual(receipt['counter_source'], 'monitor-context-disjoint-query')
                self.assertEqual(receipt['runtime_pm_before'], 'active')
                self.assertEqual(receipt['runtime_pm_after'], 'active')
                self.assertFalse(receipt['retirement_known'])
                self.assertFalse(receipt['reset_status_available'])
                self.assertTrue(receipt['reset_status_checked'])
                self.assertTrue(receipt['kernel_syscall_may_block'])
                self.assertEqual(result.stderr.count('RESET_CONTROL write-enter:'), 1)
        args = list(ARGS)
        args[7] = 'MEA2300009007113'
        self.assertEqual(self.execute(args=args)[0].returncode, 0)

    def test_monitor_setup_and_close_errors_are_counted_not_retried(self):
        for case, versions, setups in (('monitor_open', 0, 0), ('version_error', 1, 0),
                ('version_mismatch', 1, 0), ('flags_error', 1, 1), ('monitor_close', 1, 1)):
            with self.subTest(case=case):
                result, receipt, trace = self.execute(case)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(trace['versions'], versions)
                self.assertEqual(trace['setups'], setups)
                self.assertEqual(receipt['monitor_setup_attempted'], bool(setups))
                self.assertEqual(receipt['monitor_contexts_created'], int(case == 'monitor_close'))
                self.assertEqual(receipt['monitor_closed'], case not in ('monitor_open', 'monitor_close'))
                self.assertEqual(trace['monitor_closes'], int(case != 'monitor_open'))
                if case == 'monitor_close':
                    self.assertEqual(receipt['phase'], 'monitor-close-error')
                    self.assertEqual(receipt['monitor_close_errno'], 5)
                else:
                    self.assertEqual(trace['writes'], 0)

    def test_unwrapped_host_binary_refuses_invalid_cli(self):
        binary = self.root / 'unwrapped-control'
        subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
            '-DMALI_USE_CSF=0', '-I' + str(self.root), str(ACTOR), '-o', str(binary)],
            check=True, timeout=60)
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, '')
        self.assertIn('SERIAL BUDGET_MS', result.stderr)

    def test_invalid_cli_performs_no_syscalls(self):
        mutations = [(0, 'relative'), (0, '/trial/../other'), (0, '/trial//x'), (0, '/trial/'),
            (0, '/trial/.'), (0, '/trial/"x'), (0, '/' + 'x' * 4096), (1, '/trial/./work'),
            (2, '1'), (2, '2147483648'), (2, '+123'), (2, '0123'), (2, '123/x'),
            (3, '0'), (3, '18446744073709551616'), (4, 'stale'), (5, '0'), (6, 'x' * 16),
            (7, '7G12000010905426'), (8, '-1'), (8, '0'), (8, '10001')]
        for index, value in mutations:
            args = list(ARGS)
            args[index] = value
            with self.subTest(index=index, value=value):
                result, receipt, trace = self.execute(args=args)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIsNone(receipt)
                self.assertEqual(trace['opens'], 0)
                self.assertEqual(trace['writes'], 0)
        self.assertEqual(self.execute(args=[])[0].returncode, 2)

    def test_stale_identity_unsafe_paths_and_unknown_status_prevent_reset(self):
        cases = ('boot', 'birth', 'exe', 'zombie', 'module_inode', 'module_note', 'module_hash',
            'module_going', 'override', 'ready', 'session', 'journal_duplicate', 'journal_truncated',
            'journal_nul', 'retained', 'borrowed', 'uncertain', 'identity_before_write',
            'diagnostic_policy', 'status_present', 'status_eacces', 'fd_regular', 'fd_inode',
            'fd_device', 'fd_closed', 'node_symlink', 'uid', 'arch', 'kernel', 'root_symlink',
            'reset_parent_symlink', 'unsafe_work', 'unsafe_journal', 'reset_mode', 'reset_type',
            'reset_uid', 'reset_filesystem', 'reset_open', 'read_error', 'read_eintr', 'read_dribble',
            'counter_error', 'counter_bad_return', 'counter_wrap', 'pm_bad', 'pm_suspended', 'clock_error',
            'monitor_open', 'version_error', 'version_mismatch', 'flags_error')
        for case in cases:
            with self.subTest(case=case):
                result, receipt, trace = self.execute(case)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertFalse(receipt['success'])
                self.assertFalse(receipt['attempted'])
                self.assertEqual(trace['writes'], 0)
                self.assertNotIn('RESET_CONTROL write-enter:', result.stderr)
                if case == 'status_present':
                    self.assertTrue(receipt['reset_status_available'])
                    self.assertEqual(trace['status_reads'], 0)

    def test_partial_and_failed_writes_never_retry_or_infer_retirement(self):
        for case, returned, error in (('write_short', 1, 0), ('write_zero', 0, 0),
                ('write_eio', -1, 5), ('write_eintr', -1, 4), ('reset_close', 2, 0)):
            with self.subTest(case=case):
                result, receipt, trace = self.execute(case)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertFalse(receipt['success'])
                self.assertTrue(receipt['attempted'])
                self.assertEqual(receipt['write_return'], returned)
                self.assertEqual(receipt['write_errno'], error)
                self.assertEqual(receipt['phase'], 'write-or-close-error')
                self.assertFalse(receipt['retirement_known'])
                self.assertEqual(receipt['after'], 22)
                self.assertEqual(trace['writes'], 1)
                self.assertEqual(trace['polls'], 0)

    def test_post_reset_failures_and_finite_polling(self):
        for case in ('identity_after_write', 'counter_error_after', 'counter_decrease', 'counter_huge',
                'pm_bad_after', 'pm_suspended_after', 'counter_stuck', 'counter_one', 'write_slow', 'frozen_clock', 'monitor_close', 'poll_error'):
            with self.subTest(case=case):
                result, receipt, trace = self.execute(case)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertFalse(receipt['success'])
                self.assertTrue(receipt['attempted'])
                self.assertEqual(trace['writes'], 1)
                self.assertLessEqual(receipt['samples'], 501)
                self.assertLessEqual(trace['polls'], 501)
                self.assertFalse(receipt['retirement_known'])
                if case == 'frozen_clock':
                    self.assertEqual(receipt['samples'], 501)
                    self.assertEqual(receipt['errno'], 110)
                if case in ('counter_stuck', 'counter_one', 'pm_suspended_after', 'write_slow'):
                    self.assertEqual(receipt['errno'], 110)


def manifest_file(path):
    manifest = json.loads((KIT / 'SOURCE-MANIFEST.json').read_text())
    return manifest['payload'][path]


if __name__ == '__main__':
    unittest.main()
