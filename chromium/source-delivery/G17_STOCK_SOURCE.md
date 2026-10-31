# Stock GPU Matching Source Kit

This source-only kit matches the three stock-target development modules listed
in `SOURCE-MANIFEST.json`: `bifrost_kbase`, `pen_gpu_power` and
`pen_gpu_platform`. It is not the older `5.10.160-pen-managed` source companion.
The manifest binds actual aggregate/helper/link receipts, runtime module hashes,
replayed driver sources, patch order, configurations and every payload file.
`runtime_module_binding=unpackaged-modules` explicitly means this kit binds only
the three built kernel modules, before browser/AMR assembly. A later browser
package must match these exact module hashes; this field is not browser or
hardware acceptance. `verified-runtime-files` additionally checks packaged
copies against the same source receipts.

## Contents And Notices

If the manifest target is `g17-reset-fault`, this is a separate diagnostic
cohort, not a browser runtime or production release. It exposes a privileged
one-shot init-failure test and must not replace the normal GPU package.
Diagnostic linking requires a separate explicit opt-in; the generated rebuild
command below includes it only for that target. None of the source verification
steps invokes a reset or loads a module.

- `reference.git`: complete objects for one fixed non-Android kernel commit,
  `acdf68dc443a7c9a68be769abc6cf4d85617f283`, tree
  `b43acf827e54177453b8097668356a9ae4fa2c03`. No remote, hooks, alternates or
  lazy-fetched dependencies are required. Upstream source and its original
  per-file notices are retained, not relicensed under the browser's license.
- `chromium/driver-patches`, `driver-overlays`, `kernel-compat` and
  `driver-module`: the exact preferred sources and build definitions used by
  this candidate, including the v4 borrowed-DMA-mask restoration helper.
- `config`: original, generated Mali and generated helper configurations.
- `build-inputs`: the pinned coherent-reference and selected export lists.
  These are reference linking inputs, **not genuine stock Module.symvers**.
- `chromium/scripts`: unchanged build/inspection controllers and this exporter.
- `notices`: unchanged upstream COPYING, GPLv2 and syscall-exception texts.

Original ARM/Rockchip notices, including differing SPDX lines in devfreq, remain
unchanged. New driver/helper sources explicitly declare GPL-2.0-only. This kit
does not extend a syscall exception to another file. Root `LICENSE` covers
original project tooling, not the kernel or ARM sources. Mali userspace and
browser dependencies have separate licenses and are not included here.

No KO, Image, firmware dump, device log, user data, credentials or compiler
binary is added to the delivery payload. The fixed upstream Git snapshot may
contain the upstream project's own non-text materials with their notices.

## Verify Offline

Use Python3.12+ and Git. Check the archive/manifest SHA256 against the separately
supplied export receipt, then extract into a new directory and run:

```sh
mkdir /absolute/path/to/new-source-kit
tar --no-same-owner --same-permissions -xzf "$ARCHIVE" \
  -C /absolute/path/to/new-source-kit
cd /absolute/path/to/new-source-kit
KIT="$PWD"
python3 -B chromium/scripts/export_g17_stock_source.py verify "$KIT"
git -C reference.git fsck --full --strict
```

Verification hashes the payload, checks its modes and single-commit object
closure, and rejects binary/hardware/public-approval flags. It does not contact
a device or compile anything. A successful local export is not evidence that
the source archive has already been published or that a rebuild has passed.
Payload files use only0644/0755; verify archive integrity before extraction.
Python's `filter='data'` ignores directory modes, so a Python consumer must also
restore these validated modes rather than silently depending on its umask.

## Reproduce In New Directories

Prerequisites: Linux, make, host C compiler, bc, flex, bison, libssl development
headers, modinfo, Python pyelftools and the original Arm GNU10.3.1 toolchain.
Obtain the official archive separately:

https://developer.arm.com/-/media/Files/downloads/gnu-a/10.3-2021.07/binrel/gcc-arm-10.3-2021.07-x86_64-aarch64-none-linux-gnu.tar.xz

Its required SHA256 is
`1e33d53dea59c8de823bbdfe0798280bdcd138636c7060da9d77a97ded095a84`.
Set `GCC_ARCHIVE` and `GCC_ROOT` to the verified archive and independent extracted
tree. Controllers check their actual contents; they do not download a compiler.
Reserve at least8GiB free. Do not reuse an unknown build directory.

```sh
WORK=/absolute/path/to/new-stock-gpu-rebuild
mkdir "$WORK" "$WORK/build"
git clone --no-local "$KIT/reference.git" "$WORK/kernel"
git -C "$WORK/kernel" rev-parse HEAD HEAD^{tree}

python3 -B "$KIT/chromium/scripts/compile_g17_candidate.py" \
  --source-root "$WORK/kernel" --config "$KIT/config/original.config" \
  --gcc-root "$GCC_ROOT" --gcc-archive "$GCC_ARCHIVE" \
  --target @NATIVE_TARGET@ --build-root "$WORK/build" --jobs 6

python3 -B "$KIT/chromium/scripts/compile_g17_candidate.py" \
  --source-root "$WORK/kernel" --config "$KIT/config/original.config" \
  --gcc-root "$GCC_ROOT" --gcc-archive "$GCC_ARCHIVE" \
  --target supply-bridge --historical-config --link-helper \
  --reference-symvers "$KIT/build-inputs/reference.symvers" \
  --platform-helper --thermal-helper @DEVFREQ_HELPER_FLAG@--build-root "$WORK/build" --jobs 6
```

The first command builds the actual patched aggregate; the second links the
helpers. Neither builds/installs a replacement system kernel. Both leave the
reference source untouched. Each prints a fresh output directory and receipt.
The linker uses the preferred-source aggregate, not a proprietary replacement.

The original final-link admission also requires independently obtained stock
Image, matching live kallsyms/export evidence and the known resident scaffold
module. Those firmware/device files are intentionally **not** redistributed in
this kit. Obtain them only from an authorized matching device; do not invent,
patch or bypass that evidence. With verified local paths and the new build
receipt paths, run the unchanged linker:

```sh
python3 -B "$KIT/chromium/scripts/link_g17_stock_module.py" \
  --mali-receipt "$NATIVE_BUILD/receipt.json" \
  --helper-receipt "$HELPER_BUILD/receipt.json" \
  --kernel-image "$STOCK_IMAGE" --kernel-kallsyms "$STOCK_KALLSYMS" \
  --kernel-exports "$STOCK_EXPORTS" --stock-module "$STOCK_SCAFFOLD" \
  --reference-symvers "$KIT/build-inputs/reference.symvers" \
  --gcc-archive "$GCC_ARCHIVE" @DIAGNOSTIC_LINK_FLAG@--build-root "$WORK/build" --jobs 6
```

Compare preferred-source, configuration, function/relocation and artifact
reports with the original manifest. Do not claim byte-reproducible binaries
until an independent rebuild actually verifies them. The included reference
dump's name/namespace rows and selected structure evidence do not prove the
whole stock ABI, license classes of all exports or universal5.10.160 support.

## Delivery Boundary

This snapshot supplies the fixed base objects and matching source modifications
rather than relying solely on a third-party URL or an obsolete patch pointer.
It does not grant binary-release approval, prove full corresponding-source
distribution has occurred, or settle other userspace/patent/security conditions.
Public delivery, independent rebuild and hardware/fault/suspend/endurance gates
remain false until their separate evidence exists. Do not change those fields
to promote an untested package. No instruction here loads a module, flashes a
kernel/boot/DT, removes a stock driver, alters WPE data or accesses a phone.
