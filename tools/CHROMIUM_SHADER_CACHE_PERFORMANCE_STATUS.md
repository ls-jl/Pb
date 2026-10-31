# Shader Cache Integration Performance Screen

2026-10-21, source `e0f9160`. The
[functional cache repair](CHROMIUM_SHADER_CACHE_STATUS.md) is independently
verified; this batch tests performance, not a new rendering policy.
**The complete performance gate fails.** No long-frame, physical-tearing or
input-latency repair is established.

## Frozen Method

Only Y07 `7G12000010905426`, same boot/MiniApp273/birth89, is operated. Fresh8450
installs run baseline first, candidate second. Each executes three20s dense
programmatic-scroll windows in native568x1130 and rotated1210x524 content,
plus functional checks for the other two directions. The480-card fixture has
96 unique images and480 decoded instances. No trace, stack sampler, WPE import,
capture stream, real video site or paid game is used.

Ordinary7ms repaint, byte-identical Weston/backend, MPP, worker, supervisor,
JSAPI, fonts and original licenses remain. Only engine and generated notice/
input metadata differ. Older host-only repaint-admission receipts differ;
whole manifest hashes are pinned before testing, actual payloads, engine
revision/patches, normalized helper flags and MiniApp inputs are checked.
No11ms experiment, driver, memory, JIT, isolation or refresh change is included.

| Item | Baseline | Candidate |
| --- | --- | --- |
|Engine|`6a26b0902a96...`|`a50f90d9b4c1...`|
|Canonical runtime suffix|`f00d8652`|`b224d859`|
|Owned sealed package|`miniapp-txawxs36`|`miniapp-xe5cieca`|
|AMR SHA256|`f6bf37f8b5ad700f3b6c18b0d0822c8f44e401d9995e4982c81419debfe691d9`|`346ca74e513a4cdb1d55244b81ccecdeb416332554a667b886d579bb5e651117`|

Private `shader-cache-performance-20261021-a.py plan` seals order, packages,
six probe sources, three fixture hashes and thresholds **before** the first
run. Its comparison recomputes metrics from raw process/commit/image evidence.
Tracked test sources match `e0f9160`; a3,788,800-byte Git archive preserves them
as evidence, not a second editable production source. The reporter expects
those exact source hashes and deliberately refuses later changed probes.

These are fixed-order, same-process warm repetitions, not three cold installs,
randomized/thermal-matched runs or same-geometry disk-warm restarts. Candidate
starts after clean exit, suspended GPU and10s pause. Initial observed SoC
temperatures are41.25/38C, after baseline42.5/39C; this is not continuous
thermal/governor equivalence.

## Results

Medians of three windows, except maximum observed PSS+SwapPss:

| Metric | Native old / new | Rotated old / new |
| --- | --- | --- |
|Page updates/s|28.631 /28.639|29.230 /29.430|
|KMS completed frames/s|28.434 /28.345|29.157 /29.169|
|KMS interval P95, ms|67.547 /67.564|67.509 /67.529|
|Stable PSS+SwapPss, MiB|311.210 /314.328|306.770 /304.013|
|Observed peak PSS+SwapPss, MiB|331.093 /337.865|325.182 /322.232|

Layout-median5% relative checks and27fps floors pass. **All six candidate
windows fail KMS P95<=50ms.** Rotated round2 also fails the individual relative
webpage-P95 gate:34.4->50.3ms. Other individual relative gates pass. Do not mask
the failed round with a median, or call it proof of cache-caused regression.
Overall `passed=false` is retained. Both engines retain the67.5ms native tail.

All twelve windows complete, each with12 active resource samples. The loop
sleeps1s after proc/native observers; it is not fixed1Hz or zero-observer
measurement. Baseline/candidate have75/66 visible stopped-image oracle points,
all error0; points vary with actual final scroll position, not a hardcoded
count. Scoped Mali, WebGL and all eight functional directions pass. This is
not every-frame/optical proof. Observed active/edge PSS stays below640MiB and
system headroom above80MiB; identities remain stable. Sampling does not cover
continuous peak or all kernel/GPU allocations. Failed/protected samples are
not relabeled as completed workloads.

## Next Investigation

Keep the genuine cache integration fix, but do not promote a smoothness claim.
The earlier79.518ms EndRaster flush still needs internal attribution. Upstream
GL Skia already emits `disabled-by-default-skia.shaders` scopes (the macro
argument is `skia.shaders`): `cache_hit`, `cache_miss`,
`shader_compile`, `driver_compile_shader` and `driver_link_program`.
These differ from a disk LoadResult hit, which alone does not establish
successful program-binary reuse. Next add only an explicitly enabled bounded
shader/task trace, retaining source/event identity and diagnostic overhead.
Separate compilation/linking from remaining flush time before changing tile,
worker or driver policy. Pinned Linux Blink already defaults to256px tiles;
do not assume an unobserved512px default. Do not bypass fences or increase
queue depth to hide the remaining tail.

Follow-up: [actual shader/link attribution](CHROMIUM_GPU_SHADER_LINK_STATUS.md)
localizes one96.3ms flush mainly to89.4ms program construction/71.2ms driver
link/status. Its402-flush P95 is5.3ms; the one cold hitch does not explain or
override this screen's persistent frame-tail failure.

## Cleanup And Evidence

Root `/srv/wpe-build/chromium-pen/diagnostics/` retains both successful actors,
the failed performance gate, reporter and raw observations. Independent audit
finds MiniApp273/birth89/master unchanged; no owned process, forwarding or
test8450/data; plane75 FB0/no CRTC; GPU suspended/utilisation0; MIC OFF/PCM
closed; taint0 and no browser-loaded module. Orange remains offline. WPE/user
data, clocks and module policy are unchanged.

Two AMR-byte-verified expanded stages remove1,203,926,348 logical bytes. Sealed
AMRs, canonical runtimes, source, SDK, rollback and evidence remain. No Ninja/
engine rebuild or production/actor change occurs: prior frozen full tests,
ABI/notices/closure cover these unchanged inputs. No fresh full-suite run is
invented for this documentation-only batch.

| Evidence | SHA256 |
| --- | --- |
|`shader-cache-performance-plan-20261021-a.json`|`328ea38bbefe2c7519f91370785fa577aa3bee1c0c3a9f32526e07e1e63d38be`|
|`shader-cache-performance-comparison-20261021-a.json`|`ea808f70e0c8aa6a9759b344be91631b9898a321bf74e4010e0bb69429624e99`|
|`shader-cache-performance-y07-baseline-20261021-a/receipt.json`|`b03645e6a2063206697517e39b436aeda16f6393e836fbfe2c54de725fbdb2c6`|
|`shader-cache-performance-y07-candidate-20261021-a/receipt.json`|`1713ed77313f9659e51e3f71d11b8634de3ae143cc5faf1da37b9c0d8d933357`|
|`shader-cache-performance-final-audit-20261021-a.json`|`8f25e5a85d238a8aca645d1b8f21e70d3ee213b39a325fc5f8906c50843d541f`|
|`shader-cache-performance-staging-cleanup-20261021-a.json`|`2ca8ad80d93cb405d028749898a0cf692781e4a49d5378d04ed4682f75b9a458`|
|`shader-cache-performance-source-e0f9160.tar`|`b56dda0548cb508bfa1c9b3633d470ee333877fddee421e4efeaabef491526f8`|

Absolute latency/pacing, real-game, second-SKU, default-direct, physical scanout,
kernel/source/security and complete-browser acceptance remain open. No default
engine replacement or public-release acceptance follows from these results.
