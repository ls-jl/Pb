# Experimental Removable System DMA Heap

This is a **removable development allocator**, not public-release acceptance.
It addresses a measured prerequisite of the pinned g29 G52 driver: some firmware lacks
`/dev/dma_heap/system[-uncached]`, and GBM fails before opening Mali. It does not
establish that g29 is otherwise compatible, correct or faster.

The source implements a real cached system allocator, the standard allocation
ioctl and exported DMA-BUF operations. It is not a fake node, userspace ioctl
interposer, mixed vendor stack or permanent kernel change. Only `system` is
implemented; it must not be advertised as uncached, protected or contiguous.
An explicitly assembled development runtime can carry it. The native owner
automatically considers it only after packaged g29 fails with no existing heap
provider. It has independent kernel-feature admission, including when the Mali
kernel driver is borrowed. Merely carrying the file does not authorize loading.

## Source And Ownership

Mapping and CPU synchronization follow the matching GPL kernel's
`drivers/dma-buf/heaps/system_heap.c` and allocation UAPI from
`drivers/dma-buf/dma-heap.c`, revision
`acdf68dc443a7c9a68be769abc6cf4d85617f283`. Original Google, Linaro and TI
attribution is retained in the source. The corresponding source snapshot is
already supplied by the existing GPU source kit; do not relicense this code
under the browser license. New files are GPL-2.0-only.
The two original upstream notice blocks are also retained verbatim in
`UPSTREAM_NOTICE.txt`. GPLv2's original text is supplied by the kernel source
kit and `../../driver-patches/LICENSES/GPL-2.0`.

The limits, buffer lifetime/accounting and allocation transaction are compiled
from `pen_heap_limits.h`, `pen_heap_buffer.h` and `pen_heap_alloc.h` respectively.
These GPL sources are shared with the separate 4.19 exporter, not linked across
modules. Each exporter retains its own mapping callbacks, DMA-BUF ops, ABI
checks and static state. A change to any shared header needs two new builds
and reviewed source bindings; neither prior receipt covers the extraction.

Heap FDs and exported DMA-BUFs pin the module. VMAs retain the DMA-BUF file via
the core; attachments use private SG tables and the core's cached-map lifetime.
Cached zeroed pages receive normal DMA map/sync/unmap operations. No uncached
CPU aliases are introduced. There are no page pools, deferred free workers or
shrinker registrations to outlive module unload. Buffers are limited to 64 MiB,
with 128 MiB total charged before allocation; all failure paths return the charge.
These allocator safety limits are not a browser heap/memory-policy change.

The FD is installed only after the output ioctl structure has been copied.
Interrupted/failed allocation and failed output copies release every page,
DMA-BUF and reserved FD. Unknown live attachment/vmap state is quarantined and
pins the module instead of freeing possibly live DMA memory; this is an error,
not successful cleanup. Never force unload.

## Bounded Page Recovery

The page path retains the VM's `__GFP_NORETRY` limited direct reclaim and zeroing,
without escalating to the OOM killer. Background kswapd alone was insufficient
in the Orange test and is not used as a replacement for direct reclaim.
When an attempt fails, only that transaction's unexported pages
are returned to the VM; its byte charge remains reserved until completion.
It waits killably for 4/8/16ms and retries the buffer at most three times. One
64ms monotonic recovery deadline covers all pages and retries; it is not renewed
per page. An overdue wakeup cannot start another attempt. Only one request may
recover at once; another failing request returns ENOMEM instead of queueing.

This bounds new recovery work, not the duration of an already running kernel
reclaim pass, scheduling, metadata allocation or the complete ioctl. A pass can
overrun the deadline, but its result is checked and no further attempt starts.
No scanout/live DMA-BUF,
attachment, cache owned by another subsystem, or system setting is reclaimed by
this module. The standard VM decides which file/cache pages it may recover.
There are no persistent pools or workers that complicate unload.

Speculative attempts avoid repetitive VM stack dumps, but all recovery requests,
retries, successes, failures, cancellations, deadlines and busy refusals remain
in read-only `recovery_stats`. Recovered attempts and final failures emit bounded
structured kernel messages with buffer bytes, retry count and elapsed time;
final failures also report progress and reason. Tests must check counters and
real ENOMEM returns, not claim a fix merely because a warning disappeared.

## Required Gates Before Device Loading

- Bind source, original config, toolchain and actual exports to the selected
  stock kernel image and its live identity. Presence in kallsyms alone is not
  export/ABI proof. The compile-time callback offsets reflect measured Y02
  values, not a claim of compatibility with every 5.10.160 kernel.
- Build independently, without rewriting CRCs, vermagic or module metadata;
  verify every import and the module scaffold against the matching target.
- Ensure no existing DMA-heap core/provider, no existing system heap node and
  no unrelated consumer. A kernel with CONFIG_DMABUF_HEAPS enabled is rejected
  at compile time. Do not replace Y07's real built-in heaps.
- Cover zeroing, overflow/invalid ioctl, allocation failure, output EFAULT,
  concurrent budget accounting, mmap offsets, fork/FD/VMA/module lifetime,
  CPU sync, import/export and release before testing g29. No browser or
  presentation acceptance follows from a successful allocation.
- Only after allocator gates, run the pinned known-RGBA g13/g29 native controls
  in isolation. Faults, cache errors or unreleasable resources reject the
  candidate. Browser and performance promotion remain separate, per-SKU gates.

There is no persistent install/autoload command. Normal startup uses the native
owner's transient load and verified release, not an init script. Exact module
payload and corresponding-source pins remain mandatory. Kernel version alone
is insufficient: actual exports, selected DMA-BUF/mutex ABI instructions and
running-kernel identity must match. An unrelated Image change is not a rejection
by whole-boot hash. No boot, device tree or system library is modified. Endurance,
suspend and public-release acceptance remain separate from component evidence.

## Reproduce A Compile-Only Candidate

Use a fresh directory, the existing verified corresponding-source kit and its
original config, plus the verified Arm GNU 10.3.1 toolchain described by that
kit. Do not use another device's Module.symvers as stock ABI evidence.

```sh
git clone --no-local "$KIT/reference.git" "$WORK/kernel"
git -C "$WORK/kernel" rev-parse HEAD
mkdir -p "$WORK/kernel-out" "$WORK/module"
cp "$KIT/config/original.config" "$WORK/kernel-out/.config"
cp "$PROJECT/chromium/kernel-experiments/dma-heap/"*.c "$WORK/module/"
cp "$PROJECT/chromium/kernel-experiments/dma-heap/"*.h "$WORK/module/"
cp "$PROJECT/chromium/kernel-experiments/dma-heap/Makefile" "$WORK/module/"
make -C "$WORK/kernel" O="$WORK/kernel-out" ARCH=arm64 \
  CROSS_COMPILE="$GCC_ROOT/bin/aarch64-none-linux-gnu-" \
  HOSTCC=/usr/bin/x86_64-linux-gnu-gcc-12 -j6 olddefconfig modules_prepare
make -C "$WORK/kernel" O="$WORK/kernel-out" ARCH=arm64 \
  CROSS_COMPILE="$GCC_ROOT/bin/aarch64-none-linux-gnu-" \
  HOSTCC=/usr/bin/x86_64-linux-gnu-gcc-12 -j6 M="$WORK/module" \
  KBUILD_EXTRA_SYMBOLS="$KIT/build-inputs/reference.symvers" modules
```

The reference export list permits compile/link inspection only. Actual stock
exports, callback layouts, module scaffold and a bounded resource-ownership
actor must be checked separately before any device trial. No vermagic/CRC or
module metadata is rewritten. Assembly additionally requires a reviewed receipt
matching the current source inventory and module hash; an arbitrary locally
compiled file is not accepted by the owner.

For the shared-source transition, the checkout's `build_system_heap.py`
also requires `--baseline` (the sealed pre-extraction stage) and accepts
`--jobs 2`. Keep the archived Image and kallsyms.txt next to the original
export inspection. A separate host audit must reproduce the exports and the
entire original 5.10 module. Keep the resulting kernel-abi.json beside the
new receipt.json. Neither file is a live kernel identity check or permission
to load the module.

## Recorded Development Qualification

The v4 source build's allocator-only Y02 test passes CPU zeroing/pattern checks,
16 output-EFAULT allocations, offset/bounds mapping, DRM PRIME import/re-export
and framebuffer registration without a plane commit. Unload is correctly
refused with heap/buffer FDs, a mapping after FD close, and a child-only mapping.
After release, charged bytes/refcount return to zero and ordinary unload works.
Both host tests execute actual source arithmetic/allocation/ioctl/mmap/vmap
functions, with normal and ASan/UBSan runs. They do not model the DMA hardware.

A separate ordinary g13 native-owner control followed by the pinned g29 native
probe also passes on Y02 with this temporary allocator. EGL 1.5/GLES 3.2, known
RGBA output, linear export/map and framebuffer registration pass; the missing
`large_page_conf` warning remains. Every owned module and temporary file was
removed, boot and display state were unchanged, and the guard saw no new fault.
This is limited **native component** evidence, not an open load authorization,
Chromium/WebGL correctness, FPS improvement, endurance/suspend acceptance or a
normal-package promotion. The preceding false gates remain false for those
broader scopes. See `tools/CHROMIUM_POKI_PERFORMANCE_FIX_STATUS.md` for evidence
boundaries. The published source also includes subsequent documentation/notice
additions; do not reuse a receipt whose exact source inventory no longer matches.

Subsequent Y02-1 trials retained the system g17 kernel driver and loaded only this
allocator. Packaged g29 passed the native probe and two fresh Chromium/Weston
WebGL/dense-page windows. This does not imply cross-firmware acceptance. The
automatic feature-matched owner is a later change and requires its own device
verification; see `tools/GPU_PROVIDER_SELECTION.md` for current boundaries.
