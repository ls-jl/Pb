# GPU Upload Reclamation Candidate

## Scope

Continue the Y02-1 game memory investigation on `refactor/browser-platform`,
version 1.0.13. This is an **opt-in, disabled-by-default source candidate**,
not a measured game-performance fix, rebuilt engine or accepted device package.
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

## Focused Tests

```sh
python3 chromium/tests/test_gpu_upload_reclamation.py --sanitizers
```

This replays the pinned series into a private Git index/object directory, then
executes the real TransferBuffer, RingBuffer, MappedMemoryManager and
FencedAllocator with upstream fake GPU command execution. It also compiles and
executes the actual reclaimer/forwarding bodies with real base task runners,
locks and asynchronous MemoryConsumer registration. Only GPU endpoint boundaries
are fake. The whole ContextProvider receives a separate compile-only check using
the existing production AArch64 GN flags/plugins.

Coverage includes CPU pointers, live and pending allocations, token completion,
partial pool retirement, reallocation, legacy cleanup, limit-only updates, busy
locks, lost contexts, destruction before registration/delivery, and old callbacks
after reuse of the same owner address. Normal tests retain the prepared host
allocator shim. ASan/UBSan tests instrument the GPU units but let ASan own malloc
interposition; this does not certify a fully sanitized Chromium/PartitionAlloc.

The latest qualified report is under the private scratch root
`/home/ls-jl/.cache/chromium-ydp-trials/unused-gpu-memory.hd7hIvKh/`.
`qualified-final-forwarding-tests.json` records **27 passed, zero failed** in
both normal and ASan/UBSan modes, with the production AArch64 compile-only check.
It binds the full patch series, materialized units, fixture and test runner.
Use the repository test, not the retired prototype `probe_transfer_tests.py`.
The test is registered in `scripts/check_repo.sh`; do not run the entire release
suite merely to repeat this focused development check.

## Remaining Admission And Hardware Work

1. Explicit admission is implemented with marker `gpu-upload-reclaim-policy`,
   version `completed-tokens-v1` and assembly flag `--gpu-upload-reclaim-trial`.
   The Python/runtime/native gates require the current engine patch, finite
   lifetime, capture/native input, isolated Profile and GPU/baseline policy.
   Normal/update archives reject the marker. Focused validation passes 46
   launch/admission/code-cache regressions in the prepared venv, 91 real ZIP
   verifier fixtures, 18 notice-profile checks and the real supervisor memory
   containment cases. A system-Python run without Pillow fails four host actor
   prerequisites; those pass in the prepared venv, without skipping checks.
   Produced runtime/AMR admission is still pending; keep the feature off in
   ordinary packages.
2. Rebuild the engine using the normal source/overlay/dependency/ABI receipt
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
   Rebuild JSAPI too: its source inventory includes the newly shared diagnostic
   header, although its public methods and device behavior are unchanged. Do
   not rewrite an old JSAPI receipt. Generate fresh engine notices using
   `engine-metadata-d309-gpu-upload-reclaim.json`; it adds no notice exceptions
   and does not itself certify a completed build.
4. Test off/on using the same new engine and g29/KO inputs. First validate actual
   GPU page/WebGL DRM pixels and completed-token retirement with local fixtures.
   Separate explicit pressure-injection correctness checks from ordinary timing
   and natural cold-load windows. Missing/lost samples are not zero or success.
5. Compare memory at matched workload phases using PSS plus SwapPss, not sums of
   overlapping MemoryInfra categories. Check active frame intervals, CPU, faults,
   reuse/cleanup and the existing native emergency guard. No improvement from a
   simulated pressure request alone is a real-game benefit.
6. Only promote a measured improvement without correctness/performance regressions.
   Otherwise retain the disabled candidate and report the remaining bottleneck.
   Restore an admitted ordinary package and owned resources after any device trial.

No version bump, release, push or firmware/user-data modification is authorized
by this experiment. The firmware whitelist policy is an independent retention
constraint, not fixed by reclaiming browser buffers.
