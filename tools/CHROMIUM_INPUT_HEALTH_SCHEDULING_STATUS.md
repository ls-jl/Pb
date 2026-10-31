# Input Admission Deadline And Rejected Timer Optimization

2026-10-23, based on `08e106d`. The complete Chromium adaptation goal remains
active. This batch does not change the engine, driver, codecs, display model,
input authorization requirements, kernel or WPE user data.

## Retained Fix

The configured seat already checks authority once per evdev callback, not once
per `SYN_REPORT`; its first single-contact gesture also already passes through
immediately. Neither needs a replacement implementation.

A real recovery delay exists in pending admission. Once the upper plane first
becomes clear, it must remain clear for 50ms before input resumes. Previously,
every physical callback reset the timer to another 50ms. A DOWN arriving 40ms
into that window could therefore wait until 90ms even without another event.

`arm_admission_timer()` preserves the original `clear_since + 50ms` deadline:

- A callback at 40ms leaves 10ms, not another 50ms.
- It does not restart the full50ms after event draining; an already due target
  requests the next event-loop opportunity and another full visibility check.
- Pending async visibility retains its separate resource deadlines and the
  existing 50ms authority timer; it does not start a 1ms polling loop.
- Already-admitted input keeps its original periodic cadence. Idle remains
  250ms without a pixel scan. Every physical event/gesture expiry still checks
  fresh permission, scene, framebuffer-object identity and complete alpha.

The regression executes actual `pen-input.c`, decoder, gesture and admission
code against private permission/scene files, controlling only the clock,
Weston and pixel boundaries. It queues a real contact at 40ms, verifies no
early DOWN, a 10ms remaining timer, then exactly one admitted DOWN at 50ms.
The same updated fixture on an isolated `08e106d` source export fails that
10ms assertion: `logs/input-admission-regression-before-20261023-c.log`.
Current code passes ASan/UBSan in the matching `after` log. Existing denial,
clock, completion/recheck, cancellation and paced-replay suites remain required.

The deadline is an event-loop schedule, not a hard real-time guarantee while
other work blocks the thread. This fixes a recovery delay, not steady-state
GPU scan cost or all scrolling latency.

## Rejected Coalescing Experiment

An earlier candidate also moved the admitted input's health timer after every
fresh physical check. That removed near-duplicate scans but did not establish
input-tail non-regression. It is **not retained in current production source**.

Both variants used the same current50 engine, MiniApp, JSAPI, scoped Mali,
official MPP, fixture and fixed twelve-swipe train. Rehashing all 696 runtime
payloads found only the backend different. No new Ninja build, RGA output,
CPU-tile, sync-file, repaint-window or frame-clock experiment was mixed in.
Each sample used a fresh owned8450 install, ten-second physical dense-page
trace, native568x1130 viewport, four-direction functional checks and orderly
Home cleanup. The order was control1/candidate1/candidate2/control2/control3/
candidate3. All 72 gestures had one DOWN and UP, with no cancel/lost terminal.

| Median Across Three Trials | Control | Coalescing Candidate |
| --- | ---: | ---: |
| KMS completion FPS |34.074|34.817|
| Per-trial frame interval P95 (ms) |50.801|50.705|
| Per-trial DOM DOWN dispatch P95 (ms) |71.2|82.5|
| Per-trial DOM MOVE dispatch P95 (ms) |53.0|65.5|
| Periodic scans in each active window |16 / 16 / 17|0 / 0 / 0|

These are medians of trial statistics, **not pooled-event P95**. Explicit
profiling overhead remains; DOM dispatch is not physical input-to-photon
latency. This limited screen is not causal proof of regression, an untraced
performance promotion or general website/game acceptance. Fewer scans and
about2% more KMS completions are insufficient reason to retain worse tails.

The direct reader's first candidate trace attributes about14.014ms of its
15.275ms mean visibility work to complete alpha scanning, with zero measured
minor/major faults. Map/import are each below0.3ms mean. Do not guess that an
additional mapping cache or a shorter alpha region would solve this evidence.
No sampled or cached CLEAR decision is introduced.

## Artifacts And Scope

Private evidence root: `/srv/wpe-build/chromium-pen/`.

- `diagnostics/input-health-three-pair-comparison-20261023-b.json` binds all six
  receipts and preserves each trial rather than selecting favorable samples.
- `diagnostics/input-health-payload-equivalence-20261023-b.json` rehashes both
  full payload sets and compares the changed platform source with `08e106d`.
- Rejected backend: `6181d6a1831743ab08e8b1f4b9e619a2f176e6fb985c2ea251e1da69424ce28f`;
  control: `fc1faa3b37db6af58f0f6b034681c81c5d39524d22db92a40d4cb8b86580ef75`.
- Final admission-only backend:
  `456f627ef121b45eb1b127aa02faec945266c2bee6d66293a3c093f7461fb1f9`.

The rejected prototype also passes a separate ordinary/no-CDP native Y07
cross-origin capture test: real consent, child removal/recreation, native Stop,
control-center revocation and reconsent, no automatic resume, and orderly Home
in0.759s. That is deliberately **prototype functional evidence**, not acceptance
of the final admission-only binary. Receipt SHA256:
`18acaaac5612c2eeb7cac9313bc432c872b9c59b422ce5987edc8223226a4069`.

## Final Admission-Only Verification

The final source passes full `npm test`, including real-code ASan/UBSan and
patch-series checks. Log SHA256:
`bcca06638d17a45340daa8a18003717873ebd4d5d15a8a3431ead8332fcf0a05`.
`npm run check` exits zero with the existing optional-cnpm advisory. ARM64 ABI,
dependency closure and package checks pass. The final696-file audit again
finds only the backend changed from the control, with current platform sources
matching the actual build inputs; no engine rebuild is performed.

Runtime `pen-m150-4070eafb34be-19a8ad64882cf6bb` manifest SHA256:
`f3fdf5c28a55c1e7732cc61ab695bb68c494f7ca9b7bb3850bd0b7b28e38bc27`.
Diagnostic AMR: `88da8b0701e5769035fee3871465be767883d406a12e204281c1589cd31d7258`.
Ordinary AMR: `50704c01617f2482dcaed36e186c47c32ee28665a24c5ca5a3a857ab9895cf37`.
Both are archived under `chromium-artifact-archives/input-admission*-20261023-c`.

The final diagnostic AMR passes all four Y07 output directions, trusted corner
clicks, failed-gesture multitouch replay, native rotation menus, advancing Mali
WebGL and scoped process maps. Independent PNG replay checks every marker and
the98x98 raster circle in each direction; this is retained-buffer geometry,
not physical scanning/tearing evidence. Receipt SHA256:
`d0effb17cc6711f6965e0e194b1c7914b811c019dd72f37339d82e10dfaacafb`.

The final ordinary AMR separately passes nine native per-document source
requests, cross-origin isolation, child destruction/recreation, Stop, actual
control-center revoke/reconsent without automatic resume, and pending Home.
Exit is `host_stop/143/shutdown=orderly` in0.801s. Receipt SHA256:
`5306f050dfa88cd71f0370d2491c0c77346ac00d1d51d621a1b3add8a5eae36b`.
These tests do not measure a physical40ms improvement or certify sustained
games, other codec paths, ordinary-page scrolling or every IME behavior.

Independent live audit confirms unchanged boot, MiniApp273/birth89, taint0,
sole MiniApp DRM master, detached planes75/89/103, GPU suspended/utilisation0,
zero RGA buffers/requests, PDM closed/MIC OFF, restored camera/volume, no owned
processes/forwards/directories and no8450 app/data. Audit SHA256:
`fd7c45ffad9f5115b123fd595b900e000d88fd91df7029aad69d3670cda14827`.

Earlier incomplete before-fixtures and system-Python packaging failures are
preserved in b/c logs, not counted as runtime or assertion results. Production
build/packaging uses the pinned venv. No GPU/public acceptance booleans changed.

Only Y07 `7G12000010905426` is enumerated. Authorized Orange remains absent;
no KO is loaded or unloaded, and no system kernel/firmware is modified. Both
GPU test variants remain archived for reproducibility, not default promotion.
Five AMR-identical expanded stages were pruned (3,011,167,960 logical bytes),
then649,387,815 bytes of temporary duplicate AMRs were removed only after
byte-identical home-archive verification. Root free space remains about25GiB;
source, SDK, canonical runtimes, evidence and rollback packages are retained.
