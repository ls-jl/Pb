#!/usr/bin/env python3
"""Real supervisor finish/status and owner decisions, host-only ASan/UBSan.

Includes the entire production translation unit, not extracted source snippets.
All generated sources, executables and fixture journals are temporary.
"""
import errno
import os
from pathlib import Path
import re
import subprocess
import tempfile
from supervisor_runtime_fixture import stage_runtime_boundary


PROJECT = Path(__file__).resolve().parents[2]
HARNESS = r'''
#define main supervisor_main
#include "pen-supervisor.cc"
#undef main
#include <cassert>

extern "C" pid_t __real_waitpid(pid_t, int*, int);
extern "C" int __real_waitid(idtype_t, id_t, siginfo_t*, int);
static int injectedWaitError = 0;
static bool interruptWaitid = false;

extern "C" pid_t __wrap_waitpid(pid_t pid, int* status, int options) {
  if (pid > 1 && options == 0 && injectedWaitError) {
    errno = injectedWaitError;
    injectedWaitError = 0;
    return -1;
  }
  // Emulate loss of a leader's wait status to another reaper in a full session.
  static unsigned leaderWaits = 0;
  if (pid > 1 && options == 0) {
    ++leaderWaits;
    const auto lost = env("FINISH_TEST_LOST_LEADER");
    if ((lost == "browser" && leaderWaits == 1) ||
        (lost == "compositor" && leaderWaits == 2)) {
      int discarded;
      pid_t result;
      do { result = __real_waitpid(pid, &discarded, options); } while (result < 0 && errno == EINTR);
      assert(result == pid);
      errno = ECHILD;
      return -1;
    }
  }
  return __real_waitpid(pid, status, options);
}

extern "C" int __wrap_waitid(idtype_t type, id_t id, siginfo_t* info, int options) {
  if (interruptWaitid) {
    interruptWaitid = false;
    errno = EINTR;
    return -1;
  }
  return __real_waitid(type, id, info, options);
}

static volatile sig_atomic_t terminated = 0;
static void terminate(int) { terminated = 1; }
static void ready(int fd) { assert(write(fd, "R", 1) == 1); }
static void awaitReady(int fd) { char byte; assert(read(fd, &byte, 1) == 1 && byte == 'R'); }
static void awaitZombie(pid_t pid) {
  siginfo_t info = {};
  assert(__real_waitid(P_PID, pid, &info, WEXITED | WNOWAIT) == 0 && info.si_pid == pid);
}

static Child start(int code, bool live = false, bool ignoreTerm = false) {
  int pipefd[2]; assert(pipe(pipefd) == 0);
  Child child;
  child.pid = fork(); assert(child.pid >= 0);
  if (!child.pid) {
    close(pipefd[0]);
    assert(setpgid(0, 0) == 0);
    if (live) signal(SIGTERM, ignoreTerm ? SIG_IGN : terminate);
    ready(pipefd[1]); close(pipefd[1]);
    if (live) while (!terminated) usleep(1000);
    _exit(code);
  }
  close(pipefd[1]); awaitReady(pipefd[0]); close(pipefd[0]);
  if (!live) awaitZombie(child.pid);
  return child;
}

static void unitTests() {
  assert(prctl(PR_SET_CHILD_SUBREAPER, 1) == 0);
  Child absent;
  assert(finish(absent) && absent.code == -1 && absent.waitStatus == -1);
  for (int code : {0, 42, 74}) {
    Child child = start(code);
    assert(child.code == -1);
    assert(finish(child));
    assert(child.pid == -1 && child.code == code && child.waitStatus == (code << 8) && child.waitError == 0);
    assert(finish(child) && child.code == code);
  }
  Child cached = start(75);
  interruptWaitid = true;
  assert(cached.exited() && cached.code == 75 && cached.waitError == 0);
  injectedWaitError = EINTR;
  assert(finish(cached) && cached.code == 75 && cached.waitStatus == (75 << 8) && cached.waitError == 0);

  Child term = start(23, true);
  assert(finish(term) && term.code == 23 && WIFEXITED(term.waitStatus));
  Child killed = start(0, true, true);
  assert(finish(killed) && killed.code == 128 + SIGKILL && WIFSIGNALED(killed.waitStatus));

  Child signaled;
  assert(spawn(signaled, "/bin/sleep", {"30"}, inherited()));
  assert(finish(signaled) && signaled.code == 128 + SIGTERM && WTERMSIG(signaled.waitStatus) == SIGTERM);

  // A zombie leader stays pinned while a live adopted descendant is stopped.
  int tree[2]; assert(pipe(tree) == 0);
  Child leader;
  leader.pid = fork(); assert(leader.pid >= 0);
  if (!leader.pid) {
    close(tree[0]); assert(setpgid(0, 0) == 0);
    pid_t descendant = fork(); assert(descendant >= 0);
    if (!descendant) {
      signal(SIGTERM, terminate);
      ready(tree[1]); close(tree[1]);
      while (!terminated) usleep(1000);
      _exit(47);
    }
    close(tree[1]); _exit(19);
  }
  close(tree[1]); awaitReady(tree[0]); close(tree[0]);
  awaitZombie(leader.pid);
  const pid_t group = leader.pid;
  assert(groupBusy(group));
  assert(finish(leader) && leader.code == 19 && leader.waitStatus == (19 << 8));
  int status;
  assert(__real_waitpid(-group, &status, WNOHANG) == -1 && errno == ECHILD);

  // ECHILD and other errors never authorize consumer cleanup or invent codes.
  for (int error : {ECHILD, EIO}) {
    Child child = start(31);
    const pid_t pid = child.pid;
    injectedWaitError = error;
    assert(!finish(child));
    assert(child.pid == pid && child.code == -1 && child.waitStatus == -1 && child.waitError == error);
    assert(finish(child) && child.code == 31 && child.waitError == 0);
  }
  for (bool observed : {false, true}) {
    Child child = start(29);
    if (observed) assert(child.exited() && child.code == 29);
    assert(__real_waitpid(child.pid, &status, 0) == child.pid);
    assert(child.exited());
    assert(child.code == (observed ? 29 : -1));
    assert(!finish(child) && child.waitError == ECHILD && child.waitStatus == -1);
    assert(child.code == (observed ? 29 : -1));
  }
  // Reusing a Child resets all status fields, not just its decoded code.
  assert(spawn(cached, "/bin/true", {}, inherited()));
  assert(cached.code == -1 && cached.waitStatus == -1 && cached.waitError == 0);
  awaitZombie(cached.pid);
  assert(finish(cached) && cached.code == 0);
}

int main(int argc, char** argv) {
  if (argc == 2 && std::string(argv[1]) == "unit") { unitTests(); return 0; }
  char url[] = "about:blank";
  char* args[] = {argv[0], url, nullptr};
  return supervisor_main(2, args);
}
'''

WESTON = r'''#!/usr/bin/python3
import os, signal, socket, time
from pathlib import Path
var = Path(os.environ['CHROMIUM_VAR_DIR'])
path = Path(os.environ['XDG_RUNTIME_DIR']) / 'pen-chromium'
server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
server.bind(str(path))
signal.signal(signal.SIGTERM, lambda *_: exit(0))
while True:
    if os.environ['FINISH_TEST_CASE'] != 'normal' and (var / 'browser-live').exists():
        raise SystemExit(17)
    time.sleep(.01)
'''

BROWSER = r'''#!/usr/bin/python3
import os, signal, time
from pathlib import Path
if os.environ['FINISH_TEST_CASE'] == 'normal':
    raise SystemExit(74)
signal.signal(signal.SIGTERM, lambda *_: exit(23))
(Path(os.environ['CHROMIUM_VAR_DIR']) / 'browser-live').write_text('ready')
while True:
    time.sleep(.01)
'''

OWNER = r'''#!/usr/bin/python3
import os, signal, sys
from pathlib import Path
root, work, session, generation = sys.argv[1:]
work = Path(work)
def write(name, value):
    path = work / name
    temporary = path.with_suffix('.tmp')
    temporary.write_text(value)
    temporary.chmod(0o600)
    temporary.replace(path)
def ack(name, value):
    write(name, session + '\n' + generation + '\n' + str(os.getpid()) + '\n' + value)
def forbidden(*_):
    write('owner-forbidden-signal', '1')
signal.signal(signal.SIGTERM, forbidden)
signal.signal(signal.SIGHUP, forbidden)
write('gpu-profile', 'gpu')
ack('gpu-owner-ready', 'gpu')
command = sys.stdin.readline()
write('owner-command', command)
case = os.environ['FINISH_TEST_ACK']
if case != 'missing':
    ack('gpu-owner-exit', 'released' if case != 'wrong' else 'wrong')
# Even a matching released ACK/zero exit cannot authorize a retain decision.
raise SystemExit(9 if case == 'error' else 0)
'''


def run(command, **kwargs):
    result = subprocess.run(command, text=True, capture_output=True, timeout=40, **kwargs)
    assert 'AddressSanitizer' not in result.stderr and 'runtime error:' not in result.stderr, result.stderr
    return result


with tempfile.TemporaryDirectory(prefix='supervisor-finish-') as temporary:
    root = Path(temporary)
    stage_runtime_boundary(root, gpu=True)
    source = root / 'finish.cc'
    source.write_text(HARNESS)
    binary = root / 'supervisor'
    subprocess.run([
        'c++', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O1', '-g',
        '-DPEN_SUPERVISOR_HOST_TEST', '-fsanitize=address,undefined',
        '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
        '-I' + str(PROJECT / 'chromium/runtime'), '-I' + str(PROJECT / 'chromium/embedder'),
        str(source), str(PROJECT / 'chromium/embedder/pen_exit.cc'),
        '-Wl,--wrap=waitpid,--wrap=waitid', '-pthread', '-lsqlite3', '-o', str(binary),
    ], check=True, timeout=60)
    environment = dict({key: value for key, value in os.environ.items() if not key.startswith('CHROMIUM_')},
                       ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                       UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1')
    environment.pop('FINISH_TEST_LOST_LEADER', None)
    result = run([str(binary), 'unit'], env=environment)
    assert result.returncode == 0, result.stderr
    print('Production finish ASan/UBSan: real exit/TERM/KILL, cached status, descendants, EINTR/ECHILD/EIO passed')

    (root / 'libexec').mkdir()
    (root / 'gpu-owner-protocol').write_text('native-v1\n')
    (root / 'gpu-owner-protocol').chmod(0o644)
    for name, contents in (('weston', WESTON), ('pen_browser', BROWSER), ('libexec/pen-gpu-owner', OWNER)):
        path = root / name
        path.write_text(contents)
        path.chmod(0o755)
    session = 'a' * 32
    cases = [('normal', '', 'ok'), ('teardown', '', 'ok'),
             ('teardown', 'browser', 'ok'), ('teardown', 'compositor', 'ok'),
             ('normal', '', 'missing'), ('normal', '', 'wrong'), ('normal', '', 'error')]
    for index, (case, lost, ack) in enumerate(cases):
        var = root / ('var-' + str(index))
        var.mkdir(mode=0o700)
        (var / 'browser-session').write_text(session)
        (var / 'browser-session').chmod(0o600)
        environment.update(
            CHROMIUM_VAR_DIR=str(var), CHROMIUM_SESSION_ID=session,
            CHROMIUM_GPU_MODE='required', CHROMIUM_MPP_MODE='off',
            CHROMIUM_DRM_DEVICE='/dev/dri/card2', CHROMIUM_OUTPUT_MODE='cooperative', CHROMIUM_PEN_GPU_LIBRARY_SCOPE='scoped',
            CHROMIUM_DIAGNOSTIC_NO_SANDBOX='1', CHROMIUM_TEST_TIMEOUT='15',
            CHROMIUM_PANEL_WIDTH='960', CHROMIUM_PANEL_HEIGHT='266', CHROMIUM_PANEL_ROTATION='270',
            CHROMIUM_SCANOUT_X='107', CHROMIUM_SCANOUT_Y='0',
            FINISH_TEST_CASE=case, FINISH_TEST_LOST_LEADER=lost, FINISH_TEST_ACK=ack,
        )
        result = run([str(binary)], env=environment)
        expected = 74 if case == 'normal' and ack == 'ok' else 93
        assert result.returncode == expected, (case, lost, ack, result.returncode, result.stderr)
        rows = re.findall(
            r'^Pen consumer finished: session=([a-f0-9]+) generation=(\d+) consumer=(\S+) '
            r'pid=(\d+) gone=([01]) code=(-?\d+) wait_status=(-?\d+) wait_errno=(\d+)$',
            result.stderr, re.M)
        assert len(rows) == 2, result.stderr
        for row, consumer, code in zip(rows, ('browser', 'compositor'), (74, 0) if case == 'normal' else (23, 17)):
            assert row[:3] == (session, '1', consumer), row
            assert int(row[3]) > 1, row
            assert row[4] == str(int(lost != consumer)), row
            assert int(row[5]) == (-1 if lost == 'browser' and consumer == 'browser' else code), row
            assert int(row[6]) == (-1 if lost == consumer else code << 8), row
            assert int(row[7]) == (errno.ECHILD if lost == consumer else 0), row
        command = 'retain' if lost else 'stop'
        assert (var / 'owner-command').read_text() == command + '\n', result.stderr
        assert re.search(r'owner=native consumers_gone=' + str(int(not lost)) + r' action=' + command + r'$', result.stderr, re.M), result.stderr
        assert result.stderr.count('Pen GPU owner command:') == 1, result.stderr
        assert f'browser_code={-1 if lost == "browser" else 74 if case == "normal" else 23} ' in result.stderr, result.stderr
        assert f'released={int(not lost and ack == "ok")}\n' in result.stderr, result.stderr
        assert 'retrying CPU once' not in result.stderr, result.stderr
        assert not (var / 'owner-forbidden-signal').exists()
        ipc = root / 'ipc-1'
        assert ipc.exists() == bool(lost), result.stderr
        if lost:
            # Only fixture-created IPC remains; all leaders were really reaped.
            (ipc / 'pen-chromium').unlink()
            ipc.rmdir()
    print('Production teardown/owner decisions ASan/UBSan: accurate logs, stop/retain, strict ACK/exit gating and no restart passed')
