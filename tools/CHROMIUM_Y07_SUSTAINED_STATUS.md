# Y07 Sustained CPU And Mali Checks

The current-engine GPU dense-page follow-up is appended below. Earlier CPU
dense/GPU WebGL observations retain their original engine and workload scope.

## Scope And Fixed Inputs

2026-10-17, only Y07 `7G12000010905426`, AArch64, native `568x1210`,
framework/touch rotation180. Neither the landscape ARM64 serial nor the
connected ARMv7 serial is installed or exercised by these tests. WPE and its
user data remain untouched; all test data belongs to fresh app8450.

No production source, memory policy, driver, refresh or media protocol changes.
The unstripped engine identity remains `9996b05a161c...`; both runtimes contain
the same stripped `pen_browser` SHA256
`5732c794a5c3512a496a02845e37fa9bcaa2c8b3f3777e87c22087a9c6d09b5a`.
JSAPI remains `a0e243d31a82...`. The packages add only the explicit diagnostic
fixture, capture/CDP flags and 1800-second safety deadline. They are not ordinary
or public packages. No live website, Douyin or paid game is used.

The collector and fixtures are frozen at `93a0fc1`. A private source archive
also retains both real stability/FD modules; every receipt probe and fixture
hash matches it. No input source changes during either run. The archive SHA is
`54041e133c93fcaaacc29e74b13dd16fe39de54eedaea8d4f434cd9aa62fa4db`.

## Workloads And Acceptance Method

CPU runs the dense fixture: 480 cards, 96 unique PNGs, 480 decoded images,
shadows/transforms and programmatic 30Hz scrolling. Mali runs the existing
mixed WebGL/Canvas2D fixture with 64 draw calls and 16KiB textures at 30Hz.
These are different workloads, **not a CPU-versus-GPU speed or memory A/B**.

Each path completes fifteen full 60-second active windows. Browser, Renderer,
GPU-service, Weston and supervisor PID/birth cohorts stay alive across all
windows; only the local workload iframe is recreated between them. There are
short stopped-image/resource observations between windows, so this is not one
uninterrupted game, video stream, WebGL context or document allocation lifetime.
The CPU path still has a Chromium GPU-service process; that name does not mean
Mali compositing. Actual feature status distinguishes software from Mali, and
Mali scope/maps are checked in every accelerated window.

Full active PSS, SwapPss, CPU and native KMS observations are collected without
pipeline tracing. Protective limits remain 640MiB owned PSS+SwapPss and 80MiB
system MemAvailable. No forced GC, drop_caches, swap or clock changes occur.
After exactly two preselected warmup windows, the existing plateau screen
allows at most 8 extra FDs, 4 named DMA-BUF descriptors per core role and
32MiB released PSS+SwapPss growth. Missing samples, identity changes or a safety
stop fail the case instead of becoming a successful short sample.

## Results

Both cases complete orderly and pass that bounded resource screen. Raw samples
are independently reprocessed with the actual stability and KMS functions;
retained PNGs are reopened rather than trusting saved pixel summaries.

| Observation | CPU Dense | Mali WebGL/Canvas |
| --- | ---: | ---: |
| Active duration | 900.080s | 900.177s |
| Active resource samples | 525 | 577 |
| Peak owned PSS+SwapPss | 306.29MiB | 274.46MiB |
| Minimum system MemAvailable | 267.19MiB | 196.00MiB |
| Maximum sampled SwapPss | 0 | 13.52MiB |
| Released memory growth after fixed warmup | 2.28MiB | 3.21MiB |
| KMS FPS, median across windows | 27.80 | 29.94 |
| KMS interval P95, median across windows | 67.54ms | 50.65ms |
| Final stopped pixel observations | 255 image cells | 15 WebGL samples |
| Maximum stopped-pixel channel error | 0 | 0 |

All five core roles have zero released-phase FD and named DMA-BUF descriptor
growth. CPU FD counts are Browser129, Renderer79, Weston23, supervisor6 and
GPU-service70. Mali counts are 135,90,36,7,101 respectively; named DMA-BUF
counts are 2,0,4,0,4. Descriptors are not unique allocation counts.

The late Mali run includes a transient system-memory reduction and later
recovery, and nonzero SwapPss. Do not hide this with average PSS or claim a
zero-swap run. These observations do not attribute all system/driver memory to
the browser. Core cohorts remain unchanged and no protection threshold is hit.

**The absolute pacing gate remains open.** CPU P95 still approaches68ms and
Mali P95 is not strictly below50ms. This resource test does not prove physical
scanout continuity, hardware input latency, real-game performance, absence of
every leak, long media, rotated soak or another SKU's sustained behavior.

## Artifacts And Cleanup

Private package root `/srv/wpe-build/chromium-pen/packages`:

- CPU `miniapp-67j89_7b`, AMR SHA256
  `aa60e45d2f75a212aee25bb0d551370c7ca624e4e9f7183f2ff44dbd49f6fea1`.
- Mali `miniapp-rffjhc2x`, AMR SHA256
  `b5889f3209c02bc39b1bcdb024109a6105163c92c670582acd8f047801e13044`.

Raw cases are `y07-soak-{cpu,gpu}-20261017-a` in the private log root.
CPU receipt SHA256 is
`0692649206153f70a6b6674c24dee8b0d25f9814888dbf7a0f51d58565d5ef02`;
Mali receipt SHA256 is
`635fc6d5202d60a0f9c06548d72dc27d22d561a974004a1c38ef6da6d0912608`.
Sources and the delivery manifest are retained in
`deliveries/y07-sustained-20261017`. An initial host-only package invocation
used system Python without pyelftools and failed before staging/device access;
the successful builds use the existing Chromium virtualenv, without changing
system packages or concealing the failed log.

Both receipts verify orderly registered-Home exit and complete owned cleanup.
Independent final inspection finds app8450/data absent, no owned browser,
Weston, supervisor, fixture, forwarding or transfer-directory residue, and
plane75 disabled. MiniApp3037/birth2040343 remains sole DRM master; primary54
is intact, crash counter stays1, taint0, volume134/134 and amplifier0. Browser
startup used existing GPU nodes, with no browser-loaded modules left behind.
The old WPE installation and user data are not changed.

Full `npm test` passes in `y07-sustained-final-npm-20261017.log`, including
host native-module ASan/UBSan, ABI/runtime and patch/overlay checks. It is not
a fully sanitized Chromium rebuild. `npm run check` exits0 with the existing
cnpm recommendation. Eight newly generated asset/library subtrees are removed
only after all1,612 files match the retained AMRs byte-for-byte: 1,096,933,020
logical bytes, not a physical-space saving claim. Both archives are rehashed
after pruning; SDK, canonical runtimes, sources and raw evidence remain.

This accepts only the stated current Y07 native-layout plateau tests. The
overall adaptation, remaining IME interface/ordinary-package gates and public
security/license release remain unaccepted.

## Current-Engine GPU Dense Follow-Up, 2026-10-20

Y07 alone completes fifteen full60-second native568x1210 dense-page windows
with the frozen `be677e78310f...` engine and `d143554fbc8e...` JSAPI documented
in [current Y07 GPU evidence](CHROMIUM_CURRENT_Y07_GPU_STATUS.md). Scoped Mali
is verified in each window. No engine, memory, refresh, GPU driver or media
protocol changes are made. App8450 is fresh; WPE and user data stay untouched.

This is the dense480-card/96-image/480-decoded-image fixture with shadows,
transforms and programmatic30Hz scrolling, not the earlier GPU WebGL workload.
Five core process PID/birth cohorts survive all windows. The workload iframe
is recreated between windows; this is not uninterrupted game/document lifetime.
Full active resource/KMS sampling is used without tracing. The host test suite
overlaps part of this run, so these data are not a controlled speed A/B against
earlier engines, CPU, a physical swipe or a real GitHub page.

The released checkpoints now use the production read-only native proc-FD
observer, rather than shell `ls` enumeration. Every core role requires a live
birth/executable match and a complete, explicitly non-atomic census. Partial,
stale or malformed replies fail; there is no shell fallback on probe failure.
The observer is ABI-checked, SHA-verified on device and bounded by timeout;
source and adapter fingerprints are retained in the receipt. New regression
cases execute the actual collector and actor callback, including rejection of
partial replies. The C observer's actual-source ASan/UBSan tests remain enabled.

| Observation | Current Mali Dense |
| --- | ---: |
| Active duration / resource samples |900.142s /525|
| Peak sampled owned PSS+SwapPss |343075KiB (335.03MiB)|
| Minimum system MemAvailable |359884KiB (351.45MiB)|
| Maximum sampled SwapPss |0|
| Released memory range after fixed2-window warmup |306910–320646KiB|
| Growth from fixed third-window baseline |7970KiB|
| KMS FPS min / median / max |28.68 /28.82 /28.95|
| Window interval P95 min / median / max |67.536 /67.547 /67.558ms|
| Complete native FD censuses |75;0 retries;0.296–1.845ms|
| Reopened stopped-image pixel observations |243; maximum channel error0|

Released FD/named-DMA counts remain Browser135/2, Renderer91/0, GPU102/4
and supervisor7/0. Weston ranges36–37 FDs and4–5 named DMA-BUF descriptors;
its growth is1/1, within the predeclared8/4 screen, not falsely reported as zero.
All resource and commit summaries are independently recomputed from raw data;
PNG pixels are reread from the retained images. Descriptor counts are not
unique allocations, and sampled PSS does not account for every driver resource.

**The bounded resource screen passes; the absolute pacing gate does not.**
FPS exceeds27 but P95 remains above50ms. Stopped pixels do not establish
physical no-tearing, all-frame completeness, game or hardware-input latency.
Other directions pass only finite geometry/touch/Mali checks after the native
soak, not additional fifteen-minute tests. Second-SKU sustained acceptance is
still open. No production GPU fix or memory/performance improvement is claimed.

Artifacts are under `/srv/wpe-build/chromium-pen/`:

- Package `packages/miniapp-seabq_7k`, AMR SHA256
  `3bc6c2fd0b9aaf6076711b4b0e3eec7e8b111f8b85dcb3511096f81d1391df64`.
  Its explicit diagnostic/capture/CDP lease is1800s; this is not an ordinary
  release package. Fixtures and observer are separately deployed, not bundled.
- Raw `diagnostics/current-be-y07-gpu-dense-soak-20261020-a/receipt.json`, SHA256
  `35f45520c98fe0f4be9a206c932db6ae87fd9204c949168366fbcd3f2c36ea36`.
- Frozen-source `npm test` receipt
  `diagnostics/current-be-y07-dense-soak-host-tests-20261020-a.json`, SHA256
  `f92cac7f7526b6066439cc5632c5c35c6bfdee603a9ec1e274fa8fa235a5eb8a`.
  Exit0, inputs unchanged; log SHA256
  `d41d857edbe9ee1d60f96c06ae6cf3a6bf1b561ac6382c7da97b958594473476`.
  Includes native ASan/UBSan, runtime/ABI, license and patch/overlay checks;
  this is not a fully sanitized Chromium rebuild. `npm run check` exits0 with
  the existing cnpm recommendation and Node deprecation warnings.

Home exits orderly after restoring native direction. Independent inspection
confirms MiniApp273/birth89 remains sole DRM master, primary54/FB125 intact,
planes75/89/103 disabled, no browser/probe/app8450/data/run directory/forward/
fixture listener residue. Stock Mali is preserved, no browser modules remain,
taint0 and crash counter remains absent. Y07 capture card1 is closed/MIC OFF;
MPP sessions are empty. Whole retained kernel-log error-pattern matches are0,
not a replacement for exhaustive hardware fault diagnosis.
Independent audit is
`diagnostics/current-be-y07-dense-soak-final-audit-20261020-a.json`, SHA256
`d74dd7a01c6dd91bf8aa31c633508165a900bd8df1061ddb5ce95881b35badd3`.

Exactly two verified expanded package copies are pruned:824 files,
574102876 logical bytes. The sealed AMR is rehashed unchanged; SDK, canonical
runtime, sources, rollback and evidence stay. Prune receipt SHA256:
`42743d0822fc8414391fafe57e60f10529c39888c8ae0e99a6ba513a67b664c2`.
Current host free space is about19GiB; logical duplicate bytes are not a
claim about net physical savings.
