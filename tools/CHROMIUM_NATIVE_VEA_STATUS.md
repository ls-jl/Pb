# Chromium Native H264 Encoding

Subsequent lifecycle fix: [native recorder finalization](CHROMIUM_RECORDER_FINALIZATION_STATUS.md)
reproduces and fixes automatic source-end finalization on Y07. Earlier results
below deliberately used explicit page stop and are not retroactively upgraded.
The subsequent [HEVC browser integration](CHROMIUM_HEVC_BROWSER_STATUS.md)
records the separate Main8 capability and archival locations of older runtimes.

2026-10-19: real browser CPU/VPU milestone on Y07. Continues the
[independent encoder adapter](CHROMIUM_MPP_ENCODER_STATUS.md). This is private,
single-device evidence, not completion of the entire browser/capture/driver goal.

## Production Integration

`chromium/embedder/pen_mpp_video_encoder.{cc,h}` implements Chromium's actual
VideoEncodeAccelerator, not a Shell class, JS encoder or synthetic camera.
Its sources are staged by the explicit embedder overlay. Engine changes live
only in `0330-native-mpp-video-encoder.patch`; the standalone official MPP
library remains separate from the existing decoder ABI.

- Shared-memory I420/NV12 input, H264 baseline Annex-B, CBR/VBR and requested IDR.
- One sequenced worker and at most eight pending inputs/output slots. Raw input
  is copied into bounded private NV12 storage, not retained as a hidden page.
- Hardware waits occur off the owner/UI sequence. Destruction waits only for
  a bounded client-input copy; old work cannot keep reading reusable client
  input. Encoded bytes stay private until the live owner writes shared output.
- Weak replies, explicit output IDs, private worker buffers and close gating
  prevent obsolete work from writing into a replacement encoder's memory.
- Flush waits for submitted inputs, output delivery and rate operations. Size
  changes rebuild the native context only with no in-flight work; their full
  device matrix is still pending. No per-frame filesystem IPC was introduced.
- Hardware receives unique nonnegative task tags; original signed media
  timestamps are restored only after the corresponding task is verified.
- Unknown color IDs become ISO UNSPECIFIED, not guessed BT709/601. Known range
  and other partial metadata remain intact.

`--pen-mpp-encode` is an explicit packaged capability; only the GPU service
receives the absolute `--pen-direct-mpp-encoder` library path. Browser/renderer
do not load Mali or the encoder library. A native factory probes MPP and
returns no hardware profiles when initialization fails. It never substitutes
the disputed V4L2 plugin. An explicit accelerated-encoding disable is respected.

The CPU/VPU IPC branch permits an encoder without a GL context or command-buffer
ID. Native input uses Chromium's existing CPU conversion path rather than the
Linux default GPU-memory-buffer requirement. Other platform paths retain their
original admission. Mali rendering and codec availability remain independent.

The standalone provenance gate verifies pinned sources, compile commands,
dependencies, payload and aliases. Runtime/AMR manifests declare the encoder
and match its marker/library; undeclared payloads fail verification. Distribution
stays private and sandbox/release flags remain false. The staging tool now
preserves identical source mtimes, avoiding unnecessary rebuilds.

## Actual CPU/VPU Acceptance

Y07 AArch64, Linux5.10.160,568x1210 native portrait/direction180. An isolated
8450 package left MiniApp running under the cooperative hole. Real capture used
video30 at its unchanged3264x2448 NV12 source and PDM48kHz/stereo; adaptation
produced640x480 with a nominal10fps cap. No camera-format write was performed.

| Path | Verified result |
| --- | --- |
| WebCodecs H264 | 24 native encoded chunks and24 decoded frames; original negative timestamp, decoded luma markers and dimensions verified |
| WebCodecs close/reopen | Close with pending work, then a new encoder produces exactly one output; native flush/destroy counts24/0/1 |
| MediaRecorder VP8/Opus | Software baseline preserved;50532-byte RAM recording;34 decoded640x480 frames and155648 decoded audio frames |
| MediaRecorder H264/Opus | Native encoder publishes34 frames, no native error/fallback;74335-byte RAM recording replays34 frames and157696 audio frames |
| Local RTC VP8/Opus | libvpx baseline; live stats11 encoded/10 decoded RTP frames; actual decoded video/audio |
| Local RTC H264/Opus | `PenMppVideoEncoder`, `powerEfficientEncoder=true`; live stats11 encoded/11 decoded RTP frames and `ExternalDecoder (PenMppVideoDecoder)` |
| RTC reception | H264 consumer callback13 frames and73728 audio frames; eight DataChannel sends/echoes for each RTC codec |
| Home with source live | Navigate to the stock Home app; orderly native exit143,0.568s cleanup; database/storage barrier completed |

Native RTC encoder destruction counted14 outputs. Stats and callback totals are
sampled at different moments; do not compare them as simultaneous frame
conservation or sustained throughput. Both RTC peers are in one browser with
no ICE servers. This is not an independent-host or Internet sending result.
The provisional RTC initialization ceiling was60fps at640x480; it is not
evidence of60fps actual capture or full-HD60 encoding. Admission now checks
the combined macroblock workload instead of clamping the request to30fps.

Native consent preceded each real audio/video acquisition, and native Stop ended
the source. The diagnostic still explicitly stops MediaRecorder after source-end
events; browser-wide automatic finalization remains unresolved. Recording blobs
were bounded to8MiB in RAM and discarded after replay, with no saved/uploaded
user media or microphone monitoring. Synthetic WebCodecs pixels are a separate
encoder test, never a substitute for the physical capture cases.

## Failures That Changed The Implementation

Private evidence remains under `diagnostics/mpp-vea-cpu-y07-20261019-*`:

- b: Linux's generic adapter forced GPU-buffer storage despite the native CPU
  contract. Native configuration rejected it; only the explicit Pen path now
  requests shared-memory input.
- c: WebCodecs' default GOP10000 exceeded the initial arbitrary600 limit. MPP's
  frame-number range supports the larger value without retaining10000 frames;
  the exact request is now admitted up to65535, with a regression test.
- d: WebCodecs passed; a tap preceded verified input admission. The harness now
  waits for the real clear touch gate, never overrides permission or uses JS click.
- e: a real H264 camera recording exposed invalid unspecified color IDs and
  software fallback. Per-field UNSPECIFIED mapping fixed the cause; fallback was
  not relabeled hardware success.
- g: H264 recording replay passed; the test incorrectly required a stop-time
  Flush API call which the upstream recorder does not make. It now navigates
  away and requires the native encoder's exact destruction/output count.
- h: RTC's provisional60fps startup hit the fixed30fps rejection. A bounded
  resolution/rate check now permits this smaller workload without lowering fps.
- i: final successful matrix. Early a/f attempts failed host preflight before
  device use. Build f/h/j/l were refused by the20GiB reserve, not compile errors.

Expanded duplicate runtime trees were removed only after complete SHA256
comparison against retained AMRs. Initial WPE/Chromium rollback packages,
SDK/source trees, receipts and user data were retained; no disk guard was lowered.

## Artifacts And Tests

Private paths relative to `/srv/wpe-build/chromium-pen/`:

- Runtime: `runtimes/pen-cpu-m150-c293c07c53a1-2c9cfc16`.
- Runtime manifest SHA256:
  `d08e289efcee6a4a40c435b454fca88290ff2a68da84e80919cb5c4cd89c8357`.
- Unstripped engine SHA256:
  `c293c07c53a16dac7f3be528c6fa7acd581e2c459ee19954871f639a682940ff`.
- Packaged engine SHA256:
  `bf807c318a957a9f493553a96ef4475be2c0f1c2c2af59c260c39727c6cb12fd`.
- AMR: `packages/miniapp-63cwepj9/8001779591038450.1_0_0.amr`, SHA256
  `ad8ddc952f27b26a924801edcb0b39f9050753c5e19b1f488ad6c4363f7b34cc`.
- Final receipt: `diagnostics/mpp-vea-cpu-y07-20261019-i/receipt.json`, SHA256
  `db299b92ef8d3fc732f891b6e80d449606cb637d9d5d4fb158395b95907110e8`.
- Full tests: `logs/mpp-vea-npm-20261019-f.log`, SHA256
  `9b40dd1adaf5d1a398ac3595fc667af3ec6e7004c10fb9b739e8137f1040558b`.

35 engine patches replay exactly; the11027-target production dependency gate
has no Shell/web_test/test_support dependency. All78 runtime ELF objects pass
AArch64, GLIBC<=2.36/GLIBCXX<=3.4.29 and dependency closure. `npm test` passes,
including actual native-adapter ASan/UBSan fault tests and provenance rejection;
this does not claim sanitizer coverage of the entire Chromium VEA/service.
`npm run check` exits0 with the existing optional global cnpm recommendation.

Reproduce with `miniapp_session_trial.py`, explicit Y07 serial/new output/AMR,
`--rounds 1 --touch-actions --capture-av-actions --capture-encode-actions
--capture-hw-encoder-actions --capture-device-profile y07 --require-orderly-stop
--media-fixture-directory chromium/tests/fixtures`.

After testing: no test app/process/forward/owned plane/module, encoder sessions
empty, MIC OFF, stock actors preserved and kernel taint0. WPE and user data were
not changed; no phone, paid game or Douyin was used.

## Remaining Gates

GPU-composed native-direction capture/encoding passed the subsequent bounded
Y07 trials below. A second SKU, four directions, sustained resource
and performance measurements, resize/rate/cancellation stress and independent
receiver sending remain pending. Normal owned camera-mode negotiation and
automatic recorder source-end finalization are not replaced by fixed-format
diagnostics. Browser HEVC decode is still separate; this RK3562 has no admitted
HEVC encoder. Kernel ABI/DT/config variants, corresponding source/notices,
codec patents, sandbox and public release remain part of the unchanged full goal.

## Subsequent Mali Composition Acceptance

The same engine and encoder library were assembled as `gpu-private`, using the
existing system-owned Mali node. No kernel module was loaded or unloaded. Two
fresh-package trials (`mpp-vea-gpu-y07-20261019-b` and `-c`) passed WebCodecs,
physical-camera VP8/H264 recording and VP8/H264 local RTC. Each requested native
consent; the camera source remained unchanged3264x2448, adapted640x480/10fps.

- WebCodecs:24 encoded/decoded frames, one reopened output, signed timestamp and
  per-frame pixel markers. GPU output reports `BGRX`; all24 frames match their
  limited-range-Y to RGB expectations within the original18-unit tolerance.
- H264 recording:35/33 decoded frames in74537/74887-byte RAM blobs, plus real
  decoded audio. Native destruction totals35/33, without native encoder failure.
- H264 RTC:13 encoded/13 decoded live-stat frames in both runs;
  `PenMppVideoEncoder`, `powerEfficientEncoder=true` and
  `ExternalDecoder (PenMppVideoDecoder)`. Consumer callbacks and destruction
  counts occur at different times and are not simultaneous conservation data.
- Before and after the capture matrix, native GPU-compositing status is enabled,
  Mali WebGL clear/readback matches `[64,128,191,255]`, and actual process maps
  confine Mali to GPU and Weston. No CPU fallback or global Mali load is accepted.
- Home cleanup0.788/0.800s, orderly native shutdown and stock actors unchanged.
  Both runs leave no owned package/process/plane/module/forward, MIC OFF,
  empty encoder sessions and kernel taint0.

Trial `-a` correctly failed pixel validation: its test read packed BGRX as a
planar Y plane. Chromium's `CopyToFormat()` intentionally returns packed RGB for
external textures. The fixture now checks the reported format and all RGB
channels rather than skipping pixels or forcing decoder output to CPU. Host
tests execute the actual fixture with planar/packed, corrupted and unsupported
readbacks; GPU-admission tests reject software composition and Mali leakage.
The immutable `-b` receipt's generic lifecycle label incorrectly says CPU; its
GPU evidence is retained unchanged. `-c` fixes the report label and repeats the
same full trial, reporting `verified-native-gpu-lifecycle`.

The final live VP8 source in `-c` logged one ALSA overrun recovery and subsequent
EAGAIN before Home. Completed record/RTC cases have real decoded audio, but this
is not sustained dropout-free audio acceptance; long-running recovery remains
an explicit follow-up. Automatic recorder finalization, camera mode negotiation,
independent-host sending and the other gates above are unchanged.

Artifacts under `/srv/wpe-build/chromium-pen/`:

- Runtime `runtimes/pen-m150-c293c07c53a1-f83c80e2`, manifest SHA256
  `d3c68c2cae19e755ce5e2791887fbb4518af346dd46eeb38df33ce97eb0d84e0`.
- Package `packages/miniapp-w9mveags/8001779591038450.1_0_0.amr`, SHA256
  `90c89a6899ec871f10f407da45b1483fa7133310862d7e0d044bdf56cf1221b7`.
- Final receipt `diagnostics/mpp-vea-gpu-y07-20261019-c/receipt.json`, SHA256
  `fd7b8a82485c8c8190108dff969b809a26626d78604670795a6a4f4ac879ec4c`.
- Repeat with the CPU command above plus `--capture-gpu-actions` and an explicit
  GPU package (`--gpu-mode auto`); generic `--gpu-actions` is a different fixture.

The GPU runtime verifies84 AArch64 ELF objects, ABI and dependency closure.
The full `npm test` log is `logs/mpp-vea-gpu-npm-20261019-a.log`, SHA256
`b43d9690069fbb231491c80aa7a40446d42dbe510c2374629817636495ae93f0`.
The final extra fixture/admission tests also pass independently. Expanded
runtime copies in the final CPU/GPU package directories were pruned only after
every file matched the retained AMR's bytes and SHA256:1060725300 duplicate bytes
removed, canonical runtimes, AMRs, manifests and diagnostics preserved.
