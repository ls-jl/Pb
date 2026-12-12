# Lightweight process isolation: ordinary Y02 trial

Base: local dev 4bc585aa. LFI checkpoint: archive/lfi-20261212, a21208cb.
The research launcher now exercises real Content child creation via the
existing Linux renderer command prefix. No Chromium/V8 source edits, ordinary
launch changes or device installation. This is not a production sandbox.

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

## Constraints identified in the native trial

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

## Real cross-site Renderer trial, ordinary Y02

Receipts: /srv/Pb-build/Pb/observations/renderer-uid.BK6VFFGA/
The original diagnostic archive above was re-admitted against its matching
historical source inputs, not qualified as a new dev engine. The launcher and
test fixture were built separately for AArch64 using the pinned Clang and
Bullseye sysroot. The two sites were 127.0.0.1 and localhost, both on device
loopback port 49325. Each page performs JS arithmetic followed by a Wasm add.
The parent accepts the child result only from the expected origin and window.
Browser-level tracing of named marks identifies the real PIDs; targeting only
the top-level CDP session missed the child and those attempts were rejected.

The private bridge creates a finite set of receivers, each dropping privileges
before receiving a single request. The Browser UID's proxy hands its Chromium
startup descriptors to a receiver. A receiver never accepts an executable path
or UID: it starts only the staged pen_browser as its own unprivileged identity.
The real Chromium IPC descriptors are transferred once; the bridge does not
forward page traffic, graphics or JS calls. The browser's normal launch PID
is the proxy, NOT the renderer. The browser still shares its UID with other
services. No per-worker isolation inside a renderer or network sandbox.

In split9, PID 3011 (top, UID 58721) and 3037 (child, UID 58722) ran in
different processes from Browser UID 58720. The same PIDs immediately before
exec each read their own disposable control file and received EACCES for
the Browser and seven other slot files. The browser-side proxy runs the same
checks with Browser credentials. After exec, the controller checks actual
executable, all four UID/GID fields, groups, bounding/permitted/effective/
inheritable capabilities and NoNewPrivs. These are **not** in-renderer file
probes after exec, an audit of all inherited capabilities, or proof that
arbitrary websites can safely run. No external websites in this trial.

The controller is only for an already admitted, fresh owned payload, never
an installed app. Use a private renderer-uid.<nonce> evidence directory;
stage its bridge, fixture and launch.sh (renderer_uid_launch.sh) under the
corresponding /userdisk/secondary/pb-isolate-<nonce> with a root-owned .owner
containing the nonce, plus the verified runtime. Keep runtime code root-owned
and not writable by any role. Run renderer_uid_trial.py with that evidence
directory, base or split and a fresh sample name. The two-slot ablation
requires PB_TRIAL_SLOTS=2 at both compilation and measurement. Discard all
results missing cleanup, both PID marks or either proof. No test binary belongs
in the normal AMR.

### CPU headless results

Three alternating pairs per comparison, fresh data each time. 981 x 272
CSS viewport. Tracing ended before measuring. Per task: 1 s warmup plus
5 s of requestAnimationFrame intervals. The scroll test paints a grid of
180 reports; the Canvas game uses deterministic steering, collisions and
scoring. All runs scored nine. These are renderer callback rates, not panel
presentation rates, physical input latency or Mali/Poki results. Memory is
a post-workload sum of PSS and SwapPss including bridge and pool processes;
it is not peak memory. Times from host launch request to both JS/Wasm results
include ADB, diagnostic setup and polling, not cold first presentation.

| Receipts | Control -> candidate | Scroll Hz | Game Hz | Memory MiB |
| --- | --- | --- | --- | --- |
| eight.json | Zygote -> 8 single-use slots | 46.49 -> 46.05 | 60.00 -> 60.00 | 286.45 -> 301.48 |
| two.json | Zygote -> 2 single-use slots | 46.05 -> 46.69 | 60.00 -> 60.00 | 285.43 -> 301.28 |
| direct.json | same UID direct exec -> 2 split slots | 46.49 -> 45.65 | 60.00 -> 60.00 | 299.25 -> 301.77 |

Median scroll P95 was 33.4 ms throughout; split9 individually reached 49.9 ms.
Median game P95 was 16.7-16.8 ms. Host to both proofs: 1189.2 -> 1373.6 ms
in two.json, 1268.5 -> 1369.7 ms in direct.json. Memory exceeded +5% vs the
original launch path in both configurations. The direct control suggests
loss of shared startup state is the larger cost, not an attribution of every
page. Reducing slot count alone did not fix it. No release admission.

The bridge is bounded and diagnostic: no slot reuse, no installed runtime,
no production PID/reaping contract, no complete isolation of network or host
services. The next design must retain launch-time sharing, close the proxy-PID
gap, validate IPC capability provenance beyond descriptor type, and measure
real GPU output before enabling normal use.
