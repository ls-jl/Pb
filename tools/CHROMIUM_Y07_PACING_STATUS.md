# Y07 Native And Wayland Pacing Diagnosis

## Engine44 Renewal, 2026-10-21

The color-fixed44-patch engine still reproduces the native portrait dense-page
tail. This is a new bounded diagnostic, not a speed comparison against older
engines and not promotion of the rejected external-BeginFrame experiment.
No native implementation, runtime, GPU/MPP, refresh, memory or input policy
changes. Only the host analyzer gains an explicitly selected single diagnostic
round; its default still requires three complete ordered rounds.

Frozen engine/runtime/JSAPI identities are those in
[engine44 capture evidence](CHROMIUM_COLOR44_CAPTURE_STATUS.md). Fresh diagnostic
AMR `packages/miniapp-qg0jx7oo`, SHA256
`fcf696192f0dd48d41322f25a89d9fcbf33822596c95b1bc4b65f1ef528e4659`,
uses a600s lease, owned loopback rotation fixture and explicit worker-v1
visibility experiment. It does not import WPE data or change the ordinary pack.

Only Y07 `7G12000010905426`, AArch64568x1210/framework180, is operated. The
programmatic30Hz workload prepares480 cards,96 image patterns and480 decoded
images; its native content viewport is568x1130 with the80px toolbar. One20s
window uses edge-only resource snapshots and explicit GPU/Wayland/main-frame
tracing. It is not physical input, active peak-memory/whole-process CPU,
three-repeat performance or a real-site test. Full host tests start **after**
the trace export, not during its active window.

### Measured Boundaries

The10,263,307-byte protobuf fits the16MiB trace buffer, has no reported loss/
error stats, and proves exact native/MONOTONIC clock alignment. The pinned
host processor and both actual analyzers validate hash, size and identity.
All550 completed native frames join unique renderer/display/backend IDs;
repeated client frames are0. Scoped maps confine Mali to GPU/Weston, and actual
composition/WebGL/geometry checks pass in four fresh rotation sessions.
Fifteen stopped image colors match exactly; this is not all-frame pixel or
physical no-tearing acceptance.

| Diagnostic observation | P50 | P95 |
| --- | ---: | ---: |
| KMS completed-frame interval |33.764ms|67.530ms|
| Backend renderer call |3.993ms|6.194ms|
| Backend fence callback delay |0.087ms|0.129ms|
| Blocking atomic call |4.269ms|16.708ms|
| Generate-to-KMS stage latency |34.860ms|61.899ms|
| GPU batch dependency-ready delay |0.010ms|8.754ms|
| GPU fence worker wall / valid CPU |3.134 /0.071ms|6.895 /0.127ms|
| Fence worker reply queue |0.172ms|4.634ms|
| Drawn Renderer main wall |19.774ms|45.864ms|
| Drawn Renderer valid main CPU |19.077ms|43.257ms|
| Drawn Paint lifecycle |11.321ms|35.129ms|

Page content updates28.786/s and completed KMS commits29.107/s remain distinct;
RAF is44.528/s. Over50ms KMS intervals are28.18%, P99 is84.303ms. The fixture
caps content updates at30Hz and cannot establish a60fps engine ceiling.
Quantiles overlap and must not be added into a fabricated end-to-end latency.

Exact main-frame joins cover852 complete scopes:548 first-draw attempts and304
aborted, zero unknown terminals. Five inconsistent thread-CPU observations are
excluded only from CPU distributions, not wall frames. The preceding cache repair
is not inferred to repair this tail; current Paint and downstream waits remain
material. The narrower Blink/recording categories are not enabled, so missing
PaintTree child scopes stay unknown rather than zero or proof of one hot method.

The next optimization must measure the recording/cache work inside native Paint
and distinguish its CPU cost from downstream queue/fence waits. Do not repeat
rejected finish-timer/worker-count/NONBLOCK/external-clock candidates without
new evidence. Y07's existing perf5.10.160 reports `<not supported>` for owned
`/bin/true` task-clock and cycles:u probes; the absent perf sysctl alone is not
used to claim all profiling is impossible. No kernel/governor changes occur.

### Analyzer And Cleanup

`analyze_pipeline_trace.py --single-diagnostic-round` admits exactly round0,
with unchanged frame-count/clock/loss/hash/flow/fence validation. Its default
rejects this one-round receipt before creating output. Missing/duplicate native
directions, missing/reordered/repeated rounds, boolean indices and unsupported
counts fail the production selector tests. Both modes always report
`performance_accepted=false` and `physical_input_latency_accepted=false`.

The actor returns orderly Home and removes8450/data, fixtures and forwarding.
Independent read-only audit confirms MiniApp273/birth89 remains DRM master,
primary54 active, plane75 off, no browser/Weston/supervisor/copy process, no
added modules, GPU suspended/utilisation0, PDM closed, MIC OFF and taint0.
Orange/PenChat is not operated. Verified archive-identical staging cleanup
removes601962210 logical bytes while preserving AMR, runtime, SDK, sources,
rollback and evidence. This is not a physical-space or full-goal claim.

Private evidence root:
`/srv/wpe-build/chromium-pen/diagnostics/color44-y07-dense-pipeline-20261021-a`.

| Receipt | SHA256 |
| --- | --- |
| `receipt.json` | `da2025177b4b64c349dbf503d100f786c6d11a9d51017a3e78fb7cd81bc98df7` |
| `performance-native/pipeline-0.pftrace` | `ab157e8422185388fff953c37a6224b900cc3d291fd9191f63ecd7cb982c3ce2` |
| `pipeline-analysis.json` | `27aef3de78e3dab7da4c49067cb336f7e101ada3cdf342ca8238c7ea621b0b6a` |
| `main-analysis.json` | `c0631d5de74db2b055a9dafb37157d98fe3a782c372e1b6f9b15350c104d07cc` |
| `default-three-round-refusal.log` | `b192bfb40843972ba1103c38959f9611dd55221f67f37a3312b1a557d3a79b66` |
| `staging-prune.json` | `bbeb8fc65e82147c97eb38d55af55dde1ca7595db55c0609ee36d0e4cf45e9be` |
| `final-audit.json` | `3eac0b7671d54fd392babe05c16e12cf3317e70d2e90074dc05677d2db138405` |

The broader performance, physical scanout, current other-SKU/default-direct,
IME capability, safe KO teardown and public-delivery gates remain open.

Full `npm test` passes with actual-source native sanitizer checks and all
repository gates: log `logs/color44-dense-pipeline-host-tests-20261021-a.log`,
SHA256 `301b8a85cc45481741915d4aa5cd76a7f540872b8de8d81a8da6ac0ffbc224ca`.
`npm run check` exits0 with existing cnpm/Node advisories; log SHA256
`73dd682f57b7684779c4a211cfcb9d9434975cf0a7763af0b33a1166cf8caeee`.
Neither source tests nor conditional skips are wider hardware acceptance.

### Current Trusted Short-Swipe Follow-up

The same engine/runtime/JSAPI subsequently runs the existing explicit ten-second
physical-scroll/paint-recording diagnostic. Separate AMR `miniapp-w4s_qr4k`,
SHA256 `a3a3bc6343f25f2190f6d39d2d2fa4ac3fe2b7ec2c1c3f6826f60d4ed625f1ca`,
changes only diagnostic fixture parameters. Native settings disable toolbar
auto-hide **inside fresh test data**, fixing568x1130 throughout measurement;
there is no live user-database edit. The viewport is not resized per swipe.

Twelve physical180ms swipes at600ms cadence yield12 starts/12 ends, zero
cancels/invalid/late contacts,36 DOM moves and111 scroll events over7292px.
DOM moves are coalesced observations, not a raw evdev packet census. Automatic
scroll calls remain0. All15 settled image points match exactly. Geometry and
Mali progress checks in the other three directions are finite functional checks,
not additional physical-scroll windows.

The10,104,586-byte loss-free trace joins327 fresh native frames and every first
scroll update by actual display IDs. Input timing starts at Chromium generation,
not a hardware interrupt or optical observation:

| Input cohort | Matched / observed | Generation-to-KMS P95 |
| --- | ---: | ---: |
| First scroll update |12/12|127.384ms|
| Regular scroll update |97/132|133.807ms|
| Inertial scroll update |203/243|135.741ms|

The35 regular/40 inertial records without a display ID remain unassigned, not
fabricated as presented or lost. The absolute latency target is still failed.
DOM DOWN/MOVE dispatch P95 is87.1/58.4ms; these are different timing boundaries
and are not added to the above quantiles.

277 complete main scopes comprise196 first-draw attempts/81 aborted/zero
unknown terminals. Seven inconsistent CPU samples are excluded only from CPU
distributions. Drawn main wall/valid CPU P95 is56.205/49.243ms. PaintTree P95
is35.175ms; native Paint reporter union is29.289ms across193 observed frames,
while per-frame unaccounted PaintTree P95 is1.202ms. The three missing Paint
reporters stay unknown. Native Paint includes traversal, cache and recording,
not proof of one specific hot function or GPU shader cost. Backend renderer,
fence-callback and blocking-atomic P95 are7.873/3.837/16.937ms. Main painting
and downstream waiting must both remain in the investigation; none of these
overlapping quantiles is an additive latency budget.

This renews the **failure**, not a speedup, short-swipe performance or optical
tearing acceptance. No skipped fence/paint coverage, lower refresh or CPU
fallback is introduced. The next useful engine diagnostic is bounded attribution
inside PaintLayerPainter/cache search, rather than another aggregate-FPS run.

Actor, source hashes, trace/loss checks and independent final audit are under
`diagnostics/color44-y07-physical-paint-20261021-a`:

| Receipt | SHA256 |
| --- | --- |
| `receipt.json` | `751252c9eaea4547985029e5d2041fc4d8ea4fcd96e823a8ad89308b0e7eb99b` |
| `performance-native/pipeline-0.pftrace` | `a0f6651b43a75053c11a42b4c5451b3aa4939eeb0aad13182fb29c7f818d9c9b` |
| `main-analysis.json` | `3def5dd437739dee896af054f1b4b986dd0de7a02a27352328d02f9134584227` |
| `input-analysis.json` | `9a683623ad0e27593df424a7ee314e985a307565fc887df65d419bb8bfa9ff75` |
| `pipeline-analysis.json` | `4ed91d9c0da1b7cb6f8bf81531b9b3a4fe33779a6c76de37c92e4d54a236e0eb` |
| `final-audit.json` | `dc18c6827189a7ed57c336223700ed5f7ea20c3ba6b9ef9cf72c53c09737b358` |
| `staging-prune.json` | `ed98dcab0785ca9a0ef8fc367f109576588142a41983a7645c42ee6816fe715d` |

The actor removes its app/data, fixture and forwarding; the second independent
audit again verifies MiniApp273/birth89/master/primary, plane75 off, no owned
process, GPU suspended/load0, PCM closed/MIC OFF and taint0. Another601962210
logical bytes of archive-identical package staging are pruned. AMRs/runtime,
SDK/source/rollback and evidence remain. No phone, Orange, WPE user data,
camera/mic stream or paid game is operated. The same frozen code and full host
test result above apply; only this evidence/documentation is added afterwards.

## Historical Diagnoses

Follow-up: [actual-source monotonic clock repair and rebuilt trial](CHROMIUM_WAYLAND_CLOCK_STATUS.md).
Historical prototype failures below remain rejected evidence, not silently
reclassified as repaired or accepted.

## Device And Immutable Inputs

2026-10-17. Mutating tests target only Y07 serial `7G12000010905426`,
`aarch64`, system panel `568x1210`, framework/touch rotation `180`.
Landscape serial `MEB0400008900794` receives read-only identity/health checks.
The additional serial `JDA0700006552216` is **armv7l** and receives no ARM64
installation. All report the misleading ADB model `Nexus_4`; that string is not
a device discriminator. Tests always address an explicit serial.

No engine, frontend, driver or platform production code changes in this batch.
Engine remains `9996b05a161c...`, JSAPI `a0e243d31a82...`. Reused sealed CPU
`miniapp-io2lvdos` and Mali `miniapp-9y6tvjjj` archives retain the full hashes in
`CHROMIUM_Y07_DENSE_PERFORMANCE_STATUS.md`. WPE and existing user data remain
untouched. There is no Douyin, cloud game, MiniApp pause or modeset.

## Read-Only Refresh Observation

The existing `pen_vblank_probe.c` opens the DRM node for observation, requests
120 relative vblanks and checks the CRTC sequence API. It does not take master,
change a mode or submit a plane. The driver measures about `59.222Hz`, with
vblank P50/P95 `16.886/16.888ms`; nominal mode timing is `59.820Hz`.
Sequence ioctl call mean/max is `0.0035/0.0178ms`.

Private evidence is `y07-vblank-readonly-20261017-a` under the log root.
The source SHA is `b543456f434e45ca7ea93b6b745afa14e00b598950c41209176f15ce3b9d10b5`;
probe SHA is `30f177066dbd4fe74919475eddb2df1484215c6db20caaa6a009e11349501969`.
Its temporary device directory is removed. This establishes an observation,
not a reason to change the refresh rate or repeat rejected timestamp patches.

## Current Native CPU Trace

`y07-dense-native-trace-cpu-20261017-a` completes three native-portrait,
20-second dense-page windows, plus the existing four-direction geometry,
corner-touch and orderly Home checks. Collector is commit `a42ea20`.

There are 1,592 selected native frames, no repeated client frame, coalesced
commit, clock reversal or trace-ring overflow. KMS interval P95 per window is
`50.80/67.55/67.54ms`; client-arrival-to-KMS P95 is `30.05/31.54/31.11ms`.
Renderer-call median is about `2.99ms`, while blocking atomic P95 is
`15.72/16.14/16.30ms`. These quantiles are **not additive**.

Sampling is edges-only and tracing is enabled: these are diagnostic stage
timings, not the earlier untraced memory/CPU or relative-performance gate.

## Current Mali Pipeline And Callback Trace

`y07-dense-wayland-trace-gpu-20261017-a` uses the same bounded native workload
and explicitly adds the Chromium `wayland` category. The collector records its
actual modified-file hashes; it is not relabeled as the later corrected driver.
The original collector is also retained as `driver-during-capture.py` beside
that receipt. Chromium traces are capped at 8MiB, with no JS stack sampling,
systrace, Network bodies or MemoryInfra dump.

`analyze_pipeline_trace.py` checks trace hash/size, pinned host processor,
absence of loss/error counters, and exact MONOTONIC/native-clock equivalence.
It joins renderer surface IDs, display IDs and a unique verified relation
between backend IDs and native serials. Missing/ambiguous IDs fail; nearest
timestamps are not substituted. Callback association requires the browser
process and matching explicit create/wait/handle owner. A missing callback is
reported as unknown, not assigned the whole queue delay.

All 1,628 selected frames correlate, with complete GPU-task coverage:

| Window | Frames | Explicit Callback Waits | Wait-Only P95 ms | Callback-To-Playback P95 ms | KMS Interval P95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 541 | 44 | 8.93 | 0.113 | 67.53 |
| 1 | 537 | 55 | 9.70 | 0.154 | 67.54 |
| 2 | 550 | 45 | 7.52 | 0.120 | 67.55 |

There are no unknown callback waits in these single-window samples. Only
about 8-10% of selected frames explicitly wait for a callback, and playback
follows the callback promptly. This does not justify removing callback
backpressure or reusing a buffer before release.

Other observed P95 ranges across windows:

- Renderer compositor-frame generation to KMS completion: `64.12-65.05ms`.
- Surface receipt to Viz draw: `10.00-10.29ms`.
- Swap request to GPU post-submit: `10.56-11.91ms`.
- GPU post-submit to browser buffer-record: `9.97-11.40ms`.
- Browser playback to native client receipt: `10.64-12.15ms`.
- GPU dependency-ready wait: `7.41-8.06ms`; ready-to-batch-start `4.18-4.36ms`.

Generation excludes earlier JS/layout and hardware input. GPU task timing does
not isolate shader work or OS scheduling, and KMS completion is not physical
pixel observation. Different-stage percentiles cannot be summed. Weston logs
advertise Mali-G52 and explicit sync; its absence is not an established cause.
The remaining post-submit/IPC/compositor delays need explicit frame-bound
attribution before a production scheduling change.

Private recomputation output is
`y07-dense-wayland-analysis-20261017-b.json`, binding all six analysis-module
hashes as well as the processor. It reproduces the original `-a` output;
the raw device receipt is unchanged. Receipt SHA is
`186a51cfecef8483b9ce1b52a801a91eafb6d044ef7cbc63193aa50d87ec6854`.
The pinned Perfetto processor SHA is
`9370711cc6134daad77db63daf4953c75a49eab4b4a8956068f5a7ce72108adc`.

## Host Tests And Cleanup

New analyzer tests cover consistent IDs/owners, unknown callback provenance,
foreign-process events, missing GPU tasks, duplicate/ambiguous data and
nonchronological timestamps. Optional tracing remains off by default. Final
review found a diagnostic-controller indentation regression: ordinary untraced
workloads could instantiate the trace helper. The corrected lazy helper is
directly tested to perform no CDP access unless explicitly requested. The
completed GPU run had requested tracing, and its original receipt is unchanged.

Full `npm test` passes again after that controller correction; log is
`y07-pacing-final-after-controller-fix-20261017.log`. It includes the host
native-module ASan/UBSan, runtime/ABI and patch/overlay gates, not a fully
sanitized Chromium rebuild. The 28 controller/geometry, 12 trace and four new
pipeline tests also pass directly. `npm run check` returns0 with the existing
global-cnpm recommendation; it is not a device acceptance test.

Both device receipts report orderly Home exit, removal of app8450, stopped
owned HTTP fixtures and restoration. Independent postchecks find no browser,
Weston, supervisor, fixture or forwarding residue. Plane75 is disabled,
MiniApp3037/birth2040343 remains sole DRM master, crash counter stays1 and
kernel taint0. Playback volume stays134/134, amplifier0. Landscape host remains
MiniApp1804/birth1289; the ARMv7 device was only identified.

**Pacing is not fixed by this diagnostic batch.** Do not repeat the rejected
immediate repaint, sequence-clock, asynchronous commit, idle-finish or extra
raster-worker experiments without new distinguishing evidence. The prior
untraced menu/dense regression results remain valid for their own inputs;
absolute latency, sustained use, full ordinary-package parity and the overall
browser migration remain open.

## Bounded Task-Level Follow-Up

`y07-wayland-task-trace-20261017-a` reuses the same sealed Mali package and
engine9996/JSAPIa0e on Y07 only. Three20-second native dense windows add the
explicit `--performance-task-trace` option. It enables only `toplevel` in
addition to the requested pipeline/Wayland categories, retaining the8MiB
record-until-full buffer, no stack sampling, no systrace and no Network bodies.
Ordinary/untraced runs remain inert. Serialized trace files are about9MiB;
the in-process buffer cap is not a promise of identical serialized file size.
All three files have no positive non-info processor error/loss statistics and
cover the complete measured native windows. Diagnostic overhead is explicit.

The analyzer now joins GPU post-submit scopes and the ancestor Browser
`CommitOverlays` scope by display ID. It measures Browser top-level RunTask and
native Epoll scopes inside each handoff interval, unioning nested intervals
rather than double-counting them. Missing/duplicate IDs, invalid chronology or
same-process endpoints fail. Negative handoff gaps, if concurrent endpoints
overlap, are reported rather than invented as wait time. Uncovered wall time
is **not** proof of idle time: it can include untraced work, IPC or descheduling.

| P95 Observation | Window0 | Window1 | Window2 |
| --- | ---: | ---: | ---: |
| Selected native frames | 543 | 541 | 542 |
| GPU post-submit scope, ms | 0.398 | 0.403 | 0.388 |
| GPU scope end to Browser commit entry, ms | 10.284 | 11.027 | 11.994 |
| Observed Browser task overlap in that interval, ms | 0.249 | 0.285 | 0.290 |
| Source-attributed GPU fence worker wall time, ms | 6.464 | 6.940 | 7.029 |
| Same worker CPU time, ms | 0.202 | 0.199 | 0.207 |
| KMS presentation interval, ms | 67.587 | 67.583 | 67.528 |

The worker observations are aggregate tasks in the selected windows, not
individual frame associations; matching sample counts do not prove ownership.
Their source is upstream `GbmSurfacelessWayland::Present`'s actual fence-wait
PostTaskAndReply path. Browser task wall coverage is small here, so these
samples do not justify rewriting native menus or removing UI work speculatively.
Nor can the worker and handoff percentiles be subtracted or added.

There is a concrete protocol distinction in the pinned Chromium source:
`WaylandConnection::SupportsExplicitSync()` checks the DRM syncobj manager;
Weston10's advertised explicit sync is the older sync-file protocol.
The alternative implicit-sync interop path is gated by kernel>=6.0 in
`CheckImportExportFence()`. The observed firmware is5.10.160, and the actual
worker tasks confirm a client-side wait path despite Weston's log saying
explicit-sync yes. This is a compatibility/performance investigation lead,
not proof that skipping fences is safe or that every tail is a fence wait.
No capability flag, kernel check, compositor behavior or production binary is
changed. Next work must associate fence-ready, reply dispatch and buffer send
by frame ID, then compare a correct supported synchronization path; never
force capability support or remove waits based on the log string alone.

Raw receipt SHA256:
`03b0453d119b4412a22e983027631215ce5e11ccf5f901942c0fd5816f27d5a1`.
Independent analysis `y07-wayland-task-analysis-20261017-a.json`, SHA256
`978d7e3d35ad8fd5b855e54810bdb6810a66b2cf2cd67ad4148bf6f384be7a09`,
binds the pinned processor and all actual analysis helper hashes. Old receipts
and earlier analysis are unchanged. New category/refusal tests execute the real
controller, and interval tests cover nesting, clipping, foreign tracks,
concurrent scopes and invalid/missing endpoints.

Four-direction geometry, scoped Mali/WebGL and orderly Home checks also pass
their existing named scope; they are not acceptance of better pacing. Final
independent inspection confirms MiniApp3037 remains running, crash1/taint0,
primary54 intact, plane75 disabled, no app8450/data, processes, fixture or
forwarding residue and no browser-loaded GPU modules. The landscape and ARMv7
devices receive no mutations. Full adaptation and physical/performance gates
remain open.

The final frozen-source `npm test` passes, including the6 timing-analyzer,
13 trace-controller and29 rotation-controller cases and existing host native
ASan/UBSan, ABI/runtime/overlay/patch checks. Private log is
`y07-task-trace-frozen-final-npm-20261017.log`, SHA256
`4cc7321ed2a1626433ea4460895b7c0e4dfc2a042f0d57c4d543ee41f5443fdc`.
`npm run check` returns0 with its preexisting cnpm recommendation. These tests
do not stand in for a Chromium sanitizer rebuild or a new accepted runtime.

## Frame-Bound Fence And IPC Follow-Up

Patch `0255-pen-wayland-fence-handoff-timing.patch` adds opt-in Wayland events
for fence queue, worker wait, reply, GPU send and Browser receive. It also
records the actual direct-path branch; absent wait events alone never prove
direct synchronization. Every point carries both display trace ID and backend
frame ID. No fence, task priority, buffer ownership, driver or scheduling policy
is changed. The patch keeps upstream BSD notices and is the only editable
engine source for this change;27-patch replay matches the staged tree.

Local build uses6 jobs/one link. Final unstripped engine is
`40a398866d3b03ceaf097ad3a616cfb4313a40d969ea4a5f0b260bb876a1ed0c`;
stripped ELF is
`dcaf34ff631b1b04916a24b2a1aaf3a0d8ae4f2da58808ddbeb8e8a64f0114a8`.
Baseline engine9996 is separately retained and rehashed in
`rollback/engine-9996-fence-trace-20261017`. Runtime
`pen-m150-40a398866d3b-b72a3bdd` differs from its baseline in only the engine
ELF plus build/source metadata. Launcher inputs, platform, embedder, GPU/KO,
JSAPIa0e, media and official-MPP adapter remain identical. Source/overlay,
production dependency graph, ARM64 ABI, closure and runtime verification pass.

Private test package `miniapp-trr34mq8` SHA256:
`a98b1f0776ee4a8174ccadf87372a8b9d467c9640e4b187650f395afec553306`.
Runtime manifest SHA256:
`b6fbc139b34b635fbb7e4f1af72517cc96074d669aabe4b0df19845a6b2a2eba`.
It is an independent8450 diagnostic package, not an ordinary/public promotion.

Only Y07 receives `y07-fence-handoff-trace-20261017-a`: three20-second native
dense windows, bounded pipeline/Wayland tracing without the extra top-level
task category. All1625 selected native frames have exact ID/process and
chronological associations through every fence/send/receive stage. All waits
carry one real fence; there are no empty-fence waits or direct-path frames.
The serialized files are about4MiB each, with no processor loss/error counters.

| P95 Observation, ms | Window0 (538 frames) | Window1 (545) | Window2 (542) |
| --- | ---: | ---: | ---: |
| Worker queue | 0.269 | 0.248 | 0.261 |
| Fence wait wall time | 6.791 | 6.672 | 6.895 |
| Reply queue | 4.338 | 2.875 | 3.400 |
| Reply to GPU send | 0.049 | 0.052 | 0.051 |
| Send to Browser receive | 0.680 | 0.705 | 0.703 |
| Browser receive to record | 0.030 | 0.030 | 0.031 |
| KMS presentation interval | 67.546 | 67.498 | 67.522 |

These quantiles are not additive. Rare IPC outliers remain (up to14.22ms), so
the small IPC P95 is not a claim that IPC can never delay a frame. Fence wall
time includes blocking/descheduling; it is not isolated shader execution.
Thread CPU time has one inconsistent sample in Window2:36us exceeds its24us
wall interval. The initial analyzer refuses it. The revised analyzer preserves
all raw records and all frame/wall-clock gates, counts that CPU sample as
unusable, and reports541 rather than542 valid CPU samples for that window.
It does not clamp, replace or silently discard a whole frame. Missing CPU
samples are separately counted. Nine unit tests cover these policies, exact
process/frame ownership, complete direct versus wait paths, stale/missing/
duplicate events and reversed timestamps. Explicitly requesting these events
from the older trace fails before writing an output file.

Raw receipt SHA256:
`c30a3f4f83c1a85f89462a2f8fda300b527ea99dc8674e199e7c1a24a874683b`.
Analysis `y07-fence-handoff-analysis-20261017-a.json` SHA256:
`d9174577633fcbca1ab314499c34204d2d84c4d1a3d0fbdc3c22af3d6395f4be`.
This evidence locates the handoff tail primarily before send, not a large
normal IPC delay. Worker priority changes would target a typically sub0.3ms
queue; skipping real fences is unsafe. A correct supported synchronization
handoff and reply dispatch need investigation before a performance patch.
The native pacing gate remains open; this is not a speed improvement.

Four-direction geometry, configured touch, Mali/WebGL and orderly Home pass
their existing functional scope. Afterwards MiniApp3037 remains running,
crash1/taint0, primary54 intact and plane75 disabled. No owned processes,
modules, test app/data, fixture or forwarding remain. Neither the landscape
ARM64 nor ARMv7 receives a mutation; WPE and user data remain unchanged.

Final frozen-source `npm test` passes, including the nine actual timing-policy
cases and existing host native ASan/UBSan, runtime/ABI, license and patch/overlay
checks. Log `fence-handoff-frozen-final-npm-20261017.log` SHA256:
`6f5e3ff2904c6f93873b07dcabf60aeec49d7b45311808c093ee769edb104eb4`.
`npm run check` returns0 with the preexisting cnpm recommendation. This is not
a fully sanitized Chromium engine or public security/license acceptance.

Before building,1,970 generated asset/library files in five older package
directories match their retained AMRs byte-for-byte; only those copies are
removed (1,260,177,757 logical bytes). After testing,824 generated files in the
new package's `assets/libs` and Falcon staging copies are likewise verified
and removed (592,857,878 logical bytes). All six AMRs are rehashed unchanged;
SDK, canonical runtimes, source trees, rollback engine and raw evidence remain.
The private verification receipts are `fence-trace-copy-verification-20261017.json`
and `fence-current-package-copy-verification-20261017.json`. Logical duplicate
bytes are not claimed as net or physical free-space improvement.

The subsequent opt-in legacy protocol implementation and same-engine matched
screen are in `CHROMIUM_SYNC_FILE_STATUS.md`. Sending becomes faster, but the
untraced KMS tail remains about67.5ms; default enablement is not accepted.

## Current Dense Baseline And Next Diagnostic, 2026-10-20

The current frozen `be677e78310f...` engine completes fifteen native Y07 GPU
dense-page windows; see [sustained results](CHROMIUM_Y07_SUSTAINED_STATUS.md).
Window P95 remains67.536–67.558ms despite28.68–28.95fps. No new performance
patch is applied. This is not a matched comparison to the older engine or CPU,
and stopped pixel checks do not prove physical scanout continuity.

A distinct, **unproven** lead is synchronous host-plane visibility inspection
on the Weston event loop. The retained current `native-weston.log` includes one
clear-state startup read taking15419us. `pen-input.c::gate_tick()` calls
`read_gate()` every250ms while idle (50ms during transitions/held input), and
fresh input also rechecks it. `pen-visibility.c` exports/maps/synchronizes and
checks the current primary pixels; it does not safely cache content by FB ID.
One startup sample does not establish its periodic cost or causal overlap with
late frames. The next useful step is bounded duration/overlap instrumentation
and a controlled matched screen, not removing input/privacy/foreground guards.

Do not repeat rejected immediate-repaint, clock relabeling, asynchronous commit,
idle-finish or extra-raster-worker experiments without new distinguishing
evidence. Do not enable the sync-file experiment by default just because it
shortens one internal stage: its measured untraced tail did not improve.

## Measured Input-Gate Spans, 2026-10-20

The preceding hypothesis now has a bounded current-engine hardware trace,
not just a startup-duration sample. A diagnostic-only512-record memory buffer
records `read_gate()` begin/end, nested visibility duration, timer/evdev/gesture
source and permission result. It is allocated only by explicit native trace
start, shares that window's exact monotonic start/stop clocks, stops on capacity
overflow and reports drops/errors. Ordinary checks do not take the additional
trace timestamps or write per-check logs. Export occurs only after trace stop;
no paths, touch coordinates, text, URLs or authentication data are recorded.

This does not skip a visibility, foreground, evdev or replay check, change a
policy decision or alter rendering cadence. Frame/capture wire layouts remain
unchanged. Startup allocation failure returns ENOMEM without starting only
half the diagnostic window. The backend/input boundary uses the same clock.

Only `modules/pen-backend.so` changes in the runtime payload; the generated
manifest/ELF report also change. Engine `be677e78310f...`, JSAPI `d143554fbc8e...`,
scoped Mali, MPP, supervisor and other runtime files remain byte-identical to
the preceding dense soak. Candidate runtime is
`pen-m150-be677e78310f-77c29fc2`, manifest SHA256
`6a3aa79eb2dd1c5c7932dea9d098b4e2bd7ffdccdbfc31179431544870967792`.
Its backend SHA256 is
`b83b345573a5156834ccf2775e0514f688c3d40d82f5c87cc893a90ea2ce704e`.

Y07 completes three native568x1210 dense20-second windows with edge-only
memory observations and frame tracing. These are diagnostic windows, **not**
peak-memory, physical-touch, controlled speed A/B or performance promotion.
The host test suite overlaps part of the trial. No manual evdev/gesture event
occurs inside the measured windows; all observed gate checks are timer-driven.

| Observation | Window1 | Window2 | Window3 |
| --- | ---: | ---: | ---: |
| Measured completed frames |550|549|547|
| In-window gate checks |70|71|69|
| Gate duration P50 / P95, ms |13.178 /17.334|13.451 /16.361|13.453 /16.482|
| Nested visibility P95, ms |17.162|16.232|16.356|
| Frames over50ms / overlapping a gate |158 /37|167 /49|156 /37|
| Frames at least66ms / overlapping a gate |38 /14|39 /20|36 /12|
| KMS completed FPS |29.34|29.32|29.38|
| KMS interval P95, ms |67.534|67.520|67.536|

Each complete trace contains89 gate records including preparation outside the
measured KMS window, zero dropped records and zero clock errors. Gate decisions
remain clear/allowed throughout. Fifty-one stopped image samples are reopened
and match exactly. All summaries are independently recomputed from raw records;
there is no "no rows means zero overhead" fallback for missing/old traces.

Gate checks occupy the actual Weston event loop for approximately0.91–0.95s
per measured window. Stage overlap places12–18 checks inside asynchronous
fence-callback wait,15–24 between atomic completion and finish callback, and
33–38 between finish and the next repaint. This confirms an event-loop stall
cost. It does **not** prove causation for every overlapping late frame, and most
late intervals have no directly overlapping gate. Removing these checks alone
cannot honestly be declared the complete pacing repair.

The next bounded optimization is to avoid redundant full framebuffer reads
while there are no active/pending/admission/gesture contacts, while preserving
fresh full authority checks before new evdev input and expiry/replay/toggle.
Any implementation must test the real timer/seat chain, transitions, blocked
or stale authority and control-center/IME behavior; no stale FB-ID cache,
permanent `allowed=true`, guessed opaque region or skipped foreground guard.
That optimization is **not implemented or accepted by this diagnostic batch**.

Private evidence under `/srv/wpe-build/chromium-pen/`:

- `packages/miniapp-vqwzz7d9`,600s diagnostic AMR SHA256
  `0c85c83811a4475d922e5688eea4309dabcf589bd88f8694cebd8676df7411c3`.
- `diagnostics/current-be-y07-input-gate-trace-20261020-a/receipt.json`, SHA256
  `584c7725f8e04becaf62f8fb2ba1986355df7a235028c5f1625f293e0c74a127`.
  Includes raw gate/frame records, immutable source inputs and pixel samples.

Four-direction finite geometry/touch/Mali checks and orderly native Home exit
also pass, not four-direction pacing. Independent cleanup inspection finds
MiniApp273/birth89 as sole DRM master, primary54 live/FB127 and75/89/103 disabled;
no owned process, run/transfer directory, app8450/data or forward remains.
Y07 card1 is closed/MIC OFF, MPP sessions empty, system Mali preserved, no
browser module, taint0 and crash counter absent. Retained kernel error-pattern
matches are0. An initial cleanup assertion expected FB125; this is corrected
as an observer assumption, since the live MiniApp legitimately flips its own
primary to FB127. It is not a browser leak or permission to alter that plane.

The first full host suite stops at a link error because capture-test mocks
lack the two new input-trace functions. Test boundaries are updated; actual
production capture callbacks now test synchronized start/stop, repeated-start
refusal and allocation failure. The actual seat test covers tracing against
real gate/scene files. Standalone actual-source ASan/UBSan, strict parser and
correlation tests pass. A replacement complete-suite receipt is recorded after
the run finishes; the initial stopped suite is not relabeled as passed.

The replacement frozen-source `npm test` completes with exit0 in273.54s;
all recorded platform/test inputs stay unchanged. Receipt
`diagnostics/current-be-y07-gate-trace-host-tests-20261020-b.json` SHA256:
`e2c03de0c9b6d86c7ba22923fd8708505f52f40e3c6652962daaed2cae4879ca`.
Log `logs/current-be-y07-gate-trace-npm-20261020-b.log` SHA256:
`2e65997e5dc2e4f1bf3d1d5a4c72ababd5d536e5dc5fce594a57104a41c3f979`.
`npm run check` exits0 with the existing cnpm recommendation/Node warnings.
This is not a fully sanitized Chromium engine. Explicit start/stop is exercised;
interrupted trace during output recreation needs its own cancellation test
before treating that diagnostic lifecycle as accepted.

Two expanded package copies are verified against the sealed AMR and removed:
824 files,574105934 logical bytes. SDK, source, canonical runtime, rollback,
AMR and raw evidence are preserved. The overall pacing, IME/SKU and public
release gates remain open.
Prune receipt SHA256:
`31405d6603e94a1e2d2445a01beb681bb450a106d04052fd06d3a9625da5b7d2`.

The subsequent [idle-gate optimization](CHROMIUM_IDLE_GATE_STATUS.md) eliminates
the measured redundant reads with explicit skip evidence and keeps fresh
dispatch authority. Final Y07 control-center/media and ordinary keyboard/power
regressions pass their stated scope. P95 still approaches67.5ms; it is not a
complete pacing repair or physical-scanout acceptance.

## Current Pipeline And Rejected External Clock, 2026-10-20

After the idle-read repair, the same frozen40-patch `be677e78310f...` engine,
`d143554fbc8e...` JSAPI and `a33b4e26400c...` backend are measured again. Y07
alone is operated, using fresh app8450 and local fixtures; no driver, refresh,
memory policy, WPE data, phone or cloud game is changed.

The first8MiB task-timing trace reports lost events and is rejected/restored.
Only explicit `task_timing=True` diagnostics now allocate16MiB; ordinary flow,
GPU and Wayland-only traces retain8MiB. Export still has the32MiB hard limit;
loss/format/deadline failures still close the stream without exporting success.
The successful three traces are9.91–9.94MB, not proof that8MiB always suffices.
This changes a host-requested diagnostic buffer, not production memory policy.

Pinned host processor verification, loss/error statistics and exact monotonic
clock alignment pass. Flow/display/backend IDs associate1653 fresh frames with
the native KMS window; no nearest-time matching is substituted. Idle full
visibility checks stay0 with94–95 explicit skips per trace. Stage P95 ranges:

| Stage | Three-Window Range |
| --- | ---: |
| Generate to KMS completion |64.40–65.59ms|
| GPU task dependency / runnable wait |8.09–8.37 /3.83–4.45ms|
| GPU post-submit to Wayland record |10.39–11.57ms|
| Fence worker queue / fence wall wait |0.309–0.345 /6.449–6.632ms|
| Fence reply queue |3.646–4.773ms|
| IPC send to receive |0.826–0.847ms|
| Native renderer / fence callback |5.96–6.20 /0.119–0.123ms|
| Atomic call / finish-to-next-repaint |16.83–16.98 /43.61–49.87ms|

Quantiles are not additive. Fence wall time includes blocking/descheduling;
its small thread-CPU sample is not shader time. One inconsistent CPU-only
sample is explicitly counted, while every wall/frame association remains.
Only37–39 frames per window have a verified Wayland callback wait (P957.23–
9.72ms). These do not justify skipping callbacks, raising worker counts or
claiming all late frames have one cause. Completed-commit P95 remains67.49–
67.55ms under tracing, not untraced performance acceptance.

### External BeginFrame Prototype

An explicit bounded GPU-only prototype enables upstream
`WaylandExternalBeginFrameSource`, default disabled in the pinned M150 source.
It uses the existing Views external adapter; no engine, fence or release rule
is patched. A native-supervisor sanitizer trial checks actual child argv,
single feature-list preservation, CPU/non-diagnostic exclusion and no sync-file
combination. The new control supervisor is byte-identical to the earlier
default: SHA256 `9cbeb11e94ca216f177045e1e3eaee31a140f39742a013253eecf76ec6e57376`.
Only the experimental supervisor and manifest differ from that control.

The prototype is **rejected, not promoted**:

- Attempt a stalls the WebGL counter at68 before the pressure benchmark.
  The earlier collector checked only after capture, so this cannot establish
  whether capture caused that particular stall.
- The collector now records the same strict progress test before and after
  capture; it does not skip either failure. Attempt b advances238→299 before
  and340→401 after capture, but later fails to finish the workload. All30 KMS
  snapshots retain commit635; minimum observed MemAvailable is407064KiB.
  Its incomplete benchmark and before-only memory snapshot are not FPS,
  peak-memory or successful short-window evidence. CDP observations continue;
  no GPU-process crash or kernel fault is inferred merely from stopped frames.

The failed attempt b retains a complete3,481,881-byte trace. On the same browser
track there are25 external emissions and24 ACK callbacks. The last two are:

| Sequence | Emission Monotonic ns | Frame Time us |
| --- | ---: | ---: |
|1090|52583628493172|52583622707|
|1091|52583637929172|52583622707|

The last ACK occurs at52583637909172ns, immediately before1091. The pinned
`BeginFrameSourceWayland::MaybeIssueBeginFrame()` can snap both requests into
the same display-clock slot. Viz's per-observer `CheckBeginFrameContinuity()`
requires strictly increasing frame time; its source-level last-args guard is
not the only rejection path, since Mojo can clear its own last args on ACK.
The Wayland source's in-flight flag is cleared only by ACK. This is a concrete
duplicate-slot/absent-ACK hypothesis for the **experimental freeze**, not proof
that default feature-off pacing has that cause. ACK trace events lack frame
IDs; same-track counts/order are not relabeled as generic per-ID ACK evidence.

The next repair must delay/coalesce an already-used clock slot until real
monotonic time reaches the next slot, with bounded weak timer cancellation.
It must not invent a later timestamp and send immediately, fabricate an ACK,
clear a live in-flight frame or bypass synchronization. Actual production-method
tests must cover early ACK/callback ordering, exact slot boundaries, interval/
phase changes, idle restart, disabled/destroyed delegates and teardown, followed
by a rebuilt-engine/device comparison. **No such repaired engine is claimed.**
Before starting a new engine build, safely recover the host20GiB build reserve;
the host currently has about17GiB free. Do not delete SDK/source/user data or
lower the guard merely to force a long build.

The prototype assembly/supervisor switch is removed from the worktree; its
exact source delta is retained privately. `build_miniapp.py` rejects its old
truthy `wayland_begin_frames` manifest before staging or external commands,
including timed diagnostics. An actual preflight test covers ordinary,
capture-only, unbounded and bounded diagnostic attempts. A future repaired
candidate needs its own explicit source-bound admission, not a silent reuse.

### Default Recovery And Delivery

The default control subsequently passes three untraced, full-sampled native
20-second dense windows:29.063/29.035/28.889 KMS FPS, P9567.554/67.546/67.532ms.
There are12 active resource samples per window,338860KiB peak sampled
PSS+SwapPss and373232KiB minimum MemAvailable; no continuous-peak claim.
All eight before/after-capture WebGL checks across four directions advance,
and48 reopened stopped-image samples match exactly. This establishes recovery
of the existing default, not a fix of its absolute pacing or physical tearing.

Private evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Artifact | SHA256 |
| --- | --- |
|`current-be-y07-idle-pipeline-20261020-a/receipt.json` (loss)|`33fbd5fb7676c600a279a9294292c8d7700e37ec91f0f5cbb8b515ee408f5e54`|
|`current-be-y07-idle-pipeline-20261020-b/receipt.json`|`e9b0688b4d8ae1fe7f6b1dcfbbf239e2878d90778eabd317f574e810a5e81e80`|
|`current-be-y07-idle-pipeline-analysis-20261020-b.json`|`1ec0a88d0fdff285d9f9d3f2adcd951e17b3e81d4d06dcce3a9b459915fb0239`|
|`current-be-y07-external-begin-pipeline-20261020-a/receipt.json` (stall)|`9b2192bdae7b63c664ac609b7356eb2979fdd676fa1a44bf7725a0ff59b0ee28`|
|`current-be-y07-external-begin-observer-20261020-b/receipt.json` (incomplete)|`6bed70705e9398f715a52211dc6de7c7a887cad5e633a2a77e89dc48ca28b365`|
|`current-be-y07-external-begin-freeze-analysis-20261020-b.json`|`bb89ebd337ee8871d9162596a99e828fc985414dd638f0de2a7d5193003fe66a`|
|`current-be-y07-pipeline-default-recovery-20261020-c/receipt.json`|`222fc40840c0a7c19f3766ab8ea06676b1acdf5b725c17cdff73955b059b38dd`|
|`external-begin-experiment-20261020-a.patch` (basef52c53b)|`44a2a9e4bd8bd0f5d7fbc02cb042b81eb6e6b0b3ba3757469729e663bebb6bed`|

Control `packages/miniapp-t431ywsd` AMR is
`bd2bdff263569d0aeaa09c09eedc6f2ee43b7f15a9ff9c193c79c7e830ef5fb9`;
rejected `packages/miniapp-whv11i0x` is
`3b1c2f79493971172cfe98f36560580ef347ace59f4e0dd8b0db172b69a58500`.
The latter is not suitable for normal use despite passing static84-ELF checks.
Both remain sealed rollback/evidence archives; two verified staging areas
(1648 files,1148211434 logical bytes) are pruned, not their AMRs or canonical
source/SDK/runtimes. Prune receipt SHA256:
`d30f1640a0f518e4ab123458fd2274f164927b029d1fe70532939a0cd44f60a9`.

Frozen-source full `npm test` exits0 in272.34s. Receipt
`current-be-y07-pipeline-observer-host-tests-20261020-a.json` SHA256
`a4b70ff2cd3f3e20c744445a7f41e87858131ca3c83c44cd97020b6649a00ee7`;
log SHA256 `4f028050912e651fb4ed9580337f8bb645be026dac93969a4f42c773da7fd7ae`.
Includes actual native sanitizer, runtime/ABI/license and patch/overlay checks,
not a fully sanitized engine. `npm run check` exits0 with the existing cnpm/
Node warnings. All failed/passing device cases restore MiniApp273/birth89;
independent final inspection finds sole framework DRM master, primary54 live,
75/89/103 disabled, no owned process/app/data/run/transfer/forward residue,
stock Mali preserved, no browser modules, taint0, crash counter absent,
card1 closed/MIC OFF, empty MPP sessions and original134/134 volume. Retained
kernel error-pattern matches are0. The full adaptation goal remains active.
Independent final audit `current-be-y07-pipeline-observer-final-audit-20261020-a.json`
SHA256 `3d8277c07cb92e3e43997b834e962b67534ad1590d2dbe92ecbf7532a03adb6b`.
