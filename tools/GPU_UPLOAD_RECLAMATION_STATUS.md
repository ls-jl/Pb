# GPU Upload Reclamation Candidate

## Scope

Continue the Y02-1 game memory investigation on `refactor/browser-platform`,
version 1.0.13. This is an **opt-in, disabled-by-default candidate** with a
rebuilt engine and bounded device packages. It is not a promoted ordinary
configuration or a measured game-performance fix.
Do not change Mali, KO policy, JIT, site isolation, graphics quality, resolution,
refresh rate, compiler concurrency, JS heap limits or the accepted memory policy.

The private investigation record is
`/srv/chromium-build/chromium-pen/observations/heap-cross-model.YVlMbc1J/`.
See [the investigation](Y02_1_GAME_MEMORY_INVESTIGATION.md) for the host OOM,
firmware whitelist deletion and completed three-device heap regression.

## Evidence And Implementation

- The accepted light MemoryInfra trace reports an idle 8 MiB mapped chunk and
  a nearly 16 MiB idle upload ring during the game's cold load. These are not
  a promise that the same resources will be idle at a later pressure callback.
- `0690-opt-in-unused-gpu-upload-reclamation.patch` is the only editable engine
  implementation. It adds the default-disabled feature `PenUnusedUploadMemory`.
- A GL ContextProvider owns one asynchronous MemoryConsumer registration after
  successful binding. Pressure requests run on its binding sequence. A shared
  context uses a nonblocking lock attempt; lost/unsupported/busy contexts skip.
  Destroying the registration cancels queued callbacks before parent teardown.
- TransferBuffer only retires a ring with no borrowed result pointer, no live
  CPU allocation and no uncompleted token. Checking completed retired rings does
  not wait for GPU progress. Allocation remains on-demand afterward.
- The upstream borrowed-result bit was written only with DCHECKs enabled.
  The first release-build regression caught that mistake in the candidate;
  it is now maintained in release builds too.
- Existing mapped-pool cleanup can use ordered destruction for pending tokens.
  Its legacy default remains unchanged. The new pressure call explicitly asks
  for completed tokens; it does not use ordered pending retirement as a shortcut.
- No glFinish, pixel readback, per-draw check, new memory poller or global GC
  notification is added. Current scanout/video/foreign allocations are untouched.
- The first device A/B finds no retirement: Linux does not forward legacy
  browser pressure to renderers, and the coordinator policy selects only local
  consumers. Commit `b3cf715` reuses the coordinator group bridge for only the
  opted-in Renderer `PenUnusedUploadMemory` group. Ordinary consumers, unrelated
  Renderer groups and GPU/utility groups retain their previous handling. This
  does not broadcast renderer GC or change pressure thresholds.

## Focused Tests

```sh
python3 chromium/tests/test_gpu_upload_reclamation.py --sanitizers
```

This replays the pinned series into a private Git index/object directory, then
executes the real TransferBuffer, RingBuffer, MappedMemoryManager and
FencedAllocator with upstream fake GPU command execution. It also compiles and
executes the actual reclaimer/forwarding bodies with real base task runners,
locks and asynchronous MemoryConsumer registration. GPU and cross-process group
transport endpoints are fake in host tests; policy/manager state is production
code. ContextProvider and pressure policy receive separate compile-only checks
using the existing production AArch64 GN flags/plugins. Device checks below
exercise the real coordinator transport.

Coverage includes CPU pointers, live and pending allocations, token completion,
partial pool retirement, reallocation, legacy cleanup, limit-only updates, busy
locks, lost contexts, destruction before registration/delivery, and old callbacks
after reuse of the same owner address. Normal tests retain the prepared host
allocator shim. ASan/UBSan tests instrument the GPU units but let ASan own malloc
interposition; this does not certify a fully sanitized Chromium/PartitionAlloc.

The latest qualified report is under the private scratch root
`/home/ls-jl/.cache/chromium-ydp-trials/unused-gpu-memory.hd7hIvKh/`.
`qualified-targeted-pressure-tests.json` records **33 passed, zero failed** in
both normal and ASan/UBSan modes, with production AArch64 context and policy
compile-only checks. The extra cases run the actual coordinator policy and
manager, including opt-in, unrelated groups and late addition/removal.
It binds the full patch series, materialized units, fixture and test runner.
Use the repository test, not the retired prototype `probe_transfer_tests.py`.
The test is registered in `scripts/check_repo.sh`; do not run the entire release
suite merely to repeat this focused development check.

The prepared host archives are not an ASan Chromium build. Policy test bodies
use real single-thread base tasks and FeatureList instead of unavailable host
test-support archives. Instrumented units use Abseil's supported
`NDEBUG_SANITIZER` ABI mode to match those archives' non-generation container
layout; address and undefined-behavior instrumentation remain enabled. A first
attempt with mixed layouts fails and is not a passing sanitizer result.

## Rebuilt Device Evidence

Private records are under
`/srv/chromium-build/chromium-pen/observations/gpu-upload-reclaim.oWmbk8q2/`.
The current engine SHA256 is
`1c3b397c9d05dc572ebcfcba64371c901a678906eafb82b0153447db92d64064`.
The actual production build replays 71 patches, checks 148 dependency pins and
12,256 non-test targets, then generates fresh notices for 280 components.
Both runtime variants pass the glibc 2.31 provider/closure check. JSAPI is
rebuilt once for the shared-header change, then reused only after its actual
current-source provenance check; old receipts are not rewritten.

The bounded upload fixture retains 4 MiB of application data and its live GL
object. In Y02-1 case `on-v2-pressure`, an explicit moderate notification reduces
the two disjoint upload-pool root counters from **10,616,640 to 130,944 bytes**.
All retained-data and reupload checks pass, as do the restored-context pixels
and 64 retained DRM scanout samples. Host/boot/module sets remain unchanged;
ordinary GPU first frame and owned cleanup pass afterward. These are cache
capacity counters, **not an estimate of physical RAM saved or a natural-game
benefit**. No allocator children/effective-size counters are added again.
The observed group PSS+SwapPss is 282,693 KiB before pressure, 285,884 KiB
before the following dump and 282,796 KiB after reupload. This trace window
does not demonstrate a net resident-memory reduction; dump/trace overhead and
other live allocations are present. Do not promote the experiment from the
capacity counter alone.

An initial physical checker forgets that GL rows start at the bottom; it fails
before timing and is excluded. The corrected checker flips into DOM coordinates
before applying panel rotation. It does not loosen pixel tolerances.

Performance runs start separate browser sessions: the standard simulated
moderate signal persists in the coordinator, so navigating after injection
alone does not make an uncontaminated timing window. The two fresh-session
Y02-1 cases use the same current engine/Mali and three 20-second local streaming
rounds, without explicit pressure or allocator tracing in their timing windows:

| Configuration | DRM commit FPS, three rounds | Interval P95, ms | Peak PSS+SwapPss, KiB |
| --- | --- | --- | --- |
| Off | 42.27 / 41.07 / 41.81 | 33.647 / 33.690 / 33.653 | 308323 / 304823 / 315579 |
| On | 41.95 / 41.67 / 42.33 | 33.697 / 33.659 / 33.666 | 311624 / 305201 / 314827 |

Mean commit FPS changes by +0.64%; mean sampled peak PSS+SwapPss changes by
+0.32%. These do not demonstrate a performance or net-memory improvement.
Correctness, ordinary GPU first frame, unchanged host/boot/module state and
owned cleanup pass in both cases. Both retain the 64/64 DRM pixel check.
**Keep the experiment disabled in ordinary packages.** The result is a working
targeted reclamation mechanism, not a promoted Poki optimisation.

The same current engine also passes focused backend smoke on ordinary Y02 and
Y07. These are single 20-second continuity windows, not matched per-SKU
performance acceptance:

| Device | Actual g29 kernel / allocator route | Retained DRM WebGL pixels | Ordinary GPU first frame / cleanup |
| --- | --- | --- | --- |
| Y02 | Owned KMD / owned independent heap | 64/64 | Pass / pass |
| Y02-1 | Borrowed system KMD / owned independent heap | 64/64 | Pass / pass |
| Y07 | Borrowed system KMD / borrowed system heap | 64/64 | Pass / pass |

All cases preserve their boot, MiniApp PID, module set, binding and pre-existing
heap state; no new allocation warning, OOM kill or GPU fault is observed. Scoped
Mali maps appear only in GPU/Weston. Owned plane 75, processes, forwarding and
temporary Profiles/tools are released; previous sleep state is restored.
Orange is not mutated in this upload experiment.

`final-current-checks/` verifies **1,015 runtime payload hashes per device** and
the installed JSAPI's code/data/symbol binding despite the framework's measured
SONAME/RUNPATH rewrite. Each installed ordinary archive is version 1.0.13 with
SHA256 `db3416acaa374da40f023d2e3a316567df1924aa6cde95ca77ded445a34c6143`.
The experimental marker and diagnostic Profile are absent. Browser processes
are gone and plane 75 is free. Y02-1 still has the restored PStore package.

## Admission And Remaining Hardware Work

1. Explicit admission is implemented with marker `gpu-upload-reclaim-policy`,
   version `completed-tokens-v1` and assembly flag `--gpu-upload-reclaim-trial`.
   The Python/runtime/native gates require the current engine patch, finite
   lifetime, capture/native input, isolated Profile and GPU/baseline policy.
   Normal/update archives reject the marker. Focused validation passes 46
   launch/admission/code-cache regressions in the prepared venv, 91 real ZIP
   verifier fixtures, 18 notice-profile checks and the real supervisor memory
   containment cases. A system-Python run without Pillow fails four host actor
   prerequisites; those pass in the prepared venv, without skipping checks.
   Produced runtimes/AMRs now pass admission; the latest combined focused set
   passes 64 launch/admission/code-cache/notice cases. Keep the feature off in
   ordinary packages until natural-workload benefits are measured.
2. The engine has been rebuilt using the source/overlay/dependency/ABI receipt
   pipeline. The `/srv` filesystem is close to its 20 GiB guard. Reuse the fixed
   source and prepared output via an independent mount-namespace COW layer whose
   upper/work directories are on the explicit home scratch filesystem. Keep the
   logical work root under `/srv/chromium-build`, preserve old inputs and keep
   the disk guard, six compile jobs and one linker. Never start duplicate Ninja.
3. The prior glibc 2.31 view is
   `/srv/chromium-build/glibc231/refresh-pacing.QW4HrmLL/merged`; its immutable
   lower build layer is `upper` beside it, over the pinned Chromium checkout.
   Materialize only files whose bytes changed. Do not rewrite old receipts or
   continue in the shared original upper. Preserve the qualified c2f36e engine
   and final ordinary AMR `e7a362774651fdf0ad50415d6455ca929f1159c3409c5c85581cb871478befde`.
   JSAPI is rebuilt for the shared-header source inventory change; its public
   methods are unchanged. Fresh engine notices use
   `engine-metadata-d309-gpu-upload-reclaim.json`, without new notice exceptions.
4. Same-engine off/on GPU/DRM correctness, completed-token retirement and clean
   timing sessions pass as described above. Natural cold-load/game benefits
   remain unaccepted. Missing/lost samples are not zero or success.
5. For future promotion, compare matched natural-workload PSS plus SwapPss, not sums of
   overlapping MemoryInfra categories. Check active frame intervals, CPU, faults,
   reuse/cleanup and the existing native emergency guard. No improvement from a
   simulated pressure request alone is a real-game benefit.
6. Only promote a measured improvement without correctness/performance regressions.
   Otherwise retain the disabled candidate and report the remaining bottleneck.
   All three devices have the admitted ordinary package restored with owned
   resources released. Do not install old experiments using a stale-source bypass.

No version bump, release, push or firmware/user-data modification is authorized
by this experiment. The firmware whitelist policy is an independent retention
constraint, not fixed by reclaiming browser buffers.
