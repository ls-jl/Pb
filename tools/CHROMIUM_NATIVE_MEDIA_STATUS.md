# Native Chromium Media And ALSA Negotiation

## Scope

2026-10-15: first aarch64 SKU, serial `MEB0400008900794`, CPU/native orientation,
appId 8450, MiniApp continuously running. The test uses the native supervisor and
physical playback taps, not `run.sh`, DOM mutation or cloud-game time. This is
bounded integrated media evidence, not complete browser or MPP acceptance.

## Failure And Fix

`native-media-webrtc-20261015-a` connected H264 video and DataChannel but failed
audio. The Audio Service aborted in `snd_pcm_set_params`, then WebAudio remained
suspended. Symbolization identifies `alsa_util::OpenDevice` and
`AlsaPcmOutputStream::AutoSelectDevice`; a RUNNING replacement PCM did not prove
the original audio graph recovered.

`native-audio-params-20261015-a/receipt.json` tests the same packaged ALSA 1.2.8
against the firmware default PCM, without samples, capture or mixer writes:

- 48kHz mono/stereo at 85.333ms returns `-EINVAL`; 20/40ms stereo and 40ms mono
  succeed. At 44.1kHz all tested stereo latencies succeed.
- The upstream 2048-frame output request produces 85.333ms at 48kHz. Native
  supervision now selects 960 frames: two buffers give exactly 40ms.
- `--alsa-output-device=default` keeps the firmware speaker/effects/softvol
  chain instead of guessing hardware names or retrying `plug:default`.
- `CHROMIUM_AUDIO_BUFFER_FRAMES=0` at the native supervisor restores upstream
  sizing; `1..8192` is a bounded diagnostic override. Empty/invalid/out-of-range
  values fail before child launch. This environment override is not a user UI
  option or an assertion that the MiniApp JSAPI forwards it.
- Probe mixer state and MiniApp identity match before/after; PCM closes. Old
  adbd reports zero even when the probe prints a failed result, so exit status
  alone must not be used. The probe disables core files and is not packaged.

The production supervisor assertion failed before the change, then passed with
ASan/UBSan, default flags, overrides, rejection and existing restart/cleanup tests.
No firmware ALSA configuration, mute state or volume was changed.

## Actual Integrated Results

Private evidence lives under `/srv/wpe-build/chromium-pen/logs`:

- `native-media-local-20261015-a`: pre-fix CPU local 720p H264 playback, frame
  callbacks 34→388. Decoder is `FFmpegVideoDecoder`, platform=false.
- `native-media-local-20261015-b`: aborted before playback because the external
  fixture server expired; not accepted. The collector now owns its server for
  the whole trial and closes it in cleanup. Only two known fixture paths are
  served; GET/HEAD rejection and socket shutdown have actual host tests.
- `native-media-local-20261015-c`: post-fix regression, frame callbacks 35→390,
  six dropped frames, correct 1280×720 media dimensions and no error. CPU still
  uses FFmpeg: this does not prove CPU VPU decode.
- `native-media-webrtc-20261015-b/-c`: post-fix H264 video, Opus audio and SCTP
  DataChannel. In `-c`, displayed video callbacks 16→196, decoded frames 195,
  audio packets 48→648, eight messages each direction, both peers connected,
  all audio-context samples running and RMS 0.0138–0.0140. The final PCM samples
  stay RUNNING; no Audio Service abort appears. MemAvailable stays ≥432104KiB.

The controlled stream uses canvas pixels and an oscillator only. Original audio
feeds a MediaStreamDestination, not the speaker directly. Remote HTML playback
is unmuted; a zero-gain monitoring branch measures decoded remote PCM without
duplicating sound. No microphone, camera or display-capture API is called.
Frame callback counts are not physical panel FPS or a three-repeat performance
benchmark. Mixer-chain use is not actual system-volume-change acceptance.

## Artifacts And Cleanup

Runtime `pen-m150-9d4c0a0fa447-8ad772cc`: engine unchanged; native supervisor
rebuilt. Seventeen-patch/overlay replay, dependency gate, source fingerprints,
85 AArch64 ELFs, ABI/closure and archived runtime hashes pass. Full `npm test`
passes including native sanitizers and the new fixture-server test.

- WebRTC AMR: `miniapp-5n6kep71/8001779591038450.1_0_0.amr`, SHA256
  `9ac6fef42db122da2e4aaa21358fea665e7318588f944573859d94d0439269bd`.
- Local AMR: `miniapp-tqaccxr9/8001779591038450.1_0_0.amr`, SHA256
  `6a3cf1fac556cf092ad8a1676f9796bcfbab98b46df6f62b8fc75e0641f5ebc7`.
- Both latest trials bind served HTML SHA256
  `d7c3b9ed99c155ebab1d26a409ef7068df6316602c16e6b7cffa645d743b319d`.

Use `miniapp_session_trial.py --media-actions local|webrtc --touch-actions
--media-fixture-directory /srv/wpe-build/chromium-pen/fixtures --rounds 1` with
the matching private AMR and a fresh output directory. Serve files stay outside
the AMR. No diagnostic source/binary/raw receipt is a public runtime dependency.

All trials clean owned children, plane, app install, transfer files and forwards.
Servers are stopped; MiniApp remains 1817/birth 1317, kernel taint zero, PCM
closed, no owned Mali modules. WPE outputs and user stores remain untouched.

## Remaining Gates

Mali/MPP actual decode in this host, CPU VPU, system-volume changes, capture
denial from a secure context, external peer/network WebRTC, GPU/portrait media,
second SKU and prolonged/performance runs remain unaccepted. No-sandbox and the
disputed private media plugin still block public delivery. Full adaptation stays
active; this fix is not a claim that cloud-game or every audio device is ready.

The subsequent `CHROMIUM_NATIVE_MPP_STATUS.md` records actual native-orientation
Mali/MPP local and WebRTC receive evidence on this SKU, with independent decoded
frame/device checks and cleanup. Its pixel-color check remains unaccepted; none
of the remaining volume, CPU-VPU, secure capture, other-SKU or performance gates
are promoted by the hardware-decode result.

`CHROMIUM_CAPTURE_POLICY_STATUS.md` subsequently records actual secure-context
CPU microphone/camera/screen refusals and same-engine native Mali/MPP RTC receive
regression. It does not promote portrait, other-SKU, external-network,
performance, sandbox or public-release acceptance.
