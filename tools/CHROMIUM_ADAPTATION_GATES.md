# Chromium Adaptation Acceptance Gates

## Standalone Scope, 2026-10-31

The standalone source cleanup and provenance boundary are recorded in
[REPOSITORY_SNAPSHOT.md](REPOSITORY_SNAPSHOT.md). This index's earlier engine
hashes, device results and path references remain tied to their original builds;
none qualifies the relocated sources or newly assembled artifacts. No rebuild,
test or device acceptance is claimed by the documentation cleanup.

WPE metadata import is retired from standalone scope. Import-era reports below
retain historical SQLite initialization, data-preservation, Tabs and lifecycle
evidence, not a current migration requirement or supported startup option.
Current data acceptance concerns independent Chromium state and preservation
of all unrelated installed apps/user data. General device and keyboard/API
references remain applicable within their documented SKU/firmware boundaries.

## Read First: Current Evidence Boundaries, 2026-10-25

Latest source candidate: raw engine
`9254bc5d84989259a80a3e4d6a69c69b20ffbd0724abf34cea4f1e64dced2f84`.
The [decoder initialization repair](CHROMIUM_DECODER_INITIALIZATION_STATUS.md)
removes throwaway hardware probes from each stream initialization without
caching capabilities or weakening real native creation. Actual-method
sanitizers, full host/build checks, Y02 four-direction HEVC/MSE and Orange
native H264/receive-RTC CPU/VPU controls pass. These are not Mali/performance,
independent-host/encoder or full-public-release acceptance; Y07 is still offline.

The [session restoration guard](CHROMIUM_SESSION_RESTORE_STATUS.md) prevents a
failed restore from being overwritten by final shutdown, validates inactive
navigation before WebView construction, and reports startup-data failures as76
without GPU retry. Real ARM64 policy/store checks pass on Orange/Y02; a Y02
full-engine headless error-path run retains the original SQL snapshot. These
are session safety checks, not new GPU/UI/IME/media or public-release acceptance.

The [always-on RGA source gate](CHROMIUM_RGA_SOURCE_GATE_STATUS.md) rejects
missing/changed sources, hidden tar payloads and unbounded experimental launches
under normal/optimized Python. Real ARM64 compilation and a delivered-source
optimized rebuild preserve the exact library/source-kit bytes. This host-only
repair neither enables RGA output nor changes the c62 GPU runtime/engine;
hardware, performance, legal and whole-public-release gates remain separate.

The [upstream acquire-fence guard](CHROMIUM_ACQUIRE_FENCE_STATUS.md) verifies
captured source statuses after the final GL fence, before KMS presentation.
Actual-callback/pixman sanitizer tests reject failed inputs, retain pending
output, and keep one unchanged asynchronous deadline. Flushed core references
remain covered. This does not enable the default-off legacy sync-file protocol,
prove anything about absent implicit fences, or replace Y07 GPU/performance
acceptance. The c62 engine, Mali and MPP bytes remain unchanged.

The [GPU sync-file completion repair](CHROMIUM_GPU_FENCE_STATUS.md) rejects
readable-but-errored rendering fences before copy/presentation/release. The old
production helper fails a negative-status control; focused sanitizer ownership
tests, ARM64 platform build and Orange/Y02 helper controls pass. Engine, Mali
and MPP inputs stay unchanged. Y07 is offline: actual GPU frames, white-flash
behavior, query cost and sustained operation remain unaccepted, not inferred
from helper mocks or another device's CPU results.

The [public-startup policy repair](CHROMIUM_PUBLIC_STARTUP_POLICY_STATUS.md)
changes host archive checks only. A real GPU-package metadata control previously
passed declared gates despite actual development no-sandbox startup; V4 now
rejects it while still verifying the pinned conditional Mali grant. Explicit
startup types and malformed repaint input remain fail-closed under Python `-O`.
This is not a native sandbox implementation, new hardware/engine acceptance or
public-release approval; current development artifacts remain blocked.

The preceding **source candidate** is raw engine
`c62cd6a0b6f2a00471906c8c219a404d2496477f80a4190da1c92a1619576d98`.
Its [capture-permission notification repair](CHROMIUM_PERMISSION_SUBSCRIPTIONS_STATUS.md)
publishes native grant/revocation and host-authority restoration to existing
Permissions API listeners, with current Content policy checks and re-entrant
observer safety. Actual-method sanitizers, ARM64 build/notices/ABI and one
Orange native CPU/PDM Stop/control-center/service-loss/Home trial pass. Y07 is
offline; this is not new GPU, camera, sustained, performance or public acceptance.

The [cross-document permission follow-up](CHROMIUM_FRAME_PERMISSION_ISOLATION_STATUS.md)
keeps that engine unchanged and adds final-reader Orange CPU native/90/180/270
real parent-PDM/OOPIF-camera grant, removal/recreation, independent observer
revocation and active rotation cleanup. A separate same-engine native case
verifies Home while both sources remain active; the matrix's own final Home
is idle. Cold-start diagnostic and package-type rejection controls remain
preserved. This does not transfer CPU evidence to GPU or wider media/release gates.

The preceding **source candidate** is raw engine
`f62aa92ff6c621a0af551165ffa4d8c9d9788fec7f4e3c37b8c5950779a9d22d`.
Its [renderer-popup departure repair](CHROMIUM_POPUP_DEPARTURE_STATUS.md)
routes foreground opens through queued/before-unload/unload ownership rather
than destroying the opener directly. Actual-method sanitizers, ARM64 build,
source/notices/ABI checks and Orange/Y02 four-direction CPU cancel/accept/Home
cases pass. Wider popup semantics, Y07 GPU and performance remain separate;
no driver/media/refresh policy changes or full-goal promotion are implied.

The preceding **source candidate** is raw engine
`02f1a61158508b18e3c3a0a54ad9b571219349df7cae871e146686ce3b5af60a`.
Its [MPP encoder Worker bounds repair](CHROMIUM_ENCODER_WORKER_BOUNDS_STATUS.md)
rejects native capacity/length/header faults before allocating/copying. Old actual
methods reproduce an ASan overread; new actual-method fault/valid controls,
ARM64 build, notices, ABI/closure and package checks pass. Only engine/notice
manifest bytes change in its GPU runtime. No new GPU hardware acceptance exists
while Y07 is offline; neither this guard nor a successful build proves a fix for
the older visual/reset/soak failures.

The preceding source candidate is raw engine
`bef1fb786de1302ffb6bd19f3a766a1a93b862190b6e36340b8758cf842dedf4`.
Its [decoder capability repair](CHROMIUM_DECODER_CAPABILITIES_STATUS.md) stops
reporting native H264 when loading/context initialization fails. Actual-method
sanitizers, Orange CPU/VPU H264/Main8 and Y02 four-direction H264/RTC checks pass;
these retain their individual synthetic/physical-observer boundaries. The GPU candidate has no
new Y07 hardware acceptance. The438 engine below remains the last independently
qualified GPU artifact, with its interrupted soak and cleanup still unresolved.

The separate [active RTC Home follow-up](CHROMIUM_ACTIVE_MEDIA_HOME_STATUS.md)
now verifies native-direction Orange/Y02 CPU/VPU shutdown while H264/Opus and
DataChannel are still active: Home alone stops both sessions, with orderly
storage receipts and no agent TERM/navigation/fixture stop. This closes the
specific earlier media-cleanup observation gap, not GPU, four-direction,
ten-cycle, sustained or independent/capture acceptance.

The current55-patch engine is raw SHA256
`438692b5028cb6f6d33f13c2873afd5bf124b4cd1b4fa84ca46a0bbe71036be2`.
The [three-device theme follow-up](ADB_DEVICE_MATRIX.md#dark-theme-border-follow-up)
changes only native UI in the preceding `f73b528f...` engine; platform and
bridge remain separately bound. The new
[ordinary GPU four-direction real sender](CHROMIUM_REAL_SOURCE_SEND_STATUS.md#four-direction-gpu-follow-up-2026-10-25)
adds real camera/PDM, independent H264/Opus/DataChannel and native Stop evidence
without changing media/driver code. Its receiver/FD/census failures remain
preserved and explicitly scoped; this is not the full goal or public release.
The separate [ordinary independent GPU-loss matrix](CHROMIUM_RTC_ENCODER_RECOVERY_STATUS.md#ordinary-independent-four-direction-follow-up-2026-10-25)
then verifies all four directions across one owned GPU child death per fresh
session, with the same original page/peer/tracks and native encoding continuing.
It does not transfer its short recovery result into prolonged/resource/quality
or other-device acceptance; the incomplete-ledger control remains failed.
The [independent post-fault soak attempt](CHROMIUM_POSTFAULT_SOAK_STATUS.md)
is interrupted by Y07 USB/ADB disappearance before its900-second observation
window. Its receipt stays failed/restored=false; device cleanup and cause remain
unverified. The host peer/forward are gone. Do not transfer short recovery
counters, host-only unit tests or another device's status into acceptance.
The separate [current Orange decoder-only control](CHROMIUM_REAL_SOURCE_SEND_STATUS.md#current-orange-decoder-only-control-2026-10-25)
confirms that its current registered driver set has no encoder: native send
stays failed, while explicitly classified OpenH264 real-source sending and
Main8 MPP WebCodecs/MP4/MSE decoding pass. These are native-direction CPU/VPU
subsets, not new GPU, four-direction, sustained or public-release acceptance.

The preceding `f73b528f...` [encoder-initialization repair](CHROMIUM_ENCODER_INITIALIZATION_STATUS.md)
fixes a reproduced pre-native-ready rate update; it does not establish the
cause of every older intermittent one-frame/rate failure. The
[input-gap repair](CHROMIUM_INPUT_GAP_STATUS.md) separately rebuilds the platform,
and the [Y02 follow-up](CHROMIUM_Y02_FRAMEWORK_STATUS.md) changes only the bridge
to `5abc793e...`. Their exact scoped receipts supersede older unsupported cases,
not the whole adaptation or public-release gates below.

The earlier55-patch candidate has raw SHA256
`68486e982ff469ece07784033c6ac26597fa5bf571ceaf2d9a8571ba3a6e563f`.
Its [pending-layer match repair](CHROMIUM_PENDING_LAYER_MATCH_STATUS.md) bounds
repeated missing-ID scans while preserving actual matching order/predicates.
Source sanitizers, fresh Y07 GPU A/B/four-direction checks, Orange CPU UI and a
short native media case pass. Heavy-page long intervals remain about51ms page/
67.5ms KMS: this is not a perceptible speedup, physical-tearing fix or full goal.
The separately bound54-patch e2ef engine's
[exhausted-iterator repair](CHROMIUM_NATIVE_ALLOCATION_ATTRIBUTION_STATUS.md#exhausted-iterator-release-2026-10-24)
passes actual-class sanitizer cases and fresh Y07 four-direction GPU/H264/RTC
regression. Its subsequent [held-iterator controls](CHROMIUM_NATIVE_ALLOCATION_ATTRIBUTION_STATUS.md#held-iterator-controls-2026-10-24)
show lower stats-related sampled retention for800 exhausted iterators after one
explicit diagnostic collection, while partial iterators remain usable/populated.
This is one case per cell, not lower ordinary/sustained memory or faster pages.
The retained53-patch d087 engine remains the separately bound baseline below;
its [encoder recovery report](CHROMIUM_RTC_ENCODER_RECOVERY_STATUS.md) binds
the source/build, unchanged platform/JSAPI/Mali/MPP payloads, one actual Y07
GPU-service loss, a separate normal media matrix and Orange four-direction CPU
UI. It does not promote older complete-browser or performance acceptance.

This file retains historical batch records below. A later failure or unresolved
scope in an old record is not automatically current; a later short pass is not
proof that every original requirement is complete. Read each linked artifact's
actual hashes, device, observers and limits before transferring evidence.

| Requirement Group | Current Evidence And Open Boundary |
| --- | --- |
| Production Content/Views and reproducible build | The55-patch candidate passes fresh source/overlay/dependency, ARM64 ABI, notice and package checks; only engine/notice-manifest payloads change from54. No Shell/test support is linked. Independent module sanitizers are not a whole-engine sanitizer build. |
| Full UI, settings and data | Current53 Orange CPU verifies menus, eight Tabs, themes/languages, four directions and native startup/search/Home behavior with an explicit terminal peer. Its separate metadata-import/Home result is historical; import is retired, not a remaining standalone requirement. Current53 Y07 separately verifies Profile/Guest/Cookie/site-data clearing, cross-direction Home persistence, real web settings and native-direction eight-Profile creation/rename/name limits/Home reentry. Other settings, natural edit input and rotated/ordinary management retain separate scope; UI entry alone does not certify every operation. |
| Hole, ownership, input and lifecycle | Platform/JSAPI hashes remain bound; current53 Orange rotations and Y07 presented GPU-loss recovery/Home pass. Ordinary ten-cycle and control-center/foreground evidence retains its own source/artifact scope. No MiniApp pause, modeset or foreign-plane takeover is allowed. |
| IME and both firmware backends | Earlier real global/textarea, Chinese, OOPIF and stale-reply cases remain scoped. Y07 natural system Confirm, noncollapsed selection and composition metadata are not certified by owned Done/Dismiss. No missing public SDK is invented. |
| Camera, microphone, codecs and volume | Current438 Y07 ordinary GPU independently sends real camera/PDM in four directions with native Stop; its new timestamp/FD evidence is [scoped separately](CHROMIUM_REAL_SOURCE_SEND_STATUS.md#four-direction-gpu-follow-up-2026-10-25), not physical quality, long/faulted transport or other-SKU acceptance. Current53 real sources, paused recorder finalization, H264 native send/receive and local GPU-loss recovery retain their artifact scopes. HEVC Main8/system-volume results remain separately bound; unsupported HEVC encoding/Main10 must not be advertised. |
| Sustained resources and performance | [Current53's separate905s/182-observation local capture window](CHROMIUM_RTC_ENCODER_RECOVERY_STATUS.md#current53-sustained-capture-follow-up) passes the explicit v2 sustained-plus-release rule, with zero released FD growth/no new recognized export; its raw FD peak still fails the strict v1 rule and memory grows about30MiB. This is not a post-fault soak, independent/physical quality, heavy-page pacing or broad game-performance acceptance. RAF/static DRM capture is not input-to-photon or zero-tearing proof. |
| GPU and two-SKU hardware | Y07 uses stock Mali with scoped loading. Orange currently has disabled GPU DT/no node and only CPU acceptance; known-unsafe legacy KO and mismatched managed candidates are not retried. The user forbids changing system kernel/boot/DT. |
| Public delivery | Licensed Mali is conditionally redistributable, not categorically private. Exact original notices/provenance, all dependencies, matching GPL source delivery and codec/security requirements still apply. Fresh current Y07/Orange probes reject user and privileged PID/network namespaces plus seccomp filtering; the two examined upstream sandbox prerequisite paths are unavailable. Local bundles/declarations are not public or independent legal/security clearance; the no-sandbox exception is development-only. |

The complete adaptation goal stays active. Next work must close an actual open
scope with new source/runtime evidence or a properly bounded hardware case, not
repeat a passing short test and relabel it full adaptation. Preserve WPE8449,
user data, rollback and failed evidence throughout.

The [evdev gap repair](CHROMIUM_INPUT_GAP_STATUS.md) closes a reproduced stale
toolbar-quiet candidate: old Y07 GPU toggles after a real kernel queue overrun;
the new reader invalidates it, resynchronizes and accepts fresh clicks/gestures.
This is a native input component result, not universal disconnect recovery,
performance, physical scanout or complete input-arbitration acceptance.

The [persistent ADB matrix](ADB_DEVICE_MATRIX.md) records all three authorized
pens and their independent calibration. Y07/Orange current four-direction UI
subsets pass; Y02's first actual trial is failed/restored at unsupported host
scene admission. Its matching symbol offsets but changed implementation hashes
require a new audited firmware adapter, not an input-gate bypass.

The [Y02 firmware follow-up](CHROMIUM_Y02_FRAMEWORK_STATUS.md) provides that
read-only two-ELF proof: all38 locations, unchanged bodies and exactly25 changed
ADDs addressing identical constants. The new bridge restores actual Y02 CPU
four-direction UI and native control-center block/recovery without bypassing
unknown-firmware checks. The historical failed cases remain preserved; broader
Y02 IME/media/GPU/performance and public release remain unverified.

The [display-power follow-up](CHROMIUM_DISPLAY_POWER_STATUS.md) distinguishes
normal Y07 live sleep (owned processes stop and GPU suspends) from a failed
asleep startup diagnostic. Its old/new three-second off-start controls do not
reproduce a leak. The new read-only startup guard is bounded hardening, not a
claim that all heating or power-management requirements are fixed.

The fresh [WebCodecs control matrix](CHROMIUM_WEBCODECS_CONTROL_STATUS.md)
adds native-direction Y07 GPU CBR/VBR rate/size reconfiguration:48 exact
encoded/decoded frames, real MPP output/FD/library evidence and scoped Mali.
Its first observer failure is retained and corrected against the upstream
post-flush reinitialization path. The subsequent fresh four-direction followup
passes192 encoded/decoded frames and32 phases through real72 restarts; an asleep
pre-codec failure and verified short wake remain separate. This is not camera,
sustained/physical quality, bitrate/performance or the intermittent RTC fix.

The fresh [current54 Orange UI regression](CHROMIUM_CURRENT54_ORANGE_UI_STATUS.md)
passes four real rotations on CPU, physical menus/themes/languages, portrait
eight-Tab operations, menu replacement/outside-dismiss and interrupted paging.
Its sealed runtime/JSAPI and all696 payloads are bound; both hosts and owned
resources restore. Orange still lacks a GPU node: this is not GPU, media,
natural IME, sustained/performance or public-security acceptance. Existing WPE
metadata-migration evidence remains independently scoped to current53 below.

The current55 followup additionally renews that Orange CPU UI subset and short
Y07 native H264/Opus/DataChannel receive/decode. The later
[allocation and canvas controls](CHROMIUM_NV12_ALLOCATION_STATUS.md) correct its
sender attribution:320x180 intentionally falls back before VEA creation, while
640x480 initializes actual MPP and emits one frame, then fails `rate-config` and
falls back. Plain and explicit-modifier NV12 allocation fail separately; this
does not invalidate working NV12 imports. Receive success is not sustained
hardware-encode acceptance; the parameter-update defect remains open, and
separate real-source sender evidence retains its original scope. The subsequent
[rate-update diagnostic](CHROMIUM_NV12_ALLOCATION_STATUS.md#encoder-parameter-boundary-diagnostic)
adds failure fields and actual-method sanitizer coverage. Its three short Y07
cases do not reproduce that error; public1bps/500kbps acceptance is not proof
that VEA receives those rates. No rate clamp or failed-run dismissal is promoted.

A separate [initialization-window repair](CHROMIUM_ENCODER_INITIALIZATION_STATUS.md)
fixes a deterministic legal early-rate failure after Initialize acceptance.
It coalesces one pending config and preserves validation/worker ordering.
Its host timing regression does not establish that the old one-frame device
failure had that cause; that attribution remains open.

The [owned Done return-race repair](CHROMIUM_Y07_CURRENT_IME_STATUS.md#owned-done-return-race-2026-10-24)
prevents an implicit800ms onShow/blur cancellation from overtaking a pending
1500ms public getter. Actual original-JS timing regression fails; repaired
tests and a fresh current53 Y07 committed-text/Profile/Home matrix pass.
Three bounded public-blur/defocus/system-key controls remain failed/restored:
an uncommitted word cannot be promoted to confirmed text, and a2-unit preview
is not a terminal. Failed flush branches are withdrawn, not shipped as a
fix. This closes that timer race, not natural/preedit/range/composition,
Orange hardware, performance or the full adaptation goal.

The historical [current53 Orange migration follow-up](CHROMIUM_CURRENT53_ORANGE_MIGRATION_STATUS.md)
verified an independent import and Home reentry on CPU:8 actual Tabs,
active logical ID36,737 source visits,14 settings and retained navigation stacks.
The original DB/WAL hashes remain unchanged; Cookie/site data are not imported.
The first observer-port conflict remains a failed/restored case; the new case
runs only after the Y07 observer releases its port. This is not multi-Profile/
nonempty-bookmark, all-setting behavior, Orange GPU or ordinary/public acceptance.

The [current53 native-allocation follow-up](CHROMIUM_NATIVE_ALLOCATION_ATTRIBUTION_STATUS.md)
repairs opt-in diagnostics to capture one owner-bound high-heap checkpoint,
without changing production policy. A fresh905s/182-observation local GPU RTC
window passes unchanged v2 resource/release checks, but still grows about30MiB.
Matched ELF stacks show materially more native stats/IDL allocations at high
water than after spontaneous counter drops. Native Stop and post-reload resource
samples have distinct scope. This is attribution, not retaining-root proof,
reduced-memory/performance acceptance or a production memory fix.
Its subsequent explicit60s stopped-source control requests one inspector
collection before reload: sampled native stats/IDL allocations disappear, with
the original document intact. This shows reclaimability in that case, not a
permanent-leak fix or natural resource release. The opt-in is default-off,
source-idle guarded and non-retryable; production GC/driver/render policy stays
unchanged. Do not transfer post-intervention release checks to ordinary use.

The subsequent54-patch iterator repair releases its native handle at actual
exhaustion and keeps repeated terminal calls safe, without changing shared live
owners, estimating backing charges or adding GC. Fresh Y07 four-direction Mali,
local H264 and synthetic RTC/Opus/DataChannel with real stats iteration pass.
The separately bound held-iterator comparison now supports that narrow release
boundary, not the30MiB growth, sustained/ordinary/performance, Orange GPU or
public-security gates. No new production GC or estimated backing charge is added.

The [fresh two-SKU sandbox prerequisite check](CHROMIUM_CURRENT_SANDBOX_PREREQUISITES.md)
finds `EINVAL` at nonroot user-unshare, privileged PID/network clone and nonroot
seccomp installation on both current boots. Existing namespace sysctls are not
capability proof. Y07's controller framing failure remains failed/restored; its
native observation is recovered separately, not rerun or promoted as a passing
controller. Orange completes the negative probe and restores exact host state.
No system/kernel/module change, browser launch or acceptance flag update occurs.
This blocks production-sandbox promotion on the examined contexts, not permitted
development or Mali redistribution under its separate conditions. The full goal
remains active; do not substitute a loader restriction/root/no-sandbox for safety.

The [current53 data/settings follow-up](CHROMIUM_CURRENT53_DATA_SETTINGS_STATUS.md)
adds two fresh Y07 cases rather than transferring menu-entry checks into data
acceptance. Nine native Profile transitions, Chinese name input with owned Done,
Guest and persistent storage isolation, current-only site clear, first-/third-
party Cookie policy and native-to-rotate90 stopped Home reentry pass. A separate
GPU-then-explicit-CPU case verifies real request/page language, zoom/font/site
layout, JS/autoplay/popups/fullscreen and legacy preference reentry. Every
package payload/source/fixture rehashes; live and retained-observation scopes
stay distinct. WPE/user data and Orange are untouched, and owned resources are
released. This is not natural Y07 terminal/range/composition, all settings/
Profile operations, current WPE migration, optical/performance, Orange GPU or
public/security acceptance; the full goal stays active.

Its separate [Profile management follow-up](CHROMIUM_CURRENT53_DATA_SETTINGS_STATUS.md#profile-management-follow-up)
physically creates seven additional persistent users, verifies duplicate/20/21/
empty-name handling, disabled New at capacity, and two orderly Home/reentry
audits on current53 Y07 GPU. Three failed input/controller cases and exact
source versions remain retained. English words are explicitly committed, and
long input uses per-character native-length checks; no mailbox text is written.
This closes that bounded management case, not natural/preedit/range IME,
Orange or ordinary/rotated/performance acceptance. Production source is unchanged.

The separate [Orange startup/search follow-up](CHROMIUM_CURRENT53_DATA_SETTINGS_STATUS.md#orange-startup-and-search-follow-up)
now verifies invalid-template rejection, actual custom-engine activation, five
pre-network encoded search routes, Home/new-tab editing and restore-disabled
Home reentry on current53 CPU. Ten real global opens are checked but text comes
from an explicit terminal peer, not natural IME typing. Source/payload bindings
and final host/resource checks pass; first-session terminal lines are live-only,
not independently replayed from the final second-session log. The preserved
foreign PenChat reclaims Orange plane75; cleanup checks its identity/allocator,
not a permanently empty plane or fixed FB. No production/driver/kernel change,
GPU, rotated/ordinary, performance, media or public acceptance is implied.

The [current53 Orange global-IME follow-up](CHROMIUM_CURRENT50_ORANGE_UI_IME_STATUS.md#current53-global-ime-follow-up-2026-10-24)
separately passes eight natural confirm/cancel terminals through real native,
90,180,270 degree menu restarts on CPU. Exact viewport/retained markers,
trusted native writes and foreground recovery pass; the initial asleep-display
failure is retained, followed by one verified power-key wake and an independent
awake run. Owned cleanup and original host/peer identities pass. This is not
Orange GPU, ordinary/full UI, textarea/composition, performance, media or public
acceptance; no driver/kernel/render policy or browser source is changed.

The [current53 Orange camera/PDM follow-up](CHROMIUM_CURRENT52_MEDIA_STATUS.md#current53-orange-camerapdm-and-software-encoding-2026-10-24)
repairs a diagnostic format whitelist after independent G_FMT measures2592x1944,
then verifies real VP8/H264 recording, paused native finalization, local RTC/
Opus/DataChannel and seven capture lifecycle steps including owned utility loss.
This boot exposes no RKVENC: actual H264 sending uses OpenH264 software while
MPP decodes; neither is Orange GPU/native-encode proof. Fresh cleanup preserves
host/kernel/camera/audio state. Rotated, independent/long, quality/performance
and public gates remain separate; no production engine/driver change occurs.

The [damage-ownership repair](CHROMIUM_DAMAGE_OWNERSHIP_STATUS.md) moves damage
consumption from post-fence/KMS completion to preparation of its exact snapshot.
Original production bodies fail the new contract tests; final actual-source
sanitizers/full regression pass. Only the native backend payload changes, not
engine/driver/render policy. Y07 GPU four-direction pixels and three warm heavy
rounds/layout pass relative5% regression; page rates are about1.0%/0.34% lower,
not a speedup, and KMS P95 remains67.5ms. Orange CPU full four-direction UI passes
after a retained fixture-routing failure. Incremental GL is withdrawn/uninstalled,
owned cleanup passes, and physical/ordinary/media/sustained/public gates stay open.

The [Mali window buffer-age component check](CHROMIUM_EGL_AGE_STATUS.md) now
checks256 actual exported front buffers in small offscreen control/age runs on
Y07;124 partial repairs have no pixel mismatch, and final owned cleanup passes.
A diagnostic query-order failure is retained. Orange has no GPU node and is
read-only skipped for this component, not browser/CPU rejection. Production
shell/backend full repaint is unchanged; full-panel/browser/physical/performance
and public acceptance are not promoted by this prerequisite.

The [native region batch](CHROMIUM_NATIVE_REGION_STATUS.md) changes only shell
and GPU backend, preserving full CPU/large/fragmented/unknown-history paths.
The initial uncapped candidate fails landscape page P95 and is not promoted;
its source, sealed package and failed evidence remain. The bounded candidate
passes a separate reverse-order three-warm-round/layout comparison within5%,
with essentially unchanged29fps/page updates and67.5ms KMS P95, not a material
heavy-page speedup. Fresh bounded Y07 GPU and Orange CPU four-direction UI,
eight Tabs, menus/themes/languages,60 retained-header and48 reversal replays,
actual-source sanitizers/full tests and owned cleanup pass. This is not physical
tearing/input latency, broad memory/game/media/IME or public/security acceptance.

The [bounded-region media follow-up](CHROMIUM_REGION_MEDIA_STATUS.md) now tests
the unchanged engine/native output with four-direction H264 file/RTC and HEVC
Main8 adaptive MSE on Y07 GPU and Orange CPU/VPU. Actual DMA-BUF versus cached
SHM/NV12, scoped libraries/nodes/frame progress, timestamps/order and32 retained
scanouts/88 headers pass;192 complete H264 FD censuses replay. Diagnostic
loopback streaming/owned forwarding and CPU dispatch are repaired. Preflight,
FD-sampling and dispatcher failures remain failed/restored, not retested away.
Three attempts/250ms/all-entry observer rules stay strict with added provenance.
This is same-browser synthetic RTC, not real capture, independent/long/faulted
transport, HEVC encoding, physical quality/performance or public/security
acceptance. All owned resources are released, and the full goal remains active.

The [explicit driver-search follow-up](CHROMIUM_DRIVER_SEARCH_STATUS.md)
repairs inherited GBM/GLVND overrides and compiled-in firmware search fallthrough
in the native supervisor/scoped wrapper. Actual four-direction Y07 GPU H264/
synthetic RTC and Orange GPU-off UI pass, with56 bounded process observations,
real file mappings, Browser/Weston loader values and child ancestry. Erased
child `/proc/environ` is explicitly not current-getenv evidence. Diagnostic
interpreter/parser/CPU-reader failures remain failed/restored. Only the
supervisor ELF and wrapper payload change; engine, native renderer and Mali/MPP
bytes stay identical. Both hosts retain MiniApp/boot/taint/crash identities and
release owned resources. This is not Orange GPU, a new CPU-clean/media or HEVC
acceptance, optical/performance, full capture/IME or public/security promotion.

The [coarse CPU-budget follow-up](CHROMIUM_PAINT_RECORDING_STATUS.md#coarse-cpu-budget-follow-up-2026-10-24)
replays older qualified heavy-scroll traces without changing the default reader.
It preserves invalid/unknown counters and finds substantial same-frame CPU
outside the native Paint reporter. This narrows the next investigation, not a
current53 speedup, repaired jank or permission to change clocks/buffer release.

The [fresh current53 direct-child CPU follow-up](CHROMIUM_PAINT_RECORDING_STATUS.md#current53-direct-child-cpu-follow-up-2026-10-24)
now captures one new Y07 GPU physical-scroll window and preserves the default
reader. Actual direct-child partitions place material CPU in PaintTree and
artifact generation; their different nested cohorts are not added. The page
still reports17.073 updates/s, below target, and133/151 complete-draw top-level
partitions remain unknown. Four-direction functionals/source/payload/SQL/host
checks and Y07 owned cleanup pass, not a rendering fix, ordinary performance,
physical scanout or public acceptance. Orange is read-only; its independently
changed foreign PenChat identity is recorded, not claimed preserved or stopped.

The [current53 marker-only GPU-alpha follow-up](CHROMIUM_GPU_ALPHA_STATUS.md#current53-repeated-marker-only-follow-up-2026-10-24)
adds an admission-aware native-contact reader, eight tests and three traced
runs per variant. Native-DOWN-to-first-scroll-KMS P95 medians improve257.768 ->
185.570ms, retaining protocol shifts and unequal realized scroll ranges rather
than claiming ordinary/optical performance acceptance. Page FPS still misses
the broader target. A separate no-debug/no-capture package passes ten native
CLI/Home sessions each: Y07 actual GPU, Orange actual auto/no-node CPU fallback,
with seeded eight-tab/data retention,20 renderer/JSAPI wire replays and final
owned-resource cleanup. No default, driver, kernel or refresh change occurs.
Ordinary heavy-page/foreground/IME/media and sustained memory/CPU requirements
remain separate; Orange GPU and public/security acceptance remain open.

Its [separate current53 ordinary foreground/IME follow-up](CHROMIUM_GPU_ALPHA_STATUS.md#current53-ordinary-foreground-and-ime-regression-2026-10-24)
now checks four-direction parent/OOPIF real-source consent, physical control-
center revoke/reconsent and Home (36 requests), two launcher/address/power
rounds and native textarea5000/5001/5000 live edits. Seven source-bound renderer/
JSAPI wires, raw requester PID/outcome records and final dual-device preservation
replay pass. This is the same opt-in runtime, not an engine/default change,
untraced heavy-page performance, natural firmware terminal/range/composition,
all webpage-input isolation, Orange GPU or public/security promotion.

The [subsequent untraced physical/resource comparison](CHROMIUM_GPU_ALPHA_STATUS.md#current53-untraced-physical-resource-comparison-2026-10-24)
adds an explicit no-pipeline/native-trace mode while retaining the old trace
path. Three runs per variant,65 active per-process samples and exact replay
find steadier KMS intervals but essentially unchanged page updates,2.23% higher
sampled active group PSS+SwapPss and only1.81% lower group CPU. Each resource
scan itself costs450..488ms: this is not ordinary/continuous-peak/optical or
original-input-latency acceptance. Reduce observer overhead and target actual
renderer cost next, rather than promoting this small resource difference.

The [bounded native proc observer](CHROMIUM_GPU_ALPHA_STATUS.md#bounded-native-resource-observer-2026-10-24)
now provides an opt-in lower-cost measurement path. A real pre-window rejection
uncovers Chromium's flattened Linux process title; actual-source red/green,
host-process and sanitizer tests repair it without weakening role checks. Two
corrected Y07 cases match legacy identities/counter order/memory gates and cut
prepared-page sampling RPC to about45% of the intervening legacy call. Active
sampling still costs182..194ms.38 reconstructed snapshots, exact replay and
dual-device preservation pass. This is sampler-component acceptance, not another
repeated engine-performance A/B, ordinary/optical, Orange observer or public
release acceptance; legacy sampling remains default.

## Actual Ordinary Renderer Evidence, 2026-10-23

[The source-bound API and dual-SKU cases](CHROMIUM_RENDERER_EVIDENCE_STATUS.md)
add browser GPU-manager/presentation evidence rather than inferring GPU from
startup/maps. Native producer/parent/session/generation validation, private
atomic wire and non-reactive MiniApp observation pass real component fault/
sanitizer tests. Twenty awake ordinary sessions retain seeded data and exit
normally through Home: Y07 GPU, Orange genuine CPU-unavailable. Independent
replay binds20 packets/JSAPI events and verifies live owned cleanup. Earlier
Home/collector/audit failures are retained, with explicit asleep-display limits.
Driver/backend/render policy are unchanged. Hardware GPU-loss recovery, controlled
restart evidence, wider UI/media/performance, SDK reinstall retention and public
release are not promoted; the full adaptation goal remains active.

## Current50 Orange Native UI And IME, 2026-10-23

[Two fresh explicit-CPU cases](CHROMIUM_CURRENT50_ORANGE_UI_IME_STATUS.md)
use real menu-driven four-direction restarts with exact retained geometry,
trusted touch and viewport checks. Portrait eight-tab operations, menu paging/
exclusion, internal headers, theme/language and eight natural global IME
confirm/cancel terminals pass. Actual feature/maps evidence says software
composition; absent Mali/disabled DT is not GPU success or permission to retry
an unsafe KO. Independent source/artifact/pixel/terminal replay and live owned
cleanup pass; original host identities remain. No engine/default/kernel change,
performance, textarea/range/composition, Orange GPU/media or public promotion.

## Current50 Ordinary Dual-SKU Lifecycle, 2026-10-23

[The same no-debug/no-capture/no-deadline package](CHROMIUM_CURRENT50_ORDINARY_DUAL_SKU_STATUS.md)
passes ten native sessions, exact eight-tab/navigation-stack retention and
orderly Home/storage shutdown each on Y07 GPU-profile and Orange auto/no-node
CPU fallback. Independent prefix/process/DRM/resource audit keeps both original
MiniApp identities and releases owned state; no old task restarts during final
passive waits. Orange's new boot has disabled DT/no Mali node, so no old KO or
ownership receipt is reused. Ordinary mapped-driver/profile checks are not an
actual browser feature query/animation proof. Existing337 Y07 bridge objects
and elevated Orange framework CPU remain separately scoped, not hidden by a
reset. No renderer/default, kernel or public/security promotion; current UI/IME/
media, Orange GPU, sustained and broader resource/performance gates stay open.

## Current50 Four-Direction Profile/Privacy, 2026-10-23

[The fresh default-direct GPU matrix](CHROMIUM_CURRENT50_PROFILE_ROTATION_STATUS.md)
executes native,90,180,270 degree Profile/privacy rounds on measured Y07, then
orderly Home and different-direction reentry on the same case's data. Real
Chinese naming, isolated site storage, three first/third-party Cookie policies,
confirmed active-site clear, Guest/deletion and retained DEFAULT markers pass.
Independent replay checks36 switch observations, eight Home receipts, source/
artifact equality and live cleanup. New actor geometry keeps the public system
keyboard at framework180 degrees. Stopped owned mode setup is explicit, not
menu-driven/live rotation; natural IME/range/composition, eight-Profile/rename,
eight-tab stacks/import, CPU/Orange, sustained/performance and public/security
gates remain distinct. No engine, driver, default or system-kernel change occurs.

## Current Swap And Render-Pass Attribution, 2026-10-23

[The tested offline analysis](CHROMIUM_VIZ_SWAP_ATTRIBUTION_STATUS.md) reproduces
all older pipeline fields, adds display/process/thread-bound send/finish/ACK
measurements and preserves partial/signed/overlap limits. Fresh source-copy and
direct Y07 traces validate349/311 native frames with pending cap1; first-scroll
P95 remains135/255ms, not performance acceptance. A third GPU/shader trace finds
one78.348ms `FinishPaintRenderPass`, including55.880ms driver link/status. The
old raster-only report remains preserved; actual-SQL regression and v2 command
ancestry now retain the missed root and its5/400 overlapping input intervals.
Three four-direction/12-contact GPU functionals and independent Home/resource
cleanup pass. No runtime/default/kernel change or Orange/public/full-goal
promotion occurs; cold shader and steady pipeline waits remain separate work.

## Source-Built Input Copy, 2026-10-23

[The explicit source variant](CHROMIUM_SOURCE_COPY_WORKER_STATUS.md) replaces
the diagnostic worker's unbound RGA binary with the qualified Linux source
library and delivers its source kit/original notices. Actual source/payload
checks,54 native exact-copy cases, four-direction Y07 input/WebGL/geometry,
paired physical traces and ordinary nine-request control-center/Home pass.
Main-loop gate P95 falls19.01 to3.92ms in one instrumented pair, but first
generated scroll-to-KMS P95 remains150.69ms and DOM tails are mixed: no default
or performance promotion. All696 common payloads stay unchanged; nine explicit
worker/source/notice files are added. Broader timing, CPU, Orange and public/
security requirements remain open. No kernel/module operation occurs.

## Current50 GPU Main8 Browser Paths, 2026-10-23

[The new native-portrait evidence](CHROMIUM_CURRENT50_GPU_BROWSER_MEDIA_STATUS.md)
reuses the unchanged current50 engine/admission-only runtime. Cold MP4 and MSE
each report60 frames/6s, WebCodecs validates12 exact identities and color patches,
and independent H265/Opus/SCTP delivers125 decoded/122 processed video frames,
positive audio and8 roundtrips. All observed presentation counters are ordered;
the same sampled GPU actor and native WebCodecs prefixes remain bound throughout.
Nineteen pre-install source snapshots, fixed retained-image color/center checks,
full host tests and live Home/GPU-suspension cleanup pass. Three local quality
drops are preserved, not called zero-drop success. Scope is320x240/10fps,
native Y07 only; wider resolution/direction/resource/performance, Orange, IME and
public/security requirements remain open. No engine/default/driver change occurs.

## Input Admission Deadline, 2026-10-23

[The actual-seat regression](CHROMIUM_INPUT_HEALTH_SCHEDULING_STATUS.md) retains
the original50ms stabilization deadline when physical input arrives during
recovery. The independent admitted-input timer-coalescing experiment is rejected:
three paired Y07 traces remove16-17 periodic scans but worsen DOM input-tail
medians; about2% more KMS completions is not a scrolling-fix promotion. Normal
health cadence and every-event fresh authority stay intact. Final admission-only
full host/sanitizer tests, four-direction Y07 GPU/touch/WebGL/retained geometry,
and a separate ordinary nine-request cross-origin/control-center/Home case pass.
The final live audit verifies owned-resource cleanup and GPU suspension; earlier
prototype results remain separately identified. This is not measured physical
latency improvement. Broader adaptation, performance, Orange and public-release
gates remain open.

## Current50 Mali HEVC Adaptive Lifecycle, 2026-10-23

[The scoped GPU results](CHROMIUM_CURRENT50_GPU_HEVC_STATUS.md) separate native
ten-cycle resources (19 decoded headers/2567 ordered observations) from a later
four-direction native-menu matrix. The latter explicitly checks both360p/720p,
40 decoded headers and eight matching retained DRM barcodes; MPP FD returns to0
without a GPU restart before each rotation. Pre-install source snapshots, strict
allowlists, independent replay, full host tests and live cleanup pass. No engine/
default/driver change or performance promotion occurs. Original P/R receipts
retain their narrower scopes. Optical stability, Orange, current wider codec/
interoperability, IME and public/security requirements remain open.

## Direct Input Visibility Identity Repair, 2026-10-23

[The direct-reader repair](CHROMIUM_DIRECT_VISIBILITY_IDENTITY_STATUS.md)
first reproduces admission of an old buffer after numeric FB reuse, then checks
actual object/stride/layout identity on every CLEAR result. Revalidation no
longer maps unused pixels. Real-reader fault/sanitizer and full host tests pass.
A fresh current50 ordinary GPU package passes all four Y07 cross-origin capture,
control-center revoke/reconsent and orderly Home cases:36 requests, unchanged
source format/volume, and verified owned-resource cleanup. This is not injected
hardware FB reuse, matched performance or full IME/Orange/public acceptance.

## Actual Source-Built RGA Output Boundary, 2026-10-23

[The explicit browser-output trial](CHROMIUM_RGA_OUTPUT_STATUS.md) retains both
Weston references, waits for actual fences and rotates into idle dumb targets.
At least3345 real RGA browser frames and four Y07 directions pass. Three matched
dense rounds per layout remain near28-29 KMSfps/67.5ms P95, effectively the same
as GL. Do not promote it as a latency fix: ordinary GL remains default. Source,
original notices, ABI, host faults and independent cleanup are checked; wider
performance, Orange and public gates remain open. Older prerequisite-only
RGA notes below retain their historical scope.

## Source-Built Linux RGA Dependency, 2026-10-23

[The source-bound RGA candidate](CHROMIUM_RGA_SOURCE_STATUS.md) locks52 Linux
userspace source files and original notices, builds with actual O2/AArch64
settings, and reproduces an identical ELF from its delivered source kit. A
Y07 offscreen GPU/RGA trial passes two bounded native segments:20 renderable
configurations,60 GPU patterns and480 RGBA/BGRA/four-direction copies. The
initial whole-matrix alarm/audit failure is preserved; failure-safe cleanup and
complete before/after evidence are added without loosening DRM acceptance.
Full host/ABI and independent resource checks pass. No browser runtime, WPE,
kernel/module or default is replaced. This resolves a dependency prerequisite,
not source-buffer retention, RGA browser output, performance or public approval.

## Current LINEAR And Explicit-Sync Boundary, 2026-10-23

[The allowed-LINEAR retry](CHROMIUM_LINEAR_RETRY_STATUS.md) makes the measured
Y07 window allocations genuinely report LINEAR, without modifier relabeling.
[Its explicit-sync follow-up](CHROMIUM_SOURCE_SYNC_STATUS.md) observes two
pending kernel acquire fences and one absent acquire in three LINEAR commits,
with330 existing GL-consumer fenced releases. Backend SDK dependencies are
bound to actual compiler inputs. The single instrumented32.357fps/67.563ms-P95
window is not matched performance acceptance. RGA cannot equate arrival with
completion, nor use a borrowed FD alone to prevent producer reuse. Earlier
MOD_INVALID/default-no-acquire entries below retain their historical scope.

## DMA-BUF Layout And Temporal Samples, 2026-10-23

[Pinned-header layout inspection](CHROMIUM_SOURCE_LAYOUT_STATUS.md) now captures
source/scene state in three time buckets; two actual source samples join to
presented frames inside the fixed gesture train. Y07 reports single-plane AB24,
stride2304, full opaque region and unspecified `MOD_INVALID`, not proven LINEAR.
The atomic overlay exposes an input fence but only0-degree/Y-reflect rotation.
Do not relabel buffers or bypass rotation/completion ownership. Native callback/
generator tests, full host/ABI/package checks and four-direction/12-contact
functionals pass. Strict analysis preserves320 handoffs and one unknown CPU
sample. Page pacing stays16.678fps/101.5ms P95, unaccepted. Independent cleanup
passes; next verify allocation-owner contracts, not a speculative scanout path.

## Bounded Source/Scene Inspection, 2026-10-23

[The source/scene callback diagnostic](CHROMIUM_SOURCE_SCENE_STATUS.md) inspects
at most three commits/repaints per explicit trace, without buffer/FD ownership
changes. Real callback sanitizers, full host tests,84-ELF runtime/package checks
and Y07 four-direction basics/12 complete contacts pass. The native initial
scene is one full-sized non-SHM node with no acquire fence attached, but format,
modifier and full opaque region are unknown. Samples precede the first swipe;
duplicate log copies do not extend coverage. Strict analysis validates318 active
producer fence chains. Page pacing remains17.076fps/101.4ms P95, not accepted.
No direct scanout, performance, Orange or whole-goal promotion; cleanup passes.

## Current49 Standard GPU Capture And Media, 2026-10-23

[New default-direct runtime checks](CHROMIUM_CURRENT49_STANDARD_STATUS.md)
verify the current49-patch engine without gpu-v1, CPU-tile or presentation-clock
experiments. The ordinary no-CDP/no-browser-capture package passes all four
directions with real cross-origin camera/microphone consent, source removal,
native Stop, control-center revocation/reconsent and orderly Home. A separate
diagnostic package passes eight local H.264/receive-only H.264/Opus/DataChannel
workloads with actual MPP DMA-BUF/scoped Mali/retained pixels. Its final cleanup
is signal-assisted, not extra Home acceptance; local playback has11-17 new
sampled drops. Missing-video and wrong-loopback setup failures remain preserved.
Frozen host/ABI/package checks and independent live cleanup pass; about2.2GB of
verified duplicate staging is removed. No rendering behavior, performance fix,
Orange, full IME, independent media-send or public/security promotion is claimed.

## CPU Tile/Mali Composition Screen, 2026-10-23

[The bounded tile-raster experiment](CHROMIUM_TILE_RASTER_STATUS.md) retains
actual Mali composition/WebGL and reported Canvas availability; all696 common
payloads are identical and the marker is the only added file. Frozen host/
native sanitizer/public refusal checks and both Y07 four-direction/12-contact
functionals pass. The CPU-tile screen drops page updates18.375->16.673fps and
worsens inertial P95 119.581->136.226ms, so it is not adopted. Both exact pipeline
readers pass; persistent presentation waits remain. This is not repeated,
equal-work, active-memory or game/media acceptance. Ordinary GPU tiles and
normal startup fallback stay unchanged; no default/public/full-goal promotion.

## Current49 Y07 UI And Native IME, 2026-10-23

[Fresh current-engine GPU functionals](CHROMIUM_CURRENT49_GPU_STATUS.md) pass
four-direction native Tabs/menu/theme/language checks and12 real Chinese/OOPIF/
empty-delete/owned-terminal sessions, with scoped Mali and geometry checks.
UI cleanup is signal-assisted; the separate IME run certifies orderly Home.
Natural Confirm, range/composition and other editor types remain unaccepted.
Replaying the existing trace now validates all349 full-pipeline/fence frames;
286 have explicit swap throttling. A73.675ms ACK outlier overlaps a93.223ms GPU
task, whose internal command is unobserved. This does not remove steady latency
or justify unsafe release/deeper queues. Frozen sources, sealed payloads and
independent resource cleanup pass; matching prior host tests are reused, not
reported as a new engine build. Performance, ordinary/media, Orange and public
gates remain open. No default change or full-goal completion is claimed.

## Input Queue Deferral Attribution, 2026-10-23

[Actual queue-reason tracing](CHROMIUM_INPUT_QUEUE_STATUS.md) preserves upstream
dispatch behavior and adds no ordinary polling or clock reads when tracing is
off. Actual-method ASan/UBSan, full host tests,49-patch engine/ABI/closure/package
checks pass. Y07 four-direction basics and12/12/0 native contacts pass. Exact
IDs/owner threads bind observations to419 displayed inputs;21 remain unassigned.
The71.644ms compositor-queueing outlier has0.111ms processing but no observed late
MISSED, main-hit-test, frame-alignment or sample-time rejection. Next trace
BeginFrame supply and frame/ACK backpressure, not blindly disable safeguards.
Page pacing remains18.176fps/101.3ms P95 and is not accepted. GPU reader remains
explicit; no performance/default promotion. Cleanup is independently verified;
Orange, broader performance/functionality and public/security gates stay open.

## Same-Backend Input Phase Control, 2026-10-23

[The marker-only direct control and exact phase reader](CHROMIUM_GPU_ALPHA_STATUS.md#same-backend-control-and-input-phases-2026-10-23)
preserve694 identical common payload entries; only the GPU visibility module and
marker differ. Both use Mali composition and pass Y07 four-direction basics.
The control records12 starts/12 ends/0 cancels,17.277 pagefps and101.3ms P95;
first-scroll-to-KMS P95 is246.345ms. The earlier GPU trial records17.874fps and
151.032ms respectively, but unequal work and one chronological pair prohibit
performance promotion. The new reader validates actual phase ancestry, preserves
signed timing and does not assume missing shader timing is zero; legacy results
remain numerically identical. Full control pipeline analysis still rejects an
inconsistent worker CPU/wall slice, without relaxing its guard. Host tests and
independent cleanup pass. Direct remains default; producer deferral attribution,
equal-work performance, Orange, wider IME/media and public gates stay open.

## GPU Visibility Input Integration, 2026-10-23

[The explicit gpu-v1 integration](CHROMIUM_GPU_ALPHA_STATUS.md#actual-input-integration-2026-10-23)
uses a GPU-only module, isolated EGL binding and native-fence readiness through
the real pending-input reader. Frozen host/sanitizer/ABI/package checks pass;
Y07 verifies the actual module, hole/control-center recovery and four directions.
The heavy native window retains12 starts/12 ends/0 cancels and exact endpoint
durations. Gate-call P95 is4.539ms and KMS interval P95 is33.892ms, but page
updates remain17.874fps/101.3ms P95 and first-scroll-to-KMS P95 is151.032ms.
This is one instrumented window with unequal scroll work versus old controls,
not performance acceptance. Default stays direct. Repeated equivalent-work,
active memory/CPU, ordinary/media/IME, sustained, Orange and public gates remain
open; no refresh/driver/engine policy changes or stale authority are accepted.

## GPU Alpha Reduction Component, 2026-10-22

[The offscreen GPU component](CHROMIUM_GPU_ALPHA_STATUS.md) passes actual-owner
ASan/UBSan and292 own-buffer Mali checks on Y07. A568x1210 transparent source has
GPU submit/total medians0.488/6.012ms versus8.046ms CPU scanning in three fixed-
order observations. This is not an integrated reader, input-authority grant or
browser performance result. Production remains direct; no refresh/driver/media
or engine change. Final source also refuses failed EGL-image disposal; its
original false READY is reproduced before the repaired full build/device run.
Native-fence/context integration, live-source revalidation,
bounded expiry, real workload/pacing, Orange and broader acceptance stay open.

## Eager GPU Completion Rejected, 2026-10-24

[The six-window completion experiment](CHROMIUM_ASYNC_INPUT_STATUS.md#rejected-eager-gpu-completion-2026-10-24)
reduces post-atomic finish P95 16.918 ->0.096ms and first-scroll P95
234.935 ->202.062ms, but page P95 worsens102.3 ->118.0ms and inertial P95
153.409 ->169.272ms. It is rejected, not promoted from one faster internal
phase. Production backend is restored exactly; actual deferred CPU/GPU
completion and failed-commit ownership tests are retained. Six Y07 scoped-GPU
trials and Orange CPU full UI/four-direction cleanup pass, not performance
acceptance. Next test current53 GPU-alpha versus direct marker-only, without
this eager branch; do not repeat the rejected timer experiment unchanged.

## Current53 Repeated Pacing Check, 2026-10-24

[Six predeclared Y07 GPU windows](CHROMIUM_ASYNC_INPUT_STATUS.md#repeated-current53-performance-check-2026-10-24)
retain the same engine/fixture and change only the admission backend. All72
contacts, four-direction basic functionals and cleanup pass;144 native/DOM
endpoints preserve clock identity. The candidate is **not** performance
accepted: median page FPS is16.477 ->16.379, page P95 102.1 ->117.0ms, KMS FPS
33.895 ->31.647 and first-scroll P95 215.767 ->234.185ms. Tracing/order/work
variation prevent a unique causal or ordinary-browsing claim; no failed metric
is discarded. Next distinguish actual post-commit work/completion dispatch and
test its Weston state boundary, while retaining the measured Renderer cost.
Do not relabel the preceding correctness fix as a pacing improvement.

## Delayed Successor Contacts, 2026-10-24

[The admission timeline repair](CHROMIUM_ASYNC_INPUT_STATUS.md#delayed-successor-contact-timeline-2026-10-24)
reproduces repeated delay in production queue/Wayland tests, then preserves the
existing paced timeline for already-delayed successor contacts. Cancellation,
fresh authority, event order and source/delivery separation remain. Current53
engine/driver/media inputs stay identical; only the backend ELF changes. Full
host checks and Orange CPU/Y07 scoped-Mali four-direction UI/input regressions
pass, followed by verified cleanup. This is not a heavy-page latency/FPS or
physical tearing acceptance, nor proof of Orange GPU availability.

## Owned Chromium Touch Clock, 2026-10-22

[The consumer follow-up](CHROMIUM_COPY_COMPLETION_STATUS.md#owned-chromium-touch-clock)
rebuilds the actual48-patch engine and preserves the owned compositor's monotonic
protocol timestamps instead of substituting receipt time. Original production
listener/cancel failures are reproduced; the patched methods pass ASan/UBSan
boundary tests. One bounded native window on each Y07 GPU/CPU path preserves all
12 contact durations and all24 endpoint epoch offsets exactly. Four-direction
basic functionals and GPU hole/control-center checks pass, followed by verified
cleanup. This supersedes the next-step statement below, not its historical
producer-only evidence. Heavy pages still run near18fps with101ms interval P95;
performance is not accepted. Every-MOVE/rotated timing, physical drag-and-drop,
Orange, wider IME/media/UI and public/security gates remain open. No refresh,
driver, memory policy or media change is promoted.

## Contact Stream Timing, 2026-10-22

[The producer continuity repair](CHROMIUM_COPY_COMPLETION_STATUS.md#contact-stream-clock-continuity)
retains one admission timeline through empty batches until the last contact ends.
Production queue/Wayland failures are reproduced before fixing both sides of that
local boundary. Frozen host checks and Y07 GPU control-center/four-direction
trials pass; all24 measured contact endpoint pairs preserve source duration.
This does not close velocity/latency: the current Chromium Wayland converter
still substitutes receipt time. Next fix and test that owned touch-clock path,
including32-bit wrap, with a real engine rebuild; do not globally assume every
Wayland input clock. Heavy page pacing, Orange and broader acceptance remain
open; no RGA default is promoted and no old latency result is relabeled.

## Completion-Aware Copy Integration, 2026-10-22

[The revised explicit RGA integration](CHROMIUM_COPY_COMPLETION_STATUS.md)
fails closed instead of silently falling back, drains validated late completion
without fresh input authority, and binds actual consumer/build sources. Frozen
host checks and Y07 hole/control-center/four-direction functional trials pass.
One exact-common-payload physical pair records12 starts/12 ends/0 cancels each,
but actual scroll work differs and copy MOVE P95 worsens despite a lower scan
mean. Pacing, physical tearing, repeated performance and Orange remain open;
default stays direct. Structured trace records are retained, but the collector
did not preserve post-window raw text, so independent raw-log replay is not
claimed. Orange is authorized but absent from the measured ADB inventory.
The [queued-report follow-up](CHROMIUM_COPY_COMPLETION_STATUS.md#queued-input-dispatch-follow-up)
fixes a reproduced completed-check/evdev ordering defect with six real-loop
fault cases, without retaining authority across callbacks. New retained raw
logs now replay exactly; old missing logs are not retroactively accepted.
Both Y07 four-direction trials preserve12/12/0 contacts, but realized scroll
work differs and page pacing still fails. Display-ID joins find first-scroll
generated-to-KMS P95 near130/202ms. This is not optical latency or a general
performance promotion; keep default direct and the full goal active.

## CPU Alpha Reader Integration, 2026-10-22

[The explicit alpha integration](CHROMIUM_CPU_ALPHA_INTEGRATION_STATUS.md)
passes host fault/sanitizer tests and bounded Y07 hole/input/control-center
checks, but fails the heavy fixed physical-scroll train:12 injections produce
only one page touchstart before visibility changes to IO error. Do not promote
its faster blocked-input animation metrics, relax authority/deadlines or repeat
unchanged tests seeking a pass. Default stays direct; source-backed failure
attribution/recovery and Orange second-SKU testing remain open. This supersedes
the foundation's earlier not-yet-integrated status, not its historical evidence.
The follow-up diagnostic now observes sequence42 rejected2.949ms past its30ms
deadline with a readable socket and no pidfd exit notification. It fails before
the timed gesture train; no packet validity, on-time arrival or speedup follows.
Keep default direct. Safe disposal/recovery of a validated expired reply is a
separate unimplemented gate, not permission to accept stale visibility.
The later [validated-expired disposal](CHROMIUM_EXPIRED_VISIBILITY_STATUS.md)
implements that resource-only outcome with real client/worker sanitizer tests.
It recovers without respawning, but the Y07 physical oracle still fails with
9/12 starts. Default remains direct. Do not treat improved blocked-input FPS or
same-PID recovery as complete touch, performance or other-SKU acceptance.
The subsequent bounded fresh-recheck batch passes18 actual seat cases and Y07
control-center checks but still fails physical scrolling after a missing reply
at the freshness deadline. Preserve this distinct failure: resource-only draining
is not implemented by completed-only recheck and cannot authorize stale input.
The [resource-drain follow-up](CHROMIUM_ALPHA_RESOURCE_DRAIN_STATUS.md) implements
that bounded, non-authorizing state. Three same-AMR Y07 sessions account for all
36 starts, but still have4/4/2 native cancellations, unequal realized scrolling
and failed pacing/latency goals. Keep it unpromoted; a counter pass is not smooth
input, a speedup or second-SKU acceptance. No freshness/cap weakening is accepted.
The [v2 phase timing follow-up](CHROMIUM_ALPHA_PHASE_TIMING_STATUS.md) now
separates111 real worker replies: full scan P95 remains20.30ms, reply-handling
P95 is15.11ms, and91.10% of reply-wait duration overlaps synchronous presentation.
The physical oracle fails10/12 starts. This is attribution, not a repair or
permission to restore previously rejected NONBLOCK scheduling unchanged.

## CPU Alpha Reader Component, 2026-10-22

[The CPU-only alpha-reader foundation](CHROMIUM_CPU_ALPHA_READER_STATUS.md)
adds real-process sanitizer/fault tests,8192 production-scan equivalence cases
and36 own-DMA-BUF Y07 checks. It avoids RGA/Mali dependencies in that helper,
without skipping pixels or changing the browser default. It is not integrated
into Weston yet; own-buffer timings cannot close live-source, input latency,
GPU pacing, physical scanout, other-SKU or full-release gates.

## Async Native Panel Ownership, 2026-10-22

[The native callback repair and actual delayed-write subtrial](CHROMIUM_ASYNC_PANEL_LIFETIME_STATUS.md)
guard panel/restart ownership and preserve committed preferences without
reloading during restart. Y07's source-bound GPU trial delays bookmark and
preference writes while opening a new real textarea editor; its request survives
commit and is cancelled only by owned Dismiss. Raw native/bridge logs and
independent hash/cleanup checks are retained. Earlier harness failures remain
separate. This does not promote pending-restart/clear-data hardware races,
natural IME range/composition, Orange, GPU performance or full-release gates.

## First-Party HTTP Cookie Verification, 2026-10-22

[The new explicit Y07 Profile subtrial](CHROMIUM_FIRST_PARTY_COOKIE_STATUS.md)
adds24 real first-party HTTP/server-Set-Cookie observations, HttpOnly exclusion,
policy rejection/restoration, Profile/Guest isolation and encrypted persistence
across two orderly Home exits on the481490 engine. It also fixes a same-marker
async test false-positive using a completed-write counter. Frozen full host
regression and independent source/archive/cleanup checks pass. This does not
promote ordinary/four-direction/Orange Cookie parity, GPU performance,
natural IME range/composition, wider media or public release; the goal is active.

## Physical Input Visibility Pair, 2026-10-22

[The fixed-gesture direct/worker diagnostic](CHROMIUM_PHYSICAL_VISIBILITY_COMPARISON.md)
uses the same current engine/backend with only the sealed worker capability
added. Y07 completes both twelve-gesture traces, four-direction checks and
independent cleanup. Main-loop visibility segments shrink, but whole async
jobs include waiting; first generated-scroll -> KMS P95 is210.429/114.873ms
and page updates remain20.373/22.165fps. Realized scroll distance differs and
this is one instrumented fixed-order pair. No default or performance promotion
is granted; the earlier landscape regression and full-goal gates remain open.

## Fragment Paint Attribution, 2026-10-22

[The source-bound fragment diagnostic](CHROMIUM_FRAGMENT_PAINT_STATUS.md) adds
default-off scopes, a guarded native gesture RPC and a fresh same-AMR Y07
off/on pair. The twelve-gesture cadence, short lossless trace and four-direction
cleanup checks pass. Replaced-content time includes the fixture's embedded
document; it is not isolated image/GPU cost. Fragment CPU counters remain
unknown, detailed tracing has overhead, and KMS P95 is still about67.5ms.
This is attribution progress, not a paint repair, performance/physical-scanout,
Orange-parity or full-goal acceptance. Failed attempts remain failed.

## Current47 Y07 Bounded Results, 2026-10-22

[The completion-clock repair](CHROMIUM_CAPTURE_READ_CLOCK_STATUS.md) includes
the exact900.028s native local capture/MPP-H264/Opus/DataChannel success and
unchanged memory/descriptor guards; earlier failed attempts remain failed.
[Ordinary regression](CHROMIUM_CURRENT47_ORDINARY_STATUS.md) adds current
no-debug UI, ten same-install lifecycles, real long-field increments and the
four-direction control-center/privacy matrix. [Diagnostic Profile/chrome
checks](CHROMIUM_CURRENT47_PROFILE_CHROME_STATUS.md) separately add current
data isolation, actual menu72 rotations and native menus/themes/languages.
[Actual settings checks](CHROMIUM_CURRENT47_SETTINGS_STATUS.md) add native
zoom/font/UA and layout, request/navigator language, JavaScript/autoplay/popup
behavior and legacy-preference reentry. Receipts are artifact-specific, not
interchangeable ordinary/diagnostic acceptance or all-settings approval.

[Native GPU off/on](CHROMIUM_CURRENT47_GPU_RESTART_STATUS.md) adds actual Y07
settings toggles and exact73 generation/release evidence with three tabs and
site state preserved, including restore-tabs OFF. Only supervisor diagnostics
change in that runtime; it does not transfer all prior long-run or ordinary
acceptance to the new artifact.

Orange/current-build parity, natural Y07 terminal/range/composition, matched
performance and physical scanout, wider media/codec acceptance and public
security/source/license gates remain open. The full goal is not complete.

[Perf capability and build headroom](CHROMIUM_PERF_CAPABILITY_STATUS.md) establish
that the measured Y07 disabled/self-only perf syscall returns ENOSYS, without
kernel changes. Verified backup relocation restores build headroom while keeping
the original paths/content. Neither is a performance repair or sampling pass;
bounded source-level foreground attribution remains the next investigation.

## Ordinary Y07 Control-Center Gate, 2026-10-22

[The actual current ordinary GPU matrix](CHROMIUM_ORDINARY_CAPTURE_CENTER_STATUS.md)
now verifies four-direction system-control-center revocation across parent PDM
and cross-origin camera, physical source release, no automatic resume and fresh
per-document reconsent. It uses the unchanged d7ec engine/3bda backend, not the
older diagnostic control-center artifact. All36 requests and four normal Home
exits preserve host/kernel state. This closes that bounded Y07 ordinary gap,
not Orange parity, sustained media/quality, physical scanout/performance, SDK
IME or public-security/source-release acceptance.

## Current Artifact Boundary, 2026-10-21

[Admission source/delivery repair](CHROMIUM_ASYNC_INPUT_STATUS.md#admission-source-and-delivery-clocks-2026-10-21)
adds a distinct red/green async quiet-expiry regression, preserving physical
recognition and paced dispatch clocks. Real-source sanitizer tests and Y07's
native GPU/worker toolbar/control-center checks pass. The old-injector attempt
remains failed; worker-v1 is still explicit. This is not forced hardware race,
latency/FPS, current four-direction/other-SKU or full-release acceptance.

[Queued-evdev expiry repair](CHROMIUM_ASYNC_INPUT_STATUS.md#queued-evdev-before-expiry-2026-10-21)
adds a real-source red/green timer-order regression and a source-matched ARM64
backend. Y07's diagnostic four-direction GPU/UI/touch cleanup passes with the
same d7ec engine; no system kernel or module is changed. This does not close
async-admission timestamp rebasing, physical triple-pair ordering, heavy-page
pacing/scanout, other-SKU GPU or release gates.

[PaintLayer diagnosis](CHROMIUM_PAINT_LAYER_STATUS.md) adds a46-patch rebuilt
diagnostic, real-method sanitizer/whole-file equivalence checks and Y07's
source-bound lossless continuous short trace. The first overflowing trace stays
failed; detailed tracing has material overhead and is not promoted as a faster
runtime. Foreground attribution narrows the open performance work; it does not
close physical scanout, untraced performance, other-SKU or release gates.

The same record's offline CPU follow-up preserves35 wall frames, leaves seven
outer-CPU frames unknown and checks paired counts plus exact layer-tree time
conservation. Real-trace default/optional compatibility is verified; it is not
a new engine/device test or a fix of the still-open GPU pacing requirement.

[Exact stock-libc attribution](CHROMIUM_LIBC_STACK_STATUS.md) adds an explicit
mapped-inode/hash-bound current-PC diagnostic on the same46-patch engine.
Y07's valid160 observations distinguish waiting libc sites from engine Paint
work without nearest-symbol guessing. Two failed device attempts remain failed;
full host regression and four-direction cleanup pass, but KMS P95 remains
67.543ms. This does not close performance, physical scanout or full-goal gates,
and no system kernel/module is modified.

[Current46 ordinary capture](CHROMIUM_ORDINARY_Y07_FRAME_CAPTURE_STATUS.md)
separately verifies the no-CDP/default-direct GPU package on Y07 in four
directions: actual PDM/camera,28 per-document prompts, OOPIF recreation,
Stop/Home and independent695-entry archive/device cleanup. It does not borrow
the earlier42-patch worker-v1 result or close encoding/quality/performance,
ordinary IME, control-center capture, other-SKU or public-security gates.

[Clear-data lifecycle repair](CHROMIUM_Y07_PROFILE_PRIVACY_STATUS.md) rebuilds
the d7ec28 engine with a guarded native completion: no reload/UI work after
exit or during72/73/75 restart. Actual-method sanitizer cases and two Y07
GPU Profile/privacy rounds pass; the latter is diagnostic/native-layout only,
not hardware injection of the late callback, ordinary/rotated/other-SKU or
performance/public-release acceptance. Failed actor attempts remain separate.

[Current45 ordinary long-field IME](CHROMIUM_IME_LONG_TEXT_STATUS.md) adds two
fresh native-GPU sessions per SKU: Orange's natural global terminals and Y07's
actual textarea increments/owned Done/Dismiss, both preserving5000-unit fields.
The latter observes append/delete before terminal, without a browser debug or
capture endpoint. It does not promote Y07 natural firmware terminals, native
range/composition, long-field OOPIF/rotations or full performance/security gates.
The device system kernels remain unchanged under the user's explicit boundary.

[Engine45 Y07 GPU media](CHROMIUM_ENGINE45_MEDIA_STATUS.md) now has its own
native capture/encoding/lifecycle and Main8 decode evidence, not borrowed44
receipts. The H264 color probe adds actual24-frame/72-patch validation with
maximum error2, retaining the initial gray-only scope and host mock failure.
This does not close ordinary/four-direction, independent RTC, sustained or
performance/security/other-SKU gates; the full objective remains open.

[Engine44 Y07 capture](CHROMIUM_COLOR44_CAPTURE_STATUS.md) adds actual native
sources, H264 encoding and GPU source-lifecycle evidence. The preceding
[video/color results](CHROMIUM_VIDEO_COLOR_STATUS.md) retain their own exact
inputs. These do not close wider SKU, physical scanout/performance, IME SDK,
safe driver teardown or public-security gates. Orange now has its explicitly
loaded original KO pair and Mali node; earlier missing-node results below are
historical, not a statement that its hardware lacks a GPU.

## GPU-Primary Direction, 2026-10-20

`CHROMIUM_ORDINARY_Y07_FRAME_CAPTURE_STATUS.md` adds retained8577/scoped-GPU
ordinary-package cross-origin source/consent/Stop/Home in four directions,
including actual Blink requester identities. Its worker-v1 visibility transfer
is explicit and unpromoted; current43-patch/default-direct, control-center
capture, encoding/quality/performance and public-release gates are not closed.
Two collector failures are preserved separately. The other connected X7 runs
a foreign app and is not operated or globally cleaned up by that batch.

[The current goal](CHROMIUM_GPU_PRIMARY_GOAL.md) makes GPU the primary development
and intended release path, with CPU retained for fallback and regression checks.
The licensed Mali replacement is eligible for conditional redistribution; GPU
is no longer categorically private. Kernel source delivery and artifact-specific
license, hardware and security checks remain required. Historical private-package
receipts below retain their original scope; this change is not release approval.

`CHROMIUM_GPU_LICENSE_INPUTS_STATUS.md` adds actual driver/notice/provenance
binding and revalidation in new runtime manifests, with a new GPU-capable8450
AMR and static ABI/closure checks. It removes the manifest's obsolete
Mali-private label, not the existing public-archive guard or source/security/
hardware gates. Current X7 has no Mali node; this host-only
batch does not borrow older Y07 GPU acceptance for the new artifact.

`CHROMIUM_GPU_PUBLIC_ARCHIVE_STATUS.md` subsequently replaces the hook's blanket
Mali rejection with actual archive/authorization checks and declared acceptance
gates. The real preceding GPU AMR passes its Mali checks but remains blocked by
four independent release gates. Neither policy-fixture flags nor old receipts
are used to approve or rewrite that artifact; kernel source delivery and hardware
adaptation remain separate requirements.

`CHROMIUM_GPU_DEFAULT_STARTUP_STATUS.md` fixes the remaining implicit package
GPU-off default and separately adds ten current-X7 missing-node fallback cycles
with preserved seeded data, bounded host resources and independently checked
cleanup. The default-auto package does not force stored preferences. This is
CPU-unavailable fallback evidence, not actual Mali, wider UI/input/performance,
matched-kernel or public-release acceptance.

`CHROMIUM_G17_PUBLIC_SOURCE_STATUS.md` adds an actually public source-only
companion branch:15 patches, both configs, original scripts and notices, with
anonymous readback and a byte-identical Git roundtrip. A cold build from the
official public baseline reproduces all seven candidate artifacts and the full
preferred-source tree. This advances source/patch delivery, not stock-X7 ABI,
GPU hardware, kernel-binary/public-browser approval or complete-source offering
for a future binary distribution.

`CHROMIUM_CURRENT_Y07_GPU_STATUS.md` adds the current be677/d143 candidate's
actual Y07 Mali lifecycle/data, ordinary UI/owned-textarea/power, HEVC/WebAudio
receive and camera/PDM/H264 encoding regressions. A failed FD-observer trial
remains failed; the later retained-node suspend/resume/close passes separately.
These native-portrait finite cases do not promote older four-direction,
performance, natural-IME, matched-kernel or public-release results.
The same document's later follow-up adds new current-engine four-direction
Chinese/OOPIF/empty-text/owned-Cancel and independent H264/Opus/DataChannel
diagnostics. Failed prediction/FD-observer runs stay separate. Memory-only
functional samples cannot certify the still-strict resource-lifecycle census;
ordinary-package parity, full performance and release remain unaccepted.
The follow-up also checks current-engine four-direction native Tabs/menu,
themes/languages and retained header seams; its final independent audit binds
eight restored success/failure trials and the unchanged-source full test run.

`CHROMIUM_MPP_RESOURCE_CYCLES_STATUS.md` subsequently adds the same be677/d143
Y07 GPU candidate's ten actual adaptive-MSE source/release cycles with complete
native proc-FD censuses. Read-only observer/source/ELF/sanitizer binding, all-entry
and owner guards, the unchanged plateau limits and failed preflight/legacy-probe
attempts are explicit. This is no longer memory-only evidence, but is still not
atomic/unique-buffer accounting, long media, other SKU/direction, ordinary-package,
adaptive-H264 pixel, full performance or public-release acceptance.

## Expanded Objective, 2026-10-19

The active goal now additionally requires real camera/microphone capture,
H.264/H.265 encode/decode integration, ABI-matched multi-device driver builds
and corresponding source/patch/license delivery. See
`CHROMIUM_CAPTURE_CODEC_DRIVER_PLAN.md` for the exact kernel, Camera and recorder
reference paths, observed implementation limits and staged acceptance. Old
receive-only/deny-capture results remain historical evidence, not completion
of this expanded goal. Native source-specific permissions and resource ownership
must be implemented before enabling capture. No new KO or unknown binary is
authorized for forced loading or public redistribution by this goal change.
`CHROMIUM_MEDIA_DISCOVERY_STATUS.md` adds the real query-only ARM64 V4L2
diagnostic, syscall-boundary sanitizer tests and MEB image/statistics distinction.
The measured multi-planar/stepwise mismatch is a native backend gate; none of
browser capture, microphone, encoding or module loading is accepted yet. Xiaomi6
is only identified as a phone, not a target for dictionary-pen Linux artifacts.
`CHROMIUM_NATIVE_CAPTURE_SMOKE_STATUS.md` separately records twelve real
960x720 NV12 camera frames and a bounded real PDM/ALSA capture with restored
route/closed PCMs on MEB. These firmware-CLI tests do not close Chromium native
capture permission, channel policy, encoder, HEVC or second-SKU gates.

`CHROMIUM_X7_CURRENT_CAPTURE_STATUS.md` adds actual current X7 CPU/VPU
camera/PDM, native H264 recording/WebCodecs/local-RTC, paused automatic recorder
finalization and per-device stop/service-loss/Home acceptance. It preserves two
sleeping-display failures, normal wake and unchanged admission predicates.
Ordinary capture, GPU/kernel, wider matrix and public-release gates remain open.

The subsequent `CHROMIUM_SYSTEM_CAPTURE_STATUS.md` records native source
discovery and a new ordinary no-debug X7 CPU package: real camera/PDM data,
per-document Deny/Allow, native Stop, control-center revocation and Home cleanup.
This advances only that bounded ordinary scope; the preceding diagnostic
receipts are not relabeled. Ordinary rotated/OOPIF/GPU capture, Y07, sustained
performance, kernel and public-release gates remain open.

`CHROMIUM_CAPTURE_FRAME_STATUS.md` adds actual diagnostic X7 parent-PDM/OOPIF-
camera ownership, non-inherited grants, live-child removal, fresh-document
consent and two-document Stop/Home. It preserves the failed stale-fixture-
geometry trial and does not promote ordinary/GPU/rotated/second-SKU capture.

`CHROMIUM_CAPTURE_ROTATION_STATUS.md` then adds real X7 CPU capture through all
four native-menu directions, trusted touch/raster geometry and source release
across restarts. It preserves the failed restored-URL expectation and still does
not promote ordinary no-debug, GPU, other-SKU, performance or public release.

## Candidate Identity

`CHROMIUM_ORDINARY_X7_CAPTURE_STATUS.md` adds the current no-debug CPU package's
natural global IME confirm/cancel/power rounds and real source/consent/Stop/
control-center/Home in four startup directions. No CDP or browser capture lease
is used. Ordinary OOPIF, GPU/other SKU and full performance/release remain open.

`CHROMIUM_ORDINARY_FRAME_CAPTURE_STATUS.md` adds ordinary native-X7 cross-origin
source ownership, child removal/recreation, two-document Stop and Home with real
PDM/camera callbacks. It does not directly assign renderer processes to frames;
ordinary OOPIF identity/input, rotated/GPU/other-SKU capture remain separate gates.

`CHROMIUM_INDEPENDENT_SEND_STATUS.md` adds actual X7 CPU PenMppVideoEncoder
H264 output to a separate computer receiver with decoded dynamic ordinals,
Opus and DataChannel. It also confirms this X7's HEVC encoder is unsupported
through the actual native API. This does not certify real camera transmission,
GPU/other directions/SKU, sustained performance or public release.

`CHROMIUM_REAL_SOURCE_SEND_STATUS.md` then adds actual ordinary native-X7
camera/PDM -> native H264/Opus -> independent host decode/pixels/PCM and data,
without Pen CDP or insecure-origin exceptions. This closes only the bounded
real-source path; measured ALSA XRUN/EAGAIN warnings explicitly keep audio-input
continuity/stability open. Host CDP is separate, and all resources are released.

`CHROMIUM_ALSA_CAPTURE_RECOVERY_STATUS.md` follows with pinned actual-method
ASan/UBSan controls and a replayable Linux ALSA recovery/ring-headroom/period patch.
It preserves the first candidate's FD-observer failure and remaining XRUN rather
than promoting them. Its final candidate and hardware results have their own
identities. Final c31b source30-case tests and two native-X7 ordinary real-source
sends now pass with negotiated1024/8192 hardware sizes and no observed read
errors, unlike the intermediate default-period fallback. No whole-browser,
end-to-end latency, audio-quality, Y07/GPU or public-release promotion is implied.

`CHROMIUM_HOST_SCENE_DELIVERY_STATUS.md` adds caller-looper completion delivery
without waiting for the next JS heartbeat, preserving500ms expiry and privacy
guards. Its d143 JSAPI/c31b engine passes three matched ordinary native-X7 real-
source sends per control/candidate, fresh control-center denial, natural global
keyboard terminals and power/Home cleanup. First-observed publication ages are
not input-to-photon, sustained performance or other-SKU/GPU acceptance; old
failed controls remain tied to their artifacts. No new engine build is claimed.

`CHROMIUM_ORDINARY_ROTATED_FRAME_CAPTURE_STATUS.md` then adds the same c31b/d143
ordinary CPU package's actual native/90/180/270 cross-process capture matrix on
X7. Per-request Blink PIDs are assigned to owned parent/child renderers rather
than inferred from a process count; all directions pass separate consent,
live-child removal, fresh-document consent and two-document Stop/Home cleanup.
This does not accept OOPIF IME, Y07/GPU, all-frame security or full performance.

`CHROMIUM_IME_LONG_TEXT_STATUS.md` adds a reproduced global-wrapper4096 ceiling
and the bounded32768 fix. The ordinary native-X7 CPU archive passes two natural
5000-to5001 edit/Confirm/Cancel rounds, plus ordinary UI and capture regressions.
Only frame.js and its manifest certificate change; engine/JSAPI stay c31b/d143.
Old control failures and four-direction receipts retain their own identities.
This does not accept arbitrary32768-unit input, Y07/rotated/GPU long-input or
the still-missing native selection/composition interface.

`CHROMIUM_WEBRTC_AUDIO_CLOCK_STATUS.md` adds current c31b/d143 X7 CPU/VPU HEVC
MP4/MSE/WebCodecs and independent H265/Opus/data evidence. A matched native trace
isolates still-broken WebAudio-only reception: WebAudio pulls continue but no
WebRTC playout/NetEq/source callbacks run, unlike normal element playback.
This is a diagnosis, not an engine fix, sustained/GPU/ordinary-package matrix
or release promotion; failed sampling/trace trials remain failed.

`CHROMIUM_WEBRTC_AUDIO_CLOCK_FIX_STATUS.md` follows with the source-bound shared
paused-clock patch, actual-method ASan/UBSan controls and the038c engine's X7 CPU
WebAudio-only/normal-element reception. Native pulls and PCM now advance without
a hidden element. Retained-node AudioContext close/suspend ownership is explicitly
not accepted, and the basic receive fix does not close that or public-release
lifecycle/performance/GPU/other-SKU gates.

`CHROMIUM_WEBRTC_CONTEXT_OWNERSHIP_STATUS.md` subsequently adds0380 native context
activity propagation and the be677 X7 CPU candidate. Matched retained close,
actual suspend/resume/source/PCM and ordinary local camera/PDM regressions pass;
the unconnected-source fixture failure remains failed. Freeze is source-tested,
not hardware accepted. Cross-context/handoff, GPU/Y07/full performance and release
still need their own evidence. Per-batch cache pruning is now explicit and tested.

New native GPU delivery now requires `gpu_kernel_policy=existing-device-only`:
the auxiliary probes a system Mali node but never autoloads/unloads a KO.
`CHROMIUM_GPU_PM_LIFECYCLE_STATUS.md` records the actual missing-node native
supervisor/state-writer tests and Y07 ordinary existing-GPU regression, using
runtime `pen-m150-9b0fccdf8731-a525641d`. Its retained ELFs are unchanged from
bb23b99d; only the auxiliary script changes and KOs/shared loader disappear.
This contains the known unsafe module path, not fixes or accepts legacy GPU
autoload. Old immutable receipts remain tied to their artifacts, and new GPU
AMR assembly refuses old runtime policies. Full adaptation remains open.

Source-only g17 candidates now have original-GCC reconstruction plus real
OPP ownership, initialization and normal platform-drain tests; see
`CHROMIUM_GPU_BUILD_REPRODUCTION.md`, `CHROMIUM_GPU_OPP_REFERENCE_STATUS.md`,
`CHROMIUM_GPU_POWER_INIT_STATUS.md` and `CHROMIUM_GPU_PLATFORM_DRAIN_STATUS.md`.
Their private aggregate ARM64 objects are not KOs or runtime deliveries.
The normal-drain fixture retains explicit failed-PM/regulator cases; monitor,
retained-resource, actual kernel ABI and missing-node hardware gates remain open.
The subsequent `CHROMIUM_GPU_SUSPEND_REFERENCE_STATUS.md` corrects the old
probe attribution to system suspend and adds exact PM-usage ownership and
pending-work/supply-hold tests. Ignored real suspend errors and regulator/monitor
lifetime remain unaccepted. No source-only candidate restores runtime autoload.
`CHROMIUM_GPU_MONITOR_LIFETIME_STATUS.md` adds the matched-source monitor guard,
per-device profile and real init/unwind/unregister tests. The different sparse
reference thermal layout is explicitly refused; populated thermal model, failed
regulator lifetime, module ABI and hardware acceptance remain open.
`CHROMIUM_GPU_REGULATOR_LEDGER_STATUS.md` adds exact platform-consumer accounting
and transient recovery. Its real later-core-cleanup observations still expose
persistent-error active puts; retaining those handles/context beyond kbdev and
module-unload safety remain deployment gates, not successful cleanup.

`CHROMIUM_G17_COHERENT_KERNEL_STATUS.md` subsequently adds full private
Image/modules/modpost and managed-symbol closure, not only aggregate objects.
Its new kernel release is deliberately distinct; current stock X7 has none of
the required APIs and cannot admit this KO. No device/flash acceptance follows.

`CHROMIUM_G17_SOURCE_DELIVERY_STATUS.md` adds a private complete single-commit
source delivery, exact patch/config/build binding and verified offline restore.
Its actual offline full rebuild also reproduces all seven final artifacts
byte-for-byte in a new directory, with matching normalized Kbuild commands.
It preserves the safe-extraction mode failure/repair. This is not a whole-source
license audit, stock-compatible module or authorization to publish/flash.

The later engine `9b0fccdf8731...` adds an explicit, default-off
Wayland sync-file experiment; that feature is not promoted. Separate9b0f
default-sync CPU/Mali ordinary packages now pass two native-direction Y07
launcher/menu/owned-textarea-terminal/power rounds per path and are sealed under
`deliveries/ordinary-y07-9b0f-20261018`; see `CHROMIUM_Y07_ORDINARY_UI_STATUS.md`.
This is a bounded development delivery, not full-browser or public promotion.
`CHROMIUM_SYNC_FILE_STATUS.md` binds matched native timing, six startup-phase
observations and sixteen newer four-direction functional media cases. Those
media cases use a720p file and320x180/15fps page-local RTC peers, not an
independent high-resolution sender or a cloud-game session. Full promotion,
performance, physical scanout and acoustic acceptance remain false.

The preceding UI follow-up is
`9996b05a161cd693f3f9b41d50336834f0f258d4f12326991c7fef89e7dda0d1`.
`CHROMIUM_Y07_UI_STATUS.md` records the reproduced CPU/GPU panel seam, its
production Views fix and passing current-engine portrait UI/scoped-GPU tests.
`CHROMIUM_Y07_MENU_PERFORMANCE_STATUS.md` preserves the failed 168/ca254 gates.
`CHROMIUM_Y07_MENU_TRACE_STATUS.md` identifies native stage timing, and
`CHROMIUM_Y07_MENU_PAGES_STATUS.md` records the rejected all-layer CPU experiment
and renderer-aware repair. Fresh frozen-driver untraced CPU/Mali menu comparisons
pass the relative limits and 20fps floor, with expanded UI/rapid reversals in all
directions and 28 clean seam images. This is a native-menu gate only, not full
page/game, physical input-to-photon, startup or sustained-current acceptance.
Fresh `y07-{cpu,gpu}-current-four-media-20261017-b` receipts now also pass all
sixteen bounded local-H.264/RTC workloads on this exact 9996 candidate; see
`CHROMIUM_Y07_MEDIA_STATUS.md` for hashes, scope and measured drops/memory.
Older IME receipts remain tied to their original binary. Broader output/rotated volume,
full current performance, other-feature regression and the native IME interface
gap remain open. `CHROMIUM_Y07_VOLUME_STATUS.md` separately adds a new host-scene
JSAPI `a0e243d31a82...`, CPU/Mali native-only media, dynamic public GUI volume
decrease/restore, and real control-center input blocking/recovery. The old full
four-direction receipts are not reassigned to that frontend/native combination.
No test package permanently replaces WPE.
`CHROMIUM_Y07_ORDINARY_LIFECYCLE_STATUS.md` adds ten ordinary CLI frame/Home cycles
per 9996/a0e CPU/Mali package: eight tabs and 32 navigation entries persist,
same-install bridge identities/FDs stay stable and passive waits find no restart.
Physical launcher/IME/power and full ordinary-package acceptance remain separate.
`CHROMIUM_Y07_ORDINARY_UI_STATUS.md` adds a separate current-package physical
launcher/menu/owned-Done-and-Dismiss/power test using static read-only MiniApp
primary inspection rather than framework screenshot reentry. Its explicit
results and limits do not accept natural Y07 terminal, character input or all
ordinary-package features.
`CHROMIUM_Y07_CURRENT_IME_STATUS.md` separately adds fresh 9996/a0e CPU/Mali
diagnostic OOPIF increments, empty deletion and owned terminals with the parent
unchanged. These do not accept noncollapsed ranges, composition or a natural
system Confirm callback. Separate fresh CPU/Mali Chinese candidate/delete cases
also pass and restore the original keyboard layout; they do not prove Chinese
inside an OOPIF or rotated IME by combining independent fixtures.
`CHROMIUM_Y07_IME_STALE_HOME_STATUS.md` adds real current-request file fault
isolation on CPU/Mali, followed by continued physical editing. Its active-editor
Home checks additionally require orderly storage shutdown, before-cleanup visual
evidence and a passive wait beyond keyboard grace; see that report's exact scope.
`CHROMIUM_CURRENT_PROFILE_PRIVACY_STATUS.md` adds current 9996/a0e landscape CPU
Profile/Guest, native Chinese-name, Cookie-policy, site-data clearing and orderly
Home persistence checks on serial `MEB0400008900794` only. The simultaneously
connected Y07 serial `7G12000010905426` is not accepted by that receipt. Subsequent
collector receipts record explicit serial and screen/touch configuration; the
first-SKU actor rejects incompatible geometry before installation or injection.
`CHROMIUM_Y07_PROFILE_PRIVACY_STATUS.md` separately adds fresh native-direction
Y07 CPU/Mali Profile, real textarea Chinese-name input, Guest, Cookie policy,
five site-data types and orderly Home persistence. Its exact serial/config,
archives and receipt hashes are independent of the landscape acceptance.
No natural Y07 Confirm, noncollapsed range/composition, rotated data or full
ordinary-package/performance gate is closed by those diagnostic tests.
`CHROMIUM_Y07_ROTATED_IME_STATUS.md` adds the combined current-engine CPU/Mali
four-direction Chinese/OOPIF matrix: actual increments, empty deletion,
owned Done/Dismiss, unchanged parent and fixed framework-keyboard coordinates.
It does not accept natural system Confirm, noncollapsed selection/composition,
every rotated editor type, address editing or full ordinary-package parity.
`CHROMIUM_Y07_DENSE_PERFORMANCE_STATUS.md` adds 24 untraced native/landscape
Y07 page windows with strict sealed CPU/Mali control/candidate inputs. The
isolated menu-pages regression passes five-percent limits and 27fps floors;
294 stopped image-cell observations reproduce exactly with zero SwapPss.
KMS P95 still reaches about 68ms, so this does not close absolute pacing,
hardware input latency, sustained/game or whole-migration performance gates.
`CHROMIUM_Y07_PACING_STATUS.md` adds separate bounded CPU/native and Mali/Wayland
traces plus read-only vblank observation. Explicit callback waits account for
only 8-10% of matched Mali frames; no production scheduling change or pacing
acceptance follows from that diagnostic result. The additional ARMv7 serial is
identified and excluded from ARM64 installation.
`CHROMIUM_Y07_SUSTAINED_STATUS.md` adds fifteen one-minute native CPU-dense
windows and fifteen Mali-WebGL/Canvas windows on current 9996/a0e. Core process
identities and released descriptor counts stay stable, and both fixed plateau
screens pass. The workloads differ, Mali has nonzero SwapPss, and absolute
pacing, continuous games/media, rotated soak and broader acceptance stay open.
`CHROMIUM_CURRENT_ORDINARY_UI_STATUS.md` adds exact-current landscape ordinary
CPU launcher/menu/natural-global-confirm/cancel/power reentry. The corresponding
Mali attempt is failed: a too-strict collector rejects expected out-of-tree
taint, and kernel evidence separately records regulator underflow on module
unload. The corrected diagnostic guard is host-tested only; no Mali ordinary
acceptance or driver-cleanup repair is claimed. Y07/ARMv7 are not test targets.
`CHROMIUM_GPU_PM_LIFECYCLE_STATUS.md` records controlled power-counter probes
and a rejected Chromium-only idle fence. Real browser teardown still emits
underflow and changes shared regulator use4->3; experimental `3cd4c59` is
reverted by `49ed08e`. Matching driver/OPP ownership needs investigation, not
another sleep or a pass inferred from native probes. The failed ordinary
keyboard visibility observation is also retained separately.
The later read-only firmware investigation binds the actual boot Image to the
running Build ID but recovers no standard embedded configuration. An isolated
GPL source candidate repairs an OPP-helper reference/error path under real-
function host tests; it is not applied to runtime, does not repair regulator
ownership and grants no ABI or hardware-module acceptance.

The diagnostic CPU follow-up in `CHROMIUM_CURRENT_ORDINARY_UI_STATUS.md` now
adds landscape native/180 menu, scrolling language-child, theme and webpage
language checks plus the portrait eight-tab cases in90/270, on exact9996/a0e.
All30 header-seam images pass. This is not an ordinary, Mali, all-settings,
performance or data-durability expansion. The newer read-only landscape host
identity differs from the older baseline and must be revalidated before reuse.

Earlier media/IME-tested Y07 engine SHA256 (unstripped):
`657bcadc5c125d72c2c0bf2854283a5d88e089a1b5caafff0b82f78c69583ef6`;
session-host JSAPI:
`c442a3b238c3d704ef59a472a2fb95d69ae427ec567e8822eadf440535f39978`.
`CHROMIUM_Y07_ADAPTATION_STATUS.md` binds real native-direction CPU textarea,
cross-site OOPIF and Chinese candidate tests to their individual AMRs. Protected
system-hint admission and an explicit owned Done/Dismiss path now work on this
firmware; natural system Confirm still lacks a terminal event. Range/composition,
the wider hardware/performance matrix and the recorded MiniApp rendering-thread
fault are not accepted. The later Y07 GPU receipts add scoped Mali, progressing
WebGL and retained scanout pixels; both CPU-clean and private GPU pass the
four-direction native menu/restart, viewport, corner-touch and raster checks.
These are not rotated IME, media, performance or sustained physical-scanout
acceptance.
`CHROMIUM_Y07_MEDIA_STATUS.md` separately adds sixteen actual local-H.264/RTC
workloads across CPU/VPU and Mali/VPU in four directions, including exact CPU
NV12-header checks and retained color/letterboxing. Dynamic system volume,
adaptive/long media, rotated IME and matched performance remain open.
Historical offline and failed statements below describe earlier build batches.

Earlier host-built data-durability candidate SHA256 (unstripped):
`741fc1223314b9b636849b4e386d8e53b66bf388c16d864b47da8d9621f44b27`.
It adds the orphan-data guard and atomic first initialization/publication in
`CHROMIUM_WPE_IMPORT_STATUS.md`. Production fault ASan/UBSan, full `npm test`,
ARM64 build and CPU/private-Mali runtime integrity checks pass. Hardware and
performance acceptance are pending; no ADB operations occurred during this batch
while the user prepares another input-method firmware/model.

The current MiniApp-only cleanup follow-up uses adapter hash
`0aa6a315cf6ce54938488b5bbe3520008728d8404c54fdb5e9174a2e27b8dffc`
and bridge hash
`5cc85066050271a6ba9dd6371fb83d834ba5e9565c0a0b367806788dda811dc6`
with that unchanged native engine/runtime. `CHROMIUM_IME_CONTROL_AND_SESSION_STATUS.md`
and `CHROMIUM_ORDINARY_PACKAGE_STATUS.md` bind thirty cleanup and nineteen writer
production JS tests and the new CPU/Mali AMRs. There is no device receipt; native
engine identity alone does not identify or certify a frontend package.

Previous native-input recovery engine SHA256 (unstripped):
`e5b0c4ea9ea591da89b81651767a4d71c753c39dc9f0b775f588cca371408ad1`.
`CHROMIUM_IME_CONTROL_AND_SESSION_STATUS.md` records its production-mailbox
fault tests and actual CPU/Mali four-direction global IME scope. The 1242 UI
candidate below remains the last matched-media/performance and device-verified
ordinary delivery; those receipts are not automatically reassigned to 741f.
Neither e5b0 nor 1242 contains the data-durability fixes.

Previous matched UI engine SHA256 (unstripped):
`12426bc1a655145f6628ce4adcafce63f6623399782fff11ee25cea8ce4d869e`.
Home-fenced JSAPI SHA256:
`c1332f8954eb898c0a0b39bfd730b0cd21e61d88e2626a1a2000f2441ab3bae2`.
CPU and private Mali UI-candidate runtimes end in `23a6c668` and `7aa53218`, respectively.
`CHROMIUM_OVERFLOW_MOTION_STATUS.md` records their specific native paging scope.
The broader 7a24 baseline and its `f0a97cc7` CPU/`7aa53218` GPU packages remain
frozen; their existing media/performance results do not automatically accept 1242.
The prior `8d84ef46` Mali runtime remains the frozen queue-comparison control.
Neither is a replacement for the installed WPE app. Test app ID is
`8001779591038450`; existing app/data must cause preflight refusal.

Native entry is `posix_spawn -> browser-spawn -> browser-supervisor`, never
Chromium `run.sh`. Production source comes from the pinned patch series plus
declared embedder/media/shared overlays. A newer receipt is not automatically
proof for every older feature, nor does an older passing receipt certify the
whole current engine.

## Requirement Map

Current ordinary GPU evidence for the same `a50f90d9b4c1`/45-patch AMR is now
separate and explicit: `CHROMIUM_ORDINARY_FRAME_CAPTURE_STATUS.md` records Y07
four-direction source/consent/Home checks; `CHROMIUM_ORANGE_GPU_ENABLE_STATUS.md`
records Orange native two-session UI/global-terminal/power checks with retained
KO ownership. Neither promotes older receipts, accepts a module cycle, or closes
the remaining whole-browser, physical-performance and public-release gates.

| Requirement | Evidence And Remaining Scope |
| --- | --- |
| Independent Views UI, no Shell/test dependencies | `CHROMIUM_PRODUCTION_EMBEDDER_STATUS.md` records initial bring-up; UI/settings evidence is split across the settings, library, portrait and native-dialog status documents. Its old "minimal target" section is historical, not the complete current status. |
| Toolbar, menus, language, theme and real settings | `CHROMIUM_SETTINGS_PARITY_STATUS.md`, `CHROMIUM_PORTRAIT_CHROME_STATUS.md`, `CHROMIUM_LIBRARY_AND_TABS_STATUS.md`, `CHROMIUM_WEB_SETTINGS_STATUS.md` retain first-SKU evidence. `CHROMIUM_Y07_UI_STATUS.md` adds current CPU/GPU portrait eight-tab/menu/theme/language actions and the validated panel-layering repair. Landscape full UI, wider settings/data actions and current matched performance remain distinct gates. |
| Independent Profile/Guest, Cookie, history, bookmarks and tabs | `CHROMIUM_PROFILE_UI_STATUS.md`, `CHROMIUM_PRIVACY_PROFILE_STATUS.md`, `CHROMIUM_PROFILE_CHOICE_ATOMIC_STATUS.md`. `CHROMIUM_WPE_IMPORT_STATUS.md` retains historical storage-safety evidence only; import is retired. `CHROMIUM_CURRENT_PROFILE_PRIVACY_STATUS.md` adds version-bound landscape CPU native Profile/privacy/site-data and Guest/Home checks. `CHROMIUM_Y07_PROFILE_PRIVACY_STATUS.md` separately verifies Y07 native CPU/Mali data and textarea Chinese-name actions, not rotation/ordinary-package parity. Other apps' data stays untouched. Guest storage lifetime across hard controlled restarts needs an explicit acceptance decision; do not silently persist it to disk. |
| Cooperative hole, configured input and four directions | `CHROMIUM_PLATFORM_MIGRATION_STATUS.md`, `CHROMIUM_HOST_INPUT_STATUS.md`, `CHROMIUM_GPU_FOUR_DIRECTIONS_STATUS.md`. Current four-direction media/IME receipts are in `CHROMIUM_CURRENT_MEDIA_STATUS.md` and `CHROMIUM_ROTATED_IME_STATUS.md`; no MiniApp pause or modeset is allowed. |
| Native IME, OOPIF and stale replies | `CHROMIUM_IME_CONTROL_AND_SESSION_STATUS.md`, `CHROMIUM_CHILD_RENDERER_STATUS.md`, `CHROMIUM_IME_CONSTRAINTS_STATUS.md` retain first-SKU/global evidence. `CHROMIUM_Y07_ADAPTATION_STATUS.md` adds native-direction textarea/owned-terminal evidence. `CHROMIUM_Y07_ROTATED_IME_STATUS.md` combines real Chinese, OOPIF, collapsed UTF-16 caret, empty deletion and owned Done/Dismiss on current CPU/Mali in all four directions, with unchanged parent. Noncollapsed selection, composition metadata, natural Y07 terminal, wider rotated editors and the full backend/direction regression remain open. Do not relax UUID/session checks to hide firmware failures. |
| Foreground arbitration, Home and restart ownership | `CHROMIUM_IME_HOME_STATUS.md`, `CHROMIUM_SESSION_LIFETIME_STATUS.md`, `CHROMIUM_ORDERLY_SHUTDOWN_STATUS.md`. First-SKU CPU/Mali physical-Home reentry passes. `CHROMIUM_Y07_VOLUME_STATUS.md` adds current native-direction Y07 CPU/Mali control-center blocking/recovery with unchanged webpage input counts; the Page visibility flag remains set and is not mistaken for effective admission. Programmatic Home/global-editor orphan and broader rotated/system-UI cases remain separate. |
| Renderer loss and recovery | `CHROMIUM_RENDERER_FAILURE_STATUS.md`, `CHROMIUM_CHILD_RENDERER_STATUS.md`, `CHROMIUM_PROFILE_RENDERER_FAILURE_STATUS.md`. OOPIF-only failure and failed pending-Profile restart are separate receipts; they are not all OOM/GPU faults or all successful restart overlaps. |
| Scoped Mali, CPU, WebGL and media | `CHROMIUM_CURRENT_MEDIA_STATUS.md` identifies frozen-engine first-SKU media. `CHROMIUM_Y07_MEDIA_STATUS.md` adds second-SKU local H.264 and receive-only RTC/Opus/DataChannel on CPU/VPU and Mali/VPU in all four directions for its specific packages. `CHROMIUM_Y07_VOLUME_STATUS.md` adds newer-JSAPI native-only CPU/Mali playback, actual AudioService/PCM ownership and system-volume route/control continuity. Acoustic gain, broader media/performance and rotated volume gates remain separate; native probes alone do not certify browser media or all-frame physical stability. |
| Performance and sustained resources | `CHROMIUM_DENSE_PERFORMANCE_STATUS.md`, `CHROMIUM_GPU_RASTER_STATUS.md`, `CHROMIUM_NATIVE_TOUCH_TIMING_STATUS.md`. Absolute presentation tails, current matched comparisons, hardware input-to-pixel and sustained/game measurements have different scopes. RAF is not presentation. |
| Packaging, provenance and public release | `CHROMIUM_RUNTIME_DISTRIBUTION_STATUS.md` and `chromium/README.md`. Validate archive contents, ABI, dependency closure and sources. Development no-sandbox is authorized but not public security approval. Keep CPU/Mali packages separate and disputed plugins out of official delivery. |

## Next Acceptance Work

`CHROMIUM_HOME_OBSERVER_OWNERSHIP_STATUS.md` repairs synchronous native-return
ownership and optional-import access in the production MiniApp Home observer.
Its20 host cases and exact-final two-session MEB CPU/global physical-Home
receipt are separate from the unresolved firmware external-close/programmatic
orphan issue. The final ordinary CPU/GPU packages are rebuilt but uninstalled;
no Y07, GPU or whole-browser acceptance is borrowed from that CPU diagnostic.

1. `CHROMIUM_PHYSICAL_SCROLL_STATUS.md` links trusted heavy-scroll events to
   native KMS via verified display/serial IDs. `CHROMIUM_GPU_SWAP_QUEUE_STATUS.md`
   records three fixed-input cases per variant, twelve untraced native/portrait
   windows and four-direction local-media regression. The first-SKU GPU-only
   queue cap changes from 2 to 1; median subsequent-update P95 improves from
   118.85ms to 112.56ms without exceeding the 5% relative performance limits.
   Absolute pacing, hardware input-to-pixel, portrait physical input, sustained
   games and second-SKU gates remain open; this is not full-browser completion.
   `CHROMIUM_MEMORY_RESIDENCY_STATUS.md` retains the earlier
   failed total-PSS comparison and shows eight interleaved cases do not reproduce
   a version-dependent allocation increase. Do not patch caches on that assumption;
   broader pressure/game and second-SKU performance remain unaccepted.
2. Current CPU/Mali native touch timing now has three rounds per mode.
   Listener/RAF timing cannot close the hardware input-to-presentation gate or
   substitute for scrolling/game, portrait and second-SKU timing.
3. Diagnose the programmatic Home/global-editor orphan without private IM_PANEL
   events, forced unrelated-app closure, relaxed IDs or between-round resets.
4. The second ARM64 Y07 is connected. `CHROMIUM_Y07_ADAPTATION_STATUS.md`
   now records production system-hint admission, owned terminal handling, native
   increments/Chinese/backspace and OOPIF evidence. Finish noncollapsed selection,
   composition, wider rotated-editor, adaptive/long-media/performance regression and isolate the
   unresolved MiniApp Skia crash before claiming complete second-SKU acceptance.
   Do not infer keyboard visibility from its permanently nonzero panel height
   or whitelist generic floating windows; its short hardware Home press can open
   the camera, so registered Home evidence is not physical-key acceptance.
5. Exact-current native Profile/privacy durability now has separate landscape
   CPU and Y07 CPU/Mali evidence. Complete wider UI/data, sustained resources and remaining
   fault/restart matrices. `CHROMIUM_ORDINARY_PACKAGE_STATUS.md` distinguishes
   host-built 741f CPU/private-Mali packages from the older 1242 packages with two
   first-SKU launcher/IME/power rounds per path, without diagnostics. Those older
   receipts do not accept the current engine or replace the broader matrices.
   Retain failed samples; do not substitute smoke tests.
   Y07 warm dense-page regression now has its own matched current-engine record
   in `CHROMIUM_Y07_DENSE_PERFORMANCE_STATUS.md`; its unchanged long presentation
   tails require scheduling/pipeline investigation rather than a full-perf claim.

The current 1242 media and matched performance batch is now separately recorded
in `CHROMIUM_CURRENT_MEDIA_STATUS.md` and `CHROMIUM_OVERFLOW_MOTION_STATUS.md`:
sixteen bounded media workloads and 36 valid performance windows, with failed
maps-sampling attempts retained. Relative 5% gates pass, but KMS P95 remains
51-68ms; no absolute pacing, sustained-current-engine, game, new IME firmware
or second-SKU gate is closed by that comparison. The legacy-kernel maps parser
fix is diagnostic compatibility, not a GPU rendering fix.

An offline second SKU is **not accepted**. A successful first-SKU run, clean
sanitizer test or manifest is not full-browser completion. Keep the thread goal
active until the original full requirements and hardware matrix are proven.
After each actor finishes, release owned processes, plane, forwarding, IPC and
modules, restore stock MiniApp, and prune only archive-verified generated copies.

## Fresh Test App Installation Guard (2026-10-18)

The six active MiniApp trial controllers now reject app ID `8001779591038450`
when it already appears in the system `local_packages.json`, independently of
whether its package directories still exist. The shared registry reader accepts
only positive integer/ASCII decimal IDs and requires one registered system Home;
the Y07 and legacy session controllers no longer hardcode that Home. All six
also refuse existing package/data roots under secondary userdisk, userdisk or
userdata. This is a preflight safeguard, not an atomic install reservation or
proof that the system registry enumerates every remote application catalog.

Host fixtures execute the actual rotation/session entry paths with numeric,
string and leading-zero occupied IDs and verify refusal before device mutation.
Malformed registry/Home fixtures and the three directory roots are covered.
The frozen full `npm test` run passed:
`registered-app-preflight-frozen-npm-20261018.log`, SHA256
`667c9ad9f23b9ed962a265ec2f09b3583274d37c7fe58f4dfa6d9b7a453a74f9`.
Read-only registry checks on Y07 `7G12000010905426` and landscape ARM64
`MEB0400008900794` found two system registrations and no test app ID. No new
installation, engine validation or hardware acceptance is implied. The completed
sync-file media receipts remain bound to collectors at `92b42f0`, not these newer
preflight collectors. ARMv7 `JDA0700006552216` remains excluded from ARM64 trials.

The 2026-10-18 independent-host extension in `CHROMIUM_Y07_MEDIA_STATUS.md`
separately verifies actual1280x720 remote H.264/Opus/DataChannel and direct MPP
on Y07/Mali in four directions, using the existing9b0f default-sync artifact.
The previous320x180 page-local Peer fixture is not presented as this evidence.
Remote CPU/landscape, sustained performance and zero-flicker acceptance are
still open; the final rotate270 window reports9 new dropped frames. Both
failed fixture attempts and successful receipts are retained, and the owned
host/device sessions are closed. This does not promote the sync-file experiment
or alter the outstanding whole-browser requirements.

The independent-host CPU/VPU follow-up now also passes on Y07 in four directions,
using source-matched CPU runtime `pen-cpu-m150-9b0fccdf8731-90a49e17`. It retains
real MPP cached-SHM decode with no Mali; the rotate90 window reports24 dropped
frames. `CHROMIUM_Y07_MEDIA_STATUS.md` binds this separate receipt and unchanged
remote source/collector, without claiming matched CPU/GPU efficiency. Landscape
remote media remains open. The current MEB ordinary-CPU attempt is failed/restored
before browser startup because an unrelated floating menu covers the launcher;
the collector neither closes it nor borrows Y07 acceptance.

`CHROMIUM_MEB_REMOTE_MEDIA_STATUS.md` now separately closes bounded landscape
independent-host CPU/VPU remote media for the same9b0f/a0e CPU artifact. Four
native-menu rotation sessions receive1280x720 H.264/Opus and bidirectional
DataChannel, with continuing direct-MPP, retained-frame color/letterboxing and
complete cleanup. Initial dropped frames remain recorded; all four measured
windows add zero drops. This does not close landscape Mali remote media,
long playback, physical flicker, full ordinary UI or performance gates. No
kernel candidate, WPE package or user data is changed by this acceptance.
