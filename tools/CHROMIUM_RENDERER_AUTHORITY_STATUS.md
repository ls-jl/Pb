# Native Renderer Authority And Ordinary Mali Package

## Production Change (2026-10-16)

The previous native label treated any GL renderer containing `Mali` as GPU,
without checking whether compositing had been disabled or Chromium had fallen
back. This source-level misclassification is fixed; no claim is made that an
earlier normal device trial naturally reproduced that failure.

`Window::Renderer()` now reads Chromium's real `GetFeatureStatus()` report,
`IsEssentialGpuInfoAvailable()`, `HardwareAccelerationEnabled()` and GL driver.
The pinned internal `content/browser/gpu/compositor_util.h` function is the same
feature-report implementation used by SystemInfo; it does not enable DevTools.
This intentionally depends on the pinned static Chromium build and must be
revalidated on an engine revision/configuration change.

The production `RendererStatus` helper preserves explicit CPU off/fallback/
unavailable reasons. Otherwise it waits for essential information, recognizes
software fallback before requiring a driver string, and only reports Mali GPU
when hardware and compositing are enabled. Other Mali models use a generic
MALI label; an unrecognized hardware driver is not mislabeled as Mali or CPU.

GPU-info notifications rebuild only an open Appearance/About panel, preserving
its existing scroll position. The observer is removed before Window teardown.
No new polling, timer, page resize, disk state, driver switch or CPU restart is
introduced. Logs contain derived status/booleans, not page URLs or input text.

## Tests And Scope

The actual helper executes under ASan/UBSan through `preferences_test.cc`:
explicit CPU reasons override stale Mali info; unavailable info remains busy;
disabled/software compositing or software mode cannot report GPU; G52, another
Mali model and an unknown driver select distinct labels. Empty-driver software
fallback was first retained as a failing test in
`renderer-empty-fallback-red-20261016.log`, then corrected. The first successful
GPU package used an intermediate 959c engine and is not the final artifact below.

The normal package collector has explicit CPU/GPU variant guards. It now reads
the native renderer result while opening Appearance, then validates real
owned-process maps with `collect_gpu_scope.py`. GPU startup falling back to CPU
fails GPU acceptance. CPU uses the released CPU/VPU mapping policy; it cannot
load Mali or the disputed decoder. Older packages without this source capability
are refused before device writes, rather than timing out on absent telemetry.

Both final first-SKU trials use two rounds in one installation: real launcher
button, fresh presentation/session, Tabs/menu/Appearance, per-request natural
global keyboard display and Cancel, power 74, returned Ready page, then relaunch.
Neither uses CDP, a DRM capture endpoint, fixture URL/server or diagnostic
deadline. The auto backend is learned once and reused.

| Final Receipt | Actual Native Result | Ready Seconds | Power Cleanup Seconds |
| --- | --- | --- | --- |
| `ordinary-gpu-final-20261016-b` | gpu, essential=1, hardware=1, compositing=enabled, Mali=1; scoped Mali only in GPU/Weston | 2.258 / 1.964 | 0.674 / 0.666 |
| `ordinary-renderer-cpu-final-20261016-a` | cpu-off, essential=1, hardware=0, compositing=disabled_software, Mali=0; no Mali mappings | 1.181 / 1.071 | 0.497 / 0.496 |

Receipts/logs are under `/srv/wpe-build/chromium-pen/logs/`. These are functional
observations, not comparable cold-start or performance benchmarks. Feature info
and maps do not certify every physical frame, GPU rasterization, WebGL content,
MPP/WebRTC decode, fault recovery or lack of tearing.

`ordinary-renderer-recovery-20261016.json` verifies all owned processes, plane,
modules, IPC and forwards gone before normal reboot; taint changes from the
expected unsigned-module 4096 to zero afterward. The final CPU observer
`ordinary-renderer-final-device-20261016.json` repeats cleanup with MiniApp
1821/birth 1314 retained and no test installation. No WPE/user data changes,
forced module removal, live Douyin or cloud-game use occurred.

## Final Private Artifacts

Engine SHA256 (unstripped):
`fbbaf68d126cc016d8f8c9e7adb8756e4070dce2229dbdd3c1ad30b4d0f8064a`.
Stripped SHA256: `4194008377a1c07935ff3b3f7dec33c6fc718028f6c1bf7fd5240ee314c43c97`.
Source replay, overlay, 11,023-target production dependency gate, ARM64 ABI,
closure, sealed package manifests and `npm test` pass.

- GPU: `pen-m150-fbbaf68d126c-c2c37c39`, package
  `/srv/wpe-build/chromium-pen/packages/miniapp-fq16idfa/8001779591038450.1_0_0.amr`,
  SHA256 `9f5a4dbef9369ea62aa9d91cca8952a409a657a5c1e46913fbaeb82f47c3b7a7`.
- CPU: `pen-cpu-m150-fbbaf68d126c-7ab21a57`, package
  `/srv/wpe-build/chromium-pen/packages/miniapp-3nr11qeh/8001779591038450.1_0_0.amr`,
  SHA256 `cb3cabc470567ab51f5de05e389f056461453b16a819ba58eea1232a1e9deccf`.

GPU contains verified private Mali/KO; CPU does not. Both use the direct official-
API MPP adapter, not the disputed plugin. This batch plays no media and cannot
be counted as decoder acceptance. Both remain no-sandbox development packages,
not public/license/security approval. WPE remains the default.

Run `ordinary_package_trial.py` with `--gpu-actions` only for the matching GPU
artifact. Each collection requires an unoccupied 8450 and fresh data. Second
SKU, ordinary four directions, late-info/fault injection, complete settings/
data/input/media and the performance matrix remain unaccepted by this batch.
