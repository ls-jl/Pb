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
# Repository Guidelines

## Project Structure

This source-only repository adapts Chromium to ARM64 HaasUI dictionary pens.
`chromium/embedder/` is the authoritative Content/Views shell; `chromium/patches/`
and `chromium/dependency-patches/` hold pinned upstream changes. `chromium/platform/` and
`runtime/` implement cooperative output, input and native supervision.
`src/` hosts the MiniApp fullscreen `<hole>` and keyboard lifecycle; `jsapi/`
contains the native bridge. `tools/` records architecture and acceptance.

Shared DMA-BUF helpers live in `chromium/shared/`, touch gestures in
`chromium/platform/`, and Mali wrappers in `chromium/gpu/`. Do not reintroduce
old engine/runtime build dependencies or WPE data import. Production uses only
native `browser-supervisor`; Content Shell is diagnostic only. Preserve moved
code's attribution and canonical `licenses/mali/` texts; optional certificates
belong in `assets/certs/`. Do not restore WPE binaries or old repository history.

## Licensing

Eligible original Pb code uses AGPL-3.0-only or separate written author
authorization under the root LICENSE; see LICENSING.md. For Covered Pb Code
only, preserve the AGPL section 7 notice pointing to
`LICENSES/Pb-Mali-Linking-Exception-1.0.txt`. Check contributor authority
before applying it to new work. It is not a driver grant. Preserve third-party
MIT and other upstream grants, notices and immutable provenance. Do not restore
a blanket project MIT grant. Package the complete project notice under neutral
LICENSE filenames, not MIT-labelled aliases. License edits invalidate affected
source-bound artifacts; never relabel old ELFs or rewrite their manifests.

## Development Commands

- `npm ci`: install the pinned Falcon dependencies.
- `npm test`: source fixtures, native logic/sanitizer tests and patch checks.
- `npm run build:engine`: build the independent `pen_browser` target.
- `npm run build:test-host`: build pinned host archives used by controller tests;
  requires an existing production GN configuration and shares the build lock.
- `npm run build:platform`: build the cooperative platform components.
- `npm run assemble:runtime -- --variant cpu-clean`: assemble a qualified runtime.
- `npm run verify:runtime -- /absolute/runtime`: validate assembled binaries.
- `npm run build -- --runtime /absolute/runtime --jsapi /absolute/libjsapi_browser.so --package-root /absolute/output --without-log-upload`: package an offline test app. For an upload-capable package, replace `--without-log-upload` with `--log-upload-token-file /absolute/private-token`.

Prepare the SDK and fixed upstream worktree separately. Work root is
`/srv/Pb-build`; `CHROMIUM_SDK_ROOT` defaults to `/srv/Pb-build/sdk` and
`CHROMIUM_PEN_ROOT` to `/srv/Pb-build/Pb`. GPU assembly requires
explicit `--gpu-stage`, with `libpen-mali-gbm-compat.so` and `pen-gpu-probe`.
Use six compile jobs and one linker unless explicitly changed.
Never start a second Ninja against an active build directory.

## Development And Release Workflow

Keep routine fixes and temporary work on `dev`; reserve `main` for release
integration. During development, run focused checks for the changed behavior,
not the full release suite after every request. Do not automatically bump the
version, package, install, push or publish each change. Build or install only
when explicitly requested or needed for an agreed focused validation.

The dev GPU default is g29p1 from `licenses/mali/source.json`. Do not restore
g13 automatically after trials or make an uninterrupted gameplay-duration
target a driver admission prerequisite. Keep g13 artifacts only for an explicit
rollback. Dev selection does not imply public-release or cross-model acceptance;
preserve payload, source, ABI, licensing and owned-module checks.

Only an explicit request for a new release starts the full regression and
release-validation workflow. After its required gates pass, merge the approved
`dev` changes into `main` and push the release. Do not bypass source-bound launch,
ABI, licensing or installation checks when a focused device trial is requested.

## Style And Tests

Use two-space Vue/JS indentation and existing C/C++ conventions. Make manual
edits with focused patches. Keep embedder/platform overlays authoritative;
engine changes belong in patch series, not duplicate source mirrors.

JavaScript fixtures live in `scripts/test_*.mjs`; Chromium tests and web fixtures
live in `chromium/tests/`. Test actual state machines and resource ownership.
Source tests do not certify rebuilt binaries or hardware behavior. Do not weaken
runtime, licensing or manifest validation to make source-only tests pass.
Normal GPU reset source tests require `PEN_GPU_NORMAL_SOURCE_KIT` pointing to the
reviewed kit matching current profile pins; no retired-cache fallback is allowed.

## Devices And Delivery

Browser AMR trials must verify the content-bound standalone launch contract
before device mutation. Never bypass that gate or add a marker to an old AMR;
historical inspection is separate from current-source launch acceptance.

Use `tools/ADB_DEVICE_MATRIX.md` and explicit `adb -s`; verify AArch64 before
installing. AppId `8001237796221269` must not overwrite retired Chromium ID
`8001779591038450`, WPE `8001779591038449`, or any other occupied application.
Preserve user data and unrelated changes. Stop owned processes and release owned
planes/modules after testing; report offline cases as pending.

Keep commits imperative and scoped. Include test results, device evidence and
remaining limitations in PRs. Never commit credentials, device logs, AMRs, ELF/KO
payloads, caches or SDKs. Preserve upstream notices byte-for-byte. Private hosting
does not waive public licensing requirements. Report sandbox status separately:
an explicitly disclosed no-sandbox build is a project release warning, not
sandbox acceptance. Preserve README and first-run risk notices, and target
driver-bearing AMRs only to licensed Mali devices, including on CPU fallback.
