# Same-Profile GPU Shader Warm Restart

2026-10-21. Follows [shader/link attribution](CHROMIUM_GPU_SHADER_LINK_STATUS.md).
The production cache integration now has an observed cross-Browser/GPU benefit;
the complete pacing/input/performance and full-adaptation gates remain open.

## Controlled Lifecycle

`--performance-shader-restart` extends only the explicit bounded Y07 shader
diagnostic. The actor reuses the actual geometry/input/GPU/pixel/benchmark
checks with a phase-local row and unique filenames. Ordinary four-direction
reporting remains separate. It refuses a missing shader diagnostic or a mixed
repaint-window experiment before device operations.

Sequence: fresh8450/native10s -> programmatic switch to the safe Home app ->
wait for normal Browser shutdown -> test launcher -> new native frame10s ->
remaining three functional directions -> native restoration/normal Home cleanup.
There is **no uninstall, cache deletion, live DB write or manual cache copy**
between measured windows. Programmatic app switch is not claimed as a physical
Home-key test. An old-session receipt must show code143/host_stop/orderly and
completed database/storage callbacks before a new frame starts.

The warm identity validator requires the same URL,568x1130 content, panel568x1210,
rotation180, Profile1, private cache inode, before/after cache identity and real
disk hits; different Browser endpoint, GPU PID/birth, supervisor PID and session;
one loss-free correctly categorized10s physical trace. Warm reports/readers
cannot silently select the initial trace. Failed/stale/unverified restart data
is refused. Normal readers retain their initial-phase default.
Readers select warm data with `--warm-shader-restart`; the pipeline reader also
requires `--single-diagnostic-round`. They retain the original combined receipt
hash rather than substituting a synthetic receipt containing a different row.

Tests execute the actor's actual restart block and production validator,
including stop/shutdown timeout, stale ready, reused identity, changed URL/
geometry/Profile/inode, CPU fallback, missing files/metrics/hits and lost trace.
Output namespaces reject reuse/overwrite. Focused tests and frozen full
`npm test` pass; native sanitizer tests retain their real-function scope.
`npm run check` exits0 with existing cnpm/Node advisories.

## Actual Y07 Pair

Only `7G12000010905426`, same boot/MiniApp273/birth89, is operated. Both phases
reuse engine `a50f90d9b4c1...`, ordinary7ms backend and the unchanged sealed AMR
`bcef465a67cb62a7562a0e18e1924ee550192636be97a4ecb6e9677c006df784`.
No engine/driver/refresh/memory/queue/fence/media policy changes or new build.
Mali remains scoped to GPU/Weston; WPE/default/user data are untouched.

The actual private cache identity stays `45837:530661:700:0`. Supervisor PIDs
3824->1201, GPU PID/birth and Browser UUID/session all change. Initial cache
disk hits0->0; warm13->25. These counters bracket preparation and stopped-page
inspection, **not only the timed trace**. Initial toolbar setup changes the
preference; warm setup reuses persisted disabled-auto-hide state. Both measured
viewports and fixed12-swipe inputs match, not every preparation instruction.

| Observed timed trace | Initial | Warm restart |
| --- | ---: | ---: |
|Exact native frame joins|332|358|
|Complete EndRaster flushes|401|373|
|Flush P95 / maximum|4.864 /72.407ms|4.137 /13.437ms|
|Program construction scope|68.888ms|6.661ms|
|Skia cache miss / hit|1 /0|0 /1|
|Driver shader-compile / link scopes|2 /1|0 /0|
|Driver link/status scope|52.491ms|not observed|

This directly observes a cached-program path avoiding timed driver compile/link
after normal restart, consistent with backend binary reuse. No per-program key
was traced: identical shader-key identity and universal future reuse are **not**
proven. Absence of link scopes is not a measurement of zero-cost linking.

Each phase has15 visible stopped-image points, all error0. Four distinct
directions plus the repeated native check pass, with progressing WebGL and
actual scoped Mali. Neither stopped pixels nor instrumented single-pair results
prove every physical scanline, randomization, three cold installs or another SKU.

Input event-generation-to-KMS P95 remains above100ms:

| Cohort | Initial | Warm |
| --- | ---: | ---: |
|First scroll|124.878ms|130.741ms|
|Regular scroll|128.364ms|125.709ms|
|Inertial scroll|136.002ms|119.671ms|

Display-ID coverage/unassigned inputs remain explicit in each raw analysis.
The removed first-use hitch does not repair the persistent input/queue tail.

## Remaining Preparation Evidence

The actual logs report7ms repaint windows. Backend `target_ns` records
`next_repaint` (a **repaint start deadline**, not observed vblank). Exploratory
per-frame analysis estimates a nominal slot as `target_ns+7ms`; it does not add
unrelated stage P95 values or claim physical latch timing.

Warm358-frame data has realized nominal preparation budget median5.592ms,
actual repaint-to-atomic-begin median5.687ms/P95 10.436ms.178/358 are ready after
that estimated slot. Their atomic duration median is15.389ms versus1.756ms for
the180 earlier frames. Joint required lead P95 is12.345ms. This is an association,
not a changed-window prediction or proof of all lateness; clock/nominal-period
error and other contention remain possible. Receive-to-draw P95 remains32.312ms
and record-to-KMS P95 52.107ms.

Next investigate preparation/deadline and queue behavior separately, preserving
input-age/pixel gates. Do not reintroduce rejected finish-idle/NONBLOCK or silently
promote the earlier11ms candidate. No default timing change follows this pair.

## Cleanup And Evidence

Independent audit/supplement finds MiniApp273/master unchanged; no owned browser,
Weston, supervisor, pen-vis-copy, fixture/probe/injector or package-command-line
matches; original loopback server PID/birth gone; test8450/data/forwarding absent;
plane75 FB0/no CRTC; GPU suspended/utilisation0; MIC OFF/PCM closed; taint0 and no
browser-loaded module. Orange remains offline. No new expanded runtime/package
stage is created: the previously verified/pruned AMR is reused. Source, SDK,
rollback and evidence remain; no new large cache is retained.

Private root `/srv/wpe-build/chromium-pen/diagnostics/`:

| Evidence | SHA256 |
| --- | --- |
|`shader-restart-plan-20261021-a.json`|`a25dbdfe42d7479a5adec8b4ffd78fba0bfb1d93c5a99c3076ceef5294d28c5c`|
|`shader-restart-y07-20261021-a/receipt.json`|`73db07fc1062adbe217c62e4cb41ba83d172943712c5f2bc1f65e74c973cf65b`|
|`shader-restart-y07-20261021-a/restart-comparison-20261021.json`|`93c632a6feea1fd625250fd93c41960356d8ea1b332db369f4b41c59455dbc0f`|
|`shader-restart-y07-20261021-a/nominal-prepare-budget-20261021.json`|`731fdb26ec5f12e35cdcb26241375216fd5fa3f9ab30fb49fccf78ebf84efd15`|
|`shader-restart-final-audit-20261021-a.json`|`f4bf7b30fb3a414b29b78a826a8582cdacf69342f348ce6f4d50ce1281f4e544`|
|`shader-restart-resource-sweep-20261021-a.json`|`98b24ac5fec8d4937bfc309e0df8dd1358285bbee9463a9be2e32cd876166d0a`|
|`../logs/shader-restart-host-tests-20261021-a.log`|`c03fccb13e1df5438c402001ded8452fac12d219e88db15227aa0520c49df8f8`|

Full performance, sustained/game/media, default-direct, matched Orange module,
other-SKU, source/license/security and complete-browser acceptance stay open.
