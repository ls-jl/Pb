# Trusted Heavy Scroll And Presentation Correlation

## Scope And Instrumentation

First aarch64 X7, frozen 7a24 engine/c133 JSAPI, independent app8450. MiniApp
continues running through cooperative output. No WPE/user data, driver, renderer,
memory policy, JIT, refresh or production default changes are made.

The opt-in `--physical-scroll-trace` uses the existing 480-card/96-image dense
fixture, native 960x222 content and actual configured evdev short swipes. Native
UI disables toolbar auto-hide before measurement; the admission file/database
is not forced. This mode never calls page `scrollTo()` or CDP synthetic input.
Passive trusted touch/scroll records verify contact termination, geometry,
overflow, actual page movement and the absence of extra/multi-user contacts.

The explicitly diagnostic window is ten seconds after a three-second warmup.
It retains the 8MiB Chromium protobuf cap and 1024-record native ring, adding only
`input.scrolling` to `viz/graphics.pipeline`. No JS stack sampling, response-body
collection, memory dump or systrace is enabled. Edge-only memory sampling means
there is **no active PSS/CPU or untraced performance promotion** in these runs.
The original untraced twenty/sixty-second workloads remain unchanged.

The current collector uses twelve fixed short swipes, independent of observation
polling: host-monotonic deadlines start 3.5 seconds after requesting the warmup,
with 600ms spacing, and each device command emits twelve moves over 180ms.
Four swipes go up, four down, four up. Dispatch lateness above 150ms fails rather
than burst-replaying missed input. These are host-scheduled deadlines, not
hardware evdev timestamps. A single owned worker is joined before client close
or another rotation; each command checks the same session and input admission
without writing either. New injections end well before the active-window limit.
Known contacts may still finish afterward; new late starts fail. After inertia
settles, a fresh readonly image oracle is compared to the retained scanout.
The frozen end-of-clock oracle is not incorrectly used while native inertia
continues moving the page. Failed probes and exported trace metadata are retained.

## Real Runs And Explicit Correlation

`physical-scroll-{cpu,gpu}-20261016-b/receipt.json` both pass the timed input,
stopped image pixels and ordinary four-direction geometry/touch checks. CPU has
13 completed swipes, 182 scroll events and 609px range; Mali has 12 completed
swipes, 181 scroll events and 774px range. Both have zero touch cancels, invalid
streams, late starts and pixel errors. Host-polled gesture cadence differs;
these are stage-localization samples, **not a matched fixed-input CPU/GPU A/B**.

The private protobufs are 2846663/2991910 bytes. TraceProcessor v55.3 is hash-
verified against the pinned SDK manifest. It reports no positive error/drop
stats; MONOTONIC clock mappings have zero offset to trace time. Native ring
coverage and clocks are validated before linking inputs.

`native_input_pipeline.py` uses each EventLatency's explicit display ID. A
unique backend/native serial offset must satisfy **every** source/native
post-to-finish interval; it is not guessed from the nearest preceding timestamp.
This matters when a newer posted frame overlaps an older compositor receipt.
CPU links 402 trace-covered native frames, Mali 413, with constant per-run
offsets 43/556. The measured native-stat windows cover 378/392 completed frames;
these distinct frame scopes are not silently substituted.

| Event Type | CPU Matched / Total | Mali Matched / Total | CPU P95 ms | Mali P95 ms |
| --- | ---: | ---: | ---: | ---: |
| First scroll update | 13 / 13 | 12 / 12 | 68.10 | 101.95 |
| Subsequent scroll update | 72 / 104 | 72 / 96 | 96.07 | 118.98 |
| Inertial scroll update | 154 / 165 | 180 / 192 | 85.85 | 96.51 |

Latency starts at Chromium's event-generation timestamp and ends at the linked
KMS completion. It is not a hardware-interrupt timestamp or physical per-pixel
latency. The unmatched events have no display ID; none with a display ID is
outside the native trace in these runs. They are reported, not assigned a fake
presentation or counted as independently displayed updates. Raw contacts are
counted by the fixture, not by internal TOUCH_PRESSED trace slices, which can
represent more than one internal path per contact.

The earlier approximately 68ms figure is a **frame interval**, not this input-
to-KMS latency. These physical runs have KMS interval P95 near 51.08ms, while
some scroll updates still take approximately 100-120ms to reach KMS. Average FPS
or a favorable DOM-listener delay cannot close the input/presentation gate.

## Localized Waiting And Next Candidate

On the Mali sample, Chromium's internal
`SubmitCompositorFrameToPresentationCompositorFrame` P95 is 100.83ms. Generation
to BrowserMain is 0.81ms, BrowserMain to renderer compositor 2.82ms, and renderer
compositor queueing 17.05ms. Native receipt to KMS P95 is 33.75ms, native fence
callback 7.94ms and the blocking presentation call 15.48ms. These overlapping
quantiles must not be added or described as hardware shader execution.

Actual `Swap throttled` events show CPU pending/cap=1/1 (851 observations) and
Mali=2/2 (297). The pinned upstream BufferQueue supports
`--double-buffer-compositing`, and GpuProcessHost forwards it. This motivated the
isolated pending-swap experiment. The completed fixed-train, untraced and media
screen is recorded in `CHROMIUM_GPU_SWAP_QUEUE_STATUS.md`; this earlier
unequal-cadence sample alone is not proof of that improvement. Verify the actual
child switch **and** trace cap; keep a rollback artifact and reject regressions.

That A/B uses the fixed native gesture train independent of host polling, at
least three same-configuration samples and the existing untraced FPS/memory,
rotation/media/cleanup gates. Do not infer a general GPU slowdown or promote a
flag from these two unequal-cadence diagnostic runs. Do not repeat rejected
DRM-NONBLOCK/finish-timer/worker-count experiments or lower refresh to conceal
the tail.

## Failure Retention And Cleanup

The initial CPU `-a` experiment passes with its earlier full-window injection
schedule. Initial Mali `-a` fails contact-count verification after trace export.
Its original probe/injected count was not saved, so a late-injection race is
not proven as the cause. That attempt stays failed. Deadlines plus failure-
probe/trace preservation are added, and **both** modes rerun under protocol `-b`;
no contact-count equality or stream validation is weakened.

Host fixtures test trusted/untrusted events, end-after-window handling, zero
automatic scrolling, fixed geometry, native cancellation, deadline bounds,
failure evidence, explicit trace categories/caps, overlapping pipeline intervals,
missing/duplicate/ambiguous links and real-collector preflight refusal. Full
`npm test` passes with the existing native ASan/UBSan tests; this is not an
engine-wide sanitizer run. The same engine/runtime/ABI/provenance checks are
used to seal the two AMRs; no new engine compilation is claimed.

`physical-scroll-final-cleanup-20261016.json` proves owned children, modules,
plane75 framebuffer, forwarding, IPC and test app absent before normal recovery,
then stock MiniApp and taint zero afterward. Archive-verified pruning removes
eight generated asset/library trees (1094027732 logical bytes), retaining the
sealed AMRs and all failed/passing traces. No live site or cloud-game time is
used. Portrait physical-scroll timing, repeats, second SKU and full browser
acceptance remain open.

## Fixed-Train Baseline

`fixed-scroll-baseline-20261016-a` runs the new sequence on the unchanged
8d84ef46 Mali runtime. All twelve contacts finish, with no cancels, late starts,
invalid stream or stopped-image pixel errors. Host dispatch lateness is
0.07-0.10ms; it does not measure ADB transit or hardware touch latency.
Regular input-to-KMS P95 is 128.09ms (71/96 display-linked updates), first
update 110.46ms (12/12), inertia 87.27ms (163/184). Missing display IDs remain
explicitly unassigned. KMS frame-interval P95 is separately 51.08ms.

The fixed scheduler tests exercise its actual worker loop, cancellation before
the first input, missed-deadline refusal, readonly settled oracle and failure
retention. The outer collector test retains edge-only memory and trace ordering.
This replaces adaptive gesture scheduling, not the unchanged engine or ordinary
untraced workload. Repeat/candidate results must be recorded separately.

## Y07 Native Portrait, 2026-10-20

Following `19628e1`, the same 42-patch `8577019d4709...` engine and
presentation-corrected `9e75752b0f4d...` platform now have an actual trusted
scroll trial on Y07, rather than borrowing first-SKU coordinates or treating
programmatic scroll as finger latency. No engine, driver, refresh, JIT, memory,
fence, damage or buffer-release policy changes occur in this batch.

`physical_scroll_geometry()` accepts only the two measured native content
geometries: X7 `960x222` (panel960x266, toolbar44) and Y07 `568x1130`
(panel568x1210, toolbar80). Unknown/rotated geometry fails before opening CDP.
The existing X7 points remain unchanged. Y07 uses panel-native
`(284,900)→(284,500)`, mapped through the same verified rotation/crop path as
corner and multitouch checks. The twelve-swipe cadence,180ms device duration,
150ms late-dispatch rejection, contact/late-start/overflow checks and settled
pixel oracle are unchanged. Different travel distances/SKUs are **not** a
controlled performance A/B.

`prepare_physical_scroll()` navigates actual native Menu→Settings→Appearance,
then turns auto-hide off through the real switch. It verifies the completion
log and readonly SQLite value, without forcing an input-admission flag, live
DB write or toolbar offset. Native switch labels are separate Views from the
clickable26px track: `chrome_points()` now exposes its own toggle coordinates,
including the card8px inset and12px padding. The first attempt (`-a`) mistakenly
tapped the label; it times out before timed swipes and is retained as failed,
with screenshot and orderly cleanup. `-b` uses the corrected track hit region.

### Successful Bounded Trial

Independent app8450, fresh data, owned loopback fixtures, Y07
`7G12000010905426` confirmed AArch64. No phone operation, WPE/user data,
MiniApp pause, kernel/module/governor change, live-site or cloud-game test.
All four layouts, corner/multitouch/cancel and eight advancing Mali WebGL
before/after-capture checks pass. The physical workload is only native portrait.

The new archive at
`/srv/wpe-build/chromium-pen/packages/miniapp-lldvpjpy/8001779591038450.1_0_0.amr`
uses the unchanged verified runtime/JSAPI and a bounded10-second fixture URL;
this is packaging, not a new Chromium build. ABI/closure verifies84 runtime
ELFs. The legacy `gpu-private` diagnostic label is not a blanket licensing
restriction on GPU; this instrumented/no-sandbox package is not public release.

The fixed train produces12 starts/12 ends,0 cancels/invalid/active/late touches,
39 DOM touch moves and110 scroll events, with29056px scroll range. All checked
settled image pixels have error0. This proves the sampled final image, not
every in-motion pixel or absence of all tearing. DOM move dispatch P95 is
46.6ms and scroll-listener dispatch7.3ms, neither hardware input-to-display.

The8,400,236-byte trace remains below the16MiB main-frame/Paint buffer and32MiB
stream cap; loss/error stats and exact monotonic/native clock identity pass.
No stacks, sampling, memory dump or response bodies. Extra `benchmark/blink`
diagnostics mean this is not comparable to the historical8MiB input-only run.
Edge-only sampling gives no active/peak PSS or CPU acceptance.

`analyze_physical_scroll_trace.py` recomputes the actual contact/pixel gates and
joins explicit EventLatency display IDs to a unique backend/native serial
relation across every selected fresh frame. It rejects malformed IDs, absent
input types, unproven clocks, loss, changed trace bytes or incomplete actors.
No nearest-timestamp matching. The active native window has304 completed
frames and unique serial offset699.

| Update Type | Linked / Total | No Display ID | Generation→KMS P50 / P95 |
| --- | ---: | ---: | ---: |
| First scroll update |12/12|0|117.842 /203.859ms|
| Regular update |60/132|72|118.999 /171.561ms|
| Inertial update |232/270|38|101.743 /152.891ms|

Events without display IDs are explicitly unassigned, not fabricated as another
independently displayed frame. None with an ID is outside the selected native
window. Generation is Chromium timing, KMS completion not an optical scanout
or hardware-interrupt timestamp. KMS interval P95 is separately67.535ms;
it is **not** the input delay. The approximately204ms first-update tail fails
the input target; this is new evidence, not a claimed improvement.

### A Real Main-Frame Analyzer Defect

The old analyzer rejects this valid trace as `Ambiguous duplicate frame
identity`. The pinned `ProxyImpl::DrawInternal()` emits `MainFrame.Draw` with
the active tree ID on **every** draw attempt, including impl-side scroll draws.
Only `next_frame_is_newly_committed_frame_` sets the explicit
`last_begin_frame_id_during_first_draw` marker. Repeated draws are not multiple
new Blink main frames, and first attempt does not prove successful submission.

The analyzer now requires both fields of that upstream marker, keeps marked
first attempts unique, records impl redraws separately, and still rejects
duplicate first markers, main/send identities, reversed times or abort/draw
conflicts. A missing first marker remains unknown; it is not filled using the
earliest redraw. Exact Renderer/main/source/sequence identity remains required.

The active trace has260 complete mains:191 first attempts,69 aborted and113
impl-side redraw events, with no selected unknown terminal. One invalid CPU
value is omitted only from CPU, not wall distributions. First-attempt cohort
main-wall P95 is59.786ms, PaintTree38.041ms, artifact push7.588ms and per-frame
unattributed PaintTree32.432ms. These quantiles are not additive. The earlier
programmatic Paint trace reanalysis retains exactly the same548 drawn frames
and every prior wall/CPU/lifecycle distribution (0 redraws); the fix is not a
waiver made to improve the result. Source negative control still reproduces
the old analyzer failure on this actual Y07 trace.

The twelve exact first-scroll EventLatency descendants separately show
submit→presentation P50/P95 of95.253/161.427ms, renderer-compositor queue
12.014/35.299ms, swap27.544/71.030ms and swap-end→presentation
33.534/67.273ms. Those are overlapping Chromium scopes, not additive hardware
latency. The304 native records separately have receipt→KMS P95 of50.173ms,
renderer-call6.898ms, fence callback16.576ms and blocking atomic17.081ms.
Painting alone is therefore not proven to explain all input lag.

The same bounded gate ring records119 real visibility checks:93 evdev,12
gesture and14 timer. Check P50/P95 is14.441/17.467ms; visibility itself is
14.329/17.347ms.33 of62 native intervals above50ms overlap gate work, while29
do not. This is correlation, not proof that every tail has one cause. The
existing idle-skip optimization remains correct; active input still needs
fresh foreground/permission/plane evidence and cannot bypass that authority.

Inspection of the actual platform ELF confirms its full alpha scan already
uses eight-pixel NEON loads/reductions under Clang18 `-O2`; adding hand-written
SIMD without timing evidence is not justified. The next platform experiment
should separately time fresh FB/FD inspection, mapping, cache sync, complete
alpha scan and unmapping. If repeated mapping dominates, test only a bounded
mapping reuse keyed by freshly verified DMA-BUF identity/metadata, never FB_ID
alone. Keep fresh before/after plane snapshots, all-pixel coverage, paired CPU
sync, fail-closed foreground behavior, FD ownership and destruction cleanup.
There is no such mapping-cache behavior change in this batch.

### Evidence And Remaining Work

Private artifacts under `/srv/wpe-build/chromium-pen/diagnostics/`:

- `y07-physical-current-20261020-{a,b}/receipt.json`: failed preparation and
  successful actor respectively, both restored; do not relabel `-a` as passing.
- `y07-physical-current-20261020-b/performance-native/pipeline-0.pftrace`, SHA256
  `01d8a0fe780ce0cb28b9c40b8ba037dc6e1e848439364091d3f19059bf34d5c5`.
- `y07-physical-current-{input,main}-analysis-20261020-final.json`: final
  source-bound identity joins. Earlier `-b/-c` exploratory outputs remain
  preserved and are not rewritten with new analyzer hashes.
- `y07-physical-current-stages-20261020-a.json`: actual-source negative control
  and exact first-update descendant scopes; overlapping stage quantiles must
  not be summed into false latency.
- `y07-paint-current-first-draw-reanalysis-20261020-a.json`: prior Paint evidence
  checked with the explicit first-attempt rule.

This is single-window localization, not a three-repeat CPU/GPU promotion,
physical scanout or second-SKU performance pass. The next optimization needs
to address measured PaintTree and submit/presentation waiting, preserving
coverage, frame ownership and rate. Do not repeat the rejected external-clock,
asynchronous-release or lowered-refresh experiments to hide this tail.

### Host Tests And Final Cleanup

Frozen `npm test` exits0 in295.76s; all908 enumerated source/test inputs remain
unchanged. The real collector/decoder tests cover11 physical-scroll,15 outer
performance,41 rotation/preflight,14 main-frame and5 input-pipeline cases,
alongside the existing native ASan/UBSan tests. This is not whole-engine
sanitizer or second-SKU acceptance. `npm run check` exits0 with the existing
cnpm recommendation and Node deprecation warnings, not a warning-free result.

Evidence SHA256:

| Artifact under `diagnostics/` | SHA256 |
| --- | --- |
| `y07-physical-current-20261020-b/receipt.json` | `8c7c47a5b5d0d9436af1a1037700a83ee01749e6e7a9cb4c8236195c71ad315f` |
| `y07-physical-current-input-analysis-20261020-final.json` | `f10c2367500d2d4e159749cf1b7cad178f82fd2c4269df8c1316a6f7fd1bc0c0` |
| `y07-physical-current-main-analysis-20261020-final.json` | `26a22563384c9dd278ebe78210650bc8d594ab6562f37b699c3e4cb107e3e522` |
| `y07-physical-current-stages-20261020-a.json` | `3f1ce6a5f6f84209bff08bc62e5c4b1fed2c164095972a1ef73e18d488f21494` |
| `physical-host-tests-20261020-a.json` | `688c5ab01722a022ac85a5c9955af2826a8c733eebd2733f796200684cb29566` |
| `physical-final-audit-20261020-a.json` | `3e2d150910c6e9b6bce84aecd1f88bfaaa5fa41ec03237a0d175711395f707ab` |
| `physical-staging-cleanup-20261020-a.json` | `b8be31b91030800c5e47b6afaf22fc8b29f2a944a24944c17c91e7ad4e8c7f61` |

The successful actor and failed preparation are independently audited: same
MiniApp273/birth89 live as sole DRM master; primary54 live;75/89/103 disabled;
all owned processes/app/data/transfers/forward absent; stock Mali retained and
no browser module; taint0 and unchanged absent crash counter; ALSA capture
closed, MIC OFF, MPP sessions empty and Master134/134. Retained kernel error
pattern matches0. Source-bound engine/platform verification and all final
analysis hashes match. The connected MI6 Android phone is not operated.

Archive-verified cleanup removes only824 duplicate expanded runtime files,
574112772 logical bytes, preserving the sealed125192252-byte AMR (SHA256
`45738ad0d013b036eda6764a861b077fe7aef58f2a240b518799f609fc0cdc62`),
canonical runtime, SDK, source, rollback/evidence and all user data. It does
not prune drivers, history, logs from failed attempts or unrelated projects.
