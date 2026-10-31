# Independent HEVC WebRTC Reception

## Scope

`CHROMIUM_WEBRTC_AUDIO_CLOCK_STATUS.md` subsequently verifies current X7 CPU
HEVC playback/independent reception and isolates the WebAudio-only failure with
same-build native trace controls. It does not repair that missing playout clock
or transfer its current-artifact acceptance to these older Y07 receipts.

Private development acceptance on Y07, 2026-10-19. This adds a native host
GStreamer sender, not an engine/driver change, new runtime dependency or default
codec promotion. WPE8449, existing stores, Mali and the current opt-in Main8
runtime remain unchanged. No run.sh, capture devices, live websites or paid
cloud-game sessions are involved.

The independently running host sends a sealed synthetic320x240/10fps HEVC
Main8 stream, generated440Hz Opus audio and eight ordered DataChannel messages.
The receiver is the installed8450 Pen Browser, not a second peer in the same
renderer. ICE/DTLS, SCTP echo, decoded pixels, native MPP progress and actual
audio samples must all pass; MIME support or RTP packet count is insufficient.

## Host Isolation And Protocol

`prepare_host_rtc.py` downloads seven packages using configured APT metadata,
checks their SHA256 and extracts them to a private prefix. It never installs
packages, runs maintainer hooks or modifies the system plugin configuration.
The Deepin x86_64 host uses Gst1.24.6 and libnice0.1.21; these versions are
host-only, not the target ARM64 media SDK.

Only fourteen selected plugins are exposed. `host_rtc_tools.py` checks the
package/prefix/plugin inventory, symlink targets, source hashes and recipe
identity, then clears inherited Mali, Python and alternate GST overrides.
The private prefix is not included in AMRs. Keep its extracted copyright files.

The sender uses documented [webrtcbin](https://gstreamer.freedesktop.org/documentation/webrtc/)
and [rtph265pay](https://gstreamer.freedesktop.org/documentation/rtp/rtph265pay.html)
APIs, zero-latency RTP aggregation and VPS/SPS/PPS at IDRs. It uses SENDONLY
transceivers and no STUN/capture service. Session-bound, size-limited NDJSON
over owned pipes carries SDP/ICE; no public signaling listener is started.
The parent retains an exact sender-source snapshot in each private receipt
directory. Deadlines are30s/300frames and45s total, errors return nonzero,
and orderly Home cleanup must happen while the sender is still alive.

## Y07 Evidence

The device is AArch64 rk3562-y07-v10, Linux5.10.160,568x1210/direction180.
The ADB marketing label `Nexus_4` is not used for admission. The simultaneously
connected MI6 is a phone and was not operated or installed to.

CPU and scoped Mali runs both negotiate real LAN ICE/DTLS, decode at least125
H265 frames, observe over120 processor frames and verify six or more distinct
pixel markers across the repeating source. Each receives over600 Opus packets,
over570000 audio samples and nonzero measured WebAudio energy, plus eight
DataChannel messages echoed to the native host. Native decoder reports reach120
frames with `codec=HEVC low_delay=1`, actual `/dev/mpp_service` ownership and:

- CPU: `output=shm`; no process maps Mali.
- GPU: `output=dmabuf`; Mali is confined to GPU/Weston, not Browser/Renderer.

Normal playback binds remote audio/video to one media element; its tiny test
volume does not change system mixer settings. An independent zero-output
WebAudio observer verifies decoded PCM rather than generating an audible test
output. The native shared-ALSA mixer handles both sinks without PCM-open errors.
This verifies decoded audio and playback graph activity, **not acoustic output**.
`inbound-rtp.totalAudioEnergy` still reports zero despite nonzero observed PCM;
the acceptance gate does not use that counter as an audio substitute.

The existing cold MP4, fragmented MSE and12-frame WebCodecs tests also run
before RTC. Main10 and HEVC encoding remain unsupported queries, not advertised
capabilities. The sender stays alive through Home; cleanup confirms normal host
exit, no owned test app/children/plane/forward/module, unchanged MiniApp actor
and kernel taint0. No system-owned module is loaded or unloaded.

## Reproduction And Identity

Private roots below are under `/srv/wpe-build/chromium-pen/`:

- Host tools: `host-rtc-20261019-b`, manifest SHA256
  `6293f29f8633f2598f14f91ebdf586ed969eaf8bca0c621161285435e0eba008`.
- Fixture: `diagnostics/hevc-rtc-fixture-20261019-b`; coded packet SHA256
  `931556554a423bc779698872d138fe4c4273dfe8315f70b36b2898ab90ad1b69`.
- Sender source SHA256:
  `24b83b7d767b1ee7d8445c47f803449877c5493680ab5fc7d4f7a1272e96c9ef`.
- CPU/GPU engine, runtime and AMR hashes are unchanged from
  [HEVC browser status](CHROMIUM_HEVC_BROWSER_STATUS.md).
- CPU receipt: `diagnostics/hevc-rtc-y07-20261019-g/receipt.json`, SHA256
  `aef5935d4585685a72242ec052e29baaadd3dc9d5a8f0a928200cef8291e0262`;
  Home cleanup0.658s.
- GPU receipt: `diagnostics/hevc-rtc-y07-20261019-f/receipt.json`, SHA256
  `c41a1fe6de17f82472f0b121a0576a0f50f87ccdddbed86e4ba25f5c6dd672d4`;
  Home cleanup0.645s.
- Host-only smoke: `diagnostics/host-hevc-rtc-20261019-e/receipt.json`, SHA256
  `e4c0dd69b8d3909cae2a59244ad817e5f4645f1a583470d393a01da240283a38`.
- Full `npm test`: `logs/hevc-rtc-npm-20261019-b.log`, SHA256
  `c705ce69cede5fe78fa84d393e50b13037c41af7dc462cb614927fbefd95520f`.

The unchanged CPU/GPU runtimes also re-pass78/84 AArch64 ELF checks,
GLIBC<=2.36/GLIBCXX<=3.4.29, dependency closure and the production dependency
gate. No engine/native rebuild or AMR replacement was necessary for this
diagnostic-only batch. Repository ASan/UBSan checks pass for the existing
isolated native modules, not all Chromium/vendor libraries.

```sh
python3 chromium/tests/prepare_host_rtc.py --output <new-host-prefix>
python3 chromium/tests/generate_hevc_browser_fixture.py --output <new-fixture>
python3 chromium/tests/host_hevc_sender_trial.py \
  --tools <host-prefix> --fixture <fixture> --output <new-host-smoke>

/srv/wpe-build/chromium-build/venv/bin/python \
  chromium/tests/miniapp_session_trial.py --serial <verified-ARM64-serial> \
  --archive <HEVC-8450-AMR> --output <new-private-output> \
  --rounds 1 --touch-actions --hevc-actions --device-profile y07 \
  --require-orderly-stop --media-fixture-directory <fixture> \
  --hevc-rtc-host-tools <host-prefix>
```

Add `--gpu-actions` only with the GPU AMR. The host smoke explicitly does not
claim browser acceptance. Use a fresh output/fixture directory; raw SDP/ICE and
device logs remain private. `npm test` includes actual sender protocol/deadline
methods, loader tamper checks and the actual fixture's session/trusted-start,
audio/teardown logic. GI/RTC mocks are protocol tests, not hardware acceptance;
the two real-device receipts provide that separate evidence.

## Failed Case And Remaining Work

Trials a/d retain a reproducible **WebAudio-only remote audio failure**:
`--hevc-rtc-audio-graph web-audio` connects audio solely to the AudioContext,
while the media element receives video only. Host PCM energy is nonzero and
Opus packets arrive, but decoded-audio sample count and energy stay zero;
WebAudio callback counts alone were correctly rejected. Adding the remote audio
to normal AV element playback makes both native decoded samples and observer
energy advance. No hidden media-element workaround is injected into websites.

Inspect remote WebRTC playout startup/clock ownership before changing MPP or
GPU. The current source separates `WebRtcAudioDeviceImpl::RenderData` playout
from `PeerConnectionRemoteAudioSource`/WebAudio track sinks; this is a lead,
not a proven upstream root cause. General WebAudio-only reception remains open.

This batch does not establish HEVC encoding, Main10, B-frame RTC, adaptive
resolution, physical acoustic quality, long-session performance, other output
directions or second-SKU HEVC support. Capture, drivers, corresponding source,
licenses/patents, sandbox and the full browser goal remain separate gates.
No public package or permanent Chromium replacement is approved.
