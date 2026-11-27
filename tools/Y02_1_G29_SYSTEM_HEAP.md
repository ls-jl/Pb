# Y02-1: Borrowed Stock Mali With an Independent System Heap

## Scope

2026-11-28, `refactor/browser-platform`: a device-local feasibility trial,
not a driver-default change, release or automatic module-admission expansion.
The existing firmware-g13 compatibility route and installed application remain
unchanged. No base kernel, boot, device tree, system library or user profile
was replaced. Other devices were not tested in this batch.

The measured board is RK3562 Y02-1 V0, with stock Linux 5.10.160 build 21
and an already-bound, built-in Mali g17p0 kernel driver (UK 11.37). The device
has no native system DMA heap. Its original userspace library is g13p0;
the isolated candidate is the project's pinned, unchanged g29p1 GLES binary.

## Admission and Build Evidence

- Read the active boot partition without writing it. Verify its FIT kernel
  payload hash and bind the extracted Image to the live kernel GNU note.
- Derive actual kernel exports from the Image and live function anchors:
  8,714 exports, with 7,871 function anchors. All 35 allocator imports exist
  in the validated export tables and require no additional namespace.
- Compare the compiled module scaffold, entry/exit relocations and vermagic
  with a resident stock module. Review the stock DMA-BUF callback instructions,
  structure accesses, 4 KiB mapping semantics and mutex initialization against
  the allocator's compiled assumptions. This is targeted ABI evidence, not
  proof that every 5.10.160 firmware has an interchangeable ABI.
- Rebuild the unmodified allocator from its existing GPL sources in a new
  output directory, with six compile jobs and strict modpost. Its SHA256 is
  `0c77a264547142c4f6a9f34df7b7976c02a605be7abefd1967b2309549e0cf98`,
  matching the previously reviewed component. The source notices remain intact.
- Rebuild current-source GPU helpers and the allocator probe. The actual
  allocator arithmetic and allocation/FD-transaction host tests pass in both
  normal and ASan/UBSan builds; these are not in-kernel sanitizer results.

The normal boot admission table was not extended. A private, exact-device
trial owns the independent allocator while continuing to borrow the stock
Mali driver; it never unloads or rebinds that driver.

## Native A/B Result

| Configuration, same boot and stock Mali driver | Result |
| --- | --- |
| Original firmware g13, no additional heap | Known-RGBA shader, linear buffer, DMA-BUF and framebuffer-registration probe passes. |
| Pinned g29, no additional heap | Fails at `gbm_create_device` with `ENOENT`, probe exit 11. |
| Independent allocator only | Eight CPU-pattern rounds, sixteen output-EFAULT rounds, mapping and DRM PRIME import/re-export pass; no plane is committed by this helper. |
| Pinned g29 plus independent allocator | EGL 1.5, GLES 3.2 and Mali-G52; known-RGBA shader, linear export/mapping, DRM import and framebuffer registration pass. |

The g29 probe reports the absent optional `large_page_conf` module parameter;
that warning did not prevent the measured native or browser paths. It must
not be represented as proof that all optional driver features are present.
Probe framebuffer registration alone is not a presentation result.

## Browser Presentation Trial

The runtime comes from an existing package that passes the current-source
standalone launch contract before device mutation. It is unpacked into a
disposable directory, not installed. Chromium retains the same engine ELF;
each run uses a fresh private profile. No user tabs, cookies or account data
are opened by the test.

For visible, isolated output, a private backend is built from the current
platform sources with the existing research overlay selector. It occupies
and releases one free overlay without altering the system primary plane or
its buffers. The normal backend is not replaced. The existing process-local
legacy-DRM-query guard is retained in the private test. No software GL is
accepted; GPU identity, process maps and leased scanout pixels are checked
separately from JavaScript frame counts.

The first browser attempt is not an accepted result: its controller still
expected an 80-pixel toolbar, while the current default capsule occupies
42 pixels on this panel. That attempt also recorded one order-0 allocator
page-allocation failure with swap exhausted, although Chromium continued
presenting. Preserve that low-memory observation; it is not a kernel panic,
and later successful short trials do not establish low-memory robustness.
Its cleanup also assumed devtmpfs would leave the heap parent directory;
the allocator was already unloaded, but the missing directory prevented the
runner from recording complete cleanup. The screen was restored explicitly.

The corrected controller checks current-source content heights and the
corresponding scanout inset, saves raw results before assertions, and accepts
an already-removed heap parent at teardown. It keeps GPU faults and allocation
failures as separate evidence. It does not change allocator flags, limits,
driver bytes, rendering quality, refresh policy or production code.

Two subsequent independent allocator loads and fresh browser sessions pass:

| Session / workload | Page updates/s | Completed DRM commits/s | Page interval P95 | Retained scanout checks |
| --- | ---: | ---: | ---: | --- |
| Round 2, mixed WebGL, 20 s | 30.046 | 30.104 | 33.8 ms | Expected WebGL pixel passes. |
| Round 2, dense scroll, 20 s | 29.729 | 29.714 | 33.9 ms | Six decoded-image/header samples pass. |
| Round 3, mixed WebGL, 20 s | 30.046 | 30.104 | 33.8 ms | Expected WebGL pixel passes. |
| Round 3, dense scroll, 20 s | 29.825 | 29.883 | 33.9 ms | Five decoded-image/header samples pass. |

DRM commit timing is sampled separately for approximately nine seconds within
each active workload. Current capsule geometry gives a 280 x 894 viewport
inside the 280 x 936 scanout. These are fresh process/profile/module loads,
not a claim of flushed system caches or optical measurement. Both accepted
sessions have continuous kernel-log windows without new GPU faults, scheduler
timeouts, allocation failures or kernel trace headers. Process maps show the
pinned g29 only in Weston and the Chromium GPU process, not Browser or Renderer.
Allocator charge sampled during presentation is 4,325,376 bytes; this excludes
other GPU and browser allocations and is not a total-memory comparison.

Both runs stop their owned processes, disable the owned plane and unload the
allocator after its references and allocated bytes return to zero. Final
verification confirms the same stock boot hash, boot session, Mali binding
and device identity, unchanged firmware libraries and installed runtime hashes,
no local forwarding or temporary trial directories, and restored screen sleep.
The original firmware-g13 native RGBA/linear-buffer probe passes again after
the g29 trials without the independent heap. No AMR was installed.

Final per-run results and cleanup receipts are recorded in the private evidence
root below. This is a short rendering/ownership qualification, not gameplay,
media, suspend, long-run, physical-touch or cross-firmware acceptance. The
fixture caps updates at 30 Hz, so its result cannot establish parity with or
superiority over another driver under uncapped load.

## Evidence and Integration Boundary

Private evidence:
`/srv/chromium-build/research/y02-1-g29-heap.uPzUBx0x/`.
It contains the firmware/export audit, new build receipts, native A/B results,
private test sources, per-run GPU/process maps, DRM traces, retained PNGs and
kernel deltas. Firmware, logs and binary payloads are not committed to Git.

Only the owned allocator may be unloaded, and only after its consumers exit,
allocated bytes reach zero and module references drain. Never force unload.
The out-of-tree load sets the expected Linux taint bit 12; unloading does not
clear this in-memory flag. No reboot is performed to hide or clear it.

Production integration remains separate: add an independently owned allocator
route for qualified borrowed-Mali firmware, bind its admission and receipts
to the actual source/ABI and session, and retain the working firmware-g13/CPU
fallback. A missing heap alone must not authorize a KO. No new package,
version, default policy, installation or publication is implied by this trial.

Conclusion: the measured Y02-1 can use the unchanged g29 userspace with its
original Mali kernel driver when a qualified independent system allocator is
temporarily supplied. It is not necessary to replace that kernel driver for
these measured paths. Low-memory allocation behavior, suspend/endurance,
uncapped performance and normal-supervisor integration remain unaccepted.
