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
# Startup and native input triage

The launcher has its own opt-in, **启动诊断**. The existing severe-error setting
does not imply this consent. The browser remains usable without it. Consent is
kept outside the profile. Automatic collection requires a persistent profile
(including the normal first-launch default); an unreadable profile selector
does not grant consent. An observed board family is not a retail model.

The MiniApp starts the packaged native worker before Weston or Chromium. It
accepts no caller-supplied path, report, server or credential via JSAPI.
The launcher's temporary feedback code identifies one launch, not a pen.
Segment 0 describes configured geometry and observed hardware. Segment 1
marks the click, then 2..5 are nominally 15 seconds apart. An early final
segment has `early_exit=true`. Delivery is not guaranteed: a hard kill can
lose the tail. Use `event_id` to deduplicate uncertain deliveries. A local
feedback code or a queued status is **not** proof the server received a report.
An installer without the private upload configuration cannot send reports.

For a pen that shows chrome but accepts no taps, ask for one menu tap, one
address-bar tap, then one English character if the keyboard appears. Do not
request coordinates, screen recordings, browsing history or account details.

| Evidence within the same feedback code | Interpretation |
|---|---|
| No click segment | Launch click not observed or delivery failed. Not evidence of an evdev failure. |
| No first frame | Investigate startup/output before diagnosing touch. |
| No seat evidence | Seat not observed; do not interpret missing counters as proof of zero physical input. |
| Seat ready, no raw contact transitions during the reported taps | Check configured device, Type-B capabilities, disconnect and stream gaps. |
| Raw down/up with no Weston down | Inspect first blocked **physical down**, current host verdict, upper-plane and edge evidence. |
| Weston down/up | Weston notified its seat. This is not proof of a client ACK or a Views hit. Test menu separately from webpage focus and IME. |

Counter values in `input` are deltas. A tracking-ID replacement can count as
a new down without an intervening raw -1. `first_denial` includes pre-ready
startup; `first_blocked_down` is the first nonpending rejection seen while
reading a physical down. Gate codes: 0 none, 1 page permission, 2 missing or
stale scene, 3 unsupported scene, 4 blocked scene, 5 covered, 6 DRM unknown,
7 authority changed, 8 clock invalid. `host_reason`: 0 unobserved, 1 stale,
2 not visible, 3 keyboard, 4 control center, 5 unverified gestures, 6 unknown
ABI, 7 invalid hint, 8 geometry mismatch, 9 incomplete scene, 10 background,
11 clear, 12 blocked by remaining constraints.

Hole start/end/cancel notifications are observation only. There is no verified
mapping between a Falcon touch identifier and an evdev tracking ID on an
unknown firmware. Counts, time proximity, top app, or transparent pixels
must not authorize contacts. This code does not add a Y02-1 allowlist or
alter media permission decisions. PCBA is deliberately unknown if obtaining
it would require running a GPIO-mutating firmware script.

Focused checks: `python3 chromium/tests/test_launch_diagnostics.py -v` runs
the production worker with ASan/UBSan, trusted loopback TLS and a real
monotonic minute. `bash chromium/tests/test_evdev_seat.sh` and
`python3 chromium/tests/test_host_input_state.py` exercise input arbitration.
These do not replace a qualified installed archive, physical control-center
and IME trials, input latency measurements, or feedback from the affected SKU.
