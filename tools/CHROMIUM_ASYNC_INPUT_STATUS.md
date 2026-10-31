# Readiness-Driven Input Admission

## Scope

Base `ed24c1a`, 2026-10-20. This batch connects the existing copy client's
readiness/deadline interface to the production visibility reader and configured
evdev seat. It supersedes the **synchronous-input** limitation of
[the client foundation](CHROMIUM_READINESS_COPY_STATUS.md), not its performance
or public-release nonacceptance.

Default visibility remains direct. The sealed RGA-copy capability is explicit;
no engine, refresh, driver, media protocol, geometry, keyboard backend, data or
sandbox policy changes. WPE8449 and existing user data remain untouched.

## Production Flow And Ownership

- One job retains the source mapping, source READ synchronization, scene and
  duplicated DMA-BUF through the private self-test and frame-copy phases.
  Pending work exposes no destination pixels. A completed matching ACK opens
  the destination READ lease; every scan pairs its END.
- Weston watches the actual socket, then the pidfd during retirement, with an
  absolute monotonic timer. No new polling thread, unbounded queue or extended
  per-reply deadline is introduced. Unconfirmed retirement retains resources;
  its bounded failure terminates the owned compositor rather than freeing
  buffers still used by unknown work.
- The input decoder and existing bounded admission queue preserve raw contact
  order while pending. The independent Wayland reactor continues dispatching.
  Successful completion resumes the existing timestamp-preserving replay;
  failure cancels it. Gesture expiry cannot run ahead of visibility evidence.
- Completion rechecks plane properties, the exported object's identity,
  permissions and scene geometry/freshness. Changed authority permanently
  invalidates that job, even if foreground returns before its reply.
- The request pins the actual `input-enabled` file. The sole native writer
  publishes visibility changes by atomic rename. Comparing the still-pinned
  inode/device detects a fast `1 -> 0 -> 1` between callbacks and avoids inode
  reuse. This relies on the existing atomic writer; it is not a root-proof
  security protocol or a substitute for a production sandbox.
- Watches are removed before destruction. A late reply cannot call a freed
  seat. Ordinary direct reads retain their existing conservative behavior.

Only RGA **waiting** is removed from the main loop. Spawn, fresh DRM queries,
source cache synchronization, mapping, destination sync and alpha scanning
still have synchronous costs. A disabled/unsupported copy path can perform a
direct scan after safe retirement. This is not a claim that every input or
kernel operation is nonblocking.

## Real-Source Regression Tests

`chromium/tests/test_evdev_seat.sh` runs production decoder, gesture, admission
and seat code under ASan/UBSan on the host's real Wayland event loop. Pixel
service and Weston seat notifications are fixtures, not GPU hardware:

- Independent timer progress while a pixel request is incomplete.
- Ordered queued DOWN/UP with original relative timing.
- Observed permission and geometry revoke/return, and unobserved atomic
  permission revoke/restore between callbacks.
- Absolute expiry, clock failure and destruction followed by a late reply.
- Permission revoked between the two pre-submit checks: no copy, leaked
  permission descriptor or fabricated/uninitialized visibility statistics.

The permission-generation case fails before pinning the file. The diagnostic
case independently fails before suppressing a nonexistent read's profile.
Red and green logs are retained; a green suite is not physical input evidence.

The actual reader tests retain mapped-file/source-sync, changed plane,
FB-ID/object reuse, covering plane and safe-retirement cases. Actual private
cache tests add asynchronous self-test/frame transitions, BUSY preservation,
READ ownership, source descriptor pinning and twelve failure paths with FD
accounting. The earlier 70 synchronous authority cases remain.

Gate traces add `source=completion` and `state=pending`. Measured spans include
only actual main-context API work; asynchronous wall-clock waiting is not
reported as blocked-loop time. Existing wire protocol remains v1.

## Instrumented Physical-Scroll Evidence

The sealed synchronous-copy control and pinned candidate both complete the
same twelve real short swipes on native-portrait Y07, plus four-direction
corner/multitouch, stopped pixels and progressing scoped Mali WebGL checks.
They use the same engine and fixture. Native artifact sets differ; this is a
bounded whole-artifact comparison, not an isolated one-line causality proof.

| One ten-second window | Sync control | Pinned candidate |
| --- | ---: | ---: |
| Main-context gate P95 |11.097ms|4.258ms|
| First generated input to KMS P95 |126.606ms|130.816ms|
| Following input to KMS P95 |136.189ms|125.217ms|
| Actual page updates |22.57fps|19.48fps|
| KMS interval P95 |50.671ms|33.923ms|

Both match all twelve first-update display IDs; later coalesced/unlinked
events remain explicitly unmeasured. KMS completion is not a hardware interrupt
or per-pixel photon timestamp. Faster gate checks or commit cadence do not
prove a content FPS improvement: this window's page throughput is worse and
first-input latency still exceeds100ms. **No performance promotion is granted.**

This measured pinned artifact precedes a diagnostic-only profile correction;
its receipt is not relabeled as a test of the subsequent final binary. An
earlier unpinned prototype and asleep-screen failure are also retained and not
counted as final acceptance.

## Artifact Boundary

The final isolated platform build is
`/srv/wpe-build/chromium-pen/platform-async-input-20261020-d`:

| Artifact | SHA256 |
| --- | --- |
| Backend | `addda89fabdce03ca218005698998153c13a6d65a88537973712323e52a16f80` |
| Unchanged stripped engine | `5f384c8e8125cdfeabe7b7b848ecbc592d1a507a3dde81acb6cb88b551f65ece` |
| Unchanged JSAPI | `269ee328b6d2984724667656547664e44d08c39d9dfa77657e12cccaa5e5163d` |
| Unchanged copy worker | `5da5b5d834926822094a605c8284f570f22f89c441e5bd79f65b6fb5f9632068` |

GPU runtime is `pen-m150-8577019d4709-bbd3b414`. Assembly replays42 patches,
verifies actual-source bindings, ARM64 ABI/dependency closure and a single
production engine; no new Chromium Ninja build is required. The runtime still
blocks public delivery pending the separate license/source/security gates.
Official RGA headers alone do not establish the existing binary's source or
redistribution approval.

After the direct/CPU and explicit-copy regressions, the default **build stage**
is updated to the source-matched backend. Its complete old directory is retained
at `rollback/platform-pre-async-input-20261020-a`; the extra old diagnostic
`touch-injector` is preserved byte-for-byte. An exclusive build lock, exact
inventory/hashes and current source checks guard publication. This does not
replace installed WPE, promote performance or automatically enable copy in
ordinary runtime assemblies. Use a new isolated output for further edits.

## Final-Artifact Keyboard Regression

`y07-async-input-ime-20261020-a/receipt.json`, package `miniapp-bm90bu5k`, tests
the final backend, not the preliminary measured build. All four directions
pass three real textarea/OOPIF sessions each: trusted Chinese `abc中`, physical
backspace through empty, and committed English `q` followed by owned Dismiss.
The parent field stays unchanged, global is never opened alongside textarea,
the language controls are restored, and exactly twelve opens have twelve
owned terminals. Foreground and input authority return after every session.

Done/Dismiss are the existing visible MiniApp-owned controls. This does **not**
certify the firmware's missing natural system-Confirm callback, composition
metadata or noncollapsed selection. Those receipt acceptance flags remain
false. Cancellation retains already-applied preview text by the existing
documented contract; it does not roll incremental edits back.

The actor restores the original Y07 host, removes8450 and its loopback fixture,
leaves no browser-owned modules and preserves taint0/absent crash counter.

## Final Dense-Page Regression

`y07-async-input-dense-20261020-a/receipt.json`, package `miniapp-undce2l6`,
completes three untraced twenty-second dense windows in each layout. All480
images decode and the sampled final image colors, retained circle and native
corner/multitouch checks pass. Actual process samples include the live neutral
visibility worker, plus scoped Mali in GPU/Weston, not ordinary services.

| Three-window summary | Native portrait | Relative90 landscape |
| --- | ---: | ---: |
| Median page updates |28.63fps|29.23fps|
| Median page interval P95 |50.80ms|50.20ms|
| Median KMS interval P95 |67.54ms|51.28ms|
| Maximum sampled PSS+SwapPss |331.74MiB|326.09MiB|

The page intentionally caps its **updates** at30Hz; RAF, page updates, commit
cadence and panel refresh are different quantities. Y07's active DRM mode is
nominal60Hz and the backend derives refresh from that mode, not a hardcoded30.
This fixture cannot establish a60fps engine ceiling. It also still fails the
absolute pacing target, despite bounded compatibility and stopped-pixel checks.
These checks are not a claim that every physical frame is tear-free.

## Media And System-Panel Arbitration

`y07-async-input-media-20261020-a/receipt.json`, package `miniapp-a5lu3qm_`,
completes the **native-direction-only** local-media diagnostic:

- H.264 High720p30 with B frames advances839 observed video frames. Actual
  PenMpp decoder/library/device and DMABUF-output checks pass, as do retained
  video scanout pixels and scoped Mali mappings.
- Local controlled WebRTC reaches connected, decodes511 H.264 frames, receives
  Opus with positive energy and returns all eight DataChannel messages. This
  is not an independent remote producer, cloud game or all-codec acceptance.
- The real system control center blocks webpage input while audio/video keep
  advancing. GUI volume changes134 ->109 ->134, preserving the original
  playback owner. It closes successfully without emergency mixer restoration.
  This proves the control/ALSA route, not an acoustic loudness measurement.

The owned media session exits and the actor restores the MiniApp/resources.
Media protocols and drivers are unchanged; this is a regression of async input
arbitration, not newly claimed H.265/encoding/capture support.

## Ordinary Package

`y07-async-input-ordinary-20261020-a/receipt.json`, `miniapp-gyq9q85l`, passes
two native UI rounds without CDP, a browser capture endpoint, fixture server or
diagnostic deadline. Physical launcher taps reach first presentation in1.98
and1.93s. Real menu destinations and actual Mali renderer/scoped mappings are
checked, not just a changed label.

The address editor uses textarea alone, remembers its backend on the second
round and finishes through owned Done then Dismiss. These unchanged-text
sessions do not add natural firmware-terminal or text-input coverage beyond
the separate OOPIF matrix. Power exits74 in0.742/0.968s with storage callbacks
completed; captured launcher button text returns to its non-busy state. The
last ordinary session reports85 successful visibility copies, zero failures
and zero retirements. This is bounded functionality, not a cold-start A/B.

## Validation And Remaining Gates

X7 `x7-async-input-direct-global-20261020-b/receipt.json` passes the final
backend's four-direction CPU/direct path, physical corner/multitouch/circle
checks and eight natural global confirm/cancel terminals. `abc` becomes `abcq`
once; cancel retains it. This is not Y07 textarea, OOPIF or second-SKU GPU
acceptance. X7 still lacks a compatible enabled Mali node; no KO is loaded.
The first `-a` invocation rejects an incorrectly parameterized package before
device mutation; its failure is retained, not counted as acceptance.

The current X7 MiniApp identity is2591/birth989751 with crash counter0. This
differs from an earlier batch and is measured **before this X7 trial**; it is
not incorrectly compared to that batch's old1811/1299 identity. The actor and
final audit preserve the new identity/counter and kernel taint0.

`npm test` finishes on46 frozen native/test inputs, including actual-source
ASan/UBSan; its full log SHA256 is
`650a675bb16512c0fd6c6bd1e2b06fdf723c178ea9d205fe71fae55661265efe`.
`npm run check` exits0 with the existing cnpm advisory. Existing skipped cases
are not hardware acceptance. Both final runtime variants revalidate ARM64 ABI,
dependency closure and source binding. No fully sanitized Chromium is claimed.

The final audit finds no browser/compositor/worker, test8450, forwarding,
RGA requests/imports, MPP sessions or open playback PCM. Each MiniApp remains
sole DRM master, primary54 remains active and75/89/103 are disabled. Y07 Mali
load is0 and runtime PM is suspended; its host273/birth89 and absent crash
counter remain. No stock modules are unloaded. Sealed-AMR-identical package
expansions are removed only after validation; archives, receipts, SDK, sources,
rollback binaries and user data remain.

This admits bounded functional integration, **not** its absolute input/pacing
performance. Do not inherit an older artifact's hardware results.

The complete adaptation additionally requires the broader media/capture and
two-SKU matrix, compatible X7 GPU kernel, public dependency/source/license
delivery and security gates. Missing composition/selection SDK capability is
not supplied by this input-dispatch change. No paid cloud games or Douyin are
used in this batch.

Private receipts under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Receipt | SHA256 |
| --- | --- |
| `y07-async-input-ime-20261020-a/receipt.json` | `a1d124d3cce7dfd3acb5718fb2740afe396f1bdbd6f53a4d01c1108c32e1869a` |
| `y07-async-input-dense-20261020-a/receipt.json` | `a023460ef2956d3b014c97f3b5df88f2dae3d9d7ec955967ec2030af3d29fa7b` |
| `y07-async-input-media-20261020-a/receipt.json` | `ed3b6dc9c25c86fb858dd8694dd5fe14d82555e18eadf93ffbc007cfb7a0d158` |
| `y07-async-input-ordinary-20261020-a/receipt.json` | `27dea28dd64a8f6c37aaf52da35f8df37e97117e324b864d52fbd53e9d12afed` |
| `x7-async-input-direct-global-20261020-b/receipt.json` | `6a2446e504edbbc2aaef75a905e846d7c4e3d1f18f4f8b1725c2a516b55c0c6f` |
| `async-input-final-devices-20261020-a.json` | `2005b258e79cb3d9814a01fcb365480328b5ccdb4d583f83c981983700bbe05a` |
| `async-input-batch-audit-20261020-a.json` | `aa4331c305caedcae79e7898fef23d87c0cff66b42ede73851c206f6a4b5a018` |

Seven verified package-cleanup receipts account for4,996,099,412 logical bytes
removed. A subsequent process check still finds both current hosts and no
stale restart. Neither canonical runtime nor any sealed archive is deleted.

The input-generation/KMS joins and full stage/resource inventories are separate
receipts in that directory. They are not committed device logs or public
release approvals. The next performance work must locate remaining renderer
and downstream waits; it must not bypass foreground guards, drop input UPs,
lower refresh or rebrand faster KMS commits as faster webpage content.

## Queued Evdev Before Expiry, 2026-10-21

Base `474e485`. The real seat regression reproduces an ordering error: the
gesture timer can expire the500ms quiet period before consuming an already
queued physical contact timestamped inside that period. The unmodified seat
sends F9 in the first failing case. Callback dispatch order is not evdev order.

The configured reader and gesture timer now share the existing bounded drain
(eight reads of64 events). Per-report wall-clock expiry is suspended while a
batch is decoded. Before any gate/visibility callback expires motion, a
nonblocking readiness check defers to queued input. Remaining backlog gets a
1ms continuation; an empty queue uses the original deadline, not an idle1ms
poll. Foreground checks, relative replay, thresholds and configured-device-only
ownership remain intact. Disconnect revokes input before any quiet acceptance.

Actual production decoder/seat/gesture/admission code passes ASan/UBSan with
eight added cases: timer-before-fd interruption, ordinary acceptance, authority
revoke, EOF, gate-before-fd, direct-arm-before-fd, more than512 queued events
with an independent Wayland timer, and a delayed multi-report batch. Pipes,
socket readiness and the Wayland reactor are real; the monotonic clock,
visibility pixels and Weston notifications are controlled boundaries. Clock
and authority fixtures now use nonblocking event pipes rather than substituting
the permission file for an evdev descriptor. Their prior assertions remain.

`npm test` exits0 on1054 unchanged tracked source entries; optional skips do not
become device acceptance. `npm run check` exits0 with the existing cnpm and
Node deprecation advisories. Private red/green logs and source hashes are in
`diagnostics/input-timer-order-20261021-a`. Full test log SHA256 is
`ad8bac9dcc19da306ca31ccc2be52efd55519a879e2a333cce9889139487eb33`.

The isolated ARM64 backend hash is
`690aba47fd0e8ac32420e56865bda59f073a47e9b44289ad17eb0d61c7ffce84`.
Runtime `pen-m150-d7ec285a10cc-33529a4c` retains the d7ec engine, JSAPI, Mali
and media inputs;84 ELF/ABI/dependency checks pass. Its manifest SHA256 is
`0bb747b7ea643016c8c496e207daec8feafcb19c4f297da41a9779fee831dbd3`.
Diagnostic AMR `miniapp-k139cmpt` SHA256 is
`190be5ef7b3cd42564c3e72bedbb376672eecac1b4fdcef482215a999dea5523`.
Verified archive-identical expanded copies release601,506,294 logical bytes;
the sealed AMR, canonical runtime and rollback inputs remain.

Y07 `input-timer-y07-gpu-20261021-a/receipt.json` SHA256
`b936b00b3e8fbee7aa443429d0f9c8b0869da407cb25d8605baaed25d7370e0f`
passes four-direction native UI/corner/multitouch, failed-pair replay, scoped
Mali/WebGL and retained raster checks. Portrait/landscape remain568x1210 and
1210x568 with80/44px toolbars and98x98 raster circles. Eight tabs, menu
mutual exclusion, internal destinations and theme/language controls regress
successfully. This does not physically force timer/fd callback ordering or
certify the triple-pair race on hardware, heavy-page pacing or tear-free scanout.

After cleanup, MiniApp273/birth89 and the same boot remain, taint is0, and the
crash-counter file remains absent, not fabricated as0. Browser processes,
8450, fixture and forwards are gone; MiniApp is sole DRM master, planes75/89/103
are disabled and Mali is suspended. No kernel/module operation, WPE/user-data
change, Orange foreign-app operation, Douyin or paid game is performed.

The copy-worker path remains explicit and unpromoted. This batch does not
change admission's relative-time rebasing: quiet interruption spanning an
asynchronous admission job still needs a separate ordering proof. Do not
generalize the direct queued-expiry result to that boundary, natural IME,
second-SKU GPU, performance or public-release acceptance. The full goal remains
active under the unchanged-system-kernel restriction.

## Admission Source And Delivery Clocks, 2026-10-21

Base `b8c3319`. A separate real-seat test reproduces the remaining asynchronous
case: a contact occurs before quiet expiry, but admission rebases its dispatch
after expiry and the old gesture bridge wrongly sends F9 on completion.

Admission now passes both the validated decoder source timestamp and paced
delivery timestamp. Recognition uses the former; Wayland delivery and failed
candidate replay use the latter. Kernel MONOTONIC is used where available;
the existing checked decoder fallback is unchanged. A timer cannot advance
recognition beyond the oldest still-queued source event. Already-expired source
deadlines wait for the scheduled admission event instead of spinning at1ms.
Closed authority cannot dispatch gesture replay. Queue sizes, gesture thresholds,
evdev calibration, source ownership, engine, GPU and media policies do not change.

Production ASan/UBSan tests preserve the earlier eight queued-expiry and70
authority cases. New asynchronous cases distinguish pre-deadline interruption,
post-deadline input and expiry without input. Failed recognition replays seven
contacts without loss; the final18ms/3ms tap durations survive delayed dispatch.
A complete triple admitted late remains valid, retains50ms pair durations and
toggles once only after its queued reports are processed. These use real pipes,
Wayland callbacks and production state machines with controlled clock/pixel
boundaries, not physical timing measurements.

Full `npm test` exits0 on1054 unchanged tracked source entries, including native
sanitizers; log SHA256
`bb79c29d7ca388ae9bd6e1bc1b7ecbf2be953c1b1d64dde2f0a93243d34ce091`.
Existing optional skips remain unaccepted. `npm run check` exits0 with its
unchanged cnpm/Node advisories. Red, compile-warning and final green logs remain
in `diagnostics/admission-source-clock-20261021-a`.

The source-matched ARM64 backend is
`5c55ba06a2341689a1cd59457f9c1bbfe8ba7eef15c4203d0735beb6346561bb`.
Explicit worker-v1 runtime `pen-m150-d7ec285a10cc-372f2a8f` passes86 ELF/ABI and
dependency checks; manifest SHA256
`0f9171049a1f136fc26eaaec313026df7a8a386e62f222aba028bae96db5f92c`.
AMR `miniapp-qxmxi_di` SHA256 is
`d58d443295967b9a72abdd68ba13f95529312a596dc86b7fb03a24facb3afd50`.
Archive-identical expanded staging removal releases601,970,328 logical bytes.

Y07 native GPU/worker receipt `admission-source-y07-worker-20261021-b` SHA256
`344d45f078df5e81f6e261383da9aaef784bf1812969064ad90d3b09c4913c1f`
verifies actual Mali/WebGL/scoped mappings, corner/multitouch and two physical
triple-pair gestures: content height1130 ->1210 ->1130, without web clicks.
The real control center suppresses webpage input and restores it on closing.
Worker self-test and a live neutral visibility-copy process are observed.
This does not inject a delayed worker reply across quiet expiry, measure input
latency/FPS, certify physical scanout, or supply final post-exit copy counters.

Attempt `-a` fails before browser startup because the supplied old diagnostic
injector lacks `info`; cleanup succeeds. It remains failed. The current injector
source is independently cross-compiled/ABI-checked before `-b`, not bypassed.
After `-b`, MiniApp273/birth89 and the same boot remain, taint is0 and the crash
counter is still absent. Browser/worker,8450, fixture and forwards are removed;
MiniApp is sole DRM master, planes75/89/103 are disabled and Mali is suspended.
No kernel/module operation, Orange foreign-app operation, WPE/user-data change,
Douyin or paid game occurs.

This supplies the bounded source/delivery ordering proof missing above, not
whole-goal acceptance. Worker-v1 remains explicit and unpromoted. Current-backend
four-direction/other-SKU/ordinary IME, sustained performance, media and public
license/security gates retain their own artifact-specific requirements.

## Delayed Successor Contact Timeline, 2026-10-24

Base `bd859e8`. The actual admission queue and production Wayland seat tests
reproduce an extra delay when a completed, shifted contact is followed by a
newly read contact whose physical timestamp still precedes the last delivery.
The old code starts another timeline at the late callback time. For example,
an initial50ms offset should map physical1.020/1.030s to1.070/1.080s; reading
that successor at1.110s instead maps it to1.110/1.120s and unnecessarily waits.

Admission now retains the original timeline for that already-delayed backlog.
A genuinely fresh contact starts a new timeline; cancellation invalidates the
old one. Checked arithmetic rejects timestamp regression and overflow. The
512-event bound,50ms clear stabilization, fresh authority checks, source versus
delivery timestamps, gesture thresholds and failed-gesture replay remain.

Both new regressions fail against the unchanged production source, then pass
with this repair. ASan/UBSan covers four successive delayed contacts, complete
DOWN/FRAME/UP ordering, fresh contacts, future deadlines, cancellation, denied
delivery, source regression and INT64 boundary overflow. The real Wayland test
also exercises decoder/seat delivery across four short contacts with controlled
clock, pixel and Weston notification boundaries. It does not force this
scheduling condition on physical hardware or establish a heavy-page FPS gain.

Isolated ARM64 platform output is
`/srv/wpe-build/chromium-pen/build/platform-admission-20261024-ar`.
Backend SHA256 is
`8ab34a3167b4c376f2609d6bf53c246c69e7ac5735d005d4dbf69d41156e37f7`.
Of696 runtime payloads, only `modules/pen-backend.so` changes from the current53
baseline. Engine, JSAPI, Mali, MPP, capture tool, shell and GPU reader remain
byte-identical. Runtime `pen-m150-d0872365bfb8-1608f3f1eef55e95` passes84 ELF,
ABI and dependency checks with all53 engine patches replayed. No engine rebuild,
driver/refresh/memory-policy change or experimental visibility path is involved.

Full `npm test` exits0; log SHA256 is
`67dcae9c5c256f6d59b5b95776d5f47684aeba58b1a6676acdc53b651bf1aa20`.
Existing optional skips remain unaccepted. `npm run check` exits0 with the
unchanged cnpm/deprecation advisories. Generated package staging is hash-checked
against the sealed archives before pruning; the runtime and rollback artifacts
remain, while1,465,026,972 logical bytes of duplicate staging/AMRs are removed.

Orange CPU receipt `admission-orange-20261024-ar1/receipt.json` SHA256
`58d030fa7297c5520c8ed2cbb4a8a8fdcb7bda4cff17dcb549e9333cf13e35b0`
passes all four directions, four trusted corner clicks per direction, two-contact
delivery/failed-pair replay, eight logical tabs, overflow mutual exclusion,
internal pages and theme/language controls. Native/180 use960x266 with44px
toolbar;90/270 use266x960 with80px toolbar. Retained raster circles measure
100x98 or98x100, not a stretched landscape viewport. MiniApp2000/birth1295,
crash count1 and taint0 are unchanged. Owned processes, modules, fixture,8450
and forwarding are removed by the trial. No Orange GPU capability is inferred:
`/dev/mali0` is absent and no module is loaded or retried.

Y07 GPU receipt `admission-y07-20261024-ar1/receipt.json` SHA256
`0d5538f4356e6f6c212d147236f4b9127d07022e61588ae1857a7b9e8530e5ad`
passes the same four-direction UI/input checks, actual scoped Mali composition
and WebGL progress. Native/180 use568x1210 and90/270 use1210x568, with80/44px
toolbars respectively; all four retained circles measure98x98. Each direction
observes the four trusted corner clicks, two contacts and one failed-candidate
cancel, not silently missing input. This is not IME or performance acceptance.

Serial-bound read-only before/after audits are
`admission-before-20261024-ar.json` SHA256
`2685166e632f0a405780212062ea900f36bedb89c131a4d5408eda4f8a1bbf85`
and `admission-after-20261024-ar.json` SHA256
`91bb9cfc44cb395a4c880abb5883d6912338cc18cf438fd447af47527dbc8370`.
Both boots, MiniApp PID/birth, system configuration, modules, taint, crash
counters and WPE manifest remain unchanged, with no recognized new kernel
faults, owned processes, test app or forwards. Y07's camera format, closed
microphone, MIC OFF route and playback volume are preserved; Mali is suspended
with utilisation0. No kernel/system configuration, foreign-app operation,
user-data change, Douyin or paid-game test is performed.

This closes the local successor-contact timing regression, not the complete
heavy-page jank investigation. No physical callback stall is injected, and no
same-workload latency/FPS improvement or tear-free scanout is claimed. Native
production-shell migration, input/public-release gates and SKU-specific GPU
limitations retain their separate evidence requirements; the full goal remains
active.

## Repeated Current53 Performance Check, 2026-10-24

Base `197fe63`. Six new Y07 GPU diagnostics use the predeclared order
control/candidate/candidate/control/control/candidate, with three fresh site-data
installs each. System caches are not cleared and order is not randomized.
Only `modules/pen-backend.so` differs; all696 payload names, engine, JSAPI,
MiniApp source inputs and fixture settings match. The current53 raw engine is
`d0872365bfb8d0272693f688bba5ff64d1a7ef5829dd81871a907322533e77a5`.
There is no Ninja job, driver, memory, refresh or media-policy change.

Both archived AMRs retain the actual manifests/source bindings:

- Control `admission-control-performance-20261024-as`: SHA256
  `4d068bbea4ed3d539717c0500c8379d0d5fb6237d75574efdb83574fc7986eb3`.
- Candidate `admission-candidate-performance-20261024-as`: SHA256
  `465becb7dc9e45acb9cef4e6641dc10946a72f90213595bd2380a5dcdb9b6196`.

Each native portrait window uses the unchanged480-card/96-image/2400-node
ten-second workload,80px toolbar, fixed12 short swipes and explicit native,
input, task, Wayland, main-frame and Paint tracing. Non-native directions run
basic geometry/input/scoped-Mali/WebGL checks, not additional performance
windows. All six trials finish those checks, image-sample verification and
cleanup. All72 injected contacts end without cancellation. No live site, paid
game, camera or microphone is used.

| Run | Variant | Page Update FPS | Page Interval P95 | KMS Interval P95 | First Scroll Generation-To-KMS P95 | Actual Scroll Range |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
|1|control|16.078|117.0ms|50.760ms|195.380ms|17791px|
|2|candidate|16.379|102.5ms|67.532ms|237.641ms|18253px|
|3|candidate|16.777|117.8ms|67.502ms|234.185ms|17955px|
|4|control|17.775|101.3ms|50.751ms|215.767ms|16283px|
|5|control|16.477|102.1ms|67.519ms|259.497ms|18204px|
|6|candidate|16.278|117.0ms|67.515ms|216.790ms|18758px|

These are instrumented diagnostics, not ordinary browsing or optical latency.
Same configured input does not imply identical pixels/inertia; ranges remain
visible. All72 first-scroll events have explicit display/native links, while
unlinked/coalesced regular and inertial events remain excluded and counted.
The bound raw logs also match all144 native DOWN/UP endpoints exactly to their
source microseconds and DOM contact IDs; each window's DOM epoch-offset spread
is0ms. Thus endpoint retimestamping cannot be invoked to dismiss these results.
This does not prove every MOVE or a physical interrupt-to-photon timestamp.

The median of per-run page FPS changes16.477 ->16.379 (-0.6%), but page P95
changes102.1 ->117.0ms (+14.6%), KMS FPS33.895 ->31.647 (-6.6%), and first-scroll
P95 215.767 ->234.185ms (+8.5%). DOWN dispatch P95 changes67.1 ->90.7ms.
These fail the intended pacing/non-regression gates. Three chronological runs
do not establish statistical significance or a unique causal explanation;
they emphatically do not establish a speedup. Keep the successor-contact
correctness regression fixed, but do not promote this as a performance repair
or discard negative runs. WPE/default packages and rollback inputs stay intact.

Fresh current53 coarse CPU accounting reproduces substantial Renderer work:
paired main CPU P50 is23.206..25.447ms across runs, with17.962..19.430ms outside
the native Paint reporter. Invalid counters stay unknown. Those cohorts differ
and overlapping phase quantiles are not additive; outside the reporter does
not mean outside all painting. Direct visibility checks have per-run P50
15.279..15.861ms. Post-atomic-to-finish P95 is16.242..17.775ms, but includes
sequence-query/other completion work as well as callback scheduling.

The next source boundary to verify is completion notification: `present()`
schedules a1ms finish timer even after the asynchronous GPU fence callback has
completed the blocking KMS commit. Separate post-commit work from dispatch
delay before attributing the whole tail to that timer; test actual Weston
`REPAINT_AWAITING_COMPLETION` and failure/CPU paths before changing notification.
Do not repeat an unmeasured NONBLOCK/clock/early-release change. Likewise the
old single-window GPU alpha-reader improvement needs its own current53,
marker-only repeated comparison before becoming a default. Main-thread and
physical performance remain open; no CPU fallback or reduced refresh hides it.

Evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

- `admission-comparison-plan-20261024-as.json` fixes order, commands and outcomes.
- `admission-performance-summary-20261024-as.json`, SHA256
  `7612824d96def60c457f1ffff56a0b44788a65d7b310529943d764728f2008f4`,
  binds six receipts, traces, exact input joins and CPU reports, retaining all
  per-run metrics, unknown CPU and input coverage.
- `admission-performance-replay-20261024-as.json`, SHA256
  `42bf30071a79c5b599405c630958139cf9d6ba86bc85e9ad6addf572440a9145`,
  reexecutes all12 raw-Trace-Processor analyses and the complete summary;
  every result matches. This is replay, not another hardware measurement.
- Preservation before/after SHA256:
  `227b550cd23845af5b0a0a9930fffe6ff130e089016ab4c94007df8c9c364913` /
  `cc0e9751b05150e096a8105f884e06525d91c6e810d88eec069bff967e497dd6`.

Both boots/MiniApps/configurations/modules/taint0/crash counters/WPE are
preserved, with no recognized new kernel fault, owned process,8450 data or
forward afterward. Y07 camera/closed PDM/MIC OFF/volume remain unchanged and
Mali is suspended/utilisation0. Orange receives read-only auditing only in
this batch; its previous CPU checks do not become GPU acceptance. Verified
staging/duplicate-AMR pruning removes1,465,027,323 logical bytes, retaining all
canonical artifacts/source/SDK/traces; root free space remains23GiB. The
unchanged code/test baseline retains its preceding full-suite result, not a
new sanitizer run in this measurement-only batch. The full goal stays active.

## Rejected Eager GPU Completion, 2026-10-24

Base `ac5545a`. The next experiment tests the completion boundary identified
above. It calls the existing `finish_frame()` directly only after a successful
blocking commit, with GL active and Weston already in
`REPAINT_AWAITING_COMPLETION`. CPU and synchronous repaint keep the1ms timer.
Rendering fences, clock selection, damage, KMS flags and buffer release order
do not change. It is a scheduling experiment, not a discovered unsafe scanout
release or a fix for all tearing.

The actual whole-backend ASan/UBSan fixture first rejects the historical path's
deferred notification, then verifies the candidate's completed GPU ownership,
CPU/synchronous deferral, failed atomic commit and regressed presentation clock.
An intermediate fixture incorrectly had no prior clock to regress; it is fixed
before qualification, not represented as a production failure. Prototype full
`npm test` exits0, log SHA256
`0479a7c0d8fb0ab234737aca0d048e695876ff84cbb463ab63c96bfc11442b6b`.
The CLI environment check exits0 with its unchanged cnpm/Node advisories.

ARM64 backend SHA256:
`00e0fa81ba24c13e2505611f7796ec91433f4409a826ab5bfbcb674d871a8b75`.
Runtime `pen-m150-d0872365bfb8-8f30c237bbdde1a5` passes84 ELF/ABI/dependency
checks and53 engine-patch replay. Compared with the preceding supported
runtime, only `modules/pen-backend.so` changes among696 payload names; engine,
JSAPI, drivers, capture tool, media and MiniApp source inputs remain identical.
No Ninja, kernel/module, memory or refresh change is made.

Six predeclared baseline/candidate/candidate/baseline/baseline/candidate
Y07 Mali windows reuse the same ten-second physical workload and instrumentation
as the preceding section. Baseline is the **supported successor-contact fix**,
not the older admission control. Every window finishes its12 contacts without
cancellation and passes four-direction basic input/geometry/scoped-Mali/WebGL
checks and stopped image sampling. All144 native endpoints retain exact source
timestamps and a0ms DOM epoch-offset spread. No missing display link or invalid
CPU counter is repaired or silently assigned a presentation.

| Per-Run Metric Median, Three Runs Each | Baseline | Candidate | Candidate Change |
| --- | ---: | ---: | ---: |
|Page update FPS|16.477|16.078|-2.4%|
|Page interval P95|102.3ms|118.0ms|+15.3%|
|KMS FPS|32.014|31.780|-0.7%|
|KMS interval P95|67.472ms|67.516ms|+0.1%|
|Post-atomic finish P95|16.918ms|0.096ms|-99.4%|
|First-scroll generation-to-KMS P95|234.935ms|202.062ms|-14.0%|
|Inertial generation-to-KMS P95|153.409ms|169.272ms|+10.3%|

The targeted completion tail is genuinely removed, but page/inertial pacing
does not pass the5% non-regression gate. These are three chronological traced
windows each, with unequal realized scrolling and no statistical/ordinary or
optical claim. A faster internal phase is not sufficient promotion evidence.
**Reject the optimization and restore production `pen-backend.c` byte-for-byte
to `ac5545a`.** All qualified admission-platform source/header hashes match
again. No new flag, eager-completion branch or default runtime is retained.

Keep the useful test coverage: the supported deferred callback now executes
against both CPU/GPU targets after core reaches AWAITING, checks the committed
FB and transferred pending BO, and rejects freeing the current scanout or
reporting atomic/clock failures as completed. The experimental fixture is not
rewritten and relabeled as this final fixture; it remains sealed separately.

Prototype sources, exact patch and receipt are retained under the home artifact
archive `gpu-completion-prototype-source-20261024-at`, source-receipt SHA256
`ea57975631f8aced1cb31741e4a95497ba7577946f6e45fb3f5e1fdb73bd2c52`.
`gpu-completion-sealed-source-replay-20261024-at.json` SHA256
`712db0dd9bfa66d610d23e65f77f59769b8f23bfc72816f763b6df3d6b5eb97e`
recompiles the exact archived baseline/candidate C with the original experimental
fixture: baseline exits134 and candidate exits0. It uses temporary headers,
not another editable production mirror or a hardware delay injection.

Additional private evidence under the diagnostics root:

- `gpu-completion-comparison-plan-20261024-at.json`: fixed order/commands/outcomes.
- `gpu-completion-performance-summary-20261024-at.json`, SHA256
  `1a98716df4210f1f084cadf8c48100b46bba6b5b279a8c65dc1e934d9c567145`.
- Raw-reader/summary replay SHA256
  `c678d30e9b629df26764d0692491ff7aa628a69b15fb2fa3a32e4ce42349ab9f`;
  all12 actual Trace-Processor analyses and the complete comparison match.
- Orange CPU full UI/four-direction receipt SHA256
  `f56d0cf544748a068006ad5ad289551fe70404983adbfa9a13c479ffcf719006`.
- Frozen-prototype before/after preservation SHA256
  `cae48dbefe60870100f6269c2b4644cd59e282fbaf3c6eb7a1f34d1f1b9a17a3` /
  `2fc18488f5b71a79e03bd2e954d6ae7697e94b0bb0126346cfbd94de22c9177b`.

Both device boots, MiniApps, configurations, modules, taint/crash counters and
WPE remain unchanged; no recognized new kernel fault, owned process,8450 data
or forwarding remains. Y07 source format, closed PDM/MIC OFF/volume are
preserved and Mali is suspended/load0. Orange stays CPU with no Mali node and
no KO operation. Tested prototype AMRs are archived, not made default; verified
expanded/duplicate package pruning removes1,465,027,619 logical bytes while
retaining source/SDK/evidence/rollback. No live site or paid game is used.

Do not repeat this unchanged eager-completion trial to select favorable runs.
Next evaluate the existing GPU alpha-reader **marker-only** against direct
visibility on the restored current53 baseline, with repeated physical and
ordinary input/foreground/resource checks. Old single-window results are not
promotion evidence. Renderer work and low-overhead physical pacing still need
their own tests; do not shrink culls, force GC, lower refresh or change DRM
release semantics from this negative result. The full adaptation goal remains
active; no performance, media, IME or public-release gate is silently closed.

After restoring production and retaining the supported callback fixture, a
fresh full `npm test` exits0, including the whole-backend ASan/UBSan cases.
Final log SHA256:
`5553547bf10fcdd748241f775051e2e51d1648e932d523b2050b001d553094d1`.
This is not whole-engine/vendor sanitization; existing optional skips stay
unaccepted. Final CLI check exits0 with the same optional advisories. Read-only
verification of the supported `pen-m150-d0872365bfb8-1608f3f1eef55e95` runtime
passes84 ELF/ABI/dependency checks; every recorded qualified platform source/
header input still matches current production. No replacement runtime is needed
for a tests-only final change.

`gpu-completion-restored-final-audit-20261024-at.json` SHA256
`7003d3e3915ebe2a6049310644a1e0c25ed02952ef81c524c19a828f9558bf26`
binds the final fixture/log, restored source and qualified backend, and repeats
live preservation/idle checks on both pens after the final host suite. No owned
process/test app/forward or recognized new kernel fault remains; MiniApps,
boots, configurations, stock modules, WPE and Y07 source/volume/idle GPU are
unchanged. The rejected prototype is never the recommended runtime or default
package. Only regression tests and this evidence are committed.
