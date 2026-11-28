# Transient Mali Provider Selection

The independent allocator's later bounded recovery change and Orange-only
qualification are in [the recovery report](ORANGE_HEAP_RECOVERY_STATUS.md).

## Scope

This change belongs to `refactor/browser-platform`, starting at `89f3673`.
It does not change the engine, g29 payload, firmware, persistent module loading,
app ID, version, input policy, resolution, or memory policy. No release or push
is implied. Existing system modules are never unloaded or replaced.

Power, devfreq and thermal remain in the reviewed power helper. The existing
platform handoff and Mali modules retain their sealed bytes. There is no extra
physical split merely to reduce KO size. The cached system allocator is already
a separate KO and now has independent admission and ownership.

## Normal Startup

1. Explicit CPU never invokes the GPU owner.
2. An existing character Mali node is borrowed, without inserting our Mali KMD.
3. With no existing GPU binding, the owner may insert the existing sealed
   power/platform/Mali bundle, after the native feature checks below.
4. Probe packaged g29 first. When it fails and no DMA-heap core/provider exists,
   an explicitly packaged allocator may be independently qualified, loaded and
   probed, then g29 is retried. No fake nodes or LD_PRELOAD ioctl emulation.
5. If g29 remains unsuccessful, fully release the owned allocator before probing
   the already measured firmware Wayland/GBM/EGL/GLES library set. Unknown library
   sets are not silently assumed compatible. Firmware libraries are not copied
   into the package or replaced on the device.
6. If no qualified GPU path passes, normal auto mode uses CPU. If a successful
   packaged probe is followed by failure before actual presentation, release
   that generation and try qualified firmware userland, then CPU. Host stop,
   controlled restart, release failure, or an already-presented session cannot
   trigger this retry. Required/diagnostic GPU mode retains its explicit contract.

The owner uses a shared 15-second userspace-probe budget, rather than giving each
candidate an independent 15 seconds. A timed-out process must actually exit
before its resources are considered free. Unknown ownership retains resources
and reports an error; it is not a license to force unload or start over.

## Native Kernel Admission

`pen-kernel-admission.h` reads the active slot container read-only. The bounded
ARM64/FIT parser in `pen-kernel-features.h` anchors its PREL32 export tables to
the running kernel's function addresses. Sorted complete tables supply exports,
including data symbols not listed in `/proc/kallsyms`. Kernel notes, when
available, must agree. No raw physical/kernel-memory reads are used.

Normal admission does **not** compare the whole boot/Image SHA against a board
allowlist. It does require:

- ARM64, exact `5.10.160`, 4 KiB pages and the existing unversioned module ABI.
- The actual sealed module's strong imports to be exported by this running
  kernel or by an earlier, independently qualified sealed bundle member.
- Reviewed mutex and DMA-BUF field-access instructions for the allocator.
- Reviewed platform/device, mutex, timer, QoS and stack-protector instructions
  and symbolic BL destinations for the owned Mali bundle.
- RK3562/Mali topology plus the existing kernel helper's MMIO, IRQ, power,
  driver-binding and platform-return checks for owned Mali, not merely a model
  name. Borrowed Mali is still tested by GBM/EGL/GLES/DMA-BUF/FB probes.

An unrelated boot-image change can pass; a relevant ABI fragment or export
change cannot. This is a reviewed feature family, **not compatibility with every
kernel that reports 5.10.160**. Unsupported/compressed/ambiguous/unreadable
evidence refuses owned insertion. It does not disable a usable borrowed driver.
The historical boot pins remain historical build/diagnostic evidence, not the
normal admission decision. Module payload, build notes, corresponding-source
and receipt hashes remain enforced.

## Reproducible Allocator Build

`chromium/scripts/build_system_heap.py` accepts explicit kernel/source-kit,
cross-toolchain and export-inspection inputs, creates fresh isolated output, and
records actual commands, config, sources, compiler and module SHA. It never
loads the module or changes the reviewed receipt pin automatically.

Current build: `/srv/chromium-build/chromium-pen/build/independent-system-heap/heap-362zxc8l`.
Module SHA256: `0c77a264547142c4f6a9f34df7b7976c02a605be7abefd1967b2309549e0cf98`.
Receipt SHA256: `2097acc4e42dadfb183b79db991042c715a6cc9457eafbdfca5d676067dd7176`.
The receipt is compile evidence only; load eligibility is a separate device
decision. Its source inventory includes notices, not just C files.

## Evidence And Limits

Focused host tests execute the production parser, owner and supervisor under
ASan/UBSan. Cases include FIT bounds, changed unrelated bytes, missing or
namespaced exports, mismatched field instructions/calls, stale live mapping,
qualified helper dependencies, denied allocator admission, delayed/failed
release, firmware-first-frame retry and exhausted candidates.

Recorded real Images pass selected-field checks: Y02-1 allocator, ordinary Y02
owned Mali, and Orange owned Mali. The generated synchronization witness was
recreated from the reviewed Image and compared byte-for-byte.

The final native owner was cross-built against the glibc 2.31 sysroot. Its SHA256
is `4abda50032222250bb5f95796ead6334b642fcefeba51d2d64252e156a7ce6e6`.
The owner, supervisor and launch-diagnostic executable passed AArch64/version
checks and actual symbol-provider checks against the 2.31 sysroot. This is not
a claim of testing a real 2.31 firmware or an assembled final AMR.

Native component tests on 2026-11-28 used the new owner, not manual insmod:

| Device | Observed kernel provider | Observed allocator | UMD/probe |
| --- | --- | --- | --- |
| Y02-1 | Borrowed system Mali | Independently admitted owned heap | Packaged g29 passed after automatic heap load |
| Y02 | Owned sealed power/platform/Mali bundle | Independently admitted owned heap | Packaged g29 passed |
| Orange | Owned sealed power/platform/Mali bundle | Independently admitted owned heap | Packaged g29 passed |
| Y07 | Borrowed system Mali | Existing system heap, unchanged | Packaged g29 passed without module insertion |

These probes check shader output, linear DMA-BUF export/map and framebuffer
registration; **they do not commit a browser picture or certify physical
scanout**. Completed trials report `gpu` followed by `released`, no new kernel
fault lines, identical original module lists/bindings/screen state, and removed
temporary device directories. Taint remained at its pre-test value; no reboot.
The installed application and user data were not changed.

Initial native staging attempts were invalid: the old ADB daemon created 0775
directories/0666 files, so production permissions correctly refused the owner
or allocator. The harness was corrected to restore qualified file modes; no
production permission check was relaxed. A Y07 census also needed its actual
`dcs-backlight` path instead of the other devices' `backlight` name. Original
failure and successful receipts remain outside Git under
`/srv/chromium-build/research/y02-1-g29-heap.uPzUBx0x/feature-owner-*/`.

The earlier independent Y02-1 heap + g29 browser trials are documented in
`Y02_1_G29_SYSTEM_HEAP.md`. They do not substitute for a new full browser trial.
This batch did not package/install an AMR or rerun the release regression suite.

No public-release acceptance, universal firmware-UMD fallback, 16/64 KiB-page
support, or performance improvement is claimed by this refactor. Source tests,
cross-built binaries and actual device outcomes must be reported separately.
