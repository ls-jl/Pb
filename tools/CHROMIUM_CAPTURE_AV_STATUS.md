# Native Combined Audio/Video Capture

2026-10-19 continuation of the native camera, microphone-route and capture
authority work. This is private, timed diagnostic acceptance, not completion of
the Chromium migration, public capture enablement, or a release-safety claim.

## Production Changes

One native `getUserMedia({audio,video})` request now selects both physical
devices before returning success. The whole source mask must have current
origin/document consent and fresh host authority. Missing devices or late
revocation cannot silently turn the request into partial success.

Each lease tracks its remaining audio/video bits. Stopping audio releases its
route ticket without retiring a live camera; stopping video preserves a live
microphone and its route. The last physical device retires the lease. The native
Stop indicator reports the remaining mask and stops all remaining devices.

The pinned upstream `MediaStreamUI::OnDeviceStopped` path handles desktop
sources, not physical devices. Physical CLOSING/ERROR notifications therefore
use the upstream `MediaObserver`, carrying process/frame/page-request ID and
origin from IO to UI. Only the UI thread accesses the BrowserMainParts weak
pointer. Per-live-frame request high-water marks, WeakDocumentPtr and origin
checks reject replayed, stale or detached events. No new engine API or duplicate
media protocol was introduced.

The production ALSA probe now admits both measured RK817/PDM link identities
(`rk817-hifi-0` and `rk817-hifi-1`). Card/device numbers come from the explicitly
selected PCM and `/proc/asound/pcm`, not model strings. Duplicate/conflicting
PCM entries, dummy/amp paths or unknown topology fail closed. The existing
native mixer metadata checks, exclusive ownership, durable journal and
conditional restoration remain required; no gain or volume write was added.

## Y07 Evidence

The independently identified pen was `7G12000010905426`, AArch64 kernel
5.10.160, display568x1210/direction180. Its measured input is `plughw:1,0`
with `Capture MIC Path` on controlC1; playback Master remains on card0.

The first trial deliberately remains recorded as **failed**: video23 advertised
752x440 NV12 and queued successfully but delivered zero browser frames. Audio
did produce callbacks; failure cleanup restored MIC OFF and the camera format.
Advertised format and successful STREAMON are not proof of an active camera.

A separate three-frame V4L2 MMAP probe established that video30 actually streams
at its unchanged 3264x2448 NV12 format. The browser trial then used that source
without S_FMT, S_PARM, ISP controls or sensor reconfiguration. Its existing
128MiB native pool bound was not raised. This full-size diagnostic is **not**
the final low-memory/performance configuration.

The following checks passed in the native-portrait CPU trial:

| Check | Result |
| --- | --- |
| Native Deny and no-physical-gesture retry | No capture admitted |
| Joint Allow | Actual 48kHz/stereo audio callbacks and camera VideoFrames |
| Stop only audio | Camera continued; PCM closed and MIC OFF |
| Stop only video | Audio continued; route remained owned |
| Native Stop | Both remaining tracks ended; route restored |
| Physical control center | Both tracks revoked; no background capture |
| Owned camera-service SIGKILL | Audio survived and continued callbacks |
| Owned AudioService SIGKILL | Camera survived and continued frames |
| Home with both live | Orderly exit143 and cleanup in0.661/0.656s |

Each positive phase required at least five actual video frames and4800 audio
frames, not merely a live-track label. Frame settings reported3264x2448/30fps;
the declared frame rate is not a sustained throughput measurement. Every
VideoFrame was closed immediately; no image/audio recording or transmission
occurred. The12s fixture guard did not fire. MiniApp PID/birth and playback
volume were preserved, the original camera format was unchanged, kernel taint
stayed0, and the owned test package/processes/plane/forward were removed. No
GPU module was loaded and neither phone nor WPE data was touched.

A second full run repeated all seven positive phases without the independent
host-observation diagnostic process and passed. Thus the observer was not
needed to make production capture work. These are two short, native-portrait
CPU runs, not long-session, all-rotation or all-device acceptance.

## Artifacts And Tests

Paths are relative to `/srv/wpe-build/chromium-pen/` unless stated otherwise.
Private receipts/logs are not committed.

- Runtime: `runtimes/pen-cpu-m150-ad80f3a2a60f-17fb92e9`.
- Runtime manifest SHA256:
  `1bd13447d749f6c2bacb8fcdefecddb2a1dfff90a9c90dfd03326ecf072412ad`.
- Unstripped engine SHA256:
  `ad80f3a2a60f18b3ffd277d294b0f77fd5634409f11cf506ae095d904c3e492a`.
- Packaged engine SHA256:
  `0f01f7321afafdc0c04894d9c5f77549bdad9fb6b6168ec6dfc038807e15db74`.
- Supervisor SHA256:
  `67d6b9b635132c77eb7803e12be4880e2ebd48b360b0c44e865af878bca68b00`.
- AMR: `packages/miniapp-drq5salc/8001779591038450.1_0_0.amr`, SHA256
  `395a6488c422fbdb045e349952cb45a0862bb8f8b7b3c9b416fc8c3c3fc9e6cc`.
- Accepted receipt: `diagnostics/capture-av-y07-native-20261019-b/receipt.json`,
  SHA256 `8c498b83500273a07f508073fa37f5129947e66f123ff0f2e89049b28e9763be`.
- Failed video23 receipt: `diagnostics/capture-av-y07-native-20261019-a/receipt.json`.
- Repeat without extra observer: `diagnostics/capture-av-y07-native-20261019-c/receipt.json`,
  SHA256 `7923d30a5331b85215346dff4fdbe67fd03ee7e45529388ad96862efbfaa1d14`.
- Full tests: `logs/capture-av-y07-npm-20261019.log`, SHA256
  `5a4dd08cbb7642fdad282d9ef024fef1ccb784d17a39dc26ce50512d7ba8ba16`.

Six-job/one-link ARM64 build,32-patch replay,11026-target production dependency
gate,77-ELF ABI/closure validation, `npm test` and `npm run check` passed.
Production lease/request/host-cache/route helpers and the native supervisor
are exercised under ASan/UBSan; this does not mean the entire Chromium binary
was sanitizer-built. Fixture tests cover independent stops, consumer failure,
immediate VideoFrame close, bounded guards and explicit measured dimensions.
The Y07 test profile rejects phones and the other pen before installation.

Reproduce with `miniapp_session_trial.py`, the explicit Y07 serial and archive,
`--rounds 1 --touch-actions --capture-av-actions --capture-device-profile y07
--require-orderly-stop --media-fixture-directory chromium/tests/fixtures`.
Use a new output directory, preserve fresh-app/data guards and keep the physical
device untouched during automation. `--capture-host-diagnostics` is optional
instrumentation, not a source of permission.

Verified duplicate staging cleanup reclaimed972967666 bytes while preserving
AMRs/receipts/canonical runtimes. Its record is
`diagnostics/capture-av-staging-cleanup-20261019.json`. The initial build-space
refusal and missing platform-stage assembly failure are retained as failed
attempts; neither is presented as a successful build.

## Remaining Gates

The next [capture/encoding milestone](CHROMIUM_CAPTURE_ENCODING_STATUS.md)
records the actual fixed-format/recorder-size bugs and Y07 RAM-only recording
and local RTC results. Its narrower scope does not supersede the open gates
below; in particular it does not claim hardware encoding or remote delivery.

MEB combined-AV acceptance remains pending reconnection; its separate audio and
camera results are not joint-stream evidence. Four rotations, GPU capture,
OOPIF joint capture, long-session quality/performance, native resolution
negotiation with crash-safe restore, MediaRecorder, WebRTC sending and actual
H264/H265 encode/decode coverage remain open. Ordinary packages still deny
capture unless the private timed diagnostic switches are explicitly enabled.
The final product must expose per-origin capture with native consent rather
than this diagnostic gate. Kernel/codec/source/license/patent/sandbox and public
release checks remain independent, unfinished requirements.
