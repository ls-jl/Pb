# Dense Native Chromium Performance Checks

## Workload And Measurement

The optional `miniapp_rotation_trial.py --performance-actions` path uses the
actual independent app8450, native supervisor, Views and cooperative Weston
while MiniApp continues running. It refuses existing app data and WPE import.
No production engine setting, driver, memory budget or media protocol changes.

`compare-scroll.html` retains its original light 30Hz workload by default.
Explicit `heavy=1&native=1&manual=1` adds 480 cards, 96 distinct generated PNGs,
480 decoded images, shadows, text and transforms. All images finish decoding
before the collector starts. Bounded durations are 20 or 60 seconds, preceded
by the same three-second warmup. This is a deterministic dense DOM/CSS workload,
not a React/GitHub implementation or real user-input latency measurement.

The rotation fixture embeds that single canonical workload in a full-size,
same-origin iframe. Timed runs use the actual WebContents viewport: 960x222 in
native mode and 266x880 in portrait on the first SKU. The tiny GPU preflight
animation stops before measurement; actual Mali/WebGL and scoped process maps
are still checked outside the active window.

The collector reuses native KMS STATS and owned-process PSS/SwapPss/ticks.
It rejects process restarts, incomplete measurements, missing interval coverage,
MemAvailable below 80MiB or active browser-group PSS+SwapPss above 640MiB. It does not
lower a browser memory limit or treat a protective stop as a successful sample.
Native STATS does not map or retain a framebuffer during the timed workload.

After each run stops, the retained scanout is compared against deterministic
visible image-cell colors, transformed through the real toolbar/rotation
geometry. A missing oracle or channel error above eight fails the run. This
checks final image tiles, not every text pixel, intermediate frame or physical
panel scanout; a passing snapshot cannot prove all tearing is eliminated.

## Matched Comparison

Private evidence is stored beneath `/srv/wpe-build/chromium-pen/logs`:

- `dense-performance-packages-20261016.json` binds four sealed AMRs and runtime
  inventories. Within each CPU/GPU pair only `pen_browser` differs; frontend,
  JSAPI, native owner, Weston backend, libraries and benchmark inputs match.
- `dense-performance-matrix-final-20261016.json` fixes the order to CPU baseline,
  CPU current, GPU current, GPU baseline. Each has three warm 20-second windows
  per native/portrait layout, not three cold launches.
- `dense-performance-comparison-20261016.json` derives medians and individual
  tails from complete raw receipts, including same-time PSS+SwapPss, sampled
  peaks and final pixel errors. Missing/failed trials are never substituted.

Baseline stripped engine SHA256 is
`09abdb8517887aabaf6c24635b8913b88be321c7b529adb0a025e2eebc47231d`;
current is `6c0b40bae827880d4530958850f5c221ea3f17d4a9d2955c11d1fa6623768786`.
Sealed CPU baseline/current and GPU baseline/current AMR SHA256 values:

```text
48b98bfada0ccca700c718018dc9a6dc0c83de6d85d546f37d2859b6bd4ff28a
24d530a854ae3c63307ac71ad426281e09ee1310058f65a6226461d32aa9679a
20ec5511aa01a0fff9da3e75bc364d22f9e3e89dddae33cff130c8b044cae5da
969a194e3800d33fb17f04821c9761b279ddf3172e4a49f519a12e3d0b18dca0
```

Both use the same synchronous cooperative backend. The rejected asynchronous
KMS prototype remains disabled; see `CHROMIUM_NATIVE_PERFORMANCE_STATUS.md`.

The original GPU-current trial fails before the first portrait work window:
native and portrait round zero try to create the same exclusive mapping-log
filename. The collector correctly refuses to overwrite evidence. The failed
receipt remains failed and confirms normal resource cleanup. Direction-specific
observation directories fix this host-only collision; a real filesystem test
checks four separate directions, duplicate rejection and preserved file contents.
Both GPU cases are rerun in new `-b` directories. Complete CPU trials remain;
the fixture, renderer preflight, active sampling and workload are unchanged.

## First-SKU Results

All four cases complete, with three valid windows per layout: 24 in total.
The original failed GPU partial run is excluded, not relabeled as a success.
Medians across each three-run group are shown below; peaks are the largest
sampled value, not continuous allocation peaks.

| Engine | Layout | Page Updates/s | KMS Commits/s | KMS P95 ms | Median PSS MiB | Peak PSS MiB |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| CPU baseline | native | 29.55 | 29.66 | 51.20 | 257.01 | 288.57 |
| CPU current | native | 29.79 | 29.82 | 51.18 | 256.11 | 288.91 |
| CPU baseline | portrait | 29.93 | 29.91 | 51.14 | 253.55 | 301.50 |
| CPU current | portrait | 29.72 | 29.70 | 51.14 | 253.39 | 301.11 |
| Mali baseline | native | 28.55 | 28.75 | 68.07 | 307.33 | 328.29 |
| Mali current | native | 28.68 | 28.77 | 68.08 | 307.25 | 328.52 |
| Mali baseline | portrait | 29.84 | 29.77 | 51.14 | 309.43 | 338.09 |
| Mali current | portrait | 29.73 | 29.60 | 51.15 | 313.98 | 345.42 |

Observed relative five-percent gates pass in all four pairs. The largest sampled
peak-PSS change is +2.17% in portrait Mali; stable PSS changes by +1.47% there.
SwapPss is zero in every valid case, so same-time PSS+SwapPss equals PSS, not a
swap-induced apparent saving. Minimum sampled system MemAvailable is 274.21MiB.
CPU-group load is approximately 154-173% of one core; Mali is 164-194%. MiniApp
is checked separately and is not included in those process-group totals.

All 111 stopped-frame image-cell checks match exactly (maximum channel error
zero). Every mode also passes the original rotation/circle/trusted-touch checks;
GPU mapping and WebGL preflight checks pass in each GPU window.

This is regression evidence for the prior UI/lifecycle changes, **not a GPU
speedup or frame-pacing fix**. All individual native-Mali P95 values remain
68.061-68.093ms; the other groups remain 51.123-51.230ms. More than 50ms intervals
occur in roughly 36-41% of native runs and 20-27% of portrait runs. No group meets
the separate strict 50ms observation. The next investigation must correlate the
dense workload's Blink/Viz production, compositor receipt, fence and KMS timing,
rather than repeat the rejected asynchronous-commit experiment or lower refresh.

## Dense Native Timing Follow-Up

The rotation collector now accepts explicit `--performance-trace` only with
20-second, edges-only sampling. It uses the existing bounded native timing
ring; it does not change capture ownership, scheduling or production logging.
Invalid tracing combinations fail before device access. Native traces at
60 seconds are refused rather than knowingly overflowing the 1024-record ring.

`dense-frame-trace-20261016.json` links three CPU and three Mali native-layout
runs of the same current AMRs and dense workload.
`dense-frame-trace-analysis-20261016.json` recomputes measured-window coverage,
not only saved summaries. The CPU windows cover 1689 completed frames, Mali
1655, with zero overwritten/clock-error/repeated/coalesced selected frames.

| P95 Stage, Across Three Runs | CPU ms | Mali ms |
| --- | ---: | ---: |
| KMS interval | 51.182-51.210 | 68.032-68.080 |
| Selected root commit gap | 48.371-49.217 | 55.042-56.571 |
| Root receipt to repaint | 12.254-12.301 | 12.297-12.403 |
| Root receipt to KMS completion | 29.639-29.980 | 29.530-29.843 |
| Weston renderer call | 3.986-4.038 | 3.268-3.484 |
| Fence callback delay | 0 | 0.125-0.128 |
| Blocking presentation call | 16.066-16.286 | 15.699-16.322 |

Only 24-29% of Mali intervals over 50ms have a selected root-commit gap over
50ms; pipeline-lag growth also matters. For each fresh selected frame the
analyzer checks `presentation interval = selected client gap + pipeline lag
change`. It must not attribute every long interval to upstream JavaScript, GPU
execution or a fence. Root timestamps are compositor receipt, not Blink/Viz
submission, and may reflect Wayland callback backpressure. Separate event
collection is required to distinguish these causes. Edges-only sampling has
no active PSS/CPU claim; untraced matched results remain the performance gate.

The optional `--performance-chromium-trace` adds an explicit Chromium pipeline
trace around the native ring. Its device buffer is capped at 8MiB rather than
the protocol's 200MB default; host export is capped at 32MiB. It enables only
viz/graphics-pipeline categories, no JS sampling, system tracing,
memory dumps or response bodies. Export occurs after native timing stops and
is private/exclusive, with lost-event rejection and stream cleanup on failure.
These diagnostic samples are not substituted for untraced performance data.
Export uses Perfetto protobuf, not device-side JSON conversion. The first JSON
attempt times out after the workload finishes; a protobuf attempt exports but
correctly reports lost events with the verbose cc/benchmark categories. Both
failed receipts retain `restored=true` and no owned modules; neither is accepted.
The category set is narrowed at the same 8MiB cap, retaining the pinned engine's
cc Generate/Submit steps through their shared graphics-pipeline category.

### Correlated Chromium Sample

`chromium-pipeline-gpu-private-20261016-c/receipt.json` passes the native trial,
including cleanup, GPU scope and stopped image pixels. The private protobuf is
3281647 bytes, SHA256
`0ac6faf7ca90fb879e1fedbdeabb961297e3211ee8141add8d79f870c8c47a7b`.
It contains 12259 Graphics.Pipeline events. Host TraceProcessor reports no
positive error/drop stats. All 213 MONOTONIC clock mappings have zero offset
to trace time; unrelated raw/producer clocks are not directly subtracted.

`chromium-pipeline-analysis-20261016.py` and its JSON in the private logs retain
the queries and computed evidence. Surface/display flow IDs link Chromium stages.
All 525 measured native frames associate uniquely with ordered Wayland playback
and receipt, before submission ACK. Backend ID minus native client serial stays
451 throughout; no drifting or duplicate association is accepted. This is not
a new shared wire token or proof that submission ACK is physical presentation.

| Correlated Stage | P50 ms | P95 ms |
| --- | ---: | ---: |
| Renderer compositor Generate to Submit | 1.702 | 7.539 |
| Submit to Viz Receive | 1.057 | 3.316 |
| Viz Receive to Draw | 0.538 | 0.907 |
| Draw to Wayland RecordFrame | 6.684 | 17.152 |
| RecordFrame to PlayBackFrame | 0.035 | 6.644 |
| PlayBackFrame to compositor receipt | 0.418 | 12.286 |
| Generate to native KMS completion | 35.429 | 51.511 |

Quantiles are not additive. Individual DrawAndSwap and GPU SwapBuffers CPU calls
have P95 2.352ms and 2.992ms; neither measures total shader execution. Generate
begins on the renderer compositor, not before main-thread JS/layout, and the
51.511ms stage-latency P95 is not the 68.061ms inter-presentation P95. This single
instrumented run localizes queues/dispatch delays; it does not prove a scheduling
fix, replace the untraced comparison, or establish physical input latency.

The retained split/GPU-queue analysis snapshots use the same trace, not more
device runs. Swap request to the GPU SwapBuffers CPU-call start has P95
11.509ms; call start to its PostSubmit marker has P95 1.717ms. All 525 PostSubmit
markers lie in the matched GPU-call slice. This identifies a queue/dependency
boundary worth investigating before changing shader/raster policy; it does not
distinguish CPU scheduling, resource-token waits or prior GPU work by itself.
The next code investigation is the Viz GPU task submission/dependency path and
Wayland/compositor dispatch coupling, not guessed fence delays, smaller heaps,
lower refresh or automatic runtime CPU switching.

The host-only processor is upstream Perfetto v55.3 from the pinned Chromium
tree's manifest, SHA256
`9370711cc6134daad77db63daf4953c75a49eab4b4a8956068f5a7ce72108adc`.
Its 13MB binary lives in the SDK, not the AMR. No on-device TraceProcessor,
additional renderer policy or production trace allocation is introduced.

## Finish-Callback Candidate Rejected

A separate experiment replaces only the post-commit 1ms finish timer with a
deferred Wayland idle callback. Blocking KMS, fence handling, frame ownership,
initial repaint and the software presentation clock are unchanged. This is not
the earlier invalid-clock idle-repaint or asynchronous-KMS experiment.

The real callback harness passes ASan/UBSan: deferred completion, one source,
duplicate rejection, allocation failure, cleared handle before the callback and
disable-failure cancellation. Candidate ARM64 backend SHA256 is
`152a8ca779b6449e5b7f0e5a74a39455f1ae983668bf10d219f88852a2b477c3`.
Sealed runtime inventories differ from baseline only in that module; frontend,
JSAPI, engine, libraries, MPP markers and Mali match. The candidate AMR SHA256 is
`5b94604afdc3c62109fe30d81e499ff249f781446c66c65a2f99b56a33447ecc`.

`finish-idle-dense-gpu-20261016-a/receipt.json` passes the four-direction local
geometry/input/GPU checks and three native dense windows with final image colors
matching. `finish-idle-analysis-20261016.json` compares the same edges-only native
trace protocol, not active memory/CPU. Medians across three runs:

| Measurement | Baseline | Candidate |
| --- | ---: | ---: |
| Page updates/s | 29.126 | 29.300 |
| KMS completions/s | 29.200 | 29.243 |
| KMS interval P95 ms | 68.064 | 68.018 |
| Individual KMS P95 ms | 68.064 / 68.032 / 68.080 | 51.217 / 68.018 / 68.047 |
| Client receipt to KMS P95 ms | 29.726 | 29.987 |
| Post-commit finish P95 ms | 4.444 | 0.091 |

The callback becomes faster, but end-to-end latency does not improve. One
favorable P95 is not accepted while the other two retain the tail. The candidate
is rejected; no further CPU/light performance matrix or promotion is claimed.
Its private patch is `finish-idle-candidate-20261016.patch`. Both production C
and its callback test are restored byte-for-byte, and the rebuilt canonical
backend again hashes to
`507febe2ff3e0d98346d42fcce597062ac28124235a724bf87a3eb39d0b88753`.
No idle-completion toggle or dead callback implementation remains in production.

The test exposed a separate build-path mismatch: the platform builder already
honors `CHROMIUM_PLATFORM_OUTPUT`, but assembly validated/copied the fixed default
directory. Assembly now uses the same override, with missing/empty values using
the shared default. It still checks every declared input and ELF hash; it cannot
silently substitute the default stage. Actual isolated assembly/package inventory
checks and the production selection-expression unit cover this change.

GPU sequencing is already high-priority in the pinned `SchedulerSequence`.
The pinned Linux DrDc feature is explicitly unsupported; neither blind priority
boosting nor enabling it is a proposed fix. Next work must distinguish resource
dependency-ready time from GPU-task start using the existing upstream draw
timings, and inspect Wayland dispatch coupling rather than retry these rejected
clock/timer/async candidates without new evidence.

`finish-idle-recovery-20261016.json` verifies children, owned modules, plane75,
IPC, forwarding and test app released before normal reboot, then stock MiniApp
and taint zero. Four generated trees (591347526 logical bytes) were SHA256-matched
to the retained AMR and removed; `finish-idle-stage-prune-20261016.json` records
zero mismatches. All sources, SDK, evidence, rollback packages and WPE data remain.
The candidate and restored full `npm test` runs pass. Restored callback ASan/UBSan
and the 17-case runtime suite also pass. `npm run check` keeps the existing
optional-cnpm recommendation. No candidate browser is left installed/running,
and this negative experiment is not counted as a performance repair.

## Upstream GPU Batch Timings

Patch `0250-pen-viz-gpu-task-timing.patch` exports the existing upstream
`viz_scheduled_draw/gpu_task_ready/gpu_started_draw/swap_start` values in the
explicit viz trace. It does not create new clocks, change synchronization,
scheduler priorities or release buffers. The category-disabled production path
allocates no trace buffer and performs no additional file logging. These batch
timestamps precede the later SwapBuffers CPU-call marker; that earlier 11.509ms
interval must not be described as pure scheduling wait.

The 26-patch replay, 11023-target production gate, jobs6/link1 ARM64 build and
runtime ABI/dependency checks pass. Engine SHA256 values:

```text
unstripped 21396b7a8aa6bf9f96e069e9f9fa449a02854cf8873d369d173f980a3c2fc5e6
stripped   161e539b58a35fc6018b9c030e0eefac3110d05f49cdca72a0efc0fd11a9c27e
patch      c4020afa5979fd01544b258c136b8d010c9d541fa0f7d0284f1ebcdab7633e7e
```

`gpu-task-timing-gpu-20261016-a/receipt.json` passes four-direction integration
and the explicit bounded trace. Its 3447278-byte protobuf has no reported loss
or TraceProcessor error/drop counters. The retained analysis matches all 558
selected native frames to unique display IDs and valid chronological timestamps:

| Upstream Batch Interval | P50 ms | P95 ms |
| --- | ---: | ---: |
| Posted to dependency-ready | 0.013 | 9.454 |
| Ready to GPU callback start | 0.143 | 0.578 |
| Callback start to swap-start | 2.069 | 3.567 |
| Posted to swap-start | 3.161 | 12.309 |

Dependency-ready is an upstream scheduler boundary, not hardware completion or
proof that a particular image/CPU worker is solely responsible. The analyzer
rejects missing, duplicated, zero, non-integer or regressing selected timestamps.
It never fills missing fields from unrelated frames. KMS interval P95 remains
68.041ms in this diagnostic sample; this patch is not a pacing repair.

## Raster Worker Screening

The same instrumented engine, no active tracing, was tested with two versus
three software raster workers. Only the native supervisor ELF differs between
these runtimes. CPU/off/fallback stays at two in the candidate; the GPU branch
alone uses three. The existing scope collector records only the filtered actual
child switch, not raw command lines or a claimed runnable-worker count, without
extra proc reads. Missing/malformed/duplicate switches are unknown, not guessed.

`raster-workers{2,3}-gpu-20261016-a` each passes four-direction checks and three
20-second native dense windows. All stopped image samples match; SwapPss is zero.

| Median / Sampled Peak | Two | Three |
| --- | ---: | ---: |
| Page updates/s | 28.881 | 28.729 |
| KMS interval P95 ms | 68.058 | 68.089 |
| Stable same-time PSS+SwapPss MiB | 305.943 | 310.603 |
| Peak same-time PSS+SwapPss MiB | 326.456 | 328.738 |
| CPU, one-core percent | 191.08 | 195.27 |

There is no pacing benefit. The candidate is rejected, its patch retained
privately, and supervisor source is restored to SHA256
`7f98ffed902b136b74c0c2453e40f00d902558275b04fbf7a23262611bea8c6d`.
No raster-worker tuning option or changed default is introduced. The current
observed GPU profile still reports software tile rasterization alongside Mali
composition/WebGL. Supported GPU rasterization is a separate future experiment,
not something silently enabled or validated by the renderer label.

The new clean CPU package also passes four directions and three native dense
windows. Page rates are 29.676/29.625/29.476, KMS P95 51.170/51.179/51.256ms,
median PSS 256.557MiB, peak PSS+SwapPss 288.731MiB, SwapPss zero and pixel error
zero. This is an observed regression smoke, not a thermal-controlled performance
promotion or renewed media/game/second-SKU acceptance.

Retained integration AMR SHA256 values (GPU two-worker, rejected GPU three-worker,
clean CPU respectively):

```text
9a4ceaf79221e0e8d63c52829f56a0a2e2cebf6d16ce039cc651d27e1fe05716
96e5c03c7c1702d8e309b4c932abe46eafbd49684729d55ccceb2db2676990a2
6f38e85da91eb96cd722a0c490f379aba224d7069f03d15d41e5734dd0ac2f20
```

Recovery receipts confirm GPU resources are released before normal reboot.
The final post-CPU read-only audit confirms stock MiniApp, taint zero, no owned
children/modules, plane75 FB, IPC, forwarding or test app. Twelve AMR-hash/file
verified generated trees (1685260504 logical bytes) are removed with zero
mismatches; packages, raw evidence, sources, SDK and rollback artifacts remain.
Full npm checks, including the existing native ASan/UBSan tests, pass. This is
not engine-wide sanitizer coverage. The default worker argv is guarded for GPU,
CPU and startup fallback. WPE and user data are unchanged.

## Scope And Cleanup

Relative frame-rate, P95 and memory comparisons use the approved five-percent
regression limits. Absolute 50ms presentation tails are reported separately;
they must not be concealed by a favorable average or page RAF rate. Sequential
warm comparisons are not thermal-controlled confidence intervals. Cold loading,
startup peaks, physical input-to-pixel latency, sustained games and another SKU
remain separate acceptance requirements.

`dense-performance-stage-prune-20261016.json` records removal of 20 generated
asset/library trees, zero archive mismatches and 2690389768 logical bytes.
Every removed file was SHA256-matched to its retained AMR. Source, SDK, canonical
runtimes, rollback packages, raw receipts and unrelated project caches remain.
No Douyin, cloud-game time, WPE user data or system cache policy is involved.

`npm test` passes, including bounded light/dense fixture execution, portrait
dimensions, the real runner at mocked IO boundaries, exclusive direction-specific
observations, existing-data/import refusal and the repository's native sanitizer
checks. `npm run check` exits zero with its existing optional-cnpm recommendation;
it is not a warning-free check. The four packages use the previously verified
ARM64 engine/runtime manifests; this batch changes host collectors and fixtures,
not native binaries, and does not claim another native-engine rebuild.

`dense-performance-recovery-20261016.json` confirms no owned browser/Weston/
supervisor, Mali modules, plane75 framebuffer, forwards, IPC namespaces or test
app before normal reboot. Afterward stock MiniApp runs and kernel taint is zero.
Reboot is not used to hide a failed resource cleanup. WPE remains the default.
Only the first ARM64 SKU is measured; the full adaptation goal remains active.

Follow-up recovery receipts `dense-frame-trace-recovery-20261016.json` and
`chromium-pipeline-recovery-20261016.json` separately confirm cleanup before
normal reboot and stock MiniApp/taint zero afterward. The failed JSON/lossy
samples remain failed. Stream regression tests cover queued/late completion,
binary export, loss/size/format failure, read deadline, native-start/stop failure,
exclusive output, idempotent teardown and preservation of the primary error.
The final full `npm test` passes; `npm run check` retains only its existing
optional-cnpm recommendation. This follow-up reuses verified native AMRs rather
than claiming a new engine build or a production frame-pacing repair. No second
SKU, arbitrary textarea firmware or full browser-completion claim is made.

The subsequent GPU tile-raster candidate and its separate native/portrait,
actual-command and four-direction media evidence are recorded in
`CHROMIUM_GPU_RASTER_STATUS.md`. It retains two raster workers and the blocking
KMS backend. Improved native page pacing does not resolve the approximately
68ms KMS interval tail or establish physical input latency acceptance.
