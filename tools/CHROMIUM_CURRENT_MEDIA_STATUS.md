# Current Native CPU/GPU Media Regression

## Paging-Fixed 1242 Candidate (2026-10-16)

The engine pinned in `CHROMIUM_ADAPTATION_GATES.md` now has separate actual
media receipts: `ui-regression-media-cpu-20261016-a` and
`ui-regression-media-gpu-20261016-b`. Both traverse all four directions through
the native menu/restart chain and pass local H.264 plus receive-only local
H.264/Opus/DataChannel: sixteen workloads across the two distributions.

| Sampled Observation | CPU/VPU | Mali/VPU |
| --- | --- | --- |
| Actual decoder output | Cached SHM | DMA-BUF |
| Local first/final callbacks | 33-36 / 579-583 | 33-34 / 556-560 |
| Local new dropped frames | 12-13 | 25-29 |
| RTC first/final callbacks | 14-16 / 290-291 | 14-15 / 296 |
| RTC new dropped frames | 0 | 0 |
| Retained interior RGB | 33,150,242 | 33,150,243 |

The unchanged synthetic clip, MPP libraries/device/frame progression,
letterboxing, native input, connected RTC peers, audio/PCM and DataChannel
checks pass. The GPU uses actual Mali/WebGL and scoped GPU/Weston mappings.
The actor confirms test-app removal, live stock MiniApp and released owned
processes, plane, forwarding, IPC and modules after each run. This is bounded
functional evidence, not zero-drop playback, acoustic-volume or all-scanline
acceptance, a game benchmark or a second-SKU result.

CPU archive SHA256:
`dc902a3cc39ab8b7b7eed7897e270330202ecc79b2b31a57ae3a117c68bd7f4a`.
GPU archive SHA256:
`de992a6d9709b375370aa5ad1dbef8ac1f01cfc05320efc2696c15be6b4620f0`.

Keep the original failed `ui-regression-media-gpu-20261016-a`: its 270-degree
local playback passed the media checks, but a Renderer maps sample failed
parsing while PID/birth remained live. The later complete pass is not a fix
or diagnosis of that intermittent sampling failure. The collector still fails
closed and now retains bounded invalid-record structure without filenames;
tests verify that diagnostic evidence cannot make invalid maps pass.

The rotation collector now rejects any existing app8450 data in every mode,
not only an existing nested database. A mocked real-main fixture covers the
default, media and IME preflight refusals before any device write. Full
`npm test` passes (`cache-resume-npm-20261016.log`); these test-only changes do
not rebuild or alter the sealed engine.

Before resuming, eight generated asset/library trees were verified byte-for-byte
against retained SHA-checked AMRs and removed: 1094028548 logical bytes, no
mismatches (`cache-prune-resume-20261016.json`). Source, SDK, canonical runtimes,
AMRs, raw receipts and rollback material remain. Root free space rose to about
45GiB; `/home` still has only 8.8GiB and is not considered fully resolved.

## Frozen 7a24 Candidate (2026-10-16)

`frozen-media-cpu-20261016-a` and `frozen-media-gpu-20261016-a` both pass on the
current unchanged `7a24f793936dd3a42e58268e404a432abd1e82a773523c09fb90305b8212337d`
engine. Each traverses native/90/180/270 through the actual menu, exit 72 and
frame restart, verifies geometry/corner colors/circle dimensions and physical
corner/multitouch input, then runs local H.264 and local receive-only
H.264/Opus/DataChannel: sixteen bounded media workloads across both paths.

| Sampled Observation | CPU/VPU | Mali/VPU |
| --- | --- | --- |
| Decoder output in every direction | Cached SHM | DMA-BUF |
| Local first/final video callbacks | 33-35 / 577-583 | 32-35 / 558-563 |
| Local new dropped frames | 10-12 | 22-29 |
| RTC first/final callbacks | 14-16 / 289-290 | 14-15 / 296-297 |
| RTC new dropped frames | 0 | 0 |

All cases verify actual direct MPP library/device/frame progress, decoded color,
retained scanout and object-fit letterboxing. RTC has connected peers, continuing
H.264/Opus/audio graph/PCM progress and eight messages each way. Mali composition,
WebGL and GPU/Weston-only driver mappings pass. The same synthetic blue clip
and sealed fixture directory described below are used; no cloud game/live site,
capture permission, driver or media policy is changed.

CPU AMR: `081e0e21d4151cad96271941007ae466e379a7cbaed2010e34a668edddd7394e`.
Mali AMR: `1fdffd513d06bfabc1bf678dfc9a193cd261c0d36bf63f80f6a41cf2e2c6c6be`.
Both archives are streamed and hash-checked for the exact same stripped engine:
`38d210d633dbd109b5b2d99f5eb2b4e84fbef2b9b21243477cc6375b6465350e`.
Their per-variant runtime manifests also match the respective same-engine IME
archives in `CHROMIUM_ROTATED_IME_STATUS.md`; all four use unchanged verified
runtimes, not a rebuild for each test.

`frozen-matrix-npm-20261016.log` records the full passing host suite, including
existing production-helper sanitizers. The current source overlay separately
verifies against the built tree. Packaging retains ABI/closure/manifest and
single-engine checks; startup is the native ELF chain, never run.sh.

These are current-build functional receipts, not a new comparative performance
win, zero-drop playback, acoustic/system-volume retest or proof of every physical
scanline. The earlier fbb/d14 timing comparison below remains version-specific.
This batch does not accept current MSE/seek/long-media, a second SKU or public
release. WPE and its user data remain unchanged, and full adaptation stays active.

`frozen-matrix-gpu-cleanup-20261016.json` independently checks no owned browser
children/modules, plane75 FB, IPC, forwards or test installation before normal
recovery; stock MiniApp and taint zero are verified afterward. The stage-prune
receipt checks sixteen asset/library copies against retained hash-verified AMRs
before removal (2187837736 logical bytes, zero mismatches). Canonical runtimes,
SDK, sealed archives, raw receipts and rollback packages are retained.

## Earlier Renderer-Authority Engine (2026-10-16)

The newer `fbbaf68d126cc016d8f8c9e7adb8756e4070dce2229dbdd3c1ad30b4d0f8064a`
engine (stripped `4194008377a1c07935ff3b3f7dec33c6fc718028f6c1bf7fd5240ee314c43c97`)
now passes `final-media-cpu-20261016-a` and `final-media-gpu-20261016-a`.
These are new receipts, not results inherited from d14 below. Each runs four
real menu-driven rotations, physical corner/multitouch checks, local H.264 and
receive-only local H.264/Opus/DataChannel. Both suites restore MiniApp and leave
no owned processes, modules, plane75 framebuffer, test installation or forwards.

| Latest Observation | CPU/VPU | Mali GPU/VPU |
| --- | --- | --- |
| Actual decoder output in all directions | Cached SHM | DMA-BUF, no cached request |
| Local initial/final video callbacks | 34-35 / 579-586 | 25-34 / 551-563 |
| Local sampled new dropped frames | 11-13 | 21-29 |
| RTC initial/final callbacks | 15-16 / 289-291 | 14-15 / 296-300 |
| RTC sampled new dropped frames | 0 | 0 |

All sixteen media workloads verify actual direct MPP libraries/device/frame
progress, decoded color, retained scanout and letterboxing. RTC peers connect,
H.264/Opus progress, PCM runs and eight DataChannel messages pass each way.
GPU process maps remain scoped to GPU/Weston. The clip SHA256 is the same blue
synthetic source specified below; fixtures were sealed before either trial.

CPU diagnostic AMR SHA256:
`ad9da86975d336579245982ae82144e63733680d18659ffe01a9d996b0d32d87`.
GPU diagnostic AMR SHA256:
`edd3984187d7d7ddcd96317c3338f9052f9b9b6a87719ef73dca258297693435`.
These instrumented windows are functional evidence, not zero-drop playback,
media-performance wins, acoustic volume or absence of every physical tear.
The matched local timing screen below, second SKU and textarea-capable firmware
are separate gates. WPE/user data are unchanged; no paid game was opened.

### Matched Native/Portrait Revision Screen

`final-perf-baseline-20261016-a` and `final-perf-candidate-20261016-a` compare
d14 and fbb on the same first-SKU device: three untraced 60-second mixed
WebGL/Canvas2D windows per layout and revision. Each AMR uses fresh isolated
app8450 data; successive windows within a layout retain their core process
cohort. No GC, cache-drop, swap, driver, compiler-concurrency or refresh-policy
change is introduced. Fixtures are identical and explicitly started.

The new `compare_native_performance.py` verifies archive/manifest/engine hashes,
matching MiniApp/settings, source revision/build arguments, helper sources,
compiler identities, GPU/media configuration and every non-engine payload hash.
Only the revision-specific helper staging prefix is normalized; SDK, source,
compiler flags and output-relative paths remain checked. Raw samples determine
memory and KMS metrics, rather than trusting stored summary values.

| Median Observation | d14 Native | fbb Native | d14 Portrait | fbb Portrait |
| --- | ---: | ---: | ---: | ---: |
| Page updates/s | 30.012 | 30.012 | 30.012 | 30.012 |
| Completed KMS commits/s | 29.809 | 30.004 | 29.998 | 30.002 |
| KMS interval P95, ms | 51.112 | 51.111 | 51.107 | 51.116 |
| Stable same-time PSS+SwapPss, MiB | 271.951 | 267.882 | 270.083 | 266.838 |
| Maximum active-window PSS+SwapPss, MiB | 278.291 | 273.586 | 275.545 | 272.632 |
| CPU, one-core percent | 77.256 | 77.398 | 77.114 | 76.973 |

The memory maximum is over all three active windows, not a median or startup
peak; the other rows use medians of three per-window summaries. All six windows
per revision finish; GPU readback and retained-scanout color checks match.
The <=5% comparative memory/FPS/P95 gates and >=27fps local workload floors
pass in both layouts. Stable memory is only 1.2-1.5% lower: this does not meet
or claim a 10% low-memory improvement, real-game performance, startup acceptance,
touch latency or physical tear-free scanning. KMS P95 remains above 50ms.

`final-perf-comparison-20261016.json` retains the raw-receipt-bound verdict.
Candidate AMR SHA256 is
`0b1a424f50b59f7ec3980e42e23ba8fa82b3b3e18761209ea84edd98b90453c9`;
baseline is the retained soak AMR listed below. Actual served-directory fixture
hashing now has regression coverage; traced/sparse/restarted/invalid-scope and
altered-package observations cannot be accepted as this comparison.

### Cleanup And Host Checks

Each trial releases its owned children, modules, plane75 FB, forwards, IPC and
test installation before normal device recovery. The independent final recovery
receipt confirms stock MiniApp running and kernel taint zero. No WPE data or
default package is changed. `cache-resume-npm-final-20261016.log` records full
host checks including existing native ASan/UBSan; the new comparison tests are
Python tests, not a full Chromium sanitizer build. The later staging-path
normalization regression suite separately passes six tests. `npm run check`
exits zero with the existing cnpm/Node-deprecation warnings.

Host cache cleanup removes twelve exact archive-verified duplicate staging
trees (1685264394 logical bytes, zero mismatches). The old project `.cache`
is compressed, byte-compared with the original and removed from `/home`;
its private rollback archive has SHA256
`4922ad090afaefdf959d27b42cb0ab2949d9a7d5c1d0a59c1f01f005ffc56184`.
Canonical runtimes, SDK, AMRs, source, raw receipts, rollback packages and other
projects are retained. Project disk use falls from 3.7GiB to 2.9GiB; `/home`
still has only about 4GiB free and must not be described as fully resolved.

## Earlier History-Fixed Engine

## Identity And Scope

The history-fixed engine is reused, not rebuilt for these trials:
unstripped `d14ca5f52376a8211f3148a30742657f900e45414415d510578bf525b24f2fea`,
stripped `bc69405064b9d5c13331fdc84b378a1e1d8f8dfd0ab7b2158c061a091da16098`.
CPU/GPU runtimes retain source/overlay/26-patch, ABI, dependency-closure and
archive checks. Startup is the native ELF chain, never run.sh. These are fresh
app8450 installations on the first aarch64 X7; WPE/default data are untouched.

The fixed local clip is synthetic 720p30 H.264 High/B-frame, SHA256
`a8620091ae70b20f09b5bec01fe33059814e616625ff0ef0973ff879647b2a88`.
Its codec, length and source color/header are checked independently before
installation. The RTC case uses local generated remote video/audio plus a
DataChannel, not microphone/camera/screen capture, live sites or paid games.

## Exact-Build Results

Both `current-media-cpu-20261016-a` and `current-media-gpu-20261016-a` pass native,
90, 180 and 270 via the actual rotation menu, exit 72 and MiniApp restart path.
Each direction runs local H.264 and receive-only H.264/Opus/DataChannel: sixteen
bounded workloads in total, with progressing decoder/display counters and
actual MPP library/device/frame evidence, not a standalone probe.

| Observation | CPU/VPU | Mali GPU/VPU |
| --- | --- | --- |
| Every actual MPP output | Cached SHM, cached request true | DMA-BUF, cached request false |
| Three retained interior RGB points | 33,150,242 | 33,150,243 |
| Retained object-fit letterbox | 32,33,36 | 32,33,36 |
| Local initial/final callbacks across modes | 33-35 / 578-582 | 33-34 / 557-560 |
| RTC initial/final callbacks across modes | 14-16 / 288-291 | 14-15 / 296-297 |
| RTC new dropped-frame count | 0 | 0 |
| Natural cleanup/host identity | Restored, taint zero | Restored, owned modules released |

RTC peers connect, H.264/Opus advance, AudioContext and actual PCM remain active,
and eight DataChannel messages pass each way. This is not an acoustic/system-
volume retest. CPU local headers are checked against original NV12 source;
GPU public VideoFrame is BGRX, so it uses geometry/timestamp plus separate RGB
and scanout checks, not a fabricated NV12-header equality claim.

The instrumented local-video windows do record drops: 11-13 CPU and 24-31 GPU
between their sampled endpoints. Do not report zero-drop playback, infer their
cause, or promote a comparative media-FPS win from these diagnostic windows.
Retained pixels and callback progress do not prove absence of every physical
black frame, flash or tear. Current MSE/transitions, sustained media, physical
timing and another SKU retain their separate acceptance.

CPU AMR SHA256:
`ee3c126a33486394268dc233f998c81fa315454a4a6b146caf874b03b0dbcfdf`.
GPU AMR SHA256:
`df1e1e9ad995934a079f85809398deced7365b97965f867eb4c9219b9de2d39e`.
Raw logs/receipts/captures remain private under `/srv/wpe-build/chromium-pen`.
The direct official-API MPP backend excludes the disputed plugin. No new codec,
driver, refresh limit, heap setting or runtime media protocol is introduced.

## Guarded Fifteen-Minute Soak

The rotation collector has an explicit 15-round mode, only for one layout with
60-second dense/WebGL windows, untraced full sampling and a package declaring
an 1800-second diagnostic deadline. Invalid combinations, short/default session
budgets and occupied data are rejected before installation. Ordinary one/three-
round trials are unchanged; the production browser has no new lifetime limit.

Each minute recreates only the fixture iframe, not the Browser/Renderer/GPU/
Weston/supervisor. Real process/tick/PSS samples and post-fixture core FD counts
are checked. The final summary requires fifteen full minutes, adequate active
observation coverage, matching PID/birth cohorts and complete descriptor reads.
The first two windows are excluded from the fixed plateau baseline; subsequent
growth over 8 FDs, 4 named DMA-BUF descriptors per core role or 32MiB released
PSS+SwapPss fails the screen. Active safety caps remain 640MiB group PSS+SwapPss
and 80MiB system headroom. No forced GC, drop_caches, swap or clock change occurs.

Tests exercise the actual sampler/decoder and summary at IO boundaries: missing
windows, wrong order/duration, sparse/gapped sampling, core identity changes,
missing FD reads, pressure and descriptor/memory growth fail. These are harness
tests, not standalone evidence of browser stability or full native ASan coverage.

`current-soak-gpu-20261016-a` passes the separate current-engine/native-layout
run with 900.128 active seconds over fifteen complete windows. Core PID/birth
cohorts remain unchanged across all active and released observations. All fifteen
post-window GPU/retained-scanout pixel checks match exactly. Median completed KMS
rate is 29.989fps; median KMS P95 is 51.111ms, not an absolute 50ms timing pass.

| Resource Observation | Result |
| --- | --- |
| Sampled peak owned PSS+SwapPss | 278.922MiB |
| Minimum sampled system MemAvailable | 307.172MiB |
| Released memory growth after fixed warmup | 5.406MiB maximum |
| Browser / Renderer / GPU / supervisor FD count | 136 / 90 / 104 / 7, no growth |
| Weston FD / named DMA-BUF descriptor range | 37-38 / 5-6 |
| Other core named DMA-BUF count growth | 0 |

This passes the predetermined bounded plateau screen, not absence of every
allocation leak, physical tearing, actual-game/continuous-video stability or
long CPU/portrait acceptance. Utility-service FDs and unaccounted driver/kernel
bytes are not certified by the core-descriptor table. The parent/browser remains
live while only the local workload iframe is recreated each minute.

Soak AMR SHA256:
`59ac947804311399d5452638778331fdede8f7c43462f59ae5e44ebea7fa8229`.
The ordinary one/three-window defaults, source fixture and engine binary remain
unchanged. `current-media-soak-npm-20261016.log` records full host tests, including
existing native ASan/UBSan; the new sampler/summary tests do not claim a full
Chromium sanitizer build.

`current-media-soak-recovery-20261016.json` independently verifies no owned
children, modules, plane75 FB, IPC, forwards or app8450 before normal reboot;
stock MiniApp and taint zero afterward. Recovery does not conceal failed cleanup.
The prune receipt verifies twelve duplicate asset/library trees against retained
AMRs before removing 1685260536 logical bytes, zero mismatches. Source, SDK,
canonical runtimes, AMRs, rollback material and raw receipts remain.
`npm run check` exits zero with its existing cnpm recommendation/Node deprecation,
not a warning-free environment check. WPE/user data are untouched. No second SKU,
textarea firmware, full adaptation or public-release approval is claimed.
