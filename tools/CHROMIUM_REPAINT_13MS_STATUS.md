# GPU Preparation-Window Follow-up

## Hypothesis And Boundaries

2026-10-21, baseline `5d2edad`. The same-Profile warm shader experiment removes
the observed first-use link stall but retains input-to-KMS P95 above100ms.
Its per-frame atomic-begin minus repaint-start deadline has joint P95 12.345ms.
`target_ns` is a repaint-start deadline, **not** measured vblank. The nominal
slot calculation is an association, not proof that changing the window helps.

Add13ms to the existing explicit7/11ms diagnostic admission path. Ordinary
builds remain upstream7ms; CPU keeps its upstream value. The previously rejected
11ms frame-tail results remain authoritative. No refresh, fence, queue, atomic,
raster, worker, shader policy, driver, engine or media change is included.

The experiment requires an actual compiler define matching its manifest, GPU
diagnostics and a15..3600-second lease. Unbounded/CPU/forged/split/repeated defines
are refused; public delivery remains blocked even with forged acceptance flags.
Shader warm-restart and repaint-window experiments cannot be combined.

## Source And Build Checks

Real production-header tests run ordinary/7/11/13 variants under ASan/UBSan,
including CPU preservation, lease bounds and malformed authorization. Policy,
packager and actor tests bind the exact metadata and archive hash; public policy
tests reject both the explicit declaration and hidden compiler define.
Full `npm test` passes, including existing real native ASan/UBSan and runtime/
patch checks. `npm run check` exits0 with the existing cnpm advisory. Logs are
`logs/repaint13-host-tests-20261021-a.log` and `logs/repaint13-check-20261021-a.log`
under the private build root; these are host checks, not hardware acceptance.

Isolated ordinary recompilation produces the unchanged backend SHA256
`addda89fabdce03ca218005698998153c13a6d65a88537973712323e52a16f80`.
The two test runtimes retain engine `a50f90d9b4c1...`; their only different
payload is `modules/pen-backend.so`. Assembly replays source/overlay checks and
packaging verifies ABI, dependencies, manifest and archive contents. No Ninja
or engine rebuild is required for this platform-only experiment.

## Predeclared Hardware Gate

Only Y07 serial `7G12000010905426` is online. Orange receives no module or
browser operation; its separate matched-KO requirement is unchanged.
Fresh8450 installs use the same native568x1130 ten-second physical twelve-swipe
fixture, trace flags and four-direction functional checks. Sequence is
7a/13a/13b/7b/7c/13c, with at least ten cleaned, GPU-suspended seconds between
runs. WPE8449, user data and stock modules are preserved.

Each pair must retain at least95% FPS, with input and frame-interval P95 ratios
no worse than1.05. Candidate input P95 must also be at most100ms and interval
P95 at most50ms. Pixel, scoped Mali, lifecycle and cleanup checks are mandatory.
First-pair review stops further repetitions if a required gate already fails;
failed evidence is retained. Three passing pairs are required, not one.

The preregistration and sealed-input binding are in the private diagnostics
directory `/srv/wpe-build/chromium-pen/diagnostics/`:

- `repaint13-y07-sequence-20261021-a.json`, SHA256
  `b64eb0a3deb6de609401fd442e35f3ea289c0cd71b08bc0bb3d56bf3e90b39f5`.
- `repaint13-runtime-pair-20261021-a.json`, with both archive/manifest hashes,
  source, engine and payload comparison, created before device measurement.

No performance promotion follows from test admission or a successful build.
Instrumented local portrait timing does not prove physical scanline integrity,
active peak memory, games, another SKU or complete Chromium adaptation.

## First-Pair Result: Do Not Promote

Both fresh installs pass four functional directions, actual scoped Mali/WebGL,
15 stopped-image oracle points with error0, no repeated client frame or observed
unpresented commit serial, and orderly Home cleanup. All24 first-scroll events
join by exact IDs; regular/inertial coverage remains96/132 and302/330 for7ms,
94/132 and337/357 for13ms. Unassigned events are not fabricated as presented.

| Timed native portrait window | 7ms | 13ms |
| --- | ---: | ---: |
|Completed fresh frames|349|419|
|Native FPS|35.223|43.455|
|Frame interval P95|33.925ms|33.868ms|
|First-scroll input-to-KMS P95|125.069ms|125.418ms|
|Regular-scroll input-to-KMS P95|126.730ms|140.333ms|
|Inertial-scroll input-to-KMS P95|135.671ms|102.430ms|

Throughput improves23.4% in this **single instrumented pair**, but regular-input
P95 regresses10.7%, exceeding the1.05 relative limit; all three candidate input
cohorts exceed100ms. At the preregistered first-pair review, stop the remaining
four windows. Three passing pairs were required and are **not** claimed.
Do not change ordinary defaults or accept broader performance based on FPS.

Per-frame nominal readiness supports a narrower mechanism: ready after the
estimated slot falls172/349 ->45/419, atomic-duration median10.261 ->5.294ms,
while preparation P95 remains10.300/11.062ms. The actual clock/latch/other waits
are not isolated by that association. The7ms exact pipeline report still has
receive-to-draw P95 32.127ms and record-to-KMS49.456ms; these independent
quantiles must not be added. Further work should separate the producer/Viz
queue and input age, not keep widening the backend window or release early.

### Rejected Optional CPU Timing

The13ms full pipeline reader fails its existing `Invalid worker CPU timing`
guard. Raw slice32680 on GPU worker3031 has wall60,000ns but thread CPU101,000ns,
inside the timed window. The exact failed command, stderr, query, processor,
trace and reader hashes are retained. Clock sampling/quantization is a
hypothesis, **not** an established explanation.

No CPU value is clamped, no row is silently omitted and no analyzer guard is
relaxed. The13ms full pipeline report remains unavailable and its acceptance
gate is false. The independent input/native readers use monotonic timestamps,
verify clock identity and exact joins, and pass; their measurements above do
not depend on that optional thread CPU duration. They cannot substitute for
the missing full pipeline report. Either way the input regression already
rejects this candidate. No further device repetition is justified this batch.

## Cleanup And Evidence

An independent read-only audit finds MiniApp273/birth89 still the DRM master;
plane75 FB0/no CRTC; no browser, Weston, supervisor, pen-vis-copy, fixture,
probe/injector or test-package command-line processes;8450/data and forwarding
absent. GPU is suspended/utilisation0, microphone OFF/PCM closed, taint0 and no
browser-loaded module. Original fixture PID/birth identities are gone. Orange
is offline; no system module, WPE8449 or user data is changed.

Both expanded MiniApp stages are removed only after matching their sealed AMR
members, saving1,203,929,074 logical bytes; this is not a physical-space claim.
Canonical runtimes, AMRs, source, SDK, rollback and raw evidence remain. Root
free space remains about26GiB. No live build or test is left running.

Private evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Artifact | SHA256 |
| --- | --- |
|`repaint13-runtime-pair-20261021-a.json`|`c16cc64cf77e317cd43114c3856532f75e70c72bc44b9e698ee82853a019682f`|
|`repaint13-y07-first-pair-20261021-a.json`|`098f7bd2305aea202ec1019e634260ae20bbf2ce7c9ff3d28001de41ab0d9a96`|
|`repaint13-y07-stage-comparison-20261021-a.json`|`284fc45e4994399272d899526e97e92e761db623a16bf0bb1ea392bb5913e84f`|
|`repaint13-pipeline-rejection-20261021-a.json`|`7af0c602fc177fc491b3f71c35e22ec8b323ebdd5cd32e1d41028de22b44fb0f`|
|`repaint13-final-audit-20261021-a.json`|`5c7be62a5fa34b40c0e28b2de0d87afaed17b52407426ef28ffe464c6d06aa83`|

The host test log SHA256 is
`b37eb498e9410423f9fddf6b978f4f8f49a83df6ae09bd2b1bcd3eb7f010a6dd`.
Default-direct/untraced real-site/game/media, sustained memory, second SKU,
physical tearing, matching Orange KO/PM and public/security/full adaptation
acceptance remain open. The earlier11ms tail failures are not superseded.
