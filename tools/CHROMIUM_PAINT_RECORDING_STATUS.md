# Native Paint Reporter Attribution

## Scope

Base `1a64fb9`, 2026-10-20. This batch adds bounded host diagnostics and actual
Y07 evidence, not a browser speedup. Engine, backend, JSAPI, driver, refresh,
buffer release, cull coverage, memory policy and input authority are unchanged.
WPE8449 and user data remain untouched.

The existing source shows that `PaintLayerPainter::Paint` has a native `Paint`
reporter in `devtools.timeline`. It covers layer traversal and painting, and
can include descendant cache transfer. It is not an isolated Skia raster or
GPU shader timer. Some early cached-subsequence returns precede the reporter;
missing Paint scopes must not be turned into zero-cost samples.

Y07's installed `perf5.10.160` reports task-clock, cycles and instructions as
`<not supported>` even for its own `/bin/true`. There is no usable CPU-counter
sample here. No kernel settings or permissions are changed to bypass that.

## Explicit Diagnostic Boundary

`miniapp_rotation_trial.py --performance-paint-recording-trace` requires the
existing ten-second physical-scroll, Paint and main-frame options. The normal
constructor/default trace excludes `devtools.timeline`; invalid combinations
fail before ADB, and invalid direct construction closes the browser connection.

The main buffer stays16MiB, stream cap32MiB, sampling/systrace disabled and loss
fatal. No DOM snapshot or LayerTree domain is enabled, no JS stack or response
body is collected, and no user page is profiled. This is the owned local dense
fixture, not a default-on profiler, ordinary-package feature or telemetry.

The analyzer selects the native reporter by both name **and exact category**,
then joins its real descendant scope to Renderer/process/main-frame identity.
Per-frame intersections and interval unions avoid counting nested Paint,
cull and display-item work twice. Quantiles are not subtracted or added.
Absent scopes remain `None`, not manufactured fast samples. A false/malformed
opt-in or wrong category cannot silently certify a recording measurement.

## Frozen Hardware And Artifacts

Only Y07 `7G12000010905426`, confirmed AArch64/568x1210/framework180, is operated.
X7 is not another performance sample. An initially off display is awakened by
one verified short power-key pair; the helper observes awake and removes itself
without writing backlight settings or input authority.

AMR `miniapp-ltg8i8k7` uses the same final runtime
`pen-m150-8577019d4709-bbd3b414`, engine `5f384c8e8125...`,
backend `addda89fabdc...` and JSAPI `269ee328b6d2...` as the preceding
[readiness-input batch](CHROMIUM_ASYNC_INPUT_STATUS.md). There is no new engine
or native build, no SDK/source-tree mutation and no claimed ABI change.
The `gpu-private` diagnostic label is not a blanket prohibition on licensed
GPU redistribution; this instrumented/no-sandbox package remains nonpublic.

`y07-paint-recording-20261020-a/receipt.json` completes four menu-driven
directions, corner/multitouch checks, retained color/circle pixels and advancing
scoped Mali WebGL. The trusted-scroll workload itself is native portrait only:
twelve starts and twelve ends, zero cancels/invalid/late contacts and checked
settled pixels. It is not proof about all in-motion physical scanlines.

The loss-free protobuf is9,629,091 bytes. Its hash, native clock identity,
bounded ring and processor identity are validated before analysis. The fixture
intentionally limits animation updates to30Hz; this is not a60fps ceiling test.

## Actual Main-Frame Result

206 complete main frames join exactly:177 explicit first-draw-attempt frames,
29 aborted and zero unknown terminals. There are181 impl-side redraw events;
they do not fabricate new Blink main frames. All177 first-attempt CPU samples
are within their wall bounds.

| First-Draw-Attempt Cohort | Samples | P50 | P95 |
| --- | ---: | ---: | ---: |
| Main wall |177|27.207ms|60.622ms|
| Main thread CPU |177|23.139ms|50.576ms|
| PaintTree |177|7.171ms|35.281ms|
| Native Paint reporter union |174|5.266ms|28.031ms|
| Artifact compositor update |177|5.468ms|7.813ms|
| Per-frame remaining PaintTree work |177|0.524ms|1.157ms|

The three first-attempt frames without Paint reporters stay unmeasured for
that phase. The residual still reaches14.466ms at its maximum. The smaller
residual is **better attribution**, not reduced runtime work, and cannot be
compared to a different earlier trace as a speedup. Native Paint includes
recording/traversal/cache work; this does not identify a specific expensive
text/image function, prove a cache defect or authorize reducing paint coverage.

All6225 previously recorded numeric values remain identical when the earlier
programmatic Paint trace is reanalyzed. Only additive missing-scope fields and
explanatory metadata change. A real previous-analyzer negative control fails
the new nested-Paint accounting case, rather than merely checking source text.

## Input And Downstream Waiting Still Matter

The independent display-ID/native join covers358 fresh frames and all twelve
first scroll updates. Generation-to-KMS P95 remains130.764ms first,
124.950ms regular and135.505ms inertial. Unlinked events stay unassigned.
This still fails input acceptance; KMS completion is not a physical interrupt
or optical timestamp.

The corresponding native-frame P95 observations are7.650ms renderer call,
3.694ms fence-callback delay and16.992ms blocking atomic. These overlapping
statistics must not be added. This window's fence callback is not the earlier
16ms tail. The first-input descendants still include substantial submit/swap/
presentation waiting, so Paint is not declared the sole source of input lag.

Next work should separate painting phases/cache traversal inside the native
Paint scope and address proven downstream waiting independently. Do not repeat
rejected NONBLOCK/early-release/finish-timer/external-clock experiments, disable
JIT/isolated frames, lower refresh or skip cull/paint coverage to manufacture a
pass. The existing double-buffer switch is already active.

## Tests, Cleanup And Remaining Gates

Sixteen main-frame, sixteen stream/trace and42 geometry/preflight tests pass.
The full `npm test` completes on15 frozen diagnostic inputs, including the
existing actual-source native ASan/UBSan suite; it is not whole-engine ASan.
`npm run check` exits0 with the existing cnpm/Node advisories. Legacy controls,
wrong-category/opt-in refusal, unknown phases and nested/disjoint intervals
remain covered. Neither existing skipped cases nor this single traced window
is a performance, second-SKU or public-release promotion.

The actor restores the host and removes8450/loopback fixture/forwarding. Final
resource checks confirm no owned browser, worker, plane, RGA/MPP or playback PCM
remains. Y07273/birth89 is still sole DRM master, primary54 active and75/89/103
disabled, taint0 and crash counter absent. GPU load is0 and runtime PM suspended.
The unoperated X7 remains2591/birth989751, counter0/taint0 with resources idle;
this readonly check is not another SKU's rendering acceptance. Stock modules
are not unloaded. Normal registered Home records `host_stop/143/orderly`.
Verified package pruning removes574,648,904 logical bytes of archive-identical
expanded runtime copies; the sealed AMR, evidence, sources, SDK and rollback
packages remain. No general disk or unrelated-project cleanup is performed.

Private evidence below `/srv/wpe-build/chromium-pen/diagnostics/`:

| Receipt | SHA256 |
| --- | --- |
| `y07-paint-recording-20261020-a/receipt.json` | `7b1850f550de30177afe6f743b226502c4109f13a3585b04b7b97658fc4902f0` |
| `paint-recording-main-analysis-20261020-a.json` | `d90e6724ce44ce40d46517461c11805d3fb8c6bc6bd82575012d3a8f16593661` |
| `paint-recording-input-analysis-20261020-a.json` | `fd7165527b5eed243df0a8993e141a4f763365e5e568205e58917ab6134767dc` |
| `paint-recording-legacy-consistency-20261020-a.json` | `9493ee733389141a4eda83b4416423b34ded9024d2c8d8d75e85a67e48fd9ab6` |
| `paint-recording-full-tests-20261020-a.log` | `5325aa69e9c47eda26a702b1a2c6a3e296393da9e5b3e13d3a55b462b731ed5a` |
| `paint-recording-final-devices-20261020-a.json` | `427ac961f160c5073841288c6506ac4b1aed089c3f38578c0a41f817b7671690` |
| `paint-recording-batch-audit-20261020-a.json` | `ad412cee3778665407ea1913113774dc4da3522dfef013a3fc7d3fcdbcb07741` |

Broader media/capture, natural Y07 terminal/range/composition SDK, compatible
X7 GPU kernel, sustained performance and source/license/security delivery gates
remain open. The complete adaptation goal is not achieved by this diagnosis.

## Coarse CPU Budget Follow-Up, 2026-10-24

Based on `06864f5`. This is offline reanalysis of the two already captured
Y07 traces, not a new current53 performance test, rendering repair or speedup.
No browser, camera/mic, module or AMR is started/replaced on either pen.
Read-only checks retain both original boots/MiniApps/cfg/modules/taint0/WPE,
idle Y07 sources/GPU, and no owned process,8450 or forward.

The new `analyze_paint_cpu_trace.py` calls the **unchanged** exact-main-frame
reader, preserving its complete reference result, then executes bounded
recursive SQL over the actual slice parent tree. Process/thread/track and64-bit
frame identities, category, wall containment and depth/row bounds are checked.
No nearest-time join, source-text guess or unrelated thread CPU is substituted.

Only outer same-kind lifecycle scopes contribute CPU. Their counter intervals
must be complete, nonoverlapping, inside the same valid main CPU interval and
within their own wall duration. Missing/inconsistent/outside counters stay
unknown with wall retained. Nested counter statuses remain visible but cannot
override a separately valid coarse outer measurement. Thus previously rejected
fine-grained layer/worker CPU reports remain rejected/unknown; they are not
silently repaired or clamped by this mode.

For frames with both valid main and Paint CPU, the reader subtracts those
**same-frame values**. It never subtracts independent medians or adds overlapping
lifecycle budgets. All other selected frames and drawn/aborted cohorts remain
counted. "Drawn" still means an explicit first draw attempt, not a successful
submission, physical scanout or input-to-photon result.

| Retained Diagnostic | Selected Main Frames | Paired Drawn / All Drawn | Main CPU P50 | Paint CPU P50 | Same-Frame CPU Outside Paint P50 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Oct20 coarse native Paint, no detailed layer scopes |206|124 /177|24.413ms|5.312ms|19.053ms|
| Oct22 short detailed layer/fragment window |39|27 /32|25.923ms|9.512ms|16.118ms|

The coarse recording has53 drawn frames without a complete CPU pair; the
detailed recording has5. Aborted frames without Paint are not zero-cost samples.
The three quantile columns are **not additive**, even within a paired cohort.
The recordings differ in instrumentation/time/source context and are not A/B
performance comparisons or measurements of current53 ordinary browsing.

"Outside Paint" means outside the native **reporter spans**, not outside all
painting: early cached returns, lifecycle, compositor updates and trace overhead
can occur elsewhere. For the coarse trace, the independently counted valid
PaintArtifactCompositor CPU cohort has112 samples and P50 5.375ms; style/layout
and prepaint cohorts differ again. Their medians must not be summed to claim a
complete main-thread breakdown. Non-CPU wall is not measured GPU/I/O wait.

This evidence rules out treating all observed frame time as GPU execution or
the native Paint reporter as all Renderer work. Next locate the measured
`WebFrameWidgetImpl::UpdateLifecycle`/BeginMainFrame work outside that reporter,
retaining exact ancestry and unknown counters; any actual optimization still
needs repeated untraced same-device controls and downstream input/presentation
checks. Do not promote another cache/clock/NONBLOCK experiment from this table.

The inspection also confirms that the current async visibility path already
registers a readable-FD callback and revalidates completion; a supposed fixed
50ms reply poll is not an established defect. Y07 currently exposes no tracefs
filesystem or schedstat interface; its earlier self-only perf probe is ENOSYS
as recorded in `CHROMIUM_PERF_CAPABILITY_STATUS.md`. An idle point read shows
CPU performance governor/1416MHz, not active thermal/GPU-clock attribution.
No unavailable scheduler sampler is implemented and no kernel change requested.

```sh
python3 chromium/tests/analyze_paint_cpu_trace.py \
  --receipt /absolute/path/to/retained/receipt.json \
  --output /absolute/path/to/new-cpu-report.json
# Only for the existing explicitly bounded layer diagnostic:
# add --layer-window
python3 chromium/tests/test_paint_cpu_budget.py
```

Ten new tests execute the recursive SQL on real host SQLite and the actual
accounting/reader: nested roots, retained invalid counters, missing phases,
parent/thread/frame escape, cyclic/unfinished data, clock overlap, cohorts,
changed trace, absent opt-in, SQL IDs and reference immutability. Existing
default-reader source is byte-identical to `06864f5`. Independent actual-Trace-
Processor replay recomputes both complete reports. The initial aq result/source
is preserved; aq2 adds nested-status visibility without changing its reference,
budgets, cohorts or numeric results.

Fresh frozen `npm test` exits0, including the new tests and existing native
module ASan/UBSan. It is not whole-Chromium/vendor sanitization.
Log SHA256: `51fd8f2e2a06c347b64820bc47ae282d54c2f1936a51855456959a40e3afce46`.
`npm run check` exits0 with its optional cnpm/Node advisories. No engine/native
build or renewed hardware/ABI acceptance is claimed; no large runtime cache is
created, and source/SDK/rollback/retained traces remain intact.

| Private Record Under `diagnostics/` | SHA256 |
| --- | --- |
|`paint-cpu-coarse-y07-20261024-aq2.json`|`69823db5d5b7633eed7592d23cf958cee1e94513ec685abd2e01be52685eb41e`|
|`paint-cpu-fragment-y07-20261024-aq2.json`|`d5b2e898ae4772ab5e9680820b3937002ceac3fa8d70b359e7bbaa10e2004544`|
|`paint-cpu-independent-replay-20261024-aq.json`|`38813bee63e874854a1cdb1a0e8238487938999e383dcb84b8db574c564af6d5`|
|`paint-cpu-readonly-audit-20261024-aq.json`|`5ee3437d7a267b7ebcb7ef34d21df85aff3af2d75788db9175ce52514b2d68dc`|

The heavy-page stutter, physical pacing, full IME, Orange GPU and complete
adaptation/public-delivery gates remain open. No default policy is changed.

## Current53 Direct-Child CPU Follow-up, 2026-10-24

Base `a35c341`. This adds an opt-in `--main-tasks` analysis and a **new current53
Y07 GPU trace**, rather than treating older paint traces as current evidence.
Engine `d0872365bfb8...`, runtime `fba76b0262865ab9`, platform/JSAPI, Mali/MPP,
painting, clocks, buffers and all production defaults remain unchanged. No
engine rebuild, rendering repair or speedup is claimed.

The existing exact-ID reader and coarse budgets keep their numeric results.
The extension uses the same strict recursive SQL/tree validation, then partitions
selected owners by their actual direct children. CPU intervals must be complete,
inside the same parent clock and disjoint; invalid/missing/overlapping counters
leave the partition unknown. Nested owners stay separate, so their totals and
quantiles must not be added. Unreported CPU is the **same-owner** integer-clock
remainder, not an assumed GPU wait or proof of one uninstrumented function.

Eight new tests exercise the actual extension/reader and real host SQLite:
nested scopes, hierarchical owners, clock failures, parent escape, sibling
overlap, unknown/aborted cohorts, input immutability, and explicit opt-in/default
equivalence. The existing ten coarse CPU tests still pass. Actual Trace Processor
replay reproduces all new partitions and checks conservation over16,303 retained
tree rows; the separate default report has identical reference and coarse data.

### Fresh Hardware Result

Case `current53-main-task-y07-20261024-bp2` passes four native-menu rotations,
trusted corner/multitouch, actual scoped Mali/WebGL and stopped-image checks.
Only the native568x1130 layout has the10s performance trace:480 cards,96 generated
images,2,400 nodes, twelve guarded180ms requested swipes at600ms cadence.
All12 starts/ends arrive, no cancel/invalid/late contact is accepted; realized
scroll range is17,534px. This is an instrumented local fixture, not GitHub or
ordinary browsing. No user page, stack sampling or response body is collected.

The lossless9,466,275B trace contains166 selected main frames:151 first draw
attempts and15 aborts. The page reports17.073 updates/s and102.2ms update P95,
**below the performance goal**, not a successful optimization. "Drawn" is not
physical presentation. Edge memory samples are not peak or steady-state memory.

| Owner, First-Draw Cohort | Complete / Observed Partitions | Direct-Child CPU Share Within That Exact Complete Cohort |
| --- | ---: | --- |
| `UpdateLifecycle` |135/151|Paint lifecycle75.59%; PrePaint13.30%; style/layout10.52%|
| Paint lifecycle |148/151|PaintTree68.37%; push-to-compositor30.55%; unreported1.07%|
| `BeginMainFrame` animation callback |151/151|Animate98.18%; unreported1.82%|
| PrePaint |156/163|Compositing inputs53.29%; prepaint traversal45.68%; unreported1.03%|

These rows have different populations and nested ownership. They are not an
additive whole-renderer pie chart. Full top-level partitions complete only18 of
151 drawn owners;133 remain unknown, mostly because of small invalid child
counters. They are not repaired or discarded into an apparently faster cohort.
This locates material CPU work in Blink PaintTree/artifact generation, rather
than establishing that Mali execution, image decoding or one paint function
causes every slow frame. Next optimization work must target those source paths
and then pass fresh repeated untraced/input/pixel controls; do not change GPU
release, shrink culls, skip paint, lower refresh or repeat rejected clock/O3
experiments from this table. The expensive photo oracle is already post-inertia,
not an established active-window polling defect to "fix" speculatively.

### Bindings, Failures And Cleanup

The first package lacks the explicit workload query and is rejected before ADB;
its archive/log remain. The corrected600s independent8450 package does not touch
WPE8449, user data, camera/microphone or cloud games. Fifteen frontend inputs,
collector/fixture snapshots, all696 payloads and manifest/source bindings rehash.

| Private Artifact | SHA256 |
| --- | --- |
| Corrected AMR | `9abc19d00670d89f5590380ddd544f3880caa1f8cc9be892e1014d7499800ec5` |
| Completed device receipt | `fa28ea37b9ec500ad71b4c2452bda90c053c7e17a99a3446e17204d86cd9626d` |
| Main-task report | `161242dc4ebfbee8738b68be32bf0c50ff403059f96bceacfaea6d511d50996f` |
| Retained-source/SQL replay | `ecc49eb46ae618379a69e151e1b27a3f8a3c50fbb2ee3f896d3309aec1154af7` |
| Final resource observations | `402d0d297e530be6646df62fd8c750c871776f5275b2c01c10e21d7c9ba7a91e` |
| Full host regression log | `ac8d5ef6db98cba5379159091f557535a3186137f1943bcae4bbf656ed9966e2` |

Archives remain under `/home/ls-jl/dictpen/chromium-artifact-archives/`, reports
under `/srv/wpe-build/chromium-pen/diagnostics/`. Frozen full `npm test` exits0,
including existing native-module ASan/UBSan; this is not full-engine sanitization.
`npm run check` exits0 with the existing cnpm advisory. Verified pruning removes
two sets of602571818B expanded duplicates and their sealed-equal tmpfs AMRs;
canonical artifacts/source/SDK/rollback remain, with root free above20GiB.

Y07 returns orderly143/Home, uninstalls8450 and releases browser/Weston/fixture/
map helper, plane75 and forwards. Original MiniApp273/birth89/boot/taint0 and
absent crash counter remain; GPU suspends and PDM is closed. Orange is read-only
with unchanged boot/MiniApp2000/birth1295/taint0/crash1, not another GPU or
performance pass. Its foreign PenChat changed from PID3897/slotA to1274/slotB
outside the operated device scope. The original-peer preservation assertion
therefore fails; current peer/allocator is recorded without attribution or any
foreign process/plane action. No kernel/DT/KO, safety or public acceptance changes.
The complete adaptation and heavy-page performance goals remain active.
