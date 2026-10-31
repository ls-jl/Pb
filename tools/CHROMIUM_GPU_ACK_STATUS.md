# GPU ACK And Tile Flush Diagnosis

2026-10-21. This batch localizes real source-buffer/ACK and GPU task behavior;
it does not yet repair the remaining input/painting tail. Production engine45,
backend7ms, driver, memory, refresh, fences and release policy are unchanged.
The only committed code change, `dbad543`, admits a narrower **diagnostic**.

## Exact Release Chain

The preserved356-frame control is joined by display ID, consecutive submitted
backend IDs, host/GPU process identity and the actual predecessor buffer ID.
Every selected predecessor has exactly one observed release; no FreezeTimeout
synthetic release occurs. No nearest-time substitution is used.

| Stage | Control P95 | Control Max |
| --- | ---: | ---: |
| Playback to predecessor release |17.066ms|20.470ms|
| Release to Browser ACK |0.086ms|0.231ms|
| Browser ACK to GPU OnSubmission |2.787ms|70.981ms|
| GPU OnSubmission to finish |0.088ms|0.234ms|
| GPU finish to Viz ACK |1.060ms|8.857ms|

This disproves a general long delay **after release in Browser** for this case;
it does not authorize releasing the old buffer earlier. ACK for the current
frame makes its predecessor reusable, not the current scanout. Signed timing
shows the old source release usually precedes the current native repaint.

## Two Bounded Device Captures

Only Y07 `7G12000010905426`, same boot/MiniApp273/birth89, is operated. Both
fresh8450 installs reuse AMR SHA256
`7668751432b6ff2c9743cb6c9df06d8c93f301d7d29792801982b6bebb16663e`,
the ten-second twelve-swipe local dense fixture and explicit worker-v1 visibility.
No WPE import, real video site, paid game or capture stream is used.

1. Task/Wayland tracing, without Paint or GPU commands:346 exact native joins.
   The70.981ms ACK delay does **not** recur; maximum is19.862ms. Of that delay,
  19.547ms overlaps one24.820ms GPU Scheduler task (21.775ms whole-task CPU),
   plus0.211ms a Mojo task; only0.104ms is unaccounted. A separate captured
   Scheduler task takes88.650ms wall/39.099ms CPU, but its commands are unknown.
2. Explicit GPU/task/Wayland tracing:348 exact joins,8.209MB within the16MiB
   cap, no reported data loss. The longest84.740ms Scheduler task contains
   `RendererRasterWorker -> CommandBuffer::Flush -> OnAsyncFlush ->
   DoEndRasterCHROMIUM::Flush`; the final tile flush takes79.518ms wall and
  35.242ms thread CPU. No shader compilation/upload/driver-wait partition is
   established by these categories.

Both captures join all12 first-scroll updates. First/regular/inertial input
P95 is137.008/126.572/136.036ms in the first and131.532/181.058/119.451ms in
the second. These are distinct instrumented samples, **not** a performance A/B.
All eight functional direction sessions, scoped Mali/WebGL and36 stopped-image
points pass with error0. This is not every-frame or optical no-tearing proof.

The parser admits physical GPU command tracing only with Y07, GPU, explicit
Wayland+task flags, the unchanged10s/one-round/native/edge workload, and no
main-frame/Paint/cache/native-stack companions. CPU/other-SKU/missing companion
and mixed diagnostics are refused before ADB. Forty-five actual parser/geometry
tests and full `npm test` pass; `npm run check` exits0 with existing advisories.
No new runtime binary or AMR is built. Earlier performance failures stay failed.

## Concrete Production Gap And Next Fix

Follow-up: [Profile-bound cache integration and its validation record](CHROMIUM_SHADER_CACHE_STATUS.md).
The diagnosis below describes the pre-repair engine and remains historical
evidence, not a claim that the new overrides are still missing.

`pen_browser_client.h/.cc` overrides none of
`GetShaderDiskCacheDirectory`, `GetGrShaderDiskCacheDirectory`,
`GetGraphiteDawnDiskCacheDirectory` or `GetGPUPersistentCacheDirectory`.
Pinned Content defaults return empty paths; its GPU factories consequently have
no embedder disk-cache root. Captured `GpuPersistentCache::LoadImpl/StoreImpl`
events report `persistent_cache=false`. This means that instance's disk cache
is uninitialized, **not** that its memory cache has no hits. It is a real
integration gap, not yet proof that fixing it removes the79.518ms flush.

Implement all roots per validated persistent Profile; Guest must keep empty
roots. Do not guess a Profile ID or share cached site-generated programs across
Profiles. Current Profile loading runs in `PreMainMessageLoopRun`, after Content
initializes the GPU factories. Initialize the existing asynchronous BrowserStore
snapshot earlier, in `PostCreateThreads` before Content's
`PostCreateThreadsImpl`, rather than duplicate SQLite selection in supervisor.
Keep the loader, migration, deletion-intent checks and IO failure semantics;
verify ThreadPool/startup ordering and fail before any WebContents on bad state.
Publish stable cache paths to BrowserClient without dereferencing UI WeakPtrs
from arbitrary threads. Create private directories before the factories run.

Rebuild from the fixed overlay and revalidate actual initialization, file
creation/reuse, Profile switch and Guest non-persistence. Measure cold and warm
restarts separately with the same pages; fresh-test data alone cannot prove
cross-process cache reuse. Existing hooks and false availability are a repair
lead, not permission to claim a shader cause or a speedup without evidence.

Do not enable `GpuYieldRasterization` as a speculative fix: its PaintOp yield
cannot preempt this observed EndRaster flush, which already yields afterwards.
Do not skip flush/fences, synthesize ACKs, increase queue depth or lower refresh.
Keep unresolved general pacing, second-SKU, default-direct, source/security and
full-adaptation gates open.

## Evidence And Cleanup

Private root `/srv/wpe-build/chromium-pen/diagnostics/` retains plans, source
hashes, scripts, exact trace ancestry and both successful/failed hypotheses.

| Artifact | SHA256 |
| --- | --- |
|`pen-cache45-y07-control-20261021-b/release-ack-stages-20261021.json`|`4fd38fdc256beef754e7d4deab84ee28d03d219d5c65cbd7165ab5f66b49b4f8`|
|`gpu-ack-y07-task-20261021-a/release-ack-tasks-20261021.json`|`b246e371216872536746be7632d3cccf6af570246c3ea5bb501d829c5daac782`|
|`gpu-ack-y07-command-20261021-a/raster-flush-ancestry-20261021.json`|`b54ec657254624eaa44fb3ac92ebd5ae3de928c15c26bb3b3cc5540f0f334237`|
|`gpu-ack-final-audit-20261021-a.json`|`b1003aea247692a553594b55fdbf4022466364af66f87da9db2454357eeac1b8`|
|`../logs/gpu-ack-task-host-tests-20261021-a.log`|`06fd188cdb7c1ae2f1a27a66dbbdd5ab69e4c1cd09d2ca3c08da0c260c77d2b8`|

Final independent read-only audit confirms test8450/data/forwarding absent,
no browser/Weston/supervisor/copy/WPE process, MiniApp/master unchanged,
plane75 FB0/no CRTC, GPU suspended/utilisation0, MIC OFF/PCM closed, taint0 and
no browser GPU module. Orange remains offline; it receives no commands. WPE8449,
user data, SDK, source and rollback are preserved; no large build cache or
expanded package staging is created. The full goal is not complete.
