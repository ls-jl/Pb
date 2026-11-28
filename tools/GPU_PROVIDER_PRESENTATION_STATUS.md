# Installed GPU Provider Presentation Trial

Orange's subsequent allocator fix and separately bound replacement package are
recorded in [bounded heap recovery](ORANGE_HEAP_RECOVERY_STATUS.md). The results
and allocation warning below remain the preceding package's historical record.
The subsequent [three-device regression and memory investigation](Y02_1_GAME_MEMORY_INVESTIGATION.md)
has its own package hashes and limits; it does not rewrite this trial.

## Build And Scope

2026-11-28, `refactor/browser-platform`, implementation `a61a533`.
Application remains `8001237796221269`, version `1.0.13`; no release, main merge,
push or server publication. Original firmware, boot, DT and system libraries
are not modified. Existing application data is preserved by same-ID updates.

The updated owner/supervisor are assembled with the unchanged, source-qualified
Chromium engine and cooperative platform. The restored build view reconstructs
the fixed patch files and identical authoritative overlay in a new private
mount namespace; it does not rewrite old receipts or original build/source trees.
Patch replay, overlay, engine hashes, licensing, runtime dependency checks,
glibc 2.31 provider checks, JSAPI and content-bound AMR admission pass.

| Package | SHA256 |
| --- | --- |
| Ordinary, installed after testing | `14ae9e4dcb59963d4df287284078047c38de66d8d23f64a813a12eb7c4a343ca` |
| Temporary capture/CDP test | `fa913b7d6284abbbcfe63f1885069c9a46524987dd9de627d787b97cb84443ad` |

Both packages are offline hardware-test builds, without log-upload credentials.
The ordinary package has native touch, no diagnostic port/capture or time limit.
The temporary package uses a separate diagnostic Profile and is not left as the
final installed app. No user Cookie, Profile or GPU preference is edited.

## Method

Actual installed MiniApp `frame` starts the native supervisor and production
cooperative Weston backend. The framework stays running. Module insertion is
performed by the new owner, not manual insmod. No alternate foreground backend,
exclusive modeset or fabricated host-input permission is used.

On each device, loopback-only fixtures run a 20-second dense page with 480
decoded images, then a 20-second mixed WebGL/Canvas2D workload. Within each,
seven seconds of completed DRM commits are recorded. After rendering settles,
the source-bound capture helper leases the actual committed framebuffer and
checks known page/WebGL pixels with current toolbar inset and output rotation.
These are retained DRM images, not CDP screenshots. The WebGL readback check is
separate and does not replace scanout checks.

GPU identity must report g29, with actual Mali mappings only in Weston/GPU,
not Browser/Renderer/Zygote/services. Test processes then exit normally via Home;
the ordinary AMR is installed, started for its own presented first frame and
closed. Previous screen sleep state is restored. Original user-data files are
hashed across each install before launching; only the newly created test Profile
is deleted afterward.

## Results

| Device | Page pixels / WebGL pixels | Ordinary first frame | Ownership / cleanup |
| --- | --- | --- | --- |
| Y02-1 | Passed / passed | Passed, GPU | System Mali retained; owned allocator released; plane 75 free |
| Y02 | Passed / passed | Passed, GPU | Owned Mali bundle and allocator released; plane 75 free |
| Orange | Passed / passed; allocation warning | Passed, GPU | Owned Mali bundle and allocator released; plane 75 free |
| Y07 | Passed / passed | Passed, GPU | System Mali/heap retained; no owned KO insertion; plane 75 free |

Y02-1 has no new kernel faults or allocation warnings, unchanged system modules,
boot session and Mali binding. The native implementation is no longer qualified
only by a probe: actual browser pages and GPU content reach committed scanout.
Ordinary Y02 and Y07 likewise have no new allocation warnings or kernel faults.
All four leave the ordinary package installed, the browser closed and their
original screen-power state restored. System module lists, Mali bindings and
MiniApp identities remain unchanged.
The final independent check verifies all 1,014 declared runtime files on every
device. Installed JSAPI code/data/symbols match the admitted package, allowing
only the validated framework SONAME/RUNPATH rewrite. All four owned planes are
free, no browser/owner/probe process remains, and temporary test Profiles and
device directories are removed. The completion receipts are in `final-checks/`
under the private evidence root.

Orange is **not an all-clear memory result**. During the capture-package startup,
one order-0 `GFP_HIGHUSER|__GFP_NORETRY|__GFP_ZERO` allocation returned unavailable
inside the independent heap's ioctl. Its `warn_alloc` stack was initially caught
by the collector's generic `Call trace` rejection. The preserved context shows
an allocation warning, not GPU MMU fault, Oops or kernel panic; kernel taint did
not change. The memory dump reports about 18 MiB free RAM, reclaimable page cache
and roughly 469 MiB free swap at that moment. Both subsequent page/WebGL pixel
windows complete, as does the ordinary package's GPU first frame. No warning is
deleted or hidden: this remains a low-memory allocator follow-up, not accepted
memory-stress/endurance behavior. A separate post-check completes cleanup and
confirms the bound ordinary session's presented/released generation.

## Failed Controls And Limits

The initial helper-server attempt stopped when its detached ADB shell ended;
it failed before app installation. Keeping its owned ADB session open fixed the
harness without changing browser code. Another Y02-1 trial passed both pixel
checks but its collector misclassified a flattened GPU-process command line as
Browser. The repository's existing role parser resolves that format; the next
complete trial confirms the correct per-process mappings. Failures remain in
private evidence rather than being overwritten.

The fixture intentionally caps updates at 30 Hz. This batch does not establish
uncapped throughput, Poki performance, all rotations, touch/IME/media regression,
optical absence of tearing, 2.31 real-firmware acceptance or public-release safety.
Development no-sandbox constraints remain unchanged.

Private packages, receipts, PNGs, per-run diagnostics and controller scripts:
`/srv/chromium-build/chromium-pen/observations/provider-install.or2TL4mu/`.
No device logs, screenshots, credentials or binary payloads are committed.
