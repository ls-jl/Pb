# Native Chromium MiniApp Session Status

## Scope And Architecture

This batch builds on `21de27d` and implements the user's request to stop using
`run.sh` for the new Chromium integration. WPE appId `8001779591038449`, its AMR,
runtime and installed native library remain unchanged. No public release or
permanent engine switch is approved by this evidence.

The new chain is:

`8450 launcher -> frame hole -> browserPlayer -> posix_spawn -> browser-spawn ELF -> browser-supervisor ELF -> Weston + pen_browser`

- `prepareRuntime({workspace, engine: 'chromium'})` validates the single engine
  under `assets/browser-runtime`. HaasUI drops ZIP execute bits, so it restores
  only the explicit executable set; library names and bytes are not rewritten.
- Chromium start rejects an overlapping live/stopping session. A random session
  ID and PID birth/group identity are atomically recorded in private files.
- `getBrowserStatus({workdir})` is read-only and reports session, state, reason
  and PID. `ready` requires the Views compositor's successful presentation
  callback and a matching session receipt, not just a live process.
- Stop signals the native supervisor and returns without waiting on MiniApp's
  JS thread. The supervisor stops/reaps its child groups before GPU cleanup.
- Codes 73/75 restart native children without changing supervisor identity;
  72 returns a rotation receipt to the shared MiniApp display resolver; 74 exits.
- GPU probing/module ownership is an auxiliary `gpu-session.sh` process, not the
  main supervisor. Browser/Renderer environments remain neutral; GPU launcher
  and Weston receive Mali-specific environments only.
- Each generation uses an exclusive 0700 `/run/pen-browser-<session>-<epoch>`
  namespace. After child groups stop, inode-checked cleanup removes only known
  owned socket/lock names. Profiles, keyboard messages and status stay in data.

The native launcher is intentionally cooperative-only and development-no-sandbox.
The older shell entry remains for pinned diagnostic artifacts and Content Shell;
new Pen Browser AMRs contain no `assets/browser-runtime/run.sh`.

## Failures Found And Fixed

1. Installer execute-bit loss initially prevented launching the packaged engine.
2. System logical calibration `(0,107)` on the 270-degree first SKU was incorrectly
   passed as DRM `(0,107)`, placing a 960px buffer outside the CRTC. The shared
   display resolver now maps this device calibration to physical `(107,0)`.
   Other orientations have fixture coverage, not hardware acceptance.
3. A capture socket left in the persistent workdir prevented the second output
   from enabling. Generation-scoped IPC fixes re-entry without deleting a
   foreign socket or clearing Profile data. Tests retain a fixture capture socket
   on child exit and verify native cleanup.
4. Normal/rotation restarts no longer force the launcher's default URL over a
   restored Chromium tab: absent explicit navigation uses `about:blank` as the
   startup placeholder and native session restoration remains authoritative.
5. Native controllers/keyboard sessions are outside Vue's observable template
   state. Delayed readiness, replaced sessions and rotation callbacks retain the
   existing generation guards.

## Verification

- Full `npm test`, production spawn and native supervisor ASan/UBSan passed.
- Host fixtures execute the actual native supervisor with fake child programs:
  73/75 stable identity, GPU versus Profile restore semantics, 74 cleanup,
  SIGTERM cleanup, neutral environment and IPC generation cleanup. These are
  not GPU/MPP hardware tests.
- Chromium source/17-patch replay, production dependency gate, explicit overlay
  receipt, ARM64 ABI and dependency closure passed. Runtime has 85 verified ELFs,
  one Chromium engine and no WebKit ELF. New package archive bytes match its
  runtime manifest and staged JSAPI.
- Device: `MEB0400008900794`, actual aarch64 dictionary pen, kernel 5.10.160,
  first SKU `960x266 / direction=270 / DRM=480x960`.
- Successful receipt: `/srv/wpe-build/chromium-pen/logs/native-miniapp-20261014-d/receipt.json`.
  Two fresh native sessions presented UI in 0.867/0.910 seconds; Home cleanup
  took 0.537/0.529 seconds. Retained owned-plane captures and DRM state were
  recorded. This is not a three-run performance or physical composite-plane
  acceptance claim.
- MiniApp PID 1829/birth 1331 remained running and unpaused. Children, IPC dirs,
  test app installation and temporary transfer/capture files were removed.
  No GPU modules were loaded; kernel taint stayed zero. Test data is retained
  for nondestructive re-entry, not substituted for WPE data.
- Candidate archive:
  `/srv/wpe-build/chromium-pen/packages/miniapp-xrfco91p/8001779591038450.1_0_0.amr`.
  SHA256 `ab8b0f1a6c30f781b71d85ea1ec687ca661314cc726209abf405547d3dc85dc9`.
- Runtime: `/srv/wpe-build/chromium-pen/runtimes/pen-m150-c1eda6cfe6e0-25b15f9d`.
  Staged JSAPI SHA256 `5a620bcffd7f04ffb0507e9c7b5bcb358bf07593dc7e67c4f4e58ee9d4b69567`.

Earlier `-a/-c` trials failed and were restored; their partial proof must not be
counted as complete re-entry acceptance. Private raw logs/ELFs/AMRs are not Git
inputs. The separate production status file's unrelated local edits were retained.

## Remaining Gates

The full adaptation goal remains active. This package deliberately disables input
until configured evdev, foreground/control-center arbitration and native IME are
connected to the actual host rather than the diagnostic broker. Triple-two-finger
gestures, all four hardware directions and the second SKU remain unaccepted.

Actual GPU toggle/restart, probe-versus-first-frame failure recovery, module
cleanup under faults, Profile/Guest/Cookie/UI controls, explicit WPE-to-Chromium
read-only import, language/UA behavior, local MPP/WebRTC/system volume and repeated
performance tests still require verification in this integrated package. Graceful
browser-state flushing on host stop, continuous screen ownership and replacing
the development 600-second limit are also follow-up work. No-sandbox and the
disputed private media plugin still block public delivery.

## Integrated Input Follow-Up

The subsequent configured-seat batch adds an explicit `--touch` integration
package; the ordinary builder still defaults to input off. Session-scoped
foreground permission and first-SKU CPU input now have hardware evidence in
`CHROMIUM_HOST_INPUT_STATUS.md`. This does not promote other directions, GPUs,
firmware backends or performance gates.

## Native GPU Follow-Up

First-SKU native Mali presentation, WebGL and actual scoped mappings now have
hardware evidence. The real Appearance switch has also been exercised off/on
without changing supervisor/session identity or the active URL. Readiness and
startup-failure fixes are documented in `CHROMIUM_NATIVE_GPU_STATUS.md`;
other rotations, hardware fault handling, full media/IME/data and performance
remain separate gates. The full adaptation goal is not complete.
