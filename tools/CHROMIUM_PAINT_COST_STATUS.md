# Y07 Paint Cost Diagnosis

## Scope

2026-10-20, following `d661e1c`. This is a diagnostic-only batch: no engine,
GPU driver, crop/damage policy, memory budget, refresh setting, fence or release
behavior changes. The current 42-patch engine and presentation-corrected
platform remain unchanged. WPE and user data remain untouched.

`miniapp_rotation_trial.py --performance-paint-trace` explicitly adds the
upstream `blink` category. It requires main-frame correlation, which already
requires bounded Chromium/native tracing on the owned local performance fixture.
Default tracing is unchanged. The buffer remains 16MiB, export cap 32MiB,
sampling/systrace off, and trace loss fatal. Invalid direct construction closes
the CDP client. This is not a default-on profiler or public browsing telemetry.

## Actual-Frame Analysis

The analyzer retains exact Renderer/main/source/sequence joins, drawn/aborted
cohorts, valid CPU samples and interval union. New scopes are:

- `LocalFrameView::pushPaintArtifactToCompositor`
- `PaintArtifactCompositor::Update`
- `Blink.Paint.UpdateTime` (the pinned source's `PaintTree` UMA scope)
- `PaintController::commitNewDisplayItems`

PaintTree accounting intersects cull/display-item-commit spans with that frame's
actual PaintTree spans and unions overlaps before subtraction. Cull updates
outside PaintTree do not get subtracted. Nested scopes do not double count;
missing PaintTree is unknown, not zero. Percentiles are never subtracted from
each other. The residual includes painting, flag propagation, cache bookkeeping
and other uninstrumented PaintTree work; it is **not** an isolated PaintFrame,
Skia raster, GPU shader or physical display latency measurement.

## Bounded Y07 Result

Only Y07 `7G12000010905426`, confirmed AArch64, is operated. The connected MI6
is not used. Fresh app8450 and its independent data are removed after the test;
no cloud game or live-site traffic is used. The owned dense fixture has
480 cards, 96 decoded image patterns, fixed/transparent layers and programmatic
30Hz scroll/transform updates. It is not a physical-finger latency test.

The existing candidate AMR
`packages/miniapp-o9ymlm0y/8001779591038450.1_0_0.amr` is unchanged (SHA256
`30c3dae299c6d929a2f94b418a06e2c74381d108de7d9ba7625bc5f854bb7a54`).
Native/90/180/270 geometry, trusted corner/multitouch/cancel checks and eight
before/after-capture WebGL observations pass. All report progressing
`ANGLE (ARM, Mali-G52, OpenGL ES 3.2)`, not merely a feature-enabled label.
The one native 20-second diagnostic exports 12,327,916 bytes without loss,
below the unchanged limits. The pinned processor also checks loss/error stats
and exact monotonic clock identity.

854 complete main frames join exactly: 548 drawn and 306 aborted; no selected
main frame has an unknown terminal. Seventeen thread-CPU values exceed their
wall bounds and are excluded only from CPU distributions, not wall analysis.

| Drawn-Frame Observation | P50 | P95 |
| --- | ---: | ---: |
| Main wall |20.713ms|46.389ms|
| Valid main CPU (531 samples) |20.138ms|44.496ms|
| Complete Paint lifecycle |11.451ms|35.205ms|
| PaintTree |6.095ms|29.414ms|
| Cull + display-item commit inside PaintTree |1.270ms|5.668ms|
| Per-frame remaining PaintTree work |4.757ms|24.405ms|
| PushPaintArtifactToCompositor |5.009ms|6.195ms|
| PaintArtifactCompositor::Update |4.946ms|6.113ms|
| Display-item commit (508 observed scopes) |0.039ms|0.074ms|

The drawn PaintTree tail is substantially larger than artifact submission.
The source inspection's possible quadratic old-layer scan is therefore not
established as the dominant problem, and is **not modified**. The residual
requires narrower recording/cache attribution before a safe optimization.
Do not shrink cull/tile coverage, skip painting/fences, force a governor, enable
the previously failed external BeginFrame option, or claim this single traced
window demonstrates a speedup. Absolute pacing, real input, physical scanout,
second-SKU and full-adaptation/public-release gates remain open.

## Evidence

Private evidence is retained under `/srv/wpe-build/chromium-pen/diagnostics/`:

- `y07-paint-current-20261020-a/receipt.json`: actor, archive/input hashes,
  geometry/WebGL, loss-free trace and orderly restore. SHA256
  `9896338ec2ec31c66be199c3c30c6c136f5c4bce1be7b18288a2dbc07c6e9542`.
- `y07-paint-current-20261020-a/performance-native/pipeline-0.pftrace`:
  SHA256 `808fceb3af218f3d7ac5441c9e54b7385bbc319ce8ce89e8779609f96426f645`.
- `y07-paint-current-analysis-20261020-b.json`: final analyzer including
  PaintTree intervals, SHA256
  `a671c40a3e49b097138cb2d426731f6e93250c044f4107c5e66468f2f4eb0183`.
  The earlier `-a` lacks the added residual accounting
  and remains exploratory evidence, not relabeled as the final analysis.

Focused tests cover explicit opt-in, rejection before ADB, connection cleanup,
unchanged trace caps/loss gates and real analyzer behavior for nested/disjoint
intervals, out-of-PaintTree culls and missing observations. No engine rebuild or
new runtime package is necessary for these host diagnostics.

## Tests And Cleanup

Frozen `npm test` exits0 in291.00s, with all907 enumerated source/test inputs
unchanged. This includes12 analyzer,15 trace and40 geometry tests plus the
existing native sanitizers; it is not full-engine ASan or every hardware gate.
Receipt `paint-host-tests-20261020-a.json` SHA256
`7e63141cec55dbb37f64fccabe2507211f0dd49eea1250e831f8af12f2eb40ba`;
log `8c615e92c5fe6b780dada2bb6cc0f7a7adc8053ba4ee2a653fa8002cc80c1071`.
`npm run check` exits0 with its existing cnpm recommendation and Node deprecation
warnings; this is not a warning-free SDK/environment check.

`paint-final-audit-20261020-a.json` SHA256
`44bd6baeea3956b15a91285c17b197899d49c3ed1c8cf2df6329d54ac7e07496`
independently verifies the current actor/fixture/probe hashes, exact engine
build and platform module, unchanged907 host inputs, and post-test device state:
MiniApp273/birth89 running as sole DRM master, primary54 live, planes75/89/103
disabled, owned process/app/data/transfer/forward absent, stock Mali preserved,
no browser-loaded modules, taint0, unchanged absent crash counter, capture
closed, MIC OFF, MPP sessions empty and Master volume134/134. Retained kernel
error-pattern matches are0. The first audit invocation stopped on a host loop
variable overwriting the log basename; that read-only audit bug was corrected
before the final receipt was written. No device recovery writes were needed.

The package's verified expanded staging was already pruned in the preceding
batch. This trial reuses its retained AMR; it creates no new build directory or
expanded package copy. Keep the small bounded trace/evidence, rollback AMR,
canonical runtime, SDK, source and user data. No driver/module/governor, WPE,
phone, swap or filesystem-cleaning operation is performed on the device.
