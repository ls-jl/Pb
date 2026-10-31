# Frozen Chromium Performance And Residency Gate

The complementary attribution follow-up is recorded in
`CHROMIUM_MEMORY_RESIDENCY_STATUS.md`. It retains this original failed comparison
but does not reproduce a version-dependent allocation increase in eight
interleaved cases. The new classified samples show large file-residency
variation; the earlier trial did not capture those classes, so its precise
cause remains unproven. This is not an 8.630% memory optimization or pacing repair.

## Matched Inputs

2026-10-16, first aarch64 X7, native app8450, cooperative output, MiniApp
continuously running. WPE/user data are untouched. No live site, cloud game,
driver, media protocol, memory policy, rendering flag or refresh change is made.

The preceding engine is `fbbaf68d126c`; current is `7a24f793936d`. This is a
browser-revision regression comparison, not Chromium versus WPE or a claimed
low-memory optimization. Both use the current Home-fenced frontend and JSAPI
`c1332f8954eb898c0a0b39bfd730b0cd21e61d88e2626a1a2000f2441ab3bae2`.
Runtime inventories differ only at `pen_browser`. Actual archive comparisons
verify 397 CPU / 415 Mali entries byte-identical; only the engine, its runtime
manifest and ELF verification report differ. AMR manifest settings match;
their three corresponding content certificates necessarily change.

Private `current7a-performance-{packages,archive-pairs,matrix-final,comparison}-20261016`
reports bind the sealed AMRs, actual collectors, fixtures and raw observations.
The comparison recomputes memory and KMS summaries from raw samples; verifies
core process identities, geometry, complete windows and stopped image pixels;
and does not accept edges-only, traced or protective-stop samples.

Each configuration has three warm twenty-second dense-scroll windows per
native/portrait layout: 480 cards, 96 distinct images, 480 decoded images,
2400 nodes, the same three-second warmup and full resource sampler. These are
24 valid windows, not three cold launches, an actual game or a thermal-controlled
study. KMS completion and stopped scanout pixels are not physical input/scanout
measurements or proof of every intermediate frame.

## Results And Failed Gate

Medians across three windows; peak is the largest sampled PSS, not a continuous
allocation peak. The first two rows use CPU composition; the latter use actual
Mali composition/rasterization with GPU/Weston-only driver mappings.

| Current Mode | Layout | Page Updates/s | KMS Interval P95 ms | Stable PSS MiB | Peak PSS MiB |
| --- | --- | ---: | ---: | ---: | ---: |
| CPU | native | 29.725 | 51.182 | 253.951 | 288.345 |
| CPU | portrait | 29.728 | 51.135 | 253.445 | 300.166 |
| Mali | native | 29.781 | 68.072 | 306.679 | 326.592 |
| Mali | portrait | 29.779 | 51.115 | 316.640 | 349.026 |

CPU native/portrait and Mali portrait pass the observed relative five-percent
gates. **Mali native does not pass**: stable PSS is +8.630% against the preceding
engine, although peak PSS is only +0.486% and update rate +0.174%. Portrait Mali
stable/peak PSS changes are +1.553%/+1.784%. SwapPss is zero; the same-time
PSS+SwapPss gate is therefore identical, not a swap-induced apparent saving.
Minimum current MemAvailable is 245.176MiB. All stopped image-cell errors are
zero; the absolute under-50ms KMS P95 gate remains unmet in every group.

Do not call the stable-memory failure a proven leak or hide it behind the
similar peaks. Both Mali engines begin near 306MiB; baseline warm rounds fall
to 282.31/277.74MiB while current stays 309.15/305.88MiB. Baseline RSS and PSS
decrease across browser, renderer, GPU and utilities, not only one view/cache.
Existing observations cannot distinguish allocation, clean-file residency or
pressure-driven reclamation. No forced GC, trim, smaller heap or new cache
budget is introduced to make this comparison pass.

The host sampler now optionally records `Pss_Anon/Pss_File/Pss_Shmem`,
`Private_Clean/Private_Dirty` and `Anonymous` in its existing rollup read. These
overlap with totals and are never added to PSS/RSS. Unsupported fields remain
missing, not zero. Production-parser tests cover preservation, absent counters,
bad values and unchanged group totals. These additions are for the **next**
attribution experiment, not invented explanations for these earlier samples.
Readonly post-cleanup inspection confirms this firmware exposes all six optional
counter fields. That kernel-capability check is not a browser allocation sample.

## Excluded Failure And Evidence Repair

The initial GPU baseline finishes its six timed windows but subsequently fails
180-degree scope inspection on an unreadable Renderer maps sample. Its failed
receipt remains excluded. No process-state observation was saved for that
particular read, so it is not established as either an exit race or a browser
crash. Failure cleanup is verified before a normal recovery reboot.

The rotation collector now writes exclusive per-direction scope observations,
including PID birth/state and failed read phases. Sampler admission is unchanged:
unreadable maps never become an empty library set. Only the rejected baseline
is rerun in `current7a-performance-gpu-private-baseline-20261016-b`; all six new
windows and all four scope checks pass. No timed windows are spliced from the
failed run. The complete first attempt and normal reset stay in the evidence.

## Follow-Up And Cleanup

Next, attribute the native-Mali residency difference with matched reverse-order
samples and the optional kernel counters before changing an owner/cache. Keep
the failed memory gate and absolute pacing tails open. Rejected asynchronous
KMS, idle-finish and worker-count experiments must not be retried without new
evidence; do not lower refresh or switch GPU to CPU at runtime to hide failures.

`current7a-performance-recovery-20261016.json` verifies children, owned modules,
plane75 framebuffer, forwarding, session IPC and the test app are gone before
normal recovery; stock MiniApp and taint zero are verified afterward. The
subsequent current-engine touch experiment and final cleanup are recorded in
`CHROMIUM_NATIVE_TOUCH_TIMING_STATUS.md`. No second-SKU, sustained-game,
cold-start or full-browser performance acceptance is claimed.

Full `npm test` passes after the optional-counter and preflight changes,
including the existing production native ASan/UBSan tests. Runtime assembly
checks every archived ELF/ABI/dependency inventory; source-overlay and JSAPI
provenance checks also pass. No new engine rebuild or engine-wide sanitizer
coverage is claimed. `npm run check` exits zero with the existing optional
global-cnpm recommendation; no package manager is installed for that warning.
