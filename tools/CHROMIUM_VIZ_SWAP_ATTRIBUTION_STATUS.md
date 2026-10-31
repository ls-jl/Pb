# Current GPU Swap And Render-Pass Attribution

2026-10-23, based on `0bbfa30`. This batch adds tested offline analysis and
fresh hardware evidence, **not a rendering fix or performance promotion**.
Ordinary visibility stays direct. Engine, GPU libraries, input authorization,
fences, buffer ownership, refresh, memory policy and media are unchanged.

## Reproducible Analysis

`analyze_pipeline_trace.py` now includes `native_swap_backpressure.py`. It joins
send, GPU-finish and ACK by actual display ID and Viz process/thread. For each
verified renderer/native frame it separately reports:

- Receive-to-draw time and the union of overlapping earlier same-Viz swaps.
- Explicit throttle observations and the actual pending/cap values.
- Time outside those swap intervals and the last observed prior ACK-to-draw.
- Send-to-GPU-finish, GPU-finish-to-ACK and signed ACK-to-KMS intervals.

Other swaps are temporal overlap, not invented dependencies. Partial boundary
swaps remain listed; unobserved work is not declared idle. ACK is not KMS or
physical pixel completion. Selected frames missing an ACK/owner/stage fail
closed. Nested overlap is unioned, and negative feedback intervals are retained.

Four queue tests cover exact IDs, foreign owners, overlap, boundary records,
reversed/missing/duplicate evidence and signed feedback. Replaying the older
349-frame input-queue trace reproduces **every original pipeline field exactly**;
the queue report is additive. Its overlap definition uses send/ACK boundaries,
not the separate historical `DisplayScheduler:pending_swaps` scopes.

## Actual Current50 Y07 Screen

Only AArch64 Y07 `7G12000010905426`, stock5.10.160, is operated. Orange
`MEB0400008900794` is authorized but remains absent. No kernel/module change or
WPE8449/user-data mutation occurs. Native spawn/supervisor and cooperative hole
remain in use; MiniApp is never paused.

Both packages reuse raw engine
`4070eafb34be5e6978e647232b375e8785d6b399dccf711e4750faf4ca5b5dbd`
and JSAPI9bf5. The previous source-copy and matched direct-control sealed AMRs
are reverified, not rebuilt or relabelled. The source-copy runtime's86 ELF ABI/
dependency checks pass read-only. No new Ninja, engine or runtime copy is made.

Source-copy first, direct second: each records one10s native-portrait physical
train with Wayland/tasks enabled. Each completes12 DOWN/UP, no cancels, all12
first-scroll display joins, four functional directions, retained marker/circle
geometry, advancing scoped Mali WebGL and orderly Home. This is instrumented
diagnosis, not three repeated untraced comparisons or peak-memory acceptance.

| Observation | Direct | Source Copy |
| --- | ---: | ---: |
| Selected KMS frames |311|349|
| Frames with explicit throttle |272|305|
| Observed pending swap / cap |1 / 1|1 / 1|
| Receive-to-draw P95 |47.08ms|33.39ms|
| Send-to-GPU-finish P95 |52.41ms|35.13ms|
| GPU-finish-to-ACK P95 |0.74ms|1.09ms|
| Last overlapping prior ACK-to-draw P95 |5.03ms|5.67ms|
| First generated scroll-to-KMS P95 |255.26ms|135.37ms|
| Subsequent generated scroll-to-KMS P95 |220.19ms|148.25ms|
| KMS completions/s |32.30|35.93|
| Webpage updates/s |16.48|17.47|
| Webpage update interval P95 |101.3ms|101.3ms|

These different cohorts/nested boundaries cannot be added. One chronological
pair cannot promote the worker or claim a general speedup. Both still miss the
input target. Effective double buffering/pending limit1 was already present;
changing the buffer count again is not a new diagnosis. GPU-finish-to-ACK is not
the dominant ordinary wait in these observations.

## Render-Pass Shader Blind Spot

The source-copy Wayland trace has an81.284ms GPU `RunNextTask` and one76.534ms
fence-reply queue outlier. Without GPU/shader categories, their internal cause
is not established. A third, separately instrumented source-copy run adds those
existing categories, not a runtime switch, and passes the same four-direction/
12-contact functional checks with346 selected native frames.

The original analyzer selects only EndRaster flushes >=50ms. Its preserved
report correctly has no such roots:405 flushes have maximum10.698ms. That narrow
result does **not** establish absence of a long GPU command. Actual ancestry
instead records:

| Nested scope | Wall time |
| --- | ---: |
| `FinishPaintRenderPass` |78.348ms|
| `shader_compile` |70.523ms|
| `driver_link_program` |55.880ms|

The link scope also includes link-status checking; these are overlapping wall
times, not isolated GL-call or additive CPU costs. The five descendant shader
records include one cache miss and two driver compiles. This is a fresh Profile,
not evidence that warm binary restore is broken.

`analyze_scroll_stalls.py` now emits explicit v2 command attribution, selecting
both named raster-flush and render-pass commands. Its real SQL is executed
against SQLite regression data: the old predicate misses the render-pass row;
the new one retains it while rejecting foreign processes, shorter, incomplete
and boundary-crossing records. The existing phase/ownership tests still pass.
On this actual trace, one render-pass root overlaps5 of400 explicitly joined
input intervals. Overlap is not causation and does not explain the other395.
The original narrow report is kept, not rewritten as the new result.

Next distinguish this render-pass program's cold versus same-Profile warm
restore, and retain the separate steady receive/draw/native preparation waits.
Do not repeat an unchanged clock/repaint/NONBLOCK experiment, fabricate ACKs,
release a buffer early, or claim a shader hitch explains every slow frame.

## Current50 Same-Profile Restart Screen

The bounded follow-up `renderpass-warm-y07-20261023-f1` reuses the same sealed
source-copy package. Native10s -> orderly Home -> the same installed app and
Profile/cache -> a new Browser/GPU native10s -> the remaining three functional
directions. No cache copy/deletion, live database write, engine or driver change
occurs. Both windows complete12 physical contacts and exact first-scroll joins.
All original geometry/pixel/WebGL/scope and Home cleanup checks pass.

Actual restart validation requires the same private Profile/cache inode, new
session/supervisor/Browser/GPU identities and observed persistent-cache hits.
Hits bracket preparation and stopped-page checks, not only the timed trace.

| Observation | Initial | Warm |
| --- | ---: | ---: |
| Native frame joins |343|355|
| EndRaster flush count / maximum |413 /75.752ms|418 /18.346ms|
| FinishPaintRenderPass count / maximum |357 /8.515ms|368 /14.396ms|
| Shader construction |70.800ms|2.475ms|
| Skia cache miss / hit |1 /0|0 /1|
| Driver compile / link scopes |2 /1|not observed|
| Largest driver link/status scope |54.703ms|not observed|
| Persistent disk hits before -> after |0 ->0|12 ->25|

Command counts/maxima cover the complete bounded trace; native joins use the
active KMS snapshots. These are different denominators, not summed work totals.

In this fresh run the cold shader is constructed inside **EndRaster**, not
inside the earlier78ms render-pass invocation. Do not merge those roots or
claim identical shader-key identity: no per-program key was traced. The pair
observes a current-engine warm cached-program path without timed driver
compile/link; it does not establish universal future reuse or zero-cost linking.

The warm trace still has first/regular/inertial input-generation-to-KMS P95
158.775/144.922/135.855ms. Existing queue/preparation delays remain; neither a
new cache policy nor performance/default promotion follows this one instrumented
pair. Earlier historical warm-restart results are not relabelled current50.

Receipt SHA256:
`08d955d737ca725ad5267f4419b99cc71b887b440b7d137cd2576614dc04ecf8`.
Cold/warm `pipeline` and v2 `command` reports use the explicit combined receipt
and phase selection. They are replayed again by
`profile-display-audit-20261023-g.py` before its independent idle-device checks;
audit SHA256 `f8be180fe5d5b3d30a562cf22ac2c7d176f9af245eca2130a27d4828e448bed5`.
The warm actor is unchanged and the previous frozen host tests apply; the later
profile-display full host suite also passes. No new runtime staging is created
for this warm comparison. The full goal, persistent latency, Orange, optical,
untraced performance and broader adaptation/release gates remain open.

## Evidence And Cleanup

All paths below `/srv/wpe-build/chromium-pen/diagnostics/`:

- `source-copy-wayland-y07-20261023-d1/receipt.json`, matching pipeline/input
  reports, and `direct-wayland-y07-20261023-d1/receipt.json` plus reports.
- `source-copy-shader-y07-20261023-d1/receipt.json`, pipeline/phase reports,
  preserved `source-copy-shader-stalls-20261023-d1.json` and explicit
  `source-copy-shader-command-stalls-20261023-d1.json`.
- The new command report SHA256 is
  `7f4e46fad852b4647704cf57e457fb3822a0aa17739046e623386e716e5e9c16`.
- `wayland-queue-legacy-replay-20261023-d.json`: original-field equivalence.
- `wayland-queue-audit-20261023-e.py` recomputes all three complete pipeline
  reports, current source/fixture hashes, exact input joins and shader ancestry,
  then independently checks live cleanup. Result SHA256:
  `f091509901848ad269e1c67407df936b30d308205cc41ec81fcbcad0f9c3726c`.

The audit confirms unchanged boot/MiniApp273/birth89/taint0, sole MiniApp DRM
master, detached planes75/89/103, GPU suspended/utilisation0, RGA0 buffers/
requests, PDM closed/MIC OFF and no owned browser/worker/fixture/app8450/forward.
Final full `npm test` passes, including native ASan/UBSan and the new queue/SQL
cases. Log `wayland-queue-final-host-tests-20261023-e.log` has SHA256
`a408ea69a8c0c9a0835380230262b36cad8ecf06c86f255913abab938acb8fb5`.
`npm run check` exits0; `wayland-queue-final-cli-check-20261023-e.log` retains
the existing optional cnpm advisory. No runtime rebuild is inferred. No expanded AMR/runtime
staging was created to prune; bounded traces/source/evidence/SDK/rollback remain,
with about24GiB root reserve. Broader adaptation, Orange, optical, sustained,
IME/media and public/security gates remain open. The full goal is active.
