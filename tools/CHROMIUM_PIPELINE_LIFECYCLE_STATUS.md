# Pipeline Lifecycle Classification Repair

2026-10-21, based on `5222bba`. This repairs the host analyzer, **not** Chromium
rendering or latency. No engine, runtime, AMR, driver, refresh, memory, fence,
frame release or device input policy changes. Previous GPU failures stay failed.

## Reproduced Defect

The real `pen-cache45-y07-control-20261021-b` trace fails the old analyzer with
`Duplicate pipeline stage`. Two surface trace IDs each contain repeated
`STEP_DID_NOT_PRODUCE_COMPOSITOR_FRAME` and `STEP_DID_NOT_PRODUCE_FRAME` events.
Pinned upstream `AsyncLayerTreeFrameSink::DidNotProduceFrame()` and
`CompositorFrameSinkSupport::DidNotProduceFrame()` emit these as BeginFrame
lifecycle attempts, not unique produced-frame stages. Treating every observed
step as a unique frame timestamp incorrectly rejects this trace.

`native_pipeline_timing.py` now classifies only these two known event kinds
separately, requiring their surface-ID domain and a valid integer timestamp.
It preserves total/per-kind counts and all repeated-ID timestamps. They cannot
replace generation, submission, receive, aggregation, draw, swap or completion.
Every existing uniqueness, chronology, process, callback-owner and native-ID
join remains enforced; unknown stages do not receive this exception.

Three added regression methods first fail on the old implementation. The13-test
module then passes, including missing/duplicated produced stages and malformed
lifecycle events. Real-trace replay also executes the exact old implementation
from Git in memory to reproduce its rejection; it does not overwrite old source
or results. The formerly successful search-on sample's timing, callback, GPU
task, fence and native results remain identical after classification repair.

## Actual Replay

Eight preserved traces now cover2940 exact native/display/backend frame joins:
the cache off/on pair and all six heavy-trace repaint windows. Each has complete
fence handoffs, zero repeated client frames and no unpresented observed root
commit; no trace, native record or failed performance gate is dropped. New
`pipeline-lifecycle-repair-20261021.json` files coexist with earlier reports.

On the formerly rejected356-frame control,102 frames explicitly wait on a
verified Wayland frame callback: wait P957.156ms, post-callback playback
P950.124ms. Receive-to-Viz-draw P95 is33.506ms. A separate exact-ID census binds
the draw thread, process-owned pending-swap spans and upstream `Swap throttled`
events:307 frames overlap a pending swap,290 explicitly observe the cap reached,
with pending/cap1/1. Pending overlap P95 is30.449ms. Overlap is wall coverage,
not exclusive CPU or proof that increasing the queue is safe.

The six repaint windows similarly retain receive-to-draw P9531.628-32.432ms
at7ms and25.035-27.107ms at11ms. This locates material backpressure but does not
erase the11ms frame-tail failure or establish a complete latency fix. The
[earlier two-to-one pending-swap comparison](CHROMIUM_GPU_SWAP_QUEUE_STATUS.md)
already favored one pending swap for latency; do not blindly undo it. Next bind
late swap ACKs to their actual predecessor buffer-release and presentation
events. Do not bypass acquire/release fences, fake ACK success, increase queue
depth or repeat rejected finish-timer/NONBLOCK candidates from this census alone.

## Checks And Evidence

`npm test` passes, including existing native sanitizer and repository gates;
this is not an engine-wide ASan build. `npm run check` exits0 with the existing
cnpm recommendation and Node deprecation advisory. No new ABI/build or physical
acceptance is claimed because no runtime binary changed. Y07 remains
MiniApp273, GPU suspended/utilisation0 and taint0, with no browser/Weston/
supervisor/copy process. No device is installed, no user data is opened, and
Orange is offline. The full adaptation and public-delivery goal remains open.

Private evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Artifact | SHA256 |
| --- | --- |
|`pipeline-lifecycle-replay-20261021-a.json`|`dbafae5ab27a668d02ea549f48339a52890e9ca9305c41ca4b4b92770291b013`|
|`pen-cache45-y07-control-20261021-b/pipeline-lifecycle-repair-20261021.json`|`87c435c91f935cc4202ea31114aa77037e7af304e5a9e61344dc5df8b4938521`|
|`pen-cache45-y07-control-20261021-b/swap-backpressure-20261021.json`|`917af42f8d9f5152c1c02c41b9e96b9ebb77099912fae49d547b2f7e47ad29b6`|
|`../logs/pipeline-lifecycle-host-tests-20261021-a.log`|`0163f2680e18f8f9c5946b72a4bef8e308eeef4f93213809d4657c9afbeef127`|

The replay, backpressure census and completion-source test receipt preserve
their scripts/inputs and hashes. New evidence is small; no engine cache,
expanded package staging, SDK or rollback artifact is created or removed.
