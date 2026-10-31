# Native GPU Media And System Volume Regression

## Scope And Artifacts

2026-10-15, first ARM64 X7 only, native 960x266. This batch tests the current
orderly-stop engine, cooperative MiniApp hole, scoped Mali and private MPP path;
it does not change the driver, media wire protocol or engine memory/JIT policy.
All media/HTML stays in the owned local fixture server, not the AMR. No Douyin,
cloud-game, microphone, camera or display-capture session is used.

Runtime: `pen-m150-b6d8fc3b0946-31a99fd6`, engine SHA256
`b6d8fc3b0946cf2393d8f4945ec3a4a7c21b880131d0b89df2fe2281ea3c15b4`.
Existing assembly/package checks bind 18 patches, embedder overlay, no-test
dependency graph, 85 AArch64 ELF ABI/closure and individual archive file hashes.
No engine recompilation or WPE output replacement was needed in this batch.

Private receipts are under `/srv/wpe-build/chromium-pen/logs`:

| Receipt | Private AMR | SHA256 |
| --- | --- | --- |
| orderly-mali-mpp-volume-20261015-b | miniapp-74hyc5w5 | c51202e03cbd07e3771b638a5dc7588a9fc6cbaf8a4660056c4ce65ae8e4e479 |
| orderly-mali-mpp-local-20261015-a | miniapp-bqkoxqid | 34476bf7a400df70c0b97dadd06677b5d06239124b9e886cb1db28c1dc0d3971 |

## Receive-Only WebRTC

- Both peers connected; H264 decoded frames reach 549, displayed callbacks 554,
  dropped frames 0. Opus packets reach 1884 and eight DataChannel echoes each way.
- Native MPP decoded reports 120/240/360/480; stable owned GPU PID 3694 maps
  packaged MPP/plugin and opens /dev/mpp_service. Hidden JS hardware fields are
  not bypassed by granting capture permissions.
- Actual GPU composition is enabled; Mali mappings appear only in GPU and
  Weston. Browser, renderer, zygotes and utility services have no Mali mappings.
- Controlled source/decoded/retained scanout RGB are all 33,150,243, max error 0
  against the unchanged 8-level threshold. This sample's VideoFrame copy is BGRA
  with null colorSpace fields: no claim of explicit YUV metadata from that copy.
- Audio context/PCM remain RUNNING through the final samples; decoded RMS is
  nonzero. Minimum MemAvailable 289060KiB. Extensive ADB inspection and volume UI
  interaction make this a functional test, not a performance benchmark.
- Home publishes shutdown=orderly; cleanup 0.991s with no termination fallback.

## System Volume

The test explicitly changes only the system control-center volume tile during
active receive playback, then restores the initial muted state. This first-SKU
fixture is accepted only when original controls are 0,0. No automatic unmute is
introduced in normal startup; no amixer write bypasses the system UI.

- Master Playback Volume moves 0,0 -> 30,30 -> 0,0; Opus/video continue advancing.
- The same AudioService PID 3910 maps bundled libasound plus firmware rockaa and
  opens /dev/snd/pcmC0D0p. Firmware default PCM follows speaker -> rockaa ->
  spk_softvol -> hw:0,0; spk_softvol names this exact Master control.
- This proves the live output route and system control relationship. Decoded
  WebAudio RMS is upstream of gain and is NOT evidence of acoustic loudness.
  No microphone or loopback capture is opened; acoustic gain is not measured.
- The first extended slider test (`-a`) failed its unchanged <=64 safety range,
  restored mute and released resources. Its receipt is not acceptance. The final
  fixture uses one low positive point plus mute; failure observations are retained.
  An initial stock-UI calibration restored 3,3 rather than exact zero; its explicit
  follow-up `restoration.json` and zero.png verify final 0,0 and mute icon recovery.

Collector tests reject a missing mixer instead of treating it as zero, restore
after media failure, and require ALSA/effects/PCM evidence in one actual service
instead of combining unrelated process rows. Subsequent samples record PID birth
around inspection; the retained b receipt predates that additional field.

## Local H264 And Cleanup

The 30s 1280x720 sample is now explicitly nonlooping. The accepted local trial
remained below EOS: media time 22.93s, callbacks 22->670, playback quality 32->695,
20 dropped frames, actual V4L2VideoDecoder/platform=true. Native MPP reports reach
720 with stable owned GPU PID 1956. Minimum MemAvailable 281240KiB; Mali stays
scoped. Home is orderly, cleanup 0.926s; muted local video does not open audio PCM.

Before each recovery reboot, children, owned plane 75 (FB 0/CRTC null), decoder
marker, forwarding, temporary app/transfer directory, fixture server and loaded
modules were already released. PCM closed, original volume 0,0. Unsigned KO taint
4096 remains even after unload, so a normal reboot resets it; it does not hide
resource leakage. Recovery receipts record each new stock MiniApp PID/birth.
Final recovery: MiniApp 1831/birth 1311, taint 0, no owned process/module/forward,
volume 0,0. Original WPE package, libs and user data remain unchanged.

## Remaining Gates

This is fresh auto-GPU startup, not hardware proof of every saved GPU preference,
73/75/72 switch path, second SKU, four directions, fullscreen, secure-context
capture denial or external WebRTC. CPU VPU, all color formats, prolonged/leak and
three-repeat performance matrices remain open. The complete adaptation goal is
active; disputed private media and development no-sandbox still block release.
