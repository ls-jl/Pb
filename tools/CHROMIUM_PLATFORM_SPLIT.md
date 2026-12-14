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
# Chromium platform split

This branch starts at Bluetooth audio `651c3a7` and merges 1.0.13 beta
`2342259` at `a2bb396`. The merge baseline passed the A2DP/ALSA fixture,
native supervisor and GPU owner handshakes, teardown, probe diagnostics and
boot readback tests before changing startup behavior.

## GPU and output boundary

- The supervisor owns one startup decision per session generation. It selects
  CPU off, CPU unavailable, CPU fallback or Mali, then launches Weston using
  the resolved scanout geometry. It does not allocate or ferry pixels.
- The GPU owner still decides whether to borrow system Mali or take the
  reviewed native-module route. The route receipt identifies the chosen path,
  not necessarily a loaded module. It cannot authorize a load or release.
  The existing owner journal and exit ACK remain the release authority, after
  the supervisor has joined the browser and Weston.
- Chromium continues to classify its observed renderer and report successful
  presentation. Its private receipt lives in that generation's IPC directory
  and contains session, generation and Chromium PID. The supervisor validates
  it before publishing the existing session-only `browser-ready` in the data
  directory. A successful GPU probe or a live Wayland socket is not ready.
- Only an auto-mode failure before presentation can request one CPU retry,
  and only once the prior generation's cleanup and evidence archive succeed.
  Structured owner/probe events retain the precise operation and error even if
  the new generation successfully presents on CPU. A fault after presentation
  is not a request to change renderer.

The process topology, scanout and DMA-BUF paths, Weston modules, g29p1 driver,
KO admission, native touch, Bluetooth and media policies remain unchanged.
The browser and supervisor must ship together; the private readiness receipt
replaces their previous session-only handshake without changing the JSAPI.

## Acceptance and next work

Use `test_platform_startup.py`, `test_native_supervisor.py` (including
`--native-gpu-owner-only`), `test_native_gpu_owner.py`,
`test_supervisor_finish.py`, and `test_launch_diagnostics.py` for host evidence.
Source tests do not establish physical output or kernel/driver compatibility.
For Y02-1, borrowed Mali plus a GBM creation failure still means CPU fallback,
not a newly supported GPU route.

The post-refactor host checks passed, including stale generation/wrong PID,
pre-presentation retry, unproven release, actual `gbm_create_device` ENOENT
injection at the external GBM boundary, and A2DP path parity. The isolated
engine build replayed 69 Chromium, two ANGLE and two WebRTC patches. The
production dependency gate and the source-bound CPU and GPU runtime builds
passed. Both runtime variants and JSAPI satisfied the Debian 11 AArch64
provider check. The notice audit revalidated the changed Bluetooth GN file
against the same production dependency list and shipping resource pack.

Native-direction smoke tests on 2026-11-25:

| Device | CPU first presentation | GPU first presentation | GPU route |
| --- | ---: | ---: | --- |
| Y02 | 1.210 s | 2.601 s | Native owner, released after Home |
| Y07 | 1.300 s | 1.917 s | Borrowed system driver, left loaded |
| Y01/Orange | 1.342 s | 2.559 s (repeat) | Native owner, released after Home |

The six passing sessions checked actual presentation, native address-bar
touch, Home, overlay release and the exact pre-session module list. GPU
sessions also checked renderer evidence and scoped Mali maps. Y02 and Y07
returned to their original 1.0.13 beta; Orange returned to its original 1.0.12
beta. Archived package fingerprints matched, with no browser processes or
ADB forwards left.

Orange's first GPU run received presentation at 2.653 s but stopped at the
unchanged-taint gate: loading the out-of-tree `pen_system_heap` changed taint
from 0 to 4096, as confirmed by the kernel log. This round is not counted as
passing. All owned modules were released. The repeat passed the original
gate with taint unchanged at 4096, and included renderer, scope and plane
checks. The flag remains set until reboot; no reboot was performed.

These are bounded smoke measurements, not physical rotation/performance
parity, audio playback, Y02-1 support or true glibc 2.31 firmware acceptance.
The unrefactored merge was checked on the host, not installed as a separate
device reference.

Private build and device receipts: `/srv/chromium-build/glibc231/browser-platform.u3obzoOu`.

The next phases move audio/Bluetooth discovery and routing, then media/capture
discovery, and finally host/IME/input arbitration behind platform adapters.
Chromium retains media sessions, web permissions and text editing. Weston
retains cooperative plane ownership and native touch delivery.
