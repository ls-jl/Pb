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
# Native Element/Window Focus Experiment

This is an independent, read-only MiniApp experiment, not a browser input
provider. It never grants a touch/display lease, changes input routing or
loads kernel modules. `index.vue` binds the mounted element to the probe and
compares the existing `$am.hasWindowFocus()` observation on screen.

The probe resolves functions from the already loaded Falcon. The actual
element must unwrap as BaseElmApi. The SDK strong-reference representation
is admitted only when Falcon's standard Itanium RTTI proves Component's
public REF_BASE at offset zero. Other native base adjustments come from
RTTI, not firmware hashes, instruction offsets or model names.

The UI-looper sample compares the element's attached root against the
currently focused, showing window's decor root. App identity is checked
before and after sampling. A matching top app alone never means focus.
Panel visibility remains a separate fact: `candidate_focus` is not a
complete input permission decision.

An observation window lasts at most two seconds per JS request. Page,
element and native-instance generations reject superseded observations.
One current window is sampled at a time. The bounded native tail allows a
Home transition to be observed even when the page's JS timer is suspended.
This diagnostic writes local state and transitions; a production provider
must not copy its file-writing loop or retain an old element indefinitely.

Build the DSO with the project's normal ARM64 toolchain and this CMake
target. The existing SDK provides the MiniApp module ABI. A temporary
MiniApp uses `src/app.js`, a Page calling `setRootComponent(index.vue)`,
this DSO in `libs/`, and an unoccupied test appId. Bind all source, SDK and
output hashes in its private test receipt. This is not an ordinary browser
AMR and must not be added to a production runtime.

Run `node tools/diagnostics/native-focus-root/test-rtti.mjs` for the actual
RTTI walker under ASan/UBSan. This does not test the complete Falcon bridge.

Device results and remaining gates are in
`tools/CHROMIUM_CHERRY_GLIBC229_STATUS.md`. Do not infer WebContents input,
keyboard handoff, end-to-end latency or public release readiness from this
probe. Production leases and existing permission policy remain unchanged.
