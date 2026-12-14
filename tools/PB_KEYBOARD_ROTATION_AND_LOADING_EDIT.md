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
# Keyboard Rotation Inhibition And Loading Address Edits

## Source Changes

- The existing orientation client publishes a bounded, private keyboard lease
  on its existing 50 ms sequence. It queries the actual local/system keyboard
  owner, covering the fullscreen preview, docked keyboard and official handoff.
  The record is bound to the browser session and startup generation.
- Weston pauses automatic orientation while the keyboard owns editing. A
  missing, invalid or older-than-400 ms record also inhibits automatic changes;
  manual selection and rollback remain possible. The saved automatic/locked
  preference is not changed by this temporary inhibition.
- Opening/closing editing invalidates the automatic pose filter and pending
  automatic target. Closing therefore requires a new stable pose, rather than
  immediately replaying an orientation accumulated during typing. Web sensor
  delivery keeps its independent foreground/permission policy.
- Ordinary address publication now respects actual Views focus as well as the
  established keyboard session. This closes the focus-to-keyboard-open window
  (the existing open timer is 80 ms) in which a background navigation or error
  commit could replace the user's draft and selection. The same guard is used
  by navigation publication and toolbar/security refresh.

## Focused Checks

- `bash chromium/tests/test_orientation.sh`: production transaction/rollback,
  keyboard lease, expiry, foreign session/generation, missing record, sensor,
  calibration, IPC cleanup and orientation UI checks pass with the applicable
  ASan/UBSan fixtures.
- `python3 chromium/tests/test_local_keyboard_actions.py`: current production
  action, native focus recovery, selection, composition, Unicode, clipboard,
  late callback and refresh-budget fixtures pass. This does not substitute for
  physical key/focus validation.
- `python3 chromium/tests/test_address_edit_navigation.py`: real commit and
  toolbar-address publication are executed together; focused pre-keyboard
  edits and error commits keep the draft. Restoring the old guard fails the
  explicit negative control.
- Changed embedder translation units passed actual ARM64 syntax checks. No
  new engine link, AMR or candidate installation is implied.

## Ordinary Y02 Existing-Package Investigation (2026-12-08)

Only ordinary Y02 was operated; Y07 was not accessed for testing. The existing
installed diagnostic binary, not a rebuilt candidate, was used. The first
window ended with its original diagnostic timeout (exit 124), not a backspace
crash, and is not a completed sample.

A fresh window tested real evdev taps/held backspace with renderer readback
and retained DRM captures. A local single-line field decreased from 6 to 0
UTF-16 units; a multiline `A + emoji + B` case decreased 4, 3, 1, 0; selected
text deletion left the expected 2 units. The fullscreen preview followed the
same native edits. Address-field native backspace and insertion also worked
in the captured window.

After the user clarified the sequence, three additional loading cases were
run: delayed main response, committed-but-unfinished response, and Google
navigation followed by address editing, held deletion and replacement
submission. The native UI and browser control channel remained responsive.
The reported persistent stall was not reproduced, so the focused-address
race fix must not be described as proof of the stall's complete root cause.

No real input/clipboard text or device identifiers are recorded here. Private
captures and length/count-only samples remain outside Git. The original page
was restored before normal return to the launcher; browser/Weston processes,
contacts, this trial's forwarding, HTTP server and copied capture helper were
cleared. No user data, application package, system library or kernel was
replaced. The source changes above still require a rebuilt-package device
trial.
