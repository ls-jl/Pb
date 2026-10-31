# Source-Built Linux RGA Qualification

2026-10-23, based on `808d590`. The full Chromium adaptation remains active.
This batch supplies a source-bound RGA dependency and qualifies its offscreen
RGB operations. It does **not** implement browser RGA output, promote GPU
performance, replace WPE or complete public/security/kernel-source gates.

The [always-on source-gate follow-up](CHROMIUM_RGA_SOURCE_GATE_STATUS.md) repairs
optimized-Python bypasses and requalifies a new host-recipe-bound candidate.
The source, ELF and notice bytes below remain unchanged; historical hardware
results are not relabeled as a new browser or public-release acceptance.

## Source And Rebuild

The complete userspace component is available locally at
`/home/ls-jl/dictpen/x7pro/android13_sdk/RK3562_Android13.0_SDK/hardware/rockchip/librga`.
Despite that SDK directory name, the original Meson recipe has a Linux target.
The build uses `LINUX=1`, GNU/AArch64 and glibc, not Android NDK/Bionic or an
Android kernel. The separate non-Android GPU kernel baseline is not modified.

`licenses/rga/source.json` identifies SDK commit
`2f8600284e4f869435f1b3689fb79ab9f55a8aee`, component tree
`dafe11f66d73de49ba4d6a0779be7c89f53e72a7` and original notices.
`source-files.json` locks52 Linux build/source files. The source declares
Apache-2.0; its complete COPYING and original permissive DRM notices are
retained with the candidate, and the original COPYING is also in the repository.
These materials do not authorize the unrelated old WPE binary or settle
whole-package redistribution/patent obligations. See the catalog README.

`scripts/build_chromium_rga.py --source <component-or-extracted-kit>` builds13
translation units in an isolated workspace, six jobs/one link. It binds384
source/header/recipe/tool and compiler-resolved link inputs, checks dependencies
before/after compilation and exports a deterministic source kit. O2, no debug,
no LTO/PGO and the link limit are checked in generated options/real commands.
The first provisional attempt combined buildtype and optimization options;
Meson actually selected O3. That provisional artifact is not accepted or used
on hardware. The final recipe removes the conflicting options and checks the
actual result, not the request text. Older provisional outputs remain separate.

Qualified source candidate:
`/srv/wpe-build/chromium-pen/build/rga-source-1d6a37afe2a31a0b/candidate`.

| Material | SHA256 |
| --- | --- |
| `lib/librga.so.2` | `46b9128f91a936925716caa62890459a7d5aaa7ec9aafa9119cee3db5a3e778a` |
| `rga-manifest.json` | `6913edbc83019b352101901e4fab3b60a09a41f4b64618bfb9f030b682d19719` |
| source kit | `3953f47c64fc014e3e0f500422c559a54824efaf7cf5da0c214be0190c1e45c7` |
| source specification | `0f5881b659f1f28717fb69148aa796f4e17550accce113b57d4c276e68fd4c44` |
| source file lock | `19231ffb6e66469075e995e9983b3ab4c270464ae8b33c02e0407f53ddafb5c6` |

The API is1.9.3_[2]; Meson library version2.1.0 and SONAME2 are separate fields.
Actual ELF dependencies peak at GLIBC2.34/GLIBCXX3.4.21, within the project's
2.36/3.4.29 limits. Its dependencies are GNU libc/libm/libgcc/libstdc++, not
Android libraries. This is not a universal-firmware ABI promise.

The verified delivered source kit is extracted outside the SDK and rebuilt.
It reaches the same complete input fingerprint and byte-identical ELF. The
rebuild transcript is retained; only its new duplicate workspace is removed.
The SDK component remains clean and the old WPE RGA stays byte-identical SHA256
`8935a536e27ec6a88b258a7886ab656076317d5aedfa9edd9aa0019a752ebc3c`.

## Tests And Preserved Failure

Source tests exercise notice/source mutation, unexpected inputs, links/special
files, deterministic tar delivery, unsafe archive entries, actual relative C++
header discovery and fingerprint changes. Existing actual C oracle/resource
tests run under ASan/UBSan; RGB/BGR negative checks cover swapped channels.
The complete vendor C++ library/kernel are not claimed sanitizer-verified.

The first doubled-color matrix hits its existing60-second process alarm after
29 reported cases, without a native completion. It remains failed at
`diagnostics/rga-source-y07-layout-20261023-i/receipt.json`. Its old collector
then fails a strict DRM text audit before removing owned files; that attempt
did not save its before snapshot, so the changed field/cause is unproven.
An independent idle/process/payload-hash recovery removes only its own directory;
recovery receipt SHA256
`40ccff4699825aeffcdd5bdb0c7e3054966b1d6b0a933814fa28e4f34914189b`.
The original failed receipt is not rewritten or retroactively accepted.

The collector now saves before/after evidence, runs remaining checks and owned
cleanup after audit failures, and records incomplete/interrupted cleanup as a
failure. Actual coordinator tests cover audit failure, later-check execution,
cleanup failure and interruption. DRM acceptance is **not loosened**.

The source-built matrix is split into two fixed18-case native segments. Each
keeps the original60-second alarm/outer deadline. Both completion records and
all36 ordered cases are required; duplicates, gaps, partial ranges or twelve
instead of twenty-four copies fail. The older single-color profile remains
distinct. Library, exact headers and explicit source-profile selection are bound.

## Actual Y07 Result

Only AArch64 Y07 `7G12000010905426`, stock kernel5.10.160, RGA multicore driver
1.2.25 and existing Mali node are tested. No module load/unload, app install,
KMS commit or input injection occurs. Probe
`gbm-layout-probe-4f586e53faea9ecc` has no live DRM commit/modeset imports.

Both source segments exit0. Of36 combinations,20 render, four are1x1
allocation-only and12 reject unsupported allocation flags. All ten full-size
explicit-LINEAR allocations report modifier0; implicit MOD_INVALID remains
unknown and is not relabeled. ARGB/ABGR source, RGBA/BGRA destination and four
rotations verify60 GPU patterns and480 complete RGA copies, with no pixel
failure and observed source flip0. This uses diagnostic glFinish, **not** the
browser acquire-fence or source-retention implementation.

Synchronous RGA calls total561.095ms; full-pixel CPU verification totals66436.834ms.
The former excludes import/allocation/cache-sync/scanout; neither is browser FPS.
The later verification measurement exceeds the earlier whole-process alarm and
must not be misdiagnosed as a measured slow RGA call or a browser improvement.

Evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

- `rga-source-y07-layout-20261023-j/receipt.json`:
  `a6a6def9444d0522f51328940b3878452ca79f3e9a1d310e56e59d980f99e185`.
- `rga-source-final-audit-20261023-j.json`:
  `16da0b7f63c5025420747c4f92d354bfc8a0a053a1ac8273cf366186c7847f6d`.
-1005 frozen input bindings:
  `a266ef97633d2b94452e38ebeecc64b0fe747f421c652ed11918aa6610bde2e4`.
- Full final `npm test` log:
  `3161246815d7d80d182c0efeba8ceeb1bbcebc8a4832b181c294e6d866c1e4ed`.
  CLI check exits0 with existing optional cnpm/Node advisories.

Strict before/after DRM text and clients match. Independent cleanup preserves
boot/MiniApp273/birth89/taint0, sole MiniApp DRM ownership, zero RGA buffers/
requests and suspended GPU/utilisation0. All owned processes/directories are
gone; WPE8449/data remain. Orange receives no mutation or GPU acceptance here.

## Next Boundary

Do not repeat this matrix unchanged or promote the dependency into runtime yet.
Next implement the browser consumer: retain normal and explicit release refs
before Weston core drops them, wait for real acquire completion, copy to an
idle scanout target, release only after copy completion, and keep GL for
unsupported/unproven scenes. Preserve the single presentation owner and all
four-direction geometry. The existing optional explicit-sync performance
comparison and complete UI/media/public/security gates remain open.
