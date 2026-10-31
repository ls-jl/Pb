# MPP GPU Context Recovery

2026-10-23, based on `ffc16fd`. A real post-presentation media failure is
reproduced and repaired. This closes one **seekable H264 MP4 / Y07 GPU-service
loss** case, not the complete browser adaptation or all media recovery.

## Failure And Repair

The previous50-patch engine `2aef19323dde` recovers native UI/WebGL after an
owned GPU-service crash, but already-playing `PenMppVideoDecoder` loses its Mojo
connection. `DecoderStream` only permits decoder fallback before its first
output; later disconnects reach the media element as
`PIPELINE_ERROR_DISCONNECTED`, permanently stopping playback.

Patch `0490-recover-pen-mpp-context-disconnect.patch` uses the existing upstream
hardware-context-reset/suspend-resume mechanism:

- `VideoRendererImpl` observes the **actually selected** decoder. Only a
  disconnect from `kPenMpp` maps to hardware context reset. Other decoders,
  allocator/bitstream errors and decoder selection behavior are unchanged.
- Linux `WebMediaPlayerImpl` restarts the media renderer only for a running,
  non-suspended, non-streaming pipeline. It retains the demuxer and seeks to
  the current media time, without changing the page or media-element source.
- A monotonic30s cooldown prevents immediate recovery loops; failures/repeated
  errors otherwise retain normal error handling. Non-seekable/live inputs are
  not rewound to zero. Windows' existing reset logic remains unchanged.

The patch is the single maintained engine source; it replays onto the pinned
revision and changes four upstream C++ files. No second source mirror, new IPC
enum, driver, GPU/CPU policy, refresh, memory budget or kernel change is added.

## Workload Qualification

The first320x240 attempt is correctly rejected **before any fault**: upstream
`DecoderSelector` normally deprioritizes platform H264 below360px height, so
FFmpeg is selected. It is not claimed as MPP or GPU-failure acceptance.

The final host-generated fixture is640x360,15fps/720 frames/48s, silent H264,
29433bytes. Every timestamp and center-color reference is independently decoded
with the pinned host FFmpeg/ffprobe. The original runtime policy stays enabled.
Byte-range responses are added only for this bounded fixture file; real C
HTTP tests check GET/HEAD,206 bounds and invalid/duplicate handling. Chromium's
actual Media properties must confirm range support and `kIsStreaming=false`.

One trusted click starts the video. Small diagnostic pause/snapshot/resume
operations occur before/after the fault; active presentation must resume before
injection. The collector never reloads the page, replaces the source after loss,
forces software decoding or loops crash requests. No microphone/camera/audio,
live site, phone or cloud-game session is used.

## Same-Workload Hardware Control

Only stock AArch64 Y07 `7G12000010905426` receives fresh8450 installations.
Orange is inspected read-only. Both cases below use identical collector/helper/
fixture hashes, the same capture ELF and byte-range server:

| Engine | Actual result |
| --- | --- |
|Old `2aef19323dde`,50 patches|MPP starts and decodes120 frames; one GPU fault still produces `PIPELINE_ERROR_DISCONNECTED`, even with Range support|
|Fixed `15240b345f06`,51 patches|One recovery is scheduled; the new GPU initializes MPP, decodes120 and later240 frames, and playback continues|

Runtime payload comparison finds exactly two changes: `pen_browser` and its
engine-bound notice manifest. Platform, Mali/MPP libraries, fonts and other
payloads are identical. The first comparison script incorrectly required the
capture receipt's *runtime manifest hash* to stay identical across engines;
that rejected script remains. V2 compares actual tool path/hash and separately
binds each archive, without rerunning hardware or relaxing media checks.

The fixed case retains Browser, Weston, supervisor/session, page token and one
media-source load. Actual renderer evidence is `gpu -> busy/lost -> gpu`, epoch
1->2. WebGL independently advances more than ten frames **after** restoration.
Both decoder names are `PenMppVideoDecoder`, with owned MPP device checks,
official library maps and `output=dmabuf cacheable_requested=0`.

Video callbacks report no backwards/invalid timestamps or DOM media error.
Paused texture timestamps match encoded indices169 and376; decoded RGB and
retained DRM pixels each differ from the independently decoded oracle by at
most2 levels per channel. The two-state colors do not uniquely encode frame number: this
is timestamp/color/retained-frame evidence, not optical/all-frame identity.
An explicit final media stop releases the new GPU's MPP device before Home.
Home then exits143/orderly with completed storage/presentation cleanup.

## Build, Tests And Artifacts

- Pinned Chromium `d3091a1912a6669eb7bf4afac17352c9c314b04d`,51 verified patches;
  local six-job/one-link build, unchanged JIT/WebGL/refresh configuration.
- Raw engine SHA256:
  `15240b345f0676319a735babdd17bcb10703d4e9f2c1f9323b9de2c18f14c8dc`.
- Runtime: `pen-m150-15240b345f06-b58da8b00c6dfe92`; JSAPI `fa06c046b4c7`.
- Fixed AMR SHA256:
  `baaed8f6caece73fa1f0b81dadad3cf65d0a1eb24bf1b30cfc7ae0e0cccf92e2`.

Full `npm test`, focused regression tests, patch/source replay, production
dependency, ARM64 ABI/closure, source-bound notice and packaging checks pass.
The notice audit discovers274 components/282 files; this is not blanket legal
or public-release approval. The legacy `gpu-private` label is not a blanket
private-only restriction on the licensed Mali binary. No disputed decoder,
`run.sh`, WPE or KO is placed in the diagnostic AMR.

GCC ASan/UBSan executes the actual patch's selected-decoder mapping and Linux
recovery block with mocked clock/controller boundaries, including normal errors,
streaming/stopped/suspended/destruction and cooldown/clock-regression cases.
This is not a fully sanitized Chromium/vendor build or proof of all async paths.
Host generator tests recompute720 references and reject altered streams; fixture
tests require trusted start, one source load and idempotent stop. `npm run check`
retains its existing optional cnpm advisory.

Private evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Record | SHA256 |
| --- | --- |
|`gpu-media-loss-y07-20261023-z2/receipt.json` (original failure)|`ae2957553dbca063d2b33bb4f099d8e068545ab13edfac024193b30b1db1798c`|
|`mpp-context-baseline-range-y07-20261023-aa2/receipt.json`|`bfa0fd3234db8e620973910c014151890770bb3b6552d8444d39d49ee13607f1`|
|`mpp-context-recovery-y07-20261023-aa1/receipt.json`|`7a77f5340b99633ae079c0b6f7bb69dd4d7cb2e503382cb174c2997a282f4841`|
|`mpp-context-recovery-replay-20261023-aa.json`|`b422f95afd6794a8fd8f67791026800bc9f5ae780643edaa478fe3fc7f4712c7`|
|`mpp-context-recovery-ab-v2-20261023-ab.json`|`1a525c292d533d06b4b8ca269ea920ff4f489d107762b330a6e840a1a805aaa6`|
|`mpp-context-recovery-final-after-20261023-ab.json`|`0d80892bf6be23657f71d1a3a2e38cde23e3fae53e92c8b2971814e0024e8006`|

Full/focused logs have SHA256 `beba12fb6aeaad7ebd0d3a9376383de6ee0e4b100506b4027bf31903d9a096da`
and `8842359c856bf02faa30bd5a16d6f2fba993d865325387f74ff11ebe847d610c`.
Failed collector/fixture sources are snapshotted before edits. The verified
old raw engine/build receipts, sealed old/new AMRs and all evidence are retained.

Final checks preserve both MiniApps/boots, cfg, modules, crash counters and
taint0. Y07 GPU is suspended/utilisation0; owned processes/helpers,8450/data,
directories, forwards and planes are released. WPE/data/default package stay
unchanged. Only AMR-identical expanded stages/temporary duplicates are pruned;
source, SDK, canonical runtimes and rollback remain, with root reserve >20GiB.

## Remaining Scope

The independent live H264/Opus/DataChannel follow-up now reproduces a different
failure: after one GPU-service loss, the same RTC peer continues through software
video decoding but does not restore MPP. See
[GPU RTC recovery regression](CHROMIUM_GPU_RTC_RECOVERY_STATUS.md). This does not
extend the seekable-MP4 fix into a claimed RTC fix.

HEVC/MSE/WebRTC failure recovery, long/repeated-fault endurance, CPU/VPU fault
paths, Orange GPU enablement/teardown, optical tearing/performance, complete IME
and public source/license/security gates remain separate. One functional silent
video case does not certify audio continuity, real-site behavior, arbitrary
network streams or permanent Chromium replacement. The full goal remains active.
