# Native Mali Residency Attribution

## Fixed Inputs And Crossover

This follows the retained +8.630% observation in
`CHROMIUM_FROZEN_PERFORMANCE_STATUS.md`. It does not erase that failed sample or
claim a runtime memory optimization. The exact same frozen fbbaf68d baseline
and 7a24f793 current engines, c133 JSAPI, frontend, Mali driver, backend,
baseline memory policy and dense local fixture are reused. No binary is rebuilt,
no rendering flag changes, and MiniApp remains running through every case.

The first SKU completes two complementary orders: baseline/current/current/
baseline and current/baseline/baseline/current. Every case has three warm
twenty-second native-layout dense-scroll windows plus the ordinary four-direction
geometry, trusted-input, WebGL, scoped-loader and orderly-cleanup checks.
All eight cases and twenty-four timed windows are retained. No failed/low-PSS
case is replaced with a selected favorable pair.

Private `current7a-residency-{abba,baab,analysis,baab-analysis,combined}-20261016`
reports bind the order, source sampler hash, original AMR hashes, fixtures,
complete receipts and recomputation. Core process identities, sample coverage,
PSS-class accounting, image pixels and pressure limits are checked. The two
orders start on different clean boots, without a reboot between their cases;
boot age, thermal state and other system activity are not matched. This is a
controlled-input crossover observation, not a randomized confidence interval.

## Actual Attribution

`native_memory_residency.py` summarizes real optional rollup fields by group and
role. Group totals are calculated at each sample before taking medians. Missing
kernel counters mean unavailable, never zero. Private/anonymous counters overlap
PSS/RSS and are not added to the group PSS. Role presence is explicit, and
independent role/class medians must not be added as if they were one snapshot.

| Order / Case | Engine | Stable PSS MiB |
| --- | --- | ---: |
| ABBA / 0 | baseline | 250.366 |
| ABBA / 1 | current | 307.695 |
| ABBA / 2 | current | 307.293 |
| ABBA / 3 | baseline | 307.714 |
| BAAB / 0 | current | 306.765 |
| BAAB / 1 | baseline | 307.098 |
| BAAB / 2 | baseline | 308.818 |
| BAAB / 3 | current | 307.851 |

The first baseline case has a large file-page residency decline. In its first
window, simultaneous first/last group PSS changes 291.74 -> 224.59MiB and file
PSS 162.60 -> 93.01MiB, while anonymous PSS changes 112.80 -> 116.30MiB. Its
three file-PSS window medians are 143.82/108.29/86.29MiB. Later baseline and
current cases both retain approximately 165-167MiB file PSS. Therefore this
decline cannot simply be credited to JS/native heap or UI-cache cleanup.

Using the median of all four case medians per engine:

| Metric | Baseline | Current | Interpretation |
| --- | ---: | ---: | --- |
| Stable PSS MiB | 307.406 | 307.494 | +0.029% |
| Peak same-sample PSS+SwapPss MiB | 327.044 | 327.330 | +0.087% |
| Anonymous PSS MiB | 127.423 | 127.741 | No tens-of-MiB anonymous increase |
| File PSS MiB | 166.343 | 166.181 | Residency, not allocator ownership |
| Shared-memory PSS MiB | 14.956 | 14.830 | Separate, not added twice |
| Private dirty MiB | 132.987 | 133.174 | Overlaps the other accounting |
| Page updates/s | 29.712 | 29.679 | -0.111% |
| KMS interval P95 ms | 68.040 | 67.997 | Absolute pacing tail remains |

These aggregate relative gates pass, but the original failing comparison and
the 250.366-308.818MiB baseline range remain visible. The eight-case experiment
does not support a reproducible +8.630% version-dependent allocation increase.
It does **not** prove the kernel cause of the file-page decline, identify a
native allocation stack, certify future pressure behavior, or repair frame
pacing. The overlapping counters cannot prove every file page is reclaimable.
No manual GC, trim, cache dropping, sysctl/clock change or runtime CPU switch
is used to make a result pass.
The original +8.630% trial did not capture the optional classes. New residency
evidence must not be presented as a retroactive proof of that trial's exact
kernel/allocator cause.

## Tests, Cleanup And Next Work

The real summarizer has tests for class accounting, unknown fields, bad values,
clocks/roles, overlapping counters, temporal observations and same-sample versus
independent medians. It is included in `npm test`; full host tests, including
the existing native ASan/UBSan tests, pass. This is not an engine-wide sanitizer
run or new browser/driver build.

Both `current7a-residency-cleanup-20261016.json` and
`current7a-residency-final-cleanup-20261016.json` prove owned processes, modules,
plane75 framebuffer, forwarding, IPC and test app absent before normal recovery,
then stock MiniApp and taint zero afterward. No WPE/user data, live site or cloud
game is touched. Existing sealed packages are reused, with no new runtime staging
copies to prune.

Do not add an unproven cache/heap patch for the earlier total-PSS difference.
Next priority is actual heavy-scroll input/production/presentation correlation
and the approximately 68ms native-Mali tail, respecting the already rejected
asynchronous-KMS/idle-finish/worker-count experiments. This first-SKU native
workload does not replace portrait, sustained-game, second-SKU or full adaptation
acceptance. The known programmatic-Home/firmware-editor problem remains separate.
