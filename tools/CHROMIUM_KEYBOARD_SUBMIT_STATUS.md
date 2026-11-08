# Keyboard Submit And Untimed Sessions

## Superseding Launcher Fix

The earlier AMR below is superseded by
`/srv/wpe-build/chromium-pen/packages/engine-navigation-release-20261101/miniapp-uarpeq88/8001779591038450.1_0_0.amr`
(SHA256 `8bb09a96476142e297a6a666908f6bb915be425a2212be1f7d58ce4dc65db2f0`).
Ordinary index navigation previously supplied an undefined engine, leaving it
vulnerable to native navigation parameter conversion. The launcher now sends
`chromium` explicitly when the option is absent; explicitly unsupported values
remain rejected. A regression fails on the previous launcher and passes with
the fix, including string-converted navigation through the actual frame options.
The current-source launch contract now also binds the launcher source. Packaging,
archive verification and focused lifecycle/display/admission tests pass; no
device install or physical launch was claimed at its initial delivery.

### Physical Launcher Follow-up

The exact replacement AMR above subsequently passes occupied-app preserving
updates and actual launcher-button touches on both online AArch64 devices:

| Device | Session | First presentation observation | Exit |
| --- | --- | --- | --- |
| Y07 `7G12000010905426` | `9d1159819403891f092bd54ebb81b8ae` | 2.232s | `host_stop`, orderly |
| Y02 `MEA2300009007113` | `6c82a4f3053c7e95013c19a390602b7b` | 3.336s | `host_stop`, orderly |

Static, read-synchronized MiniApp primary snapshots locate the real green
launcher button; the actor injects a measured physical touch rather than CLI
launching frame. Fresh session-bound `browser-ready`, live supervisor identity
and nonzero active overlay75 establish native presentation. Both GPU profiles
start; these receipts are not continuous GPU/WebGL or optical pixel evidence.
Home stops the owned browser/Weston/supervisor, disables overlay75 and returns
the module inventory to its original state. MiniApp PID/birth, boot and taint
remain unchanged. Existing data-file hashes are identical across the updates;
no WPE package, user database or Profile is removed. Display power is restored
to its original off state. There is no CDP, cloud game or media workload.

Evidence directories under `/srv/wpe-build/chromium-pen/acceptance/`:
`launcher-engine-y07-20261101` and `launcher-engine-y02-20261101-e`.
Y02's earlier attempts are retained, not promoted: the first stops on transient
a/b slot retirement, the second is intentionally interrupted before touch, and
two read-only admission attempts stop on the firmware-renamed native library.
The final actor waits for slot settlement and verifies the installer's exact
SONAME/RUNPATH rewrite, unchanged code/data/relocations and normalized symbols.
Injected changes to `.text`, `.rodata`, `.rela.dyn`, `.dynsym` and foreign RUNPATH
are rejected. AMR admission, original payload hashes and current-source binding
remain mandatory; installed artifacts are never retrofitted with markers.

Local firmware disassembly independently shows navigation using `JSValueToMap`
and `JS_ToCStringLen2`, supporting the original undefined-to-string diagnosis.
This follow-up accepts the launcher repair only. Natural system-keyboard submit,
all rotations, websites and sustained performance are not requalified here.

## Changes

2026-11-01: ordinary private stock-GPU packages no longer require a diagnostic
deadline. Without capture/CDP flags, packaging resolves timeout to zero. Native
parent-death, Home, startup and owned shutdown guards remain; fault-cohort,
Browser PM and rendering experiments retain their own bounded admission rules.
This does not change public licensing or sandbox approval.

The system-keyboard compatibility adapter previously scheduled another native
close after a natural confirm/cancel. It now retires the UUID synchronously when
receiving the terminal, before queuing result delivery. Teardown in that gap
cannot close the returned host or a newer input session. Explicit host cancel,
external completion and active-session teardown still close their owned window.
If a natural terminal arrives after an external close was queued, it cancels
that close without delivering the detached request's old text to a newer one.
This follows PenChat's natural-terminal ownership, not private IM_PANEL events.

After a keyboard terminal, the frame's hidden timer retains a session only on
fresh, matching native foreground/keyboard/control-center evidence. It neither
manufactures onShow nor grants input permission. Ordinary background expiry,
Home and unload remain effective; stale/foreign evidence cannot retain a session.

## Evidence And Limits

- Nine real KeyboardSession fixture cases cover natural confirm/cancel,
  duplicate results, replacement, explicit close and the terminal-to-delivery
  teardown gap. The old adapter fails the new natural-close assertions.
- Seventeen actual frame/lifecycle fixture cases cover delayed onShow, cover
  removal, stale evidence, native getter reentry, Home/unload and pending starts.
- Nine real packaging-admission cases distinguish untimed ordinary launches
  from bounded fault/PM/rendering diagnostics. Actual supervisor lifetime tests
  retain parent-death, restart-budget and orderly cleanup behavior.
- The launch contract additionally binds KeyboardSession, KeyboardBridge and
  browser lifecycle source, rejecting packages with stale helper implementations.
- ARM64 engine/JSAPI/runtime bytes are unchanged from the audio/local-keyboard
  candidate. Runtime ABI, dependency closure, local keyboard resource bindings,
  archive payloads and current-source launch contract pass.
- These boundary fixtures do not certify natural system-IME dismissal on every
  firmware. The ordinary package still defaults to the Chromium local keyboard;
  no physical system-IME submit acceptance is inferred from installing it.

Repository checks completed in segments: the npm prefix, corrected packaging
fixtures/obsolete bounded-stock assertion, and the remaining check script ending
in `check_repo: all checks passed`. Final JS, packaging and manifest tests were
rerun after the pending-close repair and tightened helper bindings. There was no
final single uninterrupted `npm test` exit0; conditional hardware skips remain
skips rather than device acceptance.

Final AMR:
`/srv/wpe-build/chromium-pen/packages/keyboard-submit-release-20261101/miniapp-ypcg_m0m/8001779591038450.1_0_0.amr`.
SHA256 `289f30ac629d3d3d1b122ad24904acca3b03bfb8c391f86924d243a00d53ac3b`.
Its archived props are timeout zero, diagnostics false, capture false and
keyboard renderer `chromium`.

## Device Delivery

Y07 `7G12000010905426` and Y02 `MEA2300009007113` both return final install
`ret=0`. Their active `b` slots report Chromium, timeout zero, diagnostics/capture false
and the local Chromium keyboard. All pre-existing data-file hashes remain
identical to the earlier device-local backups; no uninstall or data reset was
performed. Installed frame bytes match the final archive, and installed launch
contracts match all current critical helper sources. Both return index start
`ret=0`, with MiniApp273/224 and taint0/4096
unchanged, and no browser/Weston/supervisor left running. Transfers are removed;
original backups remain. Orange is offline.

No real system-IME submit cycle or long-lived browser workload was run in this
delivery. Thus zero-timeout native lifetime tests and package settings are
verified, but physical firmware-specific submit/return remains pending.
