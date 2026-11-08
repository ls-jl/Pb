# Official MPP Encoder Adapter

2026-10-19, native production-library milestone on Y07. This advanced the
[codec capability gate](CHROMIUM_NATIVE_CODEC_STATUS.md) without changing the
browser engine/runtime/AMR at that stage. Subsequent browser integration is
linked below; the results in this document are the earlier library-only tests.

## Production Component

### 2026-11-01 Source ABI 2 Migration

New candidates use ABI 2 and SONAME `libpen_mpp_encoder.so.2` (CMake version
`2.0.0`). Rate changes carry a complete `PenEncodeConfig`, including effective
H264 level and GOP. The adapter applies level/rates/GOP together, requests IDR
when level changes, and poisons partial failures. Worker and VEA configuration
are committed only after successful application; explicit negotiated levels
cannot be exceeded. Both the embedder and independent encoder must be rebuilt.

Candidate manifests require `encoder_abi_version: 2`; candidate verification
checks actual ELF SONAMEs, not just filenames. Assembly, supervisor loading,
ordinary sender evidence and new packaging use `.so.2` and reject mixed/old
encoder payloads. Historical runtime manifests are never rewritten: read-only
runtime verification still recognizes missing/explicit ABI 1 with `.so.1`, but
new packaging rejects them. Historical device results below do not certify ABI 2.

Host regressions run the real adapter, worker, VEA control methods and dynamic
loader gate under ASan/UBSan. Candidate/runtime policy tests reject missing/old
ABI declarations, renamed SONAME 1 libraries, and mixed payloads. No new engine,
runtime, AMR or device result was produced for this source-only migration.

`chromium/encoder/` contains an original MIT, versioned C ABI implemented
against the pinned official Apache/MIT Rockchip MPP API. It is independent
of the existing decoder ABI/library and does not use `libv4l-rkmpp`.

- H264 baseline Annex-B, CBR or VBR with a fixed mode per context.
- NV12 input with explicit plane lengths/strides and bounded dimensions.
- One preallocated input/output job, reused only after a completed normal
  MPP task and verified output packet. No unbounded queue or retained frame list.
- Runtime bitrate/frame-rate changes and explicit keyframe requests.
- Per-frame color metadata; changes update VUI configuration and request IDR.
  Input/output range is explicit: no unnoticed full-to-limited conversion.
- Strict packet ownership, bounds, timestamps, complete NAL and IDR/header
  checks. CPU access sync END must succeed before publishing output metadata.
- Positive input timeout uses MPP's normal task API; output has a deadline.
  Failed or ambiguous submissions poison the context, never resubmit input,
  and retain its bounded job until context destruction stops all MPP users.
- Calls/destruction belong to one caller-owned encoder sequence, not the UI
  thread. The C ABI is not itself a Chromium task runner or cancellation service.

The reused frame must republish `KEY_OUTPUT_PACKET` before **each** submission:
MPP's metadata getter consumes that entry. The first real trial encoded one
frame, then rejected an unexpected output packet. The production fix and the
public-ABI fault fixture now model this consumption rather than weakening the
ownership check. Failed trial a remains recorded as failed and cleaned up.

Configuration limits are input-sanity bounds, not an advertisement that every
dimension/rate/level works on every device. The future Chromium wrapper must
validate H264 profile/level and geometry, probe actual device availability and
advertise only its supported configurations. No HEVC encoder is exposed.

## Actual Y07 Result

The test links the **production** encoder library and the unchanged production
direct decoder, rather than reimplementing encoding in a diagnostic:

| Case | Actual outcome |
| --- | --- |
| CBR, limited-range SMPTE170M | 36 frames640x480 encoded/decoded; exact PTS and luma identity markers |
| VBR, full-range BT709 | Another36 frames encoded/decoded; exact PTS and luma identity markers |
| Color signaling | Decoder reports the requested range, primaries, transfer and matrix for every frame in both cases |
| Forced IDR/header path | All requested keyframes are IDR with SPS/PPS;10 total keyframes |
| Runtime rate change | Accepted once in each context; no missing/duplicate output frame |
| Lifetime | Encoder and decoder contexts destroyed/recreated across both cycles;72 encoded and72 decoded frames;114320 bytes |

Input is synthetic CPU NV12, not a camera recording. Nominal15/20fps settings
are not measured sustained throughput; frames are submitted as quickly as the
finite validation allows. No WebRTC sender, MediaRecorder, WebCodecs, GPU/CPU
browser composition, other resolution/profile or second device is certified.

No browser was running. The unique test directory/processes were removed,
encoder sessions returned to empty, stock MiniApp/CaptureFrame/rkaiq births
remained unchanged, and kernel taint remained0. No driver was loaded/unloaded,
phone operated, system module changed, user media saved or site data touched.

## Build, Tests And Evidence

`python3 chromium/build_mpp_encoder.py --decoder-candidate <sealed-decoder>`
uses the matching clean official MPP SDK, compiles only the new adapter,
copies verified dependencies/notices and publishes a content-addressed private
candidate. Source, compiler and artifact hashes plus actual compile commands
are recorded; sources/dependencies are rechecked after compilation. Existing
decoder candidates and browser packages remain untouched.

Run `python3 chromium/tests/test_mpp_encoder.py` for the actual C ABI under
ASan/UBSan with the pinned public MPP headers and injected failures. Coverage
includes partial construction, metadata consumption, malformed inputs, color
changes, rate-mode rejection, post-enqueue timeout, output deadline, wrong
packet/PTS, partitioned/incomplete output, missing IDR/headers and every CPU
sync boundary. Destruction is checked to stop the context before releasing its
frame, packets, buffers or group. This is not sanitizer coverage of vendor MPP.

Use `native_mpp_codec_trial.py` with its existing explicit serial/probe/fixture
arguments and `--encoder-candidate <candidate>` for the finite device test.
The encoder and diagnostic are not installed into a normal MiniApp runtime.

Evidence under `/srv/wpe-build/chromium-pen/`:

- Candidate: `build/mpp-encoder-739f135b893c0825/candidate`.
- Encoder library SHA256:
  `e4d366c9366bcb5407acefae374aa81fe8fb17f85144d6c95501585dcafe9037`.
- Manifest SHA256:
  `09d6f0311ebdfadd4c7988315885ee0da3f47c72936f2ff9b2028d85a94f5816`.
- Successful trial: `diagnostics/production-mpp-encoder-y07-20261019-e/receipt.json`.
- Receipt SHA256:
  `2ea929fd1ef6fa35fb3f0dd7540ab9f5899d1b7a02dfcc48b9cfbfc86f7b0bf8`.

All four candidate ELF objects pass AArch64, GLIBC<=2.36/GLIBCXX<=3.4.29 and
dependency closure. Trial b predates VBR/color admission; c lacks the final
explicit decoded-color assertions. Neither replaces the final e result.
Trial d used identical encoder/probe bytes; e additionally exercises the final
builder's SDK link-library identity checks and sealed manifest.

Full `npm test` passed with the new production adapter's sanitizer/fault tests.
Log: `logs/production-mpp-encoder-npm-20261019.log`, SHA256
`fc751c081ce0ed200a49587703c326a02511ecfa336b754ebff8ea0e8ffc29b6`.

## Subsequent Integration

The later [native Chromium VEA milestone](CHROMIUM_NATIVE_VEA_STATUS.md) now
verifies actual CPU/VPU WebCodecs, real-camera H264 recording and local RTC
hardware encoding on Y07. The native-library results above remain historical;
GPU, other devices and public-release acceptance do not follow from them.

The VEA and explicit CPU/VPU bridge now use a bounded worker, private buffers,
flush and generation-safe destruction. Encoder availability is separate from
Mali graphics; no extra GL context is required for CPU/VPU encoding.

CPU WebCodecs/MediaRecorder/local RTC are now verified in the linked milestone.
Still verify independent-host WebRTC actual H264
output/receiver identity and software fallback. HEVC hardware encode remains
unavailable on this RK3562; browser HEVC decode is a separate pending path.
Camera native-mode ownership, automatic source-end recorder finalization,
long-run memory/performance, all orientations/SKUs, public source/license/patent
and sandbox gates remain open. No public-release approval is inferred here.
