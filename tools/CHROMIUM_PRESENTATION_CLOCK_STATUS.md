# Cooperative Presentation Clock Correction

## Evidence And Scope

2026-10-20, after `ca8ce86`. The renderer investigation did not prove all jank
has one GPU cause. This batch corrects a concrete platform metadata defect:
the backend used the integer `mode.vrefresh` and software time after blocking
atomic return as its presentation clock. No CRTC/mode/primary/cursor or physical
refresh setting is changed. Chromium's optional external-BeginFrame experiment
stays off; the engine, JIT, memory, raster and driver policies are unchanged.

A new read-only120-vblank observation on Y07 `7G12000010905426` confirms actual
`aarch64` and a stable active CRTC68. Configured mode timing is59.819703Hz;
observed driver period is16.886ms median/16.888ms P95, about59.221511Hz.
`DRM_CAP_TIMESTAMP_MONOTONIC` is true and all120 sequence queries succeed,
mean0.003223ms/max0.006708ms. Probe source/binary hashes match the existing
verified diagnostic. It does not acquire master or commit a plane; DRM state
is identical before/after and its owned files are removed.

Read-only receipt `diagnostics/vblank-current-20261020-a/receipt.json` SHA256:
`5ebd3597a6eb007e69680c410b3bf11e41d1c0fec78133e1d42217067915b2ca`.
All private paths below are relative to `/srv/wpe-build/chromium-pen/`.

## Implementation

- `pen_mode_refresh_millihz()` calculates fractional nominal refresh from the
  actual DRM clock/totals and interlace/doublescan/vscan flags. Missing or
  implausible timing keeps the old validated vrefresh/60Hz fallback. Y07 now
  reports nominal59820mHz, not integer60000mHz. This does **not** claim the
  measured physical59.22Hz is exactly the nominal rate or lower a refresh cap.
- When DRM guarantees the monotonic domain, the backend explicitly configures
  Weston's presentation clock as `CLOCK_MONOTONIC`. Otherwise it retains the
  old software-clock selection. It never mixes kernel monotonic timestamps
  with software RAW timestamps. Chromium already converts RAW clocks; RAW
  was not silently ignored by the client.
- After successful blocking commit, the backend queries the active CRTC
  sequence/time. Samples must be nonzero, nonfuture, recent, sequence/time
  consistent and nonregressing. A timestamp older than this commit's start
  or already published time uses current same-domain software time instead.
  Startup, failure and resume must not push the published clock backwards.
- Permanent unsupported sequence queries are disabled after one error. A
  transient or malformed sample does not free a framebuffer or complete a
  GPU fence; a backwards software clock triggers controlled shutdown while
  retaining the currently owned framebuffer. Existing blocking commit,
  fence and buffer lifetime rules stay unchanged.
- Presentation flags remain0: a post-commit sequence query is not a per-FB
  DRM page-flip event, HW_COMPLETION or photodiode proof. Low-frequency counters
  identify the selected clock source, fallbacks and malformed/old samples.
  These are clock-selection counters: software selections include invalid
  repaint-loop restart markers, not only displayed-frame fallbacks. They must
  not be divided into a claimed hardware/software display-frame ratio.

## Tests And Build

Production policy tests cover rational refresh, flag scaling, invalid/overflow
timings, startup/commit timestamp floors, duplicate vblank samples, backwards
sequence, impossible future/old samples, API failure and software regression.
The actual `present()` callback is also compiled under ASan/UBSan with mocked
libdrm/Weston transport, exercising selected timestamps, permanent-error
backoff and ownership after failure. Existing capture/fence/KMS tests pass;
these are not sanitized real GPU execution.

The first platform build predates the added commit floor and is not used for
deployment. Isolated `platform-presentation-20261020-b` binds current source,
headers and the exact pinned libweston ABI. Backend SHA256:
`9e75752b0f4d0a8ffede52c7319727baa2e204c525bf8f97356300c24b1c3724`;
build receipt SHA256:
`e621806b165ed5386eb33d806bdd75c4af82f4593d0c987587d42debb3451f6f`.
No old source/header or shared build tree is overwritten.

Host full test attempt-a exits0 but its input hash changes while the commit
floor is added. It is retained as an **unaccepted mixed-source run** and is
not substituted for a frozen rerun. Full test attempt-b and same-engine Y07
comparison must pass before this candidate is considered for normal use.
Current production/reference AMRs, WPE and all user data remain preserved.

## Frozen Regression And Y07 Results

Attempt-b passes `npm test` in309.34s with the complete907-file source/test
inventory and hashes unchanged. Receipt SHA256:
`deb118097f89a03b7f7360b673873cb1aad9bb93ef79bd928b7a47d88b406ff3`
(`diagnostics/presentation-host-tests-20261020-b.json`); log SHA256:
`a9e019f08282841b1f70ca14d6f601ac6b84bb543e4cb270af65d7db9be3908c`.
Native sanitizers cover the policy/callback implementation, not a whole GPU
engine. New runtime passes84-ELF ABI/closure verification. Runtime payloads
match the same8577019d4709 engine control except `modules/pen-backend.so`;
all420 sealed AMR members are checked, allowing only that module and bound
runtime/ELF/MiniApp checksum reports to differ.

Both configurations pass four-direction geometry, physical corner/multitouch/
cancel checks, eight before/after-capture WebGL progress checks, stopped-image
cell checks and orderly Home. Three full-sampled20-second native dense windows
per configuration produce these medians (peak is the maximum sampled peak):

| Metric | Old Backend | Corrected Metadata |
| --- | ---: | ---: |
| Content updates/s |28.787|28.799|
| Content update P95 |50.60ms|50.80ms|
| KMS completed commits/s |28.923|28.986|
| KMS interval P95 |67.506ms|67.538ms|
| Active median PSS+SwapPss |312.04MiB|313.07MiB|
| Maximum sampled PSS+SwapPss |333.54MiB|333.89MiB|

All existing relative5% regression gates pass. Changes are within about0.4%,
not a meaningful throughput/latency gain. **Absolute pacing still fails**:
the50ms content/KMS P95 requirements are not met. This is a verified metadata
correctness repair, not a completed stutter fix or reason to enable the failed
external-source experiment. Native kernel-clock selections reach2246 over the
session, with no malformed sample or query errors. Nominal metadata is59820mHz
and the protocol clock domain is1 (`CLOCK_MONOTONIC`).

GPU A/B receipt/analysis under the private diagnostics root:

| Artifact | SHA256 |
| --- | --- |
|`y07-presentation-control-20261020-a/receipt.json`|`90a7825af4efe715738497a1fa62295cb0079366df191db86c575ce620928ece`|
|`y07-presentation-kernel-20261020-a/receipt.json`|`9207c29c26d35cf99942098f57888b270b12588df74eed7406b749cb63ed3187`|
|`presentation-comparison-20261020-a.json`|`df7cd5bd067d367e4295167268c8e5b9c8f9c1776dcb1c7fdc5e85f2f536af05`|

The corrected GPU archive is
`packages/miniapp-o9ymlm0y/8001779591038450.1_0_0.amr`, SHA256
`30c3dae299c6d929a2f94b418a06e2c74381d108de7d9ba7625bc5f854bb7a54`.
Its runtime is `runtimes/pen-m150-8577019d4709-e9d54daf`, manifest SHA256
`3a039a84f983527a86d6ee8e439f308cadf5f0316ca52330ff1a856ebed3fd40`.

## Software Fallback Scope

An explicit GPU-off package of the same GPU-capable runtime completes four
directions, corner/multitouch/cancel, stopped-image checks and three20-second
native windows. All five observed compositor contexts use CPU, and native
SystemInfo reports `disabled_software`. The separate early live mapping sample
checks seven owned roles including Browser/Renderer/Zygotes/GPU/Weston: no Mali
or MPP library is loaded. A software GPU utility process is not itself Mali
acceleration. This is not a Mali-free public CPU package, hardware GPU failure
injection or a relative CPU performance comparison. The extra mapping read adds
diagnostic overhead; CPU rates27.74–27.94/s and sampled peaks290.69–305.45MiB
are bounded observations, not promotion evidence.

CPU actor `diagnostics/y07-presentation-cpu-20261020-a/receipt.json` SHA256:
`da69a425c09296dee7c570fe651514294599576e6a63824a13626831e15ede8e`.
Scope evidence `y07-presentation-cpu-scope-20261020-a.json` SHA256:
`57419460efe14e6b24edf88dec2dbb925ed310e2df2b6d98d7cc0910be6fe542`;
observer receipt SHA256:
`48a763727a8938415ff2459d7aba4fe151f6ad5ad716048bd60012f420b2c980`.

## Artifact Promotion And Cleanup

The prior global platform stage is preserved in
`rollback/platform-a33b4e-pre-presentation-20261020`. A real default-stage rebuild
then produces exactly the tested9e75752b0f4d backend bytes. Its actual global
build receipt SHA256 is
`564d2d412eff88722c024ab03568221fc2d3d85bd336d4740b1281ddb9535c0e`.
This updates local build staging, not the installed WPE or a public acceptance
flag. The isolated build and rollback sources/AMRs remain available.

Final independent audit verifies the three actor receipts and actual owned
remote paths from their logs;907 source hashes remain unchanged. MiniApp273/
birth89 is live and sole DRM master, primary54 live and75/89/103 disabled.
Owned processes, app/data, transfers and forwarding are absent; stock Mali
is preserved, no owned module, taint0 and no framework crash counter. Capture
nodes are closed, MIC OFF, MPP sessions empty, playback volume134/134 and
retained kernel error-pattern matches0. Audit receipt SHA256:
`281c43fca5fb7f6703b59a76e43c8cae2f9023f6d6b628b0ed462029ef7fe1d0`
(`diagnostics/presentation-final-audit-20261020-a.json`).

Verified pruning removes1648 redundant expanded files/1,148,225,544 logical
bytes, preserving GPU/CPU AMRs, canonical runtimes, rollback, SDK and source.
GPU cleanup receipt SHA256:
`908bdb02ead7b2005e40655379d5f1cda0cebd35fc5fd7d517a952f4b65ce646`;
CPU cleanup-b SHA256:
`034b4ee95050032241024edb144c6378fe7f0cccdf88e1fa7b2392006e190a27`.
The first CPU pruning attempt is lock-refused while the platform build is live;
it changes nothing and is retained as incomplete. Cleanup-b runs only after
that owned build completes. No lock, disk reserve or data-integrity guard is
bypassed.

Next work remains the measured main-thread Paint cost and its deadline
interaction, not further claiming this sub-percent metadata result as a pacing
solution. CPU failure recovery, mixed/real workloads, sustained operation,
second-SKU, physical presentation and complete adaptation/public gates remain
open. No phone, ARMv7, paid cloud game, kernel module or governor is touched.
