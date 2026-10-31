# Source-Bound PaintLayer Diagnosis

## Intermediate Evidence, 2026-10-21

The following build/trials are preserved **intermediate shared-category**
evidence, not final-source acceptance. Review found that sharing `pen.paint_cache`
would make old ten-second cache diagnostics overflow too. Final patch0440 moves
the five scopes to the already registered `disabled-by-default-blink.debug`,
enabled only by the explicit short-window actor. Ordinary tracing and the old
cache category remain unchanged. Its rebuilt identities/results must be recorded
separately; do not relabel the172bd engine or its receipts as that final build.

After `c28931a`, continue the unresolved GPU pacing investigation rather than
repeat rejected repaint-window, external-clock or early-release experiments.
Patch0440 adds five **disabled-by-default** scopes to the existing explicit
`pen.paint_cache` category: whole layer, cull block, subsequence reuse/creation,
children traversal and PaintWithPhase. Only the last records a numeric phase;
there is no text, URL, DOM/object identifier or default-on per-layer log.
Refresh, paint/cull coverage, cache decisions, GPU/CPU selection, fences and
buffer lifetimes are unchanged. Device kernels/boot/recovery/DTB are not modified.

## Actual-Source Test And Build

The source test replays the patch from pinned `d3091a...314b04d`. Removing
exactly those five statements must reproduce the complete original painter
file byte-for-byte. It compiles the real PaintWithPhase and ForegroundPhases
methods plus the unmodified real PaintPhase enum under ASan/UBSan. Layout,
fragment recording and Perfetto transport are mocked boundaries, not a fully
sanitized Blink.128 combinations preserve phase/fragment order with tracing
off/on, and exception unwinding closes the scope/fragment guards. The original
fails the new scope expectation; the patched source passes. Initial fixture
compilation failures due to its missing const qualifier are host-test errors,
not an engine or device failure.

The single owned service `dictpen-chromium-paint-layers-20261021.service`
finishes with exit0: six compile jobs, one linker and unchanged20GiB reserve.
Ninja rebuilds one painter object, Blink archive and Pen Browser. All46 patches
replay; no second engine build is launched. Production GN dependency and fresh
274-component/282-notice audit pass. Original notices stay unchanged.

| Identity | SHA256 |
| --- | --- |
| Unstripped engine | `172bd17aea1e43d3752dc2ee5ea59e57dd5563535179ccaed9b27ee426d078c4` |
| Completed engine-build receipt | `862d83a97f5ad67bb63d136112b7c2bab9cc002b2951e0fe80a550fd1ddf8d39` |
| Actual-source test-b | `78eba7e25eefbb2b9e94bd8c8428f4ee9e0161bde45c9d2c587e993de637a64e` |
| Patch0440 | `b6572f21b9598c227be2b544edcf7f77be77022d66c5105264c7d8c47b37467e` |
| New runtime manifest | `dceb7d47737c8d9a85b5932dffc5e4ffaaf1560c55237038b4c762eb287e5417` |
| Diagnostic AMR | `372b7df2ee5e3f30c8c53bc2558fc741cbd8e952e553ba419043049d587b966a` |

Runtime `runtimes/pen-m150-172bd17aea1e-8f40fdaa` retains the previous
shell-lifecycle backend, JSAPI269ee3, licensed scoped Mali and official direct
MPP/encoder. AMR `packages/miniapp-myef7tho/8001779591038450.1_0_0.amr` is fresh
8450, explicit capture/CDP/touch and600s development lease, not ordinary/public
delivery. It does not import WPE data. Assembly verifies ABI/closure and notices;
old normal AMRs/canonical runtimes remain available.

## Full Trace Refused; Continuous Short Window

The first ten-second trace overflows the existing16MiB buffer. Its actor fails
with `Trace reports lost events` and restores normally. Do not relabel it a
pass, accept a lossy trace or increase capacity to hide the issue.

The explicit host-only `--performance-paint-layer-trace` requires the existing
source-bound Y07 GPU/cache/physical diagnostic plus patch0440. It requests
Chromium tracing end once the benchmark first reports at least2000ms; a first
observation beyond3000ms is rejected. Native measurement and twelve physical
swipes continue for the full10s. The actual sample reports2447.9ms when requesting
end, not an exact2s or hard-real-time guarantee. Export remains deferred until
native stop, with the same16MiB buffer/32MiB stream cap, format/loss checks and
explicit stream closure on early failure. No background thread touches CDP.

The later loss-free sample is4,813,609 bytes, trace SHA256
`204c24773f4b8df27ec9ec01e23610da6a3aef0c5674bba46afae7a11dd944f8`.
It captures a continuous prefix, not every frame of the10s workload. The pinned
processor verifies no loss/error stats and monotonic clock identity. The exact
Renderer/main-frame/process/slice joins select38 complete main frames;27 have
layer observations, with38,104 scopes.10,131 outside-selected scopes are counted,
not reassigned by time proximity. Missing phases are not zero samples.

| Inclusive per-main union | P50 | P95 |
| --- | ---: | ---: |
| Whole PaintLayer |12.260ms|76.047ms|
| Cull |1.929ms|3.035ms|
| Subsequence reuse/creation |0.623ms|2.172ms|
| PaintWithPhase |11.927ms|75.650ms|
| Foreground, pinned phase5 |11.743ms|75.442ms|

Children contains nested layers/phases; these quantiles **cannot be added**.
Foreground includes fragment traversal/recording and can include embedded
painting. It is not isolated text shaping, image decode, Skia raster, GPU shader
or CPU time. Trace overhead is material: the whole workload observes17.98 page
updates/s and67.53ms KMS interval P95. These are instrumented observations,
not a same-input speed A/B or accepted performance. Never promote them as an
improvement or infer that the normal trace-disabled engine has that rate.

All four directions, corner/multitouch/cancel, actual Mali/WebGL/scoped maps,
settled-image oracle and orderly Home pass in trial-b. This does not prove every
frame or physical no-tearing, another SKU or sustained performance. The new
analyzer refuses the real old45 archive before reading its trace; no success
output is created. Pure reader tests also reject duplicate/incomplete/wrong-
ancestor/unknown-phase records and preserve overlapping intervals as unions.

## Evidence And Cleanup

Private paths are relative to `/srv/wpe-build/chromium-pen/diagnostics/`:

| Evidence | SHA256 |
| --- | --- |
| `paint-layer-y07-current46-20261021-a/receipt.json` (loss, failed) | `0b593af8e18bf39a8966836706f3d0a8b7bdc34d97b7c418280369591d4fb39a` |
| `paint-layer-y07-current46-20261021-b/receipt.json` | `fdb32a0ccf1ded9ed65e323462b03f0af17d0c7a4c150597f61ce04fb454c4b7` |
| `paint-layer-y07-current46-20261021-b/layer-analysis.json` | `0191ca1e6fa761985b3beafa0b5dd6582e48c5743f6ede86b843a303c7f45c4f` |
| `paint-layer-final-audit-20261021-b.json` | `192cb19a43288a33215180db00066b831577edbd0fe93390705ffffb70855d52` |
| `paint-layer-staging-prune-20261021-a.json` | `ae9869bd148e546908062648beab2d7b4c9fc3a14ba7cf028e96bd8eee34a408` |

Independent audit confirms Y07 MiniApp273/birth89/boot/taint0 unchanged, no owned
process/app8450/transfer directory, plane75 off, primary54 preserved and built-in
Mali suspended/utilisation0. Orange is **not operated**; read-only audit finds
foreign `penchat-lvgl` PID319 on plane75. The first audit correctly refuses a
both-devices-empty assumption; it neither stops that app nor clears its plane.
Original Orange modules remain unchanged and are not an accepted unload cycle.

AMR-identical staging pruning removes601505506 logical bytes, preserving the
AMR, canonical runtime, source, SDK, rollback and evidence. No paid cloud game,
Douyin, phone/ARMv7 installation, WPE replacement or user-data cleanup occurs.
Full adaptation/performance/public release remain open. Next attribution should
separate foreground fragment/text/image/cache work without blanket cache or
repaint changes; retain default feature-off and all existing acceptance gates.

## Final Category Isolation And Rebuilt Evidence

The reviewed final patch uses `disabled-by-default-blink.debug`, an existing
registered category, only in the explicit short-window diagnostic. Old cache
tracing does not include it. The five scopes still strip to the exact original
file; no cull/paint/refresh policy or category-registry rebuild is introduced.
The existing debug category can also expose upstream debug events; this remains
an owned local/private diagnostic, not public telemetry. Old shared-category
patch bytes are retained as `paint-layer-shared-category-20261021-a.patch`.

The separate `dictpen-chromium-paint-layers-20261021-b.service` completes
successfully with the same six jobs/one link/20GiB reserve. Final actual-source
test-c, replay and fresh source-bound notices/ABI/closure pass. Engine SHA256:
`c05c91dc626737ca6a9e41597a17a143de8fb386aab9e715a90bbeeb26543e54`.
Patch SHA256: `6fa8fac44affa9f5e7299b7690f1ecc04ad9c0f03c1324d74cbe17ae58363352`.
Completed build receipt `paint-layer-engine-build-20261021-b.json` SHA256:
`4f0971f30536a15f05b81388c9046c78e8783580628477b6bf87dadd3a6d49a9`.
Actual-source test-c SHA256:
`e468e374efa65c0a517af3ff841c7876955bfc62ec6dc324687e90ee5fdc7529`.

Final canonical runtime is `pen-m150-c05c91dc6267-d93bd43d`, manifest SHA256
`688734602b3f5fdbd13e2c2f8be31974955ccd082c8c07c9750631acf3b3c9eb`.
AMR `packages/miniapp-_06d4oz4/8001779591038450.1_0_0.amr`, SHA256
`cbeb732f336f34296364e4262fa5696e28192d823dccafa90f47b2aae4180a53`,
keeps the same explicit600s diagnostic capabilities and media/JSAPI/platform.
The172bd results above are not reused as final-engine evidence.

Two further fresh Y07 sessions each pass four directions, trusted input,
Mali/WebGL/maps, settled image and Home cleanup:

- Trial-c enables the detailed continuous short window;4,683,708 bytes, no loss,
  end requested at2025.8ms. Trace SHA256
  `fd484c1f6c25e51dafd97267b012d3b62497611bf66739c9beb2a39a522c7b6e`.
- Trial-d uses the **old full10s cache diagnostic**, without the new option.
  Its11,945,209-byte trace has no loss; the actual pinned processor finds
  **zero** `Pen.PaintLayer*` scopes and218 cache controllers. The unchanged
  strict main-frame reader succeeds. This is an actual isolation regression test,
  not just a source-string check. Its trace SHA256 is
  `6e84d7e28522cfb2db594d1e87f6739c4e7eff73c5be305e4b25f9c0092d62ef`.

### Explicit Short-Trace Tail Accounting

The first analysis of trial-c correctly refuses one unfinished main scope at
the deliberate tracing stop. Its error log is retained; no hardware rerun is
used to hunt for a convenient boundary. The normal reader still rejects those
same bytes after the follow-up. Only the source-bound short-window reader can
account for this case: unfinished scopes must be final MAIN/IMPL scopes of their
kind/process, within1s of the observed trace end. Other negative durations,
later completed scopes and incomplete phases within retained mains still fail.
The selected end is conservatively reduced; excluded frame IDs and phases are
reported, not converted to complete/zero-duration work. Default full-trace
guards are unchanged and remain covered by twenty existing reader tests.

Trial-c excludes main slice83066 and its seven lifecycle phases.51 complete
selected mains remain:36 drawn,15 aborted, zero unknown terminal;35 have40,884
layer scopes. Foreground phase5 P50/P95 is10.821/34.393ms, versus cull
1.853/2.165ms and subsequence0.553/0.727ms. These are inclusive, overlapping,
instrumented distributions; differences from the intermediate table are **not**
an A/B speedup. Next work is still foreground recording/traversal attribution
and independent downstream wait, not blanket damage/cache changes.

Final private receipt/analysis hashes:

| Evidence | SHA256 |
| --- | --- |
| `paint-layer-y07-current46-20261021-c/receipt.json` | `7f0ae9661ce3f17cfc39fbac816228866a380d040edb8346e2af67f530a3644c` |
| `paint-layer-y07-current46-20261021-c/layer-analysis-final.json` | `85ee362bd1e42fd9973699add5bca466b620422a812f3b730866a8936a337bf9` |
| `paint-layer-y07-legacy-cache-20261021-d/receipt.json` | `f441b93f17eeac228ccbe91f490e67ace657125514dbc003aca75fff774540f9` |

Neither trial is untraced performance acceptance; legacy KMS interval P95 is
still67.55ms. The source/analysis/host-window changes add diagnosis, not a claim
that GPU stutter, physical tearing or the full adaptation goal is fixed.

## Frozen Final Regression And Delivery Boundary

Full host run-b passes before two tail-reader guards are strengthened: duplicate
unfinished scopes and invalid pending frame IDs must not evade normal validation.
Six layer-reader tests and twenty unchanged main-reader tests pass, and a fresh
full run-c then exits0 with all1055 frozen source/config/test inputs unchanged.
The actual native ASan/UBSan cases, category defaults/caps/early stream closure,
source replay, ABI/runtime/license and package checks are included; this is not
a fully sanitized engine. Guarded reanalysis changes only the analyzer source
fingerprint, with every measured value and explicit exclusion identical.

- `logs/paint-layer-host-tests-20261021-c.log`, SHA256
  `31d2611ee8ed3d239b2e7e29f9b530425d8e8707b6d3476708adb8b30bcb25eb`.
- `diagnostics/paint-layer-host-inputs-20261021-c.json`, SHA256
  `05953945c8cbcc00cc9abc49cb13a663d6a100a051d9bfbaf36daa77bdcaaf0c`.
- `diagnostics/paint-layer-y07-current46-20261021-c/layer-analysis-guarded.json`,
  SHA256 `56c50ab00b2fd5e4a53158db1ff0d29a186a116c937005638868a23a45b17ab0`.
- `diagnostics/paint-layer-final-audit-20261021-c.json`, SHA256
  `6863b024a439199561f1ed146b5fad6792fb4e3a1aafb79811548725fd4dede3`.
- `diagnostics/paint-layer-staging-prune-20261021-b.json`, SHA256
  `70bc40f221bca1ed026d885b928633edd28151824ef625d02b3222d2dc550dff`.

`npm run check` exits0 but retains the optional cnpm advisory; no warning-free
environment is claimed. Final independent audit checks both final actor traces,
exact12-down/12-up/zero-cancel/invalid counts, category isolation, explicit tail
accounting and refusal of the normal reader. Y07273/birth89/taint0 remains live,
browser processes/app8450/plane75/fixture transfers/owned forwarding are gone and
built-in Mali is suspended/load0. Orange's foreign PenChat plane is not cleared.
After the full suite, six declared, regular owner-matched unused temporary test
ELFs are removed (1449992 bytes); evidence and all rollback/SDK/source are kept.
The final runtime/AMR remain diagnostic candidates, not default/public releases.

## Offline Foreground CPU Attribution

Following `98ca5bd`, the reader adds explicit `--foreground-costs`. No engine,
runtime, driver or device operation is changed. It reuses the same immutable
c05c91/Y07 short trace and its original scope/clock/archive/tail checks.
The ordinary reader/CLI retain all old measured fields; only the new option
requests thread-clock and same-phase ancestor columns.

Layer self wall subtracts direct child PaintLayer spans and verifies that all
self intervals conserve the original union. Overlapping siblings are rejected.
Leaf means **no direct traced child PaintLayer**, not a DOM leaf or proof of
actual redraw: culled/cached visits are included. CPU comes only from outermost
foreground-phase intervals on the same thread; nested counters are not added.
Missing, out-of-bounds or overlapping outer CPU intervals leave that frame CPU
unknown while retaining its wall sample. No value is clamped. Seven production-
reader tests cover these paths and defaults; the actual trace/processor also
executes the new SQL.

| Bounds-checked paired cohort | P50 | P95 |
| --- | ---: | ---: |
| Foreground wall,28 CPU-complete frames |11.009ms|34.393ms|
| Foreground CPU, same28 frames |9.286ms|31.697ms|
| Per-frame wall minus CPU, same28 frames |1.299ms|7.468ms|

All35 observed wall frames remain; seven have inconsistent outer CPU.270
inconsistent foreground counters, including nested scopes, remain reported.
This is counter completeness/bounds checking, not clock-accuracy calibration.
Quantiles must not be subtracted; the last row uses each paired frame's own
difference. It includes non-running/descheduled/instrumentation time, not an
isolated GPU wait. These Renderer phases are not later GPU rasterization;
their CPU cost does not mean Mali is disabled.

The largest wall frame has496 layer visits,488 traced leaves and46.129ms of
conserved self wall. Foreground wall/CPU is45.413/35.289ms across three complete
outer scopes. Direct pinned-processor SQL independently sums those raw counters
to45,413,000/35,289,000ns: a unit/ancestry check on the same trace, **not a new
hardware measurement**. Cached controllers retain old display items and no
selected main enters PaintCacheSearch; other cache work is not thereby free.

Private evidence under the existing diagnostics root:

- `paint-layer-y07-current46-20261021-c/foreground-costs-20261021-b.json`, SHA256
  `d5e098b23b9e152a3c2df3f569592835cc1e6d9a635f277fb5491365e329d963`.
- `paint-foreground-default-control-20261021-a.json`, SHA256
  `5f20ed9d6fb684aa16fade7cb1218fa96c89068cddf9231119d4dfc1e573cf72`.
- `paint-foreground-cpu-oracle-20261021-a.json`, SHA256
  `406e74a5eceab8eb67d2d5dd79a6c919948d555b70fd98e4ff329a8b33e1d590`.

The default control actually exports/runs the `98ca5bd` reader in a temporary
directory and reproduces the previous complete output SHA56c50ab00b2f. The new
default changes only its reader fingerprint. Enabling attribution adds its
block without changing any preceding metric or selected frame. The temporary
control is removed, not maintained as a second source mirror; original reports
and unknown samples are not rewritten.

This narrows the sample toward distributed leaf processing, not one established
text/image/cache function. Detailed tracing retains material overhead. Native
library/recording attribution and low-overhead comparisons are needed before
painting changes; do not shrink culls, purge caches or disable GPU from this
result. No new hardware, speedup, memory or full-goal acceptance is claimed;
this follow-up creates no AMR/runtime staging cache.

Frozen full `npm test` passes on1056 unchanged code/config/test inputs, including
the existing native sanitizers and seven new attribution cases. Log
`logs/foreground-costs-host-tests-20261021-a.log` SHA256:
`605b9d0655c4eab47cd9845c26f138023e88672cb8b55443bc183c291b80eb57`.
Input inventory `diagnostics/foreground-costs-host-inputs-20261021-a.json` SHA256:
`5b9657734a30f320610094bf51911b9f2f4c5f19e2d360795098a7d1a6bf0182`.
This is not whole-engine sanitizer or new device acceptance. `npm run check`
retains its existing optional cnpm advisory. The temporary exported baseline
directory is removed automatically. After the full run, the six declared,
owner-matched unused `/tmp/pen-*-test` executables are removed again (1449992
bytes); frozen traces/reports/source/SDK/rollback remain. No browser is started,
user data changed, kernel/module operated or full-goal gate silently closed.
