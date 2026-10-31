# Cached GEM Fallback For Heap-Less Orange

2026-10-22, baseline `7cd205d`. GPU-primary development continues. This batch
adds a real allocator fallback and verifies the production async copy wrapper;
it does not promote worker-v1 to the ordinary browser default.

## Source And Implementation

`chromium/platform/pen-cached-gem.c` uses a dedicated, non-master open of
`/dev/dri/card0`. It verifies the driver name, allocates at most4MiB with
Rockchip `CACHABLE|DMA32`, exports a close-on-exec DMA-BUF and maps the GEM
offset. Closing its private file description releases only its own handles.
No FB ID, modeset, plane, physical address, master operation or module action
is requested. Width/height, stride, page size, export size and map offsets are
bounded; failure preserves errno and closes all acquired resources.

The two wire declarations are user-space protocol definitions, not copied
kernel implementation. Build-time checks compile against the unmodified
supplied Rockchip UAPI to compare both ioctl encodings, flags, structure sizes
and every field offset. A stub exists only for the unrelated VCNT kernel type;
it is not used to check GEM layout. Reference:

- `/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`
- Revision `acdf68dc443a7c9a68be769abc6cf4d85617f283`.
- `include/uapi/drm/rockchip_drm.h` and
  `drivers/gpu/drm/rockchip/rockchip_drm_gem.c`, hashed by the probe builder.

This source reference alone does not prove a running device's kernel ABI.
The actual ioctl/copy/sync tests below provide the measured-device evidence.
No installed kernel, DTB, boot image or module has been changed.

`pen-visibility-copy.c` now tries this allocator **only when opening the
requested DMA heap returns ENOENT**. Permission, memory and I/O errors still
fail closed. Existing heaps keep their original path. The64x64 self-test may
also use cached GEM on heap-less devices. Source pins, one-job bounds, startup
and steady deadlines, READ leases and confirmed-worker-exit retirement remain
unchanged. Ordinary direct visibility and all GPU/CPU preference defaults are
unchanged; this code is reached by the explicit worker-v1 capability.

## Actual Tests

Two levels each run three repetitions per device,16 patterns per repetition:

1. GBM linear source -> unchanged isolated RGA worker -> cached GEM target;
   all pixel words and the unchanged source are checked.
2. The **actual** `pen_visibility_copy_submit/complete/end/destroy` wrapper,
   with the same owned source. It executes its real startup self-test and
   asynchronous READ lease. Orange uses the missing-heap GEM fallback; Y07
   keeps DMA heaps. No host framebuffer or input authority is involved.

Each row checks opaque/transparent data, worker Mali absence and lease END.
Both levels cover64x64,960x266,266x960 and568x1210. The integrity oracle is
excluded from the timed production row-reduction loop.

Final production-wrapper medians (12 rows per size, including each shape's
first self-test/copy in the IPC measurement):

| Size | Orange copy/lease-ready | Orange scan | Y07 copy/lease-ready | Y07 scan |
| --- | ---: | ---: | ---: | ---: |
| 960x266 | 4.947ms | 1.333ms | 4.865ms | 1.318ms |
| 266x960 | 4.981ms | 1.430ms | 4.922ms | 1.344ms |
| 568x1210 | 8.525ms | 3.673ms | 8.426ms | 3.640ms |

The preceding GBM-only mapping screen measured about10.5/11.1/28.1ms for
those scans. This demonstrates a faster component, not a browser FPS or input
latency acceptance. Total visibility decisions still include source binding,
snapshot freshness, IPC, synchronization and scheduling.

All four receipts report restored=true: same host PID/birth, boot, taint and
crash marker; original DRM state/clients; zero RGA buffers/requests; no new
recognized kernel faults; no owned processes; GPU suspended/0. Orange's
original modules and foreign PenChat remain untouched. WPE and user data are
not installed over, migrated, cleared or modified.

## Evidence

Root `/srv/wpe-build/chromium-pen/diagnostics/`:

| Receipt | SHA256 |
| --- | --- |
| `cached-gem-orange-20261022-a/receipt.json` | `6e3f64e5ae4bbd895764f6f0b1e435a48d3ce2cf16af9401462afea8036a9abe` |
| `cached-gem-y07-20261022-a/receipt.json` | `4d08a165cbc190bff87b39ed5f4c5c5dd96cfe53e30eefc662944227663bba34` |
| `visibility-gem-orange-20261022-a/receipt.json` | `60dd4c5832e88f52bdaefd29c1e95e0b78bfcce6b004c83a700938016fdcbbd7` |
| `visibility-gem-y07-20261022-a/receipt.json` | `502024189b1a019b0cc993b4c0c54d54e753fb40b07ac5a9be819a480131ab25` |

Final probe bundle `build/gbm-copy-probe-0387762b77eff064`:

- `visibility-probe`: `4e636c08f1f143e13ce45c65f79e63870b2348758ee49e8a23fd3dfe5ab0e500`.
- Manifest: `038098d4546007442c61a113f01ecdd8285977b01b8edcc805efe3140db7be3b`.
- Fresh worker build `copy-worker-7730b65f6bcd02e3` retains executable bytes
  `5da5b5d834926822094a605c8284f570f22f89c441e5bd79f65b6fb5f9632068`;
  builder inputs are revalidated, not patched into an old receipt.

The actual cooperative backend is rebuilt at
`/srv/wpe-build/chromium-pen/platform-cached-gem-20261022-a`:

- `pen-backend.so`: `3bdab524ae1634d125af063f367e659960ba40edf45210207cbcb547b440acf7`.
- `platform-inputs.json`: `125a6ba4f6d686f86dd70013c355f3e0c7abd4d1f1494c838a53129eba106768`.
- Four ARM64 ELFs pass `GLIBC<=2.36/GLIBCXX<=3.4.29`; this check alone does
  not prove dynamic closure or physical presentation.

Full `npm test` passes, including the actual allocator/visibility lease
ASan/UBSan tests and seven collector tests. Final log
`logs/cached-gem-host-tests-20261022-a.log` has SHA256
`c556fe4557aa19b29dbf6ce7db0b1dd660f1fff58d9f2cf1a294f5f888bc9bd0`.
`npm run check` exits0 with the existing cnpm recommendation and Node
deprecation advisories. The allocator tests exercise failed open/version/create/
export/stat/offset/map, invalid dimensions/pages, interrupted create and cleanup;
the real wrapper tests additionally cover missing-only fallback and preserving
GEM objects while worker retirement remains unconfirmed.

## Remaining Delivery Gate

Next assemble a source-bound explicit-worker test runtime with this backend,
then compare actual cooperative MiniApp/input/menu behavior and active-frame
performance on Orange and Y07. Do not repeat allocation-only experiments in
place of that integration. Never overwrite a live mapped library or adopt an
old canonical runtime by changing its manifest. Retain rollback packages and
the current direct default until measured browser acceptance.

No new AMR is installed in this batch. Full browser, physical scanout, sustained
media, all-SKU input and public/security gates remain open. The existing RGA
binary's source/license gate remains independent from the conditionally
redistributable Mali driver; this test grants no new redistribution rights.

## Actual MiniApp Integration Follow-Up

The next batch assembles new immutable, source/notice-bound runtimes from the
same completed d7ec engine and3bd backend; it does not edit an installed library:

- Direct: `runtimes/pen-m150-d7ec285a10cc-48f3bf31a15db02b`.
- Explicit worker: `runtimes/pen-m150-d7ec285a10cc-f2ac77e685b62745`.

All693 common payloads are byte-identical. Only the worker executable, private
RGA library, header license and capability marker are added. A fresh upstream
notice audit again binds274 components/282 original notices; assembly verifies
the actual ARM64/static dependency closure. No new Ninja/engine experiment is
needed. Both packages use the existing native supervisor, scoped Mali,
official-API direct MPP/encoder and existing-device-only GPU policy; no KO,
WPE engine, external runtime fallback or `run.sh` enters the test8450 AMR.

One fresh worker UI package (`0908ff24c6a60a824c41f5b91357768a8a190c483ad58fa6dd4f13fbde1854c9`)
completes the real four-direction/chrome matrix on **both** measured devices:

| Device | Native ready | 90 ready | 180 ready | 270 ready |
| --- | ---: | ---: | ---: | ---: |
| Y07 | 2.053s | 2.363s | 2.096s | 1.810s |
| Orange | 3.888s | 3.207s | 3.890s | 3.551s |

These are per-session collector observations, not a matched cold-start benchmark.
Actual retained-buffer corner/circle pixels, progressing WebGL, live scoped
Mali maps, trusted corner/multitouch, fixture-seeded eight Tabs, menu mutual
exclusion, settings/appearance/theme/language and menu dismissal checks pass
the actor's stated scope. This does not renew natural Chinese/range/composition
IME, all settings semantics, media or control-center acceptance.

Orange's actual browser stderr additionally reports
`allocator=cached-gem width=480 height=960`, the64x64 probe and
`selftest=passed bytes=1843200`; it is not merely running the private BO probe.
`native-active-copy.log` retains that positive observation. No all-session
zero-failure counter or complete input-latency claim is inferred from it.
Both actors finish restored=true with test8450 removed, old MiniApp identity,
unchanged crash/taint state and retained-module guard verified. Original
Orange modules are not unloaded. The earlier unexpected Home interruption
does not recur in this matrix; its general cause is not declared solved.

Two-SKU receipts under `diagnostics/`:

- `cached-gem-ui-y07-20261022-a/receipt.json`:
  `ab322ac813c16a2f410dfbd7094826dc0f431fa9dc193e1b4d792e56289765c1`.
- `cached-gem-ui-orange-20261022-a/receipt.json`:
  `8c8e7443b451fded4c4e3bc5e45ae218a311ead1c9c7c605f26667a5bfaf13db`.

### Performance Boundary

The same-backend direct Orange dense control aborts at the unchanged80MiB
system-headroom guard, before collecting a valid active sample. Its receipt
`cached-gem-dense-direct-orange-20261022-a/receipt.json` remains failed, SHA256
`aa8a74e1f736ac4e8377007f1a7536d19dda64354ddc5f48e6eabf34d0294a5a`.
Do not run a candidate against this invalid control or count early termination
as reduced memory use. After orderly browser shutdown, MiniApp3045 still has
about380MiB PSS plus387MiB SwapPss, and system SwapFree is0. The private
`post-stop-miniapp-smaps.txt` records large anonymous and DRM mappings; it
does not establish their allocation owner or whether repeated browser tests
contributed to framework retention. No foreign process is killed, framework
restarted, system cache dropped or memory threshold lowered to obtain a pass.
Y07 has substantially more current headroom; its separate matched dense
comparison retains the same workload and thresholds, never compares across SKUs.

Full host regression is renewed successfully in
`logs/cached-gem-integration-host-tests-20261022-a.log`, SHA256
`e415c633cc8f5296ec386555dcff78c6650cff4852d4f8fbd6d5555501220bc2`.
Public archive inspection still correctly refuses scoped/platform/full-source/
security promotion. The current direct default and WPE8449 remain unchanged.

Three completed baseline package trees relocate byte/mode/link-identically to
the spare home archive filesystem, preserving original paths by directory links;
380,392,066 logical bytes move, none of the archives is deleted. New completed
AMRs/receipts also persist there. Falcon scratch stays under an explicit owned
tmpfs root and expanded assets/native libraries are verified against the sealed
AMR before pruning. Source, SDK, active build, LFS and rollbacks are preserved.
These storage operations are not device acceptance or runtime fallback paths.

### Y07 Matched Dense Result: Not Promoted

Y07 completes direct then worker, each with three untraced20s windows in native
and rotate90, plus the remaining orientation checks and orderly Home. The
same480-card/96-image workload, engine, backend, helper flags and raw readers
are retained. The candidate worker stays present in every active sample;
the direct control has none. This is one fixed-order warm screen, not three
independent cold pairs or trusted physical-scroll latency.

| Layout / metric | Direct | Worker |
| --- | ---: | ---: |
| Native page FPS | 28.684 | 28.630 |
| Native page P95 | 50.8ms | 50.9ms |
| Native KMS P95 | 67.549ms | 67.521ms |
| Native stable PSS+SwapPss | 313.74MiB | 314.02MiB |
| Landscape page FPS | 29.383 | 29.280 |
| Landscape page P95 | 34.5ms | 50.5ms |
| Landscape KMS P95 | 51.150ms | 67.518ms |
| Landscape stable PSS+SwapPss | 303.76MiB | 304.36MiB |

Landscape page P95 regresses46.38% and KMS P95 regresses32.00%, beyond the
unchanged5% gate. Both layouts also miss the separately recorded50ms absolute
page/KMS-tail requirement. Preserve `passed=false`,
`all_frame_gates_passed=false`, `default_promoted=false`. Similar FPS and the
faster offscreen component do not override these failures. Stop further
promotion repeats rather than search for a favorable sample. PSS does not fully
account for the driver's private DMA-BUF allocation; no memory-saving claim.

Private root `diagnostics/cached-gem-integration-20261022-a`:

- `dense-comparison-y07.json`:
  `3c5c9d87e41feeb1e293479a8c9563c90f3b4fad24b0a1230b0e1dbe01258178`.
- `integration-binding.json` (693 identical common payloads, five portable
  packages and two actual UI receipts):
  `f28b360aa5f0833874af85f17e12cc71317fa7c4a10d00e29477a262ad18e8db`.
- `cached-gem-dense-direct-y07-20261022-a/receipt.json` under `diagnostics/`:
  `b1a65bd4258512e682140230ec3b6b167494e5f0fa013a03002ecb418f23a93d`.
- Corresponding worker receipt:
  `1729298ab7893648fd16a1b34d310fb54159173c2a1811480f0b9e93077265eb`.

The actual package archives and both manifest bindings persist under
`/home/ls-jl/dictpen/chromium-artifact-archives/cached-gem-*-20261022-a/`.
Three first-stage and two Y07 expanded assets/native trees are verified before
pruning3,008,710,396 logical bytes. Another632,142,656 bytes of temporary AMR
duplicates are compared with those persistent archives before removal; no
completed archive, source, SDK, rollback or user data is lost.

Final independent reads find no owned browser/Weston/supervisor/worker, no ADB
forward, unchanged MiniApp273/3045, original Orange modules/foreign process and
both GPUs suspended/0. Temporary wake executables are removed. Y07's two
post-stop parent PSS+SwapPss snapshots are349.39 and345.72MiB; this pair does not
show large parent growth, but cannot rule out longer-term framework retention
or explain Orange's much larger footprint.

Next investigate the active-frame tail with bounded scheduling/admission
evidence rather than changing synchronization or repeating allocation probes.
Orange needs memory attribution/a known safe starting state before another
heavy control. Complete input latency, sustained media, SDK IME and public
acceptance remain open; the full adaptation goal is not complete.
