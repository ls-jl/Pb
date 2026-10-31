# Physical Input Visibility Comparison, 2026-10-22

This is a bounded diagnostic comparison, **not** production promotion. Direct
visibility stays the default. The earlier cached-GEM automatic-scroll pacing
failure remains failed; this does not rerun that screen to seek a pass.

## Question And Controlled Inputs

[Combined paint attribution](CHROMIUM_FRAGMENT_PAINT_STATUS.md#combined-layerfragment-tree-follow-up)
removes the apparent isolated replaced/image hotspot. The next question is
whether full-coverage direct alpha reads block the cooperative compositor during
real input, and whether the existing async worker removes that specific cost.
There is no new engine, GPU driver, scheduler, memory, synchronization, refresh,
culling, media or production-input change in this batch.

Both packages use engine
`4814908354f36eed32e4695d8718da52a73dec39ae35a380d592b272b7bfcaef`, backend
`3bdab524ae1634d125af063f367e659960ba40edf45210207cbcb547b440acf7`, the same
JSAPI/supervisor, existing-device-only scoped Mali, baseline memory and official
direct MPP/encoder. The candidate adds only `pen-vis-copy`, its isolated RGA
library, original header notice and `worker-v1` marker. All 701 common
non-metadata archive files are byte-identical. Runtime and Falcon manifests
differ as expected; every Falcon certificate size/MD5 and its exact delta is
independently verified, not ignored as an arbitrary metadata exception.

| Package | AMR SHA256 |
| --- | --- |
| Direct | `4a38fee0febdff7e6b59dfb09c6b9016ff40ba2600126e4024663600cfbe2cef` |
| Explicit worker | `cebf7c6a7274ca71427e8b8a3f3906fd2eb977ce82939e8965d050a6f2e04929` |

The worker runtime is `pen-m150-4814908354f3-16f1e97c8004d853`. Assembly renews
source/overlay, completed build, notices, AArch64 ABI and static dependency
checks. The actual RGA binary's source/license gate is separate from the
conditionally redistributable Mali driver. This explicit development runtime
does not grant RGA/public-security or full GPU-release approval.

## Hardware And Workload

Only Y07 `7G12000010905426`, AArch64 stock5.10.160, is operated. Orange is
offline and receives no command. Each package gets a fresh8450 installation
and database; WPE8449/user data are not imported or altered.

One fixed-order direct/worker pair uses the same native-portrait568x1130 content
geometry, toolbar-auto-hide OFF, 480 cards, 96 unique generated images, 480
decoded images, 2,400 nodes and30Hz decorative transforms. Each10s run injects
twelve trusted12-step/requested180ms swipes on the unchanged600ms schedule,
with the same150ms late-start rejection. All twelve DOWN/UP pairs arrive, with
zero cancels and no invalid cadence. The four-direction functional/corner/
multitouch/WebGL/scoped-map/settled-image and Home checks also pass independently
per actor. These do not prove every physical scanned frame is tear-free.

Native frame/input and Chromium task/main/Wayland traces are explicit. Detailed
Paint/cache/layer/fragment tracing and ptrace sampling are off. Both complete
proto traces pass loss/error/clock/hash checks. No protection threshold or
collector timing is relaxed. Performance sampling is edges-only: no peak or
stable PSS claim follows from it.

## Results And Accounting

| One diagnostic window | Direct | Worker |
| --- | ---: | ---: |
| Page updates/s |20.373|22.165|
| Page update interval P95 |100.4ms|68.0ms|
| KMS completed frames |311|346|
| KMS interval P95 |67.449ms|50.638ms|
| First generated scroll update -> KMS P50 |148.858ms|84.067ms|
| First generated scroll update -> KMS P95 |210.429ms|114.873ms|
| Observed main-context check segments |127|369|
| Check-segment P50 |15.153ms|0.913ms|
| Check-segment P95 |18.344ms|4.144ms|

The segment populations are **not** identical jobs: worker rows include139
completion callbacks and91 waiting rechecks. Do not label its segment P95 as
total visibility-job latency. Sequential raw records identify139 complete jobs,
no unmatched/trailing job, total-job wall P50/P95 of10.517/27.202ms and measured
submit/completion visibility-call sum P50/P95 of4.338/5.496ms. Async wait is not
reported as a blocked main loop. Event-loop scheduling contributes to job wall.

The direct phase counters attribute1743.215ms of1891.591ms measured visibility
time to alpha scan:13.726ms mean/19.467ms max, zero observed scan page faults.
Worker phase accounting is389.763ms scan/139 complete observations,2.804ms
mean/4.348ms max; that includes its recorded copy/scan boundaries, not an
isolated RGA kernel measurement. Counter means/maxima are not per-job P95s.
The actual browser passes its2,789,376-byte copy self-test and active process
observations include the worker. Y07 uses its existing cached DMA heap route,
not the Orange-only missing-heap GEM fallback.

Explicit display IDs match all12 first-scroll updates in each trace to native
commits, not nearest timestamps. Direct also matches57 of132 regular updates;
worker matches87 of132. Unlinked/coalesced regular and inertial events remain
counted, not assigned invented presentation times. Chromium generation -> KMS
completion is neither hardware-interrupt -> photon latency nor physical scanout.

The strict main-frame reader separately observes246 direct mains and277 worker
mains. Main wall P50 is19.497/19.689ms; main-to-first-draw P95 is93.115/69.815ms.
Renderer main work and downstream queueing therefore still need work; a cheaper
visibility component does not eliminate the full input/render pipeline.

Realized scroll ranges differ (10017px/5472px), despite identical native
gesture commands. Consequently this is the same input protocol, not proof of
identical visited-content/repaint work. Fixed order, one sample per side and
trace overhead also prevent statistical or untraced performance acceptance.
Both page throughput and absolute tails remain below the final goal. The old
landscape regression is not superseded, and `default_promoted=false` remains.

## Evidence, Regression And Cleanup

Private roots below `/srv/wpe-build/chromium-pen/diagnostics/`:

| Evidence | SHA256 |
| --- | --- |
| `visibility-physical-direct-20261022-a/receipt.json` | `c1f72791ff9f85bf5f341d5b75490fc8664187b73c83e12973e7abcefcb14230` |
| `visibility-physical-worker-20261022-a/receipt.json` | `5464b471f461b7768bdbbf84353aee8c6fdc0d1fe948e65b1a4e1e9c00a100bc` |
| Direct `input-analysis.json` | `557a2c20f4b0b7c62fac381083ec3b25132ab599ae73f64b2260fe8678bcb33b` |
| Worker `input-analysis.json` | `ad581ee9e949a8aa1e2e7d717b6bb61ddf9f41a35965061ce72eade211e0f666` |
| `cached-visibility-physical-binding-20261022-a.json` | `f27dd88bee93c80e6366ceb1c9d406c1df76d8caf01f7ec6a59a51d16e65ac9a` |
| `visibility-physical-final-audit-20261022-a.json` | `99bca803d24c98cb6823565f8404c89ad0dc3fb08a27f41d3b8f6b0110a85e8b` |

The first archive comparison correctly refuses an omitted Falcon manifest
delta before producing an audit. Its corrected comparison verifies all
non-certificate settings and the exact changed/new certificates. It does not
allow unexplained executable/resource differences.

Full frozen host regression and MiniApp check pass before hardware use; see
the paint-tree follow-up for exact log hashes. No additional production source
is edited during these tests. Both actors restore successfully; independent
final checks rebind collector/fixture/native source hashes, old boot,
MiniApp273/birth89, taint0 and absent crash counter. No browser/Weston/worker,
test8450, forwarding or owned plane remains; MiniApp is the sole DRM master,
GPU suspended/utilisation0, microphone MIC OFF and all PCM streams closed.
No kernel/firmware/module changes, system-cache dropping or existing user-data
modification is used.

The sealed candidate AMR and both manifest receipts are hash-verified/fsynced
under `/home/ls-jl/dictpen/chromium-artifact-archives/visibility-physical-worker-20261022-a`.
Only then does the sealed-AMR staging verifier prune602,478,708 logical bytes
of duplicate assets/native staging. Canonical runtime, source, SDK, symbols,
rollback, sealed packages and raw evidence are retained; root stays above20GiB.

Next work must account for queued input/main-frame/draw delays and the older
landscape regression before proposing a default policy. Do not shorten
authority checks, bypass synchronization, drop damage coverage, lower refresh
or repeat unchanged promotion screens to obtain a favorable result. Orange,
sustained/untraced performance, physical scanout, remaining IME/media and public
release acceptance remain open; the full adaptation goal stays active.
