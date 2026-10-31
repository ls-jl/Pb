# Session-Bound Browser Renderer Evidence

2026-10-23, based on `d8015c2`. This adds ordinary-package browser/JSAPI evidence,
not a GPU rendering, driver, memory or refresh-policy optimization. WPE8449,
its data and rollback artifacts are unchanged. The full adaptation goal remains
active; development no-sandbox is not public release approval.

Current producer IO recovery is recorded in
[bounded publication recovery](#bounded-publication-recovery-2026-10-25).
The original versioned device results below are not silently promoted to it.

## Interface And Observation Scope

Existing `browserPlayer.getBrowserStatus({workdir})` still returns its JSON string
with session, lifecycle state, reason, PID and host evidence. Its additive
`renderer` field is `null` or a validated browser observation:

| Field | Meaning |
| --- | --- |
|`source`|`browser_gpu_manager`, not the launch preference or EGL probe|
|`status`|`gpu`, `gpu-mali`, `cpu-off`, `cpu-fallback`, `cpu-unavailable`, `renderer-unknown` or `busy`|
|`essential/hardware/feature_known/gpu_compositing_enabled`|Actual GPU manager/feature report used by native About/Appearance|
|`driver`|Normalized `mali-g52/mali/other/unknown`, never raw driver or page text|
|`session/generation/presentation_epoch`|Host session, supervisor child generation and presentation recovery epoch|
|`browser_pid/browser_birth/supervisor_pid/supervisor_birth`|Validated live producer and parent identities|
|`sequence/observed_us/age_us`|Decimal strings; device CLOCK_MONOTONIC microseconds, not UTC|
|`presented/context_lost`|Successful UI-presentation evidence and outstanding GPU-process loss|

This is the **last available GPU-manager observation**, not continuous GPU health,
WebGL/media acceptance, physical pixels or a frame-rate measurement. Age does
not become fresh merely because a caller polls again. Missing, malformed, wrong-
session, dead/reused-producer or stopping/exited evidence returns `null`; the
optional field never changes readiness or initiates CPU fallback.

## Producer, Reader And Lifetime

- `pen_window_renderer.cc` shares renderer classification with native settings.
  It publishes only after successful UI presentation and on meaningful GPU-info
  changes. Identical flags/epoch are deduplicated; there is no new periodic poll
  or per-frame file write.
- GPU-process loss marks the observation pending. A new presentation epoch must
  succeed before clearing loss; an older callback cannot clear a newer epoch.
  These recovery rules have host tests, not hardware fault-injection acceptance
  from the ordinary cases below.
- The sequenced IO runner writes private `browser-renderer`: `PNRS`, version1,
  fixed96-byte little-endian data. Producer/parent birth times are read off the
  UI thread. Publication uses private temporary-file/fsync/rename; a failed
  write attempts to remove stale evidence without altering `browser-ready`.
- `BrowserRendererStatus.cpp` requires owned0700/0600 paths, a bounded regular
  file, valid flags/version, current ready session, exact runtime executables,
  live births/parent/group, and unique matching session/workdir/generation argv.
  It rechecks identities/session before returning. This is not a public broker
  or adversarial-root security guarantee.
- Supervisor generations clear prior renderer evidence. MiniApp keeps it in the
  non-reactive lifecycle controller, not the fullscreen hole's page data, and
  logs only a sanitized tuple when that tuple changes. Stop/rotation invalidate
  the controller observation. Age updates do not cause per-poll log messages.

The C ABI has explicitly bounded byte access, with narrow Clang annotations in
the portable helpers; modern Window code uses `base::span`. Engine-wide checks
remain enabled. No framebuffer readback, compositor, swapchain, input mapping,
driver, decoder protocol or viewport policy is changed.

## Build And Artifact Binding

Local6-job/one-link build succeeds for the fixed Chromium revision and existing
50 patches. New production sources enter through the single overlay manifest;
the dependency gate still excludes Content Shell/web_test/test_support.

| Artifact | SHA256 |
| --- | --- |
|Raw Pen Browser|`2aef19323dde197af8702bd63d782c129490b1cd6d2ece66c62ba5ed1bbeb3a9`|
|JSAPI|`fa06c046b4c750d18bd448604b3da5fe5f066417c9ccf2b5105efc0ec74734a4`|
|Ordinary AMR|`8140debc7c3cfd7b1597feef3db214b06abb9abd6390e88ebd9bbf966382be23`|

The sealed AMR and receipts are under
`chromium-artifact-archives/renderer-evidence-ordinary-20261023-t`. Runtime uses
normal direct output/scoped Mali, existing-device-only GPU policy and official
MPP; no KO, disputed decoder, WPE, diagnostic HTML, `run.sh`, CDP, browser capture
endpoint, forced lifetime or WPE import is packaged.

The old default platform-stage is unqualified for current assembly and is
correctly refused. An isolated source/SDK/protocol rebuild reproduces the normal
backend exactly: `456f627ef121b45eb1b127aa02faec945266c2bee6d66293a3c093f7461fb1f9`.
No old receipt is hand-repaired. Of696 runtime payloads,691 are byte-identical;
only Pen Browser, pen_state, supervisor, the new notice manifest and the packaged
license metadata profile differ. The profile changes only the local BUILD.gn
fingerprint, with unchanged notice resolutions/routing/exceptions. Original
driver/material and dependency binaries remain unchanged. New actual-source GN
license discovery finds274 components/282 files; it is not complete legal,
patent, kernel-source or sandbox approval.

Full `npm test`, final native/observer/lifecycle cases, ARM64 ABI/dependency/
source/package checks and `npm run check` pass. CLI retains its optional cnpm
advisory. Actual producer/reader, atomic-file failures, malformed/short wire,
PID/birth/parent/exe/argv, duplicate generation, stale session, stopping, FIFO,
recovery epochs and output JSON are tested. GCC supplies host ASan/UBSan;
Clang separately checks the portable C boundary. This is not an entirely
sanitized Chromium build.

Delivery host-test log SHA256:
`09e599bc112da9249fd8c47e53cfd440e99d120eafb12a1613800b79f8a01ebd`.

## Awake Dual-SKU Ordinary Results

`ordinary_lifecycle_trial.py --renderer-evidence` now requires both an actual
browser receipt and its matching MiniApp `getBrowserStatus` log event. It joins
each to that round's live scoped Browser/supervisor identities; probe/maps alone
cannot satisfy this option. No CDP, screenshot, webpage or touch injection is
used in these fresh ordinary cases. Eight seeded offline tabs,32 navigation
rows, two Profiles, settings/history/bookmark remain exact after every Home.

| Observation | Y07 | Orange |
| --- | ---: | ---: |
|Presented sessions / normal Home exits|10 /10|10 /10|
|Actual browser/JSAPI status|`gpu`|`cpu-unavailable`|
|CLI-ready observations|1.359-1.888s|1.023-1.202s|
|Home observations|0.639-0.690s|0.512-0.696s|
|Warm host PSS+SwapPss / FD growth|0KiB /0|0KiB /0|

Y07 uses built-in Mali; Orange still has disabled GPU DT/no Mali node. No KO is
loaded, old ownership reused or stock module/kernel/DT changed. These blank
workloads/different devices are not matched CPU/GPU, heavy-page, media or latency
benchmarks. GPU evidence establishes enabled composition after a presented UI,
not all accelerated APIs.

Retained SDK bridge objects are340 to341 on Y07 and3 to4 on Orange, then stable
through each same-install trial. This does not resolve reinstall retention,
anonymous SDK allocation, callback quiescence or safe dlclose. Each final30s
passive wait observes no old session restarting.

## Failed Attempts And Display Admission

The first new-package s1 attempt receives real GPU/JSAPI evidence but fails Home;
its original failure and cleanup remain preserved. Old sealed-package t2 also
fails Home despite a successful CLI reply. Neither records display state at
entry, so their precise cause is **not retroactively proven**. Subsequent direct
reads find Y07 asleep (`bl_power=4`, brightness0).

The collector now checks the independently measured Y07/Orange backlight before
starts and Home. Asleep cases are refused rather than weakening the15s exit
deadline. Explicit `--wake-display` is admitted only for the measured Y07 serial:
it uses the existing verified short rk805 key helper, checks held-key/name/bits,
always releases, and does not write sysfs or change sleep settings. Accepted u1
starts asleep, performs exactly one two-event wake, then every round and Home
are awake; subsequent wake checks send zero events. Orange starts/remains awake
without key injection. Screen wake is deliberate, not restoration to sleep.

Separately, telemetry is moved out of reactive page data as architectural
hygiene; this is not proof it caused s1. A t0 observer failure misparses the
stock `start:\n{...}` reply; strict structured prefix/bare JSON handling now
rejects duplicate keys, trailers and non-integer results. Its failed result is
not counted as a browser pass. Other preflight/compiler/audit failures remain
separate from hardware acceptance.

Private evidence root: `/srv/wpe-build/chromium-pen/diagnostics/`.

| Accepted receipt | SHA256 |
| --- | --- |
|`renderer-evidence-y07-20261023-u1/receipt.json`|`8bd8a60f03605ddfe8a00434032d3aff8aaab3cee87e3d5f90304075f59f5d94`|
|`renderer-evidence-orange-20261023-u2/receipt.json`|`0addc02707d5e390257a70537c7fd7e8123811f5df435a34609c34ea6f06adf5`|

Independent v2 replay binds all20 packets/events/identities, actual source versions,
data/exit summaries and live cleanup. Its v1 omitted the intentionally changed
packaged metadata from its delta expectation; failure/source are retained and
v2 verifies that metadata's one-fingerprint-only change, not a wider allowance.
Final audit SHA256:
`8c95c112cf108144c70916364a0e2235695d04fb6536ec59132021a77f85e019`.

Both original MiniApp/boot identities, crash counters and taint0 remain; owned
processes/interpreters,8450/data/directories/forwards are absent, planes75/89/103
detached, MiniApp sole master, Y07 GPU suspended/utilisation0. WPE/data are intact.
Two verified602566276-byte expanded stages and259877141 duplicate-AMR bytes are
removed; source, SDK, sealed failures/candidates, rollback and evidence remain,
with root reserve above20GiB. Actual GPU-loss recovery, controlled restart
generations, media, wider UI/performance and public-release gates remain open.

## Orange Physical UI Regression

2026-10-23, continuation from `606e78a`, explicitly targeting AArch64 Orange
`MEB0400008900794`; Y07 receives read-only before/after checks, not gestures or
installation. Orange remains on stock5.10.160, boot `8dd91409-c40a-4cb9-93af-befdf8c4ea16`,
MiniApp2000/birth1295, crash counter1 and taint0. Its GPU DT is still disabled,
with no Mali node/modules. No unsafe legacy KO is retried, old boot ownership
reused or system kernel/DT/boot modified. This is explicitly **CPU-off UI
acceptance**, not Orange GPU acceptance or a new GPU performance comparison.

The same `2aef19323dde` engine,50 patches, JSAPI `fa06c046b4c7` and qualified
platform are reused without production behavior changes. A fresh diagnostic
package selects GPU off, auto keyboard, configured touch, owned capture/CDP and
a600s deadline, with device-loopback fixtures and no WPE-data import. It uses
the GPU-capable runtime, not a newly qualified CPU-clean distribution. Native
supervisor remains in use; no WPE, KO, disputed decoder or `run.sh` is packaged.

Archive: `chromium-artifact-archives/renderer-evidence-orange-ui-20261023-w/`.
AMR SHA256:
`673756a935d6164feafa6c8cc4798601624c908a5c443d8b50527070461b49a9`.

`miniapp_rotation_trial.py --capture-tool <qualified ELF>` now verifies the helper
against the AMR-bound platform manifest before ADB access, then checks its
device-side transport hash. The legacy default is also verified before any
mutation; an obsolete staging tool is no longer silently accepted. This batch
uses capture `7a2c25fa756e` from the isolated r3 platform build, not the stale
default staging directory. Mismatch, manifest-binding and symlink cases pass.

All four directions are selected through the real overflow menu/exit72 path:

| Relative mode | Panel | Output/touch | Toolbar | Presented-ready observation |
| --- | --- | ---: | ---: | ---: |
|native|960x266|270|44|1.119s|
|rotate90|266x960|0|80|1.242s|
|rotate180|960x266|90|44|1.555s|
|rotate270|266x960|180|80|1.277s|

Every direction passes trusted corner clicks, two-contact replay, exact retained
DRM marker checks, unstretched raster-circle checks and viewport space below the
toolbar. Portrait checks cover eight logical tabs, first/middle/last positioning,
close/new/limit handling and menu replacement. Landscape and portrait exercise
internal panels, themes/languages, fixed header seams and real interrupted menu
paging without leaking clicks to the webpage. These sequential observations
are not startup, scrolling, optical tearing or sustained-performance benchmarks.

An independent native-session observer joins the actual96-byte browser packet,
MiniApp JSAPI event and PID/birth-checked maps. Chromium reports
`gpu_compositing=disabled_software`; the validated packet is `cpu-off`, and
Browser/Renderer/GPU/utility/zygote/Weston maps contain no Mali or private-video
library. A GPU service process alone is not GPU-acceleration evidence.

Full `npm test`, focused geometry/cleanup tests and `npm run check` pass; CLI
retains its optional cnpm advisory. Host-test log SHA256:
`73b795f54395126ec37e7d459c91bcefd995506a1ca658c5a4cb63db513872fe`.
An initial w1 invocation combines mutually exclusive actor flags and is rejected
before device access; w2 removes the redundant flag and completes the matrix.
Its failure log remains separate rather than counted as hardware acceptance.

Private evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Record | SHA256 |
| --- | --- |
|`renderer-evidence-orange-ui-20261023-w2/receipt.json`|`877709e5d4f9ea275731a6684c746b9565c1e7e7ad0607b3111421ae519c5e76`|
|`orange-renderer-ui-observation-20261023-w.json`|`dda8e96bfbbc6b9fbe32640892868ba711a06da99d6f31e31f64b4cbd7687518`|
|`orange-renderer-ui-replay-20261023-w.json`|`37f88d836d026bc4cd232d1b8a94ea26b1eeea7d52eb2a64c93d1016803d8240`|
|`orange-renderer-ui-after-20261023-w.json`|`3392eeebba75753a8c3820ac3a4c25467f3f72a09776d5392249758dafe7a95c`|

Independent replay binds artifacts, collector/helper sources, actual packets,
pixels and menu results. Final live reads preserve both devices' boot/MiniApp,
modules, cfg, crash counter and taint; no owned process,8450 installation/data,
temporary device directory or forward remains. MiniApp stays DRM master and
planes75/89/103 are detached. Orange's pre-existing nonmaster PenChat client is
preserved, not forcibly closed or labelled a browser leak. WPE/data remain intact.

After hashing every expanded runtime/library against the sealed AMR, only this
batch's duplicate stages/temporary AMR are removed:732504956 logical bytes.
Source, SDK, canonical runtime, archive, rollback and evidence remain, with root
reserve above20GiB. This does not close GPU enablement/teardown, IME, media,
sustained performance or public-security gates; the full adaptation goal stays
active.

## Y07 Controlled GPU Restart Generations

2026-10-23, continuation from `6280b3a`. This closes the ordinary-renderer
evidence's **controlled73 restart** gap on Y07, not the independent GPU-process
crash/recovery or performance gates. Production Chromium, GPU policy, driver,
memory/media behavior and WPE8449 are unchanged.

Only AArch64 Y07 `7G12000010905426` receives the fresh8450 installation, local
data fixture and trusted settings gestures. Orange receives read-only audit
queries. Both original boot/MiniApp identities and taint0 remain. Y07 uses its
built-in Mali node; no KO load/unload, kernel/DT/boot change, public webpage,
paid game, camera or microphone operation occurs.

The test archive reuses raw engine `2aef19323dde`,50 patches, JSAPI `fa06c046b4c7`
and the qualified r3 platform/capture helper. It explicitly enables diagnostic
CDP/capture, configured touch, GPU auto, auto keyboard and a600s deadline; it
does not import WPE data. The legacy `gpu-private` CLI label is not blanket
private-only licensing for the authorized Mali binary, nor public release
approval for this diagnostic/no-sandbox artifact.

Archive: `chromium-artifact-archives/renderer-gpu-restart-20261023-x/`.
AMR SHA256:
`d88cf2e0ca062fd0e0e11008206be158345eabc3ff86c5d360803cd082e106ea`.

The physical Appearance switch produces one host session with three generations:

| Generation | Actual browser/JSAPI status | Actual composition | Completed exit |
| --- | --- | --- | --- |
|1|`gpu`|Enabled, scoped Mali, advancing WebGL and retained shader pixels|73, presented/released|
|2|`cpu-off`|`disabled_software`, no Mali/private-video maps|73, presented/released|
|3|`gpu`|Enabled, scoped Mali, advancing WebGL and retained shader pixels|Home143, orderly storage/release|

The supervisor PID/birth remains fixed; each Browser and Weston PID/birth changes.
All three actual96-byte records match live actors and real MiniApp JSAPI events,
with generation1/2/3 and fresh epoch1 in each new Browser. Both GPU phases have
verified Mali WebGL frame counters and the owned24px canvas color in retained
DRM pixels, not just loaded libraries. The fixture uses no page-value setter.

Three logical tabs/navigation, active URL, Profile and bookmark survive each
restart, even with normal startup tab restoration disabled. Persistent Cookie,
LocalStorage and IndexedDB retain the trusted `base` marker. Meta/gpu-mode reflect
off then auto. These are source-bound assertions against real SQLite and webpage
queries, not data imported from the WPE user profile. The4.410/5.688s recorded
steps include observer, maps, database and WebGL checks; they are not startup or
input-latency benchmarks.

The collector now verifies its capture ELF before mutation/after transport,
checks measured display state before start/Home and can conditionally use the
verified Y07 wake helper. This case is already awake throughout: **zero key
events**, no sleep-setting/sysfs changes. Renderer collection rereads sequences
while awaiting the real observer event; it never invents a log acknowledgement.
Wrong session/generation/birth and absent acknowledgements are rejected. Unit
tests execute the actual collector closure across a changing sequence; additional
marker cases reject missing, channel-swapped and wrong-geometry pixels.

Full `npm test` passes; final focused tests cover five restart/collector and six
preflight cases after the final collector additions. `npm run check` exits0 with
the existing optional cnpm advisory. Full/focused log SHA256 respectively:
`f6ee1a95b92db5174682ce5b89f4117c15169bf8f7b697580a459d6348c0f893`,
`d61fa8a426c805cc7d17552cfe4c0ad5112507ea74143df0211f9442d2759363`.

Private evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Record | SHA256 |
| --- | --- |
|`renderer-gpu-restart-y07-20261023-x1/receipt.json`|`697aba372db98606103cd103bc3fbd7615d409f58c0e5de1e8910e41f930fad1`|
|`renderer-gpu-restart-replay-20261023-x.json`|`6e2c51546ed5268bf7d26d9b25f8587c7cc829abccdb3f0d065effc01c8588cb`|
|`renderer-gpu-restart-after-20261023-x.json`|`99a9001ac3d798598c66898f4e0220f597b747e240227c880da1fbecaba9f814`|

Independent replay binds artifacts/source hashes, packets, actor transitions,
feature/maps, actual retained pixels, site state and terminal generations. Final
live audits find no owned process,8450/data, temporary directory or forward;
planes75/89/103 are detached. Y07 GPU is suspended/utilisation0. Both MiniApps,
boot, system cfg, modules and crash counters are unchanged; WPE/data are intact.
The sealed archive and evidence remain while only byte-verified generated stage
duplicates are pruned. GPU-process loss, Orange GPU enablement/teardown, media,
broader IME, sustained performance and public-release acceptance remain open.

The subsequent [GPU-process recovery batch](CHROMIUM_GPU_PROCESS_RECOVERY_STATUS.md)
now verifies one actual Y07 GPU-service crash, the lost/recovered epoch2 records,
unchanged Browser/Weston/page and restored WebGL/input/retained shader pixels.
It is separate from the controlled73 switch above and does not close media,
kernel-fault, repeated-fault, performance or second-SKU GPU gates.

## Bounded Publication Recovery, 2026-10-25

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/renderer-publish-20261025-df`.
Baseline is `7059ead`. A real Window-method/file-writer test injects one Ready
file fsync error: the old code leaves0 Ready bytes,96 renderer bytes and no
retry (`baseline-red.json`, child exit5). With no later GPU event, the static
page cannot publish readiness. The initial fixture's missing-include compile
failure is separate and is not used as this reproduction.

The final producer uses one sequenced IO task with **independent** Ready and
renderer results. Ready still means successful native UI presentation; optional
renderer IO cannot block it. Failed publication has three additional retries
after100/250/1000ms, using current flags rather than a captured stale state.
There is no idle/per-frame poll and retry does not rebuild panels or resize
WebContents. Latest-success deduplication stops the timer. Older sequence/epoch,
closing, exiting and destroyed-target callbacks cannot start new work.

If initial Ready publication never succeeds, bounded failure exits76 as a storage
error; it is not a GPU-startup CPU retry. If Ready succeeds but renderer metadata
remains unavailable, stale evidence is removed and the page stays usable. Future
GPU events may recover that optional observation; no continuous IO retry or
automatic GPU downgrade is introduced. The96-byte wire and JSAPI remain stable.

`candidate-release.json` executes20 production-method/real-writer cases under
ASan/UBSan: CPU/GPU classifications, static retries, file and post-rename-directory
fsync errors, bounded permanent errors, optional metadata, task-post rejection,
late/stale replies, old presentation epochs and target teardown. Scheduling,
Views and GPU queries are explicit fixtures, not hardware or whole-engine
sanitizer acceptance. An intermediate implementation incorrectly coupled Ready
to optional metadata; `optional-evidence-red.json` and its replay exit6 prove
that regression. It is corrected, not waived. Its8ace engine/source/AMR remain
retained as an **unpromoted** intermediate, not the final acceptance build.

Final raw engine SHA256:
`8095af39e369fc7b4ba63930bf3d14d570ec0d5431f7b46e89bf68e04c863d6e`.
Runtime is `pen-m150-8095af39e369-cb13915a4bab03e3`; final ordinary AMR is
`packages-final/miniapp-ymr91kjf/8001779591038450.1_0_0.amr`, SHA256
`ef38bf77bdd8c019ca8eccf5bfba9005378a0459b97c0219075b2290b0eca7fc`.
Only Window header/renderer source changes in the engine. Payload comparison
against the7059 candidate changes only Pen Browser and its notice manifest;
Mali, MPP, platform, supervisor and JSAPI bytes stay unchanged. Local6-job/one-link
build,55-patch/dependency replay, production GN graph, ABI/closure, source-bound
274-component/282-file notices, runtime and AMR checks pass. `npm-test-final.log`
passes the whole suite; `npm run check` keeps its existing optional warnings.
After removing a redundant fixture reset, all20 focused cases pass again;
the production source/binary remain the exact full-suite build.

Final `orange-final` and `y02-final` each pass ten native-layout ordinary
frame/Home cycles: actual `cpu-unavailable`, exact seeded eight tabs/stacks and
metadata, orderly storage shutdown and10+20s passive no-restart waits. Both
post-warm host PSS+SwapPss/FD growth values are0. All20 actual packets match
source-bound MiniApp/session/process observations. These are not cold-start,
physical launcher-button, GPU, performance or injected-device-IO-fault results.
The intermediate `orange-ordinary`/`y02-ordinary` results remain separately named.

Y02 preparation reuses the verified short power-key helper. The intermediate
trial wakes from sleep and restores it; final preparation finds it already awake
and sends zero key events, so cleanup does not force a sleep transition. Both
boots/MiniApps/crash counters/taint0 remain; owned processes, helpers, app8450,
planes and forwards are released. No module, WPE data or user Profile changes.
Y07 is offline. Mali/PM, sustained media/performance, complete IME and public
security/licensing gates remain unaccepted; the full adaptation goal stays active.

Disk handling retains verified full raw-engine/source/manifests and compressed
runtime rollbacks before retiring obsolete expanded caches. Original9ab CPU/GPU
caches free540442344 bytes; the unpromoted8ace cache frees292073307 bytes. Their
files, modes and inventory match sealed manifests/archives before removal.
Sources, SDK, WPE and rollback AMRs remain; build-disk reserve stays above20GiB.
Both intermediate/final package-stage copies are pruned only after sealed-AMR
comparison, retaining their archives and failed/successful evidence.
