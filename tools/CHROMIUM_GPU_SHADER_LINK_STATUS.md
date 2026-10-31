# GPU Shader Link Stall Attribution

2026-10-21. Follows the
[failed shader-cache performance screen](CHROMIUM_SHADER_CACHE_PERFORMANCE_STATUS.md).
This batch identifies one real long GPU task; it does not fix or accept general
pacing, input latency or physical tearing.

## Diagnostic Change And Failed First Attempt

`--performance-shader-trace` enables only the existing bounded Y07 GPU/task/
Wayland physical-scroll diagnostic: native layout, one10s round, edges-only
sampling and16MiB trace. CPU, other SKU, missing companions, extra rounds and
mixed Paint/main-frame/cache/stack/media/UI diagnostics fail before ADB.
The AMR must contain the source-bound Profile-cache embedder. Default trace
categories/caps remain unchanged; no production runtime polling is introduced.

The correct category is `disabled-by-default-skia.shaders`. Skia's raw macro
argument is `skia.shaders`, but `SkTraceEvent.h` prepends the disabled prefix.
AttemptA used the raw argument and its preflight `Tracing.getCategories` check
refused it before timed recording. Its receipt remains **failed/restored**;
it is not a browser/GPU crash or a zero-compilation sample. Four failed-version
probe sources and the original plan/analyzer are preserved privately.

The repair keeps category availability checks, rather than deleting the guard.
A host ASan/UBSan test compiles the actual upstream macro and SkEventTracer.cpp,
with a collector implementing Skia's public tracing interface. It checks the
category plus enabled/disabled begin/end behavior. A wrong-raw-category mutation
fails; the correct case passes. No duplicated macro/parser supplies the answer.
Pinned Skia `a0b0bb87dbe61ebd9e9f14ddf000fb46e117a7c1` matches Chromium's
gitlink/DEPS, is clean, and the three inspected source files match Git objects.
The actual Ninja Skia defines do not disable tracing.

Final66 focused tests and the full frozen `npm test` pass. `npm run check`
exits0 with existing cnpm/Node advisories. This is not a whole-browser sanitizer
build. Failed attemptA and both test runs are retained, not overwritten.

## Frozen Hardware Capture

Only Y07 `7G12000010905426`, same boot/MiniApp273/birth89, is operated. The same
sealed8450 package is reused for both attempts:

- AMR `bcef465a67cb62a7562a0e18e1924ee550192636be97a4ecb6e9677c006df784`.
- Engine `a50f90d9b4c1daa2d300625a79b4d07d8a3ad30d4718773d4bc3cb3d7b1df843`.
- Runtime `pen-m150-a50f90d9b4c1-b224d859`, ordinary7ms backend and worker-v1
  visibility experiment, not default-direct promotion.

No engine, driver, refresh, fence, release, queue, worker-count, memory policy
or media protocol change occurs. No WPE import, real video site, paid game,
camera/microphone stream or kernel module operation occurs.

AttemptB records8,283,661 bytes with the correct registered category and no
reported/processor-detected data loss. Existing production readers join all350
selected native frames using explicit display/backend/process identity. All12
first scrolls join; regular95/132 and inertial340/353 coverage is explicit.
Events with no display ID are not invented as presented. Scoped Mali, WebGL,
all four functional directions and15 visible stopped-image points pass with
error0. Neither stopped pixels nor this instrumented capture proves every
physical scanline or untraced performance.

## Actual Flush Attribution

There are402 complete GPU EndRaster flushes and zero boundary/incomplete
flushes in the selected interval. Wall P50/P95/P99 is1.280/5.288/8.890ms.
The slowest96.289ms flush is inside one97.059ms Scheduler RunNextTask on the
same GPU track. Exact Perfetto ancestry, not nearest-time overlap, identifies:

| Nested scope | Wall | GPU-thread CPU |
| --- | ---: | ---: |
|EndRaster flush|96.289ms|41.752ms|
|Program construction (`shader_compile`)|89.369ms|36.316ms|
|Driver compile, two calls combined|11.098ms|9.587ms|
|Driver link/status block|71.203ms|21.712ms|

The link scope includes `LinkProgram` **and** `GrGLCheckLinkStatus`; it is not
a measurement of the isolated GL call. Driver compile/link union occupies
82.301ms. Program construction includes code generation, cache/binary restore
and driver operations; only6.920ms of this flush is outside that outer scope.
Nested durations overlap and must not be summed as independent costs. Wall
minus GPU-thread CPU does not identify GPU waiting or include driver-worker CPU.

This capture has one Skia `cache_miss`, no `cache_hit`, four initialized
GpuPersistentCache load calls and one store. An initialized load is not a disk
hit. This is one **fresh** test Profile; it does not establish failed warm
binary reuse. The result localizes a cold/first-use hitch, not every long frame.

Input event-generation-to-KMS P95 is133.492/126.431/135.848ms for first/regular/
inertial cohorts. Frame-generation-to-KMS P95 is94.785ms; receive-to-draw P95
33.131ms and record-to-KMS P95 50.325ms remain separate queue/pacing evidence.
The100ms input target and earlier steady-state50ms frame-tail gate remain
unaccepted. This trace is not a timing A/B against earlier captures.

## Next Work And Cleanup

Follow-up: [same-Profile native warm restart](CHROMIUM_SHADER_WARM_RESTART_STATUS.md)
observes a cached program path with no timed driver compile/link, lower maximum
flush and preserved cache identity across new Browser/GPU processes. It also
retains unpassed input/queue latency; it is not complete performance acceptance.

The original next step was a same-Profile, same-geometry controlled Browser/GPU
restart; that pair is now recorded above without discarding this capture.
Next separately address persistent receive/draw/native preparation delays. Do not
assume all402 flushes cost96ms, bypass synchronization, increase queues or turn
off GPU to conceal a single driver-link stall. Earlier rejected repaint-window
and absolute-latency gates are not overridden.

Independent final audit confirms MiniApp273/birth89/master unchanged, no owned
browser/Weston/supervisor/copy process/forwarding or8450/data, plane75 FB0/no
CRTC, stock GPU suspended/utilisation0, MIC OFF/PCM closed, taint0 and no
browser-loaded modules. A supplemental full test-package command-line-prefix
sweep returns no matches, including interpreter/helper cases beyond named PID
checks. Orange remains offline/untouched. One AMR-byte-verified
expanded stage removes601,963,806 logical bytes; sealed package, source, SDK,
rollback and failed/passing evidence remain. Full adaptation/public/security,
matched Orange KO, second-SKU, default-direct and broader media gates stay open.

## Evidence

Under `/srv/wpe-build/chromium-pen/diagnostics/`; actual SQL attribution scripts
and source hashes are retained with the plans and raw trace.

| Artifact | SHA256 |
| --- | --- |
|`shader-task-capture-plan-20261021-b.json`|`2930005e43a3bb2523c10e72ab0f6a4eab3868f57e50e543edef9dfe188307fb`|
|`shader-task-real-macro-proof-20261021-a.json`|`c73d153b4bd567c86123b752fc5bf270f0dd1b16eb66ab2372bbf058957f4324`|
|`shader-task-y07-20261021-a/receipt.json` (failed)|`d19d4355cda21e2b04da08b3d1e03af3fe4482b16c54add4390bb7c7db85fa5c`|
|`shader-task-y07-20261021-b/receipt.json`|`fc082d3eae4f7815a97a92294ff025fb5acad72e587f7e3e789860e92568f001`|
|`shader-task-y07-20261021-b/shader-attribution-20261021.json`|`330dede4ac96ce5c5292e6c10be5f2497d843800eefcedbe29b0732d2e70bf2e`|
|`shader-task-y07-20261021-b/shader-parent-chain-20261021.json`|`3e3a9ae031e7dec248431829b3434e9ae9770c7521372d0be090634a22be8518`|
|`shader-task-final-audit-20261021-a.json`|`0824ec4bc28875689cf3ea01bbaebb69be01c3e8fb6ef3c363b26912a8eb41bb`|
|`shader-task-owned-process-sweep-20261021-a.json`|`a804fe01801b88fa22dafe9eb3ac61ebb6277362f12b28a0578490c69b5b489d`|
|`../logs/shader-task-host-tests-20261021-b.log`|`0eab67517f5306082cbc63ec60d5018582a5aea4ba8056fed39f11af02a9066c`|
