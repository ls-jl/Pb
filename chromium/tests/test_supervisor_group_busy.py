#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual supervisor groupBusy/finish regressions; no GPU, device or module IO.

The complete production translation unit is included, not a copied algorithm.
Only libc observation boundaries are wrapped. One case uses a real child and
real proc-stat FD to reproduce read(ESRCH) after exit/reap. The finish case keeps
a real zombie leader pinned and injects unrelated disappearing-task observations.
These establish possible failure mechanisms, not the cause of the Orange event.

The repository check runs temporary host ASan/UBSan harnesses only; importing
this module does not build or run anything. The owner variant includes its
full production translation unit.
"""
import errno
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest


PROJECT = Path(__file__).resolve().parents[2]
HARNESS = r'''
#ifdef GROUP_BUSY_OWNER
#define main gpu_owner_main
#include "pen-gpu-owner.cc"
#else
#define main supervisor_main
#include "pen-supervisor.cc"
#endif
#undef main
#include <cassert>
#include <cstdarg>

static GroupObservation observed;
extern "C" DIR* __real_opendir(const char*);
extern "C" dirent* __real_readdir(DIR*);
extern "C" int __real_closedir(DIR*);
extern "C" int __real_open(const char*, int, ...);
extern "C" ssize_t __real_read(int, void*, size_t);
extern "C" int __real_close(int);
extern "C" pid_t __real_getpgid(pid_t);

struct ProcTask {
  pid_t pid, group;
  char state = 'R';
  int openError = 0, readError = 0, closeError = 0;
  int groupError = 0;
  bool empty = false, truncated = false, malformed = false, interrupt = false;
  unsigned reads = 0;
  size_t offset = 0;
};
struct ProcFixture {
  bool active = false;
  int directoryError = 0, iterationError = 0, directoryCloseError = 0;
  unsigned scans = 0, opens = 0, reads = 0, closes = 0, pgids = 0, readEsrch = 0;
  bool failSecondScan = false;
  size_t cursor = 0;
  std::vector<ProcTask> tasks;
  dirent entry = {};
  pid_t victim = -1;
  int victimStop = -1, victimFd = -1, realReadError = 0;
} fixture;
constexpr int kFakeFd = 1000000;
constexpr pid_t kGroup = 900000;

static DIR* fakeDirectory() { return reinterpret_cast<DIR*>(&fixture); }
static ProcTask* taskForPid(pid_t pid) {
  for (auto& task : fixture.tasks) if (task.pid == pid) return &task;
  return nullptr;
}
static ProcTask* taskForFd(int fd) {
  if (fd < kFakeFd || static_cast<size_t>(fd-kFakeFd) >= fixture.tasks.size()) return nullptr;
  return &fixture.tasks[fd-kFakeFd];
}

extern "C" DIR* __wrap_opendir(const char* path) {
  if (!fixture.active || std::strcmp(path, "/proc")) return __real_opendir(path);
  ++fixture.scans;
  if (fixture.directoryError) { errno = fixture.directoryError; return nullptr; }
  if (fixture.failSecondScan && fixture.scans > 1) { errno = EIO; return nullptr; }
  fixture.cursor = 0;
  return fakeDirectory();
}
extern "C" dirent* __wrap_readdir(DIR* directory) {
  if (directory != fakeDirectory()) return __real_readdir(directory);
  if (fixture.cursor == fixture.tasks.size()) { errno = fixture.iterationError; return nullptr; }
  std::snprintf(fixture.entry.d_name, sizeof(fixture.entry.d_name), "%ld",
                static_cast<long>(fixture.tasks[fixture.cursor++].pid));
  return &fixture.entry;
}
extern "C" int __wrap_closedir(DIR* directory) {
  if (directory != fakeDirectory()) return __real_closedir(directory);
  if (fixture.directoryCloseError) { errno = fixture.directoryCloseError; return -1; }
  return 0;
}
extern "C" int __wrap_open(const char* path, int flags, ...) {
  if (fixture.active) for (size_t index = 0; index < fixture.tasks.size(); ++index) {
    auto& task = fixture.tasks[index];
    if (std::string(path) != "/proc/"+std::to_string(task.pid)+"/stat") continue;
    ++fixture.opens;
    if (task.openError) { errno = task.openError; return -1; }
    if (task.pid == fixture.victim) {
      assert(fixture.victimFd == -1);
      fixture.victimFd = __real_open(path, flags);
      assert(fixture.victimFd >= 0);
      return fixture.victimFd;
    }
    task.offset = 0;
    return kFakeFd+static_cast<int>(index);
  }
  if (flags & O_CREAT) {
    va_list arguments; va_start(arguments, flags);
    const mode_t mode = va_arg(arguments, mode_t); va_end(arguments);
    return __real_open(path, flags, mode);
  }
  return __real_open(path, flags);
}
extern "C" ssize_t __wrap_read(int fd, void* buffer, size_t size) {
  if (fixture.active && fd == fixture.victimFd) {
    // The real open happened while this unrelated child was alive. Reap it
    // before reading that same FD; the proc read error is supplied by Linux.
    assert(fixture.victimStop >= 0);
    assert(write(fixture.victimStop, "X", 1) == 1);
    assert(__real_close(fixture.victimStop) == 0); fixture.victimStop = -1;
    int status = 0;
    assert(waitpid(fixture.victim, &status, 0) == fixture.victim && status == 0);
    ++fixture.reads;
    const ssize_t count = __real_read(fd, buffer, size);
    fixture.realReadError = count < 0 ? errno : 0;
    if (count < 0 && errno == ESRCH) ++fixture.readEsrch;
    return count;
  }
  auto* task = fixture.active ? taskForFd(fd) : nullptr;
  if (!task) return __real_read(fd, buffer, size);
  ++fixture.reads; ++task->reads;
  if (task->interrupt && task->reads == 1) { errno = EINTR; return -1; }
  if (task->readError) {
    if (task->readError == ESRCH) ++fixture.readEsrch;
    errno = task->readError; return -1;
  }
  if (task->empty) return 0;
  if (task->truncated) { std::memset(buffer, 'x', size); return static_cast<ssize_t>(size); }
  if (task->offset) return 0;
  const std::string value = task->malformed ? "unparseable proc stat\n" :
      std::to_string(task->pid)+" (fixture task) "+task->state+" 1 "+std::to_string(task->group)+" 0\n";
  assert(value.size() < size);
  std::memcpy(buffer, value.data(), value.size());
  task->offset = value.size();
  return static_cast<ssize_t>(value.size());
}
extern "C" int __wrap_close(int fd) {
  if (fixture.active && fd == fixture.victimFd) {
    fixture.victimFd = -1; ++fixture.closes;
    return __real_close(fd);
  }
  auto* task = fixture.active ? taskForFd(fd) : nullptr;
  if (!task) return __real_close(fd);
  ++fixture.closes;
  // Preserve a separate close failure, and catch future fixes which inspect
  // errno after a successful close instead of saving the preceding read errno.
  errno = task->closeError ? task->closeError : EBADF;
  return task->closeError ? -1 : 0;
}
extern "C" pid_t __wrap_getpgid(pid_t pid) {
  if (fixture.active) if (auto* task = taskForPid(pid)) {
    ++fixture.pgids;
    if (task->groupError) { errno = task->groupError; return -1; }
    if (task->reads && task->readError == ESRCH) { errno = ESRCH; return -1; }
    return task->group;
  }
  return __real_getpgid(pid);
}

static void report(bool busy, bool gone = false, int code = -1, int status = -1, int error = 0) {
  std::printf("{\"busy\":%s,\"gone\":%s,\"code\":%d,\"wait_status\":%d,\"wait_errno\":%d,"
              "\"scans\":%u,\"opens\":%u,\"reads\":%u,\"closes\":%u,\"pgids\":%u,"
              "\"read_esrch\":%u,\"real_read_errno\":%d,\"stage\":\"%s\",\"errno\":%d,\"count\":%ld}\n",
      busy ? "true" : "false", gone ? "true" : "false", code, status, error,
      fixture.scans, fixture.opens, fixture.reads, fixture.closes, fixture.pgids,
      fixture.readEsrch, fixture.realReadError, observed.stage, observed.error, static_cast<long>(observed.count));
}

static void realProcRace(bool own) {
  int gate[2]; assert(pipe(gate) == 0);
  const pid_t victim = fork(); assert(victim >= 0);
  if (!victim) {
    __real_close(gate[1]);
    char byte;
    if (__real_read(gate[0], &byte, 1) != 1) _exit(3);
    _exit(0);
  }
  __real_close(gate[0]);
  fixture.victim = victim; fixture.victimStop = gate[1];
  const pid_t unrelated = __real_getpgid(victim);
  assert(unrelated > 1 && unrelated != kGroup);
  // The own variant controls just the membership observation, forcing the
  // production read path even after the unrelated-task optimization is added.
  fixture.tasks.push_back({victim, own ? kGroup : unrelated});
  fixture.active = true;
  const bool busy = groupBusy(kGroup, &observed);
  fixture.active = false;
  // A future membership-first implementation can avoid the proc-stat read.
  if (fixture.victimStop >= 0) {
    assert(write(fixture.victimStop, "X", 1) == 1);
    __real_close(fixture.victimStop); fixture.victimStop = -1;
    int status = 0; assert(waitpid(victim, &status, 0) == victim && status == 0);
  }
  assert(fixture.victimFd == -1);
  report(busy);
}

#ifndef GROUP_BUSY_OWNER
static void repeatedNoise(const std::string& name) {
  const pid_t pid = fork(); assert(pid >= 0);
  if (!pid) { if (setpgid(0, 0)) _exit(3); _exit(0); }
  siginfo_t info = {};
  assert(waitid(P_PID, pid, &info, WEXITED | WNOWAIT) == 0 && info.si_pid == pid && !info.si_status);
  const pid_t outside = __real_getpgid(getpid()); assert(outside != pid);
  const bool failSecondScan = name == "clear-then-scan-error";
  if (!failSecondScan) {
    fixture.tasks.push_back({getpid(), outside}); fixture.tasks.back().readError = ESRCH;
    if (name == "persistent-pgid-error") fixture.tasks.back().groupError = EPERM;
    if (name == "persistent-read-error") {
      fixture.tasks.back().group = pid; fixture.tasks.back().readError = EIO;
    }
  }
  fixture.tasks.push_back({pid, pid, 'Z'});
  fixture.failSecondScan = failSecondScan;
  fixture.active = true;
  Child child; child.pid = pid;
  // Only this already-exited, unreaped test child's group can be signaled by
  // production finish(). No browser, GPU owner or system process is involved.
  const bool gone = finishConsumer(child, "compositor", std::string(32, 'a'), 1);
  fixture.active = false;
  const int code = child.code, status = child.waitStatus, error = child.waitError;
  if (child.pid > 1) {
    int reaped = -1;
    assert(waitpid(child.pid, &reaped, 0) == child.pid && reaped == 0);
  }
  report(!gone, gone, code, status, error);
}
#endif

int main(int argc, char** argv) {
  assert(argc == 2);
  const std::string name = argv[1];
  if (name == "real-proc-race" || name == "real-owned-proc-race") {
    realProcRace(name == "real-owned-proc-race"); return 0;
  }
#ifndef GROUP_BUSY_OWNER
  if (name == "repeated-noise" || name == "clear-then-scan-error" ||
      name == "persistent-pgid-error" || name == "persistent-read-error") {
    repeatedNoise(name); return 0;
  }
#endif
  if (name == "opendir-error") fixture.directoryError = EACCES;
  else if (name == "readdir-error") fixture.iterationError = EIO;
  else if (name == "closedir-error") fixture.directoryCloseError = EIO;
  else if (name != "empty") {
    fixture.tasks.push_back({kGroup+1, name.rfind("outside-", 0) == 0 ? kGroup+2 : kGroup});
    auto& task = fixture.tasks.back();
    if (name == "outside-read-esrch" || name == "owned-read-esrch" || name == "read-esrch-close-error") task.readError = ESRCH;
    else if (name == "open-esrch") task.openError = ESRCH;
    else if (name == "open-enoent") task.openError = ENOENT;
    else if (name == "open-eacces") task.openError = EACCES;
    else if (name == "pgid-esrch") task.groupError = ESRCH;
    else if (name == "pgid-eperm") { task.groupError = EPERM; task.state = 'Z'; }
    else if (name == "pgid-eio") { task.groupError = EIO; task.state = 'Z'; }
    else if (name == "pgid-zero") { task.group = 0; task.state = 'Z'; }
    else if (name == "read-eio" || name == "outside-read-eio") task.readError = EIO;
    else if (name == "read-eperm") task.readError = EPERM;
    else if (name == "read-enoent") task.readError = ENOENT;
    else if (name == "read-empty") task.empty = true;
    else if (name == "read-truncated") task.truncated = true;
    else if (name == "read-malformed") task.malformed = true;
    else if (name == "read-eintr") { task.interrupt = true; task.state = 'Z'; }
    else if (name == "zombie") task.state = 'Z';
    else if (name == "dead") task.state = 'X';
    else if (name == "blocked") task.state = 'D';
    else if (name == "stopped") task.state = 'T';
    else if (name == "close-error") task.closeError = EIO;
    else assert(name == "live" || name == "outside-live");
    if (name == "read-esrch-close-error") task.closeError = EIO;
  }
  fixture.active = true;
  const bool busy = groupBusy(kGroup, &observed);
  fixture.active = false;
  report(busy);
}
'''


class GroupBusyTests(unittest.TestCase):
    CASES = ('empty', 'outside-live', 'open-esrch', 'open-enoent', 'zombie', 'dead',
             'read-eintr', 'live', 'blocked', 'stopped', 'open-eacces', 'read-eio',
             'read-eperm', 'read-empty', 'read-truncated', 'read-malformed', 'close-error',
             'read-esrch-close-error', 'opendir-error', 'readdir-error', 'closedir-error',
             'outside-read-esrch', 'owned-read-esrch', 'real-proc-race', 'real-owned-proc-race',
             'pgid-esrch', 'pgid-eperm', 'pgid-eio', 'pgid-zero', 'read-enoent', 'outside-read-eio',
             'repeated-noise', 'clear-then-scan-error', 'persistent-pgid-error', 'persistent-read-error')
    OWNER = False

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='supervisor-group-busy-')
        cls.addClassCleanup(cls.temporary.cleanup)
        directory = Path(cls.temporary.name)
        source = directory / 'group-busy.cc'
        source.write_text(HARNESS)
        cls.binary = directory / 'group-busy'
        wraps = ('opendir', 'readdir', 'closedir', 'open', 'read', 'close', 'getpgid')
        command = [
            'c++', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O1', '-g',
            '-DPEN_SUPERVISOR_HOST_TEST', '-fsanitize=address,undefined',
            '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
            '-I' + str(PROJECT / 'chromium/runtime'), '-I' + str(PROJECT / 'chromium/embedder'),
            str(source), str(PROJECT / 'chromium/embedder/pen_exit.cc'),
            '-Wl,' + ','.join('--wrap=' + name for name in wraps),
            '-pthread', '-lsqlite3', '-o', str(cls.binary),
        ]
        if cls.OWNER:
            command.insert(1, '-DGROUP_BUSY_OWNER')
            command.extend(shlex.split(subprocess.check_output(['pkg-config', '--cflags', '--libs', 'glib-2.0'], text=True)))
        subprocess.run(command, check=True, timeout=60)
        # Validate harness IO separately from the behavior assertions.
        cls.observations = {case: cls.run_case(case) for case in cls.CASES}
        value, _ = cls.observations['owned-read-esrch']
        if not value['read_esrch']:
            raise RuntimeError('Owned read ESRCH injection was not exercised')
        for case in ('real-proc-race', 'real-owned-proc-race'):
            value, _ = cls.observations[case]
            if ((value['reads'] and value['real_read_errno'] != errno.ESRCH) or
                    (not value['reads'] and not value['pgids'])):
                raise RuntimeError('Host did not exercise real proc ESRCH or membership filtering: ' + str(value))

    @classmethod
    def run_case(cls, case):
        result = subprocess.run([str(cls.binary), case], text=True, capture_output=True, timeout=20,
            env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                     UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1'))
        if result.returncode or 'AddressSanitizer' in result.stderr or 'runtime error:' in result.stderr:
            raise RuntimeError('Harness failure in ' + case + ': ' + result.stderr)
        value = json.loads(result.stdout)
        if value['scans'] < 1:
            raise RuntimeError('Production proc scan was not exercised: ' + case)
        return value, result.stderr

    def observe(self, case):
        return self.observations[case]

    def test_known_absence_and_healthy_unrelated_tasks(self):
        for case in ('empty', 'outside-live', 'open-esrch', 'open-enoent', 'zombie', 'dead', 'read-eintr'):
            with self.subTest(case=case):
                value, _ = self.observe(case)
                self.assertFalse(value['busy'], value)
                if case == 'read-eintr':
                    self.assertGreaterEqual(value['reads'], 2)

    def test_live_members_and_unknown_observations_stay_busy(self):
        for case in ('live', 'blocked', 'stopped', 'open-eacces', 'read-eio', 'read-eperm', 'read-enoent',
                     'read-empty', 'read-truncated', 'read-malformed', 'close-error',
                     'read-esrch-close-error', 'opendir-error', 'readdir-error', 'closedir-error'):
            with self.subTest(case=case):
                value, _ = self.observe(case)
                self.assertTrue(value['busy'], value)

    def test_membership_errors_are_unknown_except_esrch(self):
        for case, busy in (('pgid-esrch', False), ('pgid-eperm', True), ('pgid-eio', True), ('pgid-zero', False)):
            with self.subTest(case=case):
                value, _ = self.observe(case)
                self.assertGreater(value['pgids'], 0)
                self.assertEqual(value['busy'], busy, value)

    def test_nonmembers_are_filtered_before_stat(self):
        for case in ('outside-read-esrch', 'outside-read-eio', 'pgid-zero'):
            with self.subTest(case=case):
                value, log = self.observe(case)
                self.assertGreater(value['pgids'], 0)
                self.assertEqual((value['opens'], value['reads']), (0, 0))
                self.assertEqual(log, '')

    def test_failure_fields_preserve_the_original_stage_and_errno(self):
        for case, stage, error, count in (('read-eio', 'read', errno.EIO, -1),
                ('read-empty', 'read', errno.EIO, 0), ('read-truncated', 'read', errno.EOVERFLOW, 4095),
                ('read-esrch-close-error', 'close', errno.EIO, -1), ('pgid-eperm', 'getpgid', errno.EPERM, -1),
                ('readdir-error', 'readdir', errno.EIO, -1),
                ('closedir-error', 'closedir', errno.EIO, -1)):
            with self.subTest(case=case):
                value, log = self.observe(case)
                self.assertEqual((value['stage'], value['errno'], value['count']), (stage, error, count))
                self.assertEqual(log, '')  # A scan/poll does not print.

    def test_failed_finish_logs_once_without_weakening_unknown(self):
        if self.OWNER:
            self.skipTest('finish belongs to the supervisor')
        for case, stage, error in (('persistent-pgid-error', 'getpgid', errno.EPERM),
                                   ('persistent-read-error', 'read', errno.EIO)):
            with self.subTest(case=case):
                value, log = self.observe(case)
                self.assertFalse(value['gone'])
                self.assertGreater(value['scans'], 2)
                self.assertEqual((value['code'], value['wait_status'], value['wait_errno']), (-1, -1, 0))
                lines = [line for line in log.splitlines() if line.startswith('Pen process group blocked:')]
                self.assertEqual(len(lines), 1, log)
                self.assertLess(len(lines[0]), 180)
                self.assertRegex(lines[0], r'^Pen process group blocked: group=[1-9][0-9]* pid=[1-9][0-9]* '
                                     + 'stage=' + stage + ' errno=' + str(error) + r' count=-1$')

    def test_real_owned_proc_read_esrch_is_known_disappearance(self):
        value, _ = self.observe('real-owned-proc-race')
        self.assertEqual(value['real_read_errno'], errno.ESRCH)
        self.assertFalse(value['busy'], value)

    def test_complete_clear_scan_is_not_discarded_by_a_redundant_scan(self):
        if self.OWNER:
            self.skipTest('finish belongs to the supervisor')
        value, log = self.observe('clear-then-scan-error')
        self.assertEqual(value['scans'], 1, (value, log))
        self.assertTrue(value['gone'], (value, log))
        self.assertNotIn('Pen process group blocked:', log)

    def test_unrelated_read_esrch_does_not_pin_an_empty_group(self):
        value, _ = self.observe('outside-read-esrch')
        self.assertTrue(value['read_esrch'] or value['pgids'], value)
        self.assertFalse(value['busy'], value)

    def test_owned_read_esrch_is_known_disappearance_even_if_close_changes_errno(self):
        value, _ = self.observe('owned-read-esrch')
        self.assertGreater(value['read_esrch'], 0)
        self.assertFalse(value['busy'], value)

    def test_real_proc_stat_fd_race_is_not_group_liveness(self):
        value, _ = self.observe('real-proc-race')
        self.assertFalse(value['busy'], value)

    def test_repeated_unrelated_esrch_cannot_produce_gone_zero(self):
        if self.OWNER:
            self.skipTest('finish belongs to the supervisor')
        value, log = self.observe('repeated-noise')
        self.assertIn('consumer=compositor', log)
        self.assertTrue(value['read_esrch'] or value['pgids'], value)
        self.assertTrue(value['gone'], (value, log))
        self.assertEqual((value['code'], value['wait_status'], value['wait_errno']), (0, 0, 0))


class OwnerGroupBusyTests(GroupBusyTests):
    OWNER = True
    CASES = tuple(case for case in GroupBusyTests.CASES if case not in
                  ('repeated-noise', 'clear-then-scan-error', 'persistent-pgid-error', 'persistent-read-error'))


if __name__ == '__main__':
    unittest.main()
