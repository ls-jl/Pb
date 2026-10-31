# Browser Camera Acceptance: First SKU

2026-10-19. Continues [native streaming](CHROMIUM_CAMERA_STREAM_STATUS.md).
This batch reaches actual webpage camera tracks, not just a native capture
probe. It remains a bounded private diagnostic, not general camera enablement
or completion of camera/encoding/multi-device acceptance.

## Admission And Ownership

- The private supervisor accepts a mode0600 `capture-camera-device` marker
  only with diagnostics and a positive session deadline. Its value must be
  one canonical `/dev/video0..255` path plus LF. Consent-only, microphone and
  camera diagnostic modes are mutually exclusive. An ordinary session ignores
  the marker and continues to deny local capture.
- MainDelegate validates the same capability. The selected camera's switch is
  copied only to the VideoCaptureService utility, not Renderers, Zygote,
  NetworkService or arbitrary utilities. There is no production video30
  default or device-model guess.
- The existing native permission prompt, trustworthy requesting document and
  top origin, physical activation, fresh MiniApp foreground observation and
  permission-policy checks remain authoritative. Only a physical-device
  video request for the admitted source is accepted; audio, screen and PTZ
  requests are not enabled by the camera capability.
- `CaptureSessions` binds one pending/live camera lease to its document.
  `MediaStreamUI` owns Stop; navigation, foreground loss and Home revoke it.
  A late start after revocation receives an immediate stop. Camera and audio
  modes reuse the existing bounded ledger and visible native Stop indicator.

## No-Reconfiguration Diagnostic

Engine delta is maintained only in
`chromium/patches/0300-bounded-current-format-camera-diagnostic.patch`.
Its SHA256 is
`b66ff631e343869b21a633df9fdd434a678cb0be5bf7de52b7494add2cb2b572`.

Factory enumeration is restricted to the explicitly admitted source. The
delegate rejects another source, non-MPLANE queues or a different requested
size before streaming. It uses the current supported FourCC/format, does not
reset ISP controls, issue S_FMT/S_PARM or set anti-banding, and rejects photo
control writes. The measured source remains960x720 NV12 with one allocation.
This avoids changing shared firmware camera state during this acceptance; it
does **not** implement durable recovery for future arbitrary reconfiguration.

The local fixture receives real `VideoFrame`s via MediaStreamTrackProcessor,
counts them and closes each immediately. It does not display, retain, encode,
record or transmit camera images. Its10-second emergency guard is distinguished
from native Stop: a guard-triggered stop fails the acceptance.

## Actual MEB Results

Device `MEB0400008900794`: aarch64, YoudaoDictionaryPen-794, kernel5.10.160.
The Nexus4 label in ADB is not its actual hardware. Connected Xiaomi6 is not
used; Y07 is offline. All installs target only fresh test app8450, which is
removed after each run. Default WPE8449 and its data are not replaced.

- Eight real-delegate/fake-ioctl ARM64 tests and seven real-factory discovery
  tests pass, including fixed-format rejection and source filtering.
- Native current-format hardware case delivers four frames/4147200 bytes in
  100322us across three intervals; original format and firmware identities are
  unchanged. This short sample is not long-run FPS or color/orientation proof.
- Webpage Deny refuses capture; a subsequent ungestured request cannot reopen
  the prompt. Explicit Allow produces an actual960x720 camera track, with
  successive delivered frames and a30fps setting.
- Native Stop and opening the system control center end the real video track.
- Fault test verifies the exact utility executable, PID birth, browser process
  group, camera-only switch and an actual video30 FD before killing that owned
  VideoCaptureService. The track ends, then a new document can obtain frames
  through a replacement service after fresh consent.
- Home with a live camera track completes orderly storage/session shutdown in
  0.737s. Test app, browser/Weston/supervisor, temporary HTTP server and owned
  forwarding are removed; the pre-existing19317 forwarding remains.
- G_FMT before/after is identical. MiniApp2752/birth5863221, CaptureFrame2729
  and rkaiq424 remain running; taint/crash counters stay0. Capture PCMs are closed,
  mic route remains MIC OFF and playback Master stays0,0.

The first two web-trial attempts caught missing fixture-server allowlists;
their failed receipts are preserved, not counted as camera acceptance. Both
Python and actual C HTTP route allowlists now have regression coverage.

### Microphone Regression Is Not Fully Accepted

The same rebuilt runtime also passes real48kHz stereo input, native Stop,
control-center revocation and owned AudioService loss. However, its final
post-service-restart request failed: native consent was granted, then
`Pen capture host authority lost` preceded the delegate denial. It returned
NotAllowedError and did not open a new PCM. Final route/volume/PCM and MiniApp
cleanup all pass. Preserve
`diagnostics/camera-batch-audio-regression-20261019/receipt.json` and its log as
a **failed** full audio run. Do not hide it with retries, enlarge the foreground
deadline or treat native UUID/grant as actual stream success. A follow-up must
distinguish a genuinely blocked/stale framework observation from delayed cached
sampling during AudioService recovery. This batch does not change audio routing
or foreground freshness policy and does not promote ordinary capture.

The subsequent [capture authority follow-up](CHROMIUM_CAPTURE_AUTHORITY_STATUS.md)
separates sampling from ALSA/UI delays and records final-version repetitions.
Its acceptance does not change the historical failed receipt above.

## Reproducible Artifacts

Paths here are relative to `/srv/wpe-build/chromium-pen/`.

- Native receipt: `diagnostics/camera-fixed-native-20261019/receipt.json`,
  SHA256 `af5aa018d05ee5f887ce6dc37d60c92e965f3548e73f37e4cc1d139b00a096af`.
- Browser Stop/foreground/Home receipt:
  `diagnostics/camera-browser-native-fixture-fixed-20261019/receipt.json`,
  SHA256 `c5e478cd8c8e5bc3d54233ccfd2df0acfd0990a3a490131f692cdbfe83cd7157`.
- Browser service-loss receipt:
  `diagnostics/camera-browser-service-loss-20261019/receipt.json`,
  SHA256 `b961aa061b4f6718c6fc0603796f2a4b613e31f1ff1aa1e049bf2dbaea325b1c`.
- Runtime: `runtimes/pen-cpu-m150-65ccb91c5326-867f3f68`, manifest SHA256
  `d276b57f9ca02f4a577a07c48e9aee8d958a9639142d1bdd5725edf1c81b4009`.
- Camera AMR: `packages/miniapp-gm7cdgg6/8001779591038450.1_0_0.amr`,
  SHA256 `5f4aeebbb96b55da916c14cac8c07920037efdf5de2f8956371c1a0e25aa21a6`.
- Unstripped engine SHA256:
  `65ccb91c532600510eb7eabd7ca2b3ebf1c0d799429b177c6dd7d19e92183c3a`.

Build uses the existing local six-job/one-link entry with
`CHROMIUM_ENGINE=pen_browser CHROMIUM_CAPTURE_TESTS=1`. The32-patch replay and
11026-target production dependency gate pass. The assembled runtime's77 ELF
files and JSAPI pass AArch64/ABI/dependency checks; no test executable enters
the runtime. Camera config/ownership, HTTP fixture, frame-close/fallback guard
and supervisor tests include host ASan/UBSan where independently compilable.
The actual browser is not claimed to be a full sanitizer build.
Both full `npm test` runs and `npm run check` pass; final suite log is
`logs/camera-browser-final-npm-20261019.log`. Automated success does not override
the failed hardware audio-recovery run above.

Run the packaged camera trial with `chromium/tests/miniapp_session_trial.py
--serial MEB0400008900794 --archive <camera-AMR> --output <new-receipt-directory>
--rounds 1 --touch-actions --capture-camera-actions --require-orderly-stop
--media-fixture-directory chromium/tests/fixtures`. The collector validates
this exact SKU/geometry and retains a512MiB flash reserve. Do not apply its
video30/960x720 fixture to another device without discovery and matching tests.

## Still Required

- General device selection, simultaneous microphone/camera, real cross-origin
  camera iframe, browser crash and longer repetition/performance acceptance.
- Durable journal and safe ownership for S_FMT/crop/selection/timing changes;
  foreign clients and other ISP/USB topologies must not be blindly overwritten.
- Sensor orientation/color/image-quality, GPU capture and second-SKU tests.
- Real MediaRecorder/WebRTC sending and official MPP H.264/H.265 encode/decode
  matrix. Successful raw capture does not prove encoder or codec capability.
- Matched kernel/DT driver variants, corresponding source, licensing, sandbox
  and public-release gates. No universal KO, automatic module loading or public
  release acceptance follows from this batch. The complete goal remains active.
