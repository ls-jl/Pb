# Lightweight process isolation: ordinary Y02 trial

Base: local dev 4bc585aa. LFI checkpoint: archive/lfi-20261212, a21208cb.
The new platform component does not patch Chromium, V8 or the installed app.
It is **not yet connected to Content child creation**. A normal browser run
must not be labelled sandboxed based on this experiment.

## Boundaries tested on 2026-12-12

The native launcher test uses a fresh single-threaded trusted parent, four
role assignments, a fixed readonly fixture and private files. It closes all
inherited descriptors except the result pipe and the designated readonly
grant, drops groups, UID/GID and capabilities, asserts no_new_privs and
non-dumpability, and retains a parent-death guard. No account changes.
The parent checks that the test UID range is unused and serializes concurrent
test runs. The per-child process is short-lived and reaped before reusing a
slot. No network connection is made by the native probe.

Six paired rounds alternate order (four child launches per configuration per
round). The shared control uses the same descriptor cleanup and privilege drop.

| Native fixture | Same UID | Separate UIDs |
|---|---:|---:|
| Private fixtures readable per role | 4/4 | 1/4, own only |
| Readonly grants usable, writes refused | 24/24 | 24/24 |
| IPv4 stream socket creation permitted | 24/24 | 24/24 |
| Median fork through role verification | 2.661 ms | 2.681 ms |
| Median one-byte pread, 50k per child | 4310.81 ns | 4311.03 ns |

Per-round startup median deltas ranged from -3.03% to +7.10%. This does not
establish a browser performance bound. Socket creation is not a connectivity
test and the policy does not enforce network denial. Directory permissions
protect these private files, not globally accessible device or data paths.
An already delivered fd is not revoked by changing the generation. Do not
reuse IDs while descendants or files of an earlier principal survive.

## Browser control, not a split-UID browser

The current dev launch check refused the older diagnostic AMR. An isolated
read-only snapshot matching the original source hashes passed the unchanged
archive checks. Historical CPU/headless 1.1.2 SHA256:
558223d2d57a3c44cd40d4cba81f12992529cf648561c2b62f6ae3b4db5ae2c6.
Seven Chromium processes used the same UID 58973. Two local MV3 phases in a
single context passed; maximum sampled owned PSS + SwapPss was 213889 KiB.
The first attempt lacked host websocket and cleaned up; the project venv run
passed. No ordinary Profile, GPU module or installed package was changed.

Receipts outside Git: /srv/Pb-build/Pb/observations/uid-isolation.3kd7Yshn/
(`roles-final/results.json`, `browser-venv.json`, `browser.json`).
Reproduce the native test with
`python3 -B chromium/tests/y02_role_trial.py /absolute/fresh/output`.
Host: compile chromium/tests/role_isolation_host_test.cc with C++20,
ASan and UBSan; run it and chromium/tests/test_process_identity.py.

## Next integration gate

The existing BrowserClient propagates one UID to all children. Once dropped,
the Browser cannot select unrelated identities. A privileged owner must create
the child, supply only the role's validated Mojo/resource descriptors, and reap
it. Do not pass arbitrary commands, use a privileged browser or add a setuid
binary to make the test pass. The native fixture is not a drop-in launcher:
it deliberately closes even standard streams, and the fixture parent has no
profile secrets. A real child needs a fresh image, a restricted launch contract,
an authenticated role assignment, lifecycle-bound slots and separate handling
of Chromium's entropy, null, IPC and shared memory descriptors. Extension
workers may share a renderer; process identity cannot isolate two execution
contexts inside one process. Verify native child credentials, actual cross-site
processes and profile isolation before benchmarking frame and memory metrics.
