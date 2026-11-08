# Chromium Toolbar Gesture Integration

Standalone source location, 2026-10-31: the recognizer now lives at
`chromium/platform/browser-touch-gesture.c`, with origins recorded in
`chromium/shared/source-origins.json`. The old path below belongs to the
historical platform receipt; relocation does not qualify a new backend or
change this report's hashes/results. See [source boundaries](REPOSITORY_SNAPSHOT.md).

## Production Chain

This batch follows `3184f85`. The cooperative seat adapted decoded contacts
to the existing `wpe-drm/browser-touch-gesture.c` recognizer, before Wayland
dispatch. That file is compiled directly and included in the platform receipt;
there is no forked copy of its recognition rules.

The bridge keeps normalized panel-native positions, a bounded replay queue and
independent monotonically allocated wire IDs. Single-finger input passes
speculatively; arrival of the second finger cancels the speculative stream before
UP can generate a click. Failed candidates replay at their original relative
intervals on the compositor event loop, not as one synchronous burst. Foreground
loss/disconnect clears candidates and replay and cancels delivered contacts.

The shared thresholds remain 160ms pair formation, 350ms taps, 28px movement,
48px unordered position drift, 800ms inter-tap gap and 500ms quiet completion.
Success sends native F9 through the configured seat's keyboard focus. Views
consumes both key edges, closes panels and toggles the real content inset. The
page does not receive F9. Fullscreen API stays active when showing/hiding chrome.

The Appearance immersive-gesture switch now has real behavior. Views publishes
the private one-byte `toolbar-gesture.enabled` policy on navigation, fullscreen
and relevant preferences; the supervisor removes stale policy each generation.
The seat reads policy per normalized frame/timer, not per raw ABS event. Disabled
immersive mode passes contacts through instead of consuming a gesture and merely
ignoring its final notification. Ordinary-page gestures remain enabled. Cloud
host recognition is limited to the existing ys/yunys.mihoyo.com browser paths;
no cloud game was entered for tests.

## Verification And Failed Evidence

- The actual bridge and shared recognizer pass ASan/UBSan: simultaneous and
  staggered pairs, speculative cancel, immediate single tap, timed drag replay,
  quiet acceptance, visibility reset and disabled passthrough.
- The actual seat adapter is exercised too, including ordinary DOWN/FRAME/UP;
  its host test is not limited to an isolated recognizer model.
- Full npm test passed; production dependency gate, 17-patch replay, overlay,
  ARM64 ABI/closure and single-engine archive verification passed.
- Native trial `native-gesture-20261015-a` failed its initial click. It was
  restored and must remain failed. Root cause is not proven: startup/recovery's
  50ms permission clearance is a candidate, not an established diagnosis.
- Added private diagnostics capped at 16 decoded and 16 delivered events per
  seat, enabled only by explicit diagnostics. Successful trials demonstrate
  matching decode/dispatch and must not be used to erase the earlier failure.
- First-SKU CPU trials `native-gesture-20261015-b/-c` passed on aarch64 serial
  MEB0400008900794 (960x266, absolute rotation 270, kernel 5.10.160). Private
  receipts are under `/srv/wpe-build/chromium-pen/logs`.
- Three pairs show/hide the toolbar and switch innerHeight 266/222. Successful
  candidates produce no extra web click and no web keydown. A fourth touch
  within the quiet period prevents a toggle and follows the replay path.
- Trusted local Fullscreen hides the toolbar, three pairs temporarily show it
  without leaving fullscreen, and another gesture hides it. Trusted exit works.
- The real native Appearance toggle reaches the recognizer: disabling keeps
  height/fullscreen unchanged and exposes normal contact events; re-enabling
  restores toolbar toggling. This is not a direct SQLite or DOM modification.
- Basic scrolling, multitouch, control-center coverage and physical global IME
  Q/confirm remain functional in this package. These tests do not establish
  Chinese/selection/OOPIF or textarea-only firmware acceptance.
- Native sessions in `-c` present UI in 0.867/0.920s, Home cleanup takes
  0.542/0.535s. MiniApp remains unpaused PID 1829/birth 1331. Owned processes,
  IPC, transfers, test installation and ADB forward are removed; fixture server
  stops. Kernel taint is zero, GPU modules are not loaded. WPE AMR/lib hashes
  remain the frozen baseline; no Douyin or cloud game was opened.

Test package: `/srv/wpe-build/chromium-pen/packages/miniapp-apvc5l_q/8001779591038450.1_0_0.amr`,
SHA256 `5899b204d0f91d46eaaf70101894acf1349f617d00a49433b7fdf467fa92f9a3`.
Runtime `pen-m150-dc7ad1ba43f2-e51a72dd`, backend SHA256
`0991035f5b0b4bb55858726e580d38d314c119799f9918099e37e49a0cf5e5e2`.

## Remaining Gates

Full objective remains active. Investigate the failed first admission without
weakening visibility checks; profile the roughly 7ms alpha reader and replay
under input floods. Overflow/timestamp discontinuities, held-contact transition
stress and repeated gestures still require broader verification.

GPU/scoped, portrait and all four hardware directions, a second SKU, real game
input, complete native IME/data/settings/media and performance acceptance remain
unfinished. Public safety/license gates and development sandbox limitations are
unchanged. This batch proves the named first-SKU CPU tests, not complete cutover.
