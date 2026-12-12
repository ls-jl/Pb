# Isolated 4.19 Cached System Heap

This is a removable allocator experiment, not a replacement Mali driver or a
generic permission to load on every kernel with the same release string. It
does not change the existing 5.10 allocator, ordinary provider selection, CPU
fallback or persistent firmware. Normal package assembly can explicitly include
the qualified stage with `--native-system-heap419`, alongside
`--native-system-heap`; no kernel-version-only loading permission is implied.

`pen_system_heap419.c` is a separate kernel-family port of the existing
`../pen_system_heap.c` at Pb revision `1288ef2`. Both retain the upstream Google,
Linaro and Texas Instruments notices in the source and `../UPSTREAM_NOTICE.txt`.
The allocator is GPL-2.0-only; see
`../../../driver-patches/LICENSES/GPL-2.0`. The allocation UAPI retains the Linux
syscall exception. The two exporters share `../pen_heap_limits.h` (limits),
`../pen_heap_buffer.h` (accounting, attachment setup and lifetime) and
`../pen_heap_alloc.h` (page recovery, export and ioctl transaction). All three
are compiled inputs. Each module has its own static state and DMA-BUF ops.

## Differences From 5.10

- Use 4.19's DMA SG mapping API and preserve `orig_nents` for unmap/sync. The
  4.19 core does not cache the exporter mapping: repeated same-direction maps
  hold references, and the last matching unmap retires the hardware mapping.
  Conflicting directions, reference overflow and invalid unmaps are rejected.
- Supply the old mandatory per-page map/unmap callbacks with page-index bounds.
- A failed vmap returns NULL as required by this core, not an error pointer.
- Retain cached zeroed pages, explicit CPU/DMA synchronization, bounded recovery,
  allocation accounting and FD/VMA/module ownership. There is no uncached heap,
  page pool, background worker, fake device node or allocation ioctl interposer.
- Register only `dma_heap/system`, through the real misc-device and DMA-BUF
  core. The module name is `pen_system_heap419`; the original allocator remains
  `pen_system_heap`.

## Corresponding Build Inputs

Reference source is the Rockchip Linux repository, revision
`076b562457a3a81131ae780ad8b8bf95c568af4c`:

<https://github.com/rockchip-linux/kernel/tree/076b562457a3a81131ae780ad8b8bf95c568af4c>

Snapshot URL:
<https://codeload.github.com/rockchip-linux/kernel/tar.gz/076b562457a3a81131ae780ad8b8bf95c568af4c>

The retrieved snapshot SHA256 is
`2c145b92f4ffa3050f0801c4534757d4e680dac0955c29ccc94d381b57a31e51`.
The actual firmware has no retrievable embedded config; do not describe the
reference config as the original firmware config.

For this **external module build only**, `source-abi.patch` removes Rockchip
release-callback fields absent from the measured running ABI, and restores the
debug time field from upstream Rockchip change
`a21959e6769eae29eee11ab9c38152106cfe57d5`. This is not a patch installed on the
device and is not a recipe to rebuild/replace its kernel. Actual export/callback
instructions and resident-module DWARF must independently agree with these
headers before loading. Do not change metadata or force-load a mismatch.

Reproduce in fresh private directories, with `KERNEL`, `WORK`, `PROJECT` and
`CROSS_COMPILE` explicitly set. The measured compiler was the existing Buildroot
2018.08.1 AArch64 GCC 7.3.0; host tools used GCC 12. Use six compile jobs:

```sh
patch -d "$KERNEL" -p1 --fuzz=0 < "$PROJECT/chromium/kernel-experiments/dma-heap/legacy419/source-abi.patch"
make -C "$KERNEL" O="$WORK/kernel-out" ARCH=arm64 \
  CROSS_COMPILE="$CROSS_COMPILE" HOSTCC=/usr/bin/x86_64-linux-gnu-gcc-12 \
  -j6 rockchip_linux_defconfig
"$KERNEL/scripts/config" --file "$WORK/kernel-out/.config" \
  --disable FTRACE --disable TRACING_SUPPORT \
  --disable UPROBE_EVENTS --disable TRACING_EVENTS_GPIO
make -C "$KERNEL" O="$WORK/kernel-out" ARCH=arm64 \
  CROSS_COMPILE="$CROSS_COMPILE" HOSTCC=/usr/bin/x86_64-linux-gnu-gcc-12 \
  -j6 olddefconfig modules_prepare
mkdir "$WORK/module"
cp "$PROJECT/chromium/kernel-experiments/dma-heap/legacy419/pen_system_heap419.c" \
  "$PROJECT/chromium/kernel-experiments/dma-heap/legacy419/pen_dma_heap_uapi.h" \
  "$PROJECT/chromium/kernel-experiments/dma-heap/legacy419/Makefile" "$WORK/module/"
cp "$PROJECT/chromium/kernel-experiments/dma-heap/pen_heap_limits.h" \
  "$PROJECT/chromium/kernel-experiments/dma-heap/pen_heap_buffer.h" \
  "$PROJECT/chromium/kernel-experiments/dma-heap/pen_heap_alloc.h" "$WORK/"
make -C "$KERNEL" O="$WORK/kernel-out" ARCH=arm64 \
  CROSS_COMPILE="$CROSS_COMPILE" HOSTCC=/usr/bin/x86_64-linux-gnu-gcc-12 \
  -j6 M="$WORK/module" modules
```

The measured config SHA256 is
`f415544e98f4710e1f47a76dfc20b97febbf1eec8e0abb3585dad4c2e54e194a`.
The patched DMA-BUF header SHA256 is
`42392fc99240e25cc95922d588738d126ff0175dc1cb2bca9c870ca59425ca73`.
No original Module.symvers was available. The compiler's missing-symbol-dump
warning is not an import check: inspect the resulting strong imports against
the actual stock Image export tables separately. No CRCs are fabricated.

## Load And Acceptance Boundary

The explicit 4.19.161 compile check and structure assertions are necessary, not
sufficient. Qualification also compares the resident stock module scaffold,
vermagic, complete relevant DWARF layouts and the actual running Image's
exports and DMA-BUF callback instructions. Preserve the built-in system Mali
driver. No force-unload, module metadata rewrite, init script or autoload setup
is provided.

The native GPU owner owns the new module and verifies its identity through
cleanup. It first tries packaged g29 normally; only a failed attempt with no
heap provider can trigger the selected allocator and one g29 retry. Version,
page size, actual running Image exports/notes and measured ABI fragments select
the kernel-family path, not a model name or whole-boot allowlist. This 4.19
permission applies only to the allocator, never to replacing the stock GPU KO.
Explicit CPU and working built-in heap paths do not load it. There is no boot
autoload service: the module payload persists in the package, while its runtime
instance belongs only to the browser session.

Existing heaps/providers are not replaced. Heap and DMA-BUF FDs/VMAs
pin the module; wait for consumers to finish before ordinary unload. Unknown
references remain retained, not forcibly removed. The browser treats this
allocator as owned when it loaded it, and releases it after consumers finish.
The original standalone experiment used an external actor; its receipts do not
substitute for testing the integrated owner's automatic start/stop sequence.

The input stage contains `module/pen_system_heap419.ko`, a fresh compile
`receipt.json`, independent host `kernel-abi.json`, `reference.config`,
and unmodified `COPYING`, `GPL-2.0` and `Linux-syscall-note`. For this
transition use the checkout's `build_legacy_heap.py` with the verified
snapshot, its already patched tree, reference config, compiler and archived
export evidence. The sealed pre-extraction stage is a read-only comparison
control, never a receipt for these sources. Keep the archived Image,
kernel.kallsyms, resident hci_uart.ko and original candidate-audit.json beside
exports.json. The host audit does not replace target qualification.

Host tests execute the actual allocator/ioctl and legacy mapping functions under
normal and ASan/UBSan builds. Device qualification is separate: zeroing, CPU
sync, import/re-export, failed ioctls, FD/VMA lifetimes and cold unload first;
then unchanged packaged g29 RGBA, actual Chromium/WebGL and physical-screen
observation. A native probe or a submitted framebuffer alone does not establish
that the optical flicker is fixed. See `tools/CHROMIUM_CHERRY_GPU_STATUS.md` for
the dated device results.
