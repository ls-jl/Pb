# Poki performance repair: 2026-11-07

## Current goal snapshot

- Updated2026-11-08: by explicit user decision, `dev` now defaults to g29p1
  through the canonical pin and ordinary, untimed native launch path. g13 is
  retained for explicit historical rollback only, never automatic restoration.
  `main` remains at90a4f87a684742f53373161e44ef6c592cb6013e. No release,
  merge, push or device installation is implied by this source change.
- A game collision or test-controller failure before60s is not a driver failure.
  Missing complete matched windows limit quantitative performance claims, not
  adoption as the dev default. Payload/source/ABI/license/ownership checks remain.
- Latest normal-profile g29 manual play on Y02 supplies125.781s of continuous
  phase-qualified running/flight after human contact:22.778 game updates/s,
  22.790 KMS completions/s, P95=83.936ms and maximum active interval1209.147ms.
  All124 trusted canvas contacts have matching UP and no observer overflow.
  This is passive instrumented evidence, not a clean matched driver comparison;
  see the manual-play section below. Ordinary g29 is restored; Y07/Orange untouched.
- New `finalcontact01` has one independently replayed complete g13 window:
  60.146s,14.664 game updates/s,14.639 KMS completions/s, KMS P95=100.849ms.
  The corresponding g29 attempt ended after33.177s of admitted play; it is not
  a valid performance counterpart. No matched three-round or memory acceptance
  exists. This cohort uses full final-packet flicks, not game02's six-step input.
- The remaining two g29 attempts (`finalcontact02`) ended after16.370s and
  12.167s; all three final-contact g29 attempts are incomplete. Their exact
  frozen controller and shared observer inputs match the first g13 baseline.
  No partial rates or post-collision memory are promoted as a comparison.
- New route helpers are explicit, off-by-default test experiments, not browser
  fixes. Seam-route hardware issued no experimental route. The longer-jump
  option issued one real UP in g29 runway02, but none of its three attempts
  completed60s. Default guidance matched634 earlier retained scenes. Renderer,
  that earlier batch did not change driver pins or barriers.
- `181d141` fixes the observer's lane state: the inspected query reads
  `_currentLaneChangeProgress<1`, not the unused `_laneChangeActive` flag.
  Unknown/replaced queries stay unknown. g29 runway02 contains18 actual
  intermediate samples in round1; old snapshots are not retroactively repaired.
- User reports intermittent stalls even in the revive countdown. A new bounded
  UI observer reads only frame/mode, numeric timer and element geometry. It does
  not scan collisions after tutorial completion, drive the runner, click revive
  or ads, or mutate game state. Targeted Poki tests pass127 cases.
- g13 countdown01 reproduces uneven presentation without further injected touch:
  the SaveMe UI spans3.514s/53 game updates (15.083/s);49 clock-qualified KMS
  intervals have P95=100.820ms and maximum134.421ms. A surrounding400ms proc
  bracket contains20 Renderer major faults and approximately101MiB available
  RAM. This is diagnostic correlation, not proof that all faults are swap or
  that paging is the only cause. Observer effects remain explicitly unqualified.
- g29 countdown01 has25.911 game updates/s,87 qualified KMS intervals,
  P95=67.128ms and maximum83.979ms. The latter's surrounding400ms bracket has
  Renderer main95.0% of one core and zero Renderer major-fault increments.
  This narrows the remaining question toward main-thread work, but neither
  identifies its stack nor certifies a public release or every device model.
- Latest host-only ramp-route candidate is committed as `e866e09`, with bounded
  decision evidence in `d031d70`. Targeted Poki tests pass112 cases. Replay of
  retained game02 failed scenes changes exactly one previously identified
  premature lane departure; this is test-controller work, not an engine fix.
- New g13 `game03` attempts lasted27.381s,36.495s and28.543s of admitted active
  play; none completed60s. All three route-evidence files contain zero candidate
  branch observations, so these runs do not validate its ramp jump or landing.
  Do not compare their durations as a performance gain or mix game02's valid
  g29 minute into the new-policy cohort. No g29 game03 run has occurred.
- g13 game03 restored ordinary g13 and preserved user data. Owned cleanup
  completed, kernel-log continuity held, no new kernel faults or taint changes
  were recorded, and Y02 returned to sleep. Private evidence:
  `poki-bound-phase-20261108/g13-game03/trial-result.json`, SHA256
  `cb58b53cbd8588f95975ccfff4698a49e84d0eb394cc70d5eb09584514b9d675`.
- Earlier continuous `game02` has **one valid g29 window and zero valid g13
  windows**. Independently replayed g29 result:60.011s,26.478 game updates/s,
  26.481 KMS completions/s, KMS P95=67.208ms. No matched pair, three-round
  replication, same-state memory pass or25%/20% acceptance exists.
- Both cohorts use identical frozen controller sources and existing qualified
  artifacts, without CPU profiling, V8 tracing or continuous proc collection.
  Redundant synchronous pre-control PSS and stale snapshot substitution have
  been removed from the private actor; formal active edges remain asynchronous.
  This corrects measurement/control overhead, not ordinary-browser behavior.
- `game02-report-both.json` under private `poki-bound-phase-20261108` replays
  the actual game gate, frame summary, memory edges and75/75 contacts. SHA256:
  `667087d750e10677e9a64729d8ff96820f44f98fc51cfcab9d81a2865b1085db`.
- Do not rerun existing game02 directories, retired stop/reenter warm-up, slower
  iterative lookup or unchanged failed routes. Richer60-observation host-only
  geometry history is available for route qualification before new cohorts.
- Cold instrumented stalls contain a busy Renderer, faults and some GC/compile
  work; no unique root cause is established. Low-rate CPU sampling found mostly
  unclassified script points and only25/1645 observer-chain points. Its3.84s
  start bracket and missing initial stack history prohibit ordinary FPS claims.
- Native-policy g29 local dense/mixed-WebGL regression has three20s windows
  each per driver and meets scoped5% bounds. Older33.70ms mixed-WebGL P95 is
  a different conservative-policy cohort, not the latest native-policy result.
- Bound running2/flight3 admission preserves original methods/enum/context and
  foreground/menu/clock checks. Latest valid hardware minute exercises running2;
  physical flight/pause and actual-game pixel/memory gates remain open.
- Earlier chain05 host-scene revocation and warm-menu Return failures remain
  separate unresolved cases; later successful contact delivery does not erase
  them or authorize weaker input guards.
- Last ordinary restoration SHA256:
  `578597273bdafeed2ef21d6bcd99e1fd2b082a8bb90fc2431dd297fc2c79b027`.
  This is historical, not the new dev restoration target. Historical sections
  below retain the scope and limitations of their own runs.

## g29 development default

The user explicitly selected g29 for dev, independent of the old fixed-duration
gameplay benchmark. `licenses/mali/source.json` now pins the unchanged g29p1
GLES binary and matching upstream attribution. The previous g13 pin/notice are
preserved under `licenses/mali/retired/g13p0/`; no source or license is rewritten
to claim a different grant. The experimental candidate directory is historical
and is no longer the ordinary driver's entry point.

Normal helper staging, compiler/header/link-input receipts, manifests, archive
extraction and the supervisor bind `mali-driver-profile=g29p1-gles-dev-v1`.
Content-addressed downloads cannot reuse an old g13 cache. The GPU owner's Y02
heap path now supports normal untimed sessions without diagnostic capture or
a lab data directory. Exact board, boot, module, source and release ownership
checks are retained; another model's existing real system heap is not replaced.
GPU auto startup may still take its existing CPU fallback when initialization
fails; there is no hidden g13 fallback. The g13-only ANGLE workaround remains
version-scoped, not forced onto g29 or blindly removed from older driver use.

The old private A/B actor refuses g13 ordinary restoration before any new device
mutation. Its sealed historical records and already-installed user data are not
rewritten. A fresh source-bound g29 AMR is required for a later installation;
an old diagnostic package is not relabelled as ordinary or current.

Focused checks:67 cases across helper/stage/normal-profile, heap admission,
actual native supervisor/owner, existing experiment and license-input tests;
61 pass and6 explicitly require optional hardware/build inputs. Native host
paths include ASan/UBSan. A real g29 normal GPU stage was independently built
and verified, plus a new AArch64 GPU owner with SHA256
`cddf05d1fec878e55129384a90db5831c7acb479cdf29815e3974508214b6b57`.
ELF checks retain GLIBC<=2.36 and GLIBCXX<=3.4.29. Private output is
`/srv/chromium-build/chromium-pen/acceptance/dev-g29-default-20261108/`.
The GPU changes were separately staged and exported without the unrelated
keyboard/media/startup edits. That index-only tree passes21 additional focused
default-profile, stage and native-supervisor cases; it is not a release matrix.
That source-only step does not assert a rebuilt engine, installed AMR, public-release approval,
or new Y07/Orange hardware acceptance. Full release regression is not run.

## Normal g29 manual play on Y02 (2026-11-08)

Fresh current-source envelopes share normal profile `g29p1-gles-dev-v1` and the
unchanged qualified engine. They contain no legacy Mali experiment or forced
WebGL sync preset. The passive envelope enables bounded capture and an isolated
lab directory; the ordinary restoration has neither diagnostics nor a deadline.
Runtime/helper assembly and archive source binding passed before installation.
Actual GPU/Weston maps contain the pinned g29 Mali; other browser roles do not.

The user played; no gameplay input, auto-steering, ads or purchases were injected.
Only the verified Poki cover/launcher controls preceded the observer.323 samples
cover165.257s including tutorial, game and death/menu phases. The observer skips
its collision/raycast loop, but still costs8.692ms mean/21ms maximum at roughly
500ms intervals. It is not zero-overhead performance acceptance.

| Continuous active running/flight after human input | Measured |
| --- | ---: |
| Game clock covered |125.781s |
| Game updates |2865 /22.778 per second |
| KMS completed commits |2866 /22.790 per second |
| Commit interval P50 /P95 /P99 |33.798 /83.936 /117.562ms |
| Largest wholly active commit interval |1209.147ms |
| Mean atomic call time, not whole preparation/scanout |7.031ms |

The first20s are17.66 game updates/s; subsequent20s bins are25.11,25.88,19.36
and24.24/s, with24.37/s in the final partial bin. Thus warming helps but does
not remove later unevenness. Game updates and KMS counts track closely; this
does not establish which upstream task blocks production or prove physical
scanout correctness.

All124 trusted canvas DOWNs have124 matching UPs, zero outstanding contacts,
zero observer invalid/overflow counters. Event timestamp-to-handler delay is
36.2ms median,79.6ms P95 and1015.8ms maximum. This measures dispatch, not
touch-to-game action or physical sensor latency; it cannot prove every game
gesture was accepted. Slow dispatch without a missing UP remains a distinct
input symptom to correlate with main-thread work.

Across33 asynchronous resource samples, browser-family PSS falls383.21 to
331.05MiB while SwapPss rises149.21 to276.34MiB. Family plus GPU owner
PSS+SwapPss rises532.80 to607.76MiB, peaking610.64MiB; MemAvailable reaches
86.34MiB. Renderer major faults increase2307; GPU process1177; MiniApp host4711.
Major faults may also load file-backed pages: these counters do not prove
swap is the sole cause or identify an allocation leak. Whole-period Renderer
process CPU averages128.5% of one core, GPU-process CPU51.1%, MiniApp46.6%.
These are process CPU measurements, not Renderer-main or GPU-hardware usage.

Next attribution remains main-thread stalls and memory/page-in activity, with
resource ownership established before cache/GC changes. No new memory policy,
barrier, quality or refresh change was made. This single run cannot quantify
g29's gain against g13 or waive remaining site/driver correctness checks.

Orderly Home cleanup passes: no owned consumers/modules/plane remain, kernel
fault delta is empty, taint is unchanged, forwards/tools are removed, user data
hashes match and initial sleep is restored. Current ordinary g29 AMR SHA256:
`1022c2faa8580f308eba49fdeb59f445f96b3a649b88a010cb431e3d8effaead`.
It is installed, not separately re-launched for another full test matrix.
No release, push, main merge or other-device mutation occurred.

Private evidence root: `/srv/chromium-build/chromium-pen/acceptance/` followed
by `dev-g29-default-20261108/manual-play01/`. Report SHA256:
`17c6c87f410a1b2569afd415c7bb777d9944c79419cc16c11c62d2b998fc671d`;
cleanup/restore receipt SHA256:
`6113100969f44a93c2d8066018cee41085ecef456c270fdd0b1e9cd2a64292a7`.
Raw device logs, private reports and binaries are not committed.

## Passive revive countdown attribution

The new user observation supplies a low-interaction scene independent of route
selection. `poki_countdown_probe.py` retains one bounded SaveMe tree, reads own
numeric fields and releases its CDP object group. It neither registers input
handlers nor invokes gameplay methods. Replacement/navigation fails closed.
Tests execute the actual JS, including timer accessors, missing targets, bounded
trees and single release. No browser/ANGLE/driver production input changes.

Each Y02 countdown trial received six tutorial flicks, then no more injection.
The observed progress rises0..0.98708 while the bar width shrinks372..4.80624.
The UI observation includes its reveal animation, not just the decreasing bar.
The native collector completed300 samples at200ms over60s with1.045% single-core
collection CPU. The UI observer itself reaches23.9ms in the worst sample; its
cost is not zero and these figures are not ordinary-performance acceptance.

The largest qualified134.421ms flip interval is surrounded by a400ms counter
bracket: Renderer main70.0%, GPU-process main75.0% of one CPU core,20 Renderer
major faults. GPU-process CPU is not hardware GPU utilization. Sparse states
show runnable main threads and sleeping Weston in that bracket; they do not
identify exact causal stacks or exclude shorter waits. No forced GC, cache
drop, page rewrite, driver-default change or frame-rate reduction is justified
solely by this observation.

The60s collector outlives the prompt. Its final stats snapshot has an unobserved
history gap strictly after the countdown; it is recorded and excluded, not
bridged into the49 qualified intervals. Clock uncertainty is107.249ms, so no
individual JS sample is assigned to a shorter KMS stall without full containment.
Private evidence is `poki-bound-phase-20261108/g13-countdown01/countdown-report.json`,
SHA256 `6d86c773b2b84f9f5ac7a4c2809786232695f12bd72c64040d902757d8ece64b`.
The trial restored ordinary g13 and user data, passed owned-resource/kernel
cleanup and returned Y02 to sleep.

The g29 follow-up uses the same numeric observer and tutorial-only control,
current qualified engine and driver-default sync policy, with the sealed heap
prerequisite. It observes90 game updates across3.473s of SaveMe visibility;
progress reaches0.98084 and bar width7.12752. Its87 qualified KMS intervals
have P95=67.128ms and maximum83.979ms. The largest interval's enclosing400ms
proc bracket shows Renderer main95.0% and GPU-process main45.0% of one CPU
core, zero Renderer major-fault increments and approximately103MiB available
RAM. Thus this sample's remaining stalls cannot all be assigned to observed
major faults. It still does not prove which script, GC or native call is costly.

g29's collector completes300 samples with0.950% collection CPU. Numeric UI
observation reaches12.4ms worst-case. Its stats RPC brackets bound the host/
native clock offset to43.388ms; no exact sub-bracket causal ordering is claimed.
Private `g29-countdown01/countdown-report.json` SHA256:
`ae8e4def7599345fb5bd272e34c8c453a333c956d538301c5755704f05955a19`.
Both trials have six received tutorial touch ends, zero invalid/overflow events,
zero active contacts and no new touch sequence in their final observations.
Both preserve user data and restore ordinary g13, owned modules/plane and sleep;
neither records a new kernel fault. No other device was operated.

These are single short instrumented UI scenes including reveal animations, not
matched60s running windows. They do not validate a25% gameplay gain, memory
regression limits, absence of physical pixel errors or a new default driver.
The next attribution target is Renderer main work during these stalls, while
the separately observed cold faults and legacy synchronization remain tracked.

The preceding g13 runway01 attempts ended37.846/6.917/13.379s; g29 runway02
ended54.397/46.084/5.505s. They remain rejected windows. Strict contact replay
for g29 runway02 currently fails its one-end-per-issued-action check; this is
not waived or silently labelled passed. Those runs do not supply a matched
performance comparison or authorize g29 promotion.

## Stationary seam audit and rejected retries

The follow-up confirms the finalcontact01 failed vehicle has measured velocity
zero. The earlier description of that specific case as a moving obstacle is
withdrawn. This does not describe every later failure: finalcontact02's first
failure does contain an approaching vehicle. Do not attribute both to the same
motion or input cause.

At the older seam scene, conservative geometry excludes the adjacent ramp/roof
join. Its sampled gap lies between0.06125 and0.15500 world units, with0.09375
exit uncertainty. Named source inspection confirms ground/ramp handling and
substeps, but not that this particular seam is walkable. The first interactive
query returned unavailable without a specific cause; a bounded single-query
follow-up obtained12 named method fingerprints. Neither invoked those methods
nor copied game implementation into this repository. Both restored ownership,
ordinary g13 and user data; the failed query is retained, not labelled passed.

`45dc437` adds an opt-in, bounded physical seam probe with owner, clock, frame,
origin, geometry and phase checks. It is excluded from FPS acceptance and never
changes normal ramp protection. Its later terminal-witness fix retains the real
second support sample instead of only a success counter. The new procedural
hardware scene supplied no eligible route:0 experimental commands,21 verified
ordinary contacts,196 retained full-geometry observations. This is neither a
successful seam crossing nor evidence that the seam is blocked. The terminal
witness change has source tests only. Private `seam-probe-report01.json` SHA256:
`e2d71987b3d547809f7057bcf29b19dbc4ff0e253c51182860d74a3038b80bbf`.

The remaining two performance attempts used the original, hash-checked frozen
controller, not the new probe hooks. Shared input hashes and wrapper functions
load/run/bind match the g13 reference. Valid durations16.370s/12.167s and10/7
verified final-MOVE contacts are retained as rejected observations; both real
game gates independently replay to insufficient duration. No fragments are
stitched. `final-contact-retries-report01.json` SHA256:
`4947de4866fb9c348bdb12b4180e51c144c43ba2f687f1547a0925d008f88c68`.

The second retry records jump=true, passes the low car above its top and
dies near the next high front. That is not evidence of a missing UP gesture.
`e22ff70` adds only an optional test-controller choice: preserve a longer,
explicitly observed static runway after a short jump rather than enter a lane
with a nearer front. Grounding, motion, flight time and subsequent fronts must
be known; absence of a following collider is not advertised as an empty runway.
Default remains off. Replay checks634 retained real scenes with0 default
changes; the option changes one recorded early lane choice. No subsequent
candidate trajectory is simulated or claimed. `jump-runway-replay01.json` SHA256:
`6a8e56319c75a6bb6bd4d0ef519abca7fee00da46418fffb45173fb0090862dd`.

All123 focused Poki tests pass. No engine/runtime/AMR rebuild, driver promotion,
release matrix, push or main merge occurred. Only Y02 was operated. Ordinary
g13, data, sleep, owned modules/plane and processes returned after every trial,
with no new kernel faults. Full paired gameplay, matched memory and pixel
acceptance remain open; no new rendering performance gain is claimed.

## Final-contact baseline and input eligibility evidence

This follow-up reused qualified existing artifacts on Y02 only. No engine,
platform, driver-default, memory-policy, quality, refresh, JIT or isolation
change was made, and no new AMR was built. `ab501fc` adds finite own-data reads
for ground-contact age, duck elapsed time, input-block bits and their thresholds
to the existing read-only observer. Actual-JavaScript fixtures reject accessor
execution, unknown/ill-typed values and game-method invocation; these fields
are observations, not a replacement implementation of the game's abilities.

Independent game03 contact audit verifies34/34 trusted ordered contacts,
including the final MOVE/UP coordinates. A failed down gesture and a successful
down gesture both arrived within one game update frame. Therefore same-frame
delivery alone does not establish the failure cause. Idle inspection of named
input methods found per-update swipe detection and a pending delta overwritten
by each MOVE; ability methods also inspect grounding, cooldown and input masks.
Only method fingerprints were retained in probe receipts, not entire webpage
responses. Inspection did not call these methods or modify the game. Platform
source emits a final MOVE only when the endpoint changed; no unconditional
duplicate MOVE was found.

The next bounded comparison uses the existing guarded final-packet injector:
90ms contact, one full endpoint MOVE bundled with lift. It is trusted physical
input through the production decoder/gesture/Wayland path, not JS/CDP input.
Frozen common controller/observer sources match; wrapper differences are only
cohort/output-root selection and the declared driver synchronization policy.

| Finalcontact01 | g13 conservative | g29 native policy |
| --- | ---: | ---: |
| Admitted uninterrupted game duration |60.146s |33.177s |
| Complete60s window |Yes |No: collision |
| Game updates/s, accepted interval |14.664 |Not submitted |
| KMS completions/s, accepted interval |14.639 |Not submitted |
| KMS interval P95, accepted interval |100.849ms |Not submitted |
| Verified final-MOVE contacts, entire attempt |33/33 |21/21 |

g13 includes12 left,12 right,7 up and2 down contacts. All54 contacts across the
two cohorts have exactly one complete final MOVE. g29's last DOWN still reports
running, but its final MOVE/UP already reports dying; this is not missing-event
evidence. Do not infer the exact collision cause or guaranteed action response
from delivery alone. g13 owner-inclusive PSS+SwapPss edges are571.33/575.36MiB;
including the MiniApp host they are914.90/919.31MiB. These are not peaks or a
same-state cross-driver memory comparison. The older game02 g29 minute cannot
be paired with this changed physical-input configuration.

Replay covers the real phase gate, game/KMS summaries, async memory-edge
validators, PID-birth stability, frozen source hashes and trusted contacts.
`final-contact-report-both.json` SHA256:
`d80ec07a5f1c7f55904667314946c643cf9bfa6e59b7ac4e880ec4488f9852c7`.
Private evidence remains under `poki-bound-phase-20261108`. Replay-validator
hashes are explicitly post-run analysis inputs, not additions to old manifests.

Targeted checks passed112 Poki tests,6 actual patched ANGLE tests,6 sync-switch
tests,2 final-motion JS fixtures and the guarded injector test. Production
evdev/gesture/seat/admission/visibility cases also passed ASan/UBSan. No full
release matrix ran. Both cohorts restored ordinary g13 with data intact, no
new kernel faults or taint changes, owned plane/modules returned and sleep
restored. Final census found no owned browser processes, modules or forwards.
The25% FPS/20% P95, three-round, matched-memory and physical pixel gates remain
open; the next analysis must address late escape decisions and actual input timing rather
than rerunning the same failed route or claiming a driver promotion.

## Current-engine webpage and mixed-WebGL regression

Previous goal turn made progress through54 matched physical game contacts and
explicit exclusion of intrusive CPU-profile data. This follow-up operated only
Y02 and reused the qualified g13/g29 conservative envelopes, with identical
MiniApp properties and engine SHA256
`ff691f204812e24636d5719676f6f78be34b2afd123409c6e8cf67e7e12c4dfe`.
No engine compilation, package generation, driver-default change, barrier
removal, memory-policy change, release, push or main merge occurred.

The local LAN server served only the two existing source fixtures; their bytes
were checked from Y02 before installation. Each driver completed three20s
windows of480-card/96-image decoded dense scrolling and three20s windows of
64-draw WebGL plus Canvas2D. Both fixtures inherently target30Hz; production
resolution, refresh and rendering settings were not changed. No real Poki play,
cloud gaming, CPU profiler, per-frame readback or active PSS sampling occurred
in these windows. Guarded process/mapping checks and memory edges were outside
the active workload; CDP and native KMS queries still have observation overhead.

| Median of three complete local windows | g13 | g29 |
| --- | ---: | ---: |
| Dense JS updates/s |29.749 |29.798 |
| Dense JS interval P95 |34.10ms |34.10ms |
| Dense KMS completions/s |30.071 |30.020 |
| Dense KMS interval P95 |67.127ms |67.124ms |
| Mixed-WebGL JS updates/s |30.046 |30.046 |
| Mixed-WebGL KMS completions/s |30.001 |29.989 |
| Mixed-WebGL KMS interval P95 |50.432ms |33.703ms |
| Mixed-WebGL GPU-process CPU, one-core percentage |130.48% |50.00% |

JS update rate/interval and KMS completion rate/interval each meet the scoped5%
non-regression check for both workloads. Mixed-WebGL KMS P95 is33.17% lower;
the30Hz workload cap means no FPS gain can be inferred. CPU counters cover the
three-second warmup plus measurement edges, not exclusive active instruction
accounting or GPU hardware utilization. The GPU process can exceed100% because
it has multiple threads. Dense GPU-process CPU stayed near38% on both sides.

Both groups retained stable Browser/GPU/Weston/supervisor PID-birth identities
across all six windows. Per-window renderer identities were also checked. Mali
remained scoped to GPU/Weston. All three post-window WebGL readbacks per driver
matched expected RGBA; one additional known pixel in each retained completed
KMS frame matched. This is not full-frame dense-image or optical correctness.
g29 still uses its separately owned cached-heap prerequisite; do not attribute
these observations solely to vendor-library bytes or promote the experimental
allocator/driver package from this local result.

Memory edges varied with page allocation and reclamation. They are neither
equivalent-state real-game PSS+SwapPss nor peaks, and process PSS does not fully
represent kernel cached-heap backing. The game-memory gate remains unaccepted.
The actual-game25% FPS /20% P95 goal and complete60s cohorts are still missing.

Private evidence: `poki-code-cache-20261107/g13-current-regress/`,
`g29-current-regress/`, `local-regression-result.json` and
`current-local-regression-comparison.json` (SHA256
`0ac2726d07c233a67b6ca62c73141da40966055fb5b891a2715d5ebe71d02a56`).
Both cohorts bind identical controller/fixture input hashes and retain full
individual window results. Targeted native-performance tests passed23 cases;
Poki sampler/guidance/input tests passed39. No full release suite ran.

Both sessions passed owned cleanup, with no new kernel faults or taint change,
then restored ordinary `89fe041f...e1ea` with original data hashes unchanged.
The allowlisted HTTP server stopped. Final Y02 census found no browser,
Weston, supervisor, GPU-owner, owned GPU/heap module or ADB forward; taint4096
and asleep backlight state4 matched the expected terminal state. Other devices
were not operated. The full goal remains active; this local gate supports
further validation of the g29 combination, not a default switch or release.

## Ramp versus flat-front physical guidance

This change affects only the automatic physical test driver, not the browser,
ANGLE synchronization, game source, quality, save data or rendering behavior.

- A drivable mesh needs a proven sampled entry, a low accessible start,
  continuous rising heights and matching slope-facing normals. Missing,
  truncated or malformed entry evidence is unknown, never an inferred ramp.
- A high flat roof or box front remains an obstacle from ground level even
  when its prefab name contains `ramp`. A flat roof can support a runner already
  at its height; that does not make its vertical front walkable.
- A ramp cannot hide an independently moving flat-front vehicle just because
  they overlap at one sample. Ramp/front and joined roof spans require finite,
  consistent measured velocities (within0.05 world units/s); unknown velocities
  do not establish a join. Extending beyond the measured ramp also requires a
  proven exit and the existing bounded edge uncertainty.
- Added failures before the fix for missing entry evidence and for a moving
  front/roof being incorrectly treated as protected by a static ramp. Added the
  actual Y02 six-point fire-truck slope and corresponding1.9-high flat-front
  cases, plus unknown-motion and unmeasured-exit regressions.
- `python3 -m unittest discover -s chromium/tests -p 'test_poki*.py'`:36 pass.
  Offline replay covered93 recorded failure frames from both frozen air cohorts;
  renaming mesh/ramp vehicles preserved all93 action-direction decisions.
  There were36 accessible-ramp and43 unknown/unreachable mesh observations;
  these repeated observations are not79 distinct vehicles or live passes.
- The separate g29 tutorial ground-ray query returned no hits at nine normal
  running locations. Absence of those ray hits is not a supported pit detector;
  no such speculative rule was added.

The subsequent bounded physical runs below exercised this guidance on Y02.
They do not imply a release, driver promotion, default synchronization change
or60s performance acceptance.

## Prospective contact observations and profiler confound

Only Y02 was operated. Existing source-qualified cache-off envelopes were reused;
no engine rebuild, new package, release, source rendering-policy change or other
device operation occurred. Ordinary remains g13 plus its conservative barrier.
Private evidence is under `poki-code-cache-20261107/` in the new
`g13-current-profile`, `g13-current-shape`, `g29-current-shape` cohorts and
`shape-input-summary.json`. Earlier evidence is not relabelled or overwritten.

`PokiInputSampler` adds passive capture listeners in the original game frame.
It records only bounded touch metadata (trust, coordinates, timestamps, frame,
movement state and canvas target), not text, responses or game assets. It never
prevents default, dispatches page input or sets game state. Close removes its
listeners before releasing the remote group; original App/runner/canvas identity
and visibility are required. Actual JavaScript tests cover final-position
capture, cancellation, invalid contacts, bounded overflow, target replacement
and listener cleanup, including group release when explicit close fails.

The controller now records guarded native packet windows and action-call costs.
The normal-window memory-edge observation runs as one bounded worker task;
guidance continues until the result is ready, then checks freshness and starts
the window. The worker is joined before session cleanup. This removes a known
synchronous control pause, not a browser optimization or a claim that smaps
observation is free. Pre/post memory snapshots remain non-atomic observations.

| Cohort/round | Normal-running duration | Game gestures matched to canvas | Normal start/end dispatch P95 |
| --- | ---: | ---: | ---: |
| g29 shape1 |41.38s |20/20 |78.0ms (24 events) |
| g13 shape1 |12.57s |9/9 |58.8ms (only4 events) |
| g13 shape2, warm |48.36s |22/22 |90.2ms (44 events) |
| g13 shape3, warm |6.61s |3/3 |79.9ms (6 events) |

All54 action directions and final coordinates matched complete trusted touch
contacts, with no CANCEL, invalid contact or observer-ring overflow. Both
cohorts exercised left/right/jump/duck. This is a finite set, not proof that all
user swipes work. DOM dispatch age is not hardware input-to-presentation latency.
The last g29 contact's DOWN was dispatched after the game had entered collision
state10; it arrived, but too late. Seven contacts in the aggregate began/ended
on the same App frame (including tutorial/transition input). Do not infer that
all same-frame contacts are lost or fix this by indiscriminately lengthening
gestures. g29's post-onboarding warm restart was not verified; it stopped rather
than repeatedly tapping unknown UI. g13 completed two verified warm restarts.

The independent CPU-profile cohort is excluded from all speed comparisons. It
requested20s but ended at a collision after9.66s of host observation; its profile
spans13.56s and the first sample delta alone is3.833s. A concurrent sampler RPC
took3.885s while its JavaScript body reported13.4ms; V8 labels most of this trace
`(program)`. Profiler initialization/collection is a confound, not evidence that
ordinary gameplay has a four-second driver stall. The separate synchronous
memory edge took0.663s and does not explain the whole gap. No native/JSC/GPU
cause or memory-policy change is justified by this profile. Any further CPU
profile must explicitly time setup and isolate it before active gameplay.

The unequal routes/durations and memory-edge states do not pass FPS, P95 or
PSS+SwapPss gates. No60s window was accepted and no barrier was removed. Focused
tests passed:39 Poki,6 sync-switch,6 actual legacy-barrier,5 sync-policy,
5 input-trace,6 native-resource (including ASan/UBSan),1 owned-overrun watchdog;
actual patched Wayland clock/cancel source fixtures also passed. A unittest
discovery invocation of the standalone clock script ran zero tests; only its
subsequent direct runner result is counted. No full release matrix was run.

A single read-only state-metadata query in g13's second round found explicit
flying/jump constants but no numeric movement-state enum. This is not proof
that state3 may be admitted; the phase gate is unchanged. The g29 equivalent
query was refused by the session check after shutdown, before any evaluation.
All three new cohorts passed owned cleanup and original-data preservation,
then restored the exact ordinary `89fe041f...e1ea` envelope. Final live census:
no browser/Weston/supervisor/GPU-owner process, owned GPU/heap module or ADB
forward; kernel taint remains4096 and backlight power is4 (asleep). The full
performance objective remains active and unachieved.

## Scope and status

This batch adds bounded, opt-in ANGLE measurements, fixes one confirmed host
subscription retention path, and tests an independently pinned Mali candidate.
It does **not** establish a safe draw-barrier optimization or a game FPS gain.
The ordinary g13 profile and its conservative WebGL barriers remain unchanged.
No kernel, boot image, device tree, system library, resolution, refresh rate,
JIT, site-isolation or runtime memory-policy change was made.

## Implemented

- ANGLE `0002-opt-in-webgl-sync-timing.patch` measures state preparation,
  native draw calls and existing memory barriers per Context. It retains the
  previous draw arguments, error paths, barrier ordering and attribute restore.
  Disabled timing performs no clock reads or diagnostic reporting. Enabled
  timing emits a bounded summary every two seconds, not per-draw file IO.
- Package, JSAPI, supervisor and browser admission require an explicit bounded
  diagnostic session for `penWebglSyncTiming`. Ordinary packages reject the
  marker and ANGLE feature overrides that could enable it, including wildcards.
- `BrowserHostInputState::Observer` now detaches cancelled/replaced callbacks
  from queued entries. Captured page/looper owners are released outside both
  locks. Queued reads/replies remain cancelled no-ops. Weak-owner regression
  tests reproduced retention before the fix and pass after it.
- An isolated g29p1 native-stage builder binds vendor bytes, upstream notices,
  project helper sources, toolchain, compile/link inputs and output hashes.
  Its manifest explicitly forbids ordinary packaging. Normal GPU staging copies
  only the canonical normal-profile license files, not candidate subdirectories.

## Y02 evidence

Only Y02 was operated in this batch; Y07 and Orange acceptance is pending.
Raw device evidence is outside Git under:

`/srv/chromium-build/chromium-pen/acceptance/poki-fix-20261107/`

- The diagnostic game run produced 14 timing summaries and 11,278 draw calls,
  with zero timing clock errors. Across this **mixed loading/game/hidden**
  sample, barrier calls took 5.463 seconds, native draws 2.370 seconds and state
  preparation 0.0255 seconds. Barrier time is about 69.5% of these three
  instrumented call-time totals, **not** 69.5% of total CPU/GPU execution.
- The final summary spans a long hidden interval. It is excluded from active
  FPS/latency claims; this capture is attribution evidence, not a three-run
  performance gate or a valid continuous-game benchmark.
- The g29p1 GLES candidate, from JeffyCN/mirrors revision
  `bf621d15f009509557d6b28f81427651695cac20`, failed its first native gate:
  exit 11, `gbm_create_device failed`. No browser acceptance, EGL/shader/scanout
  success, or kernel ABI root cause is implied. Do not repeat the same failed
  input or promote it without a justified compatibility change.
- The candidate was used only in an isolated probe process, against the current
  KO. No system library or browser driver was replaced. The page's lifecycle
  resume command completed; later inspection found it hidden, so no resumed
  foreground-performance claim is made.
- The diagnostic session was stopped through normal Home navigation. All owned
  browser processes exited, the owned plane had null CRTC/FB 0, owned modules
  were absent, the CDP forward was removed, and temporary helpers were removed.
- The new ordinary AMR was installed with data-file hashes unchanged. Diagnostic
  capture/timing are off, touch remains enabled and the session deadline is 0.
  AMR SHA256:
  `4a66242c8dac65634725d4e9a8666ffa4b74fda54620dd9ed5bce0346af76f37`.
- Ten ordinary, physically launched start/Home cycles passed. Every cycle
  reached actual GPU presentation and released owned processes/modules/plane
  after Home. First-presentation observation took 3.48-3.95 seconds. The same
  host's PSS plus SwapPss after each exit stayed within 329,579-330,271 KiB;
  FD counts stayed at 75-76. Two bridge backing objects already existed at the
  start and did not multiply. This does not certify update-time `dlclose` or
  attribute all MiniApp memory to Chromium.
- Thirty native local address-keyboard open/cancel cycles passed using the
  configured physical touch path. Each had exactly one observed open and one
  cancel, without navigation or entered text. Sampled host FD counts stayed 75;
  the final post-Home sample was 76. PSS plus SwapPss did not grow monotonically.
  This is not official-IME/composition acceptance or evidence of a quantified
  heap reduction caused by this patch. All owned resources were released and
  the display was returned to sleep after testing.
- These cycles used the first ordinary envelope. The final envelope only adds
  the new candidate-test registration to its source contract; engine and JSAPI
  bytes are unchanged. Final installation checks revalidate source admission,
  installed executable/bridge identity and preservation of user data.
- The final installed envelope also passed the ordinary preserving launcher
  smoke: actual MiniApp launch-button touch, first native presentation, physical
  address-keyboard opening/cancellation, orderly Home, plane/module release,
  and launcher return. Diagnostic capture remained disabled. The actor retained
  a small private user-data backup, not a copy of the engine/runtime.

## Build and tests

- Official incremental production-engine build completed with six compile jobs,
  one linker, pinned Chromium revision
  `d3091a1912a6669eb7bf4afac17352c9c314b04d` and ANGLE revision
  `bad2d7da013177e1ef19675ea123f26e0041db3a`.
- Patch replay, generated ANGLE feature consistency, 12 actual draw methods,
  their 19 native call sites and MultiDraw/error branches passed focused tests.
  Timing and draw tests also passed ASan/UBSan instrumentation.
- Package-admission fixtures (27), host-input fixtures (4), candidate staging
  fixtures (2), license profiles (17), GPU staging (11), and helper binding (15)
  passed focused checks. Candidate staging tests are registered in `npm test`.
- Engine, JSAPI, normal g13 helpers, runtime and both AMRs were rebuilt. ARM64
  ABI, dependency closure, license audit, source-bound launch admission and
  installed JSAPI relocation checks passed. The new runtime contains 88 ELF
  inputs; production dependency inspection found no Content Shell/test target.
- Full `npm test` completed successfully, including shell syntax, shared native
  ASan/UBSan and standalone-source checks. After completion, the only runner
  change registered `test_mali_candidate.py`; those two tests were rerun and
  shell syntax rechecked. The entire long suite was not rerun a second time for
  that registration-only change. Source tests do not certify hardware FPS.

## Remaining work and promotion gates

1. Isolate the expensive game sequence into a deterministic WebGL2 reproducer
   preserving UBO/bone-texture updates, instancing and resource lifetimes.
   Measure overhead separately from ordinary performance. Do not delete or
   periodically skip barriers based only on the timing ratio.
2. Investigate the rejected candidate's GBM/platform compatibility using public
   API and source evidence. Do not infer that replacing the KO is the solution;
   do not disassemble/decompile the proprietary binary contrary to its terms.
3. The ten start/Home and thirty local-keyboard cancellation cycles now pass.
   Extend coverage to official textarea/global IME, actual text/composition,
   and before/after allocator attribution. The weak-owner fix does not explain
   or prove removal of all host heap growth.
4. Run the four separate engine/driver combinations only after their individual
   correctness gates. Each valid game phase needs three 60-second runs; result,
   hidden, loading or failed samples are not continuous-game measurements.
5. Promote only after actual-game FPS improves at least 25%, P95 improves 20%,
   and other workloads stay within the approved 5% regression limits, with no
   new GPU fault, pixel error, premature reuse or resource leak. These goals
   have **not** been achieved or claimed by this batch.

No automatic Git push or server publication was performed. The worktree contains
extensive inherited changes; do not stage them wholesale as this batch's work.

## Follow-up: resource streaming and g29 GBM diagnosis (2026-11-07)

This follow-up keeps the ordinary g13 driver and conservative per-draw barrier.
No narrower synchronization candidate has been proven safe or promoted. The
reserved `candidate` diagnostic preset therefore rejects rather than enabling
an unqualified implementation. Baseline diagnostics force the same workaround
independently of the selected driver; ordinary packages reject experiment and
timing flags.

Two scoped commits contain files that were clean at batch start:

- `a2dc0d9`: continuous resource-streaming/presentation regression fixtures and
  uninterrupted, session-bound performance-window validation.
- `90a4f87`: complete RGBA probe validation, symbol-origin/errno diagnostics and
  probe failure-path ownership tests.

Diagnostic admission and isolated-data integration touch files with inherited
changes and remain uncommitted; they must not be swept into an unrelated commit.
Private raw evidence is under
`/srv/chromium-build/chromium-pen/acceptance/poki-next-20261107/`.

### Deterministic Y02 results

The existing WebGL2 fixture now has separate correctness and no-readback
performance modes. It covers texture and UBO updates, normal/instanced draws,
buffer orphaning, deletion/recreation, a forced Context loss/restore in the
correctness mode, resource stamps, and frame-number color bands. The missing
viewport meta tag in the first trial was fixed; that first mismatched-geometry
result is retained as invalid evidence, not counted as a browser pixel failure.

Three corrected correctness runs each verified 1,767,168 pixels over eight
frames and one Context restore. Each also checked 192 sample points in retained,
completed DRM buffers with zero mismatches. This is buffer evidence, not optical
proof of physical scanout correctness.

Three 20-second local baseline windows, without readback or ANGLE timing, had
completed KMS commit rates of 19.28, 19.28 and 19.10 fps, with P95 intervals near
67.2 ms. These diagnostic local-workload numbers are not real-game improvement
or uninstrumented ordinary-package performance. Automatic game attempts did not
produce a valid uninterrupted 60-second running window: loading, tutorial,
hidden and result phases are excluded rather than concatenated. A user-assisted
read-only capture was then performed, without game touch injection. Its strict
`moveState == 2` classifier rejected intervals of 44.30, 12.00 and 16.79 seconds.
Subsequent observation showed the same run continuing after transient state 10;
these rejections cannot be called three game endings. The classifier needs a
verified game-phase model before another 60-second performance gate. Do not
retroactively stitch these pieces together or claim a valid 60-second result.

During manual play the user reported intermittent unresponsive swipes. The
bounded Weston DOWN/UP log contains 96 delivered events: source-to-delivery
median 8.077 ms, P95 21.221 ms, maximum 24.5 ms, with no logged CANCEL in that
bounded set. This does not cover every MOVE, prove delivery to Blink, or measure
input-to-photon latency. The visible game reported roughly 12-14 fps in point
observations; those are not a valid full-window average. A separate comprehensive
20-second input trace overflowed its buffer and was rejected, not analyzed as
complete evidence. Touch reliability remains unresolved; inspect the Chromium
input/renderer/game path with a lower-volume bounded trace next. No website
input semantics, game state, touch thresholds or GPU synchronization was changed
to hide the symptom.

### g29 rejection has a concrete allocator dependency

The strengthened probe passes with the pinned g13 driver. The unchanged g29
vendor blob was tested once with the updated diagnostics and syscall tracing,
against the same KO. Opening `/dev/dri/card0` and `DRM_IOCTL_GET_CAP` succeeded.
The next opens of `/dev/dma_heap/system-uncached`, `/dev/dma_heap/system` and
`/dev/dma_heap/protected` failed with `ENOENT`; GBM returned null with errno 2.
There was no `/dev/mali0` open at this failure stage. The linked GBM wrapper and
EGL vendor origins were identified; this does not demonstrate a kbase ABI fault.

The matching reviewed kernel kit has `CONFIG_DMABUF_HEAPS` disabled. Its heap
core is a bool, and existing providers require the core and supporting helpers;
a provider-only module cannot supply it. A removable core/exporter port needs
explicit open-FD/VMA/DMA-BUF ownership, worker and shrinker shutdown, allocation
limits, cache/SG handling and reliable export evidence. It is not implemented or
safe to represent as a simple Kconfig change. No fake heap node, mixed EGL/GBM
stack, system-library modification or kernel/boot/DT write was used. g29 remains
rejected; g13 remains the ordinary pin.

### Build and source checks

The engine, JSAPI, GPU helpers, runtime and ordinary/diagnostic envelopes were
rebuilt from the fixed revisions with six compile jobs and one linker. Engine
SHA256 is `0392afa1c768968d5ed8724eae1a5e1de9be586a990fe91cba9c6bbe7b51d691`;
JSAPI SHA256 is `0372f8704f503430fbf461bb5b4cbf852c1c30481f7cb236955ce150bfa0f7ac`.
The new runtime has 88 ELF inputs. Source replay, production dependency graph,
ABI, license, runtime closure, source-bound AMR admission and installed-JSAPI
relocation checks pass. Full `npm test` passes; subsequent focused package,
display, diagnostic-policy and streaming tests were rerun after their additions.
The probe tests also pass GCC/Clang and ASan/UBSan.

Only Y02 has device evidence in this follow-up. Y07 and Orange are pending.
Neither the 25% actual-game FPS gain nor the 20% P95 improvement has been
demonstrated. No server publication or automatic push was performed.

The user-assisted diagnostic session was stopped normally. Owned browser,
Weston and GPU-owner processes, plane, modules, forwarding and temporary helpers
were released. Only its isolated lab directory was retired; original user-data
file hashes matched the pre-install snapshot. The current-source ordinary AMR
was then admitted and installed preserving data, with capture/timing/experiment
off and touch on (no deadline). Its SHA256 is
`6c728aa7da4c09030e0527174f6ce86726736257ba2c0e24d479ea9ac7249dab`.
Installed JSAPI code/data/symbol preservation also passed. Ordinary installation
is not touch-reliability or game-performance acceptance.

## Dev follow-up: final touch motion and measurement isolation (2026-11-07)

Routine work now stays on `dev`. This follow-up did not build an engine, package,
install, push or run the full release suite. Y02, Y07 and Orange were online;
device checks were read-only and no browser was started by this follow-up.
The installed ordinary package does not contain these new source changes.

### Confirmed final-motion loss

The evdev decoder used the last delivered position when ending a contact. If
new X/Y values precede TRACKING_ID=-1 in the same SYN_REPORT, the final movement
was lost. Independently, the gesture bridge discarded the position of a
`just_up` contact and emitted UP at its old position; Wayland UP itself has no
coordinates. A short swipe could therefore lose a material part of its travel.
This is a reproducible source defect, not proof that every reported missed game
gesture had that cause.

The decoder now retains one bounded retirement snapshot per slot, taken before
retirement/replacement and cleared on report, cancel and resync. Only positions
of an actually delivered contact qualify; post-retirement coordinate noise is
not incorporated. Final positions pass the existing authority filter. The
gesture bridge emits a changed final position as MOVE before UP, preserving
contact identity and order without extra delay or fabricated interpolation.

The real evdev -> gesture regression fails with the pre-fix gesture bridge and
passes after correction. Coverage includes same-packet motion/lift, noise after
lift, slot replacement, direct adapter release, four rotations and final-motion
authority rejection. The focused `test_evdev_seat.sh` ASan/UBSan checks also
pass, including existing system-edge, replay, cancellation, resync, readiness
and visibility tests. Device behavior remains unverified until a later targeted
trial; no touch sensitivity, toolbar gesture threshold or website logic changed.

### Low frame rate remains a separate issue

Offline analysis of the three earlier manual fragments gives completed KMS
rates 14.08, 16.20 and 15.79 fps. The longest 44.3-second fragment has a 117.5 ms
presentation-interval P95. Its sampled game update time has median 24.3 ms and
P95 57.7 ms; render-call time median 16.6 ms. Those are overlapping, differently
sampled observations, not additive CPU/GPU accounting or accepted 60-second
performance gates. They show that the investigation must include game/renderer
work as well as the expensive g13 barrier. The pinned Linux input-router config
does not enable Android's touch ACK timeout, so the desktop timeout constant
alone cannot explain the missed swipes. No barrier was removed or narrowed.

The resource fixture previously requested `preserveDrawingBuffer=true` even in
its no-readback performance mode. Performance now requests false, matching the
observed game, and records/verifies actual context attributes. Readback modes
still retain the buffer. The old local 19 fps samples remain valid evidence for
their original configuration, not results of this changed configuration.

Input investigation now has an isolated 2-second `PipelineTrace(touch_input=True)`
window with only input/latency categories, an 8 MiB cap, explicit tick/deadline
validation, no GPU draw/task/paint categories and strict loss rejection. Early
trace close also releases the returned stream instead of only issuing end.
Ten fixture-orchestration cases and five focused trace tests passed; those
source checks do not prove that a new device trace will fit or establish actual
input-to-presentation latency. Main-thread/GPU attribution and a safe narrower
sync boundary remain next work, not completed fixes.

## Active-goal follow-up: GPU attribution and native GBM compatibility

Date: 2026-11-07. All changes remain on `dev`. No release, main merge, push,
AMR packaging/installation, engine Ninja build or full release suite occurred.
Private evidence is in
`/srv/chromium-build/chromium-pen/acceptance/poki-dev-20261107/`.

### Live Y02 observations without a browser restart

Y02 already had a user-started GPU browser session. A separate read-only
60-second resource census took twelve five-second samples. Per-process median
CPU was approximately 107% of one core for GPU, 62% for Renderer, 5% for Browser
and 6% for Weston. This is CPU consumed by those processes, not hardware GPU
utilization. Median Renderer PSS+SwapPss was about 419 MiB, GPU about 92 MiB;
minimum system MemAvailable was 91.8 MiB. Each census took up to 695 ms, so these
are attribution observations, not a low-overhead FPS benchmark or proof of a
particular foreground game phase.

A separate eleven-second read-only thread census showed approximately 66% of
one core on the GPU main thread, 31% on `mali-cmar-backe`, 45% on Renderer main
and 6% on Viz compositor. No sampled thread's major-fault counter increased in
that short window. This does not rule out swapping or memory-related pauses
outside the window, nor establish the proprietary worker's internal function.

Two separate intrusive eight-second stack observations used the same live GPU
PID/birth, native browser session/parent, installed-file hashes and code mapping
checks. They were not mixed with FPS measurements. The first main-image sample
had 160 observations, including 109 stacks in normal/instanced draw paths. Its
total observed thread-stop time was 47.0 ms. The second sampled ANGLE text,
verified byte-identical between the symbol-bearing and installed stripped
images, and stopped the thread for 48.1 ms total. It recovered ANGLE entry-point
callers but often missed the backend caller through frameless vendor code.
These stack counts are not exclusive CPU percentages or draw/barrier timing.
No proprietary binary was modified or disassembled.

The existing sampler now explicitly supports GPU role and both application
slots, with distinct wire versions; GPU samples cannot silently masquerade as
Renderer samples. An optional, separately labeled AArch64 link-register field
retains only addresses in the selected, verified code image. It is not inserted
into the unwound stack or called a guaranteed ancestor. Its source validation
is covered, but the live session exited orderly (`host_stop`) before this new
link-register mode could run; no browser restart was attempted. Both completed
trials removed their helpers and verified TracerPid=0 and a runnable/non-stopped
target afterward. The unexecuted link trial had not deployed a helper.

### Confirmed shim defect blocking the newer driver

Y07 has genuine system/system-uncached DMA heaps and an already present system
Mali driver. One offscreen native g13/g29 control on that device showed:

- g13 passed the known-RGBA, DMA-BUF/map and framebuffer-registration gate.
- g29 reached EGL 1.5/GLES 3.2 and passed drawing, then failed export because our
  shim searched only legacy `gbm_bo_get_fd_per_plane`. The pinned g29 public ELF
  symbols include the standard `gbm_bo_get_fd_for_plane` and modifiers2 APIs.

The shim now prefers those native standard APIs and falls back to old names
only when the loaded Mali library lacks them. Native flags, plane arguments,
failure return values and errno are preserved; a native allocation/export
failure does not trigger an ABI-changing fallback. Resolution uses pthread_once
and an RTLD_NOLOAD handle for the already loaded `libmali.so.1`, never an
unrelated same-named Mesa function or a newly loaded external fallback.

Actual dynamic-loader tests compile the production shim with fake legacy,
modern, modern-failing and missing APIs, plus a foreign GBM interposer that
aborts if called. Sixteen concurrent first users exercise each case. All eight
normal/sanitized matrix executions pass. Fresh g13 helpers and a fresh pinned
g29 experimental native stage were built; ARM64 ABI and source/build input
verification pass. The fresh g29 stage remains `normal_package_allowed=false`.

A second Y07 offscreen control with the corrected shim passed for **both g13
and g29**, including the known pixel pattern, linear export, CPU mapping and
AddFB2/RmFB registration. No plane was committed. Continuous kernel-log checks
showed no new GPU fault; boot, module listing and taint were unchanged. No KO
was loaded/unloaded; the borrowed system driver remained present, and the
temporary stages/caches were removed. The nonfatal missing `large_page_conf`
parameter warning remains recorded; this small probe does not dismiss possible
ABI or lifetime issues under a full browser workload.

Y02 still lacks DMA heaps; this shim fix does not solve that independent
allocator prerequisite. Orange was read-only queried, not probed with g29.
No ordinary driver pin, browser installation or synchronization policy changed.

### Focused checks and remaining acceptance

Nine thread-sampler tests, seven libc-attribution compatibility tests, the GBM
loader/sanitizer matrix and all five Mali-license input tests passed (the latter
with an explicitly supplied verified stage). No full npm/release matrix ran.

The next attribution step is the pending ANGLE link-register capture in a live
session, not repeating the already rejected Y02 g29 heap input. g29 also still
needs independent Chromium/WebGL/presentation/lifetime acceptance on Y07 before
any performance comparison or per-SKU promotion. The original Y02 game goal,
25% FPS/20% P95 targets, unchanged-quality constraints and regression limits all
remain active and **unproven**. A native driver gate is not their replacement.

## Focused final-motion device trial (2026-11-07)

One cumulative diagnostic envelope was built for the agreed active goal; this
is not a release or the full device matrix. Only Y02 was operated. The engine,
g13 driver, KO, media and rendering policies were unchanged. The platform was
rebuilt with the final-motion correction, and the normal g13 helper stage was
rebuilt with the native-first GBM API correction. Assembly verified the pinned
patches/overlay, 88 ELF inputs, ABI and dependency closure. Both diagnostic and
ordinary restoration envelopes passed current-source launch admission before
installation. Private evidence is under:

`/srv/chromium-build/chromium-pen/acceptance/poki-sync-dev-20261107/`

### End-to-end input result

The guarded diagnostic injector now has a `swipe-final-guarded` mode. It sends
DOWN with one SYN_REPORT and the final position plus TRACKING_ID=-1 with a
second SYN_REPORT, without an intermediate movement report. It retains axis,
no-held-contact, current-session and host-input-authority checks, and attempts
UP on failure/signals. This mode is diagnostic only, not browser gesture policy.

On the opt-in local `rotation-seat.html?touch_final=1` fixture, Chromium received:

- trusted touchstart at (350,100), contact 1;
- trusted touchmove at (470,100), contact 1;
- trusted touchend at (470,100), contact 1.

MOVE and UP had the same event timestamp, as expected for the final packet.
There was no CANCEL, duplicate DOWN or lost final displacement. A separate
ordinary guarded swipe delivered its intermediate/final MOVE and UP with a new
contact ID. The fixture does not scroll and records at most 64 events. These
are actual evdev -> Weston -> Chromium/Blink results, not only a model test or
evidence that every game gesture is now reliable. The injector sanitizer test
and the two fixture orchestration tests passed.

The first launcher attempt used the wrong snapshot-helper CLI and stopped
before browser launch; the current-source primary snapshot helper was then
compiled and used. A later readiness check found the normal homepage instead
of assuming the package's test URL had already navigated; the actor explicitly
navigated only its isolated lab tab to the owned local fixture. Both failures
remain recorded privately and are not successful input samples.

### Rendering attribution and remaining limits

The corrected no-readback resource fixture used actual
`preserveDrawingBuffer=false`, 936x236 and 64 draws per submitted frame. One
20-second diagnostic window completed 383 KMS commits over 19.607 seconds:
19.534 commits/s, interval P95 67.198 ms. This confirms the low-rate local
baseline persists; it is not a game FPS gain or a comparison against the old
preserved-buffer fixture. No pixel-readback correctness claim is made for this
performance mode.

The isolated lab tab then loaded the real Talking Tom 3D tutorial at 936x280
after website fullscreen. No game state, shader, quality or website input code
was changed. A fresh, source-bound GPU sampler captured 160 observations over
7.955 seconds, with 49.173 ms total observed thread-stop time. Native session,
PID/birth/parent, executable and ANGLE text hashes/mappings were verified.
TracerPid returned to zero and the runnable process was retained after sampling.

105 observations included GL_DrawElements and 18 included GL_DrawArrays;
these inclusive counts overlap and are not exclusive CPU percentages. The
architectural LR observations did not recover the missing draw/barrier backend
callsite through vendor frames. Thus this experiment does not identify a safe
barrier grouping boundary. Do not repeat the same sampler input as if it could
resolve that limitation, remove the conservative barrier, or call this tutorial
observation an accepted 60-second running-game performance window.

The trial exited normally through Home. Owned processes, plane, modules,
forwarding and temporary device helpers were released, the isolated lab data
was removed, and original user-data file hashes matched the pre-install
snapshot. The local fixture server stopped and the display returned to sleep.
The qualified ordinary envelope was restored preserving data, with diagnostics,
capture and experiments off, touch enabled and no session deadline. Its SHA256
is `39e87b8f8e35a691527469f1a3f9c0041ad44e24e7c6aaa24441dd0217bd1106`.
Installed engine/manifest and JSAPI code/data/symbol identity checks passed;
restoration itself is not an additional ordinary performance acceptance run.
No release, version bump, main merge, Git push or full npm/device matrix ran.

The next rendering work needs a causally discriminating resource/synchronization
reproducer, or a separately qualified driver candidate; more unstructured stack
sampling is not a substitute. The final-motion fix now has device evidence,
but the 25% real-game FPS and 20% P95 improvement goals remain **unproven**.

## Removable allocator prerequisite and Y02 g29 native gate (2026-11-07)

Previous goal turn: **progress**, through the final-motion device evidence and
the now-completed LR sampling limitation. This continuation changes the next
available driver action rather than repeating that sampling.

The fixed upstream inventory has only one g13 ARM64 G52 variant. The newer
fixed g29 revision has GLES, OpenCL and combined variants; changing from GLES
to combined does not itself remove the measured missing-heap prerequisite.
No unreviewed driver was downloaded/promoted and no proprietary code was
modified or disassembled. Pinned tree/platform metadata is retained privately.

### New source-only experiment

`chromium/kernel-experiments/dma-heap/` implements a removable **real cached**
system DMA heap, not a fake node, ioctl interposer or permanent kernel change.
It supplies only `/dev/dma_heap/system`, not uncached/protected/contiguous heaps.
It is absent from normal staging, the GPU owner and AMRs; g13 remains pinned.
The design retains GPL source attribution, uses zeroed pages, per-attachment
SG/DMA mapping, full/partial CPU sync, mmap/vmap and module/file ownership.
There are no persistent pools/workers. Per-buffer/total allocation limits are
64/128 MiB; these are bounded allocator admission, not browser memory tuning.

Y02's matching stock Image and live function anchors prove all 35 compiled
imports are actual exports. Recorded callback offsets agree with the matching
kernel header; compile-time checks cover CPU access, partial access, mmap,
vmap/vunmap, private data and reservation offsets. A fresh original-config
Arm GNU 10.3.1 build reproduces normal module scaffold/relocation geometry and
unmodified `5.10.160 SMP mod_unload aarch64` vermagic. No CRC/metadata rewrite,
new kernel export, boot/DT write or system-library replacement is used.

Host normal and ASan/UBSan tests execute actual allocator/ioctl/mmap/vmap bodies
with controlled kernel effects: all metadata/page/export allocation failures,
interruption, output EFAULT and FD reservation release, invalid size/flags,
budget exhaustion/concurrent charging, mapping bounds/failure and retained
mapping quarantine. These are resource-transaction tests, not kernel or DMA
hardware sanitizer acceptance. The two focused tests are registered in npm;
the full suite was not run. The initial kernel `current` macro collision was
corrected and regression-covered. Host Clang's sanitizer runtime was unavailable;
the final normal/ASan/UBSan checks use configured `cc` (GCC), not a claimed Clang
sanitizer pass.

### Actual Y02 allocator qualification

The latest tested v4 module SHA256 is
`0c77a264547142c4f6a9f34df7b7976c02a605be7abefd1967b2309549e0cf98`.
Source/build/export/actor receipts are private under
`/srv/chromium-build/chromium-pen/acceptance/poki-sync-boundary-20261107/`.
Subsequent source documentation/notices are not retroactively added to those
immutable build inventories; future use must rebuild/rebind current inputs.

- Kernel-published node identity matched the registered misc device, not a
  manually created node. Eight zeroing/pattern and offset-mapping rounds and
  sixteen read-only output-EFAULT ioctl rounds passed with no FD/charge leak.
- DRM PRIME import, re-export and known CPU pattern checks passed, along with
  AddFB2/RmFB registration. No plane was committed and no display mode changed.
- Unload was refused in four real states: heap+buffer FDs, buffer FD+mapping,
  mapping-only, and child-process mapping-only. After the last mapping exited,
  charged bytes and module references became zero and normal unload succeeded.
- The first hold transport was rejected by the device's PTY-only adbd before
  its helper ran. The corrected PTY actor passed; the failure receipt remains.
- No new heap/kernel warning was observed; boot, module listing, display sleep
  and existing taint were restored/unchanged. Only Y02 was operated.

### g29 blocker removed at the native boundary

A separate component trial first passed the ordinary source-bound g13 owner
and its native probe, then temporarily added the qualified allocator and ran
the unchanged pinned g29 GLES binary with the corrected native-first shim.
g29 now passes EGL 1.5/GLES 3.2, known RGBA/shader output, linear DMA-BUF export,
CPU mapping and framebuffer registration on **Y02**. Previously GBM failed
before opening Mali because no real heap existed. The nonfatal missing
`large_page_conf` parameter warning remains; it is not dismissed as broad ABI
acceptance. This is not Chromium/game compatibility or a measured FPS gain.

The initial component-control attempt encountered a non-executable installed
probe: package assets remain 0644 until MiniApp preparation. It stopped and
released its modules before g29 ran. The corrected test used a separate,
hash-verified private component root with an executable probe; it did **not**
chmod/repair the installed package or bypass an AMR launch gate.

The native owner returned normally, every owned GPU/heap module and temporary
file was removed, the independent guard saw no new GPU fault, and boot/display
state were unchanged. No browser/AMR was launched, packaged or installed this
continuation; user tabs/Cookies were not used. No engine build, full release
matrix, push or publication ran.

The next useful action is an explicitly admitted g29+allocator diagnostic
browser cohort with ownership and cleanup integrated, keeping the same engine
and conservative barrier for the driver-only A/B. Do not overwrite the g13
stage, mix vendor implementations, silently add this KO to the normal runtime,
or treat this native pass as the original game-performance goal. Actual-game
25% FPS / 20% P95 and regression gates remain **unproven**.

The source-only module, notices and focused host/native probe sources are
committed locally on `dev` as `2ab03c4`. Mixed inherited documentation/test-runner
changes were not swept into that commit. No push or release was performed.

## Source-bound browser g29/g13 local A/B (2026-11-07)

The active goal remains actual-game stutter improvement, not merely a working
driver probe. Routine changes stay on `dev`; this continuation does not release,
push, merge main or run the full release/device matrix.

An explicit `g29p1-gles-browser-experiment-v1` runtime/package admission path now
binds the fixed candidate, original license bytes, helper sources, toolchain and
payload. It requires capture, input, isolated diagnostic data, a bounded session
and the conservative `baseline` sync preset. Ordinary packages still reject the
candidate. It does not add allocator auto-loading or promote the driver.

The native marker reader previously used a 16-byte buffer, rejecting the longer
experiment marker before Mali initialization. Its buffer now supports bounded
64-byte exact markers, preserving regular-file, permission, no-follow and exact
content checks. Actual native IO tests cover old/long markers, mismatches,
writable files, symlinks and excessive lengths under ASan/UBSan. The runtime and
source-bound envelopes were rebuilt after this correction; stale envelopes were
not reused or relabeled.

Private evidence is under:
`/srv/chromium-build/chromium-pen/acceptance/poki-g29-browser-20261107/`.
`local-ab-result.json` is the aggregate; raw receipts remain outside Git.

### Controlled local results

Both cohorts use the same engine SHA256
`0392afa1c768968d5ed8724eae1a5e1de9be586a990fe91cba9c6bbe7b51d691`,
the same platform/supervisor and the same temporary cached-heap prerequisite.
Both explicitly force the existing per-draw barrier; timing instrumentation is
off. No draw barrier, resolution, refresh, memory policy or website was changed.
The fixed fixture runs at 936x236 with the existing 44px native toolbar.

| Y02 local workload | g13 | g29 |
| --- | --- | --- |
| Completed KMS commits/s, three 20s windows | 19.38 / 19.37 / 18.87 | 29.90 / 29.92 / 30.12 |
| Interval P95, corresponding windows (ms) | 67.23 / 67.25 / 67.26 | 50.42 / 50.44 / 50.42 |
| Median rate change | baseline | +54.48% |
| Median P95 improvement | baseline | 25.02% |

Both cohorts passed the deterministic resource-streaming correctness run,
including Context restoration and 192 known RGBA points in a retained completed
DRM buffer. Performance mode has no per-frame readback or `glFinish`. KMS commit
timing is not an optical measurement, and this fixture is not actual gameplay.
The driver-only difference is material here; it does not yet prove why every
game draw is slow or establish a safe narrower ANGLE synchronization boundary.

Outside-window PSS+SwapPss snapshots were 294.46 -> 312.24 MiB for g13 and
271.00 -> 274.39 MiB for g29. These are two snapshots, not equivalent steady-game
states or peak-memory measurements; they do not satisfy the game memory gate.
Three independent game runs and ordinary-page regression remain pending.

### Actual driver, scope and observer evidence

Both browsers reached native GPU first presentation and reported the matching
g13p0/g29p1 Mali-G52 renderer. PID/birth-bound native mapping snapshots verified
that only GPU and Weston mapped the pinned Mali binary; Browser, Renderer,
Zygote, utility and supervisor did not. GPU crash counts remained zero. The
independent owner guards found no new kernel fault or taint change and verified
module/owner return after both runs. The g29 `large_page_conf` warning is still
not broad ABI acceptance.

Two earlier observer failures are retained, not classified as driver failures:
the kernel emitted non-UTF-8 bytes in anonymous VMA labels, and Chromium exposed
identical GL switches copied by two launch hooks. The map observer now uses the
existing bounded native file-mapping reader. The switch observer accepts only
identical copies of the required value, rejects conflicts/missing values and
returns only allowlisted flags. Focused fixtures cover both argv/process-title
forms; no URL or complete process command is retained in that result.

Focused admission, runtime, archive, helper, native marker, allocator lease and
GPU-switch tests passed. The candidate and ordinary runtimes passed AArch64 ABI,
dependency/license/manifest and current-source launch checks. No engine Ninja
build was needed because the engine bytes did not change. Full npm, release and
multi-SKU tests were deliberately not repeated.

Both sessions ended through normal Home. Their planes, processes, CDP forwards,
temporary helpers and isolated browser data were released. The temporary heap
had zero remaining charge/references and was normally unloaded; original user
data hashes and sleep state were preserved. Ordinary g13 restoration is recorded
separately below once installed and verified.

The fixed ordinary g13 envelope is now restored on Y02, retaining version 1.0.7
and all user-data hashes. Its AMR SHA256 is
`2a85674b3e76f52bd9a3865eb56789198ca12b80e59df6f562e2b667d13a4888`.
Source admission, installed manifest/engine and relocated JSAPI code/data/symbol
identity passed. It has no diagnostic deadline/capture/experiment, and touch
remains enabled. Final checks found no owned browser/heap helper process, no
owned GPU/heap module and no ADB forward; backlight sleep value was 4. Y07 and
Orange were not operated. Restoration is not another game-performance run.

Next: collect three valid 60-second actual-game windows for each admitted
cohort, distinguishing running from loading/result/hidden phases. Preserve the
current ordinary g13 default unless correctness and real-game/regression gates
pass. Neither the overall goal nor cross-device g29 compatibility is complete.

## Actual-game attribution with manual play (2026-11-07)

Previous goal turn: **progress**, through the source-bound browser/local driver
A/B. This continuation used the same g29 diagnostic envelope and independent
temporary heap lease on Y02, without another engine build or source-policy
change. Private records are under:
`/srv/chromium-build/chromium-pen/acceptance/poki-game-ab-20261107/`.
`game-attribution-summary.json` preserves all fragments and rejection reasons.

The actual Poki game rendered correctly in observed play. The read-only adapter
records the existing PlayCanvas frame counters, running distance, move state,
UI state and dimensions; it does not change the game or insert a RAF counter.
Each sample is tied to the browser session/PID birth and one execution context.
Detected active touch stopped an attempted automated swipe **before dispatch**;
the user confirmed manual play. Subsequent gameplay collection was read-only.

| Fragment | Completed KMS rate | Interval P95 | Acceptance |
| --- | ---: | ---: | --- |
| 24.3s, then collision/result | 28.13/s | 67.19ms | Incomplete |
| 58.6s, then SaveMe UI | 18.62/s | 100.76ms | Incomplete; also one observer screenshot |
| 37.3s, then Game Over UI | 28.52/s | 67.20ms | Incomplete |

No fragment is rounded to 60 seconds or joined across deaths, loading or result
screens. Later attempts with no running phase are recorded separately. There
are **zero** accepted complete windows and no matched g13 actual-game cohort
in this continuation. The single early screenshot in the 58.6s fragment is
explicitly marked as additional observer interference; its numbers are not a
low-overhead performance gate. A later corrected observer retains stationary
distance during a stall and rejects reset/known UI changes instead, avoiding
silently discarding real stalls merely because distance did not advance.

In these differently warmed fragments, overall Renderer CPU averaged roughly
117-136% of one core, versus GPU process 64-80%. Those process-wide counters
include worker threads; they do not locate the hot main-thread stack. Same-time
PSS+SwapPss edge totals were approximately 535-650 MiB, with MemAvailable about
108-128 MiB. These are phase-specific edges, not peaks or a controlled memory
comparison. Neither reduced resident PSS nor rising SwapPss is counted as an
optimization. CPU/pressure correlation alone does not prove GC or swap caused
the stalls, and the two faster fragments do not establish driver promotion.

### Independent allocator attribution, after FPS collection

One capped detailed MemoryInfra dump succeeded outside performance collection
(about 5.0 MiB of private trace). No heap snapshot, forced GC, network body
capture, website mutation or memory-policy change was used. Native counters
remain separate from allocator provider totals; unmatched trace PIDs are not
attributed to our process census.

The observed renderer `partition_alloc/partitions/array_buffer` reports
109.25 MiB allocated objects, 111.39 MiB size and only 1.58 MiB decommittable.
The V8 main heap provider reports 112.16 MiB size, of which old-space provider
size is 94.11 MiB; parkable source is about 11.7 MiB uncompressed. Provider and
parent/child values overlap and must not be added. Allocated does **not** prove
reachability, a leak or permission to free memory still used by the game. This
evidence rules out assuming that most of the footprint is immediately free
ArrayBuffer allocator capacity; it does not yet identify a safe reclamation fix.

The private controller had two non-driver faults: verification initially
received symlink helper paths, and a loading iframe destroyed an observed CDP
context. Helper validation now resolves and ABI-checks the immutable inputs
before creating device resources. Discovery retries only the known destroyed-
context errors before binding the game; destruction during a running window
invalidates it rather than switching owners. Failure receipts are retained.

Both bounded sessions released normally with unchanged boot/module baseline and
no new guard-observed kernel/GPU fault. The second session was explicitly stopped
after the finite attempts and separate dump. Owned planes, processes, forwards,
temporary files, heap charges/references and modules were released, isolated
data removed, original user-data hashes preserved and sleep restored. The same
qualified ordinary g13 AMR `2a85674b3e76f52bd9a3865eb56789198ca12b80e59df6f562e2b667d13a4888`
was reinstalled with its source/installed identity checks passing. Other SKUs
were not operated. No release, push, main merge or full regression ran.

Next attribution must separate cold compilation, live game allocations and
steady-frame work, then obtain matched game windows without requiring repeated
manual survival solely to satisfy measurement. Do not trim active buffers,
weaken the original performance gates, or declare g29/default-memory changes
accepted from these partial observations. The full objective remains active.

## Fixed g29 native-policy diagnostic prepared (2026-11-07)

Previous turn: **progress**, through actual-game fragments and a separate
allocator dump. Those results do not justify a blind GC/trim or heap-limit
change. This batch instead makes the next driver comparison explicit: the
existing patched ANGLE policy naturally applies the draw barrier only to the
legacy g13 release. Earlier driver-only A/B deliberately forced it on both.

New `driver-default` is a bounded diagnostic preset, not a user setting and
not the reserved resource-aware `candidate`. It adds **no** enable/disable
ANGLE override, leaving upstream driver detection intact. In particular it
does not disable the g13 workaround or edit any draw/barrier implementation.
The fixed g29 manifest, explicit Mali experiment, GPU mode, capture/input,
15-900s lifetime and isolated lab tag are still required. Unmarked/ordinary
packages reject it. Both supervisor and engine reject inherited ANGLE feature
override environment variables for this mode; engine startup also rejects a
disable-feature command. The untimed GPU observer rejects enable/disable or
timing switches rather than silently accepting an uncontrolled comparison.

Failure fixtures were added before the implementation. Focused checks passed:
5 shared sync-policy tests (including actual C++ ASan/UBSan and admission
parity), 5 Mali experiment tests with a freshly built bound payload, 29 archive
launch tests, 6 actual patched ANGLE/draw tests, and 3 switch-observer tests.
The archive tests require the configured Python environment with Pillow; an
initial system-Python invocation failed on that missing host dependency, then
all 29 passed in the existing SDK venv. No project gate was relaxed.

The owned six-job/one-link incremental build compiled MainDelegate and relinked
Pen Browser successfully; no second Ninja ran. Source/overlay and 67 engine,
2 ANGLE and 2 WebRTC patch replays passed. New unstripped engine SHA256:
`6184a8f1f80f12092a15ccd706c23f6f7cc330f8b0a24ecd923dc45c5d81335f`.
The same fixed Chromium/ANGLE revisions and optimization configuration remain.
JSAPI was rebuilt against the same shared policy, SHA256
`bb521d53f0cc2e6d5e1ba4224a61302e9e9c90c284d873a95d0163c824e353d0`.
The g29 stage and fresh source/build-bound notices (280 components/288 notice
files) were generated, not relabeled from the old build.

The assembled immutable runtime is:
`/srv/chromium-build/chromium-pen/runtimes/pen-m150-6184a8f1f80f-7ab8d88e9802cc37`.
Its stripped engine SHA256 is
`750c8987a7159daf5310557c18e0760b93d04a669ef35d3a18ff98eeee462518`.
All 88 ELF inputs passed AArch64 ABI, dependency closure and current source,
helper, license and manifest checks. Build receipts are private under
`/srv/chromium-build/chromium-pen/acceptance/poki-driver-default-20261107/`.

This is **build qualification, not hardware acceptance**. No AMR was generated
or installed, no device was operated, and no release/version/push/main merge or
full regression ran this continuation. The prior ordinary g13 installation and
immutable rollback artifacts remain untouched. Next use the same newly built
engine/vendor for forced-baseline versus driver-default correctness and timing
tests, before any real-game or ordinary-default promotion. Pixel correctness,
the actual GPU command/environment and resource release must pass first; the
full game-performance, memory and regression goals are still unproven.

## Native-policy hardware comparison and cold/warm observation (2026-11-07)

The newly qualified source-bound packages were subsequently tested on Y02 only.
Both cohorts used the same new engine, JSAPI, fixed g29 payload, temporary real
cached DMA heap, geometry and fixture. Archive comparison normalized only the
explicit sync-preset configuration and generated chunk names; remaining payload
hashes matched. No normal g13 workaround or memory policy changed.

The local resource-streaming workload completed three windows per policy:

| Policy | KMS commits/s | Interval P95 (ms) |
| --- | --- | --- |
| Forced existing barrier | 29.61 / 29.72 / 30.08 | 50.41 / 50.42 / 50.42 |
| g29 driver-default | 38.57 / 39.11 / 38.83 | 50.40 / 50.39 / 50.40 |

Median throughput improved 30.67%, but P95 improved only 0.035%, effectively
unchanged. Both passed the full known RGBA/retained-pattern and context-restore
checks. Process mappings confirmed scoped Mali loading and the actual GPU
switch/environment policy. This is **not actual-game or ordinary-default
promotion**. Edge resource observations are not game peak/steady-state gates.

The user then offered 30 seconds of manual actual-game play. The read-only
collector stopped after 13.31 seconds when SaveMe appeared, without injecting
touch. The covered segment delivered 14.92 KMS commits/s, P95 100.86ms and P99
1008.29ms; reported game FPS ranged from 5 to 22. Group simultaneous PSS plus
SwapPss rose from 541.74 to 555.83MiB. No complete 30/60-second game comparison
was obtained. Death/SaveMe is a gameplay phase change, not a browser crash.

The user explicitly reported that the beginning was very slow, but restarting
after death became smooth, and suggested resources may not yet have been ready.
Keep this as a useful **subjective cold/warm distinction**, not a proven cause.
A subsequent 30-second observation was entirely on the game-over screen:
39.34 KMS commits/s and P95 50.43ms, with zero running-phase samples. It cannot
validate warm gameplay, and must not be used to inflate game performance.
Screenshots were taken outside the performance windows.

Source inspection confirms existing per-Profile persistent shader-cache hooks
and no deliberate shader-cache disabling switch in the production launch path.
That does not prove a cache hit, nor eliminate first-use shader compilation,
texture decode/upload, JIT or allocation/major-fault stalls. Next attribution
must separate first-run preparation from matched warm gameplay, and correlate
the long frame with the responsible process/task before changing synchronization
or memory policy. Do not add a fixed startup delay, blind prewarming, forced GC
or a fabricated "resources ready" condition to conceal cold stalls.

All three bounded trial sessions completed ordinary resource cleanup. The actual
game session guard found no new kernel/GPU fault; the temporary heap released
and the original module set was restored. Owned processes, plane, forwarding,
helpers and isolated test data were released; original user data remained
unchanged and display sleep was restored. Receipts and raw phase-labelled
observations are outside Git in
`/srv/chromium-build/chromium-pen/acceptance/poki-driver-default-20261107/`.
The new ordinary g13 package was reinstalled with source/launch, installed
engine/bridge identity and unchanged user-data checks passing, archive SHA256
`32dd3fa6cc0712687e14676d2245ebadd0199d1e628ca648b72e2ce6b2fb7eb2`.
Experimental policy remains diagnostic-only. No release, push, main merge or
full matrix ran.

## Phase-labelled CPU attribution and current device restriction (2026-11-07)

**Active device scope: automatic testing on Y02 `MEA2300009007113` only.**
The user explicitly requested no Y07 or Orange operations until further notice.
Do not request repeated manual timed play to satisfy a benchmark. Retain the
original performance gates; incomplete automatic windows remain incomplete.

The preceding continuation made progress through local sync A/B and cold/warm
separation. This continuation reused the already-qualified driver-default AMR
without rebuilding or changing any engine, driver, memory or game policy.
Only Y02 was installed/operated. Three short CPU attribution captures used
public numeric game/asset statistics, bounded V8 sampling and owned-thread
CPU/fault counters. They saved no script/texture/response bodies. Trace/frame
names were filtered and URLs/arguments discarded before storage.

| Segment | Native thread window | Renderer main, one core | Main major faults | Sampled GC |
| --- | --- | --- | --- | --- |
| First start/intro | 18.33s | 90.89% | 750 | 6.61% |
| Later running | 13.65s | 92.24% | 214 | 1.85% |
| Late segment ending in collision/SaveMe | 6.83s | 95.60% | 93 | 0.53% |

The first segment's loaded assets increased from 1687 to 2187 while 16-40
remained loading. Later they stayed at 2226 with 16 reported loading. Thus
first-use background preparation is directly observed, rather than inferred
from frame rate. The short later capture exposes ordinary frame update/render
and Ammo/Wasm physics stacks; it does not show a fully GPU-saturated workload.
Major faults can include file-backed reads and swap and must not be described
as swap-ins without attribution. The current 1.416GHz clock is only a point
observation, not a historical throttling measurement.

These are exploratory CPU attribution, **not matched cold/warm FPS results**.
The first-start capture overlapped a screenshot and first-run introduction;
sampling/export itself has overhead. The last label `restarted-run` is not
proof of a fresh same-stage run: cumulative world distance continued, then the
runner entered collision state before SaveMe. Preserve that limitation. Two
finite 60s observers failed to acquire a running phase and produced no accepted
performance window. Do not substitute menus, introduction or death animation
for the actual timed running workload.

Native task tracing produced no usable result. The initial private exporter
waited too briefly for completion and did not set the protocol's buffer size
(the documented default is 200MB). It is excluded from all performance and
memory comparisons. The tool now explicitly limits tracing to 4096KiB and
uses the existing bounded stream reader. Before a valid replacement capture,
physical UI navigation moved to a different Unity game; disappearance of the
PlayCanvas context therefore is not evidence of a browser crash or g29 fault.
No unchanged failing trace or driver test was looped. The physical controller
now checks the exact public Tom game path both before and after each gesture;
crossing navigation invalidates the attempt and prevents subsequent input.

Next automatic attribution needs an explicitly verified physical game-entry
state, bound target/context/PID identity and separate cold and warm windows.
Capture native task/compile/upload timing within the new small trace budget
before selecting an engine change. Main-thread work and memory faults must be
distinguished from GPU command waiting; `(program)` in a V8 profile alone cannot
attribute native time. Do not change JIT/heap/concurrency or remove barriers
based on the incomplete percentages above.

The session guard reported no new kernel/GPU fault. Normal shutdown released
owned planes/processes, forwarding, temporary tools, heap bytes/references and
modules, removed only the lab profile, verified original data hashes and
restored sleep. The same qualified ordinary g13 package was restored again
(`restore-profile/install-normal-fixed/result.json`, data unchanged). Focused
switch-observer tests passed (3); private actors passed Python compilation.
No source engine optimization was promoted, release generated or pushed, and
the actual-game FPS/P95/memory and regression objectives remain unachieved.

## Bounded native task trace and automatic tutorial qualification (2026-11-07)

Previous continuation: **progress**, through phase-labelled CPU/fault evidence
and preserved ordinary restoration. This continuation operated only Y02 and
reused the same qualified driver-default envelope; no engine compilation,
vendor/KO change, memory-policy change, new release or other-device operation.
The live test ran under its existing finite holder/allocator leases and ended
at the holder's bounded deadline with orderly cleanup.

The corrected 4096KiB task trace exported successfully. A requested five-second
capture during first running/intro included:

- Renderer main RunTask: 4717.70ms total, 81.70ms maximum.
- Renderer FireAnimationFrame: 114 events, 3612.26ms total, 75.86ms maximum.
- GPU deferred WebGL tasks: 1591.97ms total, 17.50ms maximum.
- Explicit TurboFan and Maglev background compilation, including a TurboFan
  worker task lasting 476.50ms and work on several worker threads.

These are overlapping/nested trace wall durations, not additive CPU totals;
the export latency is outside the requested capture. No raw trace args, source
bodies or response bodies were saved. This confirms concurrent first-use
compilation alongside long game callbacks, but does not prove compilation is
the sole source of long frames or that the GPU is never a bottleneck. The fixed
V8 source actually defaults to TurboFan 4 / Maglev 2; the baseline budget is not
an accidentally enlarged thread count. Do not change those defaults without an
isolated same-stage comparison or enable the entire balanced memory policy to
test only compiler scheduling.

Automatic physical guidance exposed a measurement trap: the first-run tutorial
freezes runner progress while the canvas continues animating. Two actual native
swipes advanced the jump and slide steps, but a 75-second guide stayed at a later
instruction. Its 29.70 KMS commits/s is **not a valid steady-game result**.
Read-only metadata then confirmed RunnerTutorial `_active` and the displayed
TutorialSwipeIndicator. No tutorial/game method, property or synthetic page
event was changed to skip it.

The initial guide misinterpreted direction 8 and repeated ineffective right
swipes before the host controller was explicitly stopped; this is an automation
failure, not a browser input failure. An actual left swipe advanced that cue,
then direction 2 accepted right. The corrected compass mapping progressed
through subsequent cues. Also, positive world X is physical screen-left for
this game's camera: it is not a reason to reverse browser touch coordinates.
The controller now caps an unresolved cue at two actions, resets that count when
the cue disappears, ignores already-passed obstacle entries and respects the
holder deadline before issuing more input. Host-only tests exercise its actual
decision function (3 passed); these are not a claim of fully qualified autoplay.

Tutorial activity briefly becomes false between instructions and then returns.
The first provisional timer was therefore correctly rejected. The final guide
started after a collision and had no useful samples; its earlier unconditional
metrics assertion is now replaced by an explicit insufficient/not-accepted
result, never a zero FPS or passing result. No complete 60-second steady-game
window, same-state memory comparison or g13 real-game A/B was obtained.

`GameExperimentWindow` now extends the existing benchmark admission code and is
used by the private physical controller. It requires explicit non-tutorial,
running, live-context evidence plus bound renderer PID/birth set, target ID and
unique context ID. The controller evaluates by unique context, verifies the
installed archive engine/driver identity, and checks renderer identities again
before accepting completion. Reentered tutorials invalidate the partial timer;
short fragments cannot be summed. Frozen distance with explicit non-tutorial
running evidence is retained, so genuine stalls are not silently discarded.
Five new game-window tests and all 23 existing performance-check tests passed.
The guarded-injector sanitizer regression (1) and shared sync-policy tests (5)
also passed. No full regression matrix was run.

Poki's observed English-to-Chinese redirect is admitted only for the same fixed
Tom game path; other game navigation still halts physical input. Future timed
trials need the corrected controller plus a reliable non-tutorial running phase,
not another comparison of a frozen tutorial with real running. The new window
integration is source/host-tested and still needs a live qualified window.

The session guard found no new kernel/GPU faults. Processes, owned plane,
forward, helper files, heap references/bytes and owned modules were released;
only lab data was removed and original data hashes were preserved. Ordinary
g13 `32dd3fa6cc0712687e14676d2245ebadd0199d1e628ca648b72e2ce6b2fb7eb2`
was restored (`restore-auto/install-normal-fixed/result.json` passed), and Y02
returned to sleep. The full optimization objective remains active and unproven.

### Geometry-aware physical guidance (Y02 only)

User requested real jumps/ducks and distinction between ramp vehicles and flat
fronts. The previous box-only observer omitted mesh ramps entirely. The actual
read-only sampler now retains nearby mesh colliders and queries their own upward
physics surfaces, excluding overlapping foreign collider hits. It performs at
most one 17-ray geometry query per observation, caches by entity transform,
collision component, model and asset, and invalidates detached/replaced targets.
No game method advances gameplay, no game property is changed, and actual
evdev swipes remain the only gameplay input.

The host guidance is authoritative in `chromium/tests/poki_physical_guidance.py`;
the private actor imports it instead of maintaining a second decision function.
A low entry, continuous increasing surface and forward-facing slope normals are
required to call a mesh a ramp. Names alone cannot grant passage. Unknown meshes
and high flat fronts remain obstacles; an adjacent lane must be clear before
switching. A following vehicle is only protected by a ramp when measured height
at its actual front reaches the necessary height, not merely because the ramp's
eventual roof is high. Jump/duck and tutorial directions are retained.

Private evidence root:
`/srv/chromium-build/chromium-pen/acceptance/poki-driver-default-20261107`.
The prior `driver-default-game-mixed` run actually observed 14 jump-active and
3 duck-active samples. It lasted 37.94s including tutorial, with only 24.15s of
eligible running: **not an accepted 60s game comparison**. Sampler execution
averaged 2.375ms, P95 4.10ms; RPC delay is separate (mean 60.77ms, P95 104.70ms)
and includes scheduling/transport, not pure observer execution time.

`driver-default-game-geometry` used the same qualified diagnostic engine/driver,
not a new release. It measured the actual fire-truck ramp at heights
0.0528/0.8528/1.5818/1.8999m, spaced 1.5m along forward Z; initial upward normals
had Z approximately -0.48/-0.44, transitioning to a horizontal top. Thus live
geometry does distinguish this ramp from the high box-shaped vehicle fronts.
This run lasted 34.39s including tutorial and only 21.65s of eligible running;
it ended in collision and is **not** a performance acceptance or qualified
autoplay result. Its aggregate 18.73 KMS commits/s includes tutorial and must
not be used as a steady-state engine comparison.

The run also exposed a controller bug: already-cached surface data was omitted
when the runner approached from another lane. Cached geometry is now retained
across lane approaches; climbing compares the feet against the local slope
rather than incorrectly requiring ground-entry height throughout the climb.
These two post-run corrections have host regressions, not a second device
acceptance. Twelve sampler/guidance tests and five window tests passed, and
the checks were added to `check_repo.sh`; no full release matrix was run.

Owned session cleanup passed: processes, plane, forwards, temporary helpers,
isolated lab data and owned modules were released, original user data preserved.
The first ordinary restoration was correctly rejected because adding test
entries changed a contract-bound production source (`scripts/check_repo.sh`).
The gate was not bypassed and no archived contract was edited. A fresh ordinary
envelope was assembled with the same existing g13 engine/runtime and JSAPI,
without a version bump, and restoration passed:
`restore-geometry/install-normal-fixed/result.json`, SHA256
`84a948b8b3aa4641643100d475a450fa4511c81caa23e4af13249c235b46a457`.
The earlier failed restoration evidence is retained separately. The old
diagnostic envelopes are now stale against the changed check entry and must be
repackaged/requalified before any further device install. Final Y02 census found
no browser/Weston/supervisor/owner processes, owned GPU/heap modules or forwards.
Y07 and Orange were not operated. No release, push or main merge occurred.

### Active-phase legacy synchronization attribution and next route trial

Previous goal turn: **progress** (live mesh evidence and controller corrections).
This continuation did not modify the engine, barrier implementation, driver
bytes, memory policy, display/quality/refresh settings, JIT or site isolation.
It operated only Y02. New envelopes reuse the bound existing engine/runtime;
they are targeted diagnostic cohorts, not releases or a new ordinary version.

The prior mixed-stage timer result was insufficient to quantify active game
work. A fresh g13 timed conservative cohort now has an explicit native switch
observer; untimed baseline observation rejects both disable-feature overrides
and timing, rather than admitting a conflicting command as a baseline. Timer
records accept only the exact bounded scalar schema, validate clocks/counters,
ignore incomplete publication and do not retain other logs or URLs. A source
test also ensures long intervals wholly inside a running phase remain eligible;
the device/host absolute clock epochs are never mixed. Six observer/parser tests
passed. Actual patched ANGLE draw/error/timer ASan/UBSan tests (6) and shared
sync-policy tests (5) also passed; no full release suite ran.

Private evidence: `poki-driver-default-20261107/g13-game-timing/` and
`g13-active-sync-summary.json`. Session/PID-birth and scoped mappings confirmed
g13, the conservative barrier and opt-in timing. **No temporary heap was loaded
for this g13 cohort.** Three complete timing publications in explicit normal,
non-tutorial running cover 6.010s on one WebGL context:

| Phase | Calls | Call duration total | Mean | Maximum |
| --- | ---: | ---: | ---: | ---: |
| State preparation | 7080 | 0.01170s | 1.65us | 1.09ms |
| Native draw | 7080 | 1.19741s | 169.13us | 17.50ms |
| Existing barrier | 7080 | 2.70599s | 382.20us | 26.92ms |

This establishes substantial legacy barrier call time during actual running,
not just loading/hidden time. It is not an exclusive CPU/GPU utilization split,
a safe narrower barrier proof or a prediction of achievable FPS. The timed
actor had only 10.85s of eligible running before actual Game Over and cannot
enter the uninstrumented FPS comparison. Ordinary g13 restoration passed.

The next untimed g29 cohort (`g29-game-path/`) retains the already validated
driver-default policy and its separately leased real heap. Controller geometry
now queries adjacent lanes as well, with at most one mesh query per observation.
The 17 coarse vertical rays refine both outer edges using four bisections each
(at most 25 rays total, <10cm edge interval). This avoids treating the coarse
last sample as a fabricated gap before an adjoining roof. A roof must still
meet measured ramp height at its actual front; true gaps remain blocked. Twelve
actual sampler/guidance host tests passed, including cache reuse, adjacent-lane
query, measured slope, high fronts, gaps, feet support, jumps and ducks.

The g29 attempt lasted 61.04s including tutorial, with **48.97s** of eligible
running and 22 physical actions. Its mixed-phase aggregate was 22.56 KMS
commits/s, P95 83.95ms; these are not a 60s accepted window, not a comparable
untimed g13 result, and not evidence that the full 25%/20% goal passed. Recent
collision geometry is now retained in a bounded 20-observation ring for failed
attempts instead of repeatedly failing without a route explanation.

The controller positively identified the actual Game Over panel and Go button,
took a screenshot outside the performance window and injected one physical
tap. Running did not resume within 25s. This is an unresolved restart/possible
interstitial transition, not proven browser unresponsiveness. The current
receipt does not retain the post-Go scene, so do not invent that explanation.
Future failures now save the post-Go scene/screenshot and bounded native input
evidence. Future button contacts also use the existing stationary guarded
120ms sequence, including session/authority checks per packet and held-contact
refusal; this is a diagnostic input change, not short-tap acceptance or a
production sensitivity fix. Its actual injector ASan/UBSan regression passed;
the new restart behavior is not yet device-verified.

Both sessions released all owned processes, plane, forwards, helpers and
modules; the g29 heap lease returned normally. User-data hashes were unchanged.
The current-source ordinary g13 package `84a948b8...b46a457` was restored after
each cohort (`restore-timing` and `restore-path` receipts passed). Final Y02
census found no owned browser/Weston/supervisor/owner processes, GPU/heap modules
or ADB forwards. No Y07/Orange operation, release, push or main merge occurred.

Next: resolve the verified Go transition without blind clicks, obtain matched
untimed g13/g29 actual-game windows, and run the targeted memory/other-workload
gates before any ordinary driver promotion. The phase-labelled native evidence
prioritizes the existing newer-driver candidate over speculative state-setup
micro-optimization or an unproven reduction of legacy barriers. The full goal
remains active; no performance or default-policy acceptance is claimed.

### Confirmed system-edge dwell distortion and focused repair

The next failed-game geometry showed a separate controller error: it ran off a
roof before a roughly 5m gap, then attempted to jump while already falling.
Guidance now merges contiguous support spans, starts a bounded reachable roof
gap jump while supported and rejects an unsupported midair jump at a high
front. Fifteen sampler/guidance tests passed. This changes only physical test
guidance, never game state or browser rendering.

`g29-game-roof` still failed before a full 60s window. Its verified Game Over
Go tap reached the native sensitive system-edge region. A read-only scene
adapter now also requires a button's separate `active` and `useInput` flags,
rejects detached entities and records input capability/focus metadata; no
disabled button or missing capability is silently treated as usable.

An independent LAN fixture, `edge-touch-button.html`, reproduced an actual
platform compatibility defect on Y02 (`g29-edge-tap/edge-result.json`): central
physical presses retained 126-127ms wire duration and crossed RAF; equivalent
edge presses became 0ms DOWN/UP with no intervening RAF. Standard DOM clicks
still worked. Thus the evidence proves distorted press semantics for
frame-polled consumers, **not** that all game Go failures have this cause.

`pen-system-edge` now starts a stationary replay only after the existing fresh
host-clear validation and schedules release using the original bounded dwell.
New physical contacts, uncertain authority, stale timers, clock errors and
reentrant cancellation revoke the old replay, preventing a late phantom click.
No early page DOWN is sent while the system gesture is undecided; ordinary
non-edge input is unchanged. Preserving a deferred press adds its dwell after
validation in protected bands; this is a reliability tradeoff, not a claim of
lower edge-click latency. No blocking sleep or idle polling was added.

The production edge/admission/gesture/seat ASan/UBSan suite passed, including
wire duration, contact/inhibit balancing, new-contact cancellation, authority
loss, 71 completion-authority cases, readiness and final-motion regressions.
The original integration test correctly failed its old atomic-tap expectation;
it now checks a held contact followed by a 60ms-later release through the real
chain, rather than removing the assertion or weakening authority tests.

Native ARM64 platform rebuild and current-source assembly passed. Private root:
`/srv/chromium-build/chromium-pen/acceptance/poki-edge-dwell-20261107/`.
Payload comparison (`input-delta.json`) proves **only**
`modules/pen-backend.so` changed; engine, g13/Mali/KO, media and other files
are byte-identical. Backend SHA256:
`a4657bb07a1e05818dcba88ee3f7f1b2c665a53fd5cae626327c6ce91e74df44`.
New runtime: `pen-m150-6184a8f1f80f-c4afc76a5c796005`. ABI, dependency closure,
source/overlay/patch replay, manifest and license gates passed; no engine Ninja
or full release matrix ran.

`g13-edge-dwell/edge-result.json` passed actual Y02 delivery: all five expected
trusted DOM clicks occurred; edge durations were 135/133ms with RAF-observed
presses, central durations 126-127ms. A second physical contact arrived while
an edge replay was held: the page received CANCEL for the old contact, then the
new central contact/click only. No stale edge click occurred. This hardware
result validates the narrow input fix, not game FPS or the system-UI matrix.

The subsequent untimed `g13-game-baseline` used this same engine/g13 stack with
the rebuilt input backend and no heap/timing experiment. It survived a support
gap jump and ran 61.02s including tutorial, but only 45.47s was eligible normal
running before Game Over. Its mixed aggregate 11.88 KMS/s/P95 151.14ms is not a
matched 60s comparison. Go remained enabled/active/input-capable yet did not
restart after the corrected edge replay. The dwell fix therefore does **not**
resolve that independent event-routing/SDK transition question. Do not claim
warm-game acceptance or force game methods to bypass it.

Both new sessions released normally with unchanged original user-data hashes;
all owned processes, planes, modules, helper files, forwards and lab data were
released. The current-source ordinary g13 envelope was restored after both:
SHA256 `4d26d88c1ff666a327759b4982b22b95d5d2bc0316fd786bd4534236647dc47a`.
Original g13 rollback artifacts remain unchanged. No Y07/Orange operation,
version bump, release, push or main merge occurred. The full performance,
matched memory and other-workload regression gates remain outstanding.

One post-test idle MiniApp census (PID 219, birth 92) measured PSS 272424KiB
plus SwapPss 82780KiB, about 346.88MiB. There were 23 mapped bridge file paths,
but total host file-backed PSS was only 10544KiB: counting each full ELF size as
resident leakage would be wrong. This single point is not a leak diagnosis or
a same-state before/after memory gate. No host was killed or periodically
restarted to improve measurements.

### Geometry-only ramp and flat-vehicle guidance (2026-11-07)

The physical test driver now separates a continuous low-entry rising surface
from a high flat mesh roof, without using prefab names as evidence. An elevated
flat front remains an obstacle; the same roof is support only when the runner
has reached its measured height. Supported roof gaps reuse the existing guarded
jump rule, while an unobserved roof exit cannot invent a jump point.

Mesh observations retain whether the ray sweep actually found the entry and
exit. A truncated entry cannot establish a traversable ramp. Internal gaps,
including isolated single-hit fragments, duplicate/reversed samples, invalid
normals and rising heights unsupported by slope normals are rejected rather
than smoothed into a route. No extra rays, game method calls, game-state writes
or browser/runtime strategy changes were added.

The focused `test_poki*.py` suite passes 18 tests, including execution of the
actual observation JavaScript against a physics fixture, cached boundary
metadata, misleading names, ramp/flat separation and roof support. This is
test-driver correctness evidence only: current Y02 game classification and
uninterrupted 60-second performance windows remain unverified. No package,
release, installation, push or other-device operation was performed for this
change.

### Generated-code cache hypothesis: bounded Y02 control (2026-11-07)

Pinned Content defaults `GetGeneratedCodeCacheSettings()` to disabled. The new
Pen Browser override is an **off-by-default experiment**, not a promoted game
fix. It uses Content's per-context store and standard eviction, with no JIT,
heap, compiler-concurrency, driver or synchronization changes. Guest contexts
remain disk-cache disabled. Native and packaging admission require an explicit
source-bound marker, isolated lab data, capture/input diagnostics and a bounded
deadline; ordinary and update/public archives reject the trial marker/field.

The actual ARM64 engine rebuild completed with unstripped SHA256
`741085d156f1cb72d1b339ca6e6c556aa6af770da3cbe864942cbd5e60dda023`.
The new GN license audit binds that build and the current overlay. Normal and
trial runtime payload comparison proves that only the cache-policy marker
differs: every ELF, GPU driver, KO, platform and media payload is identical.
The existing JSAPI binary initially failed its source-input gate because the
shared header inventory changed. The supported JSAPI build was rerun; it
produced the same binary bytes and a genuine current receipt, rather than
editing the stale receipt. Runtime ABI, dependencies, source replay and content
binding checks passed for both assemblies.

Focused tests: five cache-policy tests (including the real C++ override body
under ASan/UBSan and optimized-Python admission), three actual HTTP/script/trace
fixture tests, and all 30 launch-contract tests passed. The first system-Python
launch-test run lacked Pillow in four actor cases; rerunning under the prepared
build venv passed without skipping or weakening those cases. No full release
matrix was run.

Private evidence:
`/srv/chromium-build/chromium-pen/acceptance/poki-code-cache-20261107/`.
Y02's adbd does not support reverse forwarding; the failed preflight made no
installation. The subsequent pair used a LAN fixture verified by exact content
hash before installation. Six external-script loads per isolated case retained
the same 3200-function checksum. Actual g13/scoped Mali maps, conservative ANGLE
policy, session and PID births were verified. No game state or game response
body was read or modified by this fixture.

| Single local fixture pair | Baseline | Cache candidate |
| --- | ---: | ---: |
| First external load, network included | 510.4ms | 475.9ms |
| Median of five subsequent loads | 29.8ms | 30.0ms |
| Separate traced warm V8 compile | 1.425ms | 1.411ms |
| Accepted compiled cache bytes in that trace | 764960 | 764960 |
| Browser-family plus Weston PSS + SwapPss snapshot | 294995KiB | 295284KiB |

These are not three repeated performance cohorts or game windows. In
particular, **baseline already consumed warm compiled metadata within the same
session**, so the disabled disk store does not imply every reload recompiles
from scratch. The candidate initialized and wrote its store, but its aggregate
backend histogram showed misses/creates/updates, not proven persistent hits;
those aggregate counters are not specific to the fixture. A fresh-process
cache-hit/isolation/clear-cache test remains necessary before accepting any
persistent-reuse claim. Warm latency shows no material benefit, so the
candidate stays disabled. The one PSS snapshot (~0.10% difference) does not
certify the game's memory budget or overall regression gates.

Both sessions exited normally, returned plane75 and owned modules, removed
their helpers/forwards/lab data, and preserved original data hashes. The new
current-source ordinary **cache-off g13** envelope was restored:
`89fe041f93ae0931ff7ed1b3a3dde76e222244d8681f44fc82d2db54c589e1ea`.
The original pre-experiment rollback bundle remains unchanged. Final census
had no owned browser/Weston/GPU-owner process, module or ADB forward; taint
remained4096. Y07/Orange were untouched. No version bump, release, push or main
merge occurred. Actual-game synchronization/latency and valid uninterrupted
windows remain the priority; this cache result is not a 25%/20% improvement.

### Same-engine g13 route follow-up (2026-11-07)

`poki-code-cache-20261107/g13-geometry-v2` reused the already qualified cache-off
diagnostic envelope, not another engine/package build. The actual scoped g13
renderer and fixed conservative barrier policy were verified. Physical input
performed jump, duck and both lane directions; tutorial completion started the
eligibility clock. The attempt collided after37.38s total with only22.67s of
eligible non-tutorial running. Its mixed8.72 KMS/s/P95184.76ms includes tutorial
and is **not** a matched game-performance result or proof of regression.

The saved final geometry identifies a driver-guidance defect: valid low-entry
ramps existed in both adjacent lanes, followed by contiguous1.9m vehicle roofs.
The old guidance treated later roofs as independent ground-level walls and
declined both escapes before hitting the central flat-front truck. The guidance
now chains only proven same-height supporting boxes after a ramp. It uses the
ray sweep's measured exit bracket (1.5m/four bisections, at most0.09375m) rather
than adding a blanket gap tolerance. Subsequent exact box edges do not inherit
that uncertainty. True gaps, height jumps, a blocked low entry, invalid bracket
data and already-passed elevated adjacent ramps remain blocked.

The actual observation JS now exports/caches the edge bracket without adding
rays. All20 focused Poki tests pass; an offline replay with explicitly derived
old sweep precision now chooses a valid escape before the entrance and refuses
late side-entry onto an elevated ramp. This is **offline evidence**, not another
physical run or a successful60s sample. Existing raw observations were not
edited, and the derived replay is separately labelled.

The Game Over Go tap still did not start a new running phase. Its retained
screenshot shows a dimmed Go and a bright Return button with a pointing-hand
cue. That may be an onboarding/UI gate, not necessarily a lost browser click;
the enabled/useInput flags alone do not prove the Go action is permitted. A
future probe should follow the verified visible Return/navigation flow and
observe native events without invoking game methods or clicking reward/shop
controls. The earlier event-routing hypothesis remains unproven.

The bounded controller ended, the ordinary cache-off envelope was restored
with unchanged user data, and the holder returned its plane, modules, helpers,
forward and isolated lab data. No owned processes or modules remained in the
final census; taint stayed4096. No Y07/Orange operation, new release or push
occurred. There are still no accepted uninterrupted60s cohorts; game FPS/P95,
same-state memory and other-workload performance goals remain unachieved.

### Same-engine g13/g29 exploratory game cohorts (2026-11-07)

The next goal turn made progress through actual source-bound game observations,
not a release or completion claim. Only Y02 was operated. Three bounded roots
under `poki-code-cache-20261107` are terminal:
`g13-geometry-v3`, `g29-current-baseline`, `g29-current-native`.
The g13 case reused the existing qualified cache-off diagnostic envelope. The
g29 runtime was assembled from the **same** rebuilt engine, platform, media and
stock GPU KOs with the fixed, previously licensed g29 stage. Its manifest and
runtime delta bind the vendor/facades/helper/notices separately; no engine
Ninja ran. The native and conservative g29 envelopes use identical runtime
bytes, differing only in the admitted fixed sync preset. Normal g13 pins and
the ordinary cache-off package remain unchanged.

g29 still requires the separately sealed removable cached DMA-heap prerequisite.
It was leased only during each diagnostic session, never installed into the
system or ordinary runtime. Thus these cases cannot isolate the vendor ELF
alone from its allocator compatibility requirement. The ownership guard now
starts before heap insertion and checks again after lease release, covering
that prerequisite's load/unload too. The parent separately checks the holder's
actual resource/kernel outcome rather than assuming exit0 proves acceptance.

| Partial non-tutorial sample | g13 conservative | g29 conservative | g29 native default |
| --- | ---: | ---: | ---: |
| Eligible observed running time | 37.87s | 46.67s | 13.41s |
| Game `app.frame` rate | 10.80/s | 21.84/s | 19.02/s |
| KMS rate over available active snapshots | 10.74/s | 22.05/s | 17.37/s |
| KMS interval P95 | 167.95ms | 77.09ms | 84.03ms |
| Accepted uninterrupted60s window | No | No | No |

These are different procedural routes, durations and stages; the later
controller also gained the moving-obstacle correction below. **Do not compute
a promotion percentage from this table**, substitute it for three matched
cohorts, or claim the PSS/Swap/other-workload gates passed. The game frame
counter is listed separately because extra KMS commits alone would not prove
faster gameplay. Mixed tutorial+running summaries remain in the original JSON,
not silently relabelled as steady gameplay. g29 native default is not promoted;
this sample is too short to establish safety or a sync-policy improvement.

Read-only process-tick deltas over their mixed sampling intervals measured
g13 GPU-process CPU about97.5% of one core versus67.5% for conservative g29;
Renderer totals were120.6% and132.6% respectively, including all threads. Y02's
kernel AT_CLKTCK was read as100 (its shell has no `getconf`). This reinforces
the earlier actual-g13 barrier-cost evidence, but is not per-thread attribution
or exclusive active-window accounting. A g29 live read showed ondemand DVFS at
700MHz and utilisation58; separate CCF clocks reported other rates. That single
read does not establish actual cycle frequency or justify forcing clock rates.
No frequency, governor, swap, memory policy, resolution, quality, refresh, JIT,
isolation or website/game state was changed.

After-game browser-family plus Weston PSS+SwapPss was622870KiB for g13,
603676KiB for conservative g29 and581081KiB for native g29. These are unmatched
stage endpoints, not a memory acceptance; they exclude the separately leased
helper, and DMA-heap allocation must not be blindly added to PSS because mapped
pages can overlap. System MemAvailable at the longer two endpoints was about
135-138MiB. Major faults, allocator ownership and a same-state memory gate are
not proven by these points. Private reduced evidence:
`partial-g13-g29-game-comparison.json` and `g29-current-runtime-delta.json`.

The second g13 run did physically traverse ramps and a supported roof gap,
improving the eligible duration over the preceding failed route. Its final
observations then showed an approaching car moving around10m/s toward a12m/s
runner. The old guidance treated it as stationary. The read-only sampler now
derives bounded Z velocity between distinct observed frames, retains the time
base on repeated same-frame polls, and invalidates long gaps/impossible speed.
Jump/duck and adjacent-lane clearance use closing speed instead of only player
speed. No extra physics rays or game calls were added.

The physical controller's global repeat guard also delayed a jump following a
lane change. The focused helper permits that cross-axis follow-up only after
the measured X reaches the **requested destination**, not merely any lane
centre; intermediate positions and a false early lane-change flag cannot
acknowledge completion. Same-axis repeats retain their guard. The last tightening
was made after all device sessions ended and is source-tested, not yet a new
hardware result. All26 Poki observer/guidance tests pass, as do the existing
six native sync-switch tests, five game-window tests, guarded-swipe sanitizer
test and two final-motion fixture tests. The earlier trusted final-motion
device evidence remains separate and is not replaced by bot-survival claims.

Go again remained on the results page. A narrowly validated results-Return
navigation helper is now connected to the private controller: exact known
ancestry, unique enabled/input-capable button, foreground/full Y02 geometry and
reset/results phase only. It cannot choose reward/shop/unknown buttons and does
not coerce absent tutorial metadata to false. That follow-up has unit coverage
but was added after these trials, so warm-menu restart remains **unverified**.

Each holder passed ownership/kernel cleanup, with no new GPU/kernel fault.
All planes, modules (including the temporary heap), buffers, lease processes,
helpers, forwards and lab data were released; user-data hashes matched. Each
case restored the same qualified ordinary g13 cache-off envelope, SHA256
`89fe041f93ae0931ff7ed1b3a3dde76e222244d8681f44fc82d2db54c589e1ea`.
Final census had no owned browser/Weston/GPU-owner or heap/module residual;
taint remained4096. No Y07/Orange mutation, version bump, release, push or main
merge occurred. Full60s same-configuration cohorts, active pixel/texture
correctness, other-workload regressions and same-state memory remain required
before any driver/default-policy promotion or goal completion.

### Warm-flow and comparable-envelope follow-up (2026-11-07)

This goal turn progressed through real menu-state evidence and improved
measurement ownership. The private roots `g29-current-warm`, `warm2`, `onboard`,
`onboard2`, `onboard3` (each with the `g29-current-` prefix) and
`g13-current-warm` are terminal. No engine Ninja or new application version was
built. Existing source-qualified g29 conservative and ordinary envelopes were
reused. One g13 diagnostic envelope was repackaged from the same runtime to
remove its old unreachable test URL: `warm-envelope-config-delta.json` verifies
its manifest props are now **identical** to g29's conservative envelope.

The result-page Return worked and exposed the separate Home Go. That Go was
still gated by the actual first-building tutorial: the construction page
pointed to a350-gold item, with350 gifted virtual gold available in the isolated
test profile. One normal physical click completed it, changed its next price
to385 and unlocked the rest of Home. Returning moved Go from approximately492
to541 on X as more icons appeared. The helper now derives the current rectangle
instead of reusing the earlier coordinate. No advertisement, real payment,
authentication or ordinary user save was used; this was ordinary interaction
in the disposable lab, not a game method invocation or state-variable edit.

The manual `onboard2` inspection timed out before the final unlocked-Go input.
The stale command was rejected by session binding before injection; do not
report it as another Go failure. The next `onboard3` flow completed the same
known virtual action automatically with exact numeric price, construction-row
ancestry, current geometry and navigation checks. Both actual warm restarts
succeeded. The retained observer group was identical across its three rounds,
and tutorial metadata explicitly reported `completed_same_context` after live
active-to-finished evidence. Fresh samplers, detached/invalid live tutorials,
replaced App/runner/canvas and renewed tutorials cannot inherit that conclusion.
Collision stores are reread rather than retaining a replaced store. The single
extra tutorial lookup per sample is intentional lifecycle validation, not a
full scene rebuild. Both sampler clients/groups are explicitly released.

Another case observed mode3 with Y8.25 and continuing distance, no result UI.
The strict **normal-running** window remains invalid in that state. The driver
now preserves the invalid window and withholds control until normal mode2
naturally returns, then starts a fresh timer; it never adds short fragments or
rearms on a slow frame, clock/owner error or observation gap. Retries are bounded.
Core Browser/Renderer/GPU/Weston/supervisor PID-birth identities and actual
start-of-window PSS data are retained without another sampling query.

| Same-envelope warm sequence, partial only | g13 | Conservative g29 |
| --- | ---: | ---: |
| Third round eligible duration | 37.39s | 45.79s |
| Third round game frame rate | 15.27/s | 29.41/s |
| Available KMS interval P95 | 90.40ms | 67.17ms |
| Third round browser-family + Weston PSS+SwapPss start | 646306KiB | 653897KiB |
| Third round corresponding end | 639112KiB | 655965KiB |
| Accepted60s rounds | 0 | 0 |

`warm-partial-comparison.json` retains all six rounds, including their short
failures; procedural routes/stages differ, and the allocator/helper and host
MiniApp are not fully attributed by this group sum. **Do not derive achieved
gain percentages or memory acceptance from this table.** It confirms the
direction remains promising even after avoiding cold-versus-warm comparison,
not that the original FPS/P95, memory or regression objective is satisfied.

The saved airborne failures exposed a further test-driver restriction: it
disabled every input while jumping, including lateral escape from approaching
traffic. The new guidance allows lateral moves only into conservatively clear
landing lanes; it cannot double-jump and no longer erases low destination
vehicles merely because the current feet are high. Cross-axis follow-up needs
an observed jump/lane acknowledgement, not just elapsed time. Invalid speed is
unknown rather than a division by zero. All32 focused observer/geometry/menu/
input-decision tests pass. This last change was made **after** the trials, with
no additional package, install or claimed hardware success. The existing five
strict game-window tests also passed; performance thresholds were not relaxed.

A single read-only g13 pose observation found identity transforms and zero
angular offsets on its sampled nearby boxes (PlayCanvas2.23.3). That sample
does not support changing box-transform handling as a presumed root cause; it
does not prove every collider is unrotated.

Every holder passed native ownership/kernel cleanup and ordinary data-preserving
restoration. The temporary allocator leases, GPU modules, planes, buffers,
processes, forwards and lab data were released, no new GPU/kernel fault was
reported, and taint stayed4096. Y07/Orange remained untouched. Default g13,
conservative barriers, quality, resolution, refresh, JIT, isolation and memory
policy remain unchanged. Active texture/pixel correctness, complete repeated
60s comparisons, same-state whole-owned memory and other-web/WebGL regression
gates remain open. The goal is still active, not complete or blocked.

## Native-Owner Actual Game Sampling, 2026-11-08

The source-qualified v3 envelopes documented in
`CHROMIUM_G29_NATIVE_OWNER_STATUS.md` were reused without an engine build, new
application version or driver-default change. Only Y02 was operated. g29 used
the production nested allocator owner, not an external heap lease. Both
cohorts retained the same engine, conservative barrier, resolution, refresh,
JIT, isolation and baseline memory policy.

### Controller And Measurement Boundaries

The earlier failure evidence showed a completed lane change followed by an
unnecessary fixed 550ms controller delay. Commit `1e8bee2` permits the next
physical lane command only after the measured destination and completed
lane-change state agree; intermediate, airborne/ducking and out-of-bounds
cases still reject. All41 focused Poki sampler/guidance tests and the five
strict game-window tests pass. This is a test-driver correction, not a claim
that browser input or game rendering was sped up.

`ack-chain01` reached only the initial game Home screen; no running window was
accepted. The private controller then gained actual Home/start handling and
retained the original App/runner/canvas observer through menu navigation.
`ack-chain02` and `ack-chain03` differ in pre-control resource handling: chain03
records the initial non-window memory snapshot while still in Home, rather
than stopping control after Go. That reused record is explicitly labelled and
is never a timed-window edge; the existing worker still takes fresh running
start samples. Chain03 g13/g29 frozen controller/source inventories match.

The native owner and MiniApp host are now sampled separately from the browser
family. Their PID births must also remain stable. Host memory is not assumed
to belong exclusively to Chromium, and allocator charge is never added to PSS
as though it were a disjoint allocation category.

### Actual Observations, Not A Promotion Comparison

| Cohort / attempt | Observed eligible running time | Game update rate | KMS rate | KMS P95 | Complete60s |
| --- | ---: | ---: | ---: | ---: | --- |
| g29 chain02 / 1 | 60.084s | 22.585/s | 22.625/s | 83.959ms | Yes |
| g29 chain02 / 2 | 39.512s | 28.371/s | 28.378/s | 67.185ms | No |
| g13 chain03 / 1 | 37.485s | 11.978/s | 12.219/s | 134.442ms | No |
| g13 chain03 / 2 | 29.669s | 16.313/s | 16.356/s | 84.011ms | No |
| g13 chain03 / 3 | 5.500s | 14.363/s | 14.198/s | 100.811ms | No |
| g29 chain03 / 1 | 21.713s | 15.014/s | 15.698/s | 117.592ms | No |

The complete chain02 window has stable core/extra-owner identities and live
normal-running evidence, with over720m of distance progress. Its first valid
minute is real progress over the earlier partial-only trials, but the matched
chain03 driver pair has **zero** accepted minutes. The short chain02 third
attempt has no eligible window; it is also retained in the report. No short
fragments are stitched, no failed/slow samples are silently removed, and no
FPS/P95 gain percentage is claimed from this table. The much slower repeat
g29 cold sample is deliberately retained; g29 is not uniformly fast here.

Every post-window memory observation was outside the verified normal-running
state. None is an accepted same-state endpoint or peak. Early running
owner-inclusive PSS+SwapPss was about542.84MiB for chain03 g13 and523.19MiB for
chain03 g29, with separately observed MiniApp host values around340MiB.
Available memory was about100--105MiB. These are bounded observations at
different procedural positions, not a memory pass, leak attribution or proof
that pressure caused a particular slow frame.

The recorded native GL extension lists have no g13-only entries: g29 adds
`GL_EXT_clear_texture`, `GL_EXT_polygon_offset_clamp` and one EGL extension.
This does not support blaming a lost underlying compressed-texture capability,
but does not prove identical WebGL asset selection or texture correctness.
The existing per-Profile shader-cache integration remains in place; it was
not newly disabled or replaced for this experiment.

### Physical Input And Remaining Attribution

All94 issued directional swipes match complete trusted original-canvas
contacts, with the final MOVE and UP coordinates agreeing. Up/down/left/right
are all covered, with no sampler overflow, invalid contact or CANCEL. DOM
dispatch ages are not input-to-photon. Normal-frame P95 varies by round; for
example chain03 g13 has about159ms in its first eligible section and74ms in
its second. The mixed tutorial/loading first g13 round also contains a
1.344s dispatch-age tail, which must not be advertised as steady-state latency.
Same-App-frame contacts remain recorded and are not by themselves evidence of
a lost input or its cause. Game acknowledgement and route planning are separate
from native final-motion delivery.

The later g29 run stopped after one failed attempt because its ordinary
Home/start route was not verified. The collector had not retained the final
menu snapshot, so the exact cause is unknown, not a demonstrated game or GPU
failure. Before any next attempt, the private chain04 controller now retains
bounded matched/timeout menu snapshots, accommodates slow menu transitions,
and closes every observer even if an earlier close fails. Two host tests of
those actual controller functions pass. These chain04 changes are not yet
hardware-validated and do not alter the60s gate.

Next inspect the remaining route/landing failure evidence and collect any
missing live collider/menu metadata outside performance windows before another
bounded pair; do not blindly repeat the unchanged failing chain03 procedure.
Clean repeated same-state gameplay, late active memory edges, real-game pixel
correctness and the original promotion/regression thresholds remain pending.

### Evidence And Cleanup

The private `poki-native-owner-20261108/actual-game-ack-summary.json` has SHA256
`59e5e9e88ce7009e5349857497a8c9312823fbc6004a585fd1b450bb66b64c79`.
It verifies frozen controller copies, matching chain03 sources, all final
contacts, and distinct complete/partial windows. Its gain percentages remain
null and memory acceptance remains false.

Every trial returned owned processes, modules, planes and forwards, matched
original user-data hashes, passed native ownership/kernel continuity checks
with no new kernel faults, and restored the qualified ordinary g13 package.
Y02 was verified asleep after the final restore. The bounded Chromium log
scan did not find the covered context-loss/GPU-crash/OOM patterns; this is not
an exhaustive rendering proof. Y07/Orange remained untouched. No main merge,
push, release, ordinary-driver promotion or goal completion occurred.

## Paired Chain05 And Admission Interruption, 2026-11-08

Previous goal work made progress through scoped dev commits and actual gameplay
evidence; it was not a completed optimization. This continuation operated only
Y02, reusing the qualified v3 artifacts before any production source changed.
No engine build, new version, barrier change or driver-default promotion ran.

The physical controller now prefers a proven clear adjacent lane over an
avoidable low-car jump or duck. Blocked lanes, landing checks, measured ramps
and tutorial vertical cues remain enforced. This is test guidance, not a browser
or game modification. Commit `c15a2e4` includes the actual guidance and fixtures;
43 focused Poki tests and five strict game-window tests passed.

Chain04 never started the browser: its installation exceeded the private RPC's
generic40s deadline. The ordinary package was successfully restored with data
unchanged. The collector's installation command alone now uses the existing
launcher-test180s bound, with one attempt, the same explicit Y02 serial, checked
remote exit status and unchanged post-install hash/contract checks. Three tests
of the actual private controller functions pass. Chain05 then installed and
started normally; no installation retry is included as game evidence.

### Bounded Actual Results

| Source-identical chain05 | Normal-running duration | Game updates/s | Complete60s | Directional contacts |
| --- | ---: | ---: | --- | --- |
| g13 /1 |27.304s |13.222 |No |18/18 |
| g13 /2 |2.508s |13.155 |No |2/2 |
| g13 /3 |38.545s |16.007 |No |16/16 |
| Conservative g29 /1 |36.909s |20.429 |No |19/20 |

All four attempts ended in actual collision/menu state, not a complete running
minute. The g29 subsequent Return did not leave the results panel within the
bounded30s observation; both the clicked known button and unchanged active
results UI are retained. No extra blind click, ad or payment was attempted.
There is no accepted FPS/P95 comparison or same-state post-window memory pair.
The first g13 round also has a roughly673ms scene-observation-to-command delay;
it does not establish which native/JS component caused that stall.

The summary now preserves contact mismatches as failed evidence instead of
aborting before writing the entire report. Ordered incomplete contacts cannot
be accepted, even if a raw duration gate were to pass. Source inventories are
identical between the two chain05 cohorts, and their frozen source copies still
match their recorded hashes. The private report is
`poki-native-owner-20261108/actual-game-ack-chain05-summary.json`, SHA256
`9568e140a54850007c26d43eeb63a533b5ddd7156f8c338676e53d6e41516481`.
It records55 complete contacts from56 directional commands and zero accepted
windows; gain percentages remain null and memory acceptance remains false.

### New Attribution, Not A Gate Bypass

At the missing g29 contact, Weston first reports unloaded host-scene evidence,
cancels pending input and reports `io-error` with no pixel-read duration. Shortly
afterward it receives a valid clear host scene and re-enables input. The contact
does not appear at the subsequent system-edge/decode/delivery stages or in the
trusted canvas observer. The next contact is present. Thus this loss occurs
before final-motion delivery, unlike a truncated final MOVE. The earlier94/94
result remains valid for its own trials, not a universal no-loss guarantee.

The old log cannot distinguish a transport failure from stale/future evidence,
wrong ownership or shape. The500ms native scene expiry and100ms JS heartbeat
make a stalled publisher a plausible hypothesis, not a proved cause. No expiry
was extended and no stale authorization was reused. Source now records only a
valid-to-invalid transition in diagnostic mode: transport success, observed and
current monotonic times, expected/actual dimensions and bounded scalar shape.
It adds no input text, URL, per-frame IO, polling or permission renewal.

`test_evdev_seat.sh` passed with ASan/UBSan, including72 actual authority cases
and the new expired/missing/wrong-size/future-scene observations, no repeated
invalid-state log and ordinary-mode silence. Shared decoder, final-motion,
gesture, admission, clock, asynchronous readiness, visibility and descriptor
cleanup checks also passed. This is source-level diagnostic coverage, not a
hardware fix or a new performance measurement.

The only new production input fingerprint is `chromium/platform/pen-input.c`.
Existing v3 envelopes remain historical tested artifacts and **must not be
used for a new current-source installation after this change**. Next refresh
the affected platform/runtime/package bindings before a bounded diagnostic
trial, capture the exact authority rejection and investigate publisher latency
without weakening system-panel/foreground gating. Do not repeat the unchanged
failed autoplay or silently promote partial g29 observations.

Both actual chain05 holders passed native owner/kernel continuity with no new
kernel faults, returned processes, owned planes/modules and forwards, matched
original user-data hashes and restored the qualified ordinary g13 package.
Final census found no browser, supervisor, Weston, owner or installer process,
no browser-loaded GPU/heap module and backlight asleep. Y07/Orange were not
operated. No release, main merge or push occurred; the full goal remains active.

## Rebuilt Scene Diagnostic And Native Policy, 2026-11-08

Previous goal turn made progress through the observed host-authority loss,
scoped diagnostic code and tests. This continuation rebuilt only the affected
platform and refreshed actual runtime/package bindings; the engine, media,
driver bytes, stock GPU KOs and allocator sources were unchanged. Y02 only
was operated. No Ninja, full release matrix, application-version change or
ordinary-driver promotion was needed.

### Real Build And Installation Binding

The cooperative backend build in private `poki-host-scene-20261108/platform`
produced `pen-backend.so` SHA256
`71d173edc8e9270f96451d17921ff073c937258e442756427cf7c30bf6927489`.
Both new g13/g29 runtime manifests differ from their v3 payloads only at
`modules/pen-backend.so`. Engine SHA remains
`ff691f204812e24636d5719676f6f78be34b2afd123409c6e8cf67e7e12c4dfe`.
Assembly checked the existing ABI, dependencies, source/license and module
bindings. Fresh package launch contracts passed before installation. Final
read-only hashing of the restored device backend matches the new build above.

New ordinary g13 package SHA256 is
`578597273bdafeed2ef21d6bcd99e1fd2b082a8bb90fc2431dd297fc2c79b027`;
conservative g29 diagnostic is
`5fb1bfb574b5b32dc23613d06235da8d00a641745af7f1147abcd40b750a18f7`;
g29 native-policy diagnostic is
`2df6fed9c2ce01a5c6c372f47d538e2ef6a89ef5e6480dbd3c47e4f652a7b8ae`.
All are local1.0.7 envelopes, not new releases. The two g29 runtime manifests
are byte-identical. Their application properties differ only at
`browser_webgl_sync_experiment=baseline|driver-default`; framework-generated
certificates also differ. No arbitrary ANGLE feature override was admitted.

Actual GPU argv inspection confirms the conservative cohort forces the old
barrier feature, while native policy has the pinned g29 experiment and no
enable/disable ANGLE feature overrides or timing flag. The existing g13-only
workaround remains in engine source. Native g29 uses that version-aware default,
not a new draw-counter heuristic or deletion of the legacy workaround. Both
cohorts retain the same resolution, quality, refresh, JIT, isolation and baseline
memory policy. Collector policy admission was extended between runs; frozen
versions are retained rather than called identical controlled collectors.

### Bounded Gameplay Evidence, Not Promotion

| Cohort /attempt | Eligible ground duration | Game updates/s | KMS interval P95 | Complete60s |
| --- | ---: | ---: | ---: | --- |
| Conservative g29 /1 |46.013s |21.841 |83.917ms |No |
| Conservative g29 /2 |15.143s |26.414 |67.204ms |No |
| Conservative g29 /3 |43.286s |27.515 |67.194ms |No |
| Native g29 /1 |22.972s |26.075 |67.226ms |No |
| Native g29 /2 |33.652s |32.241 |50.505ms |No |
| Native g29 /3 |11.704s |31.100 |50.515ms |No |

KMS coverage is the independently recorded presentation interval and can be
shorter than the game observation span; do not substitute the two denominators.
All attempts ended at real collisions. Native attempt1 also has an earlier
27.749s ground window rejected at state3, followed by a new ground window. The
observed transition rises to8.25m, advances roughly30m/s and later lands, matching
the separately observed flight constants; it is not a renderer stop. State3
still remains excluded by the unchanged strict ground gate. Do not join those
segments or count the80.45s mixed round as a complete ground-performance sample.

No same-state post-window memory endpoint or peak was accepted. No game FPS,
P95 or memory improvement percentage is promoted from these short windows.
The native-policy fragments justify continued driver-policy investigation,
not switching the ordinary g13 package or claiming the full goal passed.

### Touch And Metadata Boundaries

All95 directional commands across these cohorts have ordered, trusted original-
canvas contacts with complete final MOVE/UP coordinates. Invalid/overflow
observer counters are zero. Neither cohort records a new host-scene rejection
or blocked gate. This did not reproduce chain05's authority interruption and
does not explain or fix it; the diagnostic remains available for recurrence.

Menu input is now retained before/after each physical tap. Several Return
contacts have DOWN/UP in the same App frame, while their native wire duration
is125--128ms; those transitions nevertheless succeeded in this run. This is
another reason not to equate same-App-frame delivery with a universally lost
click. It does not prove the earlier failed Return was delivered or consumed.

Commit `b2e7f29` adds bounded idle-only configuration observations in the exact
original frame context. The actual JavaScript tests reject active/hidden
sampling, avoid property getter invocation and source-body capture, limit
tree/object output and refuse a malformed context/result. Output limits are
now explicitly incomplete (`243f7ef`); the frozen first hardware version only
marked traversal limits, so a missing later field/method is never evidence of
absence. All47 focused Poki tests pass; six effective native-policy switch
tests and five tests of the actual private controller functions also pass.

The first idle snapshot identifies runner input handlers including
`onUpdateDetectSwipe` and `MAX_TIMEOUT=0.1`, capsule radius0.25/height1 and the
runner's0.32 lane-change configuration. This is read-only configuration, not a
proof of method semantics or a reason to widen native touch thresholds. The
bounded output shows collider-specific duckability exists, but it does not
map every collider's rule; current name-based test guidance and late ramp joins
still require actual path/landing evidence before correction. The game itself
was not modified and no method name was executed as an editing/debug action.

### Continuation And Cleanup

The private `policy-and-authority-report.json` SHA256 is
`a79cc9d238fa24ea44fa52647ef79b93e9daeca48182ac994d86a7a781949300`.
It verifies frozen observer sources, runtime identity, actual policy flags,
all95 final contacts and native owner/kernel return. It retains zero accepted
minutes, null gain percentages and false memory acceptance. Original failed
and slower samples remain in their own evidence directories.

Both trials passed native ownership/kernel continuity with no new kernel
faults, returned all owned resources, preserved original data hashes and
restored the new qualified ordinary g13 package. The covered Chromium-log
patterns did not report GPU-process exit, context loss, fatal or OOM; this is
not an optical/pixel correctness certificate. Final device census found no
browser/supervisor/Weston/owner/installer, GPU/heap modules or ADB forwards, and
the backlight is asleep. Y07/Orange were not operated.

Next correct only the supported test-route/landing assumptions and the
blocking post-window memory observation, then obtain complete matched ground
windows. Keep the host-scene diagnostic for an actual recurrence; do not loop
unchanged tests just because the earlier loss did not recur. No release,
push, main merge, goal completion or default-policy promotion occurred.

## Nonblocking Active Resource Edges, 2026-11-08

Previous goal work made progress through actual native-policy observations,
rebuilt scene diagnostics and95 complete contacts. It did not satisfy the
matched performance goal. This continuation addresses the confirmed collector
confound: it previously stopped physical guidance while synchronously querying
end memory, frequently observing a collision/menu instead of an active endpoint.

### Source And Actual Controller Changes

`0fd65bf` adds `ActiveMemoryEdge`, used by the new private physical controller
for both start and end resource edges. Only one read-only job is in flight.
The sampler uses one3s absolute ADB deadline across all reads, rather than40s
per command. Caller polling never waits for an unfinished job. A completed
job needs an original-owner normal-game observation before submission and a
new observation whose request started after the job finished. Intermediate
phase/owner/clock changes, reused pre-control data, stale samples, exceptions
and cancellation reject the edge. Late completion cannot revive a cancelled
edge; controller teardown joins its bounded worker before owned-resource cleanup.

This is observational bracketing, not an atomic system-memory snapshot or a
claim that every instant between observations was inspected. Core and extra
owner PID births are still compared independently. No process is suspended,
no current framebuffer/sample is freed, and no cache, swap or GC policy changes.

The60s FPS interval now freezes its first/last sample indices, frames and game
update rate before starting the after-query. Physical guidance and scene reads
continue while that query runs; later frames cannot extend or inflate the
accepted window. `5dc9aa0` includes the actual strict game-window dependency and
the bounded summary. `f02e5e5` commits its existing strict admission regression
cases as a directly related prerequisite, not an unrelated tree cleanup.
Source fixtures use the real `GameExperimentWindow`, including partial,
phase-change and wrong-endpoint rejection, rather than a second window model.

`3b72577` adds only scalar, getter-free collider flags and a game performance
clock to the passive observer. False, absent and inaccessible values remain
distinct. Current game config now confirms, for example, bus/car obstacle
flags and ramp non-obstacle flags without deriving them from prefab names.
This does not yet change route decisions or invoke game editing/debug methods.

### Qualified Artifacts And Short Hardware Checks

No production input changed from the preceding rebuilt platform. The engine,
runtime, GPU stage, stock KOs, native allocator and ordinary g13 envelope were
reused only after current-source launch verification. A current-source g13
diagnostic envelope was necessary for the paired mechanism check; its SHA256 is
`c90a709d98cacd9d5d4875d3702c801dd53f23ad6538b6d10a3f4286c5230c2e`.
It retains the same diagnostic limits/data tag and conservative g13 policy.
g29 retains the prior explicit native-policy envelope. No engine build,
application-version change, full release matrix, push or main merge occurred.

The checks deliberately stop shortly after two active memory edges. Their
measurement is `active_memory_edges_only_not_FPS_acceptance`; the unchanged
60s gate reports insufficient duration and no game FPS pass.

| Check | Start query | After query | Fresh normal post-observation | Result |
| --- | ---: | ---: | --- | --- |
| Initial g29 edgecheck01 |1.335s |Not submitted |No |Rejected owner mismatch |
| g13 edgecheck02 |1.304s |1.221s |Yes |Mechanism passed |
| Native g29 edgecheck02 |1.301s |1.258s |Yes |Mechanism passed |

The initial after-query used the pre-window owner subset instead of the full
window owner with renderer identities. The real edge correctly rejected it
before submitting any query. Its failure is retained, not called a GPU fault
or a successful test. Both after-query sites now use one actual handshake
function, with a caller-level host regression covering full owner propagation.

The corrected g13/g29 checks retained7/6 post-window scene observations, with
multiple complete observations inside the still-running worker. No new hazard
necessarily needed a physical command during those particular jobs, so do not
claim a measured input-to-photon improvement. Both after-memory phases and all
core/extra owner identities remained valid. Their early-game PSS+SwapPss values
are not matched long-running/peak samples and do not establish the5% memory gate.

### Evidence, Limits And Continuation

The private `poki-async-memory-20261108/active-edge-report.json` has SHA256
`98cf6a049232ec076f3ec183258544fb3ec9d84af6219f45c590adc15caabc1f`.
It checks frozen source copies and actual timestamp ordering, preserves the
failed first handshake, and keeps accepted60s count zero, memory difference
null and memory acceptance false. The earlier gameplay windows are unchanged.

All56 focused Poki tests, five strict game-window tests and four tests of the
actual private bounded sampler/phase/owner adapter pass. These host checks do
not certify the still-unexercised full60s post-query controller branch; the
real shorter checks exercise its same edge object/handshake without claiming
performance acceptance. No new engine/native code requires a full release run.

Next use the collected physical lane acknowledgements to bound a conservative
lateral merge distance, rather than assuming the0.32 game configuration's units.
The known failed side entry had only about2.43m before a ramp. Keep unknown or
late ramp entries conservative, retain actual roof/landing rules, and obtain
complete matched game windows after any supported guidance correction. Do not
repeat unchanged failed autoplay, join flight/ground fragments, or lower the
60s/FPS/P95/memory thresholds to manufacture acceptance.

Each check returned native-owned processes, planes, modules and forwards,
passed kernel continuity without a new fault, restored the ordinary qualified
g13 envelope and matched original user-data hashes. Final Y02 census found no
browser, supervisor, Weston, owner or installer process, no browser GPU/heap
modules or forwards, and backlight asleep. Y07/Orange were not operated. Full
game performance, pixel correctness and promotion remain unachieved; goal active.

## Measured Gesture Reach And Phase Admission Audit

The next source batches are committed on `dev`: `72fdc30` calibrates lateral
reach from positively observed physical gesture responses, and `78b0d65` uses
explicit collider duckability and separately acknowledged duck responses.
Unknown response distance is not a zero-cost lane change. Late side-ramp
entries remain hazards; source fixtures do not certify the new route planner
as a completed device performance fix.

The private `poki-lateral-entry-20261108` pair used the frozen `72fdc30`
controller, before the duck-route change. All51 directional commands had
complete trusted contacts. The longest strict admitted fragments were32.192s
for g13 and35.071s for native-policy g29; neither provides a valid60s window.
The replay report SHA256 is
`a19411d2af1a452fd13bc8b326e7f25cac85f3f36e33d6fc83bd54e62b6f5bd5`.
Its counterfactual duck-route replay is host evidence only, not new gameplay,
survival, FPS, P95 or memory acceptance. No driver has been promoted.

The numeric phase admission itself needs independent verification: historical
observations contain flight state3 followed by normal running, while existing
strict performance windows accept only2. Do not retrospectively join rejected
fragments or treat every transition to10 as proved death. Admission remains
unchanged until actual phase, visibility, pause and ownership conditions are
verified together.

`a3c1363` and `7a9128a` add a bounded, read-only phase-query diagnostic. It parses
the two named query bodies in a host AST whitelist without executing them.
Only hashes, numeric/boolean observations and proof metadata persist, not the
function bodies. Explicit enable guards produce conditional truth tables,
never an assumed-true unconditional admission mask. Unsupported expressions
fail closed, including in otherwise unreachable branches.

Both Y02 `poki-phase-model-20261108` probes completed and restored the ordinary
g13 package. Query02 still reports `unsupported_expression`, specifically a
`MemberExpression` in `getIsAliveAndActive`; the public enable guards do not
explain the actual remaining dependency. This is a failed semantic proof,
not evidence of a GPU fault or permission to relax the60s gate. Preserve that
result and identify the missing dependency before another changed-input probe.

All69 focused `test_poki_*.py` tests pass. This batch required no engine build,
release, full device matrix, push or main merge. The final read-only Y02 census
found no browser/supervisor/Weston/owner/installer process, no browser GPU or
heap modules, no ADB forwards, and backlight sleep state4. Trial records confirm
unchanged original user data and restoration of the qualified ordinary package.
Y07 and Orange were not operated. Actual matched game performance and driver
promotion remain pending; the optimization goal is still active.

## Actual Query-Scope Phase Semantics

This continuation made concrete progress on the known collector confound,
without changing the engine, barriers, input thresholds, rendering quality,
memory policy or default driver. Changes are scoped dev commits:
`cd0e463` reports bounded member dependencies, `bbbd92b` binds explicit enum
inputs, `ff84e29` inspects the retained query's lexical data binding, and
`0078bb8` checks shadowing before accepting any similarly named global enum.

Y02 query03 identified the missing member as `MoveState.IDLE`. Query04's
global-object-only snapshot remained unsupported: the actual binding was not
on window. These are preserved failed proofs, not successful gameplay windows.
Query05 resolved the enum from the actual function's scope using CDP data
descriptors. It first matched the retained method body hash to the original
probe, never invoked either game query, and released the temporary remote
object group in finally. Other scope bindings and function bodies remain
ephemeral; the evidence contains only the admitted scalar metadata and hashes.

The two method fingerprints remain:

- `getIsAliveAndActive`:
  `ed6d9873f46837adee9c9d05429c73f3dbe32dc1621487af14df7c8f833b8d23`.
- `getIsDeathOrDying`:
  `4238ec1fd6c21b6925f1bd4d4c6175a346e146e038e48e05757f7b6d3606d2d7`.

With actual `MoveState.IDLE=1` and `MoveState.DYING=10`, the bounded AST proof
returns active modes2 through9, death modes10 through64 and no overlap in its
explicit integer test domain0 through64. This proves the predicates' semantics
over that domain; it does not prove that every integer in the domain is a real
defined state. Observed flight3 must no longer be called death/non-running
solely for not equalling2. The old observation of a later return from10 also
does not prove that a death-free window continued across it. No historical
fragments are joined or retrospectively accepted.

Private query result SHA256 values under `poki-phase-model-20261108`:

| Probe | Result | Result SHA256 |
| --- | --- | --- |
| g29-query03 | Unsupported member identified | `1aa2c2d9913a0cb2ee3544eac58ff64b774c9f6236e563144871a754a37de174` |
| g29-query04 | Global-only binding unavailable | `ff7dcbbe220ddb47a4428d66557d6f9b17e73e705d3a265fa77f8a07e094ea63` |
| g29-query05 | Pure query semantics proved | `f9f22618795b8c0dafad9c3bf5d77a79989f8946c15d43819e605457f226f780` |

All three reused current-source-qualified diagnostic and ordinary envelopes;
no browser/platform rebuild, new package generation or release occurred. The
small read-only process-map helper was independently rebuilt and ABI/hash
checked. All returned owner
resources, retained kernel-log continuity without a new fault, matched original
user-data hashes, restored the ordinary package and returned Y02 to sleep.
The final independent census has no owned browser/Weston/supervisor/installer,
no browser GPU/heap modules, no forwards and backlight state4. Other devices
were not operated.

The final76 focused Poki tests pass, as do23 performance-check and five strict
game-window tests. They cover descriptor-only enum reads, wrong method hashes,
accessor shadowing, near-scope ordering, scope cleanup on exceptions, explicit
constant types and source-body non-retention. `0078bb8`'s additional global
shadowing branch is host-tested, not an additional device trial. Admission has
not yet changed: this is not the25% FPS/20% P95 or same-state memory acceptance.

Next bind the proved method/enum identity to the retained game observer, verify
its continued liveness and foreground/menu/pause conditions, and report real
phase mix rather than comparing a flight-heavy window to ground-only play.
Keep undefined modes rejected. Then exercise the already-source-tested duck
guidance in new, complete matched cohorts. Retain all earlier rejected windows
and the ordinary g13 rollback; the goal remains active, not achieved or blocked.

## Retained Phase Observer And New Bounded Cohorts

`1c7dc58` fixes a source-delivery omission: the committed strict game-window
subclass depended on base `owner_fields` that had remained only in the dirty
worktree. Executing the HEAD module reproduced an AttributeError. Its direct
prerequisite is now committed; importing the committed module succeeds. This
does not sweep unrelated migration changes into dev.

`c8c8f1e` adds explicit bound running/flight admission. Before sampling, both
original query hashes must pass the actual AST proof and both function scopes
must resolve to the same enum object. A retained observer checks original
method/prototype identity and the enum's data values without calling the game
queries. Observed identity/value changes permanently revoke that binding.
Foreground focus, original app/root/runner/canvas, enabled script/component and
controller, timeScale1, completed tutorial and three known inactive menus are
required. Only actually observed modes2 and3 are admitted, not all2 through9.
The default unbound collector retains its old strict2 behavior.

The new summary keeps phase-bracketed running/flight samples and transitions
separate. It does not claim atomic transition timestamps, pause completeness or
equivalent workload from a matching mode alone. Lexical scopes are inspected at
initial binding; per-sample checks cover original query references and retained
enum data, not an atomic repeat of the scope inspection. Physical pause and
actual-flight validation of this new observer remain pending.

### Actual Y02 Results

The private `poki-bound-phase-20261108/g29-edge01` short check passed both
original-function/enum bindings and live enabled/timeScale/foreground checks.
Before/after resource edges completed; the after query took1.142s while six
further scene observations were retained. Its gate correctly rejects the1.388s
interval as insufficient duration. This verifies the mechanism, not60s FPS,
input-to-photon improvement or cross-driver memory acceptance.

Then the same frozen controller and phase proof ran g13-game01 and g29-game01,
at most three attempts each. No rendering, driver bytes, native input policy,
resolution, quality, refresh, JIT, isolation or memory setting changed. The
normal g13 rollback and explicit native-policy g29 envelopes remain qualified
existing artifacts; no new AMR or engine build was produced.

| Cohort / attempt | Archived eligible duration | Complete direction contacts | Completed60s |
| --- | ---: | ---: | --- |
| g13 /1 |41.642s |17/17 |No |
| g13 /2 |31.692s |14/14 |No |
| g13 /3 |8.475s |3/3 |No |
| g29 /1 |31.077s |16/16 |No |
| g29 /2 |0.485s |0/0 |No |
| g29 /3 |46.735s |14/14 |No |

All observed eligible samples were mode2; new flight admission was not exercised
on hardware in these cohorts. Each run ended in actual collision, not a
phase3 rejection or new GPU fault. The g13 first failure retained the delivered
right gesture and resulting x=-1.25 position, followed by an outer-lane truck
and a low car in the adjacent lane. That is an observed test-driver route trap,
not evidence of a missing final MOVE/UP. The later subsecond g29 attempt issued
no direction command; it cannot be used to blame or validate gesture response.

The fragments range14.15--19.01 completed KMS/s for g13 and24.01--33.13 for
the two substantial g29 fragments. They have different routes/durations and
are NOT matched FPS/P95 gains. All same-state end-memory comparisons remain
unaccepted. Across the mechanism plus formal attempts,71/71 issued directions
match trusted original-canvas contacts with final MOVE equal to UP, no input
overflow/invalid record and no remaining contact. This covers the captured
final-displacement path, not every future swipe or game-action interpretation.

The audited private `bound-phase-report.json` SHA256 is
`822b2acfe9d404ba66ee6c80ab1061f304770bf99821a84b2a48b12d39d79093`.
It verifies frozen source copies, identical formal controller inputs and phase
proofs, and all cleanup/data/ordinary-restore results. Its accepted60s counts are
zero, comparative gains null and memory/promotion acceptance false.

### Clock Correction And Remaining Measurement Work

The archived cohorts still use host request-start time for their game-window
durations. Comparing their actual device observation clocks shows endpoint
differences of about-18.3 to+21.7ms; no rejected interval becomes a valid minute.
`d218066` makes future bound windows use the original device performance.now
clock for both admission and game-update rates. Host request span remains a
separate diagnostic. Regression covers host60s/device59.9s rejection, distinct
clock origins, absent/inconsistent clocks and immutable FPS endpoints while
waiting for native counter coverage. The private actual controller now uses
that clock too, but this new path has NOT had another hardware trial. Old raw
files and their validation outcomes are not rewritten.

Actual observer body means were about9.3--10.6ms in the substantial fragments,
with maxima up to24.6ms. One g29 RPC took1206.8ms while its body took8.4ms;
transport/queueing delay is therefore distinct from observation execution.
Neither measurement proves exclusive CPU cost, a GPU stall cause, or input-to-
photon latency. Local V8 scope-iterator source inspection did not establish a
global deoptimization cause; do not claim it did. Before another unchanged
autoplay batch, split observer phase/geometry cost and reduce only demonstrated
overhead, then address the recorded route traps or acquire qualified manual
windows. Do not hide these costs, exclude stalls to inflate FPS, relax60s or
compare flight-heavy play to ground-only samples.

All85 focused Poki tests,23 performance checks, five strict-window tests and six
actual private-controller tests pass. Host tests cover flight, pause rejection,
enum/method replacement, shared-object binding, cleanup on failed second bind,
clock choice and the first-complete FPS latch. The latch's full hardware60s
branch remains unexercised. No full release matrix, main merge, push or release
ran. Every Y02 trial restored ordinary g13 and original data, returned owned
resources and retained kernel-log continuity without a new fault. Final census
shows no owned browser/Weston/supervisor/installer, browser GPU/heap modules or
forwards; backlight state4. Y07 and Orange were not operated. Goal active.

## Observer Cost, Native-Policy Regression And Cold Stall

The following scoped changes are committed on dev, not held only in the dirty
worktree: `d90228c` adds opt-in observer stage timing; `eae37c6` adds a bounded,
read-only same-task lookup comparison; `e140a51` rejects unknown diagnostic
fields and documents the rejected candidate. Normal sampling retains native
lookup and its original two clock reads. Timed samples cannot qualify as formal
game performance windows. No game methods or resources were modified.

On Y02, g29-cost01 retained30 active samples: mean observer body9.79ms,
tutorial-name lookup6.52ms, geometry scan2.63ms and phase checks0.193ms.
g29-lookup01 then compared native and iterative queries in the same task,
alternating their order. All70 recorded comparisons matched, including30 active
samples. Native mean7.40ms beat iterative9.83ms; iterative was slower in both
orders. The candidate is NOT promoted. These are diagnostic elapsed times,
not exclusive CPU measurements or accepted60s game results.

The current native-policy g29 artifact also completed a new local regression
against g13, with identical frozen fixtures/controller: three20s dense-page
windows and three20s mixed-WebGL windows per configuration,12 complete windows
in total. Median results:

| Fixture / metric | g13 | g29 native policy |
| --- | ---: | ---: |
| Dense JS updates/s |29.745 |29.845 |
| Dense JS interval P95 |34.1ms |34.1ms |
| Dense completed KMS/s |29.988 |30.088 |
| Dense KMS interval P95 |67.141ms |67.148ms |
| Mixed WebGL JS updates/s |30.046 |30.046 |
| Mixed WebGL JS interval P95 |33.9ms |33.8ms |
| Mixed WebGL completed KMS/s |29.699 |30.032 |
| Mixed WebGL KMS interval P95 |50.430ms |50.470ms |

Both scoped fixtures pass the5% median non-regression checks. They deliberately
cap their own workload at30Hz; production refresh was not reduced. This is not
the actual-game25% gain, broad WebGL compatibility or physical pixel acceptance.
Owner-inclusive end-edge PSS+SwapPss medians were306.45/314.58MiB for dense and
295.59/258.60MiB for mixed, g13/g29 respectively. These are edge states, not peak
or equivalent-game memory acceptance. Mixed GPU-process CPU derived from process
edges fell from124.58% to36.45% of one core; edges include surrounding work and
do not isolate driver bytes, barriers or GPU hardware utilization.

The input audit now covers92/92 recorded completed direction contacts. Trusted
canvas-targeted DOWN, final MOVE and UP have the same contact ID, increasing
sequence and matching final displacement. This validates the captured delivery
path, not every future swipe or the game's interpretation of it.

### A Real Stall Remains Unresolved

Reanalysis of the archived g29-game01 first attempt found a1410.850ms gap
between successful KMS completion records. Across the nearby game observations,
only seven app frames advanced over1.813 device seconds. The slow RPC took
1206.83ms while the observer body took8.40ms. Bounds from all175 recorded
request/body/response observations, assuming approximately equal clock rates,
place1190--1196ms before that body; native input clock bounds place the long
KMS gap in the same host-time region, with97.47ms alignment uncertainty.

Thus this instrumented run contains more than a delayed remote response.
The maximum recorded successful atomic call was23.16ms, not1.41s, but this
does not exclude upstream preparation, fence, scheduling or failed paths.
The preceding resource edge reported MemAvailable93616kB; it was not sampled
during the gap. GC, shader compilation, swap and GPU synchronization remain
unproved, and instrumentation-induced effects remain possible. There is no
ordinary uninstrumented reproduction yet.

`6e3bd80` adds opt-in process minor/major fault counters from the already-read
stat record, with no additional proc reads. Default sampling is unchanged;
unsupported native-probe combinations fail before IO. Three focused tests pass
for field positions, validation and single-read behavior. A read-only live Y02
format check passed; its cumulative counters are not historical stall evidence.
Future private resource edges opt in, but old missing counters remain unknown.
Next capture bounded PID-birth-bound task/CPU/fault/pressure evidence around
the stall before choosing a rendering or memory fix. Do not repeat unchanged
autoplay, force GC, alter swap or claim the slow iterative lookup fixes it.

### Evidence And Delivery Scope

Private reports, not committed device logs:

| Report | SHA256 |
| --- | --- |
| `poki-bound-phase-20261108/observer-cost-report.json` | `cac04829d342b9715c5270c9700e10a43682f8a50418f08689cb6c446a4fb083` |
| `poki-native-regression-20261108/native-local-comparison.json` | `58d018ec72076931558fc2905ff1a52525052519267032a7554b9bde7990ed0c` |
| `poki-bound-phase-20261108/cold-stall-report.json` | `b4a23b6fa2ed7fbb3af918a942e3df3aca697b3327fdbd22a86b00461c2da500` |

Final focused checks pass:92 Poki tests,23 performance checks, five strict-window
tests, three fault-counter tests and six actual private-controller tests. No
full release matrix, engine/platform rebuild, new AMR generation, main merge,
push or release occurred. Qualified diagnostic artifacts were reused; the small
read-only map helper was rebuilt and verified separately.

Every new Y02 trial restored ordinary g13, preserved original user-data hashes,
returned owned resources and recorded no new kernel/GPU fault. Final independent
census found no owned browser/Weston/supervisor/installer, browser GPU/heap
modules or forwarding; backlight state4. Y07 and Orange were not operated.
Matched complete actual-game windows, equivalent-state game memory and final
promotion remain pending. The optimization goal stays active.

## Bounded Task/Pressure Capture On Y02

`7b7bb9a` adds a standalone, read-only native sampler and strict host decoder.
It checks the browser session and each selected executable/PID/birth before and
after observations, with fixed storage, a finite deadline, no catch-up IO burst
and no per-sample output. It never uses ptrace, signals a peer or reads webpage
text. Main threads and initially discovered Compositor/VizCompositorTh threads
are explicit; other and later-created threads remain unknown. Signals cancel
the collector, not the target. Missing kernel counters remain null.

A further real C fixture deliberately burns CPU on a worker while its main
thread sleeps. It reproduced an accounting error in the initial diagnostic:
process stat totals were being reused as main-thread counters. `a27ce09` fixes
this by reading task/TID/stat even when TID equals PID. Protocol2 rejects old
protocol1 rather than silently reinterpreting those fields. Six focused tests
exercise the actual CLI/parsers under ASan/UBSan, session replacement, owner
exit, cancellation, invalid identities and distinct process/thread CPU.

The first hardware pilot, g29-task01, used protocol1 at100ms and consumed
21.69ms collector CPU over1.002s, exceeding the predeclared2% single-core budget.
It stopped before the longer capture, restored ordinary g13 and retained its
failure evidence. Its main-thread count column is invalid for thread
attribution; it is not a performance or successful diagnosis window.

g29-task02 uses corrected protocol2 at200ms. The2s pilot passed the same CPU
ratio budget. The45s capture retained225 samples, zero missed deadlines,
421.68ms collector CPU (0.937% of one core), a4.34ms maximum individual read
interval and1,353,600 bytes of fixed sample storage. CPU excludes final JSON
serialization and transport; the total controller remains instrumented.
Source/binary hashes and frozen inputs are retained in the private receipts.

### Phase Matters To The Diagnosis

The largest completed KMS intervals during the capture were1377.15,1293.26 and
990.82ms. All preceded the first observed tutorial-complete active segment;
they must not be presented as steady-gameplay FPS. In a1.600s proc bracket
around the largest interval, Renderer process CPU was160.0% of one core and
its main thread88.8%, with151/80 process/main major faults. The main thread was
observed runnable in all nine bracket samples. GPU process CPU was8.13%, GPU
main3.75%, and Weston was mostly in epoll. This is consistent with an upstream
Renderer bottleneck in this instrumented cold phase, not proof of a particular
GC, compile, IO or driver cause; low GPU-process CPU is not hardware utilization.

After tutorial completion, all130 recorded scene observations remained in
bound mode2 with foreground/focus and the known menus inactive. Using all
physical-input and capture clock bounds gives98.98ms host/native alignment
uncertainty. Intervals wholly inside that observed active segment have maxima
167.93,151.20 and151.18ms. The longest's approximately400ms proc bracket has
Renderer main85.0% single-core CPU and no main-thread major fault, GPU process
32.5%, and Weston2.5%. Brackets extend beyond the exact gap and sparse runnable
states do not identify executed code. These shorter warm stalls remain real
diagnostic work, not an accepted improvement or evidence that warm play is fixed.

Y02 does not expose memory PSI or task schedstat. Its vmstat interface omits
the requested swap/major-fault counters; these data stayed null, never zero.
MemAvailable reached77344kB during the whole capture, which does not by itself
establish memory pressure as the cause. There is no same-state cross-driver
memory acceptance. The diagnostic stopped at45s with27.758s admitted active
duration; it deliberately cannot satisfy the60s performance gate. It delivered
five up, three down, four left and four right gestures, not just lane changes.
All16 commands match ordered trusted canvas contacts, with increasing
DOWN/final-MOVE/UP sequence, equal final MOVE/UP coordinates within1px and no
invalid/overflow record or remaining contact. This is delivery evidence, not
proof that every requested gameplay action was executed.

The private phase-qualified report is
`poki-bound-phase-20261108/g29-task02/phase-qualified-task-report.json`, SHA256
`70f36eb5b3234d339063274d76661e9a399011172d6dafcd5ff8d0c7f57c770b`.
It verifies frozen sources and cleanup, separates cold/active evidence and
keeps performance/promotion acceptance false. The earlier unqualified
correlation report is preserved, not rewritten into a new historical result.

Next use a bounded Renderer GC/compilation or CPU attribution diagnostic to
identify the runnable work, separately from no-trace performance windows.
Keep cold/tutorial, loaded gameplay and observation overhead separate. Do not
infer that barriers can be removed from these proc samples, or repeat the
same failed collector configuration without changing its inputs.

The92 Poki,23 performance-check, three existing fault-counter and six new
native diagnostic tests pass. Only diagnostic helpers were compiled/ABI
checked; no engine, platform or AMR was rebuilt. Qualified artifacts and normal
rollback were reused after their current-source gates. Both trials restored
ordinary g13, preserved user-data hashes, released owned modules/planes and
retained kernel-log continuity without new faults. Final independent Y02
census shows no owned browser/Weston/supervisor/GPU owner or forwarding,
no browser GPU/heap modules and backlight4. Y07 and Orange were not operated.
No full release matrix, main merge, push or release. Goal remains active.

## Short Source-Bound V8 Attribution

`fa1dbee` adds explicit short GC/compilation tracing using the fixed engine's
existing categories, not a new engine patch or runtime flag. `7028187` rejects
mismatched begin/end scopes. `31fd629` adds outer/incremental GC and pressure
scopes and exact union-overlap bounds under one uncertain constant clock offset.
Only `v8` and `disabled-by-default-v8.compile` are enabled, with a2048KiB buffer,
argument filtering, no stack sampling, no systrace and no MemoryInfra dump.
Only bounded whitelisted Renderer scopes and explicit clock markers are saved;
raw trace bytes, event args, URLs and script bodies are discarded before storage.
Version2 records its exact whitelist so absent historical fields cannot be
mistaken for measured zero work.

Seven focused tests cover privacy filtering, nested/parallel scopes, malformed
and incomplete records, identity/deadline/stream failures, clock alignment and
overlap extrema inside (not just at the ends of) the clock-uncertainty range.
Timing scopes are unioned per thread; group or parallel wall times must not be
added and described as exclusive CPU.

### Two Y02 Captures, Not A Performance A/B

Both captures reuse the same qualified native-policy g29 envelope and bound
phase observer. Each has one physical-control attempt, a20s requested V8 trace
and a45s finite proc observer. No new engine, platform, driver or package was
generated. They are explicitly excluded from game-performance admission.

| Diagnostic | First whitelist | Expanded whitelist |
| --- | ---: | ---: |
| Actual marker interval |20.465s |20.475s |
| Retained main GC scope union |864.183ms |1717.524ms |
| Retained main compile scope union |373.611ms |355.796ms |
| Largest individual retained main GC scope |74.354ms |100.692ms |
| Native/trace clock uncertainty |237.23ms |63.34ms |
| Longest fully trace-covered KMS interval |1780.13ms |1309.98ms |

The first capture does not retain outer/incremental GC and cannot be compared
numerically to the second as a GC improvement/regression. Its raw bytes were
not kept, so missing events cannot be recovered. The second keeps MinorGC,
MajorGC, incremental marking, and the selected pressure-notification/check
scopes without enabling an additional category. It observes97 scavenges and
four memory-reducing major finalizations. No selected pressure scope is retained;
that is not proof of no pressure outside the captured scopes/window.

For the second capture's1309.98ms completed KMS gap, clock-bounded overlap of
all retained main GC/compile/pressure scopes is197.69--208.64ms. Around that gap,
the approximately1.600s proc bracket shows Renderer main89.55% single-core CPU
and60 major faults. Thus most of this gap is outside the retained scope union;
it is NOT justified to label the whole pause GC, compilation, swap or Mali.
Other V8/native/game/observer work and diagnostic effects remain unaccounted.
These large gaps remain cold/tutorial evidence, not accepted steady-game P95.

The proc collector uses about0.96%/1.01% of one core over the two captures;
maximum individual read intervals are32.90/50.49ms, with zero skipped deadlines.
Do not silently carry over the earlier4.34ms read maximum or claim all observers
are latency-free. Tracing/exports and the existing controller have additional
unmeasured cost. Trace-thread IDs beyond the bound Renderer main are not
independently kernel-birth-validated.

The physical attempts end in actual collision with only24.174s and7.521s
admitted active duration. Neither supplies the matched60s FPS/P95/memory gate.
The private report `poki-bound-phase-20261108/v8-correlated-report.json`, SHA256
`778ea518a74711d7bb69a7bc66e4bb368c9b72c5137eb82c337745f6a06731ee`,
verifies the frozen source copies, versioned retained scopes, package/session
identity and cleanup. Performance and promotion acceptance remain false.

### Rejected Controller Candidate And Next Evidence

One source-only multi-step route candidate passed simplified fixtures but
failed all retained actual g29-v8scope01 failure-geometry rows: another nearer
center-lane box was missing from the simplified fixture. The candidate and its
test are archived privately in `rejected-multistep01`, not adopted or installed;
repository physical guidance is unchanged. This is a test-controller route
failure, not proof of missing final touch or a browser fix. Do not extrapolate
an earlier player position and call it an observed safe entry.

Future private controllers retain60 rather than20 of the already-returned
geometry observations in a bounded host-only deque, to capture the missing
lead-in. This adds no Renderer query or per-sample file IO and has no new
hardware validation. Before more autonomous FPS attempts, use that evidence
to qualify an earlier route. Further identical GC traces alone will not select
an optimization: bound the remaining Renderer CPU work to actual game/Wasm,
native work and the observer, then test only a supported candidate.

Final99 Poki tests and23 performance-check tests pass; these include the seven
new attribution tests, not the rejected route fixtures. No full matrix ran.
Both Y02 captures preserved user-data hashes, restored ordinary g13, released
owned processes/planes/modules and kept kernel-log continuity without new
faults. Independent census confirms no owned browser/Weston/supervisor/GPU
owner, no forwarding, no browser GPU/heap modules and backlight4. Y07/Orange
were not operated. All new source changes are committed on dev; no merge,
push, release or default-policy promotion. Goal remains active.

## Low-Rate CPU Attribution And A Controller Handoff Defect

`0ba8e97` adds explicit10ms CPU sampling with anonymized frames; `2fecb7b`
keeps unresolved/program frames and unclassified script language separate from
Wasm/WebGL/physics hints. The original retained observer function is bound by
Runtime.getProperties FunctionLocation ScriptID, without enabling Debugger or
fetching source. Observer ancestry includes calls into helpers, rather than
charging them to the game solely because the leaf belongs to another script.

The first Y02 CPU capture was rejected at script-ID parsing and restored the
ordinary package; it has no accepted profile. The fixed V8 inspector exports
CpuProfileNode::GetScriptId with signed String16::fromInteger.
`75a50f0` accepts that canonical int32 representation, keeps nonpositive IDs
unresolved and accepts exact integral protocol-double clock values. It does
not coerce arbitrary strings or guess missing metadata. `0afcdd2` explicitly
reports unobserved initialization/tail intervals without weighting the first
sample as their execution time. Eight focused tests cover these paths, graph
ownership, privacy, cancellation, clock bounds and stop failures.

### Actual g29-cpu02 Evidence

The requested20s capture spans24.413s in the returned profile. Its native
Profiler.start bracket is3844.24ms and first-sample offset3671.78ms; these are
diagnostic initialization/missing-stack evidence, not normal-browser timing
or exclusive Profiler CPU. The largest later sample interval is62.593ms and
the unobserved tail10.674ms. Native/profile clock uncertainty is711.98ms, too
wide for precise short-frame attribution.

The1645 retained sample points comprise1043 unclassified script,213 unresolved
program,97 unresolved frame,111 GC,25 observer-chain,96 Wasm URL-hint chain,
39 WebGL API-name-hint chain and21 idle points. Counts are not exclusive CPU
percentages, names/URLs are not retained, and hints do not prove an API binding.
In the largest trace-covered KMS interval after Profiler.start returns
(1830.59ms),113 points are certain under the clock bounds:96 unclassified
script,14 GC,2 unresolved program and1 WebGL hint. The observer is not a
dominant captured stack there; absence between sample points is not proved.
Do not interpret unclassified script as necessarily game JavaScript or call
unresolved_program GPU/native time.

The45s actual-game attempt has26.2524s admitted activity and cannot meet the60s
gate. All17 issued physical gestures match ordered trusted-canvas contacts,
with final MOVE equal to UP within1px and no invalid/overflow/remaining contact.
Private `g29-cpu02/correlated-cpu-report.json` SHA256 is
`e5394ea2f9767db805ccd0e49f38ab231c808b4c66463a810fd2748c159f6175`.
Its frozen inputs, session, Renderer owner, cleanup and raw-retention exclusions
are checked; performance/promotion remain false.

### Rejected Stop/Reenter Warm-Up Protocol

`g29-warm01` uses the same qualified g29 native-policy package, no profiler,
V8 trace or continuous proc observer. The45s real-play pre-run stops while the
game remains active. Its post-run PSS sample takes1.178s; the first formal
controller prologue then synchronously samples another1.155s before steering.
Its first observed hazard is only1.525 world units away. The attempt collides
after0.708s without starting a formal window; two later attempts admit only
0.8135s and2.399s. No result is accepted. Missing first-window memory is not
evidence that an owner PID changed. The protocol is retired, not repeated or
used to compare drivers. Its trial-result SHA256 is
`8e8e2d9b9e68c04011f1421e6d8d91f7cfb1ca0b80aeaf62d46256673e1ca6e3`.

For future private actors, the redundant synchronous pre-control PSS walk is
removed: it was not used by the formal gate, which already obtains fresh
before/after samples through ActiveMemoryEdge while guidance continues.
The top-level non-edge field is now explicitly null. Old PREFIX_MEMORY/idle
snapshot substitution and its dead pre-start sampling are removed, so every
resource request is live. Two tests execute the actual actor sampler/check
its prologue; the six real edge/clock/latch tests still pass. A source-tested
immutable-session native stats reader replaces repeated endpoint discovery
with one bounded read; counters/session mismatch fail without retry/fallback.
Its two tests pass. Input guards and formal freshness/phase gates are unchanged.
This is a measurement/controller correction, not a shipped browser speedup.

The next continuous game02 cohort uses those changes, no split warm-up or
profiling, and must not be compared with old observer timings as if the
protocol were identical. Reacquire both sides of any claimed game gain.
Final source results here are107 Poki tests and23 performance checks; no full
release matrix. CPU01, CPU02 and warm01 each preserved original data, restored
ordinary g13 and returned owned resources without a new kernel/GPU fault.
Only Y02 was operated. The game02 hardware outcome is recorded separately.
No engine/platform rebuild, new AMR, main merge, push or release. Goal active.

## Continuous game02: One Independently Replayed Minute

The rejected split warm-up entry is now explicitly retired before device
mutation. The new game02 cohorts use the original continuous game loop, with
no warm-up handoff, profiler, V8 trace or continuous native proc observer.
Private source fixes remove the unused synchronous pre-control PSS read and
all cached pre-control/idle memory substitution. Formal before/after resource
edges are still independently timed, phase-bracketed background jobs. A cached
snapshot can no longer be returned as a new resource request. The top-level
non-edge memory field is explicitly null, not a fabricated zero-memory sample.

The immutable current-session stats socket uses one read per observation,
without repeated endpoint discovery. The retained App/context/phase proof,
per-packet physical-input guards and process-bound resource edges are unchanged.
Two actual actor tests, six real edge/clock/latch tests and two native-stat
binding tests pass. This is a corrected observer/control protocol, so old
protocol measurements cannot serve as its matched baseline.

Both g13 and native-policy g29 reused qualified packages, with identical frozen
controller inputs and at most three attempts. Device behavior, resolution,
quality, refresh, JIT, isolation, memory policy and game logic were not changed.

| Cohort / attempt | Admitted active duration | Accepted60s | End |
| --- | ---: | --- | --- |
| g13 /1 |26.2876s |No |Collision |
| g13 /2 |8.7203s |No |Collision |
| g13 /3 |15.5928s |No |Collision |
| g29 /1 |60.0110s |Yes |Complete window |
| g29 /2 |9.5729s |No |Collision |
| g29 /3 |35.8854s |No |Collision |

The accepted g29 window has282 bound running2 observations,1589 game updates
(26.47848/s) and1596 KMS completions over the corresponding60.269s native span
(26.48124/s). KMS interval P95 is67.208ms, P99=84.058ms; mean atomic call6.552ms.
Near-identical game-update and KMS rates support the measured path rather than
FPS inferred solely from repeated desktop commits. This does not certify
physical pixels or introduce a fixed30fps cap.

Owner-inclusive edge PSS+SwapPss is535.985/556.636MiB; including the MiniApp
host it is876.948/899.749MiB. These are active before/after edges, not peaks,
and are NOT a same-state cross-driver memory pass. Missing valid g13 endpoints
cannot be replaced by its shorter collision fragments.

The independent private `game02_report.py` reconstructs the real game gate and
summary from the original device clock and retained phase proof, replays both
resource edges through ActiveMemoryEdge, verifies core/extra process identities,
and compares frozen source hashes across cohorts. It also matches all75 issued
directions (27 g13,48 g29) to ordered trusted canvas contacts, final MOVE/UP
agreement within1px, no invalid/overflow record and no remaining contact.
It excludes initial records already drained by explicit menu control. This
does not erase earlier host-scene revocation cases or prove every future swipe.

Report `poki-bound-phase-20261108/game02-report-both.json` SHA256:
`667087d750e10677e9a64729d8ff96820f44f98fc51cfcab9d81a2865b1085db`.
Its accepted counts are g13=0/g29=1; comparison, memory and promotion acceptance
are false. No25% FPS or20% P95 improvement is calculated from unequal fragments.
Further identical failed-route retries are not justified; use the richer actual
geometry history to qualify control before new matched cohorts, and retain the
current minute as evidence without changing its scope.

Both trials restored ordinary g13, retained original user-data hashes, returned
owned modules/planes and kept kernel-log continuity without new faults. Final
independent census confirms no owned browser/Weston/supervisor/GPU owner,
no forwarding, no browser GPU/heap modules and backlight4. Only Y02 was operated.
Final107 Poki and23 performance-check tests pass, plus the10 private actor/stat
tests above. No engine/platform build, new AMR, full matrix, merge, push or
release. All repository changes are scoped commits on dev; private controller
changes are separately frozen in the acceptance evidence, not shipped browser
optimizations. The full game-performance objective remains active.
