# Completion-Aware RGA Visibility Integration

2026-10-22 follow-up to `c0c9ec9`. This is an explicit experiment, not a new
browser default or performance promotion. It changes the integration after
the recorded alpha timing failures; it does not repeat the old cached-GEM,
NONBLOCK or finish-clock experiments unchanged.

## Ownership And Failure Handling

- The production asynchronous copy consumer uses a completion-aware client.
  A validated late synchronous RGA reply ends ownership but returns EXPIRED,
  never READY. It does not expose pixels or authorize input. A new complete
  authority check is required under the existing two-recheck/100ms input cap.
- Freshness remains 200ms first/30ms steady; resource-only waiting is bounded
  to 200ms first/100ms steady. Missing, invalid or unknown completion retires
  the worker and pins resources until confirmed exit. No deadline is renewed.
- The immutable owned startup self-test may validate a completed late copy;
  that self-test is not page visibility evidence. An active READ lease is BUSY.
- Explicit RGA initialization, format or transfer failure now fails closed.
  It cannot silently scan the original uncached buffer as a CPU fallback.
  Ordinary default direct visibility remains unchanged.
- Trace metadata counts actual complete full-frame copy results, not helper
  presence. This counter is not an input permission or freshness signal.
- Integration revision2 binds ten consumer/cache source inputs and five actual
  compiled backend units. Worker-v1/copy-v1 wire framing intentionally remains
  compatible; no fictitious protocol bump or JSAPI rebuild is claimed.

The existing strict client constructor/probes retain their original behavior.
RGA/alpha ownership is mutually exclusive. Public packaging explicitly rejects
this unpromoted copy payload. This restriction is about this experiment and its
unresolved RGA provenance, not a blanket prohibition on licensed Mali delivery.

## Tests And Artifacts

Two pre-fix tests reproduce late-ACK retirement and silent fallback. Actual
client/worker/fake-RGA and visibility/seat sanitizer tests now cover expired
completion, same-worker recovery, hard resource timeout, pinned FDs, malformed
replies, unsupported formats and active READ exclusion. Manifest/source and
public-archive refusal tests pass. Full frozen `npm test` finishes with
`check_repo: all checks passed`; `npm run check` exits0 with the existing cnpm
recommendation and Node deprecation. This is not a warning-free CLI result.

All nineteen code/test inputs remain frozen through build and testing. Under
`/srv/wpe-build/chromium-pen`:

| Artifact | Identity |
| --- | --- |
| Source snapshot | `diagnostics/copy-completion-source-inputs-20261022-a.json`, SHA256 `88ef3c3e1607ae8f6fc52161aa581f7f3a26965024f8034f486a1069e6aa9ab3` |
| Full host log | `logs/copy-completion-host-tests-20261022-a.log`, SHA256 `356fe6303293fa5313b1b212845a824d9bb8c07bb83c4131acfbcbf1185b017e` |
| Backend | `platform-copy-completion-20261022-a/pen-backend.so`, SHA256 `707bde7597c1b4f539421e4960347bb4074b42da929e01221b380838916d6260` |
| Component | `build/copy-worker-85c3dcdad90c54b3`, worker SHA256 `5da5b5d834926822094a605c8284f570f22f89c441e5bd79f65b6fb5f9632068` |
| Copy runtime | `runtimes/pen-m150-03f1c8d8fd6f-88d36767ae2cf61c` |
| Direct control | `runtimes/pen-m150-03f1c8d8fd6f-51d1cde2bf8d59d1` |

Engine03f1/JSAPI9bf5, Mali, media and refresh configuration remain unchanged.
No Ninja/engine rebuild. ARM64 ABI, source/manifest and static dependency checks
pass. All694 common runtime files have identical bytes; the copy candidate adds
only its helper, worker-local RGA DSO, header license and capability marker.

Sealed AMRs and both receipts are preserved under
`/home/ls-jl/dictpen/chromium-artifact-archives/copy-completion-20261022-a`:

| Package | SHA256 |
| --- | --- |
| `functional` | `43a6b5f4f0efb2fa2d48d67d4abfc83f18ac50e93e84235a6a86dfed48818eb7` |
| `physical` | `acfa1592570f7f815299b62849982eff9b4441983dec99aae0522e3b5910b5c2` |
| `control-physical` | `85aa04cdda60202e032ec7e8d511f7790624ff7864d4222ae76ad39a8f296e3c` |

## Actual Y07 Result

Only Y07 `7G12000010905426`, stock AArch64/boot a352f245, MiniApp273/birth89,
taint0 and built-in Mali receives installs or input. The functional candidate
passes retained hole pixels, trusted corner clicks, multitouch, advancing
Mali WebGL/scoped mappings, triple-pair toolbar switching and control-center
isolation/recovery. Receipt `copy-completion-hostscene-y07-20261022-a/receipt.json`
SHA256 is `64c8b43b94ac812e8830e37ffbe396632850e3cf76e339e5ea1c8212ea67325c`.

One fixed-order copy-then-direct pair uses fresh8450 sessions, identical guarded
twelve-swipe input and instrumentation. Both complete four-direction functional
checks and cleanup. Heavy performance is measured in native portrait only:

| Observation | Copy | Direct |
| --- | ---: | ---: |
| Page starts / ends / cancels |12 /12 /0|12 /12 /0|
| Actual scroll range |4431px|8410px|
| Completed copy results / visibility samples |143 /143|0 /129|
| Complete scan mean |2.808ms|13.963ms|
| Page update FPS |22.264|20.173|
| Page interval P95 |84.5ms|101.1ms|
| KMS completion interval P95 |50.648ms|67.527ms|
| DOM MOVE delivery delay P95 |55.2ms|46.8ms|
| Edge PSS before / after |302597 /342742KiB|301746 /341902KiB|

All edge SwapPss samples are0. The worker maps RGA but not Mali. Scan mean is
not asynchronous whole-job latency; DOM delay is not physical input-to-pixel
latency. Higher copy FPS does not establish a speedup: realized scroll work
differs, MOVE delay worsens, and page pacing still fails the target. There is
no repeated/untraced/performance or physical-tearing promotion. The earlier
landscape regression remains relevant; landscape functional success here is
not landscape performance acceptance.

Receipts under `diagnostics/`:

- `copy-completion-physical-y07-20261022-a/receipt.json`, SHA256
  `95da6735824a9e5bfe7f473749da82aa57fe9c26906a48d9bc579cf7d9cc8a9a`.
- `copy-completion-direct-physical-y07-20261022-a/receipt.json`, SHA256
  `12e3ef5f7520a805b9ddba5c0b0a3be9f29edf2e947298e5a3a90f8574cd62ca`.
- `copy-completion-final-audit-20261022-a.json`, SHA256
  `fd0eda22b5c8857e5ee4ec8cf4c13d2a87d83c8ec48f8a89aa87d9c2a9af05ce`.

The audit rehashes source, canonical runtimes and all archived runtime members,
compares common payloads and validates stored structured gate records. Its
initial raw-log replay attempt fails because the collector's mode log precedes
the benchmark; post-window raw text was not retained. Parsed records are in the
receipt, but independent raw-log replay is explicitly **not** claimed. Preserve
post-window raw logs in a future collector batch rather than relabeling this gap.

## Cleanup And Remaining Work

All three trials restore MiniApp and remove fresh8450. Independent final reads
show unchanged boot/taint, no owned browser/Weston/copy process or ADB forwarding,
sole MiniApp DRM master and suspended/zero GPU. No kernel/module/firmware,
WPE8449, existing user data, swap or refresh change occurs. Verified package
pruning removes1,807,061,052 logical bytes of sealed-AMR-identical expansion;
canonical runtime, SDK/source, evidence and sealed rollback archives remain.

Orange testing is authorized, but the final ADB inventory contains only Y07.
No Orange command or load/unload is performed. On connection, verify measured
DT, boot and retained-module ownership as documented in
[Orange GPU status](CHROMIUM_ORANGE_GPU_ENABLE_STATUS.md); never unload the
known-unsafe original pair or force an incompatible replacement.

Keep default direct. Input/workload equivalence, tail latency, portrait/landscape
performance, second-SKU behavior, sustained/media regressions, physical scanout
and RGA source/public-delivery gates remain open. The full adaptation goal stays
active; a functional four-direction result is not whole-browser completion.

## Queued Input Dispatch Follow-Up

The next source-frozen batch reproduces a separate seat scheduling defect:
completion arrives while additional evdev reports are readable, but the old
callback defers admission and the next callback starts another authority job.
The pre-fix real-Wayland/sanitizer test aborts with an unconsumed physical UP
(`logs/completion-dispatch-baseline-20261022-a.log`, exit134). This is a concrete
ordering failure, not proof that it caused every reported slow frame.

The completed callback now drains the same bounded evdev reader immediately
under the plane/scene/permission result it just verified. It does not cache CLEAR
across callbacks or bypass a pending/expired check. A ready callback whose FD was
already drained performs no new job. Six real-loop cases cover paced DOWN/MOVE/UP,
permission replacement, blocked host scene, covered/error result and disconnect;
existing authority, eighteen expired-recheck and physical triple tests pass.

The collector separately preserves original post-window Weston text before
parsing, with exclusive0600 creation, session, length and SHA256 binding. Bad
parsing retains the text; repeated reads cannot overwrite it. Actual callback
tests cover both outcomes. New device logs replay exactly through the production
parser; earlier batches without retained text remain explicitly unverified.

Five inputs in `diagnostics/completion-dispatch-source-inputs-20261022-a.json`
stay unchanged through full `npm test`, CLI check, ARM64 build/ABI/dependency
checks and all device runs. Snapshot SHA256 is
`51774740ceea33a23d029a3e5525a6a2d29abea586da7b609bbf20a25e44b400`;
full host log SHA256 is
`109acb7676919f75e8231573663d08ccb3b5944a0597ceae9718890dd23b3a73`.
CLI retains the same existing advisories. Backend
`platform-completion-dispatch-20261022-a/pen-backend.so` SHA256 is
`1ed1e5f65530a5137d4a1bb857211c1243b17fbefe635cb55a44e16b54aba0b9`.
Engine/JSAPI, driver, media, clocks and refresh settings remain unchanged.

The copy/direct runtimes are respectively `pen-m150-03f1c8d8fd6f-8bba84d4699d1e9d`
and `pen-m150-03f1c8d8fd6f-49b4e3c4858521e0`; all694 common files are identical.
The worker remains copy-v1, with rebuilt compatibility receipt
`build/copy-worker-4d30674551056e88`, not a different RGA algorithm or driver.
Sealed AMRs/receipts are under
`/home/ls-jl/dictpen/chromium-artifact-archives/completion-dispatch-20261022-a`.

Y07 alone passes the new hole/WebGL/scoped-map/multitouch/triple-pair/control-center
trial and both four-direction functional runs. Native heavy input observations
from one copy-then-direct instrumented pair are:

| Observation | Copy | Direct |
| --- | ---: | ---: |
| Starts / ends / cancels |12 /12 /0|12 /12 /0|
| Realized scroll range |16911px|31226px|
| Copy results / visibility samples |109 /109|0 /127|
| Full scan mean |2.540ms|14.030ms|
| Page update FPS / interval P95 |17.672 /100.4ms|21.271 /100.3ms|
| KMS interval P95 |33.940ms|67.575ms|
| DOM MOVE delay P95 |65.4ms|37.6ms|

Do not compare these to the previous pair as equal work: scroll distance changes
substantially, and counters/pacing measure different stages. Current page pacing
still fails the target; no generic latency improvement or RGA promotion follows.
Independent display-ID/clock-checked trace analysis matches all12 first scroll
updates and finds generated-scroll-to-KMS P95 of129.965/202.237ms. This remains
above the target, and is not hardware-interrupt/optical input latency. Pipeline
receive-to-draw P95 is33.829/51.330ms; callback wait is6.870/20.937ms. Percentiles
are not additive; unaccounted wall time must not be labeled GPU or scheduler time.
The remaining full-frame pipeline needs work, not an unchanged NONBLOCK retry.

The independent source/runtime/archive/raw-log/cleanup audit is
`diagnostics/completion-dispatch-final-audit-20261022-a.json`, SHA256
`704ac997deba42f500e51961e45a23b38e2ae85f039a9c05dbdf1c4c56328d88`.
The separately bound four offline analysis outputs and processor/source hashes
are in `diagnostics/completion-dispatch-timing-audit-20261022-a.json`, SHA256
`0796cdc4468c6a052a1189a80d8775e9f107cdfed6ba21860c2fe67bb54d59c3`.

All three fresh8450 trials restore MiniApp273/birth89 and the same boot/taint0.
Independent final reads confirm no owned processes/forwarding, sole MiniApp DRM
master and suspended/zero GPU. WPE and existing data are preserved. Verified
expanded-package pruning removes1,807,062,900 logical bytes; sealed archives,
source, SDK and canonical runtimes remain. Orange is still absent: no module or
Orange-device operation occurs. All broader acceptance gates above remain open.

## Contact Stream Clock Continuity

A subsequent producer-only batch fixes another reproduced input defect. The
admission queue previously discarded its time origin whenever temporarily empty,
even with a finger held. A later batch could be independently shifted, or bypass
the queue with a timestamp earlier than the emitted DOWN. The actual queue test
first fails its20ms source/delivery interval assertion; after fixing the queue,
the real Wayland seat test independently fails because the caller still bypasses
an empty but active stream. Both original failing logs are retained under
`logs/admission-stream-clock-{baseline,seat-red}-20261022-a.log`.

The queue now retains one source/delivery timeline until every admitted contact
ends. A later event in that stream cannot bypass it. A new contact whose source
time precedes the previous shifted boundary is paced instead of going backward.
Duplicate/missing contact transitions, capacity and clock/order failures cancel;
authority, geometry, expired work and control-center checks are not relaxed.
ASan/UBSan executes fragmented empty batches, two contacts ending separately,
new-contact boundaries, overflow, cancellation and backward source/delivery
cases. The actual decoder/admission/gesture/Wayland test verifies MOVE and UP
retain10ms/20ms source intervals despite separate visibility waits. A legacy
fixture's independent tap is moved after its preceding two-second scenarios;
the old synthetic clock rollback is not used to weaken the production guard.

**The Chromium consumer is not repaired in this batch.** Source inspection finds
`WaylandTouch::OnTouchDown/OnTouchMotion/OnTouchUp` passing protocol time into
`wl::EventMillisecondsToTimeTicks`, but that implementation returns
`ui::EventTimeForNow()` under its upstream TODO. The pinned Linux TimeTicks
implementation uses CLOCK_MONOTONIC. Thus corrected producer timestamps do not
prove corrected Chromium velocity or hardware-input latency. The three exact
read-only consumer reference hashes are retained in the source snapshot; no
engine patch, GN change, recompile, driver or refresh change occurs here.

Full frozen `npm test`, CLI check, ARM64 backend build, ABI/source/dependency and
AMR checks pass. Existing cnpm/Node advisories remain. Six tested source inputs
are bound by `diagnostics/admission-stream-clock-source-inputs-20261022-a.json`,
SHA256 `0ad34b8ed8cfd806d0c9aa56ebad801b626761e2450b2526fe55408a9e3157db`.
Full host log SHA256 is
`bbc53c98d6817c1c10ebb76e1ac4d9bd5cb2e5ac7eae579e0869a1db775c5c78`;
backend `platform-admission-stream-clock-20261022-a/pen-backend.so` SHA256 is
`c4126b0abc59be9a3eb4f6bd37b7e4a8a6265078800958112fcc043a8980332e`.

Y07 alone passes the copy-path hole/WebGL/multitouch/triple-pair/control-center
check and copy/direct four-direction functional trials. Both heavy native traces
record12 starts/12 ends/0 cancels. Bounded diagnostic DOWN/UP logs now retain
evdev source time, protocol time and pre-notify observation time; no MOVE/file
logging is added. Independent checks hash and replay original window logs and
match all12 ordered single-contact endpoint pairs per path. Duration error is
exactly0us; copy has one constant8385--25274us shift per contact, direct has0.
This validates endpoints, not every MOVE, optical scanout or engine consumption.
Copy's pre-notify observation can still be29.969ms later than protocol time.

Copy/direct page updates are20.300/23.067fps, interval P95 is84.6/83.6ms, and
realized scroll ranges are16001/4201px. KMS P95 is50.603/67.522ms. Do not infer a
performance win from unequal work or confuse these stage measurements. No RGA
default or full pacing/velocity acceptance is granted. Both variants still use
engine03f1 and JSAPI9bf5; all694 common payload files match. Runtimes end in
`d06a5cbf61cca305` (copy) and `67ff27dac888fa15` (direct), with compatibility
component `build/copy-worker-fd2b281c5a3b5c43` and unchanged copy-v1 algorithm.
Sealed AMRs/receipts are under
`/home/ls-jl/dictpen/chromium-artifact-archives/admission-stream-clock-20261022-a`.

The source/reference/runtime/archive/raw-log/endpoint/cleanup audit is
`diagnostics/admission-stream-clock-final-audit-20261022-a.json`, SHA256
`d030fec4279427c5f9ee84e2036234e9b4c4a049824adc6e6934707c8a3b969f`.
It retains every measured endpoint and the duration calculation. Its explicit
`consumer_clock_fixed=false` must not be read as a complete touch-timing repair.
All three trials restore MiniApp273/birth89 and boot/taint0; independent final
reads show no owned process/forward, sole MiniApp DRM master and suspended/zero
GPU. Verified sealed-identical pruning removes1,807,070,778 logical bytes.
WPE, user data, source/SDK, canonical runtimes and archives remain. Orange is
absent; no module operation, reboot or kernel change is performed.

Next implement a Pen-specific touch-clock conversion, not a global change to
unrelated Wayland input. Bind it to the owned compositor's CLOCK_MONOTONIC
contract; test32-bit millisecond wrap, old/future/invalid times, contact cancel
and per-seat continuity without inventing timestamps. Rebuild the actual engine
from its pinned patch/overlay inputs, then verify protocol-to-Chromium timing
and physical gestures on GPU and CPU. Existing generation-to-KMS observations
must not be relabeled as evdev-to-screen latency. Wider performance, both SKUs,
media, public/security and the full adaptation goal remain open.

## Owned Chromium Touch Clock

The next batch repairs the actual consumer. Pinned Chromium's Wayland converter
returns receipt-time `EventTimeForNow()`, ignoring the protocol milliseconds.
The preceding engine's retained native RGA trace has12 endpoint-duration errors
of2.6--31.6ms (`diagnostics/touch-clock-old-engine-duration-baseline-20261022-a.json`,
SHA256 `f0c04749ff1331d52e7ac8ce81886a4572e8bda8e7f16acdcae7cfacdce46058`).
This is an invariant failure, not a new equal-work performance comparison.

Patch `0460-preserve-pen-touch-clock.patch` changes only the explicit
`--pen-runtime` touch path. The owned compositor publishes CLOCK_MONOTONIC
milliseconds; pinned Linux TimeTicks uses the same clock. Conversion reconstructs
the nearest-past32-bit wrap, checks clock/age/order and tracks up to10 contacts.
Invalid time or target cancels and quarantines the held group; malformed contact
identity stays blocked until wire cancel. It never invents receipt timestamps to
hide failures. Other Wayland input retains upstream behavior. Pen cancellation
also clears pending touch frames so a later wire frame cannot replay an old
DOWN. It completes cancellation even during drag; physical drag-and-drop is a
separate pending regression gate, not accepted by the source fixtures.

Tests compile the actual pinned listener/header plus the patched clock, and the
actual cancellation method, against explicit platform API boundaries. Original
implementations first fail their timestamp/pending-frame assertions. Patched
ASan/UBSan cases cover wrap including raw0, old/future/backward clocks, target
loss, contact overflow/identity, cancellation/recovery, both dispatch policies
and unrelated runtime behavior. This is not a sanitizer build of all Chromium.
The retained final report is `diagnostics/touch-clock-source-test-20261022-c.json`.

Six inputs remain frozen through full `npm test`, CLI check, actual engine
rebuild, packaging and device tests. Snapshot
`diagnostics/touch-clock-consumer-source-inputs-20261022-a.json` SHA256 is
`414ef52583d1c8af4dfd395ccb8285a7980253399e3f8656efdb090ce4dd5303`;
host-test log SHA256 is
`dd53dc1051ff8f5caabae41b69eb9fcc1d93cb2c539d6d91074a416030131631`.
The48-patch replay, production dependency graph, ARM64 ABI/closure and source
bindings pass. Unstripped engine SHA256 is
`576b28f4bb12eecbaece7e9356c116d29f5f8ec4f07d4074a33957b70e654aa7`.
BackendC412 and JSAPI9bf5 are unchanged. No JIT, memory, refresh, driver, RGA,
visibility default or media protocol is changed. The new GN-bound notice audit
contains274 components/282 original notices; public/legal/security gates remain
independent. Falcon omits a staged root LICENSE: the actual archives instead
contain the byte-identical project notice at
`assets/browser-runtime/share/licenses/direct-mpp/project-LICENSE`; do not claim
a root archive entry or complete public packaging acceptance.

GPU runtime is `pen-m150-576b28f4bb12-2d2f88aa22c55a5d`; CPU runtime is
`pen-cpu-m150-576b28f4bb12-08aeaff8fa850213`. Both use the same stripped engine
and default direct visibility, without the RGA/alpha-reader experiments.
Three sealed8450 AMRs and source/package receipts are under
`/home/ls-jl/dictpen/chromium-artifact-archives/touch-clock-consumer-20261022-a`:

| Archive | SHA256 |
| --- | --- |
| `gpu-functional` | `428c90acd0bf66dce7534097eb5b0e9cdcfdc8802b6f3540f4bdde8416bd4a34` |
| `gpu-physical` | `2c2c122a2fe9b1d5ea7497adab028365f20ea09f0b6e7bd9399ecdff5e359329` |
| `cpu-physical` | `7666444d1a04b9b1d4f26b5f602dced949412d435e90b29a248c67b1adcf2695` |

Only Y07 is online. Its GPU hole/scoped-Mali/WebGL/multitouch/triple-pair and
control-center trial passes. GPU and CPU each pass four-direction basic geometry,
native clicks and menu checks. Independent raw-log hash/parser replay matches
24 ordered native endpoints to their DOM events per path:12 starts/12 ends,
0 cancels, duration error0ms and epoch-offset spread0ms. These are protocol-to-DOM
endpoints, not every MOVE, every rotated timestamp, IRQ or optical latency.
Producer admission delay remains; old receipt-time latency observations are not
relabeled under the new clock basis.

GPU/CPU page updates are17.874/17.581fps, page interval P95 is101.2/101.4ms and
KMS interval P95 is67.434/50.684ms. Realized scroll ranges are10478/16059px:
do not infer an equal-work GPU/CPU speed comparison or performance improvement.
Heavy-page pacing remains below target and requires separate attribution work.

The final independent source/build/runtime/archive/raw-log/timing/cleanup audit
is `diagnostics/touch-clock-consumer-final-audit-20261022-a.json`, SHA256
`f852c445bbfd0707b1e2b6906ad6fd77b2c4fc87097710bb5194af15cc67f61c`.
All trials remove fresh8450 and restore MiniApp273/birth89 on the same boot,
taint0. Final reads show no owned processes/forwards, sole MiniApp DRM master,
released plane75 and suspended/zero GPU. Verified sealed-identical expansion
pruning removes1,718,735,304 logical bytes; root reserve remains over20GiB.
WPE8449, existing data, rollback/source/SDK and canonical runtimes remain.
Orange is authorized but absent, so no Orange command, module operation, kernel
change or reboot occurs. The full adaptation goal remains active; second-SKU,
sustained pacing, physical DND, wider IME/media/UI and delivery gates stay open.
