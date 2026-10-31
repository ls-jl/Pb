# Native GPU Damage Handoff

## Scope And Decision, 2026-10-24

This batch follows `e70a24f`: the actual Mali window-age prerequisite is not
treated as browser acceptance. The candidate changes only the Weston shell and
GPU output backend; engine53, JSAPI, drivers, input, media and user data stay
unchanged. WPE8449 remains the default/rollback application. Public distribution,
ordinary performance, physical tearing, media and full adaptation gates remain
separate.

The first, uncapped candidate is **not promoted**. It passes four-direction GPU
markers/WebGL/retained-image checks and a separate full native UI case, but its
landscape page P95 fails the5% relative gate. Its sealed AMR, source snapshot,
failed result and exact replay are retained, not replaced by the next run.

## Bounded Implementation

- `pen-shell.c` preserves client damage when mapped surface size, desktop
  geometry and view position are unchanged. First mapping, remapping, movement
  and geometry/size changes still force full surface damage. Core continues to
  schedule every commit and propagate child ordering/damage.
- `pen-backend.c` passes a private clipped region to the pinned GL renderer only
  for at most16 rectangles covering at most half the output. Large scrolling
  updates, fragmentation, empty/failed region construction, first renderer use
  and asynchronous RGA fallback use the qualified full-output path.
- Weston retains responsibility for EGL age/history repair. Unknown age, resize
  and stale target history still force full repair there. CPU rendering remains
  full-frame; no partial DRM copy, new thread, timer/clock change, lowered
  refresh, early buffer release or runtime CPU fallback is introduced.
- Two bounded counters report **prepared requested** full/partial regions at
  startup and every120 preparations. They do not measure actual driver repair
  area or presented frames. Logs explicitly identify subsequent EGL repair.

Actual-source tests execute the entire shell and extracted production GL/repaint
bodies with controlled driver boundaries and real pixman. They cover stable
geometry, remap/resize/movement, first paint, caller-region preservation,
clipping, area/fragment fallback, region failure and import/fence/watch failures.
Pinned Weston's actual age/history helpers are also executed with mocked EGL.
ASan/UBSan covers these modules, not the whole browser or proprietary driver.
The original bodies fail the new behavioral contract; this demonstrates a policy
difference, not that full repaint was itself pixel-incorrect.

## Source And Artifact Binding

| Item | Bound Input |
| --- | --- |
| Engine raw SHA256 | `d0872365bfb8d0272693f688bba5ff64d1a7ef5829dd81871a907322533e77a5` |
| Bounded platform directory | `/srv/wpe-build/chromium-pen/build/platform-gl-region-bounded-20261024-be` |
| Bounded backend SHA256 | `ebe39b65e48b49f7cc7cd1adf33e99ec998f3c6d4c2bca44b068537f1896f274` |
| Shell SHA256 | `072756752aa9018f98837a4fa9f33d1ec1c366abe795c24bb432241c7f923a28` |
| Bounded runtime | `pen-m150-d0872365bfb8-85930a1f2d97d011` |
| Bounded GPU AMR SHA256 | `3e01685a3beb23eaa668eaa76fe4c68a82ea90fc961af7f6ffd5d11f75293b35` |
| Bounded CPU-mode AMR SHA256 | `3f4b92f3a9bed9ca6b5a2ce1777387eb4cd18c8837d171691420655230ce5774` |

AMRs and receipts remain under
`/home/ls-jl/dictpen/chromium-artifact-archives/gl-region-bounded-{performance,orange}-20261024-be/`.
The CPU-mode diagnostic still contains the licensed GPU-capable runtime; it is
not a CPU-clean/public release. Static checks validate84 AArch64 ELFs, ABI,
dependency closure, one engine, source/overlay and notice bindings. Comparing
every sealed payload finds only `modules/pen-backend.so` and
`modules/pen-shell.so` changed versus the full-repaint control.

## Measured GPU Comparison

Private raw cases are in `/srv/wpe-build/chromium-pen/diagnostics/`:

| Case | Scope |
| --- | --- |
| `gl-region-baseline-y07-20261024-bd2` | Initial full control; system-Python attempt failed on missing Pillow before device launch, then the pinned venv was used. |
| `gl-region-candidate-y07-20261024-bd3` | Uncapped candidate; landscape P95 failed despite near-equal FPS. |
| `gl-region-gpu-ui-y07-20261024-bd4` | Uncapped native UI, eight Tabs, menus/themes/languages, four directions and owned Home cleanup pass; not bounded-artifact UI acceptance. |
| `gl-region-bounded-candidate-y07-20261024-be1` | Bounded candidate first, four-direction GPU and three20s warm heavy rounds/layout pass. |
| `gl-region-bounded-baseline-y07-20261024-be2` | Full control second, same workload and warm rounds; both original host identities retained. |

The independent bounded comparison reverses execution order. Native monotonic
samples verify the declared order; identical fixtures, settings and engine are
required. Every observation is rechecked from raw counters and retained pixels.
The initial failure is not pooled away. Median results:

| Metric | Portrait Control / Candidate | Landscape Control / Candidate |
| --- | ---: | ---: |
| Page updates/s |28.533 /28.783|29.277 /29.283|
| Page P95 ms |50.8 /50.7|50.2 /50.4|
| KMS completions/s |28.734 /28.982|29.452 /29.427|
| KMS P95 ms |67.555 /67.542|67.526 /67.475|

This pair passes the explicit relative5% gates, but does **not** show a material
heavy-page speedup. Full controls themselves show variable quantized P95; the
result cannot attribute all between-run tail changes to the new cap. KMS P95
still misses the broader50ms target. These are ordered programmatic windows,
not ordinary physical input, input-to-photon, optical tearing, active CPU or
peak-memory acceptance. Only edge resource samples are collected.

The comparator is retained as
`diagnostics/analyze_gl_region_20261024_bd.py`; the initial exact analyzer is
archived in `diagnostics/gl-region-uncapped-sources-20261024-bd/analyzer.py`.
The corrected order-bound report is
`diagnostics/gl-region-bounded-analysis-20261024-be-v2.json`. The earlier bounded
report's inherited A/B label is superseded; metrics are unchanged, not retested
to select a better result.

## Remaining Validation And Cleanup

`gl-region-bounded-orange-ui-20261024-be3` passes actual CPU four-direction
markers/touch, portrait eight Tabs, menu exclusion/paging, internal headers,
themes/languages and orderly Home. Its receipt SHA256 is
`9ca1000cb19e08a652aa988a1b8f9bb469f477e5beb33a7966a227e1547d419f`.
This does not certify Orange GPU, textarea/composition, media or performance.
Its original MiniApp/PenChat, boot, taint and crash state are preserved.
`gl-region-bounded-gpu-ui-y07-20261024-be4` separately passes the same actual UI
workload on Mali, all four directions and orderly Home. Its receipt SHA256 is
`5a04bd4c66333518a9e806bcbb25452c3f5a9c976733c8a6c888b54d26f53f18`.
A sealed-archive and retained-pixel replay rechecks60 internal headers and48
native reversal beginnings across the two cases; its SHA256 is
`85474752280b92648efbd69bb60dcb4b3245831415e5f08e2fdf786d5417012a`
at `diagnostics/gl-region-ui-replay-20261024-be.json`. Replay adds no new physical
or temporal evidence, and does not certify untested settings/data/media/IME.
Absence of Orange's GPU node remains an explicit hardware limit; no KO, kernel,
boot, DT or system service is modified.

Both full `npm test` runs pass; the bounded log SHA256 is
`8726549ca9d737434a8e56003b16e77da6fdcdbe3d1d3e20508026f9c282db44`.
Focused final failure/legacy-body replay also passes. `npm run check` exits0 with
the existing optional cnpm/Node warnings. No new Chromium engine build is needed.
The final full-suite rerun additionally passes after the last test-harness
changes: `logs/gl-region-final-tests-20261024-be.log`, SHA256
`dade322760492dcbc6a97e94496a39b3bbe19b3afc85033b7d3639ceee20efbc`.

Expanded staging is removed only after exact sealed-AMR verification. The
unpromoted uncapped runtime expansion was likewise retired after all697 files,
portable manifest, seal and archive bindings matched; its source, sealed AMR
and test evidence remain. This is generated-copy cleanup, not deletion of SDK,
user data, current runtime or rollback. Four sealed-package cleanups remove
about2.41GB of expanded runtime/native staging, plus four archive-identical
tmpfs AMR copies; do not label this all as SSD space reclaimed.

Final fresh snapshots retain Y07 boot/273-birth89 and Orange boot/2000-birth1295,
plus foreign PenChat3897. Both taints remain0; crashes remain absent/1. No owned
browser, supervisor, Weston, forward or non-primary plane remains. Y07 GPU is
suspended and inspected capture PCMs are closed. Snapshot SHA256 values are
`f37060718a7be02fefece6369d5faea2a610e9f3e931371270ea459a98509bf2`
and `c40124dc4268b48204c6c0711911f46d928f9218d3053fe9dc06d80f294a1b37`
(`diagnostics/gl-region-final-{y07,orange}-20261024-be.log`). Root free space is
22,292,234,240bytes, above20GiB; tmpfs free is3,145,551,872bytes. No paid cloud
game or Douyin test is used. The complete adaptation goal remains active.
