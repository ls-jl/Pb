# Third-Party Licenses

## Chromium Source Snapshot

This repository contains adaptation sources, not prebuilt browser runtimes.
Chromium-derived embedder files retain their BSD notices and
[`chromium/embedder/LICENSE`](chromium/embedder/LICENSE). Dependency patches,
kernel source changes and retained WPE source keep their respective upstream
licenses. The WPE binary-packaging descriptions below document the original
project; those binaries are not distributed in this source-only checkout.
Assembled Chromium runtimes must still supply build-bound dependency notices;
repository privacy is not a substitute for distribution checks.

## Chromium Application Icon

The root `icon.png` is the unmodified official Chromium 256x256 image.
Its pinned source, SHA256 and upstream BSD-3-Clause notice are included in
[`assets/licenses/chromium-icon/`](assets/licenses/chromium-icon/README.md)
and travel with the MiniApp package. It is not relicensed under this project's
MIT license and does not imply upstream endorsement.

This project bundles and/or derives from source files belonging to the
[WPE WebKit](https://wpewebkit.org/) project (copyright Igalia S.L. and
contributors). Those files are **not** covered by the root `LICENSE`
of this repository — they retain their original upstream licenses as
described below.

## 1. BSD-2-Clause files (`wpe-drm/` — WPEPlatform DRM backend mirror)

The following files are local mirrors of files from
`Source/WebKit/WPEPlatform/wpe/drm/` in the WPE WebKit tree and carry a
BSD-2-Clause header (`Copyright (C) 2023 Igalia S.L.`):

- `wpe-drm/WPEViewDRM.cpp`
- `wpe-drm/WPEDisplayDRM.cpp`
- `wpe-drm/WPEDisplayDRMPrivate.h`
- `wpe-drm/WPEDRM.h`
- `wpe-drm/WPEDRM.cpp`
- `wpe-drm/WPEToplevelDRM.cpp`
- (and any other files under `wpe-drm/` carrying the same header)

These files must retain their original copyright notice and disclaimer.
Redistribution in source or binary form is permitted under the following
terms:

```
Copyright (C) 2023 Igalia S.L.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions
are met:
1. Redistributions of source code must retain the above copyright
   notice, this list of conditions and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright
   notice, this list of conditions and the following disclaimer in the
   documentation and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
"AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A
PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT
HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT
LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

## 2. LGPL-2.0-or-later files (`wpe-drm/` — WebCore GStreamer quirk)

The following file is derived from / follows the header convention of
WebCore source files (copyright Igalia S.L.) and is licensed under the
**GNU Library General Public License (LGPL), version 2 or later**:

- `wpe-drm/GStreamerHolePunchQuirkRockchip.cpp`
- `wpe-drm/GStreamerHolePunchQuirkRockchip.h`

```
Copyright (C) 2026 Igalia S.L

This library is free software; you can redistribute it and/or
modify it under the terms of the GNU Library General Public
License as published by the Free Software Foundation; either
version 2 of the License, or (at your option) any later version.

This library is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
Library General Public License for more details.

You should have received a copy of the GNU Library General Public License
along with this library; see the file COPYING.LIB. If not, write to
the Free Software Foundation, Inc., 51 Franklin Street, Fifth Floor,
Boston, MA 02110-1301, USA.
```

The full text of the GNU Library General Public License, version 2, can be
found at: https://www.gnu.org/licenses/old-licenses/lgpl-2.0.html

### ⚠️ Compliance note — LGPL "corresponding source" obligation

Because this file (and other WebKit-side patches described in
`wpe-drm/webkit-patches/README.md`) is compiled into the custom
WebKit 2.53.3 runtime (upstream file version 1.10.2), shipped as the single
`libWPEWebKit-2.0.so.1` binary inside
`assets/wpe-runtime/lib/` as part of the packaged `.amr`, the LGPL requires
that recipients of the binary be able to obtain (or be given a way to
rebuild/relink) the corresponding source of the LGPL-covered portions.

To stay compliant, this project should:

1. Keep this repository's `wpe-drm/` mirror and `webkit-patches/` diffs
   up to date with what is actually compiled into the shipped runtime
   (per the existing `scripts/sync_generated.sh` process).
2. Publish or otherwise make available the full patched WebKit source tree
   (or a diff against the corresponding upstream WPE WebKit release tag)
   that was used to build the packaged `libWPEWebKit-2.0.so.1`, so that a recipient
   of the `.amr` package can reproduce or relink the library.
3. Retain all original copyright/license headers in any file copied from,
   or patched against, the WebKit source tree.

If the full patched WebKit source tree cannot be published for any reason,
consult legal counsel — simply shipping the compiled `.so` without a way to
obtain corresponding source does not satisfy the LGPL.

## 3. Rockchip librga (Apache-2.0)

`assets/wpe-runtime/lib/librga.so.2` is the Rockchip RGA userspace
library used for hardware-assisted framebuffer rotation. The bundled ARM64
binary has SHA-256
`8935a536e27ec6a88b258a7886ab656076317d5aedfa9edd9aa0019a752ebc3c`.
The minimal IM2D ABI declarations in `wpe-drm/RockchipRGA.h` and
`tools/diagnostics/rga_rotate_probe.c` mirror the upstream Apache-2.0 headers
from https://github.com/airockchip/librga.

The separate Chromium visibility-copy experiment uses pinned official headers
and the same existing binary hash. Its [evidence](tools/CHROMIUM_VISIBILITY_TRANSFER_STATUS.md)
does not assert that the header checkout produced the binary or approve a new
production-runtime dependency.

Rockchip librga is licensed under the Apache License, Version 2.0. A copy of
that license is available at https://www.apache.org/licenses/LICENSE-2.0.

## 4. Other WebKit subsystem patches

`wpe-drm/webkit-patches/README.md` documents additional source-level patches
applied directly to the build-server WebKit tree (outside files mirrored
here), touching:

- `Source/WebKit/WebProcess/WebPage/CoordinatedGraphics/AcceleratedSurface.cpp`
- `Source/WebCore/platform/gstreamer/GStreamerQuirks.cpp`
- `Source/WebCore/platform/SourcesGStreamer.txt`
- `Source/WebCore/platform/graphics/gstreamer/MediaPlayerPrivateGStreamer.cpp`
- `Source/WebCore/platform/graphics/texmap/coordinated/CoordinatedBackingStoreProxy.{cpp,h}`
- `Source/WebCore/platform/network/soup/SoupNetworkSession.cpp`
- `Source/WTF/Scripts/Preferences/UnifiedWebPreferences.yaml`

These files are part of the upstream WebKit project and are licensed under
WebKit's own mix of **LGPL-2.0-or-later** and **BSD-2-Clause** licenses
depending on the file/subsystem. The production series is checked into
`wpe-drm/webkit-patches/` and replayed against its pinned upstream revision;
the same corresponding-source obligation described above applies.

## 5. Mali G52 userspace driver (proprietary, redistribution permitted)

The optional GPU runtime uses the unmodified G52 g13p0 GBM driver pinned in
[`licenses/mali/source.json`](licenses/mali/source.json), under the
[ARM Mali Driver EULA](licenses/mali/END_USER_LICENCE_AGREEMENT.txt).
Sections 1.1(ii) and 1.2 grant conditional redistribution rights, not an
open-source license. Keep the full EULA and upstream notices with the binary.
See [scope, attribution and build instructions](licenses/mali/README.md).

Project-authored EGL/GLES/GBM ABI facades and the compatibility shim are MIT.
The userspace EULA does not cover the separately sourced kernel modules.
The [current GPU-primary goal](tools/CHROMIUM_GPU_PRIMARY_GOAL.md) removes the
blanket GPU-local-only policy: GPU delivery is conditional on the exact userspace
grant and, for distributed kernel/modules, matching GPL source delivery and
artifact-specific release checks. Historical unreviewed KOs are not cleared by
this change. The root project license does not relicense third-party components.

## 6. Source-only Mali kernel patch candidates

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

## Summary table

| Path | License | Notes |
| --- | --- | --- |
| `wpe-drm/WPEViewDRM.cpp` and other WPEPlatform DRM backend files | BSD-2-Clause | Mirror of upstream WPE WebKit file |
| `wpe-drm/GStreamerHolePunchQuirkRockchip.{cpp,h}` | LGPL-2.0-or-later | Original quirk, using WebCore file header/license |
| `assets/wpe-runtime/lib/librga.so.2` and minimal IM2D ABI declarations | Apache-2.0 | Rockchip RGA runtime and header-compatible ABI declarations |
| `wpe-drm/webkit-patches/*` | LGPL-2.0-or-later / BSD-2-Clause (per upstream file) | Replayed production series |
| Optional `gpu/mali/lib/libmali.so.1` | ARM Mali Driver EULA | Pinned userspace binary only; not kernel modules |
| `chromium/driver-patches/*.patch` | GPL-2.0; Linux-syscall-note only where declared upstream | Per-file source candidates; not runtime code |
| Original project code (`src/`, `jsapi/`, `scripts/`, `tools/`, etc.) | MIT | See root `LICENSE`; excludes third-party material |

Bundled third-party libraries, fonts and other assets retain their own
licenses; this table is not a blanket project-license grant for runtime binaries.
