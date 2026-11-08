# Third-Party Licenses

## Source And Distribution Scope

This repository contains Chromium adaptation sources, patches and provenance,
not prebuilt browser runtimes. The root [project license](LICENSE) covers original
project code only. Copied or patched upstream files retain their own notices
and per-file grants. Moving code does not relicense it.

Assembled runtimes must include notices bound to their actual build inputs.
Private hosting, source-only checks and this index do not approve binary
distribution or waive source-delivery, dependency or sandbox release gates.
The removed whole-WPE runtime is not part of this standalone package; its old
binary inventory and WebKit packaging obligations are not this package's bill
of materials. Historical Chromium reports retain their original artifact scope.

## Chromium And Its Dependencies

Chromium-derived embedder files retain their BSD notices and
[`chromium/embedder/LICENSE`](chromium/embedder/LICENSE). Engine/dependency
revisions and Rockchip patch provenance are pinned in
[`chromium/sources.json`](chromium/sources.json); patches remain subject to
the licenses of their upstream files, including ANGLE and WebRTC.

The engine notice generator and audit bind actual dependency materials to the
engine build. Checked-in metadata under `chromium/licenses/` is not a blanket
license for a different binary. Preserve the original
[`meta-rockchip MIT notice`](chromium/licenses/meta-rockchip-MIT.txt).
Weston, Wayland, Mesa, fonts and other assembled dependencies retain their own
licenses and must appear in the matching runtime notice bundle.

## Chromium Application Icon

The root `icon.png` is the unmodified official Chromium 256x256 image.
Its pinned source, SHA256 and upstream BSD-3-Clause notice are included in
[`assets/licenses/chromium-icon/`](assets/licenses/chromium-icon/README.md)
and travel with the MiniApp package. It is not relicensed under this project's
MIT license and does not imply upstream endorsement.

## Shared Adaptation Code Provenance

The DMA-BUF CPU-access helper in `chromium/shared/`, touch-gesture helper in
`chromium/platform/`, and Mali ABI facades/GBM shim in `chromium/gpu/` originate
from project-authored code in WPE4YDPv2. Their project-owned copies follow the root project license and retain source notices, including the original project attribution in
the facade. Moved-file source paths and original hashes are recorded in
[`chromium/shared/source-origins.json`](chromium/shared/source-origins.json).
It does not incorporate or relicense the removed WPEPlatform DRM
backend, WebCore GStreamer quirk or WebKit patch series. Preserve any upstream
notices wherever upstream code remains in Chromium overlays or patches.

The compatibility library is named `libpen-mali-gbm-compat.so`; the Chromium
probe is `pen-gpu-probe`. These project helpers do not license the vendor
driver they load. Canonical Mali materials are under `licenses/mali/`, not an
old runtime asset tree. Optional certificate assets under `assets/certs/`
must retain the notices applicable to the supplied certificate bundle.

## In-Process Views Pinyin Keyboard

The source-only decoder and resources in `chromium/input-method/` are extracted
from PenChat revision `ad338923c5a46faf28c10a18913d2b03e0602036`, not loaded
from another checkout or an old runtime. The complete import inventory and
byte counts are pinned in `provenance/import-lock.json`; `source-lock.json`
retains RobinNotBad/libpinyinime revision
`cda375cfa4aafa1791f42a628d4888eba0a3db36` and the exact PenChat adaptation
patch. Preserve the upstream MIT text in `licenses/libpinyinime-LICENSE`.
PenChat-authored decoder changes, the wrapper's adapted learning policy and
`pen_local_keyboard_modes.{h,cc}` (layout parking, globe/Shift transitions and
punctuation adapted from the same revision's `editor.hpp`/`app_keyboard.cpp`)
retain PenChat's Apache-2.0 LICENSE and complete NOTICE. The original PenChat
UI source is retained only as source provenance, not compiled or packaged.

The shipped `pinyin.txt` and `dictionary.data` are the generated Rime
rime-pinyin-simp resources pinned by `provenance/dictionary-lock.json`, revision
`0c6861ef7420ee780270ca6d993d18d4101049d0`, Apache-2.0 with declared AOSP
PinyinIME origin. Preserve `licenses/rime-pinyin-simp-LICENSE`. The old upstream
bundled dictionaries are not shipped; their historical hashes in the source
lock do not describe these resources. Retained upstream origin references to
syhien/pinyin-IME and zispace/hanzi-words-cycb have unresolved separate grants;
this integration does not claim to resolve them. The complete PenChat NOTICE
also names unrelated components, none of which is imported by this integration.

New PenBrowser runtimes bind the compiled overlays and resource bytes to their
engine build, stage resources in `share/pinyin/`, and carry the byte-identical
four license/notice files and three provenance locks in
`share/licenses/pen-pinyin/`. This is provenance and notice preservation, not
public binary release, dependency-license or sandbox acceptance.

## Media Libraries

Pinned MPP inputs retain their [Apache-2.0](chromium/licenses/mpp-Apache-2.0.txt)
and [MIT](chromium/licenses/mpp-MIT.txt) texts. libv4l-utils retains its
[LGPL notice](chromium/licenses/v4l-utils-COPYING.libv4l.txt).
libv4l-rkmpp's [COPYING](chromium/licenses/libv4l-rkmpp-COPYING.txt) says
LGPL-2.1 while some source headers say GPL-2.0-or-later. Preserve both; public
binary delivery remains blocked until that discrepancy is clarified. A build
recipe's label does not override source headers. A library's presence is not
hardware-codec acceptance.

## Source-Built Rockchip RGA

The optional source-built Linux RGA candidate is identified by
[`licenses/rga/source.json`](licenses/rga/source.json) and its source-file lock,
not by the removed WPE binary. It retains the original
[Apache-2.0 COPYING](licenses/rga/COPYING), permissive DRM header notices and
per-file copyright headers in the delivered source kit.
See [source and reproduction scope](licenses/rga/README.md) and
[Chromium source-copy evidence](tools/CHROMIUM_SOURCE_COPY_WORKER_STATUS.md).
Older binary/header experiments remain historical evidence; their hashes do
not prove a source-built candidate's provenance or approve a runtime dependency.

## Mali G52 Userspace Driver

The explicit GPU stage uses the unmodified G52 g13p0 GBM driver pinned in
[`licenses/mali/source.json`](licenses/mali/source.json), under the
[ARM Mali Driver EULA](licenses/mali/END_USER_LICENCE_AGREEMENT.txt).
Sections 1.1(ii) and 1.2 grant conditional redistribution rights, not an
open-source license. Keep the full EULA and
[upstream notices](licenses/mali/upstream-copyright) with the binary, alongside
the project license for the facades/shim. See
[scope and attribution](licenses/mali/README.md).

The userspace EULA does not license kernel modules or the rest of the runtime.
The [GPU-primary goal](tools/CHROMIUM_GPU_PRIMARY_GOAL.md) permits conditional
GPU delivery, not blanket approval of existing private artifacts. Distributed
kernel/modules require matching GPL source delivery and artifact-specific
checks. The root project license does not relicense third-party components.

## Source-Only Mali Kernel Patch Candidates

`chromium/driver-patches/0001-g17-balance-opp-helper-reference.patch` and
`0002-g17-unwind-platform-power-on-failures.patch`, together with
`0003-g17-own-opp-regulator-enables.patch` and
`0004-g17-unwind-prepared-clock-references.patch` and
`0005-g17-drain-platform-power-before-detach.patch` and
`0006-g17-track-runtime-pm-and-drain-suspend-work.patch` and
`0007-g17-drain-and-unregister-per-device-monitor.patch` and
`0008-g17-account-platform-regulator-enables.patch`, modify pinned Rockchip
g17 source. Core/definitions declare `GPL-2.0 WITH Linux-syscall-note`;
devfreq declares `GPL-2.0`, and the Rockchip platform file declares GPL version 2
without that exception. The syscall note is not extended to other files.
Original ARM/Rockchip notices remain when applying each patch. Unmodified
upstream license and exception texts are in
`chromium/driver-patches/LICENSES/`; the exact source revision and test boundary
are documented in that directory's README.

These candidates are applied only in explicit isolated source tests/compiles,
never by runtime builders. They are not distributed KOs or userspace drivers.
They do not establish ABI compatibility, hardware acceptance or
corresponding-source compliance for any existing private kernel binary.

The later [public source-only companion](https://github.com/ls-jl/WPE4YDPv2/tree/source/g17-managed-20261020)
publishes all eleven driver/four kernel patches, exact configs, original build
scripts and notices against the fixed public Rockchip base. It retains the
per-file grants; `mali_kbase_devfreq.c` has differing retained SPDX lines and
this delivery conservatively relies on GPLv2 without asserting an exception for
that file. No binary is published or newly approved. See the
[publication and reproduction evidence](tools/CHROMIUM_G17_PUBLIC_SOURCE_STATUS.md)
for limits, including complete-source duties for future binary distribution.

## Summary

The source-only cached DMA-heap experiment in
`chromium/kernel-experiments/dma-heap/` follows the matching kernel system heap
and allocation UAPI. Its Google, Linaro and TI notices are retained, including
verbatim upstream notice blocks. New code is GPL-2.0-only, not project MIT;
no syscall exception is asserted. It is excluded from the normal runtime and
provides no general KO, driver or browser release approval. Its README records
the fixed base, compile prerequisites and limited native qualification.

| Material | License / Boundary |
| --- | --- |
| Chromium/embedder and engine dependencies | BSD and other per-file upstream grants; build-bound notices required |
| Relocated DMA-BUF, gesture and Mali helpers | Project license; preserve original attribution |
| Views pinyin decoder and resources | Upstream MIT, PenChat Apache-2.0, Rime Apache-2.0; retained origin caveats above |
| Optional source-built Linux RGA | Apache-2.0 and retained permissive header notices |
| MPP / libv4l-utils / libv4l-rkmpp | Original notices above; disputed plugin blocks public delivery |
| Optional `gpu/mali/lib/libmali.so.1` | ARM Mali Driver EULA; userspace binary only |
| Mali/kernel patches | GPL-2.0; Linux-syscall-note only where declared upstream |
| Original project code | AGPL-3.0-only or separate written author authorization; excludes third-party material |

Bundled libraries, fonts and other assets retain their own licenses. This table
is neither a complete binary bill of materials nor a blanket project-license grant.
