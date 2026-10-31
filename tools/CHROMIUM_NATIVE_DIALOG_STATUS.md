# Chromium Native JavaScript Dialogs

## Reproduction And Implementation (2026-10-16)

The independent Views embedder previously inherited the null default
`GetJavaScriptDialogManager()`. With no DevTools Page handler, an ordinary
trusted alert returned immediately without native UI. The retained baseline
`native-dialog-baseline-20261016-a/receipt.json` records that failure; it is
not an accepted device result.

`pen_web_dialog.cc` now supplies a native Views dialog manager. The modal
surface is a child of the existing root, not another fullscreen Wayland
top-level. It displays the caller origin, a bounded scrolling message and
localized controls. Prompt editing uses the existing native Textfield/system
keyboard bridge. Keyboard confirmation edits the field; the separate native
dialog Confirm or Cancel resolves the webpage callback.
Standalone launches without the system-keyboard bridge keep native prompt
editing available without dereferencing an absent bridge. Enter during an
active native IME composition is left to the editor, not dialog acceptance.

The active callback is detached before removing controls or running page
code. Request serials reject stale callbacks; navigation, frame destruction,
WebContents replacement and shutdown cancel the owned dialog. Native panel
input is blocked while the modal is visible. Controlled shutdown bypasses
before-unload blocking; ordinary before-unload uses a localized confirmation.

## Evidence

All receipts below are under `/srv/wpe-build/chromium-pen/logs/`.

- `native-dialog-fixed-20261016-a`: CPU, native 960x266, first ARM64 SKU.
  Physical controls passed alert, accept/reject confirm, prompt `abc -> abcq`
  through the real global keyboard, prompt cancellation, reentrant dialogs,
  navigation cancellation and Home with an alert still open.
- `native-dialog-final-20261016-b` repeats all those checks on the final
  null-bridge/composition-guard build below; it also passed.
- `native-dialog-extended-20261016-a` verifies actual before-unload cancel and
  accept after trusted activation, plus a `localhost` child under a `127.0.0.1`
  parent. `Target.getTargets` confirms a separate iframe target. Its confirm
  result reaches that child; removing the child while its next dialog is open
  closes the native surface. The retained image labels the child origin, not
  the parent origin. The owned loopback HTTP process is stopped afterward.
  `native-dialog-extended-final-20261016-b` repeats these checks with the final
  responsive fixture and shared geometry-based collector committed here.
- `native-dialog-rotated-cpu-20261016-a` repeats six basic outcomes in all four
  directions: alert, accept/reject confirm, natural global prompt confirmation,
  dialog cancellation and reentrant dialogs. Native controls use delivered
  geometry; fixture controls use their actual DOM rectangles. Portrait is
  266x960 with an 80px toolbar; landscape is 960x266 with a 44px toolbar.
- `native-dialog-rotated-gpu-20261016-a` passes those same 24 outcomes with
  actual Mali GPU composition, making 48 CPU/GPU rotated outcomes. Each mode
  reports enabled GPU compositing, Mali-G52 WebGL and 59-60 additional WebGL
  frames during its one-second progress check. Live maps put Mali only in GPU
  and Weston, never Browser/Renderer/Zygote/utility. These are functional
  checks, not complex-page FPS, startup-regression or physical tearing proof.
- `native-dialog-matrix-recovery-20261016.json` verifies no owned process,
  plane framebuffer, module, forward or IPC namespace before normal reboot,
  and taint zero afterward. `native-dialog-matrix-final-device-20261016.json`
  repeats read-only cleanup checks after the final CPU loopback trial.
- The collector never enables the CDP Page domain or handles its dialogs.
  Read-only probes before/after completion do not substitute for native UI.
- Final first-present ready: 1.090s; Home cleanup: 0.758s. The receipt reports orderly
  host-stop, original MiniApp PID/birth retained, taint zero and no owned modules.
- The native completion/geometry helper runs under ASan/UBSan, including stale
  serial, reentrant replacement and owner destruction. Fixture and collector
  preflight tests cover trusted controls and preservation of existing data.
- Full `npm test`, ARM64 ABI, runtime/source manifest and the 11,023-target
  production dependency gate passed. No Content Shell/test dependency was added.

Engine SHA256 (unstripped):
`e6e3386d60e004e57572e6f7afb81d09e80615d4185b29e66378003f55428288`.
Stripped engine: `0da00839ddd59b7ad25d2c7115546341a51956b3df5cdf6366fac8e159cb2c54`.
CPU runtime: `pen-cpu-m150-e6e3386d60e0-7ab21a57`.
Test AMR: `packages/miniapp-6f87sn2p/8001779591038450.1_0_0.amr`;
SHA256 `8e75546eff5b5e3d3b8db99bfa4aad12a3dbbe548ae12e8bb0dc7a67504a9dec`.
`native-dialog-final-device-b-20261016.json` separately verifies no owned
children, plane framebuffer, modules, IPC or forwards remain and the original
MiniApp process is still running. The test installation is absent.

## Remaining Acceptance

Long messages, real IME composition, English/dark modal rendering and the
second SKU remain separate acceptance items. The before-unload result covers
ordinary navigation. The newer CPU tab-lifecycle candidate adds explicit
before-unload/unload handling for logical-tab changes; see
`CHROMIUM_TAB_LIFECYCLE_STATUS.md` for its separate baseline and acceptance.
The retained e6 GPU matrix must not be treated as proof of that change. The isolated-frame
trial covers confirm and destruction, not all iframe dialog/input combinations.
Sanitized helper tests are not full Views lifecycle coverage. Existing
textarea-firmware, external keyboard dismissal and general selection/composition
limitations remain separate.

## Repeating The Checks

Use only an unoccupied app 8450 with entirely fresh test data and the matching
sealed package receipt. Collectors reject another architecture/SKU, an occupied
package or existing browser data before install or cleanup.

`miniapp_session_trial.py --dialog-actions --dialog-extended-actions` requires
the explicit loopback `dialog-seat.html` package and owns its bounded native
HTTP fixture. `miniapp_rotation_trial.py --dialog-actions` requires a
`rotation-seat.html?dialog=1` package; add `--gpu-actions` with the GPU package
whose URL also includes `gpu=1`. Both require their normal serial/archive/output
and fixture-directory arguments. Fixture HTML remains outside the AMR.

The guarded preflight tests cover mismatched workloads, wrong origins, mixed
scenarios and existing data. The Node fixture test checks trusted activation
and real before-unload handler registration, not Chromium's native dialog code.
Device receipts and retained owned-plane PNGs provide the native evidence.

WPE stays the default. This is still app 8001779591038450 with a native ELF
spawn/supervisor chain, no run.sh and the development sandbox exception.
