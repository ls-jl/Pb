# Pending Layer Match Index

## Candidate Scope, 2026-10-24

The current heavy-page trace attributes material CPU to both PaintTree and
paint-artifact submission. It does not identify one dominant matching method.
Source inspection finds a separate deterministic worst case in
`PaintArtifactCompositor::OldPendingLayerMatcher`: successive new IDs that have
no old match each ring-scan the complete old list. This candidate removes that
repeated work; it is not yet a demonstrated fix for all heavy-page stalls.

Patch0530 retains the original sequential fast path. Only after cumulative
mismatches inspect one old-list length does it build a per-update index of
cacheable old chunk IDs. Each bucket retains original ascending indices; binary
search plus wrap preserves the previous circular first-match order, including
duplicate IDs and own-layer type checks. The existing `Matches` predicates are
unchanged. The index is destroyed with the matcher; it is not a cross-frame
cache and holds no new GPU/framebuffer ownership.

No cull/damage coverage, tile rendering, fence/release behavior, display clock,
memory policy, JIT, WebAssembly, driver or media implementation changes. Runtime
and device-performance promotion remain conditional on the separate A/B below.

## Actual Source And Build

The source fixture compiles the real pinned matcher and actual
`PendingLayer::Matches`, `RequiresOwnLayer` and PaintChunk matching predicates,
not a replacement algorithm. Container/span/layer-resource and outer-compositor
boundaries are mocked. It compares131072 randomized queries,2048 duplicate-ID/
cyclic queries, empty/noncacheable/new-client cases and sequential matching.
Deliberate hash collisions still require full client/type/fragment equality.

With2048 old layers and8192 missing IDs, the actual original performs16777216
old-layer reads and exits6 at the deterministic work bound. The candidate reads
12287, preserving every result. Three sequential passes allocate no index and
retain the original read count. Both source variants run under ASan/UBSan;
this is not a whole-Blink sanitizer or a device timing measurement.

The first ARM64 compile rejects raw iterator increment under Chromium's unsafe-
buffer check. The corrected candidate uses `base::span` checked iterators; no
warning, safety plugin or hardening option is disabled. Failed build logs/patch
remain retained. The55-patch replay and one-object/archive/relink complete,
with production dependency and ARM64 ABI checks passing.

- Raw candidate: `68486e982ff469ece07784033c6ac26597fa5bf571ceaf2d9a8571ba3a6e563f`.
- BuildID: `dd3b3096741fceba`.
- Completed engine receipt: `0822acb64d0a38b1bdf5210a29d226fab1d710e4e9cb0bfe5a077c6a579c6bde`.
- Actual-class source receipt: `pending-layer-source-20261024-bt2.json` under the private diagnostics directory.

## Matched Packages

Source/build-bound notice discovery retains274 components/282 original files.
The candidate runtime `pen-m150-68486e982ff4-700c654ff72d8b7c` has696 payloads;
only the engine and its notice manifest differ from the54-patch baseline. The
other694 payloads, platform, embedder, JSAPI, scoped Mali, official MPP, settings,
frontend and launch options match. The package binding replay hashes actual
payloads and admits exactly patch0530; it does not ignore arbitrary metadata.

| Artifact | SHA256 |
| --- | --- |
| Baseline54 GPU AMR | `17975a1ef480b9f9e0d99619e91691bb38c1acca862cc4daf6513ea82bda9dd1` |
| Candidate55 GPU AMR | `f197cc26121d4a4ec169d149163410d5366699b9a788ea2c5eba46d15dcef002` |
| Pre-device package bindings | `21702b1ad16e308dadbc00eb262200c0cb23b16834219b5415424b884b8507c3` |

Artifacts are under
`/home/ls-jl/dictpen/chromium-artifact-archives/pending-layer-{baseline,candidate}-20261024-bt/`;
private logs/controllers are under `/srv/wpe-build/chromium-pen/`.
The previous raw engine and unused diagnostic Content Shell output are retained
as hash-verified compressed copies, with build records, before retiring their
generated root-disk copies. An initial atime-sensitive equality assertion is
rejected and replaced by content/identity validation; no source/SDK/rollback is
deleted. Root free space remains above20GiB.

## Frozen Host And Y07 GPU Regression

Full `npm test` and `npm run check` pass with1238 code/config/test inputs
unchanged. The check retains its existing optional cnpm advisory. The earlier
host run overlaps the iterator-safety correction and is not the final frozen
acceptance. Final logs are `pending-layer-host-tests-20261024-bt2.log`, SHA256
`45c4c70c2ec7c9114714e5ac23ebca1ebc6489513afb2c43982b90e521f14c39`,
and `pending-layer-check-20261024-bt2.log`, SHA256
`60f67330f817a0032b8a0f880c239fcaa22bc777143c82f369ae351da003b459`.

Both sealed packages complete fresh Y07 GPU four-direction geometry, trusted
corner/multitouch, scoped Mali/WebGL and stopped-image checks. Each has three
untraced20s dense programmatic-scroll rounds in native and rotate90 layouts,
using480 cards/96 image patterns. The same production metric/pixel/resource
readers and five-percent gates are used without threshold changes.

| Warm-Window Median | Baseline54 | Candidate55 |
| --- | ---: | ---: |
| Native page updates/s | 27.832 | 28.129 |
| Native page interval P95 | 51.0ms | 51.0ms |
| Native KMS commits/s | 28.060 | 28.321 |
| Native KMS interval P95 | 67.561ms | 67.563ms |
| Native stable PSS+SwapPss | 313.022MiB | 311.970MiB |
| Rotated landscape page updates/s | 28.731 | 28.780 |
| Rotated landscape page interval P95 | 50.8ms | 50.8ms |
| Rotated landscape KMS commits/s | 29.000 | 28.858 |
| Rotated landscape KMS interval P95 | 67.542ms | 67.524ms |
| Rotated landscape stable PSS+SwapPss | 304.400MiB | 303.479MiB |

The bounded relative regression gates pass, but page throughput changes only
about1.07%/0.17%, while long intervals remain essentially unchanged. This does
**not** demonstrate a perceptible heavy-page speedup or fix the earlier physical
scroll/white-block problem. Ordered A/B and three warm rounds are a regression
screen, not randomized repeatability, cold startup, sustained games or exact
memory attribution. The deterministic missing-ID work bound is the confirmed
optimization; the remaining PaintTree/artifact/presentation bottlenecks stay open.

The retained comparison rehashes all payloads and exactly the single patch;
it executes the unchanged dense metric readers from the saved raw observations.
`performance-comparison.json` SHA256 is
`e44f49ed378bb42307a7e8f6e9da720ed0a6c397e75b773aa2377ad21497711b`.
Baseline/candidate device receipts are respectively
`46791d1a346a92720b4c21f385b68a5fb5d18f39c4c008905622c06dd2073452`
and `1a24b94eee6b657cc53a508322a6e8eb6c01d086e6c535b040e6b8a02fe0e0d8`.
Both restore, uninstall8450 and release owned browser/Weston/fixture/forwarding;
the separate between-case audit finds Y07 GPU suspended and capture idle.

## CPU And Short Media Followups

The same55-patch engine passes fresh Orange CPU four-direction native controls,
44/80px toolbar geometry, themes/languages, portrait eight-Tab operations,
outside-dismiss and interrupted paging. GPU preference/startup override are
explicitly OFF; this GPU-capable development package is not a blob-free CPU
release or Orange GPU acceptance. No KO is loaded and the kernel is unchanged.

A separate native-only Y07 GPU case plays the controlled1280x720 H264 file and
receives320x180 synthetic H264/Opus/DataChannel for about20s each. Actual MPP
library/device and decoded-frame reports progress, GPU output stays DMA-BUF and
retained scanout colors/letterboxing pass. This is not four-direction media,
raw NV12 bit-exact validation, acoustic quality, sustained transport or hardware
encoding acceptance. Last page observations retain12/3 cumulative dropped
frames for local/RTC; they are not relabeled zero-drop or zero-flicker results.

The synthetic sender logs an NV12 GBM allocation warning and software fallback.
The later [allocation/canvas investigation](CHROMIUM_NV12_ALLOCATION_STATUS.md)
corrects the initial interpretation:320x180 returns through the upstream low-
resolution quality policy before VEA creation, not a demonstrated MPP init
failure. A640x480 control actually emits one hardware frame, then fails a rate
update and falls back. No causal attribution to layer matching is established.
This receiver check must not promote sustained GPU canvas encoding or replace
separately scoped real-source evidence; do not disable Mali or hide the warning.

| Followup Artifact | SHA256 |
| --- | --- |
| Orange CPU receipt | `a3d539d8ab0baedb287ccc1f2ab04af0e32492b34c733a04d1a63e17a7fa8ea5` |
| Y07 native-only media receipt | `8f91265ca329232fe672f10ac7631d25d12add2bdb8dec2b96afdc95a353126a` |
| Retained CPU/media replay | `bedc1c8f5904bbfa5ddf6fa3dedc09d9283b499baf58ca31b6c730509e5b5bf7` |
| Independent final two-device check | `be52d1c6b0c97ef8e6e723bdc66fc764bbea3749d1c756d8c35452fc6c3bf33e` |

The replay rehashes packages/fixtures/readers and executes existing native MPP,
output-mode, scope, panel-seam and scanout validators. It requires the saved
local log as an exact RTC-log prefix before checking the RTC-only suffix;
local low-delay0 initialization is not mixed into the RTC low-delay1 check.
No thresholds or failed samples are discarded to make the comparison pass.

Final read-only checks preserve both original boots, MiniApp PID/birth,
taint0, crash counters and module sets. Browser/Weston/fixture/probes/app8450/
owned forwarding are absent, Y07 GPU suspends and both capture routes are idle.
WPE8449, user data and unrelated PenChat are not killed or removed. Four sets of
archive-identical expanded package/native files are pruned, totaling2410293048
logical bytes. Two concurrent cleanup attempts are refused by their shared lock;
their failed receipts remain, followed by separate serialized successful runs.
Sealed AMRs, canonical runtimes, source/SDK, original notices and rollback remain;
root free space stays above20GiB.

The source work-bound repair is retained with bounded CPU/GPU regression
evidence, not promoted as a whole-browser speedup or full performance solution.
Full adaptation, natural IME, physical scanout/input-latency, wider performance,
GPU encoding and public-delivery gates remain open. No user page, camera,
microphone, cloud game or paid time is used by this batch.
