# Third-Party Licenses

## Source And Distribution Scope

This repository contains Chromium adaptation sources, patches and provenance,
not prebuilt browser runtimes. The root [dual-license notice](LICENSE) covers
eligible original project code only: AGPL-3.0-only or separate written author
authorization. See [the scope](LICENSING.md). Copied or patched upstream files retain their own notices
and per-file grants. Moving code does not relicense it.

Assembled runtimes must include notices bound to their actual build inputs.
Private hosting, source-only checks and this index do not approve binary
distribution or waive source-delivery, dependency or sandbox release gates.
The removed whole-WPE runtime is not part of this standalone package; its old
binary inventory and WebKit packaging obligations are not this package's bill
of materials. Historical Chromium reports retain their original artifact scope.

The source delivery guide is
[`chromium/source-delivery/README.md`](chromium/source-delivery/README.md).
It maps every shipped 1.1.3 KO to its matching source, build inputs, notices and
public download. For later builds its v2 verifier enumerates four or five
actual modules, including the independent 4.19 allocator when present.
Match archived packages by hash: the [historical evidence](docs/licensing/historical-releases.json)
includes different notices for the same version number. See also [component
pointers](docs/licensing/third-party-components.json) and [file-level review](docs/licensing/copyright-scope.json).
These are not approval of a combined binary or a replacement for upstream terms.

## Falcon SDK and external extensions

`jsapi/iot-miniapp-sdk/` contains third-party code, not just interfaces.
All 78 files match the [locked jqutil-example-v6 snapshot](licenses/falcon-sdk/source-lock.json).
The npm tools and VS Code extension do not contain these files. Their MIT
declarations are not evidence of an SDK-wide grant. See the
[file groups and unresolved permissions](licenses/falcon-sdk/README.md),
[Dropbox json11](licenses/json11/LICENSE) and [QuickJS](licenses/quickjs/LICENSE).
An Apache-2.0 or MIT notice in one file is not a grant for the vendor SDK.
No platform exception is offered. Keep the SDK provenance, upstream credits,
applicable full terms and any redistribution rights under separate review.

The independently maintained Bilibili and Douyin extensions are not included
in new Pb source or binaries. Their original code uses Apache-2.0, subject to
the separate notices of their dependencies. This does not relicense their
old copies or the MV3 engine and store inside Pb.

## Chromium And Its Dependencies

For the historical 1.2.1 build identified by SHA256 beginning `87d057a5`:
see [the source and relink supplement](docs/licensing/linked-source.md),
[Debian archive evidence](docs/licensing/debian-source.md) and
[ARM EULA / combined work assessment](docs/licensing/mali-combination.md).
These are private, build-specific records, not a public download or source offer.
Turning off GPU acceleration does not remove a bundled Mali binary.

The [BSD provenance survey](docs/licensing/chromium-attribution.md) covers 221 files.
For the 41 surveyed test files with a bare BSD `LICENSE` reference,
the applicable Chromium text is [chromium/embedder/LICENSE](chromium/embedder/LICENSE),
not the root Pb grant. Each matching entry in the copyright inventory points to
the original notice. Historical similarity or a lack of matching text is not
evidence of a right to replace existing credits.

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

## Pb Application Icon

The current root `icon.png` is the project's 240x240 Pb element tile, not the
Chromium logo. Generation, fixed Noto font source, asset hashes and the unchanged
SIL Open Font License are recorded in
[`assets/licenses/pb-icon/`](assets/licenses/pb-icon/README.md).
Retained historical Chromium-logo notices under `assets/licenses/chromium-icon/`
apply to that older asset, not to the current icon.

## Shared Adaptation Code Provenance

The DMA-BUF CPU-access helper in `chromium/shared/`, touch-gesture helper in
`chromium/platform/`, and Mali ABI facades/GBM shim in `chromium/gpu/` originate
from project-authored code in WPE4YDPv2. Current project-owned copies use the
root dual-license notice; upstream notices and original project attribution in
the facade remain. Moved-file source paths, original license and hashes are recorded in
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
The historical libv4l-rkmpp candidate's
[COPYING](chromium/licenses/libv4l-rkmpp-COPYING.txt) says LGPL-2.1 while some
source headers say GPL-2.0-or-later. Preserve both; distribution of that plugin
remains blocked until the discrepancy is clarified. It is not shipped in the
1.1.3 direct-MPP package. A build recipe's label does not override source
headers. A library's presence is not hardware-codec acceptance.

## Source-Built Rockchip RGA

The optional source-built Linux RGA candidate is identified by
[`licenses/rga/source.json`](licenses/rga/source.json) and its source-file lock,
not by the removed WPE binary. It retains the original
[Apache-2.0 COPYING](licenses/rga/COPYING), permissive DRM header notices and
per-file copyright headers in the delivered source kit.
See [source and reproduction scope](licenses/rga/README.md) and
[Chromium source-copy evidence](tools/CHROMIUM_SOURCE_COPY_WORKER_STATUS.md).
The complete 52-file locked source is now included at
[`chromium/third_party/librga/`](chromium/third_party/librga/), including
`im2d_api/im2d.h` and its companion headers; original file bytes and grants are
preserved. This optional userspace library is not carried in normal 1.1.3.
Older binary/header experiments remain historical evidence; their hashes do
not prove a source-built candidate's provenance or approve a runtime dependency.

## Mali G52 Userspace Driver

The explicit GPU stage uses the unmodified G52 g29p1 GLES driver pinned in
[`licenses/mali/source.json`](licenses/mali/source.json), under the
[ARM Mali Driver EULA](licenses/mali/END_USER_LICENCE_AGREEMENT.txt).
Sections 1.1(ii) and 1.2 grant conditional redistribution rights, not an
open-source license. Keep the full EULA and
[upstream notices](licenses/mali/upstream-copyright) with the binary, alongside
the project dual-license notice for the facades/shim. See
[scope and attribution](licenses/mali/README.md).

The userspace EULA does not license kernel modules or the rest of the runtime.
The [GPU-primary goal](tools/CHROMIUM_GPU_PRIMARY_GOAL.md) permits conditional
GPU delivery, not blanket approval of existing private artifacts. Distributed
kernel/modules require matching GPL source delivery and artifact-specific
checks. The root project license does not relicense third-party components.

## Distributed Mali Kernel Modules And Allocator

The 1.1.3 public test AMR carries `bifrost_kbase.ko`, `pen_gpu_power.ko`,
`pen_gpu_platform.ko` and `pen_system_heap.ko`. The first three have a complete
[matching GPU source kit](https://cdn.ls-jl.cn/chromium-source/1.1.3/stock-gpu-source.tar.gz)
with an offline Git snapshot of the fixed non-Android Rockchip kernel,
patches/overlays, interfaces, configurations, build/link scripts and notices.
The [immutable version index](chromium/source-delivery/releases/1.1.3.json)
binds those materials and all four module hashes to the actual AMR.

Preferred sources remain in `chromium/driver-patches/`, `driver-overlays/`,
`driver-module/` and `kernel-compat/`; do not duplicate them in another tree.
The published kit records the exact normal `g17-reset-refs` patch order.
Original ARM/Rockchip notices are retained. New kernel/helper files are
GPL-2.0-only; upstream files retain their individual grants. Where declared,
`Linux-syscall-note` is retained, not extended to other files. The differing
retained SPDX lines in `mali_kbase_devfreq.c` do not establish a new exception
for that file. Full upstream texts are in `chromium/driver-patches/LICENSES/`
and the source kit. The root project license does not relicense them.

The cached allocator in `chromium/kernel-experiments/dma-heap/` follows the
matching kernel system heap and allocation UAPI. Its Google, Linaro and TI
notice blocks remain verbatim, and new code is GPL-2.0-only. Despite the
historical directory name, this module is now present in the normal development
package. Its exact preferred source, Makefile, upstream notices, build receipt
and GPL texts accompany the AMR in
`assets/browser-runtime/share/licenses/pen-system-heap/`. Its kernel baseline
and config/reference linking inputs are in the matching GPU source kit.
The repository also contains `chromium/scripts/build_system_heap.py` and the
native owner/installation source under `chromium/runtime/`.

The earlier managed-kernel source companion and diagnostic cohorts are
different artifacts. They cannot replace corresponding source for this stock
cohort. No MPP or Panfrost KO is shipped in 1.1.3. Borrowing an existing firmware
driver at runtime is distinct from distributing that driver in this AMR.
Source correspondence does not certify stock ABI, independent bit-for-bit
rebuilds, every device or whole-product binary-release acceptance.

## Summary

| Material | License / Boundary |
| --- | --- |
| Chromium/embedder and engine dependencies | BSD and other per-file upstream grants; build-bound notices required |
| Relocated project-owned DMA-BUF, gesture and Mali helpers | Project dual license; preserve original attribution and third-party terms |
| Views pinyin decoder and resources | Upstream MIT, PenChat Apache-2.0, Rime Apache-2.0; retained origin caveats above |
| Optional source-built Linux RGA | Apache-2.0 and retained permissive header notices |
| MPP / libv4l-utils | Original Apache/MIT and LGPL notices above |
| Historical libv4l-rkmpp candidate | Disputed plugin not in 1.1.3; its own distribution remains blocked |
| Optional `gpu/mali/lib/libmali.so.1` | ARM Mali Driver EULA; userspace binary only |
| Mali/kernel patches | GPL-2.0; Linux-syscall-note only where declared upstream |
| Shipped stock GPU helpers and cached system-heap module | GPLv2/per-file upstream terms; exact sources, configs and build inputs indexed per release |
| Eligible original project code | AGPL-3.0-only or separate written author authorization; excludes third-party material |

Bundled libraries, fonts and other assets retain their own licenses. This table
is neither a complete binary bill of materials nor a blanket project-license grant.
