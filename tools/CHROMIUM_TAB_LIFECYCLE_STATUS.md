# Chromium Logical Tab Departure

## Reproduction (2026-10-16)

`tab-departure-baseline-20261016-a` under
`/srv/wpe-build/chromium-pen/logs/` reproduces the missing protection on engine
`e6e3386d60e0...`: a trusted page registers before-unload, then native New Tab
immediately changes persisted rows from `1|1` to `1|0,2|1` without a dialog.
The failed baseline is retained, not promoted as a passing trial.

## Production Change

`pen_tab_lifecycle.cc` owns selection, creation and closure. Leaving the active
WebContents first calls Chromium's `DispatchBeforeUnload(false)` when required.
Cancel keeps the same logical IDs, active flag and live document. Accept allows
the normal renderer-manager unload flow. Only its `CloseContents` completion
posts the actual tab mutation; destruction is never performed inside the RFH
callback stack. Pages without departure handlers keep the direct path.

The production `TabDeparture` helper tracks before-unload, unload and a ready
operation. Serial plus document epoch guard the posted mutation. Replacement,
cross-document commit, Home and destruction invalidate pending work. Same-
document `replaceState` does not invalidate the document. Only one transition
can be pending; controls and controlled restarts cannot overlap it. Unsolicited
CloseContents does not authorize an unrelated logical-tab change.

Closing an inactive logical tab never dispatches to or reconstructs the active
WebContents. Closing the final active tab creates a fresh logical Home only
after acceptance. Eight-tab limit, ID/close epochs, history stacks and existing
store schema remain unchanged.

## Evidence

- `tab-departure-fixed-20261016-b`: first-SKU CPU/native physical controls pass
  New, Select, active-neighbor Close and last-tab Close, each accepted and
  cancelled. All cancellations keep the document load-time token and active
  IDs. The fixture calls `replaceState` inside every before-unload handler;
  the cancelled document exposes the expected new hash without replacement.
- Inactive Close leaves the active document unchanged without a prompt. After
  the operations there is exactly one live page target, not hidden WebContents.
- The final New operation is left pending at its native before-unload dialog.
  Home exits orderly in 0.775s; read-only SQL after shutdown matches the prior
  tab snapshot. The pending action is not executed during shutdown.
- `tab-departure-fixed-20261016-a` passed the first six decisions but failed
  later because the diagnostic did not close the intentionally retained Tabs
  menu after inactive Close. Only the test's click sequence was corrected.
- Actual production helper tests run under ASan/UBSan: cancellation, duplicate
  completions, stale document epochs, replacement operations and posted serials.
  These do not constitute full Views or RFH sanitizer coverage.
- `tab-departure-library-20261016-a`: two native-UI/Home rounds also pass
  eight-tab creation/restore, rejected ninth tab, inactive/neighbor/last close,
  one live WebContents, HTTP versus file/about title targeting, history and
  bookmark operations, list offset restoration and confirmation cancellation.
  Home cleanup is 0.716-0.726s. This uses the new CPU engine, not an old receipt.
- `tab-departure-navigation-20261016-a`: the new delegate also passes ordinary
  navigation before-unload accept/cancel, all basic dialogs with natural prompt
  IME, reentrancy, actual OOPIF confirm/destruction and Home cleanup. It does not
  certify iframe-triggered before-unload for logical-tab changes.
- `npm test`, ARM64 ABI/runtime checks and the 11,023-target production
  dependency gate pass. No Shell/test dependency or new runtime library was added.
- `tab-departure-final-device-20261016.json` verifies original MiniApp PID/birth
  retained, taint zero, no owned children/modules, disabled plane75 framebuffer,
  no forwards/IPC directories and no remaining test installation.

CPU engine SHA256 (unstripped):
`52cfecf08578b1431da76dad7ac51890a332e4331b2180eb984be48b7b8d08fb`.
Stripped SHA256: `a4ade1fa72ddae48e501555a9db1fbf3354756fed07b723fab8e3836af926486`.
Runtime: `pen-cpu-m150-52cfecf08578-7ab21a57`.
AMR: `packages/miniapp-ohp90cdj/8001779591038450.1_0_0.amr`, SHA256
`ab3d09e00d483a7d17c73eaf5f1efffc80785755c718323d8dfa5c6556714f9a`.

## Current Four-Direction CPU/Mali Acceptance

The later fbb renderer-authority engine now has independent four-direction
receipts: `tab-departure-rotated-gpu-20261016-c` and
`tab-departure-rotated-cpu-20261016-a`. Native/180 use 960x266 with a 44px
toolbar; 90/270 use 266x960 with the 80px two-row toolbar. Each direction
completes nine physical native-control checks: New, Select, active-neighbor
Close and last-tab Close each accepted/cancelled, plus inactive Close. That is
36 checks per path, not results copied from the earlier CPU candidate.

Every Cancel keeps the document token and logical metadata while exercising
same-document replaceState in before-unload. Accepted last Close creates a new
Home; inactive Close leaves the active document intact without a dialog. One
live WebContents remains. Mali composition, advancing WebGL and scoped mappings
are verified in all four GPU directions; the CPU-clean package uses GPU-off
launch and its existing capability guard. This is not a CPU/GPU performance test.

Both paths leave a New action pending in the final 270-degree dialog, then
use real MiniApp Home without an immediate diagnostic SIGTERM. Native exit
records report host_stop/orderly; post-shutdown readonly SQL matches the
pre-Home tabs, proving the pending action was not committed. Cleanup restores
MiniApp, removes the owned test install/forwards/IPC and disables the owned plane.
The GPU recovery receipt checks released resources before normal reboot.

The diagnostic now derives toolbar/list hit points from panel geometry and the
fixture's actual editable control rectangle, rather than native-only constants.
Its fresh-store helper sets only local Home and toolbar preference before
startup; it refuses existing data and creates zero tabs. The real store/helper
runs under ASan/UBSan. Fixture source hashes, helper hash, per-direction
captures, original IDs/tokens and terminal receipts are retained privately.

Two failed harness runs remain failed: `...gpu-20261016-a` reused a close
screenshot filename and hit the capture tool's O_EXCL protection; `...-b`
incorrectly expected rotation to abandon the active dialog fixture. Captures
now include the native dialog ID, and the collector explicitly returns to its
geometry fixture before rotating. Browser URL-preservation behavior and capture
failure checks were not weakened. Only `...-c` passes the complete GPU suite.

Unstripped engine SHA256:
`fbbaf68d126cc016d8f8c9e7adb8756e4070dce2229dbdd3c1ad30b4d0f8064a`.
CPU AMR SHA256:
`a9137364765525bd30ea07a5c767b9404d8ecb81e781a13027abd756c7a78ccf`.
GPU AMR SHA256:
`906ec94dd68f69b4888fdba814d0e2c629b6dd0404ad33adca999e9e0d7e40b2`.
`tab-departure-rotated-npm-final-20261016.log` records passing full host checks.
These packages do not replace WPE or modify its user data.

The new receipt also exposes an exit-metadata defect: JSAPI writes a terminal
LF to display-mode, whereas native menu writes have none. Supervisor rejects
the LF form and reports browserMode=native on normal exit. Physical geometry,
mode persistence and rotation-change handling pass. The separate correction and
new runtime acceptance are below, not inherited from these earlier receipts.

## Exit Direction Metadata Correction

The real supervisor ASan/UBSan test reproduces `rotate90` succeeding but
`rotate90\n` becoming native in `display-mode-exit-baseline-20261016.log`.
Supervisor now removes exactly one optional terminal LF before checking the
same four enum values. The generic private-file/session reader is unchanged;
session IDs and readiness markers do not become whitespace-tolerant.

The actual supervisor regression now covers all four values both bare and
LF-terminated, plus invalid angle, doubled-LF and embedded-NUL rejection. All
other startup-fallback, controlled-restart, parent/child ownership and cleanup
tests pass under ASan/UBSan. This is supervisor coverage, not full Chromium
sanitizer coverage. `display-mode-exit-npm-20261016.log` records full passing
host checks; aiot-cli check exits zero with its existing warnings.

Only the supervisor ELF changes in both assembled runtime inventories. Its
SHA256 is `ed8c557c8691ae95116e46ba03fd7503778e7cfbe28c6e13fca93890d4ed110e`.
The fbb engine, media, drivers and settings remain byte-identical. Fresh source,
ABI/dependency/archive validation produces:

- CPU runtime `pen-cpu-m150-fbbaf68d126c-f0a97cc7`;
  AMR `6b47f7e25f86a6eb8d97aa1f90c2aa278976ffc0045f42fa3ed11002284c4304`.
- GPU runtime `pen-m150-fbbaf68d126c-8d84ef46`;
  AMR `f48b02ca48ec7f3d11a34e7a82db27cde736df38ee8a3d1dd1f19e754fc55d4e`.

`display-mode-exit-cpu-20261016-b` and
`display-mode-exit-gpu-20261016-a` each repeat the 36 tab checks, real rotation
72 transitions and pending-action Home. Both finish with the pulled mode file
containing exactly `rotate270\n` and the same-session exit reporting
browserMode=rotate270, host_stop, code 143 and shutdown=orderly. Readonly tab
metadata remains unchanged by the cancelled pending action; resources restore.
The GPU path again checks actual scoped mappings and advancing WebGL per mode.

The initial new CPU diagnostic (`...cpu-20261016-a`) remains failed: its last
byte check used shell stdout, which this adbd converts from LF to CRLF.
A direct printf observation returned hex `726f746174653237300d0a`; exec-out is
unsupported on this firmware. The final diagnostic uses existing ADB sync pull
and saves the actual file before asserting, not whitespace normalization of
shell stdout. All 36 tab operations had completed in that failed diagnostic,
but only the later receipt proves the complete exit-direction assertion.

This two-line metadata fix does not change geometry, rendering, buffering,
memory policy, keyboard, media or restart semantics. The earlier matched engine
performance results are not a new benchmark of these helper builds. Public
release, physical scanout timing, another SKU and remaining boundaries below
are not promoted by these functional trials.

`display-mode-exit-gpu-recovery-20261016.json` independently confirms no owned
children, modules, plane framebuffer, IPC or forwards before normal recovery,
and stock MiniApp/taint zero afterward. The staging-prune receipt checks all
content against retained AMRs before deleting sixteen duplicate trees
(2187834440 logical bytes, zero mismatches). Runtime/SDK, source, AMRs, failed
observations and rollback material are retained; WPE is unchanged.

## Boundaries

The fbb first-SKU CPU/Mali four-direction tab matrix is covered above; the
original 52 candidate was only CPU/native. Renderer-crash, iframe-triggered
before-unload, another SKU and other theme/locale combinations remain separate
acceptance. Earlier e6 CPU/GPU basic-dialog results do not replace those gates.

The reserved 8450 test package and fresh metadata are isolated from WPE. The
diagnostic helper sets only the local Home before startup; every tab action
uses native UI. No WPE cookies, user tabs or login data are cleared. WPE stays
the default; the native ELF spawn/supervisor chain does not use run.sh.
