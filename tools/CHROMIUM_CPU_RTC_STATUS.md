# Context-Free CPU/VPU WebRTC

## Change And Boundaries

Private development candidate only. WPE 8449, existing user stores and the
software-only CPU default are unchanged. Native spawn/supervisor remain the
only MiniApp entry; no run.sh is packaged or executed.

CPU composition previously made `RenderThreadImpl::GetGpuFactories()` return
null. The HTML media factory had an explicit shared-memory exception, but RTC
still required this accelerator factory and therefore never selected direct MPP.

Patch `0230-pen-context-free-rtc-decoding.patch` enables a decoder-only factory
only for the explicit native shared-memory MPP profile. It creates no media GL
context, enables no encoder or GPU buffer pool, and passes a null GL factory to
the Mojo decoder. Supported formats still come from the real decoder service;
the GPU-named process hosts VPU decoding, not Mali composition. GPU-only accessors
return unavailable without a context. Ordinary GPU and software-default paths
retain their existing selection rules.

`pen_vpu_factory_policy.h` is the production policy used by the factory checks.
Its 64 input combinations run under ASan/UBSan; only explicit CPU-frame decode
without context, encode or GPU buffers is accepted. This is not full Chromium
or vendor-driver sanitizer acceptance. Engine edits remain in the patch series;
the project policy headers have one overlay source.

## Failed Evidence Is Retained

- `cpu-vpu-rtc-baseline-20261015-a`: old engine receives media and eight
  DataChannel messages each way, but has no direct MPP mappings. It fails the
  hardware-decode gate and cleans up normally.
- `cpu-vpu-rtc-20261015-a`: new engine logs actual MPP frames and SHM output,
  but the new trial flag omitted native FD sampling. The evidence is incomplete
  and remains failed. Sampling now follows the explicit MPP request, and the
  validator has a missing-sample rejection regression; requirements are not relaxed.

## First-SKU CPU Receive Evidence

`cpu-vpu-rtc-20261015-b`, aarch64 X7, native 960x266, MiniApp running:

- Runtime `pen-cpu-m150-6c58d3e8548a-547e9562`, 77 verified AArch64 ELFs,
  GLIBC <= 2.36 / GLIBCXX <= 3.4.29, dependency closure and launcher gates pass.
- AMR `miniapp-1u199n34/8001779591038450.1_0_0.amr`, SHA256
  `1da55cad2a2c6f35322e371b38a1d2a68036169f0c26137b80a1be509346a8d9`.
  Unstripped engine `6c58d3e8548a45ae8bc56d75e065dda0b6c17d4223216a6fd7dc69f074f76bf2`;
  stripped `8e7a49e32409f2f1c498ba09e367e21027be17a28579ca0bf4f4cab07b0deaae`.
- Both peers connect, H.264 decoded frames advance 15 to 338; native MPP
  reports 120/240/360. Native initialization is `low_delay=1 output=shm
  cacheable_requested=1`. One owned decoder retains both canonical MPP
  libraries and `/dev/mpp_service` throughout observation. No process maps Mali;
  installed files have no GPU payload or disputed plugin.
- DataChannel passes eight messages each direction. Source/decoded RGB maximum
  error is 1; the controlled source is 320x180 at 15fps, not a 720p stress stream.
- Opus packets advance 49 to 1124, remote analyser RMS and PCM RUNNING continue.
  These prove reception/graph activity, **not physical audible output**. The log
  also contains `PcmOpen: default, Device or resource busy`: the fixture has both
  a silent WebAudio analyser sink and media-element playback. Single-route remote
  output and concurrent-sink mixing require a separate audio investigation;
  this successful video/VPU receipt does not certify that unresolved gate.
- Ready/Home 1.086s/0.777s, minimum MemAvailable 362016KiB. MiniApp
  1836/birth1312 survives; owned children, install, plane, forwarding and fixture
  server are released, taint zero and no owned modules remain.

## Validation And Remaining Work

Six-job/one-link build replays 24 patches; the production dependency audit
covers 11022 targets. Native policy/core tests, negative launcher/ELF checks,
trial preflight and full npm tests pass. Local 720p B-frame regression uses the
same engine, source-timestamp pixel checks and explicit RAM-backed SHM; raw
results are in `cpu-vpu-rtc-local-20261015-*`.

Three fixed fresh-app local runs complete without retries: callback FPS median
29.246, P95 intervals 35.4/51.3/50.3ms (median 50.3ms). All dynamic NV12 header
and center-pixel checks pass. **The absolute 50ms P95 gate remains unmet**;
the favorable first sample is not selected as the result. These are video
callback clocks, not physical panel FPS, and two memory snapshots are not a
continuous peak. No cache/frequency changes or default-policy promotion occur.

No live site, physical capture or cloud-game time is used. CPU MSE, audio-output
ambiguity, longer sessions, other directions/SKU, broader performance/IME and
public license/sandbox acceptance remain separate requirements. The full
adaptation goal is not complete; this opt-in backend is not promoted to default.
Mali/GPU hardware regression has not been rerun on this exact engine build.

`cpu-vpu-rtc-stage-prune-20261015.json` records removal of twelve byte/hash-verified
generated resource/library copies (1507628648 logical bytes). Sealed AMRs,
canonical runtimes, failed receipts, source and rollback artifacts are retained.

`CHROMIUM_AUDIO_MIXER_STATUS.md` subsequently records the native shared-output
repair, real mixer tests and two-sink RTC/system-volume regression. Historical
receipts above remain unchanged; this is not retroactive acoustic acceptance.

The later `CHROMIUM_CPU_MSE_STATUS.md` records CPU adaptive MediaSource, exact
sampled-frame clock/pixel validation and ten-cycle release evidence on this SKU.
