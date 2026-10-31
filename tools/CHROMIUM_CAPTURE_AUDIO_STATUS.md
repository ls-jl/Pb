# Chromium Native Audio Capture Status

## Scope (2026-10-19)

Real microphone capture now works in the isolated CPU test app on the MEB
ARM64 dictionary pen. Ordinary packages still deny local capture. Camera,
MediaRecorder, WebRTC sending, automatic mixer routing, acoustic quality and
second-SKU acceptance are **not complete**. This is not public-release approval.

The implementation uses Chromium's native media delegate and MediaStreamUI,
not injected JavaScript permission dialogs or a recording subprocess. Sources
are `chromium/embedder/pen_capture_sessions.{h,cc}`, `pen_capture_leases.h`,
`pen_capture_permissions.{h,cc}` and `chromium/shared/pen-capture-host.h`.

## Admission And Resource Ownership

- A trusted native webpage tap is consumed once for each new permission prompt.
  Cached grants remain scoped to their live document and origin. Camera, screen
  capture and PTZ are not admitted by the audio prototype.
- Diagnostic audio requires the explicit private, owner-matched mode0600
  `capture-audio-device` file, a bounded diagnostic session and canonical
  `plughw:C,D` text. The supervisor rejects malformed/conflicting markers.
  The renderer's preflight is complemented by browser-side device/stream checks.
- Admission requires the same session's fresh native MiniApp foreground scene,
  not just WebContents visibility or pixel compatibility. Reads run off the UI
  thread every100ms, with at most one pending task; source evidence expires
  after500ms. Missing, unsupported, stale or blocked evidence revokes capture.
- A bounded four-entry ledger owns pending/live streams. Stop callbacks are
  detached before invocation; late starts are stopped rather than resurrected.
  Native Stop, control-center coverage, navigation, document destruction and
  Home revoke the relevant grant and stream. A visible Stop badge also covers
  pending starts and remains available in fullscreen.
- The test harness changes `Capture MIC Path` only after native consent, only
  from an initially closed/MIC OFF state. It conditionally restores the route
  after browser exit and verifies unchanged playback volume. **This manual,
  MEB-specific harness is not the future production routing broker.**

## MEB Framework Compatibility

The original native scene adapter admitted only the verified Y07 firmware.
MEB therefore initially failed safely before opening a PCM. A second issue was
its absent optional `vue` configuration: an edge threshold of zero classified
every scene as blocked even when the native facts were complete.

`BrowserFrameworkMeb.h` adds a separately verified ABI profile, not a model-name
guess or a universal offset delta. Its38 metadata rows cover36 complete function
fingerprints plus two RTTI locations behind a verified module anchor. The exact
private firmware reference SHA256 is
`2baaeac4c3cd6d6b990a5694431a367d8946d6ce7631a6929e92de5d64f0f4f4`.
`tools/diagnostics/verify_framework_meb.py` reproduces the checks without
copying vendor executable code into the repository. Unknown firmware remains
unsupported. Missing optional configuration uses the verified constructor's
20px edge default; explicitly malformed values remain fail-closed.

Project-owned JSAPI C++ symbols are hidden per source file so old framework-
cached plugin generations cannot interpose those helpers. The vendor SDK's
entry points and unload behavior are unchanged. No forced unloading, MiniApp
restart, framebuffer grab, modeset or module loading was used.

## Physical Test Evidence

Device MEB, system960x266/direction270, MiniApp PID2752/birth5863221:

| Test | Actual result |
| --- | --- |
| Native Stop | 6144 audio frames; real input track ended; PDM closed |
| Control center | 14336 frames; authority loss ended track and closed PDM |
| Home with live stream | 13312 frames; orderly cleanup in0.693s |
| Input format/owner | 48000Hz/two channels; owned Chromium AudioService PCM |
| Protective8s timeout | Did not trigger; not counted as native Stop success |
| Consent regression | Deny/Allow preflight, OOPIF denial/removal, navigation, Home |
| Actual prompt expiry | 30.004s in native timestamps, then NotAllowedError |
| Ordinary, no diagnostic flags | Two physical launcher/IME/power rounds passed |

RMS/peak statistics were nonzero; raw microphone samples were not saved,
monitored through speakers or sent off-device. This does not prove two healthy
physical microphones, intelligibility, mono negotiation or echo cancellation.
An additional no-gesture retry did not reopen a prompt, but a host-authority
gap overlapped that attempt; token consumption is independently covered by
production-helper tests rather than inferred solely from that physical case.

All tests used a fresh8450 app and loopback fixture. WPE data and the connected
Xiaomi6 phone were untouched. Afterwards the app, owned processes, fixture,
test forwarding and planes were removed; MIC OFF, playback volume, original
MiniApp identity and kernel taint0 were preserved. The pre-existing tcp19317
forward remains owned by its original session.

The separate ordinary CPU package has no CDP, capture lease, fixture URL or
diagnostic deadline. Auto backend discovery learned global from an actual
terminal callback; reentry retained it. Natural keyboard confirm and cancel,
all tested native menu hits, renderer status, power exit74 and the restored
launcher label passed. Single-sample readiness was1.420/1.171s and power cleanup
0.733/0.748s; these are not comparative performance claims.

## Reproducible Private Artifacts

Paths below are relative to `/srv/wpe-build/chromium-pen/`; receipts/logs are
private device evidence and are not committed.

- Runtime: `runtimes/pen-cpu-m150-34b70d142315-35de59ce`.
- Packaged engine SHA256:
  `b7fa51fda4eb8dcb41a8c6ebac9f6d082570a1541d846220511dc5b327b8cf2e`.
- Runtime manifest SHA256:
  `352ae07e53ebe30dce51ddf6b8a1f15a8d521cddd2175cdf77ee85e0e67a8c65`.
- Audio AMR: `packages/miniapp-7ffr81e5/8001779591038450.1_0_0.amr`, SHA256
  `6123fb864724773bab113792ac7433dc95f944354a047b5a545e3e00f34e203c`.
- JSAPI: `/srv/wpe-build/stage/jsapi-capture-owner-meb-default-20261019/`, SO SHA256
  `c47abb1d2ce6c35f0c4fb057ce2f276cb1d882632e92ee7f946682f18d57b82b`.
- Platform: `platform-capture-owner-20261019`, rebuilt for the shared wire header.
- Audio receipt: `diagnostics/capture-audio-native-default-20261019/receipt.json`,
  SHA256 `3c1c25b474aeb98a789b9610d0f7ddd2f0a4f663e362d71ab425b702282299c0`.
- Consent receipt: `diagnostics/capture-owner-consent-regression-20261019/receipt.json`,
  SHA256 `4fe566ffe03e3626cd1f000f16eedcb9cfa1fce1156163d356741c582f2b9169`.
- Full test log: `logs/capture-owner-npm-default-20261019.log`, SHA256
  `b18e72dacc5dc9cfdc77a680f47efadb47e99537d9e8f6dc0c566df02637ed72`.
- Ordinary AMR: `packages/miniapp-is_3eqd8/8001779591038450.1_0_0.amr`, SHA256
  `9b2f92b6fc11fdf6c57e84ec3600a3571a560913545f1d64f264aa1c025e22b6`.
- Ordinary receipt: `diagnostics/capture-owner-ordinary-20261019/receipt.json`,
  SHA256 `b200c616f665fe19fad73790fe9d3e69a85e0ac5c6208322595de01ae63c4d3a`.

ARM64 compilation,29-patch/overlay verification, production dependency admission,
77-ELF ABI/dependency validation, `npm test` and `npm run check` passed.
Production host-file, activation, lease and supervisor helpers were exercised
under ASan/UBSan; this does not mean the whole Chromium binary was sanitized.
Failed safe scene-discovery attempts remain in the corresponding private
`capture-audio-native-*` receipts; no old manifest was rewritten.

## Next Gates

The subsequent [native route ownership batch](CHROMIUM_CAPTURE_ROUTE_STATUS.md)
removes the harness mixer setter. Its own evidence is tracked separately;
the artifact hashes and manual-route boundary above remain historical facts.

1. Own the ALSA route in a production broker; derive supported input endpoints
   from verified device metadata, restore only owned changes after PCM closes,
   and test crash/foreign-recorder races. Remove the test harness dependency.
2. Validate constrained mono, selection, signal quality, repeated capture and
   foreground recovery on MEB and the independently connected Y07 firmware.
3. Implement native V4L2 MPLANE/stepwise-size capture for the measured camera;
   then test MediaRecorder and local WebRTC sending, not cloud-game time.
4. Continue direct MPP H.264/H.265 and encoder capability work, matched driver
   patches, licensing and release gates. A missing encoder/GPU node is not a
   reason to force a KO or advertise an unverified codec.

The original full Chromium browser adaptation goal remains active.
