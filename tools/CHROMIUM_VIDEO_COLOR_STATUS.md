# GPU Video Color Matrix Repair

2026-10-21. Only AArch64 Y07 `7G12000010905426` is operated; Orange/PenChat,
WPE8449 and user data are preserved. No GPU module or refresh setting changes.

## Discovered Coverage Gap

The retained43-patch engine62fa passes four-direction local H264 and independent
host H264/Opus/DataChannel reception. The latter has48 functional memory samples,
largest observed owned PSS+SwapPss313232KiB, minimum MemAvailable481588KiB.
The former adds96 samples, largest313277KiB/minimum488588KiB. These are not
continuous peaks, allocator attribution, FD censuses or performance comparisons.

The old HEVC fixture proves luma/timestamp identity but has neutral chroma, so
it cannot detect a YUV matrix error. The new generator adds three non-neutral
patches, retaining the existing ordinal marker,12 WebCodecs packets and60-frame
MP4/MSE cases. It decodes its own encoded output using host FFmpeg to bind RGB
and NV12 reference values; original encoded bytes and reference hashes remain.
Browser sampling honors packed RGB/BGR ordering and NV12/I420 plane offsets.
The collector independently compares observed values, not a claimed success flag.

## Hardware Root Cause

Old-engine GPU trials b/c fail `WrongDecodedChroma`, with restored app/fixture
state and unchanged kernel health. Trial a remains a passing **gray-only** result,
not color acceptance. A separate explicit CPU/VPU control matches decoded raw
YUV exactly in MP4, MSE and all12 WebCodecs frames.

| Patch | Host BT709 RGB | Old GPU RGB | Largest Error |
| --- | --- | --- | ---: |
| Red |226,66,16|213,54,21|13|
| Green |28,196,48|42,224,53|28|
| Blue |23,72,226|30,69,220|7|

The GPU frame still declares limited-range BT709. An independent forced-BT601
host decode matches these wrong GPU colors within2 levels. The source explains
the observation: `NativePixmapEGLBinding` deliberately chooses601 for709 video
to match legacy BT601-only DRM overlays. Pen Browser's cooperative Wayland path
composites video into RGB rather than that legacy overlay, so the workaround
applies an incorrect conversion before texture sampling.

## Scoped Fix And Build

Patch `0420-honor-pen-dmabuf-color-matrix.patch` adds only the BT709 EGL hint for
`pen_production_embedder && is_linux && ozone_platform_wayland`. Other targets
retain the old behavior;601,2020-NCL, full/limited range and RGB import handling
are unchanged. No CPU conversion, driver replacement, frame lifecycle, memory,
JIT, isolation or pacing policy is added/changed.

Actual attribute-selection code from the pinned original and patched source is
compiled under ASan/UBSan. Original control fails the new709 expectation;
patched Pen and legacy cases each pass37 selections. Mocked format/getter/EGL
destination boundaries are explicit, not a real EGL call. Actual generated GN
and object rules separately confirm the flag in the real ARM64 compilation.
The first host harness attempts lack a Chromium header-root include and remain
failed; no native source or SDK is altered to hide that harness error.

The owned six-job build `dictpen-chromium-color-matrix-20261021.service` completes
exit0 with a fresh link and44-patch replay. The old318MB unstripped engine,
receipts and all43 referenced patches are preserved before modification;
`patch-series-receipt.json` closes the initial top-level-only snapshot's missing
nested files. No Ninja restart or fabricated build receipt occurs.

New runtime: `runtimes/pen-m150-f8623550b76d-03fe7092` under
`/srv/wpe-build/chromium-pen`. Only `pen_browser` and the newly bound engine-notice
manifest differ from the retained `62fa/96ab6a87` runtime. The274-component /
282-file notice audit and86-ELF ABI/CPU+GPU dependency checks pass. Existing
embedder, JSAPI269ee328, backend, official MPP, driver and explicit worker-v1
visibility experiment are unchanged; the default direct path is not promoted.

## Actual Candidate Result

Y07 native GPU HEVC MP4, MSE and twelve WebCodecs frames pass unchanged8-level
chroma tolerance, maximum error2. Selected retained scanout pixels also match
the independent RGB reference within2. The CPU comparison's retained RGB has
maximum error8, while its raw decoded YUV remains exact. Three fixed interior
points do not certify whole-frame integrity or moving physical scanlines.
Main10 and HEVC hardware encoding still report unsupported. No cloud account,
physical camera/microphone capture or H265 RTC acceptance is involved.

### H264 Regression And Observation Failure

New-engine local-media trial a fails in rotate180's RTC sample with shell FD
observer status72, after earlier completed local/RTC windows. The receipt is
failed/restored; no unique errno or decoder-failure cause is inferred. It is
not silently retried or promoted as a four-direction pass.

The rotated-media actor now reuses the existing native proc-FD probe. Each
sample requires the complete, explicitly non-atomic census, canonical executable
and birth identity, actual MPP FD and mappings. Native ENOENT-only bounded
retries, permission/identity failures,250ms budget, decoder/pixel progress and
640MiB PSS+SwapPss /80MiB headroom guards remain. The source is unchanged; no
unknown FD is ignored or reported as zero. Actual sampler-wiring, real host CLI
and native fault/sanitizer tests pass. Other memory-only observers retain their
original scope; twelve snapshots are not ten-cycle leak acceptance.

Local retry b and independent host-receive trial a then pass **all four new
engine sessions**. Each retains direct MPP/DMA-BUF, progressing video and audio,
eight DataChannel messages each way, scoped Mali, correct marker/letterbox
pixels, new relative-rotation session and orderly Home. Host Chrome generates
720p H264/Opus; neither endpoint captures physical devices or uses cloud time.

| Direction | Local video callbacks | Same-pen RTC callbacks | Independent receive callbacks |
| --- | --- | --- | --- |
| native |34 ->572|16 ->297|22 ->601|
| rotate90 |34 ->572|15 ->295|24 ->607|
| rotate180 |34 ->570|15 ->295|24 ->601|
| rotate270 |35 ->574|13 ->295|23 ->609|

Local/RTC has96 complete snapshots, largest sampled PSS+SwapPss313008KiB,
minimum MemAvailable478976KiB; remote receive has48,310452KiB/489560KiB.
Maximum native scan durations are13.78/8.96ms, with at most2/1 bounded retries.
Faster observation changes sample-window duration, so these frame/memory numbers
are **not performance or memory improvements over the earlier shell observer**.
No current-engine H265 RTC, all-frame tearing or all-SKU acceptance is inferred.

The final audit confirms unchanged MiniApp273/birth89, no browser/fixture/
supervisor/copy or owned forward, removed test packages/data, plane75 disabled,
primary preserved, GPU suspended/utilisation0 and taint0. All actors clean up
their owned helper/services; no module is loaded/unloaded and Orange is untouched.

Full source-stage `npm test` passes, including the actual color-block sanitizer
test, pixel-plane fixtures and all repository gates. `npm run check` exits0 with
existing cnpm/Node advisories. This source-stage run predates the separate media
FD-observer change; later combined results must carry their own log/identity.
No acceptance flags or default runtime are changed by these checks.

## Evidence

Paths below are under `/srv/wpe-build/chromium-pen/diagnostics`.

| Receipt | SHA256 |
| --- | --- |
| `engine62fa-y07-hevc-20261021-c/receipt.json` (failed) | `b075ec2603d5dcee7337b4e56e8b137d22948a55cab883093db48718fef1ce21` |
| `engine62fa-y07-hevc-cpu-20261021-a/receipt.json` | `76b37c986edffe60294dd4e87c6b29254ce99e037b049b6d2cac8cae07e30193` |
| `pen-color44-y07-hevc-20261021-a/receipt.json` | `1594dc01291d67928c5b314fc5542c905212a8799277cd728522f180525e094b` |
| `engine62fa-media-delivery-20261021-a/color-attribution.json` | `fc74457bb49ed4568cde69c2958ab0443d25be448fd2575d6aac7305fc41edc4` |
| `engine62fa-media-delivery-20261021-a/native-pixmap-color-source.json` | `38aea22f7d5d9cc535ceca7e6aa5818b03c06ec8cc8af1d1dbdfa165adb6e765` |

Runtime manifest SHA256:
`a4d2320254917da72c8a029667146c7a6b2f9e2a84b537d45efde612a2ba8441`.
Source/fault tests and current real media are not full browser, all-SKU,
performance, driver-unload, patent, corresponding-source or public-security
acceptance. All immutable artifacts, failures, rollback and user data remain.

| Additional receipt | SHA256 |
| --- | --- |
| `pen-color44-y07-local-media-20261021-a/receipt.json` (failed) | `f84bb19811a285db1fbbdeddc5144c4680a610f689877933d2c0d881e17efa27` |
| `pen-color44-y07-local-media-20261021-b/receipt.json` | `cb1ed4798827d09402b9fbada02fe9281cb67d3d0c0741b5256d7d1d1b2060bb` |
| `pen-color44-y07-remote-media-20261021-a/receipt.json` | `74a2fd67b0e7ac79f716d7ca57d92922234ccc17773468be7fabe07289857ed9` |
| `engine62fa-media-delivery-20261021-a/retained-chroma-points.json` | `ab447387d11884c56046d33285d12890715635af84e968da97863e95e63b1b79` |

Combined `npm test` exits0 with native sanitizer and all repository gates:
`logs/pen-color-native-observer-full-tests-20261021-a.log`, SHA256
`7a7a4332f9d8b370a18e386ceccc33e77f230fb60c9c70ce98eac6ad162b5b95`.
The initial source-stage full-suite SHA256 is
`25850a8dd270061fd0733b9d1c154f5a86880a2bd9aeb0605d9064534bac193e`.
Public archive checks still reject independent incomplete acceptance gates;
engine/Mali material checks passing is not full public-release approval.
