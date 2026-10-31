# Engine45 GPU Capture And Codec Regression

2026-10-21. This renews actual Y07 media/source-lifecycle evidence on the current
shader-cache engine instead of assigning older engine44 results to it. It also
closes a gray-only H264 test gap. Browser rendering, driver, media protocol,
memory, refresh and default scheduling policies are unchanged.

## Frozen Runtime And Device

- Engine `a50f90d9b4c1daa2d300625a79b4d07d8a3ad30d4718773d4bc3cb3d7b1df843`,
  Chromium150 baseline `d3091a1912a6669eb7bf4afac17352c9c314b04d`,45 patches.
- Source-bound runtime `pen-m150-a50f90d9b4c1-50edbfff`, manifest SHA256
  `6315928322b3b8191793a7dc6c3d817062aef8194e914f1b5658fc2711d9fada`.
  All runtime payload hashes match the previous `a50f90d9b4c1-b224d859` runtime;
  renewed helper/build metadata does not imply a new engine build.
- Ordinary7ms backend SHA256 `addda89fabdce03ca218005698998153c13a6d65a88537973712323e52a16f80`;
  no repaint, external-clock or sync-file experiment is enabled.
- JSAPI SHA256 `269ee328b6d2984724667656547664e44d08c39d9dfa77657e12cccaa5e5163d`.

Only actual Y07 `7G12000010905426`, AArch64/Linux5.10.160,568x1210/framework180,
is operated. MiniApp273/birth89 remains alive and DRM master. Stock Mali is
already present; no KO, firmware, camera-format or harness mixer write occurs.
Orange is offline. WPE8449, default package and user data remain untouched.

Two independent8450 diagnostic archives use the same runtime/native library,
system-ask capture, auto/scoped GPU, configured touch and600s lease:

| Purpose / Package | AMR SHA256 |
| --- | --- |
| AV / `miniapp-lyyf42ec` | `966dfba87eccc0d3d80eb09904ef09a7dc73be8096789c566dd8f00bd7fb6ec1` |
| HEVC / `miniapp-mdfhtz8v` | `73814c9c66dcbad29ee63e815d162acb0b029f4b44611e908f17f5524e77a475` |

Assembly/package checks revalidate source, overlay, dependency/ABI closure,
notices and sealed contents. Entry remains native spawn/supervisor, no run.sh.
These are bounded development diagnostics, not public/security promotion.

## Real Sources, Recording And RTC

The existing measured source is `/dev/video30`, fixed3264x2448 NV12, plus PDM
card1/device0. Encoding tracks request at most640x480/10fps; that is not proof
of full-sensor30fps performance. Native consent, source ownership, actual hardware
encoder output and real decoded data are required, not probe initialization.

The strengthened final run observes:

| Path | Decoded video / audio frames |
| --- | ---: |
| VP8 recording |33 /150528|
| H264 recording |32 /148480|
| VP8 same-browser RTC |13 /74752|
| H264 same-browser RTC |13 /73728|

Both RTC codecs connect with Opus and eight DataChannel messages each way.
H264 additionally requires native PenMppVideoEncoder and power-efficient outbound
evidence. Paused recorders finalize exactly once on native source Stop, without
page `recorder.stop()`. An encoder is closed while pending and reopened once.
Real sources remain active for normal Home cleanup, rather than relying only
on an already-stopped page. No raw or encoded recording is saved/uploaded;
media stays in bounded RAM and same-browser loopback ICE.

The separate lifecycle run verifies Deny; audio-only Stop with video progressing;
video-only Stop with audio progressing; native Stop of both; physical control
center revocation; owned VideoCaptureService/AudioService loss and fresh consent;
then Home with live sources. Source route/format and kernel state restore.
Scoped mappings and real Mali composition/WebGL pixels bracket both AV runs.

## H264 Color Gap And Check

The original24-frame WebCodecs probe encodes only neutral chroma. Its passing
ordinal/luma result cannot detect RGB/BGR swaps or601/709 matrix errors. Keep
the initial gray-only run and its source identity; do not relabel it color-tested.

The same input generator now adds three non-neutral32x32 I420 patches while
retaining all timestamp, ordinal, count, reopen and close checks. Native host
validation independently checks all24 frames/three patches with the existing
8-level color tolerance. It reuses the proven planar/packed color validator,
whose numeric behavior is unchanged; error labels become codec-neutral.

Independent host FFmpeg conversion exactly matches the fixed709 RGB references;
forced601 differs by15/27 levels on red/green and would fail. This validates
the synthetic oracle, not hardware encoding by itself. The real Y07 H264
encode -> GPU decode run then passes all72 patches, maximum error2, using BGRX
readback normalized to RGB. No shader/driver workaround or tolerance relaxation
is introduced to make this pass.

## HEVC Scope

Current-engine Main8 MP4 and MSE each play the60-frame clip, with58/57 sampled
processor callbacks and three player-reported drops each; those asynchronous
counters are not added or called zero-drop. All12 WebCodecs frames also pass.
Actual native MPP/DMA-BUF ownership and non-neutral colors pass, maximum error2.
Main10 and HEVC hardware encoding explicitly report unsupported. An advertised
`video/H265` RTC capability is **not** a new independent H265 stream test;
this batch does not claim one. No HEVC encoding capability is invented.

## Host Failure And Consolidation

The first full host run fails an older mock decoder that returns only a Y-plane
layout, incompatible with the new chroma sampling. Its log is retained as
failed; real hardware results are not reclassified. Consolidate the duplicated
new pixel mock into the existing native-encoder fixture test, providing complete
padded RGB/BGR/NV12/I420 planes. Corrupt luma, unknown format, frame close and
automatic/explicit recorder finalization negative checks remain. This removes
duplicate test code instead of maintaining two pixel simulators.

These codec/byte-transport mocks test the actual fixture generator/sampler,
not real encoding. The Python oracle rejects swaps, matrix errors, missing/
duplicate frames, wrong positions and nonfinite values. Hardware acceptance
above comes from separate actual browser/native/source evidence.

The corrected full `npm test` run exits0, including existing native ASan/UBSan,
runtime/ABI, licensing and patch/overlay checks. This is not an engine-wide
sanitizer build. `npm run check` exits0 with the existing cnpm/Node advisories.
Code changes are scoped to fixture/host validation and test consolidation
(`bbad1b5`, `23ef2e5`), not a new native engine or browser runtime behavior.

## Cleanup And Evidence

Independent audit verifies four distinct orderly native/Home sessions, unchanged
MiniApp/master, plane75 FB0/no CRTC, no owned browser/Weston/supervisor/copy/
fixture/probe/package processes or forwarding, removed8450/data, GPU suspended/
utilisation0, MIC OFF/PCM closed, unchanged fixed camera format, no new modules
and taint0. Home cleanup observations are0.833/0.771/0.706/0.831s; these are not
controlled performance A/B. The initial audit assumed a string PID; its retained
source and explicit correction now require the actual producer's integer273 and
unchanged birth89 without coercion. No device guard is waived.

Git extraction additionally verifies actual served fixture hashes against
e34942a for the first three runs and bbad1b5 for the strengthened color run.
This is post-run verification, not a fabricated earlier attestation. All old
and new observations retain their original source/AMR identities.

Private evidence root `/srv/wpe-build/chromium-pen/diagnostics/`:

| Artifact | SHA256 |
| --- | --- |
|`current45-y07-real-capture-20261021-a/receipt.json`|`b760ff9dd1bb82455bac39b3466559456c300e5ad218dba878155692a19e8d3c`|
|`current45-y07-av-lifecycle-20261021-a/receipt.json`|`d97ceca1ec8ba2f9115769e66030692ad1ecf62d29b53ed7368b51467a63d64d`|
|`current45-y07-hevc-20261021-a/receipt.json`|`c67bf526f2dcfcdc19eaf18de057e30d572a27697fa8a215de04ab43d4f4fe87`|
|`current45-y07-color-capture-20261021-a/receipt.json`|`09881a154c489092173aded5c75a92b5b4fe76022f8043c63b21bc500266dff6`|
|`current45-h264-color-oracle-20261021-a.json`|`b1939dc867b0e504e834af8ebf8a7209dac385eb72e0a95138948ef66267d52e`|
|`current45-media-final-audit-20261021-a.json`|`dbebbe83025f70657bb1bc0330b4aec6f2b50be20601868f63173e30290ca308`|

Host logs under `/srv/wpe-build/chromium-pen/logs/`:

- Failed `current45-media-host-tests-20261021-a.log`:
  `45b392b575fcdf5dd412051913a9f451433ad54536a2dac26481a508cdc8bdb5`.
- Passing `current45-media-host-tests-20261021-b.log`:
  `60bac7556f6d34b9f9884b362aa567194498b61d4a42201cbea466c31a513285`.
- `current45-media-check-20261021-a.log`:
  `394f8275346e082c07b65c5aa0f027dd39a20635b0882a3435eca5906108c9a9`.

Byte-verified pruning removes only the two sealed-AMR-identical expanded native/
runtime stages:1,203,927,624 logical bytes. Canonical runtime, AMRs, source,
SDK, rollback and raw evidence remain; root/home free space is about25/67GiB.

This native-portrait diagnostic scope does not accept new ordinary/four-direction
capture, independent-host sending, sustained A/V quality or performance,
physical no-tearing, another SKU, rich SDK IME, safe matched KO teardown or
public source/license/patent/security delivery. Earlier pacing failures stay
failed, WPE remains available and the full Chromium adaptation goal stays open.
