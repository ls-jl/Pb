# G17 Coherent Kernel And Module Link

2026-10-20, based on browser repository `5a9f3c2`. Follow-up to
`CHROMIUM_G17_MANAGED_OPP_STATUS.md`. This closes a **build/link** gap, not a
hardware gate. No device write, load/unload, flash, browser package or user-data
change occurred. Full adaptation remains active.

## Build Implementation

`chromium/scripts/build_g17_kernel_candidate.py` requires the clean non-Android
revision `acdf68dc443a7c9a68be769abc6cf4d85617f283`, the inventoried config and
the completely verified GCC10.3.1 archive/tree. It archives that revision into
a new private source directory, safely extracts it and replays kernel0001-0004
plus driver0001-0011. Original trees/configs remain unchanged.

Diffconfig confirms only two final config changes: Mali becomes a module and
LOCALVERSION becomes `-pen-managed`. Actual `Image modules` builds with six
jobs and normal serialized vmlinux link, source-commit timestamp and fixed build
identity. Required managed APIs must be built-in GPL exports; actual strong
module imports must resolve in the same build's Module.symvers. Candidate
vermagic must match `5.10.160-pen-managed`, never the stock release string.

The receipt binds the archive, patches, controller/policy/toolchain, complete
config, artifacts and2789 Kbuild command files. Post-build input checks pass.
No modules_install, runtime staging, flashing or device commands exist in this
controller. The old aggregate-only compiler is unchanged. Reproduction command:
`chromium/kernel-patches/README.md`; a new output and8GiB free are required.

## Actual Evidence

Private output `/srv/wpe-build/research/mali-g17/coherent-kernel-3j8ubnp4`.
Image/modules/modpost succeed. All322 strong G17 imports resolve to built-in
kernel exports, including the three managed APIs, without the old regulator/
helper ownership imports. One module is produced.

| Artifact relative to output | SHA256 |
| --- | --- |
| `kernel-out/vmlinux` | `a2d3185f74bfb0e1310d0536453d2818b0036292c092eb66d0cc73c3fbc612b8` |
| `kernel-out/arch/arm64/boot/Image` | `ace6738af537e4f0c97a38135e7d6eae386274c1942e5ed5f11105e24efb7ae9` |
| `kernel-out/drivers/gpu/arm/bifrost/bifrost_kbase.ko` | `bc945a2d0f6e714ec9f6e050b78c10b914191189b826abdb700d3c3b418e79f0` |
| `kernel-out/Module.symvers` | `cd77b7755c0d118e8e7e0d8ddebc27e49e7037d15abbb05bfe830e12da0c453d` |
| `kernel-out/.config` | `e0116b5fe136002fe30a57de2c31894f3778b77cc54846dea9c62b61af1bf1f5` |
| `receipt.json` | `2d197c0da0aadcc522119c90077443bd0ffe43024832d729f97f23b73cff5861` |
| `build.log` | `9fb3fdd09c24e126eda9533dd4e0be3159e181161f31546bbd1009a57055ff2e` |

Archive SHA256 `f406b0050f50572a0f326f433a387f83ada2727c43a8543ec46bbf172502be90`.
The temporary tar is removed after extraction; private patched source and
artifacts remain. Independent inspection confirms AArch64 ELF64/DYN vmlinux,
ARM64 Image magic `41524d64`, and681464-byte GPL Mali module, g17p0/UK11.37,
vermagic `5.10.160-pen-managed SMP mod_unload aarch64`, DMA_BUF namespace import.
This is not userspace-Mali ABI or actual rendering evidence.

The vendor MPP Makefile queries Git for an informational version. Archive source
has no `.git`, so its existing fallback prints a fatal-looking Git message and
embeds `unknown mpp version for missing VCS info`; make still succeeds. The
message is preserved, not called warning-free. Revision/archive/patch identity
is authoritatively recorded in the receipt, not invented in that version string.

## Tests And Limits

Six new tests exercise actual helpers/CLI rejection: config/release requirements,
import-table parser, missing/foreign/non-GPL/legacy exports, archive modes/path/
link escapes, existing destinations, invalid output/concurrency and unpinned Git.
Earlier actual-source ASan/UBSan suites retain their separate scopes; this full
link does not newly run the kernel driver in a sanitizer or on hardware.

Full `npm test` exits0 with `check_repo: all checks passed`. Log
`/srv/wpe-build/chromium-pen/logs/coherent-kernel-npm-20261020.log`, SHA256
`a6194f66dab8bdc1046b041daa559a23be1eeaf6aece469eefcbd1d85f33c12c`.
`npm run check` exits0 with the existing optional cnpm recommendation and
Node HTTP-parser deprecation, not a warning-free environment result. Its log
`coherent-kernel-check-20261020.log` SHA256 is
`c6e3c3f69855cbd390e928b00be427c4abdd626cbdf96afb3d4aa717300454bc`.
No generated Kbuild command file contains old `/home/pve`, `/Users/me` or
`10.211.55.4` build inputs.

X7 read-only preflight still reports AArch64 stock5.10.160, no `/dev/mali0`, no
Mali/helper module and none of the three new OPP APIs. Existing taint4096 remains.
No insmod attempt or forced removal occurred. **This KO cannot be admitted on
that stock kernel.** Existing-device-only browser GPU policy is unchanged.

MODVERSIONS is disabled in the inventoried config. Matching candidate symbols
and vermagic do not establish stock layout/CRC compatibility. Board boot, DT,
supplies/clocks/IRQ, joint PM/monitor/buffer lifetime, Mali userspace ABI and
different device/config variants remain unaccepted. There is no universal KO
claim, DTB/boot image, recovery procedure or flash authorization. New-kernel
device testing needs a proven recovery path and separate irreversible-operation
authorization. Original GPL/syscall-exception notices remain; corresponding-
source delivery, Mali/firmware distribution, patents, sandbox and broader browser
release gates remain open. Private build artifacts are not public deliverables.
