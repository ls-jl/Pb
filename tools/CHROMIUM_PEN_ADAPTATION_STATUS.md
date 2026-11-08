# Chromium Mali / MPP Adaptation Status

Standalone scope, 2026-10-31: this file retains versioned Chromium evidence,
not qualification of the relocated source tree. WPE metadata import is retired;
import-era results remain historical, not remaining user migration tasks.
See [source/provenance boundaries](REPOSITORY_SNAPSHOT.md). The cleanup does
not create a rebuilt binary, test result or hardware pass.

Started 2026-10-08. WPE remains installed and unchanged.

## Current Remaining-Adaptation Batch, 2026-10-30

The measured Orange/Y02 [stock-kernel GPU qualification](CHROMIUM_STOCK_GPU_LOAD_STATUS.md)
is complete for its bound normal cohort, including retained-browser PM, load,
physical input and full return. Older GPU-pending paragraphs below describe
their original versions, not the current result. Whole-browser/media migration
and public-release acceptance are still separate.

This batch adds an isolated normal-GPU system camera/microphone validation
path. It reuses the sealed current A4 AMR and real native consent/capture code,
not a new engine or a relaxation of the old CPU-only test. Actual current G_FMT
is an independent input; Y02 currently reports3264x2448 NV12. No S_FMT, preview,
recording or transmission is requested. Both pens now pass the
[native-direction joint-AV gates](CHROMIUM_STOCK_GPU_CAPTURE_STATUS.md), including
independent track stops, native Stop, source revocation, owned utility loss and
actual active Home, with current formats and full native return. The reported
30fps source setting is not sustained capture-FPS acceptance; encoding,
transmission, quality and the wider capture matrix remain separate.

The encoder [IRQ publication patch](../chromium/mpp-driver-patches/README.md#irq-metadata-publication-2026-10-30)
closes a reproduced metadata-before-handler bug in both probe paths. Actual
source sanitizer controls and a matching ARM64 aggregate pass. It is not an
admitted encoder KO: powered-off IRQ, task/DMA/RCB drain, binding/ABI and routing
still gate loading. Existing GPU and decoder payloads are unchanged.

Y02's read-only network check still exposes only loopback. Earlier zero-ICE-
candidate RTC failures remain; camera/mic local capture is tested separately
without changing Wi-Fi, ICE policy or adding a fake network. Occupied Y07 app8450
and all WPE/user data remain protected. No paid game or Douyin test is requested.

## Current Stock-Driver Follow-Up, 2026-10-28

The [full active goal](CHROMIUM_GPU_PRIMARY_GOAL.md) prioritizes a working
stock-kernel Mali path, not waiting only for Y07's existing driver. The
[reset-result split](CHROMIUM_MALI_RESET_RESULT_STATUS.md) reports diagnostic
failure without releasing unknown-DMA resources. The
[new ABI evidence](CHROMIUM_STOCK_SYNC_ABI_STATUS.md) matches fifteen additional
sync/QoS/stack offsets on live-bound Orange/Y02 images. All three authorized
pens are online; Y07 retains stock Mali, Orange/Y02 have no Mali node.
These are source/build and selected-field results, not new KO/browser acceptance.
Fatal physical quiescence, context recovery and full ABI remain open. No WPE,
runtime, AMR or device state is replaced by these batches.

## Current Goal And Candidate, 2026-10-25

Use the [current acceptance boundary](../chromium/PRODUCTION_ROLLOUT.md#current-acceptance-boundary-2026-10-25)
before interpreting the historical entries below. GPU is the primary target;
licensed Mali is conditionally redistributable, not categorically private.
CPU functional/fallback tests do not qualify current GPU behavior.

Source `ef089a3` builds raw engine `e6fc82ad5800...` with the native supervisor,
cooperative platform, scoped Mali and official MPP. The
[toolbar lifecycle repair](CHROMIUM_TOOLBAR_LIFECYCLE_STATUS.md) passes actual
method/SQLite sanitizers, full host regression and current Orange/Y02 four-direction
CPU UI checks. Separate [Y02 HEVC](CHROMIUM_Y02_HEVC_STATUS.md) and
[joint-AV](CHROMIUM_Y02_CAPTURE_STATUS.md) receipts retain their narrower versions.
No current-Mali or full adaptation acceptance follows from those results.

Read-only audit confirms only Orange/Y02 online, neither with `/dev/mali0` or
the three managed-OPP exports; Y07 is offline. The source companion remains at
public commit `cb94ee44dd47026919139ad6aaea7c5e88c197e4`, but its KO is not
stock-kernel compatible. No kernel replacement, forced module or public acceptance
flag change is authorized. The actual current diagnostic AMR passes pinned Mali
material checks but retains nine configuration/full-release/security blockers.
The [prepared ordinary GPU candidate](../chromium/PRODUCTION_ROLLOUT.md#next-gpu-qualification)
uses the same e6 engine without CDP, DRM capture, test URL or lifetime deadline;
its actual checker retains five release blockers. It is not installed or GPU-tested.

Next substantive GPU acceptance needs the compatible Mali device, current-artifact
functional/media/PM/performance evidence and the separate source/security review.
Do not erase historical failures, rerun CPU menus as GPU proof, or lower refresh,
isolation, consent or resource limits. WPE8449, real user data and rollback remain.

## Real Source-Built RGA Output Screen, 2026-10-23

[The explicit RGA output candidate](CHROMIUM_RGA_OUTPUT_STATUS.md) retains both
actual Weston references, waits for acquire fences and synchronously rotates
into idle scanout targets without CPU mapping. Source/license/ABI checks and
production-code ASan/UBSan pass. Y07 completes four actual directions and three
untraced dense rounds per portrait/landscape; the log proves at least 3345 RGA
browser frames. A matched GL control has 695 identical common payloads and only
the backend changed. KMS FPS remains essentially 28-29 and P95 remains 67.5ms;
no meaningful latency/throughput improvement is established, so keep ordinary
GL default. Retained pixels and clean Home/plane/GPU/RGA checks pass, not physical
scanout or full performance acceptance. Generated duplicates are pruned, WPE
and user data remain unchanged. Orange is authorized but not enumerated; its
result and broader adaptation/public gates remain open. The full goal is active.

## Capture Allocator Counters, 2026-10-22

[The capped allocator investigation](CHROMIUM_CAPTURE_ALLOCATOR_STATUS.md)
preserves two failed900s attempts and fixes legacy JSON's remapped-ID matching
with explicit clock windows. The marked64.871s GPU diagnostic passes/reparses:
malloc allocated counts grow17.4MB while thread cache shrinks4.7MB, then most
active counts release on stop. This is not simply unused thread-cache growth;
call-stack attribution is next, not blind trim/forced GC or a raised limit.
No engine/driver/policy change or15-minute/performance/public acceptance occurs.
The full adaptation goal remains active.

## Native Host-Observation Half-Rate Repair, 2026-10-22

[The production Observer repair](CHROMIUM_HOST_SCENE_CADENCE_STATUS.md) removes
completion-based double throttling only for paced callback subscribers. One UI
read/reply remains in flight, poll-only caching and500ms expiry stay unchanged.
The real regression first fails against the old header, then passes under the
repository ASan/UBSan configuration. Matched Y07 fixed/control60s GPU capture
cases pass; distinct publication gaps change P50/P95 from206/224ms to103/119ms.
An ordinary same-JSAPI Orange package also passes ten GPU/registered-Home cycles
with preserved eight-tab data and owned-resource cleanup; its exhausted Swap
still excludes new heavy capture acceptance.
No engine, driver, memory-policy or refresh change occurs. This repairs measured
scheduling loss, not arbitrary framework stalls or the separate native-memory
growth; full900s and broad performance/public acceptance remain open.

## Capture Renderer Counters And Renewed Authority Failure, 2026-10-22

[The read-only heap follow-up](CHROMIUM_CAPTURE_RENDERER_MEMORY_STATUS.md) binds
target counters to the actual single Renderer. From11s to106s, anonymous PSS
grows28572KiB while V8 used heap stays around1MiB and DOM remains1/26/14. Native
allocator ownership is still unproven. The diagnostic stops for a separate
547693us host-observation expiry:100ms JS refresh has not solved long-run
authority delivery. Original500ms expiry/resources remain, no forced GC or
engine change occurs, and owned sources/processes close. Next fix publication
latency and collect bounded native attribution; no900s acceptance follows.

## Renewed Orange Low-Cost GPU Screen, 2026-10-22

[Fresh ordinary Orange evidence](CHROMIUM_Y07_ORDINARY_LIFECYCLE_STATUS.md#renewed-orange-admission-2026-10-22)
passes ten scoped-Mali starts/registered-Home exits with eight-tab/Profile data
preserved, post-warm-up host growth4387KiB/+0FD and minimum sampled headroom
133952KiB. Original modules and MiniApp remain, owned GPU/process/plane resources
close. The user has made Orange available, but exhausted Swap/high parent
residency still exclude a renewed heavy capture result; no reboot or foreign
resource reclamation is performed. The full goal remains active.

## RTC Export Identity And Released-Phase Evidence, 2026-10-22

[The read-only object follow-up](CHROMIUM_RTC_DMA_OWNERSHIP_STATUS.md) preserves
the original strict-active failures and adds explicit matching-pass export
metadata plus a separately selected sustained-active/released-phase gate. The
new60s screen passes with no retained extra exports/MPP handles. The900s attempt
still fails at136s on sustained PSS+SwapPss growth33052KiB, above the unchanged
32MiB cap. Renderer anonymous memory accounts for the observed active growth;
GPU export counts return to the original idle identities after release. This
localizes investigation, not a GPU-leak verdict or15-minute pass. Full host tests
pass and owned sources/processes close. The full adaptation goal remains active.

## Real-Capture RTC Soak And Host Refresh Margin, 2026-10-22

[The bounded current46 media screen](CHROMIUM_CAPTURE_RTC_SOAK_STATUS.md) adds
current-format discovery and explicit60/900s native H264/Opus/DataChannel,
complete GPU-FD and process/resource checks. The60s baseline passes65s near10fps.
An initial900s setup is aborted for its insufficient fixture deadline; the
corrected run then exposes a517822us host-observation expiry, not an MPP failure.
The100ms JS refresh candidate preserves native500ms rejection and runs680s
without that expiry, but stops on one19->26 named-DMA-BUF FD sample. It is not a
15-minute pass or proof of a GPU leak; comparable released-phase ownership
evidence is next. Original thresholds/failures remain, full host tests pass,
owned resources close and WPE/user data remain intact. The full goal stays active.

## Orange Ordinary GPU Capture: Protective Stop, 2026-10-22

[The retained-module ordinary screen](CHROMIUM_ORANGE_GPU_CAPTURE_STATUS.md)
adds explicit Orange GPU capture admission, shared four-direction UI geometry
and sampled pressure protection with cleanup unblocked. Actual native Mali,
scoped maps, parent PDM and child microphone Deny are observed, but the first
camera attempt reaches42988KiB MemAvailable and stops below the unchanged80MiB
floor. It remains failed, not a media/rotation pass. Owned processes/sources
close; host, boot, original modules and camera format remain unchanged. Full
host tests pass. No repeated low-headroom attempt, foreign-resource reclamation,
kernel change or public promotion occurs. Normal reboot awaits user confirmation;
the broader adaptation goal remains active.

## Ordinary GPU Control-Center Capture Matrix, 2026-10-22

[Y07's current direct-default ordinary package](CHROMIUM_ORDINARY_CAPTURE_CENTER_STATUS.md)
passes four-direction cross-origin capture with real system-panel revocation.
Each mode completes nine per-document requests: both live sources stop on
authority loss, remain stopped after closure, and require separate reconsent.
Actual PCM/route/camera ownership and session-bound BLOCKED/CLEAR observations
are checked, not only webpage metadata. Home143/orderly cleans each fresh app;
independent final audit preserves the host/boot/taint and confirms idle GPU,
closed sources, unchanged camera format and no owned processes/forwards.
Full host regression passes. No production/runtime/driver changes or public
promotion occur. Orange parity, media quality/throughput, pacing, broader IME
and public-release gates remain open; the full adaptation goal stays active.

## Stopped-Browser Host Memory Screen, 2026-10-22

[A read-only two-SKU census](CHROMIUM_HOST_MEMORY_RESIDENCY_STATUS.md) separates
the stopped framework's pathname classes and resolves actual DRM drivers.
Orange's189352KiB card1 mapping PSS belongs to a node identified as RKNPU,
not Mali. It also retains476896KiB unlabeled PSS+SwapPss; neither finding proves
allocator ownership or safe reclaimability. Named app8450 bridge PSS+SwapPss is
880KiB, not the whole host's786404KiB. Y07's whole-host counterpart is356040KiB.
Both preserve host/boot/modules and idle GPU with no device mutations. No GC,
NPU reset, cache dropping or foreign app interruption is used. This narrows the
memory attribution problem; it is not a memory fix or a passing heavy benchmark.

## Ordinary Direct-Default Two-SKU Renewal, 2026-10-22

[Fresh ordinary lifecycle receipts](CHROMIUM_Y07_ORDINARY_LIFECYCLE_STATUS.md)
verify ten same-install actual Mali/registered-Home cycles on each of Y07 and
Orange, preserving eight tabs and the seeded Profile/browser data. Post-warm-up
whole-host PSS+SwapPss growth is20KiB/+0FD on Y07 and5272KiB/+1FD on Orange.
Two Y07 physical launcher/menu/power rounds also pass; keyboard evidence covers
textarea display and owned Done/Dismiss with unchanged text, not renewed natural
IME character/selection/composition support. Final full host tests pass.

This uses the unchanged d7ec engine/3bda backend with direct visibility default;
the rejected worker pacing result below is not promoted. The collector now admits
Orange's explicitly recorded same-boot modules without operating on them and
guards sampled headroom. Both GPUs are idle and test processes gone afterward;
WPE, kernels and user data remain unchanged. Orange's high initial parent memory
and full Swap are not fixed by a blank-page lifecycle result. Heavy-page pacing,
broader media/input and public-release gates remain open; the full goal is active.

## Cached GEM Actual Two-SKU UI And Negative Pacing Screen, 2026-10-22

[The actual integration follow-up](CHROMIUM_CACHED_GEM_STATUS.md) assembles a
matched direct/worker pair and verifies693 common payloads, five portable AMRs
and the full four-direction/menu matrix on Y07 and Orange. Orange's real
browser uses cached GEM and passes its1.84MiB self-test; both actors restore
their original hosts/modules. This is stronger than the earlier offscreen probe.
The Y07 dense screen nevertheless fails: landscape page P95 changes34.5->50.5ms
and KMS P95 changes51.15->67.52ms. Keep direct default; do not promote similar
FPS or the faster component as a pacing fix. Orange's dense control stops at
the unchanged80MiB guard before a valid sample; post-stop parent pressure and
full Swap need attribution, not blind cache dropping or killing foreign apps.
All artifacts/failed results remain; verified temporary duplicates are pruned.
Full host tests pass. Active-frame/input latency, broad media/SDK/public gates
remain open and the full goal stays active.

## Cached GEM Production-Wrapper Screen, 2026-10-22

[The supplied-kernel UAPI-bound fallback](CHROMIUM_CACHED_GEM_STATUS.md) works
on Orange without DMA heap nodes and without changing its kernel/modules.
The actual async visibility copy wrapper passes three repetitions (48 pattern
checks per device) over owned buffers: Orange uses GEM, Y07 preserves its heap route.
Orange production scan medians fall to1.33/1.43/3.67ms for960x266/266x960/
568x1210, excluding IPC and integrity-oracle overhead. The backend is rebuilt;
ordinary runtime/defaults and installed apps are unchanged. Next test the new
backend in the actual cooperative browser, not another allocation-only screen.
No broad smoothness, moving host-buffer authority or public acceptance follows.

## Orange/Y07 Offscreen GBM Copy Screen, 2026-10-22

[The bounded allocation/copy screen](CHROMIUM_GBM_COPY_STATUS.md) confirms
explicit linear GBM buffers can be exported, copied by the unchanged isolated
RGA worker and verified on both devices without dma-heap nodes or kernel
changes. Each final actor completes48 pattern checks and restores the original
host/DRM/module state. Two flags-based allocation failures remain recorded.
Production alpha scans still cost about10.5ms at960x266 and28ms at568x1210,
before copy overhead; do not promote this as a cached fast route. No browser
package/default changes, foreign app interruption or broader acceptance occurs.

## Verified Runtime Content Reuse, 2026-10-22

[The actual no-op/cache and portable-package checks](CHROMIUM_RUNTIME_CONTENT_CACHE_STATUS.md)
fix build-event-driven runtime duplication without bypassing fresh staging,
ABI/notice checks or original provenance. A real Ninja no-op changes metadata
but reuses the same canonical tree;1096 entries remain unchanged. Actual AMR
extraction first exposes a host-cache tag portability failure, then passes after
that tag is removed only from the package copy and source binding is retained
separately. All86 ELF payloads match the retained d7ec worker artifact.
Final full tests pass. No device install, GPU/pacing improvement, worker default
promotion or public-release acceptance is claimed. WPE/user data remain intact;
the broad adaptation goal remains active. Do not repeat the resolved cache
identity or rejected core-hot experiments as substitutes for remaining runtime,
multi-SKU, SDK input and security/source-release work.

## Current Gate, 2026-10-22

[The PaintLayer core-hot screen](CHROMIUM_PAINT_HOT_STATUS.md) builds a real
47-patch candidate and completes matched Y07 GPU four-direction checks plus
three untraced20s dense windows per layout/artifact. Native throughput improves
less than1%; landscape page-frame P95 changes34.8->50.1ms and fails the gate.
KMS P95 stays near67.5ms. Reject the experiment, remove its active patch/checks
and retain exact trial material outside production sources. A real46-patch
rebuild restores d7ec byte-for-byte; WPE and user data remain unchanged.
Only the tested explicit Falcon scratch-output option remains (`d19c7bd`).
This is evidence against repeating blind single-TU O3, not a pacing fix.

[The preceding Orange screen](CHROMIUM_ORANGE_GPU_ENABLE_STATUS.md) proves
native Mali/scoped WebGL and partial menus, but both actors receive framework
onHide before finishing; do not claim four-direction acceptance. Orange lacks
the dma-heap nodes required by explicit worker-v1, so that experiment cannot
be promoted there. Original modules are preserved, never unloaded or replaced.
[Admission source/delivery clock fixes](CHROMIUM_ASYNC_INPUT_STATUS.md) retain
their own real-source and bounded Y07 evidence, not broader performance claims.

The full goal remains active. Heavy-page/input pacing, ordinary direct-route
and second-SKU acceptance, sustained media, real SDK IME capabilities and
public/security gates remain separate. The build-event-driven duplicate-runtime
issue described by this earlier screen is fixed by the content-reuse batch
above; it is not an outstanding runtime blocker.

## Current Engine45 GPU Media And H264 Color, 2026-10-21

[Current Y07 source/codec regression](CHROMIUM_ENGINE45_MEDIA_STATUS.md) renews
actual camera/PDM, H264 WebCodecs/recording/RTC and seven lifecycle checks on
the a50 shader-cache engine. HEVC Main8 MP4/MSE and12 WebCodecs frames retain
correct non-neutral colors; Main10/HEVC encoding remain unsupported. The old
H264 gray-only probe is strengthened to24 frames/72 non-neutral patches, with
independent native/FFmpeg oracle checks and actual GPU error at most2. The
initial host suite exposes an incomplete old mock plane layout; its failure is
retained, then the duplicate sampler tests are consolidated and fixed without
loosening pixel thresholds. Four native/Home sessions and independent cleanup
pass; no new engine/driver/default policy or ordinary/four-direction promotion.
Public, wider SKU, SDK IME and pacing/physical-scanout gates remain open.

## Exact Input/Shader Stall Separation, 2026-10-21

[The reusable event-level reader](CHROMIUM_SCROLL_STALL_STATUS.md) replays1,276
actual input/display/native joins and actual shader descendants. The fresh13ms
trace has a97.819ms flush including81.944ms driver link/status, temporally
overlapping five inputs; the worst input reaches201.929ms. This is not the sole
latency explanation: the warm7ms trace has166 inputs over100ms without a complete
50ms flush, and the13ms regular P95 event is outside its long flush. Coalesced
inputs and nested phases stay separate; no P95 addition or outlier deletion.
Full tests pass. The rejected optional CPU-clock report remains rejected.
No engine/runtime/device test or default change occurs; broader gates stay open.

## GPU Preparation-Window First-Pair Rejection, 2026-10-21

[The explicit13ms follow-up](CHROMIUM_REPAINT_13MS_STATUS.md) keeps ordinary
backend bytes unchanged and binds otherwise-identical7/13ms packages. Full host
tests pass; both Y07 actors pass four GPU directions and clean up. FPS rises
35.223->43.455, but regular-input P95 worsens126.730->140.333ms and candidate
input still exceeds100ms. Stop remaining repeats at the preregistered review;
do not promote. One optional GPU-worker CPU-clock duration also violates its
existing reader guard; retain the failed full pipeline report, without clamping
or weakening validation. Independent monotonic input/native joins remain
explicitly separate. Nominal readiness improves, but producer/Viz queue/input
age remains unresolved. Orange is offline; no KO/system/WPE/user-data changes.
Owned resources are independently verified released; broader goal stays open.

## Same-Profile Shader Warm Restart, 2026-10-21

[The actual Home/native restart pair](CHROMIUM_SHADER_WARM_RESTART_STATUS.md)
preserves the private cache inode while changing Browser/GPU/supervisor/session.
Timed program construction drops68.9->6.7ms, with a cache hit and no warm driver
compile/link; max flush72.4->13.4ms. Full tests, four directions, repeated native
and cleanup pass. Input P95 still exceeds100ms. Per-frame preparation data, with
the correct repaint-start rather than vblank target semantics, supports further
deadline/queue investigation; no window/fence/default change is promoted.

## GPU Shader Link Attribution, 2026-10-21

[The bounded upstream shader/task diagnostic](CHROMIUM_GPU_SHADER_LINK_STATUS.md)
joins350 frames and402 complete flushes. One96.3ms flush contains89.4ms program
construction and71.2ms driver link/status; overall flush P95 is5.3ms. This
identifies a first-use hitch, not a complete pacing repair. A mistaken raw
category is retained as a failed preflight; real Skia macro ASan/UBSan and
wrong-category mutation checks now enforce the actual disabled-by-default
prefix. Four GPU directions and cleanup pass; input/pacing, warm reuse and
broader acceptance remain open. No engine/driver/default policy changes.

## Shader Cache Performance Result, 2026-10-21

[The sealed baseline/candidate screen](CHROMIUM_SHADER_CACHE_PERFORMANCE_STATUS.md)
completes twelve untraced20s dense windows and eight functional directions.
Real cache integration has no major steady-state throughput gain: KMS P95
remains approximately67.5ms. Layout-median relative checks pass, but all six
candidate windows miss50ms and one individual webpage P95 also misses its
relative gate. Preserve `passed=false`; no broad smoothness promotion follows.
The next bounded diagnostic should distinguish upstream Skia compile/link
scopes inside the known slow EndRaster flush, not blindly change queues or
tile sizes. Cleanup is independently verified; all broader gates stay open.

## Profile-Bound Shader Cache Repair, 2026-10-21

[The production cache integration](CHROMIUM_SHADER_CACHE_STATUS.md) implements
all four missing Content directory overrides, loads the existing validated
BrowserStore snapshot before GPU factories, and leaves Guest nonpersistent.
The rebuilt source-bound engine and AMRs pass the full host suite, ABI,
dependency and notice checks. Initial hardware collector failure is retained;
renewed four-direction GPU/Profile/Guest and CPU/native-menu trials pass. Real
disk hits survive restart, Guest has no persistent cache, and independent
cleanup finds no owned processes/plane with the stock GPU suspended. Exact
receipts and limits are recorded in that report.
No shader-cause, latency, physical no-tearing or broad performance promotion is
inferred from directory creation or compilation. Orange driver ownership is
separate from this Y07 engine repair; no new driver is loaded here.

## GPU ACK And Flush Attribution, 2026-10-21

[Exact predecessor release/ACK and GPU task evidence](CHROMIUM_GPU_ACK_STATUS.md)
finds Browser ACK P95 below0.1ms after release, not a justification for early
buffer reuse. Two finite captures complete eight functional GPU directions and
clean up. GPU command ancestry localizes one84.740ms task to a79.518ms EndRaster
flush; yielding more PaintOps cannot interrupt it. Production BrowserClient
also lacks all four shader disk-cache directory overrides, corroborated by
uninitialized disk-cache events. The next repair must initialize private
Profile-bound paths before Content GPU factories and preserve Guest behavior,
then validate actual cold/warm reuse; no latency/shader-cause fix is yet claimed.
Commit `dbad543` only guards the explicit GPU/task diagnostic; full tests pass,
engine/runtime/defaults remain unchanged and broader gates stay open.

## Pipeline Classification Repair, 2026-10-21

[The real trace-reader repair](CHROMIUM_PIPELINE_LIFECYCLE_STATUS.md) separates
repeatable nonproducing BeginFrame lifecycle markers from unique produced-frame
stages. Negative controls still reject missing/duplicated commits and invalid
identity/timing. Eight existing traces now replay2940 complete native joins;
the previously successful sample's timing remains unchanged. An exact Viz
thread/process census locates substantial pending-swap overlap, not proof that
unsafe early ACKs or more buffering are a fix. Full host tests pass; no engine,
runtime, driver or device installation changes. Earlier latency/tail failures
and the complete adaptation/public-delivery gates remain open.

## GPU Repaint Window Follow-up, 2026-10-21

[Commit7765bbb's isolated7/11ms test](CHROMIUM_REPAINT_WINDOW_STATUS.md)
preserves normal/CPU settings and synchronization, with bounded diagnostic,
source/manifest/compiler and public-refusal guards. Full tests/ABI/closure pass;
only the backend ELF differs between runtimes. Six fixed-order physical Y07
windows pass relative throughput/input gates, but pair-b fails the additional
frame-tail gate and the absolute100ms input target remains unmet. No default
or performance promotion occurs. Three further non-tracing deterministic
windows/configuration detect under1% throughput/memory variation within their
relative limits; they do not erase the physical failure. All32 direction
sessions/8 fresh installs clean up, GPU idles, WPE/user data remain untouched.
The lighter input/graphics-only follow-up now repeats the tail failure:
7/11ms FPS37.448/39.420, frame-interval P9533.848/50.631ms. First-input P95
improves130.816->92.036ms, but regular/inertial remains108.788/118.708ms.
The planned first-pair review stops redundant repetition, retaining every
failure and the ordinary7ms default. Exact-joined phases still expose material
post-submit waits; expensive Paint tracing alone does not explain the issue.
Eight more functional direction sessions/33 stopped pixels and independent
resource cleanup pass, with no engine/driver changes. Wider SKU, video,
real-site, default-direct and public gates stay open.

## Native Paint Attribution, 2026-10-21

[The owned native stack diagnostic](CHROMIUM_NATIVE_PAINT_STACK_STATUS.md)
obtains160 actual Y07 ARM64 observations without rebuilding or changing
engine45. Browser-reported child identity repairs the initial false rejection
of Linux merged process titles; failed-a remains failed. Actual-source
sanitizer/cleanup tests and frozen full regression-b pass. The retry completes
four-direction/scoped GPU checks and orderly cleanup; native Paint traversals
and layer updates remain diffuse, not one established hot function. Its
intrusive timings are not baseline performance. Existing trace/source-bound
headroom data support a separate diagnostic7-vs11ms repaint-window candidate;
no timer/refresh/fence or rendering policy changes yet. Performance, physical
scanout, second-SKU and public-delivery gates remain open.

## Bounded Paint Cache Attribution, 2026-10-21

[Patch0430 and its source/host guards](CHROMIUM_PAINT_CACHE_SEARCH_STATUS.md)
add explicit default-disabled search ranges/results, not a speculative cache
policy. Actual-source sanitizer equivalence and missing-event negative controls
pass; actor admission requires a rebuilt source-bound engine. The45-patch ARM64
rebuild has completed with fresh producer/notices/runtime binding and a new
sealed8450 AMR. The first Y07 control attempt fails its final raw-maps observation
on multiline anonymous labels and is restored, not accepted. Commit `c10c5ab`
adds the bounded native file-mapping observer; actual-source sanitizers and
frozen-input full tests pass. A fresh same-AMR Y07 off/on pair then passes the
four-direction functional/scoped-GPU and cleanup checks. Actual category
emission/ancestry now prove that forward-cache search is small in this workload:
251 selected searches across18 main frames, per-main union max1.766ms. Native
Paint remains26-27ms P95 and input-to-KMS116-136ms P95; performance still fails.
The off trace's separate detailed downstream analyzer rejects duplicated
non-production events and is not silently accepted. Previous engine/runtime
receipts and rollback remain intact; broader functional/public gates remain open.
The added typed-protobuf/pinned-processor calibration now executes nonempty hit,
miss, off and malformed cases through the real reader/SQL, including64-bit IDs.
Its frozen-input full suite passes. This closes a host diagnostic-readiness gap,
not itself real new-engine emission, GPU overhead or the existing latency
failure. The subsequent real emission above closes that diagnostic gap, not
overhead or performance acceptance.

## Current GPU Pacing Boundary, 2026-10-21

[Engine44 stage renewal](CHROMIUM_Y07_PACING_STATUS.md) reproduces the portrait
67.53ms KMS interval tail after the cache/color fixes. Exact joins cover550
native frames and852 Renderer main frames. Painting remains substantial, as do
downstream waits; no unique hot method or performance repair is claimed.
The bounded single diagnostic analyzer keeps default three-round admission and
all identity/loss checks. Native/runtime policies are unchanged, cleanup is
independently verified and Orange is not operated.
The subsequent ten-second physical short-swipe trace preserves12 DOWN/UP pairs
and settled pixels but still fails generation-to-KMS P95 at127-136ms. Native
Paint recording/cache/traversal and downstream waits need narrower attribution;
complete event delivery is not promoted to low-latency interaction.

## Engine44 Capture Follow-up, 2026-10-21

[Current Y07 capture evidence](CHROMIUM_COLOR44_CAPTURE_STATUS.md) binds actual
camera/PDM, hardware H264, paused finalization and GPU source lifecycle to the
color-fixed engine/runtime. Control-center revocation, owned source-service
loss and Home cleanup pass. The measured collector admission and real GPU
bracketing are tested separately; no engine/runtime or acceptance flags change.
The separate ordinary package also passes all four directions for actual
cross-origin requester/document consent, Stop and Home, without CDP or a browser
capture endpoint. Framework primary snapshots only locate launcher controls.
Orange's original KO pair is still loaded; its node exists and PenChat is not
interrupted. Safe unload and all-SKU/performance/public gates remain open.

## GPU Video Matrix Repair, 2026-10-21

The [colored HEVC follow-up](CHROMIUM_VIDEO_COLOR_STATUS.md) finds a real GPU
601-vs709 import error hidden by the old gray fixture. CPU raw YUV is exact;
GPU error28 matches forced601. Scoped patch0420 builds enginef862 with44 patches
and fresh bound notices; only the engine and notice manifest change. Candidate
native MP4/MSE/WebCodecs and retained color points pass with maximum error2.
Current H264 four-direction regression and final cleanup are recorded separately
in that follow-up: local/RTC and independent receive both pass after a strict
native-FD observation repair; the earlier status72 sample remains failed.
All owned helpers/processes/plane/forwards are released, GPU is idle, MiniApp
unchanged and combined full tests pass. Source tests distinguish actual attribute code from mocked EGL
boundaries; no refresh/memory/driver/CPU-fallback policy or acceptance flags change.

## Engine Notice Audit And Public Gate, 2026-10-21

The [strict GN notice audit](CHROMIUM_ENGINE_NOTICE_STATUS.md) now resolves the
seven original metadata groups through an explicit source/GN/resource-bound
profile:274 component records/282 original files, no discovery errors. The
actual generated bundle and shipping pack pass byte-binding checks. No engine,
device or old sealed runtime/AMR is changed. The new `96ab6a87` immutable runtime
and `a962a9f5`8450 AMR include the complete bound engine notices; all86 ELFs and
existing payloads are identical to the retained engine62fa runtime. The actual
AMR passes engine/Mali material checks but remains blocked by four independent
source/security/hardware gates. The ordinary AMR is not installed; a separate
bounded Y07 diagnostic with the same runtime passes GPU, scoped maps, four-way
geometry/touch/WebGL and orderly cleanup. No performance/media/IME promotion is
inferred. The earlier uncorrected audit remains failed,
not reclassified as complete. Supplemental pack changes are rejected by the
public archive checker; GPU itself remains conditionally redistributable.
Full regression-b/check and optimized notice-policy tests pass after a separate
test-fixture timestamp correction; the original full run-a remains failed evidence.

## Cache Repair Built And Orange GPU Regression, 2026-10-21

The [fresh43-patch engine and actual Orange trial](CHROMIUM_PAINT_CACHE_DEVICE_STATUS.md)
replace the pending-build status: engine62fa links successfully and passes
runtime/ABI/dependency checks. Only the engine payload changes against the
8577 control. Four GPU directions, viewport/toolbar, trusted taps, replay,
retained pixels and Mali WebGL pass. Explicit original modules remain idle;
no automatic load/unload or matched replacement is promoted. Earlier attempts
overlap PenChat testing or are deliberately interrupted; a later control run loses
its diagnostic connection. The candidate speed comparison remains unmeasured;
no FPS improvement is claimed. Cleanup preserves the foreign app's active plane
and all sealed artifacts; full npm tests/check pass. New-engine Y07 GPU geometry
is now renewed by the follow-up above; new-engine media/IME,
performance and all broader source/license/security gates remain open.

## Orange Explicit GPU Enablement, 2026-10-21

The [temporary original-KO trial](CHROMIUM_ORANGE_GPU_ENABLE_STATUS.md) enables
Orange's disabled GPU DT node and obtains real Mali-G52 EGL/GLES plus ordinary
browser GPU/Weston scoped mappings and a fresh presentation. The browser exits
normally; its package/processes/plane/probe files are removed. The original
modules intentionally remain loaded and idle until reboot because their known
teardown defect is not repaired. Taint4096 and module ownership are recorded.
No production autoload or managed-KO acceptance changes; the43-patch engine is
still building. Orange is no longer CPU-only for this explicitly enabled boot.

## Ordinary Y07 GPU Capture, 2026-10-20

The [ordinary four-direction cross-origin trial](CHROMIUM_ORDINARY_Y07_FRAME_CAPTURE_STATUS.md)
adds28 physical per-document requests, real Y07 PDM/camera, child removal,
fresh-document consent, two-document Stop and orderly Home. Both earlier
collector failures remain failed/restored. This uses the retained8577 engine
with explicit worker-v1 transfer, not the pending43-patch engine or default
direct-path promotion. Y07 source/plane/GPU-PM cleanup is independently checked;
the unoperated X7's other app is preserved. Encoding, continuous media quality,
performance, natural-IME/SDK, matched-kernel and release gates remain open.

## Paint Cache Search Repair, 2026-10-20

The [paint-cache repair](CHROMIUM_PAINT_CACHE_SEARCH_STATUS.md) removes repeated
scanning of an unindexed tombstone prefix without changing live-item lookup or
paint coverage. Actual original/current Blink methods pass ASan/UBSan and
300000 equivalent mixed requests; the pathological case drops from 262272 to
2176 list reads. Full frozen-input `npm test` passes. The 43-patch ARM64 engine
has since completed its owned build and bounded Orange GPU regression (above),
but is not performance accepted. [Storage recovery](CHROMIUM_BUILD_STORAGE_STATUS.md) preserves all
sealed packages and rollback while freeing verified staging and relocating
retired immutable runtimes. Real-page A/B, the 131ms input tail and all broader
adaptation gates remain unfinished; host algorithm counts are not device FPS.

## Native Paint Attribution, 2026-10-20

The [bounded Paint reporter diagnostic](CHROMIUM_PAINT_RECORDING_STATUS.md)
uses the same final engine/native runtime, with an explicit local ten-second
trace rather than an unverified renderer optimization. Y07 completes four-way
geometry/WebGL and twelve trusted swipes. Native layer Paint P95 is28.03ms;
the per-frame unaccounted PaintTree residual is now1.16ms P95, which is better
accounting, not faster execution. Three missing Paint observations stay unknown,
and input-to-KMS still reaches130.76ms. All6225 historical numeric values remain
unchanged under reanalysis. Default trace behavior, input authority, coverage,
buffer ownership and production defaults remain unchanged; no performance or
full-goal acceptance is claimed.

## Asynchronous Input Admission, 2026-10-20

The [seat integration](CHROMIUM_ASYNC_INPUT_STATUS.md) now connects actual
Wayland socket/timer readiness to the visibility reader and bounded raw-input
queue. File-identity pinning closes rapid permission revoke/restore replay;
real-source sanitizer tests reproduce both that race and a pre-submit profile
bug before their fixes. Final Y07 four-direction Chinese/OOPIF/empty-deletion
and owned-terminal regression passes. Natural firmware terminal, selected
ranges and composition remain unaccepted. An instrumented pinned candidate
reduces main-loop gate P95 from11.10 to4.26ms, but first input-to-KMS stays
about131ms and page throughput regresses in that sample. No performance
promotion or copy default is claimed. Final dense, ordinary UI, system-panel
media arbitration, X7 direct/global and resource-cleanup regressions pass
their bounded scopes; all wider goal gates remain separate. The previous
foundation below is historical, not the latest input-dispatch implementation.

## Readiness IPC Foundation, 2026-10-20

The [readiness-client batch](CHROMIUM_READINESS_COPY_STATUS.md) separates
nonblocking submission/completion, absolute deadlines and pidfd retirement,
with one shared compatibility state machine. Actual-source sanitizer tests,
54 Y07 private-buffer copies (27 readiness-driven), stopped-worker retirement,
four-direction GPU and six dense windows pass their bounded scopes. An asleep-
display attempt is retained as failed; native input protection is not bypassed.
Page updates remain about29fps, while67.5ms KMS P95 still fails admission.
The real input/visibility reader remains synchronous: event-loop integration
and latency acceptance are next, not claimed complete. Default visibility is
still direct; source-matched build artifacts, backups and cleanup are recorded.

## Reconnected Second SKU, 2026-10-20

[Current X7 fallback/global-IME evidence](CHROMIUM_X7_RECONNECTED_STATUS.md)
adds ten ordinary auto-to-CPU lifecycle/data cycles and four-direction natural
global confirm/cancel. X7 has no Mali node and lacks the managed-OPP kernel
interfaces, so this is not second-SKU GPU acceptance. Y07's existing GPU path
remains separate. Both original hosts and resources are restored. Build-input
checks and the test's concurrent-exit cleanup are repaired; engine/native input
behavior and the direct visibility default are unchanged. The first cleanup-
failed attempt is retained but not counted. Nonblocking admission and absolute
performance gates remain unfinished.

## Latest GPU-Primary Evidence, 2026-10-20

The [GPU-primary goal](CHROMIUM_GPU_PRIMARY_GOAL.md) supersedes blanket
GPU-private-only wording in historical sections. Current `be677e78310f...`
engine / `d143554fbc8e...` JSAPI Y07 results are indexed in
[current Y07 GPU evidence](CHROMIUM_CURRENT_Y07_GPU_STATUS.md): ordinary
lifecycle/UI, four directions, real textarea/OOPIF input and independent
H.264/HEVC media have separate bounded receipts, not inherited engine passes.

The same frozen engine now completes fifteen one-minute Mali dense-page
windows. [Sustained evidence](CHROMIUM_Y07_SUSTAINED_STATUS.md) records75
complete native FD censuses, stable core cohorts,335.03MiB sampled peak,
243 stopped-pixel checks and orderly Home cleanup. Its bounded resource screen
passes;28.82fps median does **not** waive the67.55ms P95 pacing failure.
[MPP resource evidence](CHROMIUM_MPP_RESOURCE_CYCLES_STATUS.md) separately
covers ten native adaptive-MSE release cycles. Neither is full adaptation,
public-release, all-frame physical scanout or second-SKU sustained acceptance.
The subsequent bounded [gate timing diagnostic](CHROMIUM_Y07_PACING_STATUS.md)
measures13–17ms timer-driven foreground/visibility checks on the Weston loop.
Only some late frames overlap them; this is evidence for a focused idle-path
optimization, not a complete pacing repair or permission to bypass input guards.
The [subsequent idle path](CHROMIUM_IDLE_GATE_STATUS.md) removes those redundant
reads; actual timer/evdev cancellation tests, Y07 four-direction fixtures,
system control-center volume/media and ordinary keyboard/power regressions
pass their bounded scope. Its final67.5ms P95 remains unaccepted.
Fresh [pipeline evidence](CHROMIUM_Y07_PACING_STATUS.md) now links1653 frames
after idle read removal. An external-BeginFrame prototype fails animation/
workload completion and is removed/quarantined; its trace exposes duplicate
clock-slot emission plus absent ACK evidence, not a default-pacing repair.
The unchanged default then passes three full-sampled windows and before/after
capture checks in all four directions. Source-clock repair/rebuild and the
absolute pacing gate remain separate unfinished work.
The [monotonic clock repair](CHROMIUM_WAYLAND_CLOCK_STATUS.md) now has an
actual-source red/green sanitizer regression and a completed41-patch ARM64
rebuild. Its new bounded Y07 trial passes four-direction/WebGL/cleanup checks,
but fails performance admission: KMS commits increase while actual page
updates regress11.62%. The source-bound option remains diagnostic only;
default behavior is unchanged and faster commit counts are not content FPS.
The [renderer follow-up](CHROMIUM_MAIN_FRAME_STATUS.md) fixes a32-bit trace-ID
truncation, rebuilds42 patches and correlates1485 actual main frames on Y07.
Drawn-frame Paint/CPU costs are similar; the optional source has much less
deadline headroom and later first draws. This is bounded diagnosis, not a new
default or complete performance/physical-scanout acceptance.
The [presentation-clock correction](CHROMIUM_PRESENTATION_CLOCK_STATUS.md)
uses guarded kernel sequence timestamps and fractional nominal-mode metadata.
Same-engine Y07 GPU regression and CPU compatibility pass, but throughput/
latency stay essentially unchanged and the absolute67ms pacing tail is still
unaccepted. This is a correctness repair, not a claimed stutter solution.
The bounded [Paint substep trace](CHROMIUM_PAINT_COST_STATUS.md) now separates
PaintTree from artifact submission on that same engine/platform. Drawn-frame
PaintTree P95 is29.414ms versus6.195ms for artifact push; per-frame interval
accounting leaves24.405ms P95 unattributed PaintTree work. No speculative layer
matcher rewrite or reduced cull coverage is applied. This is diagnosis only,
not a new performance/default/physical-scanout acceptance.
The new [Y07 trusted portrait-scroll trial](CHROMIUM_PHYSICAL_SCROLL_STATUS.md)
now uses measured568x1130 content coordinates and a real native auto-hide
toggle, not the first-SKU gesture train. Twelve contacts and stopped image
pixels pass, but exact display-ID input→KMS P95 remains203.859ms for first
updates. The main-frame analyzer also distinguishes explicit first draw
attempts from113 valid impl-side redraws. Active visibility checks still take
about14–17ms; painting and downstream presentation waiting both need work.
No engine policy or synchronization is weakened, and no speedup is claimed.
The [visibility cost breakdown](CHROMIUM_VISIBILITY_COST_STATUS.md) now measures
the actual production reader: about92% is the full alpha scan, not mapping or
observed page faults. A bit-exact wider-load experiment regresses scan cost
from13.49ms to44.13ms, so its code/build switch is removed and new packaging is
refused. Only explicit diagnostic counters remain; full foreground authority
and pixel coverage are unchanged, and performance remains unaccepted.
The [input-clock follow-up](CHROMIUM_INPUT_CLOCK_STATUS.md) fixes unchecked
authority/decoder/gesture clocks and cancellation reentry. Actual-C injected
fault tests and Y07 four-direction GPU plus ordinary keyboard/power regression
pass. No stale replay or toggle is allowed after time failure; the measured
67.53ms presentation tail is unchanged and still unaccepted.
The [RGA visibility-copy experiment](CHROMIUM_VISIBILITY_TRANSFER_STATUS.md)
passes18 owned patterns and36 static primary-frame comparisons on Y07.
Measured copy/read components are about3.3ms versus8.4ms direct reading in
that idle probe, not a browser speedup. No default transfer, engine, driver,
input guard or public-release gate is changed.
The [completion-time authority repair](CHROMIUM_AUTHORITY_COMPLETION_STATUS.md)
now rejects permission/scene changes during a visibility read while preserving
legitimate late heartbeats. Seventy actual-C scenarios, final Y07 four-direction
GPU regression and six ordinary keyboard/power rounds pass. Three private copy
experiments under the actual hole retain their component advantage, but the
browser transfer remains unchanged and the67.56ms pacing tail is unaccepted.
The [isolated copy-worker batch](CHROMIUM_COPY_WORKER_STATUS.md) now exercises
persistent neutral IPC, pidfd-bound retirement and54 exact private-buffer
copies on Y07. Components including IPC measure3.6--3.7ms versus8ms direct;
this is not browser input/FPS acceptance. The rebuilt default backend is
byte-identical and does not yet use the worker. Runtime integration, full
authority/failure tests and matched actual-browser timing remain next.
The [reader integration](CHROMIUM_VISIBILITY_COPY_INTEGRATION_STATUS.md) now
adds a bounded cache, self-test, sync/object-identity validation, executable-bit
restoration and sealed GPU-only opt-in. Y07 four-direction GPU/CPU, ordinary
keyboard/power and native media/control-center regressions pass their scopes.
Matched instrumented first-update P95 falls202.40ms to124.69ms, still above100ms.
Pooled landscape page P95 worsens22.40% despite similar FPS; default stays
direct. This is not full smoothness, driver-fault or second-SKU acceptance.

The exact G17 preferred-source companion is now publicly available with
reproducible source-only checkout evidence in
[public source delivery](CHROMIUM_G17_PUBLIC_SOURCE_STATUS.md). Kernel source
delivery, userspace redistribution terms, stock-kernel ABI admission and public
security/media-license gates remain separate. No mismatched KO is loaded.

## Current Native Integration (2026-10-16)

This is still the independent private test app `8001779591038450`, not a
permanent WPE replacement. Current startup is MiniApp frame/hole -> JSAPI
posix_spawn -> browser-spawn ELF -> browser-supervisor ELF -> cooperative
Weston/pen_browser. No run.sh, MiniApp pause or exclusive modeset is used.
The latest ordinary CPU/private-Mali renderer-authority candidate is
`fbbaf68d126c...`; the CPU tab-lifecycle candidate `52cfecf08578...`, CPU/GPU
native-dialog engine `e6e3386d60e0...` and the history-fixed
`d14ca5f52376...` CPU/GPU media and performance candidates remain retained.
Baseline memory policy,
JIT/Wasm/site isolation and the existing CPU/scoped-Mali paths remain.
The fbb engine now also has its own four-direction CPU/GPU local H.264/RTC
receipts and three-round native/portrait Mali revision comparison in
`CHROMIUM_CURRENT_MEDIA_STATUS.md`. The bounded comparison passes the relative
5% gates, not a 10% memory gain, physical scanout or second-SKU acceptance.
The same fbb engine now uses the exit-direction-fixed supervisor in CPU runtime
`...-f0a97cc7` and private-Mali runtime `...-8d84ef46`; all other payload files
are unchanged. Both repeat the four-direction tab/pending-Home suite and verify
the actual LF-terminated mode file against the exit receipt; see the tab index.
The subsequent `276cb069530f...` candidate retains the `5cd72e063a1c...` native
renderer recovery and fixes Stop during uncommitted Retry. First-SKU/native
CPU/Mali fault and aborted-retry trials pass; these
are not inherited ordinary/rotation/media/performance acceptance for that build.
The newer `7a24f793936d...` candidate fixes primary renderer loss while an async
Profile change is pending. CPU/Mali failure-recovery trials and the ordinary
CPU Profile race/timeout/retry pass; its separate evidence is indexed below.
The same frozen 7a24 engine now also has fresh CPU/Mali four-direction media
and natural global-IME receipts, rather than inheriting fbb results. Sixteen
local/RTC workloads and sixteen natural confirm/cancel terminals pass. These
do not replace the pending current-build performance, wider IME and SKU gates.

| Area | Evidence Index | Boundary |
| --- | --- | --- |
| Native Views menus/settings/theme/language | `CHROMIUM_SETTINGS_PARITY_STATUS.md`, `CHROMIUM_PORTRAIT_CHROME_STATUS.md` | Versioned first-SKU trials, not every current-version combination |
| Hole, input arbitration, restart lifecycle | `CHROMIUM_NATIVE_SESSION_STATUS.md`, `CHROMIUM_GPU_FINAL_REGRESSION_STATUS.md` | Controlled fixtures; another firmware/SKU remains untested |
| Independent data/Profile/Cookie/history | `CHROMIUM_WPE_IMPORT_STATUS.md` (historical storage-safety evidence only), `CHROMIUM_HISTORY_NAVIGATION_STATUS.md` | WPE import is retired; Guest state through hard controlled restart remains open |
| Keyboard/native focus/OOPIF | `CHROMIUM_IME_CONSTRAINTS_STATUS.md`, `CHROMIUM_IME_FOCUS_OWNERSHIP_STATUS.md` | Real global path passes; textarea firmware, external dismissal and general caret/composition remain open |
| Incremental Cancel semantics | `CHROMIUM_IME_PREVIEW_CANCEL_STATUS.md` | Keep-versus-restore contract is awaiting confirmation; production unchanged |
| Native JavaScript dialogs | `CHROMIUM_NATIVE_DIALOG_STATUS.md` | First-SKU CPU/GPU four-direction basic dialogs, navigation before-unload and isolated-frame confirm/destruction pass; new logical-tab lifecycle has separate acceptance below; composition, theme/locale and second SKU remain open |
| Logical-tab before-unload/unload | `CHROMIUM_TAB_LIFECYCLE_STATUS.md` | Current fbb CPU/Mali four-direction accept/cancel and pending-action Home pass; iframe/crash, other theme/locale and second SKU remain separate |
| Renderer failure and old-input isolation | `CHROMIUM_RENDERER_FAILURE_STATUS.md` | Current 276 engine passes first-SKU/native CPU/Mali SIGKILL, aborted Retry/Stop, native Retry/Home and pending-tab cancellation; OOM/GPU/child-frame and wider matrix remain separate |
| Isolated child-renderer failure | `CHROMIUM_CHILD_RENDERER_STATUS.md` | Same 276 engine passes first-SKU/native CPU/Mali OOPIF-only crash, parent preservation, old-reply rejection and native IME recovery; OOM/GPU/decoder faults, other geometry and firmware remain separate |
| Pending restart crossed with renderer loss | `CHROMIUM_PROFILE_RENDERER_FAILURE_STATUS.md` | Current 7a24 engine passes first-SKU/native CPU/Mali failed Profile-75 transaction plus renderer loss and native Retry; successful overlap, 72/73 faults and wider matrix remain separate |
| Earlier ordinary CPU package | `CHROMIUM_ORDINARY_PACKAGE_STATUS.md` | Versioned CPU launcher/IME/power evidence; newer same-engine CPU/private-Mali acceptance is recorded below |
| Actual renderer and ordinary Mali | `CHROMIUM_RENDERER_AUTHORITY_STATUS.md` | Same-engine CPU/private-Mali native rounds and actual feature/maps checks pass; four directions, another SKU, media/fault and full performance gates remain separate |
| Current four-direction CPU/GPU H.264/RTC | `CHROMIUM_CURRENT_MEDIA_STATUS.md` | Current frozen 7a24 engine passes all sixteen local/RTC workloads; functional decode/color/transport, not zero-drop or all-frame timing proof |
| Current four-direction global IME | `CHROMIUM_ROTATED_IME_STATUS.md` | Same 7a24 engine passes sixteen natural plain-text confirm/cancel terminals; arbitrary caret/composition, mutated incremental Cancel, OOPIF/rich rotation and textarea firmware remain separate |
| Home with active system IME | `CHROMIUM_IME_HOME_STATUS.md` | Same production 7a24/e61 CPU/Mali pass two-round physical Home and actual prior-session rejection; programmatic app-start with IME still leaks/retains an editor on this firmware and is not accepted |
| Current GPU raster and WebGL performance | `CHROMIUM_GPU_RASTER_STATUS.md`, `CHROMIUM_WEBGL_RASTER_STATUS.md`, `CHROMIUM_CURRENT_MEDIA_STATUS.md` | Warm comparisons and native GPU 15-minute screen; actual games, CPU/portrait sustained, startup/physical and second-SKU gates separate |

The missing native JavaScript dialog manager was reproduced without a DevTools
Page handler and implemented in the newer CPU candidate. See its separate
baseline/fixed receipts; earlier menu and media results do not cover dialogs.

CPU-clean and GPU-private payloads are separate; the newer official-API direct
MPP candidates exclude the disputed plugin. Development no-sandbox is an
explicit exception, not public-release/security/license approval. No new
Douyin or paid cloud-game testing is authorized. Use `chromium/README.md` and
the linked versioned receipts rather than the old prototype commands below.

All remaining sections describe the October 8-9 standalone prototype. Its
Content Shell/global-Mali/pause requirements and then-pending integration items
are historical evidence, not current native-runtime instructions.

## Initial Prototype Verified

- Mali EGL failure was a symbol-scope issue: Weston loads GBM via RTLD_LOCAL,
  so the preloaded compatibility shim's RTLD_NEXT cannot find a local vendor.
  Preloading the pinned libmali globally for Weston initializes GLES 3.2 and
  enables explicit synchronization. No EGL extensions were fabricated.
- Chromium's actual SystemInfo changed to `gpu_compositing=enabled`, WebGL
  enabled rather than readback, GaneshGL on ARM/Mali-G52. This was measured on
  the original trial binary; it is independent of the pending MPP build.
- A later scroll fixture still reported about 11 updates/s. Its resource/CDP
  collection was interrupted by the test timeout, so no performance improvement
  is claimed. Development DCHECKs were subsequently found still enabled in
  the non-official trial; new release parameters explicitly disable them.
- MPP b29e4b79 cross-build decodes all 120 frames of a generated 720p30 H.264
  sample on the pen. Native demo reports 888ms / 135.13fps. This is raw decode
  throughput, not browser playback FPS or full decoder RSS.
- Patched libv4l2 plus libv4l-rkmpp reports `driver=rkmpp`, H264 and exit 0.
  Only H264 is advertised by the initial runtime descriptor.
  Twenty reopen/close cycles leave the probe FD count unchanged (4 -> 4).
- GBM link-scope/fd-ownership test passes using the production shim.
- Production H264 splitter API-mock test passes ASan/UBSan for one-byte,
  valid two-byte and empty fragments. It is not a complete parser test.
- `npm test` passes. The tracked media build successfully reconstructs an
  isolated patched v4l-utils source from its pinned archive; MPP/plugin builds
  pass. Watcher and production process-group cleanup tests pass, including an
  unreaped leader. CPU/GPU shell and probe helpers cross-link successfully.

## Build Completed And Initial Device Acceptance

The final build completed on 2026-10-08 with exit 0. Private runtime:
`/srv/wpe-build/chromium-pen/runtimes/m150-a4eb94769368`.
The stripped Content executable is 184,486,680 bytes, SHA256
`920f0c1a86a492e7da01df19cbc2d870a660a5049b3c5ee4cc5a275184aa46b6`.
All 82 ELFs passed architecture/ABI/dependency checks; all device file hashes
match the manifest. The independent device directory is
`/userdisk/chromium-pen-m150-a4eb94769368`.

On ARM64 YoudaoDictionaryPen-794, browser CDP reports Mali-G52 GPU composition,
WebGL and hardware video decode enabled. The actual video decoder is
`V4L2VideoDecoder`, platform=true; the GPU process has the bundled MPP library
mapped and `/dev/mpp_service` open. A continuous 30-second 720p30 H.264 sample
was observed for 20 seconds: about 601 video frames, three initial dropped
frames with no subsequent increase; MPP's steady decode logs report 30fps.
GPU rasterization is software in this profile: CPU tiles + Mali composition,
not an all-GPU raster claim. WebGPU is reported disabled.

GPU-off software fallback selected `FFmpegVideoDecoder`, platform=false, and
continued playback. Both screenshots show the expected color pattern. All
trials were terminated normally through the supervisor (signal exit 143),
leaving no Content/Weston processes, decoder descriptor or owned GPU modules.
MiniApp PID 1821 was resumed, not replaced. No cloud-game time was used.
`npm test` and the focused shim, splitter sanitizer and process cleanup tests
passed again. See `tools/CHROMIUM_PEN_DEVICE_ACCEPTANCE_20261008.md` for limits.

Independent source branch `dictpen/m150-gpu-mpp`, baseline d3091a19, in
`/srv/wpe-build/research/chromium/chromium-150`. Production patch series is in
`chromium/patches`; no untracked source mirror is used for rebuilding.

The successful build used `JOBS=10`, one link, no ThinLTO/PGO; defaults remain six.
Logs/status are `/srv/wpe-build/chromium-pen/logs/{gn,ninja}.{log,json}`.
The full release rebuild after disabling development checks has completed.
Build success, ABI checks and initial acceptance do not make this a replacement
for the production WPE MiniApp.

The execution tool's one-hour session expired while Ninja continued separately.
Its remaining owned process was interrupted cleanly, preserving completed
objects, then resumed under user unit `dictpen-chromium-pen-build.service`.
This unit runs the same checked build script; it is not a second concurrent
build. Inspect with `systemctl --user status dictpen-chromium-pen-build` and the
JSON/log paths above. The successful final build receipt, not a running PID or
an older executable, is required for assembly.

Final graphics configuration is GLES-only: Vulkan/ANGLE Vulkan, validation
layers and all SwiftShader adapters are disabled, including Dawn's independent
`dawn_use_swiftshader` flag. Dawn GLES compatibility remains. Real M150 version
and pen-mode language/UA metadata replace content_shell's 999/Unknown defaults.

Fixed integration errors so far: AV1-off preprocessor scope, unused ChromeOS
request constant, generated stub dependency and HEVC unsafe pointer/length
construction. Splitter API now uses spans; one-byte H264 access is rejected.

The release rebuild then exposed upstream GLES-only build gaps: a Vulkan-only
Dawn/Ozone representation was included without libsync and Vulkan dependencies,
and a Vulkan context method was called outside its build guard. The patch series
now excludes that representation when Vulkan is off and guards the device queue
lookup. The existing Linux Ozone factory already rejects this WebGPU pixmap
interop; GLES/ANGLE and ordinary GL shared images remain enabled. Rebuild and
browser acceptance are still required; these source fixes are not a success
receipt. A thread heartbeat checks the build every ten minutes and proceeds to
bounded private runtime/device acceptance when a real successful receipt exists.

Follow-up (2026-10-08, Asia/Shanghai): the previous Vulkan/Ozone source
fixes compiled successfully. The next failure was `gpu_init.cc`'s unused
modifier-filter bookkeeping when both Vulkan and ChromeOS Dawn filters are
disabled. The local patch marks this configuration-dependent variable
`maybe_unused`, matching the adjacent factory declaration; warning checks stay
enabled. No device runtime has been replaced by these partial builds.

## Pending Acceptance

- 2026-10-09: the user approved no-sandbox development. The explicit
  `--development-no-sandbox` preflight now permits development past the kernel
  capability failure, without certifying production. A bounded local startup
  trial ran at `960x266`, measured 58.8 RAF fps and reported Mali page
  compositing/WebGL enabled; tile raster stayed software. MPP was disabled and
  no cloud-game time was used. The owned browser/compositor exited, owned Mali
  modules were unloaded, the same MiniApp resumed and the port forward was
  removed. This is still the standalone Weston prototype, not hole integration.

- Production replacement now has a separate gated rollout in
  `chromium/PRODUCTION_ROLLOUT.md` (baseline commit `556fd21`). On 2026-10-08,
  the current ARM64 firmware rejected user/PID/network namespace and seccomp
  primitives with `EINVAL`. Production cutover is blocked, not waived.
  Overlay TEST_ONLY passed without pausing MiniApp; the saved repeat preserved
  its identity and complete DRM state, but physical hole output is not yet
  verified. Reusable probes are in `chromium/platform`; WPE stays unchanged.

- Full resolution/codec matrix, audio, input, rotation, sustained memory use
  and physical scanout timing remain unaccepted. Feature status and video
  callbacks do not prove physical refresh rate or freedom from tearing.
- Four-second video looping triggers approximately one-second flush/seek
  pauses; steady non-loop playback is stable, but loop transitions need work.
- Real-page scrolling performance has not been compared on the new build.
- MiniApp hole integration, touchscreen/keyboard and product UI remain outside
  this initial hardware prototype; it must not replace the production browser.
- Public MPP binary release is blocked by libv4l-rkmpp's conflicting license
  notices. Original license files and exact revisions are retained.

## Trial Runtime Boundaries

`chromium/assemble_runtime.py --private` refuses an incomplete/stale browser
build, preserves the original trial, packages bundle-owned drivers/plugins,
and records source, media input and ELF hashes. `verify_runtime.py` checks real
AArch64 code, ABI ceilings and CPU/GPU dependency closure before deployment.
The validator now uses pyelftools: LLVM 23's version-info JSON is malformed for
some versioned libraries. KO executable sections are checked separately from
user-space `.text`, so genuine `.init.text/.text.unlikely` modules are not
mistaken for SDK stubs. Requirements are pinned in `chromium/requirements.txt`.

The standalone test launcher requires explicit no-sandbox and MiniApp pause
acknowledgements. It has a bounded lifetime and only resumes the verified host
process or unloads its own modules. A MiniApp PID change aborts the test; such
changes have occurred during this session, so stable product lifecycle is not
claimed. This is not the production hole integration. Firmware ALSA output
plugins are an explicit external dependency, not silently copied into the pack.

`tests/fixtures/media.html` and `tests/collect_media.py` collect actual frame
progress and CDP decoder properties from generated local H.264 media. Fixtures
are not shipped. No cloud-game time is used. CPU fallback video remains software
in this initial profile; VPU-without-Mali and production input need later work.

## Harness Lessons

Use the repository's non-PIE sanitizer flags and
`ASAN_OPTIONS=abort_on_error=1:handle_segv=0` on this host. The initial PIE run
hit recursive ASan signal output. Native tests now have 10s timeout and a
64KiB output-file limit. Missing Clang18 sanitizer archives are not a reason to
silently skip instrumentation; the verified GCC harness is used instead.
