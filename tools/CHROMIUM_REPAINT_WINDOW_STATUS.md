# GPU Repaint Window Experiment

## Repeated Physical Result

All six declared windows complete on Y07, including24 direction sessions,
actual scoped Mali/WebGL,72/72 first-scroll presentation joins, all96 visible
image-oracle points (maximum error0), Home and per-run resource cleanup. There
are no repeated client frames or unpresented observed root-commit serials.
One input-latency analysis represents each ten-second physical window; the other
directions are functional, not extra timed portrait samples.

| Pair | Window | Native FPS | Frame interval P95 | First / regular / inertial input-to-KMS P95 |
| --- | ---: | ---: | ---: | --- |
|a|7ms|36.024|50.594ms|125.637 /125.767 /135.641ms|
|a|11ms|39.348|33.914ms|120.221 /107.802 /102.549ms|
|b|7ms|37.496|33.894ms|129.876 /123.461 /119.418ms|
|b|11ms|41.869|50.599ms|112.398 /109.817 /102.440ms|
|c|7ms|36.319|50.626ms|177.942 /125.522 /119.135ms|
|c|11ms|38.286|33.939ms|99.646 /108.883 /102.670ms|

The predeclared FPS/input-latency relative gates pass in all three pairs.
However, pair-b's **additional frame-interval tail gate fails**: the candidate's
P95 is50.599ms versus33.894ms. Median values do not erase this failure. The
absolute100ms input target also fails. There is no ordinary-default, public or
full performance promotion; the current ordinary build still uses upstream7ms.

The comparison rechecks receipt/trace hashes, processor/source identities,
chronological native windows, immutable engine/payload differences, per-run
pixels, scope and cleanup. An initial inline reporter wrongly hardcoded15 pixel
points; two valid windows contain18. The corrected artifact checks every point
against the actual actor's visible-image oracle rather than alter any device or
pixel gate. Its replay source and hash are retained with evidence:

- `diagnostics/repaint-window-comparison-20261021.py`.
- `diagnostics/repaint-y07-six-window-comparison-20261021-a.json`, SHA256
  `7b67526990cff63b655be922564682d051c5ec53d291dbe1035c6389ed6a59a0`.

This supports investigating the preparation window, not a complete stutter or
tearing repair. The fixed-trajectory, non-tracing follow-up below separates this
from variable fling distance and tracing cost; the failed physical tail remains
in evidence regardless of the follow-up outcome.

## Boundary And Hypothesis

2026-10-21. [Native Paint/source-bound headroom evidence](CHROMIUM_NATIVE_PAINT_STACK_STATUS.md)
finds that the existing7ms preparation window is smaller than some actual
prepare/fence/timer tails. Commit `7765bbb` adds an explicit7/11ms experiment,
not an accepted production change. The ordinary build still uses Weston's
upstream value. CPU rendering retains that value even in a trial backend.
No refresh, fence, blocking atomic, buffer release, damage, input, driver,
worker count, engine, memory or media policy is changed.

Earlier preparation may consume older client content. More completed KMS frames
alone is not success; input-to-present latency must also pass. Native/optical
timing, partial-pixel completeness and user-visible smoothness remain distinct.

## Source And Admission

`pen-repaint-window.h` is the tested policy used by actual backend initialization.
Without its compile define it preserves the current value. Only7/11 are valid
trial constants. A trial backend refuses to initialize unless diagnostic mode
and a15..3600s session lease are present, before opening/reserving DRM resources.
GPU applies the constant; CPU keeps the upstream value.

The build entry accepts only `CHROMIUM_REPAINT_WINDOW_TRIAL=7|11`; it records
the actual canonical compiler define and policy/source hashes. Assembly requires
an explicit matching `--repaint-window-trial`, cooperative Pen Browser and the
isolated GPU diagnostic variant. Clock/sync-file trials cannot be combined.
Packaging rejects unbounded, forced-CPU and ordinary launch. The actor binds
receipt to AMR manifest before ADB and checks the actual configured/effective
GPU window in **each** direction's Weston log, not just a metadata preference.

The public archive checker rejects the experiment even with synthetic accepted
release flags, including hidden/malformed compiler definitions. GPU licensing
itself is not the blocker: actual Mali/notices and engine-notice checks pass;
the experiment, wider hardware/source/security gates remain separate.

Actual policy-header ASan/UBSan tests cover default/7/11, CPU preservation,
lease refusal and invalid compile values. Python tests cover compiler/manifest
binding, packaging launch constraints and public/actor guards. Actual assembly
additionally checks the positive bound backend pair.
Frozen full `npm test` exits0 in331.89s with all13 enumerated inputs unchanged;
receipt SHA256
`adab74e2278da7975722fdbae1c3086d5da625f8edd23f092069f7c223a53045`,
log SHA256
`3c9196266f14ffa93aa51a910b06862b94f66e2ffd693bf4e057ba67c9c18aa2`.
`npm run check` exits0 with the existing cnpm/Node advisories.

## Built Pair

Both external backends and full runtime closures pass AArch64
`GLIBC<=2.36 / GLIBCXX<=3.4.29`. The unchanged engine is
`6a26b0902a968c6831ccd83d542e217bb4f24ae76f097e7206180257aa212ba3`.
Among all declared payloads, **only** `modules/pen-backend.so` differs; manifests
and verification reports also identify the selected experiment. All drivers,
MPP, supervisor, visibility worker, fonts and notices remain byte-identical.
These use the explicit worker-v1 visibility path, not promotion of the default
direct path. No unverified KO is packaged or loaded.

Paths below are under `/srv/wpe-build/chromium-pen/`:

| Window | Runtime | Independent8450 AMR |
| --- | --- | --- |
|7ms|`runtimes/pen-m150-6a26b0902a96-f3a6ff98`|`packages/miniapp-_ofp6ma0/8001779591038450.1_0_0.amr`|
|11ms|`runtimes/pen-m150-6a26b0902a96-303f1c3e`|`packages/miniapp-2mmrmh_s/8001779591038450.1_0_0.amr`|

| Bound input | SHA256 |
| --- | --- |
|7ms backend|`765d65b606ae71dd80ad198dd626660aa0b54b3b99bf89e0d34b15912d4b80dd`|
|11ms backend|`e0bd49a9642ae60912a4d6d1833933e7c488ea3ff9ba27117ea6b4f8b0bfe0ef`|
|7ms AMR|`7668751432b6ff2c9743cb6c9df06d8c93f301d7d29792801982b6bebb16663e`|
|11ms AMR|`3efad1220b5bd748904f380956ffe3e0a4e859ce0e13fee64522bb2be19b21f5`|
|`diagnostics/repaint-runtime-pair-20261021-a.json`|`4689c3346ebfacdc24ab7561d6d8eb552fa1b3e24e050cd2974cd1e61925f468`|
|`diagnostics/repaint-public-refusal-20261021-a.json`|`bc218b0b7752ef6891d5e4cefc32f12b94015ca2259bb0e253b29203b27265b7`|

After checking each byte against its sealed AMR, staging cleanup removes
601964326/601964336 logical bytes. Archives, canonical runtimes, receipts,
source/SDK and rollback are preserved. No entire runtime or LFS history is
deleted to make space.

## Y07 Sequence

Only `7G12000010905426`,568x1210/framework180, is operated. Fresh8450 installs
run the same ten-second trusted dense portrait fixture568x1130 and all four
direction/geometry/scoped-GPU/pixel/cleanup checks. No WPE data migration,
capture stream, Douyin or paid cloud game. Frame-source parking/compilation,
JIT, Wasm and isolation stay unchanged. No native stack sampler runs here.

The fixed order is7-a,11-a,11-b,7-b,7-c,11-c, with at least10s after clean exit
and GPU suspend before the next start. It is recorded during the first control
run, **before its receipt/metrics analysis**, not falsely described as registered
before any collection. Pair letters correspond even when run order is reversed.
The recorded relative gates require all three pairs: native FPS ratio>=0.95 and
all three scroll-cohort input-to-KMS P95 ratios<=1.05, plus valid pixels/cleanup.
Crash/resource/sync failures stop repetition; a candidate simultaneously below
80% FPS and above120% input latency also stops. All samples remain in evidence.

Sequence receipt `diagnostics/repaint-y07-sequence-20261021-a.json`, SHA256
`249d3bba6cb28ab429a0885d1be1dc9d1b4b11279276111fc8e314dd961180a8`.
Fresh site state is not a cold system cache. Three instrumented local pairs are
not real-site/game, optical tearing, untraced or second-SKU acceptance.

First pair passes functional/cleanup checks and exact input/native analysis.
7/11ms native completed-frame rates are36.024/39.348fps, interval P95
50.594/33.914ms. First/regular/inertial input-to-KMS P95 is
125.637/125.767/135.641ms versus120.221/107.802/102.549ms. All12 first updates
join; unassigned regular/inertial events remain explicitly unassigned. This is
provisional, not the repeated gate result; the absolute100ms target is not met.
The complete declared sequence and its unpassed broader gates are recorded
above. Ordinary defaults remain unchanged.

## Non-Tracing Follow-up

After retaining the physical result, an additional plan fixes one control-first
7ms install and one11ms install, each with three20s deterministic30Hz dense
programmatic-scroll windows. No Chromium/native timing trace or native stack
sampler is enabled. The loop sleeps1s after process/native-stat observers; this is
not zero-observer or physical-input latency evidence. All snapshots/pixels,
process identity, protective640MiB/80MiB limits and cleanup remain mandatory.

The planned paired gates are FPS ratios>=0.95, interval P95 ratios<=1.05 and
observed peak PSS+SwapPss ratios<=1.05. Peak means the maximum **observed** process
sample, not continuous/instrumented allocator peak. Later rounds are warm site
state; order is not randomized and no thermal/governor equivalence is claimed.
Do not substitute this plan for the failed physical frame-tail or absolute
latency gates. The follow-up completes both installs and all three windows/configuration.
Every window passes the planned relative throughput/tail/observed-memory limits:

| Metric |7ms, rounds0/1/2|11ms, rounds0/1/2|
| --- | --- | --- |
|Content updates/s|28.529 /28.780 /28.631|28.336 /28.730 /28.381|
|Native completed frames/s|28.290 /28.651 /28.276|28.312 /28.384 /28.161|
|Frame interval P95, ms|67.554 /67.565 /67.513|50.830 /67.473 /67.493|
|Observed peak PSS+SwapPss, MiB|329.741 /329.276 /328.163|330.960 /330.972 /325.497|

The largest throughput decline is under1%, observed memory growth under1%.
There are12 active resource samples per20s window: mean collection duration
412-422ms plus the1s sleep and other observers, **not** a measured fixed1Hz.
No swap is observed. All visible stopped image points have error0, all four
direction/scoped-GPU checks and orderly cleanup pass. This is evidence of no
detected programmatic regression in these windows, not equivalence of all
workloads or overwrite of the failed physical tail/absolute latency gates.

Comparison `diagnostics/repaint-y07-standard-comparison-20261021-a.json`, SHA256
`937754550d146cd94e449915dcee54ff6d128ef5d38bc34acd1a9ab2364c9a1d`.

`diagnostics/repaint-standard-plan-20261021-a.json`, SHA256
`2751c54ffcc48845adefadb0e235c85ecf58326bb732fb9e3d9832b2f93f2ed6`.
The same runtimes are packaged with only the20s fixture parameter changes:
`packages/miniapp-xz48x1q0` (7ms) and `packages/miniapp-x04tfrm6` (11ms).

## Final State And Next Gate

Independent final audit `diagnostics/repaint-y07-final-audit-20261021-a.json`,
SHA256 `5775dd35d829d4c30c1df99781855eef217a33d5993e6b524a6ddfa61ac2bc11`,
binds all eight actor receipts. MiniApp273/birth89 remains running/DRM master;
plane75 has FB0/no CRTC, no browser/Weston/supervisor/helper or owned forwarding
survives,8450/data are absent, GPU is suspended/utilisation0, MIC OFF/PCM closed,
taint0 and no browser GPU modules loaded. No Orange or WPE/user data operation.
The two extra sealed-AMR-identical standard stages are pruned by the same
byte-checked method. Across four new stages2407857324 logical bytes are removed;
all AMRs, canonical runtimes, SDK, source, rollback and evidence remain.

The candidate has repeatable bounded throughput/input gains and no observed
programmatic/memory regression, but does **not** pass every required gate.
Keep ordinary defaults upstream and the experiment publication-blocked.
The lightweight follow-up below retains the original pair-b failure rather
than change thresholds. Native preparation-window effects remain separate
from Renderer painting, raw-input admission and presentation waits.
Untraced real-site/game, video, other-SKU/default-direct, optical pixel and
public source/security acceptance remain open; do not call GPU stutter solved.

## Lightweight Physical Follow-up

On the same Y07 boot, two fresh8450 installs reuse the exact physical AMRs and
ten-second twelve-swipe train above. No engine/backend/driver/input/refresh
change or build occurs. Only optional Wayland, benchmark, Blink and native
Paint recording categories are removed; `viz`, `graphics.pipeline`,
`input.scrolling` and the native timing ring remain. This is still instrumented,
not zero-observer performance. The pre-run plan records first-pair review before
deciding whether to execute the remaining four windows.

| Window | Native FPS | Interval P95 | First / regular / inertial input-to-KMS P95 |
| --- | ---: | ---: | --- |
|7ms|37.448|33.848ms|130.816 /125.564 /135.835ms|
|11ms|39.420|50.631ms|92.036 /108.788 /118.708ms|

All24 first updates join by exact display/native IDs. Regular/inertial coverage
remains explicit:95/132 and321/366 for7ms,103/132 and174/184 for11ms. Unassigned
events are not invented as presented. Both actors pass all four directions,
scoped Mali/WebGL,33 stopped visible pixel points (maximum error0), unchanged
crash counters and orderly Home cleanup. No repeated client frame or observed
unpresented root-commit serial is detected.

The relative frame-tail gate fails again,50.631/33.848=1.496. Regular/inertial
candidate P95 still exceeds100ms. At the planned review, stop further repetition
of this parameter: the protective crash/extreme-regression stop did not fire,
but additional samples cannot erase this failed window. The remaining planned
pairs are **not executed**, and no ordinary-default/performance promotion occurs.
This rules out expensive Paint tracing as the sole explanation for this failure;
it does not establish one unique causal bottleneck or equivalence to no tracing.

An exact-joined nested-phase census replays the input analyzer before querying
the actual matched EventLatency slice IDs. For the12 first updates/configuration,
SubmitCompositorFrame-to-presentation P95 is93.492/75.539ms, while
Generation-to-BrowserMain is7.497/13.148ms and RendererCompositorProcessing is
1.070/0.662ms. ReceiveCompositorFrame-to-StartDraw is30.754/24.117ms;
SwapEnd-to-presentation is31.756/30.077ms. These nested quantiles **cannot be
added** or labelled exclusive CPU time. Remaining producer/Viz/Wayland/native
waits require separation before a further policy change. Current source already
speculatively passes single-finger DOWN; there is no unconditional160ms
single-touch wait to remove. The existing GPU command already requests double
buffer compositing; adding that flag again is not a fix.

Private evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Artifact | SHA256 |
| --- | --- |
|`repaint-light-plan-20261021-a.json`|`152f5b9bcbbd86eaa9a9e27290d3c12b4b41397faa94fc71844c71c3809010f7`|
|`repaint-y07-light-pair-a-20261021-a.json`|`5382d5f13b5768c7e462bf5d231430ee6186a2df5cb5a31edd620ae0e05c8ec4`|
|`repaint7-y07-light-20261021-a/input-phases.json`|`0d16dda739532d53fa1682047575d5b29f537ffbbe31a35da4ffb28f6bb76671`|
|`repaint11-y07-light-20261021-a/input-phases.json`|`585e6b50f5f42fff122b52171be86131e6cac17440f0ceb91df5501a9f9ed76d`|
|`repaint-y07-light-final-audit-20261021-a.json`|`b66a8d66c307f5fa717937f27f3828cd2a38802355083b501c0fd299bc93ae7c`|

Replay scripts and their own hashes accompany the reports. Independent final
audit checks MiniApp273/birth89/master preserved, plane75 FB0/no CRTC, no
browser/Weston/supervisor/copy/WPE processes or owned forwarding,8450/data absent,
GPU suspended/utilisation0, MIC OFF/PCM closed, taint0 and no browser GPU module.
Orange is offline and receives no commands. WPE8449/user data remain untouched.
Only about13MiB of necessary evidence is added; no expanded runtime/staging or
new engine cache is created. Existing frozen full-test inputs remain unchanged;
this is an evidence/documentation batch, not a newly rebuilt or fully accepted
production release. The full adaptation goal stays open.
