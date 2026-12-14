<!--
Copyright (c) 2026 ls-jl.
SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

本文件是 Pb 项目的一部分。
可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。

This file is part of Pb.
Choose GNU AGPL version 3 only, or separate written authorization
from the applicable rightsholder(s), limited to the rights expressly granted.

第三方材料仍适用其原有许可。
Third-party materials remain under their respective licenses.
-->
# Standalone SDK Inputs

## Selection

The independent defaults are `/srv/chromium-build/sdk` and
`/srv/chromium-build/chromium-pen`. Selection is read-only: builders do not relocate,
copy, repair or modify the SDK.

- `CHROMIUM_WORK_ROOT` supplies the default SDK, Pen source/output and historical
  Weston locations. `CHROMIUM_SDK_ROOT` and `CHROMIUM_PEN_ROOT` override those roots.
- `CHROMIUM_BUILD_ROOT` selects host tools and the default Weston materials;
  `CHROMIUM_DOWNLOADS_ROOT` selects verified downloads. Both derive from the
  independent work root. Shell, Python and CMake reject legacy build/source
  paths and symlink aliases rather than falling back to the retired project.
- Native sysroot: `DEB_SYSROOT`, otherwise `$CHROMIUM_SDK_ROOT/debian12-arm64`.
- Native GCC toolchain: `JSAPI_TOOLCHAIN_ROOT`, then `BR_TOOLCHAIN`, otherwise
  `$CHROMIUM_SDK_ROOT/toolchains/aarch64--glibc--stable-2018.11-1`.
- MPP/media builders prefer `CHROMIUM_MEDIA_SYSROOT` / `CHROMIUM_MEDIA_GCC`, then
  the native selections above. These media overrides do not redirect native PM,
  supervisor or GPU-owner helpers.
- `CHROMIUM_CLANG` / `CHROMIUM_CLANGXX` select compilers; defaults remain
  `clang-18` / `clang++-18`. Clang++ driver symlinks retain their invocation name.
  The existing target triple, Cortex-A53 flags and `lld-18` selection are unchanged.
- Runtime assembly uses `CHROMIUM_SOURCE`, `CHROMIUM_WESTON_RUNTIME` and
  `CHROMIUM_WESTON_HEADERS`, retaining their previous work-root-relative defaults.
  Changing paths never authorizes a different private libweston ABI.

`sdk_config.py` is the shared Python resolver. `toolchain.cmake` implements the
same environment priority; `media-toolchain.cmake` includes it with media
overrides enabled. Both files and the resolver are sealed source inputs in new
direct-MPP and encoder receipts. Their package source inventories must agree.

Meson cannot expand environment variables in a machine file. The tracked
`media-cross.ini` is now architecture-only, not a standalone cross file. SDK and
media preparation generate complete machine files using the selected paths.
`prepare_sdk.sh` records the generated cross-file inputs beside that file,
explicit package requests, authenticated Debian package hashes, and local
toolchain/firmware input hashes. Native builder receipts record sysroot and GCC
paths, compiler path/hash/version and source fingerprints; assembly also records
Weston paths and header hashes. This records provenance, not complete SDK tree
attestation or hardware qualification.

## Dependency Audit

The preparation list serves independent native helpers, not a WebKit engine.
Evidence checked in this repository:

- `chromium/args.gn` selects Chromium Views/Wayland with GTK/Qt/X11 disabled.
- `chromium/embedder/BUILD.gn` is the authoritative production embedder graph.
- `chromium/media/CMakeLists.txt` and `chromium/encoder/CMakeLists.txt` link the
  official MPP SDK and libc/C++ support, not WebKit network/spelling/font wrappers.
- `scripts/build_chromium_platform.sh`, `chromium/assemble_runtime.py` and native
  helper sources use DRM/GBM/EGL/GLES, Wayland, GLib, Pixman, SQLite and ALSA.
  They contain no imports or links to the removed direct package requests.
  `libpixman-1-dev` and `wayland-protocols` are now explicit requests: the shell
  needs Pixman headers and the platform generator reads the linux-dmabuf XML.
  Fresh SDK preparation must not rely on unrelated packages pulling these in.

Removed direct requests:

| Packages | Reason |
| --- | --- |
| `libsoup-3.0-dev` | No Soup HTTP consumer in the native production graph. |
| `libenchant-2-dev`, `libsecret-1-dev` | No Enchant spelling or Secret service consumer. |
| `libwoff-dev` | No system WOFF2 dependency in the native helpers/MPP build. |
| `libgcrypt20-dev`, `libtasn1-6-dev` | No native Gcrypt/TASN1 consumer. |
| `libxml2-dev`, `libxslt1-dev` | No native XML/XSLT consumer. |
| `libopenjp2-7-dev`, `libepoxy-dev` | No native OpenJPEG or Epoxy consumer; EGL/GLES are linked directly. |

This is not a claim that Chromium lacks HTTP, fonts or XML features. The SDK
list is not the Chromium GN dependency closure. Font/render/input, accessibility,
audio, compression and common codec development packages are retained
conservatively. APT may still resolve some removed libraries transitively; only
direct requests were removed. No runtime/ELF/license checks are relaxed.

## Compatibility And Verification

`prepare_sdk.sh` now refuses an existing SDK root or existing selected outputs
before preflight or writes. Existing SDKs remain usable as read-only build inputs;
preparation requires fresh paths. An existing explicitly selected external GCC
toolchain is read-only; missing custom toolchains are not silently replaced.

Source identities intentionally change. Old direct-MPP/encoder candidates must
be rebuilt rather than relabelled. Existing configured CMake build directories
must not be reused for different SDK/compiler inputs. Private diagnostic GPU
admission and its historical receipt rules remain unchanged.
The separate GPU reset/fault device-trial branch in
`chromium/tests/native_gpu_owner_trial.py` still has historical SDK/compiler
paths; only its PM actor producer is covered here. The reset/fault branch and
GPU stage/helper admission remain outside this change's ownership.

Run `python3 chromium/tests/test_sdk_inputs.py`, the direct-MPP/encoder/PM input
tests, and `node scripts/test_build_environment.mjs`. Fixtures use temporary
directories and mock external compilation/ELF inspection where marked. These
tests do not certify a fresh APT extraction, rebuilt target closure, SDK ABI or
device behavior. No existing SDK is prepared or copied by the tests.

Known path limitation: the installed Meson machine-file parser doubles
backslashes before interpreting strings, so single-quote escaping in generated
cross files does not support SDK paths containing an apostrophe. Use ordinary
absolute paths (spaces are covered by fixtures); no alternate SDK is selected
silently. This edge case is not changed while media source inputs are frozen.
