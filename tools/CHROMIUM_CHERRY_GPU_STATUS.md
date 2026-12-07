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
At that initial investigation, no 4.19 allocator port or g29-on-4.19 acceptance
was claimed. The later isolated port and its narrower evidence are below.

### Removable Allocator Follow-up (2026-12-08)

The user proposed supplying a DMA heap so CHERRY can use packaged g29 instead
of the measured stock r25 fallback. This is a distinct candidate from replacing
the Mali kernel driver: retain the built-in system driver, add only a removable
cached system DMA-BUF exporter, then test the unchanged packaged g29 stack.
Existing Y02-1 allocator results support investigating this route, but do not
qualify CHERRY's different kernel ABI or establish a flicker fix.

A new read-only inspection confirmed Linux 4.19.161, the existing `/dev/mali0`,
and no `/dev/dma_heap` directory. Live kallsyms contains `dma_buf_export`,
`dma_buf_fd`, attach/map/unmap, CPU-access and partial CPU-access functions,
`sg_alloc_table_from_pages`, and `vm_insert_page`. Function presence alone is
not proof that a loadable module can import them or use matching structures.
`/proc/config.gz` is unavailable. No original 4.19.161 build/config/export kit
was identified in the local source materials inspected this round; a nearby
4.19.164 tree is not treated as a matching CHERRY kernel.

The current allocator is explicitly not a generic binary:

- `system_heap_inputs.py` binds its source, compile receipt, 5.10.160 module
  payload and corresponding-source kit.
- `pen_system_heap.c` uses `cache_sgt_mapping`, DMA SG-table helpers, and
  compile-time assertions for the measured 5.10 DMA-BUF callback/field offsets.
- The native feature admission checks 5.10.160 before testing the relevant
  module imports and kernel instruction/layout evidence.

A 4.19 candidate therefore needs a separately verified DMA-BUF mapping and
callback implementation plus matching module scaffold/config/export evidence;
changing vermagic, loosening the existing version check, or creating a device
node would not supply that implementation. Any new load-admission profile
remains subject to the user's requirement to decide whitelist additions.

After allocator-only zeroing, CPU/DMA synchronization, error and ownership tests,
the acceptance sequence is unchanged g29 native RGBA/export/import, actual
Chromium/WebGL presentation, static/scroll optical comparison, and bounded
cleanup. A passed GBM probe alone is not enough, and no g29 performance gain on
CHERRY is assumed. The user's GPU-off observation points toward the application
GPU path, but does not isolate the allocator, driver, compositor or completion
synchronization as the cause.

This follow-up loaded no module, compiled no 4.19 candidate, changed no firmware,
restarted no application and altered no GPU preference or user data. The current
software-rendered user session was left intact.

### Isolated 4.19 Port And Real Browser Trial (2026-12-08)

After explicit user direction to proceed, an isolated 4.19 allocator was built
and tested **only on CHERRY**. The existing 5.10 source, ordinary automatic load
admission, g29 pin, stock-userland fallback and CPU fallback were not changed.
No kernel image, boot, device tree or system library was written. The resident
Mali driver remained `g2p0-01eac0 (UK version 11.29)`; the earlier r25 designation
describes the stock userspace, not this kernel-driver version.

Implementation lives in
`chromium/kernel-experiments/dma-heap/legacy419/`. It supplies a real cached
system heap, reference-counted legacy SG mappings and per-page map callbacks,
while preserving bounded recovery and FD/VMA/module ownership. The port's
README pins corresponding source, external-build header patches and config.
The inspected stock Image contains no retrievable original config, so the
reference config is not presented as the firmware's original build config.

Before loading, the module scaffold, vermagic, 12 complete relevant resident
DWARF layouts and measured DMA-BUF callback/field instructions were compared.
The new explicit 8-byte PREL32 export reader found 8917 actual kernel exports,
anchored by 8501 live functions; all 47 strong module imports were present.
The ordinary 12-byte reader remains the default. Neither module metadata nor
symbol CRCs were rewritten, and no force-load or force-unload was used.

The tested module SHA256 is
`3cc3318654141f5e12dffcc92f21c814fe392b2240edf26db7051a6ce7ec3c72`.
The tested browser was the already source-bound `lease-snapshot-5` diagnostic
AMR, SHA256
`f61ee1dfa7fd3d79831c8e5524520ce8e63e41de90252af9aa447fd8a495fc81`,
from browser source `244c62e`. This deliberately holds the browser/display
implementation constant while adding the separately audited allocator and
allowing the unchanged packaged g29 to succeed. It is not a newly promoted
ordinary package or an automatic 4.19 load profile.

#### Component Results

- Three allocator-only cold loads passed, then another three after correcting
  a test-runner timeout path. Each round covered eight zeroing/CPU-access and
  mmap tests, 16 output-EFAULT allocations, DRM PRIME import/re-export and
  framebuffer registration without a plane commit. Charges/references returned
  to zero and ordinary unload succeeded. These are component repetitions,
  not six browser or optical acceptance windows.
- Unchanged packaged g29 passed EGL 1.5/GLES 3.2, known-color rendering, linear
  DMA-BUF export/map and framebuffer registration using the retained stock
  kernel driver. The missing `large_page_conf` warning remains; it was not
  hidden or fabricated as a required capability.
- Normal and ASan/UBSan host tests execute both allocation/ioctl variants and
  the actual new map/unmap/page-map functions, including mapping references,
  direction conflicts, overflow, failure and original SG-entry accounting.
  Eleven export-reader tests pass. The header patch replays with fuzz zero
  and produces the recorded header hash.

#### Actual Browser, Not Only The Native Probe

An isolated Profile was used, after atomically preserving the user's existing
test Profile and GPU-off choice. Actual source/payload equivalence was checked
against the loaded SDK-rewritten native library, not inferred from registration
alone. The session-bound native renderer reported GPU first presentation in
generation 1. Maps and actual file hashes established packaged g29 only in the
owned GPU process and private Weston; the system Mali driver was retained.

The ordinary-page window `ff9260d0ae9b7c080476b06a64d61615` showed the expected
grid and capsule and completed 16 native alternating scroll gestures. The user
reported **no flicker or twitch** during this bounded observation. The user
then entered Appearance settings during the WebGL interval; its final screenshot
was therefore not accepted as foreground WebGL evidence, even though the
background WebGL Context continued rendering.

A separate foreground-only WebGL window
`3ea5fa79ce3be68772088c0f79ee2d72` then established:

- Correct red/green/blue/yellow browser output in both start and end Wayland
  composition captures, with the WebGL page visible and focused and no internal
  settings target at the start.
- 1376 rendered frames, zero recorded GL errors, zero Context losses and four
  correct known-color pixel checks. Pixel readback happened after the 25-second
  no-readback window, not in its render loop.
- The parent presentation worker ended with 1426 submitted, 1426 presented,
  1426 released, zero discarded, and zero GEM errno. The earlier ordinary-page
  session ended with 1955/1955/1955 and zero discarded/GEM errno. The ready-phase
  JSON is a transition snapshot, not a live zero-frame counter; final counts
  are read from the stopped receipt.
- Page-rAF P95 was 33ms in this diagnostic window. This is not a game benchmark,
  a measured improvement over r25, or a promise of 60fps.
- The user missed this second optical window. Its **physical WebGL flicker
  acceptance remains pending**; correct internal captures and feedback receipts
  are not relabelled as emitted-screen proof or endurance acceptance.

Several prior browser runs ended on harness errors: a stale configured touch
alias, path normalization, a cleared browser environment, unavailable log text,
and non-UTF-8 anonymous VMA names. The runner now uses the real touch selector,
normalized work paths, native session/generation IPC identity and filtered
library-map rows. These runs are retained as harness failures, not g29 failures
or completed foreground correctness windows. One early cleanup hit an already
removed empty devtmpfs parent; the original user directory was explicitly
restored before proceeding, and the cleanup now handles an absent parent.

#### Restoration And Remaining Work

Both completed windows restored the ordinary AMR byte-for-byte, preserved normal
Profile/Cookie/site-data hashes, and atomically restored the same user test
directory inode. Browser/compositor exit released every tested frame before
the externally owned heap was removed. Its charge/refcount were zero before
normal unload; no heap node/module, trial process, forward or temporary device
tool remained. MiniApp, system Weston, boot, stock module inventory and taint
were unchanged. The original screen timeout was restored.

This establishes that packaged g29 can use the measured CHERRY stock kernel
with a separately supplied cached heap, and that ordinary static/scrolling
flicker was not reproduced in the user-observed candidate window. It does not
prove that every earlier flicker was caused solely by r25, or that every website,
rotation, media workload or long run is fixed. Other devices were not operated.
Automatic integration of this 4.19 module into ordinary startup remains a
separate, source-bound ownership/packaging change; no new default or release
was silently enabled.

### Ordinary Automatic Heap Ownership (2026-12-08)

The subsequent user request explicitly authorized integrating the removable
heap into ordinary startup. Implementation commit `73a99de` remains on
`fix/cherry-display-stability`; it has not been merged to `dev` or `main`.
Version/appId remain **1.1.4 / 8001237796221269** for this later integration.

#### Startup And Shutdown

- The native GPU owner first tries unchanged packaged g29. If it fails and
  there is no existing heap provider, it selects the packaged allocator by
  kernel family, architecture and page size, verifies live kernel notes,
  actual exports and measured ABI instructions, and loads the pinned module.
  There is one g29 retry after loading, not an unlimited probe loop.
- The 4.19 profile permits only the allocator, not an owned Mali replacement.
  Existing system heaps and an explicit CPU selection do not load this KO.
  Firmware userland and CPU fallback remain available after failed startup;
  unresolved module ownership is not treated as a successful cleanup.
- The heap belongs to the current session/generation. Identity, reference and
  allocation checks precede ordinary removal after browser/compositor users
  finish. Borrowed system Mali is never unloaded. An uncertain or still-used
  module is retained and reported rather than force-unloaded.
- Persistence means the verified KO and corresponding source/license bundle
  are included in the AMR. No boot script, init service, kernel/boot/DT or
  system-library change was made. Next browser startup repeats admission;
  there is intentionally no idle heap module after a clean exit.

Assembly uses the explicit `--native-system-heap419 BUILD_STAGE` input alongside
the existing native heap-owner stage. The new manifest separately binds the
4.19 module, original compile receipt, reference config, source archive,
upstream kernel revision and licenses. The original sealed compile receipt
is preserved byte-for-byte; it is not edited to pretend the owner was present
when that KO was compiled.

#### Ordinary Package Device Results

Only CHERRY was operated. These are tests of the real ordinary package, with
no diagnostic port, timed exit, external module loader or parent-surface
experiment. A temporary local Profile was used and the original application
data directory was atomically restored afterwards.

- Three GPU startup/shutdown cycles completed in the accepted matrix. Native
  receipts reported GPU first presentation in generation 1; the owner journal
  identified the pinned, owned `pen_system_heap419`. Mappings and file hashes
  showed packaged g29 in the private GPU process and Weston, not firmware r25.
- A separate explicit-CPU cycle reported `cpu-off`, without a heap module or
  Mali mappings. The following GPU cycle automatically loaded the heap again.
- The two 20-second WebGL2 correctness windows ended with 1438 and 1429 frames,
  four correct known-color checks each, zero GL errors and no Context loss.
  Readback occurred after each rendering window; these counts are not a
  workload-matched performance or game benchmark.
- A final ordinary-package capture window ended with 1471 frames and the same
  successful checks. Its actual owned Smart0 plane was 66 on CRTC 65, linear
  XR24, 254x800 at physical x=113. The rotated framebuffer contains the local
  test page, native capsule and correct red/green/blue/yellow quadrants.
  System Esmart0 primary ownership was not changed.
- Every accepted GPU shutdown retired the module and heap node through the
  native owner. The scripts made no manual `insmod`/`rmmod` calls. Original
  directory identity, MiniApp/system Weston PID, boot identity, stock modules,
  Mali node identity and pre-existing kernel taint matched. Temporary tools,
  helper app, fixture server and session IPC were cleaned up. The original
  1800-second screen timeout was restored.

The default GPU test succeeded, but the original user's GPU preference is
preserved when restoring their data. Installing this package does not silently
switch a user who explicitly selected CPU back to GPU.

Harness-only failures were kept separate: an asleep compositor could not
resolve the missing configured touch alias; a stale ready file was rejected
after binding readiness to the new session and live PID birth; the first
optional capture omitted this kernel's explicit legacy linear-framebuffer
mode. The final capture uses that existing diagnostic mode only after checking
the current owned plane's XR24/linear layout. No renderer or display behavior
was changed to make the screenshot work.

This screenshot establishes submitted output, not optical stability or a
race-free read of a continuously changing frame. The test drawing was paused
before capture and the plane binding was checked. Physical no-flicker
acceptance of this ordinary direct-Smart0 package, extended use, media,
rotation and other devices remain separate; earlier user feedback on the
diagnostic parent-surface package is not relabelled as this package's evidence.

#### Build And Retained Artifact

Focused checks passed for the actual dual-ABI admission, native system-heap
owner, source/payload staging, GPU ownership/diagnostics and platform startup;
the applicable native tests ran ASan/UBSan. The engine's source/ELF receipts
were revalidated and reused, with no new Ninja. Native/platform components,
runtime and JSAPI were rebuilt. AArch64, actual CHERRY glibc 2.29 provider
closure, license/source bundle, runtime and ordinary AMR launch gates passed.
This was not a full release suite.

The new ordinary AMR was left installed on CHERRY, preserving original data
and without starting a new user session after cleanup:

```text
/srv/Pb-build/Pb/builds/cherry-heap-autoload-20261208/packages/miniapp-tet9nxwg/8001237796221269.1_1_4.amr
SHA256 fa77e9b3d04ed782cd4bbc8e7a07872fd0a4b2159aa86832ab60afccbf38fc3e
```

The previous ordinary AMR `0d6260b1bf0205a328f561b4419ce34de7e353044ba9812cce7f72a0595f9cd0`
remains available unchanged. Private receipts and device evidence are under
`/srv/Pb-build/Pb/builds/cherry-heap-autoload-20261208/`, including the accepted
`CHERRY-resume-1796666752325115282` matrix and
`CHERRY-1796667463735966528` capture. They are not uploaded or committed.
No other device, branch integration, push, version increase or release was
performed.

### Cleanup And Dev Integration Acceptance (2026-12-08)

The user subsequently requested a complete automatic-owner check, removal of
unnecessary attempted fixes, and integration into `dev`. A fresh ordinary-package
GPU/CPU/GPU matrix passed before cleanup. Commit `02039a5` then removed the
ineffective transparent SHM composition guard, its cursor-capability query,
forced-above-parent placement and their dedicated fixtures (218 net lines).
The bounded parent diagnostic backend remains available with its original
below-parent placement; it is not an ordinary startup fallback. Empty input
regions, allocation-failure handling, feedback/ownership checks and the proven
display-lease read/clock-order fix remain. Historical failed-trial records and
reusable diagnostic tools were preserved.

The cleaned sources produced a new ordinary package, with no diagnostic port,
timed exit or parent trial. The engine and owner ELF are unchanged; native
platform and JSAPI outputs and all relevant source bindings were rebuilt.
Actual CHERRY glibc 2.29 provider, AArch64, dependency, source/license, runtime
and launch-contract checks passed. Original module and build-receipt bytes
were retained, rather than repinning a cosmetically edited KO.

Only CHERRY was operated for the final on-device matrix:

| Check | Result |
|---|---|
| Three GPU startup/shutdown cycles | Automatic owned 4.19 heap, packaged g29, generation-1 GPU presentation; automatic unload after each exit |
| Explicit CPU between GPU cycles | `cpu-off`; no heap module/node or Mali mapping; subsequent GPU startup succeeds |
| Two foreground WebGL2 windows | 1464 / 1493 frames; four correct pixel checks per window; zero GL errors or Context losses |
| Native scroll while WebGL renders | 16 guarded evdev gestures; 8 page DOWN events per window; 112 / 114 actual scroll notifications |
| Heap sampling | Live allocation and module references observed during rendering; first window held 3268608 allocated bytes without recovery failures |
| Actual submitted output | Both owned Smart0 captures contain the expected page, capsule and four WebGL colors |
| Kernel diagnostics | No new matching GPU/MMU fault, kernel fault/panic or page-allocation-failure categories in the queried test interval |
| Normal Home cleanup | Browser, supervisor, private Weston, owner, IPC, heap node/module and temporary helper/tools all released; Smart0 has no CRTC/FB |
| User/system preservation | Same original user-directory inode, MiniApp/system Weston PID, boot identity, stock modules/Mali node and taint; 1800-second screen timeout restored |

This is bounded functional acceptance for integration, not a game-performance
or endurance benchmark. The drawing was paused for screenshots; submitted
pixels are not substituted for a physical optical no-flicker observation.
Other devices and the earlier unresolved heavy-profile memory behavior are
not newly certified by these tests.

Focused production tests passed for allocator transaction ownership, 4.19 SG
mapping, dual-ABI admission, native owner fault paths, both reviewed staging
profiles, stock export parsing, display/parent lifecycle, GPU probe policy,
startup and DRM decoder bounds. Applicable native fixtures ran ASan/UBSan;
the parent producer test used the actual pinned Wayland headers rather than
being skipped. No full release suite or additional Ninja was started.

Final ordinary AMR left installed, with original user data and GPU preference:

```text
/srv/Pb-build/Pb/builds/cherry-heap-final-20261208/packages/miniapp-380kh054/8001237796221269.1_1_4.amr
SHA256 9ecfd0d9b0cfe02daad37b7252aa1e251b58878a661959f1113e19def30c23ce
```

Private evidence is in `cherry-heap-final-20261208/devices/CHERRY-1796668488995655329/`
and `final-checks.json`. The prior AMR remains available unchanged. Its inactive,
byte-archived expanded runtime and generated CMake objects were retired with
hash/reference inventories to maintain build-disk reserve; source, original
receipts, rollback AMRs and test evidence were not deleted. These accepted
sources are ready for the requested local `dev` merge; `main`, version and
remote/update channels remain untouched.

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
