# CHERRY GPU Startup Investigation

Date: 2026-12-05, Asia/Shanghai. Version/appId remain 1.1.3 /
8001237796221269. This is a development investigation, not a release or a
complete CHERRY stability/performance acceptance. Only CHERRY was operated.
The kernel, boot, device tree and system libraries were not replaced.

## Confirmed Failure Chain

The device has a system-owned Mali kernel driver and `/dev/mali0`, but no
DMA heap nodes. Its kernel is 4.19.161; the packaged supplementary allocator
targets 5.10.160. The existing allocator ABI/feature check rejected it before
loading. No new KO was loaded and the system driver was not unloaded.

A source/payload-bound trace of the packaged g29 probe showed:

1. Open the selected Rockchip DRM card: success.
2. Open `system-uncached`, `system` and `protected` beneath `/dev/dma_heap`:
   ENOENT.
3. `gbm_create_device`: failure, errno 2, probe exit 11.

This failed before opening `/dev/mali0`; it does not prove that the system
kernel driver's Mali ABI is incompatible with g29. The immediate obstacle
for this g29 build is its unavailable allocator interface. DMA heaps are an
allocation interface, not the GPU itself; see the
[Linux userspace interface documentation](https://docs.kernel.org/userspace-api/dma-buf-heaps.html).
No 4.19 allocator port or g29-on-4.19 acceptance is claimed.

## Measured System Userland

CHERRY's original library reports OpenGL ES 3.2 and Mali-G52 with
`r25p0-01eac0`. This is the userspace version, not a separately established
version of the built-in kernel driver.

The original library could render the native shader correctly without a
DMA heap. Its trace used existing Rockchip DRM dumb/GEM/PRIME allocation.
There were two further userspace integration failures:

- **GBM export API:** r25 has `gbm_bo_get_fd`, but neither per-plane export
  spelling used by the shim. The shim now uses the same vendor's whole-BO
  export only for plane zero after that vendor reports exactly one plane.
  Multi-plane, invalid-index and missing-capability cases remain rejected;
  newer native entry points and their failures retain priority.
- **Output completion:** r25 advertises `EGL_KHR_fence_sync`, but not
  `EGL_ANDROID_native_fence_sync`. Weston therefore creates no output fence.
  The real ordinary browser reached Weston readiness, then failed before
  presentation with prepare stage 6 / ENOTSUP and correctly retried CPU.
  Bounded native window tests established that this measured provider can
  nevertheless export a real sync-file FD, with successful kernel status.

The user explicitly approved adding this measured userspace stack to the
existing fallback inventory. The inventory is keyed by the actual library
identities, not the CHERRY commercial name, boot hash or a new KO allowlist.
Firmware binaries remain on the device and are not redistributed in Pb.

## Implementation

- `chromium/gpu/mali-gbm-compat.c`: verified single-plane export fallback.
- `chromium/runtime/pen-firmware-mali.h`: distinct measured g13/r25 stacks,
  exact ready receipts and per-stack preload/launcher selection.
- GPU owner, supervisor and GPU launcher carry the same selected stack.
  Packaged g29 remains first; measured system userland follows; unsuccessful
  startup retains the existing CPU fallback and cleanup rules.
- `chromium/platform/pen-output-fence.h`: when the renderer cannot supply a
  fence and the measured legacy provider lacks the advertised native-fence
  extension, generate an output-only fence in the current rendering context.
  Preserve context/error checks; flush without `glFinish`; validate the real
  FD with `SYNC_IOC_FILE_INFO`; reject failed/invalid sync files; retain the
  existing asynchronous completion deadline and buffer ownership.
- This does not alter EGL extension strings, enable Wayland client explicit
  sync globally, assume a fence completed, read pixels in the render path,
  or introduce a framebuffer copy. The normal advertised-native-fence path
  remains preferred.
- Fence APIs are resolved only from the already preloaded Mali object using
  `RTLD_NOLOAD`. The CPU/backend ELF gains no EGL/GLES dependency. Missing
  APIs do not trigger another driver search or library load.
- Fixed numeric preparation stages survive the existing local-log sanitizer:
  1 front-buffer acquisition, 2 layout, 3 modifier, 4 framebuffer creation,
  5 acquire-fence collection, 6 completion export, 7 watcher setup, and
  8 successful legacy output-fence selection (logged once per output).

## Device Results And Limits

### Ordinary Package

The corrected ordinary AMR presented a GPU first frame in generation 1 on
the previously validated independent Smart0 window. It did not retry CPU.
The existing occupied Esmart0 system primary remained unchanged.

The restored normal-profile page subsequently ran under severe memory
pressure: about 26 MiB MemAvailable on a device with about 983 MiB total RAM,
with swappiness observed at zero. Main-thread file faults and host lease
expiry were observed. MiniApp later reappeared under a new PID; the system
boot ID did not change. No evidence establishes whether the host exit was
caused by memory management, a crash or another host mechanism. Neither a
GPU fault nor a kernel OOM entry was observed in the queried records.

This ordinary heavy-profile interval is **not accepted for stability**. The
reconstruction of its host exit and a matched CPU/GPU memory comparison are
still required. The new output path does not fix general low-memory behavior.
No system swap policy was modified and no host restart was commanded.

### Isolated Browser WebGL2

The same engine/runtime was then used in a bounded private diagnostic AMR,
with an isolated app-owned Profile, a controlled local HTTP page and upload
disabled. This is real Chromium/ANGLE rendering, not a native-only probe.
The final current-session sample established:

- GPU first presentation in generation 1, native input permission and active
  Smart0 scanout; no startup CPU retry.
- `ANGLE (ARM, Mali-G52, OpenGL ES 3.2)`, real WebGL2 shader execution,
  1798 frames in the 30-second correctness window, 60 successful pixel
  checks, zero reported GL errors and zero Context losses.
- The submitted DRM framebuffer contains the expected blue/yellow/red/green
  quadrants and the native capsule. All four sampled RGB triplets matched.
  This is actual submitted scanout evidence, not a photograph. Independent
  physical-screen confirmation of this GPU round was requested and remains
  pending; earlier CPU physical feedback is not relabelled as GPU feedback.
- Actual maps show the system r25 library only in the owned GPU process and
  Weston. Browser, renderers, zygotes, network/other utility and owner
  processes do not map Mali.
- The host identity stayed unchanged throughout this isolated sample, and
  the boot ID and module inventory matched. Normal Home shutdown released
  the owned browser/compositor/window. System GPU memory returned to its
  pre-investigation baseline.

This is a correctness sample, not a representative game or performance
benchmark. Readback and diagnostic overhead were present. No Poki, media,
full rotation matrix, long-duration stability or other-device acceptance is
claimed.

### Harness Outcomes

An earlier fixture server had stopped, so the first isolated navigation
initially failed to connect. After the server was restored, real WebGL2 ran
correctly, but its 180-second diagnostic lifetime ended before a late capture.
Another sample produced correct scanout, but the resource sampler rejected
non-UTF-8 names in an unfiltered maps dump; only Mali rows are now extracted.
The final launch briefly reached an active plane before the first renderer
receipt existed; collection was resumed in that same session, not restarted
or counted as a GPU failure. The accepted sample binds the current receipt,
document, pixels and process inventory. Timeout/tool failures are retained
separately and are not driver regressions or valid performance samples.

## Build And Host Checks

Implementation commits: `cec611a` (GBM), `d9a86e8` (system stack), `b3bcf60`
(failure evidence), `fb77547` / `cc4cb7d` (output fence and scoped resolution).
The final binaries are built from `cc4cb7d`; the engine was revalidated and
reused. No Ninja was started.

Focused production-source checks passed:

```
python3 chromium/tests/test_gbm_native_api.py
python3 chromium/tests/test_gbm_link_scope.py
python3 chromium/tests/test_gpu_probe_ownership.py
python3 chromium/tests/test_gpu_probe_diagnostics.py
python3 chromium/tests/test_platform_startup.py
python3 chromium/tests/test_native_supervisor.py
python3 chromium/tests/test_native_supervisor.py --native-gpu-owner-only
python3 chromium/tests/test_backend_acquire_fences.py
python3 chromium/tests/test_display_backend.py
python3 chromium/tests/test_backend_gbm_failure.py
python3 chromium/tests/test_output_fence.py
```

The applicable tests execute production code under ASan/UBSan. New fixtures
are included in the regular source/sanitizer entry points. AArch64, actual
CHERRY glibc 2.29 provider closure, dependencies, license/source provenance,
and AMR launch-contract checks passed. This was not the full release suite.

## Package And Cleanup

The ordinary package was restored preserving data, and not relaunched:

```
/srv/Pb-build/Pb/builds/cherry-gpu-fence-20261205.BDNzZY/packages/miniapp-e9jyj1hj/8001237796221269.1_1_3.amr
SHA256 1ba30ebb830293ae2f2f4abdaf7551099d9798c29db30eace078867b084c986f
```

Ordinary database/Cookie/LocalStorage hashes (10 files) matched across the
isolated trial. The earlier normal database snapshot passed `quick_check`.
This does not claim every normal-profile file was immutable during the
preceding ordinary browsing interval. Existing profiles, tabs and user data
were not cleared.

The isolated Profile, owned temporary helpers, HTTP fixture and this task's
ADB forward were removed/stopped. No reverse was added. Touch contacts were
all up, the original 60-second idle timeout was restored, and no owned
runtime/plane/module remained. The system Mali driver was retained. The
initial host restart is the explicit exception to whole-investigation host
identity continuity; the final isolated trial and restoration did not
restart the host.

Only byte-verified duplicates in generated package staging trees were retired
to meet the build-disk reserve. AMRs, receipts, sources and test evidence were
retained. No branch was pushed, no version was raised and nothing was
published to an update channel.

Private evidence root (not uploaded or committed):
`/srv/Pb-build/Pb/observations/cherry-gpu-20261205.gVnvCq/`.
`browser-lab/accepted.json`, the corresponding DRM PNG, shutdown record and
`cleanup.json` bind the final acceptance and its limits. Raw firmware copies
and the private database snapshot stay outside Git.
