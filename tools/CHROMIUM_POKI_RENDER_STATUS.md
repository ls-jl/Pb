# Poki WebGL Rendering Investigation

## Current Result

2026-10-30: a driver-scoped ANGLE workaround is built and installed in the
separate Chromium test app, `8001779591038450`, on Y02 and Y07. Both render the
actual Talking Tom Gold Run 3D scene instead of black/light-blue flashing.
This does not replace WPE or establish broad WebGL conformance, long-soak,
Orange or public-release acceptance.

The original failure is reproduced at
`https://poki.com/zh/g/talking-tom-gold-run`. On Y02, native Mali GPU draws caused
`TRANSLATION_FAULT` / `JOB_READ_FAULT`, often at GPU VA `0x100`. The context did
not reliably report loss. Loading-image success was not game-rendering success.

## Causal Controls

The game uses WebGL2, indexed/instanced and ordinary draws, view/material UBOs
and floating-point bone/morph textures. Its antialiasing was already disabled.

| Native diagnostic on original g13 stack | Observed result |
| --- | --- |
| Finish after every WebGL draw | 27,995 draws, zero fault lines, correct scene |
| Finish only at WebGL flush/frame boundary | 234 draws, 24 fault lines |
| All-bits GPU barrier after WebGL draws, no per-draw diagnostic queries | 87,948 draws, zero fault lines, correct scene |
| Texture/framebuffer GPU barrier | 37,337 draws, zero fault lines |
| Same native API call with barrier mask zero | 230 draws, 26 fault lines |

These controls support an intra-frame GPU ordering/cache-visibility compatibility
defect in this legacy graphics stack. They do not identify a unique faulty
proprietary driver function or prove every artifact has one cause. A GPU barrier
is not CPU completion; the fix adds no glFinish, readback, per-draw getError or
frame throttling.

UBO rebinding, VAO emulation, vertex/index rebinding, shadow/stable buffer
storage, program-binary disable, uniform API changes, framebuffer-invalidation
disable, per-draw flush, and UBO block remapping did not fix the real game.
Early draw suppression was diagnostic, not a production fix. Properly witnessed
ImageBitmap CPU staging and shader bounds guards still faulted. Kernel full-job
serialization did not fix it and was restored to none.

Newer g24 required experimental allocation/GBM/EGL compatibility changes even
to pass a native probe; Chromium still lost contexts or faulted. It is not
promoted. Neither the GPU driver nor the kernel is upgraded here.

## Production Fix And Boundaries

The engine change is maintained only in
`chromium/dependency-patches/angle/series`, pinned to ANGLE
`bad2d7da013177e1ef19675ea123f26e0041db3a`. Chromium remains at
`d3091a1912a6669eb7bf4afac17352c9c314b04d` (150.0.7871.256).

The per-renderer `webglDrawMemoryBarrier` feature automatically applies only to
Linux native GLES >= 3.1, an available barrier function, exact ARM/Mali-G52
native strings and a delimited proprietary g13p0 release token. Mesa, CPU,
other GPUs and newer Mali releases default off. Only WebGL contexts use the
helper; ordinary browser/compositor contexts are unchanged.

All 19 native draw call sites receive the barrier before emulated attribute
restoration. MultiDraw delegates without duplicate wrapper barriers. Arguments,
native error policy and submission bookkeeping are preserved. Rollback uses
ANGLE's existing `--disable-angle-features=webglDrawMemoryBarrier`; no new
ordinary setting, site-specific injection or drawing suppression is added.

## Exact Packaged Candidate

- Runtime: `pen-m150-e6fc82ad5800-c8a9035bea26bbab`.
- AMR SHA256: `35ff00b835fe8f9cf7c6e2ac5c831d08c0ad93e4d004c51a19531b7646b0413c`.
- Packaged ANGLE SHA256: `689ae829a2440a56d762aa714b2969ddda78e4d0c4fea8bf495120305b3d3f3e`.
- Y02 actual game: 56,580 observed draws, zero fault lines, context not lost.
- Y07 actual game: 50,499 observed draws, zero fault lines, context not lost.
- Retained DRM captures on both devices show the actual 3D scene; Y07's raw
  capture has its configured 180-degree scanout orientation.

Draw counts are diagnostic counters, not FPS. The real-game runs use lightweight
counters, not per-draw GL queries, bitmap staging or shader modifications.
A fresh Y02 session with no injected script also survives a60-second observed
window with zero fault lines and a correct final DRM capture. That whole window
contains682 additional KMS commits (about11.35/s); it is not a claim of30fps
gameplay. Startup/scene readiness and steady game performance remain separate
from the local benchmark below.

Three 20-second rounds of the unchanged local mixed WebGL/Canvas benchmark:

| Configuration | Mean update FPS | Mean frame-interval P95 |
| --- | ---: | ---: |
| Y02 original ANGLE | 30.046 | 33.8 ms |
| Y02 packaged fix | 30.013 | 33.8 ms |
| Y07 packaged fix | 30.036 | 34.1 ms |

Each round verifies exact final pixels, without readback during measurement.
This is one bounded, 30fps workload, not unrestricted game performance, optical
tearing, power or thermal acceptance. Y07 lacks a same-session original
performance comparison, and Orange is offline.

## Regression And Build Checks

- test_legacy_mali_barrier.py: five non-skipped tests compile the actual patched
  policy/helper/draw bodies and real ANGLE macros against host stubs in
  release/debug; normal and ASan/UBSan runs pass. Feature generation and
  private-index replay are checked. This is not whole-engine sanitizer coverage.
- WebGL1/2 vertex fixture: two VAOs, nonzero offsets, storage replacement,
  retained pointers, exact pixels, bounded access and cleanup.
- WebGL2 resource fixture: 128 streamed draws, UBOs, integer attributes, float
  bone/morph textures, two programs, ordinary/instanced draws, 1,024 exact pixels
  and 13 resource deletions. Both devices pass.
- The vertex fixture originally demanded INVALID_OPERATION for an empty
  vertex buffer. WebGL also permits robust bounded fetches; it now accepts
  either while still checking unchanged pixels and recovery. See the
  [Khronos range-checking rule](https://registry.khronos.org/webgl/specs/latest/1.0/#ATTRIBS_AND_RANGE_CHECKING).
- Patch replay, official ARM64 engine/platform build, runtime ABI/dependency,
  source/payload manifest and AMR receipt checks pass.
- The first full npm test run passes; the final rerun receives external SIGTERM
  during test_runtime_distribution.py. All38 tests in that file then pass
  independently, and the unmodified production-script tail completes with
  CONTINUATION_EXIT=0. The updated JS fixtures also pass all12 focused cases.
  Interrupted and continuation logs are retained, not presented as a single
  uninterrupted rerun. npm run check exits zero but reports the existing cnpm
  recommendation; no framework/package-manager upgrade is included.

## Device, Data And Evidence Rules

Use explicit serials from tools/ADB_DEVICE_MATRIX.md. Installation switches
between framework slots a/b: discover the active runtime instead of hardcoding
a path or treating an install acknowledgement as payload verification.
SQLite backup snapshots were retained. Installation preserved Y02's one tab
and Y07's three tabs. No WPE data, Cookie store, system kernel, boot image or DT
was replaced. No paid cloud game or Douyin test is used.

Tests end through normal Home shutdown. Confirm native processes, owned planes
and browser-loaded modules are released; do not unload Y07's pre-existing GPU.
Restore temporary bundle edits to the selected AMR's hashes, not an older
package's hashes. Keep private URLs, database snapshots and raw logs out of Git.
Final checks verify all419 runtime files against the selected AMR on both
devices, original tab identity/order/active URL, no native browser processes,
and plane75 detached with FB0. Y02 has no browser-loaded GPU modules; Y07's
pre-existing GPU is suspended. Both owned host forwards are removed, and Y07's
initial display sleep is restored.

Private evidence is under
`/srv/wpe-build/chromium-pen/logs/poki-render-20261030/`: failed controls,
exact-candidate receipts, both DRM captures and raw benchmark rounds. Wider
acceptance still needs longer actual-game runs, additional WebGL engines,
transform-feedback/context-loss workloads, Orange and power/thermal tests.
The retained AMR, receipt and source binding are under
`/home/ls-jl/dictpen/chromium-artifact-archives/poki-webgl-barrier-20261030/`.
