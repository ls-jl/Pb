# Compositor Damage Ownership

2026-10-24, baseline `c5a4c0d`. This repairs native repaint bookkeeping, not
Chromium painting, GPU speed, all tearing or the complete adaptation goal.

## Defect And Fix

`pen-backend.c::present()` previously subtracted the entire output region from
`primary_plane.damage` after the rendering fence and blocking atomic commit.
Between GPU preparation and that callback, Weston can accumulate newer view/
output damage. Completion of an older prepared frame does not own that newer
damage. Full rendering can mask the ordering defect; its presence is **not**
proof that it caused the observed heavy-page stutter or white blocks.

The backend now consumes only the caller's prepared `damage` snapshot in
`repaint()`, before yielding to the GPU fence, or before synchronous CPU commit.
`present()` no longer modifies compositor damage. This follows the pinned
Weston10.0.1 DRM renderer's preparation-time consumption contract. No borrowed
region pointer survives the call, and failed preparation leaves damage intact.

GPU/CPU still repaint the full output. Fence/error handling, framebuffer
ownership/release, blocking KMS, completion timer, rendering clocks, refresh,
Mali/MPP, input authority and engine remain unchanged. No incremental DRM copy,
early release, new worker, per-frame IO or runtime flag is added.

## Actual-Source Tests And Build

The production `present()`/completion harness first fails its new no-damage-
consumption assertion on the original body. The real original `repaint()` also
fails the new prepared-region oracle. Both final paths pass under ASan/UBSan:

- Actual `repaint()` body with real pixman checks GPU/CPU preparation, retained
  unprepared regions, failure and capture deferral; renderer/driver boundaries
  are controlled, not a whole-Weston/GPU sanitizer test.
- Existing whole-backend callback harness checks CPU/GPU completion, committed
  FB ownership, failed commit/clock and retained uncertain storage. Completion
  may not subtract later damage. Existing shutdown/capture guards still pass.

Final full `npm test` exits0 (`check_repo: all checks passed`), including native
component sanitizers; optional unavailable fixtures remain explicit skips.
Log SHA256: `9a30ebb705f75c8b658ac090f5959a21bf8a1c8e880e1c74c11e5d465170941f`.
Final `npm run check` exits0 with existing cnpm/Node advisories, log SHA256
`d4d497b1a8799f848ed71ec444610d46f75a3656b7e8cc34a6bc92b044732103`.

Only native platform compilation is needed. New backend SHA256:
`3cc743436581a25b0012f3234af76cbf5c0854e150a94505072e96597eb3dab5`.
Runtime `pen-m150-d0872365bfb8-d5e16af3e2f51e86` passes84-ELF/ABI/dependency,
53-patch/overlay and notice checks. Its only changed payload versus the retained
default-direct control is `modules/pen-backend.so`; raw engine remains
`d0872365bfb8d0272693f688bba5ff64d1a7ef5829dd81871a907322533e77a5`.

## GPU Regression, Not A Speedup

Measured AArch64 Y07 `7G12000010905426`: same engine, scoped Mali, JSAPI,
480-card/96-image fixture, driver and settings. Three warm20s programmatic
rounds per native/rotate90 layout use edges-only resources, no active smaps or
Chromium/native timing trace. CDP/metrics overhead remains. This is ordered A/B,
not randomized independent trials, physical swipes or ordinary-package timing.

| Median | Native control -> fix | Rotate90 control -> fix |
| --- | --- | --- |
|Page updates/s|28.782 ->28.494|29.183 ->29.083|
|Page interval P95|50.8 ->50.8ms|50.2 ->50.2ms|
|KMS completed commits/s|29.006 ->28.723|29.358 ->29.243|
|KMS interval P95|67.531 ->67.529ms|67.535 ->67.506ms|

The four relative5% regression gates pass; page throughput changes-1.00%/-0.34%.
No meaningful speed gain is claimed. KMS tails still miss broader pacing goals.
All stopped image-cell oracles, four directions, circle/corner/multitouch,
actual Mali/WebGL/scoped maps and Home pass. Edge memory is not active CPU,
stable/peak PSS or unaccounted driver memory; stopped pixels are not optical
in-motion tearing or hardware input-to-photon acceptance.

## Orange And Preserved Failure

Orange `MEB0400008900794`, no Mali node/disabled GPU DT, explicitly uses CPU.
The first `bb3` invocation is failed/restored: I paired a device-loopback URL
with the controller's host-only server path, producing `chrome-error://`.
The corrected `bb4 --chrome-actions` uses the existing device fixture and
passes real four-direction restarts, retained geometry/pixels, trusted touch,
portrait eight Tabs, menu exclusion/paging, internal headers, theme/language
and Home. No browser network policy, TLS rule, kernel or KO is changed.
Neither this GPU-bearing/off package nor these UI checks are CPU-clean release,
Orange GPU, keyboard, media or sustained acceptance.

## Evidence And Cleanup

Under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Record | SHA256 |
| --- | --- |
|`damage-ownership-baseline-y07-20261024-bb1/receipt.json`|`e9130daacfedb4adc450eb64748c5fe66877a6a19a1bfdc45bf460ed59a7ef93`|
|`damage-ownership-candidate-y07-20261024-bb2/receipt.json`|`92f026bd1b11de1f0771cc639414fbf8aa34bd83ca29bebbe0041cfa9f3de4f4`|
|`damage-ownership-orange-20261024-bb3/receipt.json` (failed)|`a4372c3de971a4c6c3810fa80ada8b2fa4317cf06b89174588f358d3f5061568`|
|`damage-ownership-orange-20261024-bb4/receipt.json`|`c1c66d7671268437050182ddf082e095ecd171badf49381bdf78c79e02e9a3b8`|
|`damage-ownership-analysis-20261024-bb.json` / identical rerun|`2cca82d401da527cf0c99c42738655fd6fb6e6953976a4d9371977487f61a693`|
|`damage-ownership-y07-final-20261024-bb.log`|`d5197e79780bf2a9714b8de3af85247098de2d06d2f16214a9b72c7eafa731a1`|
|`damage-ownership-orange-final-20261024-bb.log`|`0676edae9e169f0ce70c6b2c852463aafbe0edbe9448382336c19b7d1538f1a6`|

The reader rechecks complete archive payloads, the sole backend delta, source/
fixture/device equality, actual GPU scope, raw KMS intervals and stopped pixels;
its rerun is byte-identical, not independent physical evidence. Sealed AMRs/
sidecars remain in `chromium-artifact-archives/gl-damage-baseline-20261024-ba`,
`damage-ownership-performance-20261024-bb` and `damage-ownership-orange-20261024-bb`.
Candidate GPU/CPU AMR SHA256 respectively:
`a57eaed049e1e3877240ba3fff901d8c4aacea4c233efad8f7992c230fee1cc5`,
`3464e44bf920af454c026ecc1b737fdf0aeec998965d4a2b93cf5f5495d2336e`.

An earlier incremental-GL prototype is **withdrawn before device installation**:
the shell also forces full surface damage, so changing only the backend cannot
prove savings. Its source/tests/AMR/build proof remain private diagnostic
evidence, not accepted/default code. All prototype code is removed from the
active tree. Its292044908-byte canonical expansion is retired only after seal,
portable-manifest/source-binding and every payload match its retained AMR;
retirement SHA256 `17f623af62539924c01d1073fc41d7ec0dcb6c7ded75fde195deb79392e24441`.

Four sealed-identical expanded package/native stages and four byte-identical
temporary AMRs are also pruned. About3.21GB logical generated copies across
tmpfs/SSD are removed, not3.21GB of SSD savings. Sources, SDK, sealed artifacts,
rollback, failures, WPE8449 and user data stay. Root has about21GiB free.
Both original boots/MiniApps (Y07273/birth89; Orange2000/birth1295), taint0
and crash counters remain. No owned browser/Weston/supervisor/fixture, app8450,
plane or forwarding remains; Y07 Mali is suspended, PDM closed/MIC OFF on both.
Orange's foreign PenChat3897 remains alive and MiniApp stays DRM master.

Heavy-page physical pacing, ordinary/sustained resources, broader media/faults,
SDK-limited IME and whole-package public release/security are separate open gates.
