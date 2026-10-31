# Native Chromium Performance Baseline

## Measurement Path

The old compare_latest.py temporarily pauses MiniApp and uses the diagnostic
shell path. It is not the acceptance runner for native Views + cooperative
Weston + MiniApp hole. This batch uses the actual independent 8450 AMR and native
supervisor, with MiniApp's PID/birth/running state checked throughout.

- Added read-only STATS to the existing private capture socket. It returns a
  bounded 128-interval ring, successful KMS commit count/cost, monotonic snapshot
  time and sysconf CPU tick frequency. Capture HOLD/RELEASE wire layout is
  unchanged. Statistics never map/export/lease a framebuffer, wait on a fence,
  request damage or alter frame ownership.
- Metrics advance only after successful synchronous pen_kms_present. They measure
  KMS commit completion, not panel photodiode/camera output or unique pixel frames.
  Clock errors, counter reversal and lost interval coverage fail measurement.
- Historical `atomic_*` metrics and the trace's `atomic` stage wrap the whole
  `pen_kms_present()` call, including fresh ownership/mode reads and the initial
  TEST_ONLY check, not only the atomic ioctl. Do not attribute all of this time
  to the driver or infer syscall savings from a phase-dependent mean duration.
- Owned executable paths and before/after PID birth checks filter /proc samples.
  PSS and same-sample PSS+SwapPss are aggregated, not RSS. CPU uses the target's
  actual sysconf(_SC_CLK_TCK), since this firmware has no getconf command.
  MiniApp itself is not included in the browser-group PSS/CPU totals.
- The existing deterministic 30Hz scroll fixture exposes results in memory; its
  native mode sends no result POST. Full raw samples stay in a private receipt;
  the terminal now prints only summaries. No Network response bodies are captured.

## First-SKU CPU Results, 2026-10-15

Receipt: `/srv/wpe-build/chromium-pen/logs/native-cpu-performance-20261015-a/receipt.json`.
Actual native content viewport: 960x222; toolbar visible, CPU profile, baseline
memory policy, no injected touches, no external sites. Each load runs 3s warmup
then 20s programmatic scrolling. Later rounds reuse the installation/site data;
they are not three cold Profiles or three system-cache-cold starts.

| Round | Page Updates/s | KMS Commits/s | Page P95 ms | KMS P95 ms | Median PSS MiB | Peak PSS MiB | CPU, One Core |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 30.03 | 30.00 | 34.4 | 51.06 | 218.38 | 222.98 | 75.73% |
| 2 | 30.03 | 29.99 | 34.5 | 51.07 | 218.69 | 223.33 | 75.54% |
| 3 | 30.03 | 30.00 | 34.4 | 51.07 | 219.18 | 223.38 | 75.58% |

SwapPss stays zero; minimum system MemAvailable is 429.69MiB. Mean blocking
atomic call is 5.95–6.09ms, lifetime maximum 17.31–17.53ms. Active KMS coverage
is about 18.3s per run; startup/static time is excluded from the FPS window.
PSS sampling wall time averages 284–286ms including ADB/proc work: diagnostic
overhead is not proven negligible and needs a lower-frequency control.

Approximate role median PSS: browser 61.08MiB, renderer 77.33MiB, GPU-role process
25.80MiB, utilities 22.60MiB, zygotes 20.17MiB, Weston 10.39MiB, supervisor 1.43MiB.
A GPU-role process can exist in the CPU/Viz path; its name is not Mali activation
proof. Do not sum role medians as a replacement for same-sample totals.

The three exits are orderly (0.584s, 0.748s, 0.595s). Stock MiniApp 1831/birth
1311 remains running and unpaused. Test app, server, forwarding, owned processes
and plane are cleaned up, kernel taint remains zero, and no GPU modules are loaded.
WPE package/user data remain untouched.

## Interpretation And Remaining Gate

Page updates and KMS completions have different tails: the approximately 51ms
KMS P95 does **not** meet a strict 50ms presentation target. This receipt is an
observed baseline, not promotion of final frame-pacing or performance acceptance.
It cannot establish physical input latency, heavy-page behavior, GPU speedup,
tearing/pixel completeness, thermal-controlled performance or a second SKU.
The earlier 277MiB Content Shell result used different hosting/viewport conditions;
no direct percentage saving is claimed from that comparison.

Next evidence must compare GPU under the same native path, examine presentation
pacing and sampling overhead, then measure physical drag-to-presentation latency.
No refresh limit, JIT, memory budget, driver or rendering policy was changed here.
No Douyin or cloud-game time was used. Full adaptation remains active.

Separate physical evdev-to-DOM observations and their limits are recorded in
`tools/CHROMIUM_NATIVE_TOUCH_TIMING_STATUS.md`; they do not substitute RAF for
input-to-KMS presentation latency.

## Sampling Control, 2026-10-16

The current `1af20c688696` engine is unchanged for this experiment. CPU runtime
`pen-cpu-m150-1af20c688696-f18c41ac` and GPU runtime
`pen-m150-1af20c688696-e44dd87f` use the previously validated native supervisor,
cooperative backend and private development exception. No driver, memory policy,
JIT, raster policy, refresh limit or kernel setting changes are made.

The identical 30Hz page now has an explicit diagnostic-only manual start.
SystemInfo, GPU mapping checks and the initial resource snapshot finish before
starting the original 3s warmup/20s workload. Duplicate starts are refused;
legacy auto-start behavior is preserved. No diagnostic page enters the AMR.

`--performance-sampling paired --rounds 6` fixes the order in advance to
`full, edges, edges, full, full, edges` (AB/BA/AB). Full sampling collects active
PSS/ticks; edges only collects before/after resources and explicitly reports
active memory/CPU as null, never as a smaller peak. Both continue lightweight
MemAvailable protection, host PID/birth/running checks and KMS STATS queries.
Counter-ring coverage is checked; core process identity changes fail the trial.
GPU mapping observation files retain the actual pre-start PID/read evidence.

Private receipts: `performance-sampling-{cpu,gpu}-20261016-a/receipt.json` beneath
`/srv/wpe-build/chromium-pen/logs`. Each engine mode uses one installation and
six real Home/reentry cycles, not six system-cache-cold starts. All twelve
cycles complete without protective memory stops or forced termination.

| Mode | Sampling | KMS FPS Median | Individual KMS P95 ms | Over 50ms Median |
| --- | --- | ---: | --- | ---: |
| CPU | full | 29.978 | 51.042 / 51.065 / 51.062 | 9.93% |
| CPU | edges | 29.989 | 51.069 / 51.050 / 51.070 | 12.50% |
| Mali | full | 29.929 | 50.984 / 51.021 / 34.186 | 5.44% |
| Mali | edges | 29.964 | 51.020 / 34.282 / 34.156 | 4.32% |

Page updates stay 30.03–30.05/s. Full-mode active median PSS is
219.35/219.77/219.82MiB for CPU and 264.96/265.71/265.58MiB for Mali. Sampled
peaks are at most 224.51MiB and 270.65MiB respectively; SwapPss is zero. These
are sampled process-group values, not continuous peaks, all driver memory or
proof that GPU saves memory. Edges snapshots are deliberately not substituted
for active values. Minimum lightweight MemAvailable is 334512KiB/307536KiB.

Removing active smaps reads does **not** remove the CPU tail. Mali's P95 crosses
the two/three-scan-period boundary as the long-tail share crosses 5%; reporting
only its favorable median would hide the failed run. Sampling can influence
the distribution, but this experiment does not locate the entire pipeline delay
or establish a statistically significant improvement. Thermal/power behavior,
different query cadence and warm-round effects remain uncontrolled. No runtime
optimization is promoted and the strict 50ms gate remains unmet.

Next measurement must correlate client submission, compositor repaint and KMS
completion before changing scheduling. Actual input-to-pixel, heavier pages,
games, portrait timing, longer runs and second-SKU performance remain open.
The existing driver-vblank observations are in `CHROMIUM_MALI_PERFORMANCE_STATUS.md`;
they are not a new physical-panel measurement in this batch.

CPU ready/Home: 1.061–1.133s / 0.572–0.602s. Mali: 1.598–1.979s /
0.770–0.958s. These are observations, not a controlled startup promotion.
All six GPU scope checks confirm Mali only in GPU/Weston. MiniApp stays running
through each trial. Test app, children, forwarding, fixture server, owned modules
and plane75 are released. `performance-sampling-recovery-20261016.json` verifies
no IPC namespaces before normal reboot and stock MiniApp/taint zero afterward.
WPE/user data are unchanged; no live site or cloud-game time is used.

AMR SHA256 (CPU, GPU):

```text
97144375ef46df4f5f2fa962ba63f47884826c92d7b26c9eaa169474c2b5004e
349791df20c08987adbd4ce4a2774c497606f3f6e31839f3bc63775f35689e68
```

Fixture SHA256: `1350741f22d59b26013fb69c3e54a2c9ba99c025a7f88ef61770ce639416ceac`.
The runtime/ABI/closure and archived hashes pass. Full npm includes the actual
runner with fake IO boundaries, manual-start/cadence fixtures, fixed pair order,
no-active-smaps checks, PID restart rejection, occupied-data preflight and native
ASan/UBSan. A failed stats probe now also closes its CDP client. This is not
engine-wide sanitizer coverage or public release approval.

`performance-sampling-stage-prune-20261016.json` removes eight AMR-byte/hash-verified
generated copies (1093871820 logical bytes), retaining packages, raw evidence,
runtimes, source, SDK and rollback artifacts.

## Native Stage Baseline, 2026-10-16

Private `frame-trace-{cpu,gpu}-20261016-a/receipt.json` records three runs per
mode on the same X7, using the unchanged engine and original benchmark. The
new backend/shell add only explicitly armed bounded timing diagnostics; no
scheduling, buffer ownership, driver, refresh or rendering policy is changed.
Runtime IDs are `pen-cpu-m150-1af20c688696-d7b14933` and
`pen-m150-1af20c688696-e403567f`. Native supervisor remains the entry, not run.sh.

The private trace ring is allocated only by an explicit start and is bounded
below 90KiB. Root-sized shell commits, repaint/render, fence setup/callback,
atomic begin/end and finish callback are observed without pixel readback or
per-frame IO. Immutable 64-record chunks export after stop. Old HOLD/RELEASE
and STATS wire layouts remain unchanged. Callback tests verify no damage, FD
lease, scanout release or in-flight mutation from trace queries. The C client
also rejects truncated/inconsistent chunks and unexpected/multiple rights FDs.

Weston uses MONOTONIC_RAW by default, whereas KMS metrics use MONOTONIC. Repaint
targets are explicitly translated with a <=1ms sampling-span gate instead of
subtracting unrelated clock domains. Pure production-state tests cover clock
translation, overflow, disabled recording, frozen commit metadata and incomplete
cycles. Native callback/client tests run under ASan/UBSan; the analyzer rejects
missing coverage, clock errors, misordered stages and fictitious source timing.

All six real runs have zero clock/overflow/incomplete errors. The analyzer covers
exactly the measured 1736 CPU and 1740 GPU completed frames. There are no repeated
or coalesced selected commit serials in these active windows.

| Stage | CPU Range Across Runs | Mali Range Across Runs |
| --- | --- | --- |
| KMS interval P95 | 51.057–51.063ms | 34.138 / 50.995 / 34.228ms |
| Client receipt to repaint, median | 10.896–10.951ms | 10.805–10.839ms |
| Renderer call P95 | 3.342–3.475ms | 2.260–2.299ms |
| Fence setup / callback P95 | 0 / 0 | 0.076 / 0.086–0.091ms |
| Atomic P95 | 8.464–8.485ms | 9.192–9.455ms |
| Client receipt to KMS completion P95 | 22.210–22.220ms | 21.795–22.127ms |

The per-frame median difference between the scheduled target and observed client
receipt is 9.675–9.677ms, matching a 16.667ms nominal interval minus Weston's
7ms repaint budget. Source review finds `start_repaint()` supplies the current
time as a fabricated frame timestamp on each idle restart. The pinned Weston
finish-frame API instead provides a NULL/INVALID path specifically for immediate
repaint when no valid timebase exists. This is a concrete candidate for a small
separate A/B fix, not yet a claim that all tail latency is explained or resolved.

These timestamps begin at compositor receipt, not evdev input or Blink/Viz
submission. Fence/setup/finish measurements include CPU and event-loop work.
The trace proves metadata association and completed-KMS coverage, not unique
pixel content, camera scanout or end-to-end input latency. Existing performance,
heavy-page/game, second-SKU/textarea, Guest and release gates remain open.

AMR SHA256 (CPU, GPU):

```text
f5bb9510bfeef816f0f3c0e426769b383c0eb464835eeae33f905b59f4298717
b3ccb544836669706df7be84e5fde7c633ca1ecd155ce60b0e112619d7fa1364
```

Full npm/check/build/ABI/closure/source gates pass; aiot-cli check retains its
existing optional cnpm warning. MiniApp, WPE and user stores are preserved.
`frame-trace-stage-prune-20261016.json` removes only eight sealed-AMR-identical
generated copies (1093883672 logical bytes). `frame-trace-recovery-20261016.json`
verifies resources/IPC are gone before normal reboot and stock MiniApp/taint zero
afterward. No cloud-game time is used.

## Idle Repaint A/B Rejected, 2026-10-16

The cooperative backend supplies the current clock at idle restart rather than
querying an actual last vblank. Pinned Weston 10.0.1 also supports NULL/INVALID
for immediate repaint without a timebase. A candidate tested that call, with
no unconditional repaint, refresh change, asynchronous KMS change, buffer-
ownership change or engine/driver change. Only `modules/pen-backend.so` differs
between its sealed runtime file manifests and the traced baseline.

The actual production callback harness runs red/green under ASan/UBSan and
checks no damage request. This verifies the candidate's chosen API argument,
not that the old call violates the API or that the candidate improves latency.

Private receipts are `idle-repaint-cpu-20261016-a/receipt.json` and
`idle-repaint-gpu-20261016-b/receipt.json`. Each has three complete active
windows, fixed 960x222 content, unchanged 30Hz fixture and edge-only resource
sampling. Trace coverage is exact: 1736 CPU / 1739 GPU frames, zero clock,
overflow or incomplete errors, and no repeated/coalesced selected client serials.

| Mode | Client To Repaint Median, Baseline → Candidate | Client To KMS P95, Baseline → Candidate | Candidate KMS P95 |
| --- | --- | --- | --- |
| CPU | 10.896–10.951 → 2.633–2.773ms | 22.210–22.220 → 22.045–22.091ms | 51.071 / 51.081 / 51.082ms |
| Mali | 10.805–10.839 → 3.830–3.899ms | 21.795–22.127 → 21.592–21.596ms | 34.142 / 34.151 / 51.035ms |

KMS FPS remains 29.994–30.031 CPU and 29.778–30.012 GPU. Earlier repaint mainly
moves waiting into the blocking commit: atomic P95 rises from 8.464–8.485 to
16.786–16.993ms CPU, and from 9.192–9.455 to 15.603–15.612ms GPU. No meaningful
end-to-end improvement is established; the strict 50ms gate still fails. Longer
main-loop blocking is an additional concern. Edge sampling cannot establish an
active memory/CPU benefit. GPU ready times are 2.335/2.008/1.979s, not a controlled
startup promotion against the earlier 1.928/1.994/1.564s observations.

**The candidate and its argument-specific test are rolled back.** The backend
and tests remain byte-identical to the traced baseline; the platform is rebuilt
from those restored sources. No new production toggle or abandoned branch is
added. The generated private patch `idle-repaint-candidate-20261016.patch` has
SHA256 `6be3abf3b342982f1b490b018c48965005ee43dcb7bd1d936d14ab2a79dffea8`.
It is evidence for reproducing the rejected experiment, not an accepted fix.
The rebuilt backend exactly matches the baseline ELF SHA256
`7472e4bc9e465a0eb36eb7731defa3890a725478d9fdd4b1baaf37d1e759f5ea`.

Retained candidate runtime IDs are `pen-cpu-m150-1af20c688696-fcb3581a` and
`pen-m150-1af20c688696-464fcc74`. AMR SHA256 (CPU, GPU):

```text
1ec2ae4a33d81340e886df44f8d37259a6404eb5e76f673674bea41eace8c844
2e11312b6634af06e5da8ec6d21751432e5f9d40c128b2072b55b28d618e12aa
```

The first GPU attempt (`idle-repaint-gpu-20261016-a`) retains two valid windows
and a failed third window: its final content height is 266 rather than 222px.
The original geometry assertion correctly rejects that attempt. It is not
three-run acceptance, is not silently filtered into a passing aggregate, and
does not prove why the toolbar/content geometry changed. Its evidence remains
on disk. Owned resources and IPC are verified absent before the normal recovery
reboot recorded in `idle-repaint-first-recovery-20261016.json`.

Both modes pass native launcher rejection, source/ABI/closure and packaging
checks; full npm/check passes with the existing optional cnpm warning. Passing
these gates is not performance promotion. Next work must correlate real display
completion and client scheduling rather than only move a software timer. Physical
input/pixels, portrait, heavy pages, longer runs and the second SKU remain open.
`idle-repaint-final-recovery-20261016.json` verifies all owned children, modules,
plane75, forwarding, test app and IPC are absent before normal recovery reboot;
the stock MiniApp is running afterward with taint zero. WPE/user data remain
unchanged. Neither a live site nor cloud-game time was used.

Cache cleanup first verifies every duplicate staging file against its retained
AMR and verifies the archive SHA256 against its receipt. The report
`idle-repaint-stage-prune-20261016.json` removes eight generated trees totaling
1093883544 logical bytes, not source, SDK, canonical runtimes, evidence or rollback
packages. Filesystem free space after this cleanup is approximately 27GiB on
the build partition and 16GiB on /home; unrelated projects' caches are untouched.

## Hardware Clock Experiment, Not Promoted

After the read-only sequence-query gate, a separate candidate sampled real
`drmCrtcGetSequence()` timestamps for idle restart and finish notifications. It
selected CLOCK_MONOTONIC only when that API/capability was usable; missing,
future, stale, regressing or inconsistent runtime samples produced INVALID
feedback rather than fabricated hardware success. An initially unavailable API
retained the software path. The commit, fence, buffer lifetime and refresh rate
were unchanged. Production callback and clock-validation tests passed under
ASan/UBSan, as did the full suite, native launcher, ABI/closure and packaging.

`hardware-clock-{cpu,gpu}-20261016-a/receipt.json` retains three complete windows
per mode: 1730/1739 covered frames, no trace clock/overflow/incomplete errors.
Only the backend ELF differs from the earlier baseline runtime files.

| Mode | KMS FPS | KMS P95 ms, All Three Runs | Client Receipt To KMS P95 |
| --- | --- | --- | --- |
| CPU | 30.022–30.026 | 51.068 / 51.053 / 51.069 | 22.244–22.416ms |
| Mali | 29.898–29.971 | 34.170 / 34.145 / 34.163 | 21.809–21.880ms |

CPU's long intervals persist; end-to-end client/KMS latency is essentially
unchanged. Mali's three P95 observations are favorable, but the baseline already
varied across that threshold. This is not sufficient evidence to promote a new
clock path. A sampled last vblank also does not identify the exact presentation
event of a particular framebuffer. The candidate and candidate-only tests are
removed from production, with no additional runtime toggle. The original backend
source and capture tests are restored before the separate ownership-check work.

Retained runtimes: `pen-cpu-m150-1af20c688696-f7425031` and
`pen-m150-1af20c688696-79423050`. Candidate source is recoverable from the private
`hardware-clock-source-20261016/` directory, including its new header/test;
`candidate.patch` SHA256 is
`ad6db4ed9d85954a9cad7e033596ba4fcb8349c39dbbba784277280582c94cf8`.
AMR SHA256 (CPU, GPU):

```text
c5538afe387a41dfa8ba667379331b0359ecf790073a11193acf5af7961ea6e6
42081380714c9ac4c43036b093c223bdca4ef05e8477daf956fae3163d977e81
```

`hardware-clock-recovery-20261016.json` verifies children, owned modules, plane75,
test app, IPC and forwards released before normal recovery reboot, and stock
MiniApp/taint zero afterward. WPE and user data are preserved. Physical latency,
heavier pages, portrait timing and the second SKU remain unaccepted.

## Fresh Ownership Without Metadata Re-query

`pen_kms_open()` already resolves property IDs for the selected DRM plane. Those
IDs remain stable for that open object, but `still_owned()` previously called
the full selection inspector before every present/disable, re-reading plane
formats and every property name. It now reads fresh `drmModeObjectGetProperties`
values using the resolved FB_ID/CRTC_ID, then performs the unchanged current
CRTC/mode check. **Only metadata is reused; ownership values are never cached.**

The actual production KMS test first fails against the old implementation's
re-query. Ordinary and ASan/UBSan runs now verify zero post-open property-name or
plane-format queries (13 name queries and one plane query per check in that
fixture before the change). Missing/duplicate critical IDs, excessive counts,
read errors and unexpected 64-bit FB/CRTC values fail closed before any commit.
The full-width comparison also avoids accepting an aliased high-bit value by
truncation. Failed present/disable retains the old FB; takeover, mode changes,
TEST_ONLY failure and primary/cursor/CRTC non-interference tests remain.

Receipts `ownership-cache-{cpu,gpu}-20261016-a/receipt.json` use the unchanged
engine, fixture, geometry, memory policy and edge-sampling protocol. Each mode
completes three Home/reentry rounds with MiniApp active. Trace coverage is exact
(1733 CPU / 1740 GPU frames), with zero clock/overflow/incomplete errors or
repeated/coalesced selected client serials.

| Mode | KMS FPS | KMS P95 ms, All Three Runs | Client Receipt To KMS P95 |
| --- | --- | --- | --- |
| CPU | 30.011–30.024 | 51.070 / 51.061 / 51.040 | 22.112–22.236ms |
| Mali | 29.957–30.052 | 34.155 / 34.145 / 34.238 | 21.827–21.902ms |

These observations are comparable to the earlier baseline, not proof of an
end-to-end speedup. The definite saving is removal of redundant metadata calls
and their allocations. KMS wrapper mean remains phase-dependent (5.778–5.943ms
CPU, 6.456–6.651ms GPU); do not present it as an isolated syscall benchmark.
No active PSS/CPU samples are collected here. CPU's 50ms gate, actual physical
input/pixels, complex pages, portrait timing, long runs and the second SKU remain
open. The hardware-clock experiment is not included in these packages.

Runtimes: `pen-cpu-m150-1af20c688696-1c77fabb` and
`pen-m150-1af20c688696-a3fbc5de`. Compared with the original traced baseline,
only `modules/pen-backend.so` changes among runtime payload files. CPU/GPU AMR
SHA256 (separate private test packages, WPE default unchanged):

```text
e5b92d6b948facaa3b93e36e067a78764e68fee2b1da5344b337e0bc465b13c6
8119a7b6337c1226ad485bf6479a437e16df2f2575ca10e5660129f93f727799
```

Full `npm test`, aiot-cli check (existing optional cnpm warning), source/ABI/
closure, native-launcher rejection and archived runtime checks pass. These are
private development packages, not public security/license promotion. The native
supervisor remains the launch path, without run.sh. No live site or cloud-game
time is used; WPE and user stores are preserved.

`ownership-cache-recovery-20261016.json` verifies owned resources and IPC gone
before normal reboot and stock MiniApp/taint zero afterward. The pruning report
`ownership-cache-stage-prune-20261016.json` removes 20 sealed-AMR-identical staging
trees (2690326486 logical bytes), retaining packages, manifests, source, SDK,
canonical runtimes and rollback evidence. Build-partition free space is about
25GiB afterward; /home remains about 16GiB free. Unrelated caches are not touched.

## Owned Overlay Event Feasibility, 2026-10-16

The current backend still uses blocking atomic replacement. Before changing
its resource lifetime, the independent `pen_kms_event_probe` tests this firmware's
actual `NONBLOCK | PAGE_FLIP_EVENT` behavior on a privately allocated overlay.
Production KMS selection, fresh ownership and request construction are reused;
the request helper extraction does not change production commit flags, waits or
buffer retirement. No asynchronous runtime or scheduling optimization is
promoted by this experiment.

Private receipt `kms-event-feasibility-20261016.json` records a three-frame
smoke test and three full runs of 120 blocking plus 120 event-driven submits.
All 363 events match the selected CRTC/operation, use valid monotonic timestamps,
and complete before another submit. All four cleanups disable owned plane75;
the complete DRM state, stock MiniApp PID/birth, modules, taint and forwards
match their pre-test values byte-for-byte. No browser, GPU module, mode change,
WPE data, cloud game or live site is involved.

A separate identity-checked SIGTERM trial stops after 120 blocking and 22
completed event submissions. It reports EINTR and confirms owned-plane disable.
Its original strict whole-state comparison fails because MiniApp normally swaps
primary FB127/001001c2 to its known FB125/00100000. The failed receipt is retained.
`kms-event-cancel-audit-20261016.json` independently verifies these are the only
changed bytes, using the two previously documented MiniApp-owned identities;
mode, geometry, every other plane, process birth, modules and taint are unchanged.
No broader normalization is introduced. This checks bounded cancellation and
cleanup, not the precise point at which SIGTERM interrupted a submitted frame.

In the full runs, blocking ioctl duration is approximately one 17ms driver
interval. Nonblocking submission is tens of microseconds; completion still
arrives approximately one interval later. This removes a kernel-capability
uncertainty and supports integrating event-driven presentation into the real
Weston backend. It does not establish lower browser latency or solve the 51ms
presentation tail: this producer submits immediately after each completion,
has no renderer, and never rewrites its two initialized color buffers.

Next integration must hold source and destination lifetimes through actual
page-flip completion, permit only one in-flight commit, drain safely at shutdown,
preserve new damage during the wait, and distinguish submit from presentation
timestamps. Merely adding NONBLOCK to the current synchronous API would release
the previous framebuffer too early and is explicitly not a valid implementation.
Actual browser CPU/GPU A/B and existing input/media/capture regressions remain
required before promotion.

Host tests compile the actual diagnostic controller with ASan/UBSan and dispatch
a real libdrm flip packet through a pipe. They check callback FD/CRTC identity,
invalid/old/future/duplicate timestamps, HUP, deadline and cancellation. Existing
production KMS tests retain primary/cursor/CRTC non-interference, fresh ownership,
mode change, TEST_ONLY failure and retained-failure checks. The ARM64 diagnostic
passes the ABI gate. The probe and private receipt bind both its source and the
production request source plus libdrm/binary hashes. No test tool is bundled in
the browser AMR.

Full npm passes, and the request-helper refactor rebuilds the platform locally
with its source/compile/ELF manifest verified. Backend SHA256 is
`1cacbd4988455196f2523ac497a4f56651b2dbf4cc5685754fddfb3f8bf5b125`;
both it and the diagnostic meet the AArch64 GLIBC/GLIBCXX gate. This is not a
new browser AMR or an engine rebuild: canonical runtimes and installed WPE remain
unchanged. First-SKU normal and cancellation probes release all owned objects
and temporary files without loading modules or rebooting. Second-SKU completion
events, real asynchronous backend lifetime and performance remain unaccepted.

## Archived Event-Driven Backend Experiment

The rejected prototype is preserved in commit `52a5e76`; its build option and
queue implementation have been removed from the active tree. Use that commit
and its pinned manifests only for deliberate isolated replay, not the current
build script. The selected macro was bound into the actual compile-command/
platform/runtime manifest. No experimental path was made the default and no
mapped device library was replaced. Independent 8450 packages remain separate
from WPE.

The prototype separated queueing from completion. Queue success set only
`pending_fb`; `current_fb` remains the retained scanout. A validated page-flip
event plus fresh FB/CRTC/mode ownership checks promotes the target and permits
old GPU-BO/FB release. Both blocking present and disable reject a pending commit.
Weston permits one submitted CPU/GPU target; pending targets cannot be rewritten
or leased by capture. New source damage during GPU-fence/page-flip waits is not
cleared by the completion callback.

FD/CRTC identity, monotonic event time and forward driver sequence are checked.
The microsecond event timestamp is compared against a rounded start, not a
nanosecond value that can reject a valid same-microsecond completion. Sequence
comparison handles long static-page gaps and 32-bit wrap; presentation MSC is
extended to 64 bits. Duplicate/older events cannot complete a newer target.
Queue failure, HUP, invalid completion or timeout never releases pending/live
storage. Shutdown removes event sources, drains for at most two seconds, then
disables only the owned plane; failed drain/disable retains backing resources
until process exit rather than pretending they are reusable.

ASan/UBSan tests compile the actual KMS and backend implementations. They cover
one-in-flight admission, enqueue/TEST_ONLY failures, ownership/mode changes,
completion-only BO/FB release, CPU capture refusal, later damage preservation,
old/foreign events, sequence wrap/static gaps, timeout/HUP, and successful/failed
shutdown drain. Existing capture lease/deferred damage tests remain. This is
not a sanitizer build of Chromium or proof of physical panel pixel integrity.

The first combined experiment is **not promoted**. Its event backend also used
the driver's event clock/direct finish scheduling, confounding the submission
comparison. `async-kms-performance-matrix-20261016.json` records all four source-
and-archive-verified variants: CPU remains about 30fps/P95 51ms; Mali's event P95
35.5--38.1ms versus blocking 34.2ms fails the 5% non-regression gate. Reports and
intermediate packages remain intact. The revised experiment keeps the original
software presentation clock and 1ms finish schedule in both modes, changing
submission/lifetime only. Driver timestamps validate completion but are not
substituted for that existing scheduling clock. GPU follow-up uses fixed
AB/BA/AB ordering of three fresh test installations per mode; CPU uses three
rounds per installation. These are not randomized or thermally controlled tests.

Trace `atomic`/`atomic_mean_ms` for an event backend covers queue preparation
through completion-callback observation, not just the nonblocking ioctl. Do not
substitute the standalone probe's tens-of-microseconds submit cost for browser
input-to-presentation latency, active memory or frame pacing. Final performance,
input, media/rotation and second-SKU gates remain separate.

The revised run also fails promotion. In
`async-kms-pacing-performance-20261016.json`, each CPU mode completes three
rounds and each GPU mode completes three fresh installations in AB/BA/AB order.
All engine/payload/source checks pass; only `modules/pen-backend.so` differs
within a CPU or GPU pair. Logs confirm the actual mode in every generation,
with no presentation failure, drain error, GPU fallback or missing trace coverage.

| Mode | Blocking KMS P95 ms | Events KMS P95 ms | Events client-receipt-to-completion P95 ms |
| --- | --- | --- | --- |
| CPU | 51.054 / 51.052 / 51.068 | 51.077 / 51.067 / 51.072 | 22.929 / 22.560 / 22.714 |
| Mali | 34.187 / 34.161 / 34.157 | 51.025 / 51.015 / 50.992 | 23.609 / 23.520 / 26.155 |

Frame rates stay approximately 30/s. The same software clock and finish timing
therefore do not make the event path a non-regressing replacement. Separately,
`async-kms-pacing-latency-20261016.json` records three real-input rounds per CPU
mode: MOVE dispatch P95 is 13.3/12.8/13.7ms blocking versus 15.2/16.6/16.7ms
events. Each round has 18 balanced DOWN/UP contacts with no cancellation or
unfinished contact; it is still DOM dispatch/RAF, not input-to-KMS latency.

`async-kms-full-queue-trial-20261016.json` measures the entire production queue
API including fresh ownership/mode reads: 0.075--0.078ms average in three
120-frame runs, versus about 16.9ms blocking. All 363 completions and cleanups
pass with DRM/host/modules/taint unchanged. This confirms that cheap submission
alone is insufficient; it does not justify claiming browser responsiveness from
the standalone probe. The phase-A source snapshot is independently hash-matched
to its original build receipt; phase-B source/flags and all immutable packages,
receipts and negative results are retained for replay.

The experiment is rolled back, not retained as an unused production branch.
Its results must not be used to claim the 50ms,
physical-input/pixel, long-run, game or second-SKU gates passed. First-SKU CPU
and GPU coverage does not replace those remaining acceptance requirements.

## Shutdown Callback Cancellation

One independent cleanup bug found during this work is repaired on the retained
synchronous backend. When plane disable fails, or GPU work is still uncertain,
the old path intentionally retains buffers but also leaves its finish timer
(and, on the plane-disable failure path, fence watchers/timer/FD) alive. These
callbacks must not access a compositor being destroyed or attempt a new present.

`disable()` now cancels its finish timer and fence sources before either failure
return. Closing the fence FD is not treated as rendering completion: unknown
GBM/FB storage remains retained, and a failed plane-disable keeps current_fb.
No refresh, frame scheduling, renderer, input, memory or media policy changes.
The actual backend ASan/UBSan harness first fails against the old implementation
(`backend-shutdown-sources-red-20261016.log`). It now checks all three branches:
plane-disable failure, pending GPU BO and GPU fault. All callback fields become
null, the owned FD is closed exactly once, and no retained BO/FB is released.
This is real-code failure injection, not a claimed device fault reproduction.

The retained fix is `5a17366`. Backend SHA256 is
`507febe2ff3e0d98346d42fcce597062ac28124235a724bf87a3eb39d0b88753`.
Full npm, actual native sanitizer tests, local platform build and source/ELF
manifest checks pass. The unchanged engine/JSAPI are packaged into independent
CPU/GPU runtimes `pen-cpu-m150-1af20c688696-98affef7` and
`pen-m150-1af20c688696-ada29cac`; ARM64 ABI/closure and archived payload checks
pass. No event option or queue API remains in the active backend/build script.

`backend-shutdown-sources-device-20261016.json` records two normal hardware
rounds each for CPU and Mali: configured touch/scroll/multitouch, control-center
input suppression/recovery, triple-pair toolbar/fullscreen, natural global IME
confirmation, ready and orderly Home. CPU ready/Home observations are
1.099/0.684s and 1.138/0.543s; GPU 1.956/0.960s and 1.994/0.964s. Both GPU scope
checks confirm Mali composition/WebGL progress and isolated mappings. These are
functional regressions, not a performance baseline or forced GPU-failure test.

Final CPU/GPU AMR SHA256:

```text
3cdbefcb3a843d3bcc139ec9c16b67192f2ecf27de40bfefcdfeb91b3069f53b
2a5ae84ea1a9de73616cb9e321931da56808d2a2d77ad25115ef1125f7632e0b
```

The recovery report verifies no owned children/modules/plane75/IPC/forward/test
app before normal post-GPU reboot and stock MiniApp 1828/birth1312, taint zero
afterward. The fixture server is closed. WPE/user data and system settings are
untouched; no Douyin or cloud game is used.

`async-kms-source-audit-20261016.json` binds original receipts to prototype Git
sources without modifying those receipts. Two hash/content-checked stage prunes
remove 64 generated duplicate trees (8573613196 logical bytes). Eight rejected
runtime copies (2122799016 bytes) are additionally verified against their sealed
AMRs and removed. CPU/GPU file-byte/mode restoration is exercised with real
temporary files; directory/mode/file indexes remain under
`logs/async-kms-archived-runtime-index-20261016`. Tests can replay the preserved
AMRs directly. All AMRs, receipts, SDK/source, previous working baselines, latest
fixed runtimes and rollback directory remain. Root free space is about 22GiB;
unrelated home-partition caches are not touched.

Remaining gates are not waived: the strict CPU 50ms tail, actual input-to-pixel,
heavy pages/games, longer runs, textarea firmware and another SKU remain open.
Source review also confirms the bring-up lifetime guard: JSAPI still supplies
`CHROMIUM_TEST_TIMEOUT=600`, and the supervisor accepts only 15--600 seconds.
This prevents a single 15-minute acceptance run. The old implementation actually
reports deadline expiry as `143/host_stop`, not 124; the native lifetime regression
test reproduces this mislabeling. Separating ordinary-session lifetime from explicit bounded diagnostic
runs is a subsequent lifecycle task, not part of this renderer cleanup fix.

## Earlier Artifact And Tests

Runtime `pen-m150-940d82e4a52c-c9916d58`; engine unchanged from the startup/search
batch. Backend SHA256 `0beab7817ff057b9981d4a4d82894250dd0802b72dd15e5a48870bd9a9d94956`.
Capture tool `f1b1999961da7e709a87d258e9d8712d26cf97be0eb14926ff8d7daebea74b1c`.
AMR `miniapp-gdgub1n2/8001779591038450.1_0_0.amr` under the private package root,
SHA256 `f322c2809457c44286d093e551ca8fa63103de7af794432c3186e1b151114009`.
Fixture `79ffe2d9f6fc872c869976745b04c8c09d3d5e434dc12b228bb39db7b7caf7d9`.

Tests execute production capture callbacks and metric functions under ASan/UBSan,
including stats during pending GPU rendering without damage/FD lease, ring wrap
and clock failure. Python tests reject stale/missing PSS, suspended processes,
PID reuse, interval loss and counter/clock reversal. Fixture tests verify 30Hz
cadence and native no-POST behavior. Preflight refuses occupied data. Full npm
tests, platform source manifest, 85 ARM64 ELF ABI/closure and AMR hashes pass.
This is still a private no-sandbox/media-development package, not public release.
