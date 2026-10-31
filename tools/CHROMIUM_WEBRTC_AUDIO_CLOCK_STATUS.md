# WebRTC WebAudio Receiver Clock Diagnosis

2026-10-20, based on `31bb4aa`. This is a diagnostic/acceptance batch, not an
engine repair, driver change or public-release approval. Full adaptation stays
active. It advances the WebAudio-only gap in `CHROMIUM_HEVC_RTC_STATUS.md`.

`CHROMIUM_WEBRTC_AUDIO_CLOCK_FIX_STATUS.md` subsequently repairs the basic native
receive path with a shared paused renderer and new artifact-specific results.
The failed controls below remain failed; retained-node/context-close lifetime
and wider acceptance are not implied by the follow-up.

## Current X7 Codec Evidence

The current c31b engine/d143 JSAPI and fixed long-input frontend run in a fresh
private8450 CPU diagnostic package on measured ARM64 X7. Stock MiniApp remains
running under the cooperative hole. No Mali node/module is available or loaded.

Two normal-element runs pass cold HEVC Main8 MP4, fragmented MSE, WebCodecs and
independent H265/Opus/DataChannel reception. Each container decodes60 frames;
WebCodecs verifies12 timestamp/dimension/luma markers. Native MPP initializes
and progresses with cached shared-memory output. A real GPU-service process
owns bundled MPP libraries and `/dev/mpp_service`; GPU service is not Mali.
Main10 and HEVC encoding remain unsupported, not force-advertised.

The untraced normal-element run receives125 decoded H265 frames,574464 WebAudio
callback frames with nonzero energy, and eight data echoes. These short synthetic
320x240/10fps checks do not certify peak throughput, acoustic output, sustained
performance or another SKU. No camera/microphone data is captured/transmitted.

## Reproduced WebAudio-Only Failure

Using the same sealed archive, fixture and native sender, the remote audio track
is connected only to AudioContext, not the media element. X7 reproduces the
previous Y07 failure: connected ICE, continuing HEVC video, Opus packets and eight
echoes, but zero audio energy. The fixture field `decodedAudioFrames` counts
ScriptProcessor callbacks, including silence; it is **not** independent proof of
Opus decoding. No hidden audio element is inserted to make the test pass.

New `--hevc-rtc-audio-trace` is explicit and diagnostic-only. It captures existing
upstream audio/webrtc/MediaStream/WebAudio trace slices through the owned browser
CDP endpoint. It does not route audio, enable a microphone, force a clock, sample
JS stacks or collect Network bodies. Trace starts only after connected peers,
over100 audio packets and20 video frames, then stops after about2seconds.
Storage is private0600, buffer4096KiB/export16MiB; stream loss fails closed.
The default untraced test path and runtime are unchanged.

Matched final trials use identical collector/fixture/archive inputs. Counts are
BEGIN/completed slices, not BEGIN plus END double-counting:

| Native stage | WebAudio-only,2.083s | Normal element,2.082s |
| --- | ---: | ---: |
| WebRtcAudioRenderer::Render | 0 | 210 |
| WebRtcAudioDeviceImpl::RenderData | 0 | 210 |
| ChannelReceive::GetAudioFrameWithInfo | 0 | 210 |
| PeerConnectionRemoteAudioSource::OnData | 0 | 210 |
| WebAudioMediaStreamAudioSink::OnData | 0 | 210 |
| MediaStreamAudioSourceHandler::Process | 787 | 788 |
| WebAudioMediaStreamAudioSink::ProvideInput | 787 | 788 |

The trace names belong to the actual Renderer process, not host callbacks.
Missing slices alone would be insufficient; the same-build positive control
demonstrates all categories/stages. The failed receiver still decodes235 video
frames and receives1203 Opus packets, while Opus samples and energy remain zero.
This separates the failure from HEVC/MPP decoding and a stopped AudioContext.

Pinned source agrees with the observations: normal MediaStream element playback
creates/initializes the shared WebRtcAudioRenderer; its RenderData pulls NetEq,
which invokes remote-track sinks before output scaling. The inspected WebAudio
sink only consumes its FIFO and does not establish that playout demand. The next
repair must supply native clock ownership for WebAudio-only consumers, share it
with ordinary playback and release it correctly. No production fix is claimed
here. Required tests include context suspend/close, source removal/navigation,
multiple consumers/peers, element handoff and no duplicate/direct audible output.

## Failures Retained

- First package lacked the collector's required DRM diagnostic capture flag:
  refused before device access; sealed AMR/log remain, not accepted.
- WebAudio trial a reproduces silence, but its trace export reports RuntimeError
  without a detailed reason; no trace-stage conclusion is drawn from it.
- Trial b stops earlier when `/proc/<gpu>/fd` inventory returns1. It is not
  called an engine crash or silently accepted; that sampling race remains open.
- Trial c reproduces silence but exhausts the whole-session trace buffer.
  It stays failed. Final d uses a2second connected window instead of increasing
  the memory cap, and exports a valid1.77MB loss-free trace.
- Default JSON tracing may omit CDP's optional traceFormat. The reader checks
  the actual parsed JSON payload; it does not require that optional field or
  accept missing/lost/malformed trace data as successful evidence.

## Artifacts, Checks And Cleanup

Private paths below are under `/srv/wpe-build/chromium-pen/`:

| Item | SHA256 |
| --- | --- |
| Diagnostic AMR `packages/miniapp-vf7oty5p/8001779591038450.1_0_0.amr` | `ef28c4c29c4b9e6e00960a68555a10cdbbb8ea04e74b260e758c68c21a2003dd` |
| Untraced element `diagnostics/hevc-current-meb-element-20261020-b/receipt.json` | `0dbcf776254a1dc746b1296558d3ae289c98f3aae159da23dc965bfa2bc117fd` |
| Failed WebAudio final `diagnostics/hevc-current-meb-webaudio-20261020-d/receipt.json` | `3220acb127b12a85cfc179607b483a71df82cb5e0c07ef23376fa85896fc8d84` |
| Matched element `diagnostics/hevc-current-meb-element-20261020-c/receipt.json` | `c181c8b2eb9f4fa3b8c74f3217da14420328c3e4af76eb2eb8bfcf4c0acb9e67` |
| Cohort/cleanup `diagnostics/hevc-audio-clock-cohort-20261020-a.json` | `6a68fc5ed0f5c8c2ed8aec083e4959451c6e444916d526006e2de99eeae5e1fe` |

Runtime/JSAPI are unchanged from `CHROMIUM_IME_LONG_TEXT_STATUS.md`; only explicit
diagnostic package configuration differs from the ordinary AMR. No new engine
build or ordinary-package HEVC matrix is implied. Existing build ABI/closure/
single-engine checks pass. New real trace parser/export/ownership failure tests,
sender/fixture checks and `npm test` pass; this is not a Chromium sanitizer run.

All six device trials restore MiniApp, remove8450 and stop owned senders, fixture
servers, browser/Weston/supervisor, forwarding and plane75. Independent audit
confirms PCM/camera/encoder closed, MIC OFF, unchanged stock actor births,
crash count0 and baseline taint4096. WPE8449/data and MI6 remain untouched.
Two package stages' expanded runtimes are byte-compared with their retained
sealed AMRs before pruning; canonical runtime/source/SDK/archives remain.

WebAudio-only reception is still broken. Mali/GPU, other directions/SKU,
long-duration A/V quality, native IME range/composition, matched-kernel hardware,
source/license/patent and sandbox/public-release gates remain separate and open.
