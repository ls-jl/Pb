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
# Network login detection

Pb 1.1.4 uses Chromium's captive-portal classifier in an independent direct
network context. The fixed HTTP connectivity request omits cookies and browsing
URLs, has an eight-second timeout and a 256 KiB response limit. HTTP 204 or an
empty successful response indicates connectivity; a successful login response or
HTTP 511 indicates a portal. Transport errors and blocked probe services remain
unknown rather than being presented as confirmed portals.

Startup, connection changes and failed main-document navigation can request a
check. Checks are single-flight and rate limited. Network changes invalidate old
callbacks. The Network and proxy page exposes the current result, a manual check
and a per-Profile detection switch. Page updates use the existing stable internal
document channel; they do not reload the page or change the browsing proxy.

A detected portal can be opened in an explicit temporary sign-in window. It uses
a separate guest BrowserContext with direct networking, ordinary certificate
validation and its own native keyboard. It does not share Profile cookies,
extensions or storage. Closing the window, exiting or restarting destroys that
context. Authentication completion is checked by the probe, not by trusting page
script or assuming a redirect succeeded. The temporary context cannot provide
seamless sign-in to portals requiring existing browser identity or certificates.

Engine changes are maintained in `1010-bounded-captive-portal-probes.patch`.
`test_portal.py` executes the production classifier and completion guards under
ASan/UBSan with explicit transport boundaries. These tests are not evidence of
successful authentication on a physical captive Wi-Fi network. Device evidence,
including unavailable physical calibration or captive-network confirmation, is
recorded separately from source checks.

Source-only runs execute the Pb policy without requiring a local SDK or checkout.
Pass `--source /absolute/pinned/chromium` to `chromium/tests/test_portal.py`, or
set `CHROMIUM_SOURCE`, to also execute the actual upstream classifier. Its absence
is reported explicitly, not counted as a classifier pass.
