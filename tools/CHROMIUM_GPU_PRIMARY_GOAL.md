# GPU-Primary Chromium Adaptation Goal

## Immediate GPU-Only Phase, 2026-10-30

The user's latest instruction supersedes the execution order below: first
complete the stock-kernel GPU driver/browser qualification on Orange and Y02.
The new active goal and its per-device gates, reversible crash permission and
non-permanent-system boundaries are recorded in
[Orange/Y02 GPU completion](CHROMIUM_ORANGE_Y02_GPU_GOAL.md).
MPP encoder, capture and other browser work below remain preserved backlog,
not competing immediate tasks. Continue delegated implementation and independent
review. Do not mark this phase complete from CPU fallback or component tests.

## Reset Execution Target, 2026-10-29, After a97b7a6

This is the authoritative execution target. Earlier sections retain evidence,
not competing work orders. The existing full-adaptation goal remains active;
do not mark it complete or discard unfinished changes to create another goal.

**Deliverable:** a usable GPU-primary Chromium browser on stock Linux Orange,
Y02 and Y07, with complete UI, MiniApp integration, input, capture, media and
reproducible legally qualified delivery. Preserve WPE rollback and all user
data. A successful build, source test or native probe is not browser acceptance.

### Priority And Exit Gates

1. **Finish stock-kernel GPU acceptance, not just node detection.** Orange/Y02
   already have owned KO loading, actual scoped Mali browser composition and
   normal resource-return evidence. Reuse it while inputs remain identical;
   absence of `/dev/mali0` outside an owned session is not a reason to skip
   kernel adaptation. Finish active-browser/media fault recovery, suspend,
   endurance and post-exit power/resource checks. Preserve Y07's system-owned
   driver; no forced loading, foreign-module removal or system-kernel changes.
2. **Deliver end-to-end browser behavior.** Qualify production Views menus and
   every setting, Profile/Guest isolation and persistence, cooperative Weston
   plus MiniApp hole, control-center/Home arbitration, four directions,
   multitouch, toolbar gesture and native cross-frame IME with both keyboard
   backends. Missing selection/composition SDK support must remain explicit,
   not simulated by a webpage value setter or silently removed from scope.
3. **Complete capture and hardware media.** Use the supplied non-Android kernel
   and Camera/recorder references for permission-controlled camera/microphone,
   system volume, official MPP H.264 encoding/decoding, HEVC Main8 decoding and
   independent-peer WebRTC send/receive/DataChannel. RK3562 HEVC encoding is
   unsupported in the pinned MPP profile: do not advertise it without contrary
   hardware evidence. Isolated codec results do not qualify browser encoding.
4. **Qualify performance and delivery.** Compare CPU/GPU on matched local
   workloads; check scrolling, memory, frame/interaction latency and repeated
   exit/reentry. Bind preferred sources, patches, toolchain, configuration,
   dependencies, ELF and AMR hashes. Supply corresponding GPLv2 sources and
   actual Mali authorization/notices. GPU-primary does not mean private-only;
   development no-sandbox permission does not qualify public release.

### Immediate Work And Checkpoints

- The [idle-helper/client integration](../chromium/mpp-driver-patches/README.md#idle-client-controls-2026-10-29)
  now passes actual-source/sanitizer and separate ARM64 object checks. Keep
  initial reset, normal domain-PM, task/IRQ/DMA/RCB, binding lifetime and ABI
  admission open; do not load its aggregate. This is media-enablement work,
  not GPU acceptance, and must not become a prerequisite for unrelated work.
- The [Y02 normal-runtime GPU-process-loss trial](CHROMIUM_GPU_BROWSER_PROCESS_LOSS_STATUS.md)
  now passes real browser/renderer observations, unchanged Browser/session/
  Weston/owner, a replacement GPU child, continuing WebGL, retained DRM pixels,
  input and orderly owned return. Do not repeat it unchanged. Advance active
  media recovery and separately qualified diagnostic kernel-fault/browser
  admission; process-loss recovery is not kernel-fatal or all-SKU acceptance.
- Delegate disjoint work when useful, as requested: the main agent integrates
  and qualifies artifacts, one worker develops the browser recovery harness,
  and a separate reviewer checks ownership/build boundaries. Review and test
  each worker's changes; do not let agents race over shared files or devices.
- After each bounded batch, update the whole-browser acceptance matrix and
  choose the next unpassed end-to-end gate. Do not grow an indefinite chain of
  helper-only tests or repeat unchanged successful checks as progress.
- Prefer existing admitted GPU/browser artifacts for unrelated UI/input tests.
  An unresolved experimental encoder must not block all independent browser
  work. Change one relevant subsystem at a time and keep rollback possible.
- Current ADB inventory: Y07 `7G12000010905426` and Y02 `MEA2300009007113`
  online; Orange `MEB0400008900794` offline. Recheck identity, architecture,
  boot and ownership before each hardware run. Offline results remain pending.

### Non-Negotiable Boundaries

Use explicit serials from `ADB_DEVICE_MATRIX.md`; no phones or ARMv7 installs.
Do not modify kernel/boot/persistent DT, overwrite occupied app8450 or WPE8449
data, suspend MiniApp to fake integration, or consume cloud-game/Douyin time.
Use native supervision, not production `run.sh`. Build under `/srv/wpe-build`
with compile6/link1, disk headroom and no duplicate build. Preserve unrelated
changes. Each batch records tests, actual per-device evidence, limitations and
owned-resource cleanup in an independent commit. The full goal completes only
after mandatory acceptance; hardware/API limitations must be reported rather
than reclassified as success.

## Previous Execution Target, 2026-10-29

This section is the latest execution order. Earlier checkpoints below remain
historical evidence, not instructions to repeat completed work. The goal tool
still holds the unfinished full-adaptation goal: it cannot replace an active
objective. Do not mark that objective complete merely to reset it.

**Outcome:** deliver a usable GPU-primary Chromium browser on stock Linux
Orange, Y02 and Y07, preserving WPE rollback and user data. Browser behavior,
media, performance, resource return and reproducible lawful delivery all count;
compilation and native probes alone do not complete adaptation.

### Immediate Batch

The reset/rate backend closes at `d9745d5`. Its vendor PMU fatal path is
confirmed by supplied source and retained Y02 Image, not by crashing a device.
The new independent bounded-idle component passes63 whole-source scenarios,
13 mutations and matching ARM64 compile/import checks. Full source-enabled
`npm test`/`npm run check` pass; exact receipts/skips/advisories are in the MPP
source guide. It is not linked or wired into the encoder or browser: the
existing encoder fallback still calls the vendor provider.

Advance **client/factory integration without flattening the independently
pinned helper into the client**, then initial powered reset activation, normal
domain-PM/clock/rate/rail ownership, task/IRQ/fault/DMA/RCB and request bounds,
and actual quarantine/close recovery. The component's PM lease/idle-bit retry
does not prove any of those external lifetimes or physical DMA quiescence.
Do not repeat unchanged helper tests or trigger the fatal provider as their
replacement. Orange is offline; Y02/Y07 have read-only identity/domain values,
not new encoder-driver or browser acceptance. Keep the full GPU/browser scope.

This is an aggregate-only candidate, not a loadable or admitted KO. Reset
activation, provider/IRQ/DMA lifetime, stock ABI, temporary device ownership
and encoder-service routing must be resolved before hardware jobs. Do not
rename an object to a KO or import private kernel addresses. Preserve unrelated
working-tree changes, including the production embedder status and local files.

### Ordered Remaining Work

1. **Actual browser media and capture.** Advance official MPP H.264 encoding
   and decoding, HEVC Main8 decoding, camera, microphone, system volume and
   permission/revocation behavior. Use the supplied Linux kernel plus Camera
   and recorder projects. Verify local independent-peer WebRTC audio, video
   and DataChannel; do not substitute a codec probe or software loopback for
   browser hardware encoding. The pinned RK3562 MPP profile excludes HEVC
   encoding: investigate/document capability, never advertise absent hardware.
   Y02's zero ICE candidates and loopback-only network remain an unresolved
   connection boundary; repeat only after a relevant input/control changes.
2. **Complete UI/platform/input acceptance.** Verify every production Views
   menu and setting, Profile/Guest isolation, migration and tab persistence;
   cooperative Weston/fullscreen hole without suspending MiniApp; four
   directions, configured touch, multitouch, toolbar gesture, control-center
   and Home arbitration. Verify native iframe IME with textarea/global. Missing
   selection/composition SDK capabilities remain explicit limitations.
3. **GPU lifecycle and performance.** Reuse current normal stock-GPU evidence;
   do not wait for a permanently present Orange/Y02 Mali node or rerun unchanged
   probes. Finish active-browser/media fault recovery, suspend/resume,
   endurance, matched CPU/GPU performance and post-exit resource/power checks.
   Never reset or replace Y07's system-owned GPU to simulate owned-driver tests.
4. **Reproducible GPU-primary delivery.** Bind source, overlay, patches,
   toolchain, configuration, dependencies, ELF and AMR hashes. Deliver exact
   GPLv2 kernel/module sources and instructions, licensed Mali provenance and
   unchanged notices. GPU is not automatically private-only; actual license
   and security gates still decide public release. Development no-sandbox
   permission is not public-release approval.

### Acceptance Discipline

Use `ADB_DEVICE_MATRIX.md` and explicit `adb -s` for each authorized online pen;
mark offline/unsupported cases pending. No phones, forced ABI loading, stock
kernel/boot/persistent-DT modification, foreign module removal, user-data
replacement, MiniApp suspension, paid games or Douyin pressure runs. Preserve
occupied app8450 data and WPE8449. Use the native supervisor, not production
`run.sh`. Build locally under `/srv/wpe-build`, default compile6/link1, without
duplicate builds or exhausting disk.

Each batch closes a named gap with independent commits, actual implementation
tests, artifact identity and per-device evidence. Keep implementation, build,
hardware, performance and release acceptance separate. Clean only resources
owned by the test and verify process/plane/module return. Do not claim full
completion until every mandatory gate passes or an unresolved hardware/API
limitation is explicitly reported rather than silently removed from scope.

## Earlier Execution Contract, 2026-10-29

This is the current execution contract. It supersedes older next-step lists,
not their evidence or unfinished requirements. Continue the existing active
goal; do not mark it complete just to replace it. Preserve pending source work,
unrelated changes, rollback artifacts and all user data.

**Deliverable:** a usable GPU-primary Chromium browser on stock Orange, Y02 and
Y07, with complete browser UI, MiniApp integration, input, capture, media and
reproducible lawful GPU distribution. CPU fallback and WPE rollback remain
available. Native probes and successful builds are prerequisites, not browser
acceptance.

### Ordered Milestones

1. **Normal-reset batch closed at `c2b1fd6`.** Complete test/check sessions are
   reaped, results recorded and diagnostics independently committed. Preserve
   Orange/Y02 evidence; do not repeat unchanged probes or rebuild identical
   modules for progress.
2. **Finish GPU failure and ownership acceptance.** Provide a source-bound,
   observable distinction between failed reset and completed retirement. Test
   bounded faults against the real lifetime implementation before hardware
   trials, then validate browser/Viz recovery, active-context suspend/resume,
   endurance and resource/power return. Never release an unretired DMA owner
   or reset/unload Y07's stock driver to imitate an owned-driver test.
3. **Complete browser/platform/input acceptance.** Verify production Views UI,
   every setting, Profile/Guest/data isolation, cooperative Weston/hole output,
   four directions, multi-touch/toolbar gestures, system-control-center/Home
   arbitration and both keyboard backends. Native iframe focus must work;
   unavailable selection/composition SDK capabilities stay explicit limitations.
4. **Complete capture and media.** Use the supplied non-Android kernel plus
   `/home/ls-jl/dictpen/miniapp-projects/Camera` and
   `/home/ls-jl/dictpen/miniapp-projects/recorder`. Validate browser camera,
   microphone, system volume, official MPP H.264/H.265 Main8 encode/decode and
   local WebRTC send/receive with actual continuous media, not probe results.
5. **Qualify performance and lifecycle per SKU.** Compare CPU/GPU on the same
   local workloads, record memory and frame/interaction latency, test repeated
   startup/Home/rotation/Profile changes and check post-exit heat/resource
   ownership. Test each online authorized serial independently; offline or
   hardware-limited cases remain pending. Do not consume cloud-game time or
   resume Douyin stress testing.
6. **Produce the GPU-primary delivery.** Bind source revisions, overlays,
   patches, toolchain, configurations, dependencies, ELF and package hashes.
   Supply corresponding GPLv2 kernel sources and build instructions plus the
   actual Mali userspace authorization/notices. GPU is not automatically
   private-only; public release still requires license and security gates.
   Development no-sandbox permission is not public-release approval.

### Execution And Completion Rules

Use the supplied stock non-Android Linux source at
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`;
do not replace the system kernel, boot or persistent DT. No forced ABI loads,
foreign-resource removal, user-data overwrite or MiniApp suspension as a
substitute for integration. Use native supervision, not production `run.sh`.
Build locally under `/srv/wpe-build`, default compile6/link1, with verified
inputs and disk headroom; never duplicate an active build.

Each batch must close a named remaining acceptance gap and record source
changes, actual tests, artifact identity, per-device results, cleanup and
remaining limitations. Reuse valid evidence unless inputs changed. Keep
fault/lifetime, performance, media and unrelated cleanup changes separate.
Do not silently narrow this goal to driver experiments. All mandatory gates
must pass, or be explicitly reported as unresolved; compilation, component
tests or one successful device never complete the whole adaptation.

The [read-only retirement-status follow-up](CHROMIUM_GPU_RESET_STATUS.md)
now passes actual worker/getter sanitizer and ARM64 code/binding tests. It is
not loaded or a new admitted cohort. Advance the separately gated bounded
fault, matching source delivery/admission and actual browser recovery; do not
repeat this status-only compile as their replacement.

The [one-shot diagnostic-fault follow-up](CHROMIUM_GPU_RESET_FAULT_STATUS.md)
now executes the real source gate/worker/init paths under sanitizers and passes
ARM64 negative controls, including rejection of an initially unsealed arm.
It is still aggregate-only. Advance matching diagnostic cohort/source/owner
qualification and actual fault/browser recovery; do not load it through the
existing production profile or repeat these source controls as hardware proof.

The [diagnostic cohort/source follow-up](CHROMIUM_GPU_FAULT_COHORT_STATUS.md)
now links that explicit profile and independently reproduces all three KOs from
its complete source archive. Production admission remains unchanged. Advance a
separately pinned diagnostic native owner, fresh live admission and actual
client/fault retirement; do not repeat the completed link/export as device
acceptance or replace the normal runtime with a diagnostic package.

## Normal Reset Checkpoint, 2026-10-29

The [retained EGL context batch](CHROMIUM_GPU_RESET_CONTEXT_STATUS.md) now uses
the existing synchronous debugfs reset interface without a new KO. Orange/Y02
each pass three reset returns, advancing disjoint counters and new shader pixels
with one retained context/program/VBO, then complete owned return. This closes
a necessary normal-reset baseline, not fatal injection or browser/Viz/media
recovery. Advance the failed-but-retired observable boundary and controlled
fault tests; do not use this normal case as their replacement.

## Execution Checkpoint, fce8bb5

The subsequent [idle bound-driver deep-sleep batch](CHROMIUM_GPU_DEEP_SLEEP_STATUS.md)
now records an actual RTC-armed `mem_sleep=deep`, `pm_test=none` cycle on Orange
and Y02, distinct from callback-only tests. Both retain their module/owner
identities, recover real Mali rendering and return owned resources. Advance
fatal recovery, active-browser/context continuity and endurance; do not repeat
the unchanged idle cycle as a substitute for those requirements.

The complete goal remains active. The reset-retired cohort now has matching
preferred sources and an independent byte-identical rebuild, explicit native
admission and actual four-direction Mali/browser/owned-return results on Orange
and Y02. Y07's borrowed-stock component case passes without replacing its driver
or occupied app. See [current cohort evidence](CHROMIUM_MALI_RESET_OWNER_STATUS.md).

Advance bound-driver PM and fault/endurance work, not another unchanged normal
probe. The [PM devices-test follow-up](CHROMIUM_GPU_BOUND_PM_STATUS.md) records
actual suspend/resume callbacks with the driver bound, including USB transport
failure controls. It is deliberately not physical deep-sleep or full browser
suspend acceptance. The older execution-order notes below retain their original
checkpoint scope and must not be mistaken for current missing build work.

## Current Goal Reset, 2026-10-28

This section supersedes the execution order below, not the unfinished scope.
The tracked goal stays active. Do not mark it complete to create a replacement;
preserve the existing branch, pending changes, failures and rollback artifacts.

**Outcome:** deliver the complete GPU-primary Chromium browser on stock Orange,
Y02 and Y07, with working CPU fallback and retained WPE/user-data rollback.
GPU kernel adaptation, actual browser behavior and legal source delivery are
mandatory. Neither a successful probe nor compilation completes this goal.

### Immediate Next Batch

Current committed checkpoint: `4b504db` (driver baseline `f432f94`) on
`refactor/gpu-render-cleanup`.
The [fatal PM drain batch](CHROMIUM_MALI_PM_DRAIN_STATUS.md) passes its
actual-source sanitizer and pinned ARM64 object checks. Its aggregate remains
source-only: it is not the older admitted runtime and has not been loaded.

1. Close devfreq's separate lifetime boundary before returning the final reset
   references. Audit callback/profile storage, queued suspend/resume, failed
   initialization and delayed device release. A failed core operation can still
   acquire or consume a suspend reference; do not retry blindly or consume a
   foreign reference. Join producers and remove callbacks before their backing
   Mali storage or module text can disappear. Fix failed runtime resume publishing
   success and workqueue publication before initialization. First reproduce the
   failures in actual production methods, then implement and test the fix.
2. Complete fatal retirement after context, counters, PM and devfreq drains.
   Return only the reset-owned active lease and module pin, in proven order;
   preserve foreign owners. Publish failed-but-retired permission separately
   from successful reset. An indefinite reference hold is not successful cleanup,
   but clearing a field is not an owner's real return either.
3. Link a matching helper/factory/Mali cohort only after those source gates pass.
   Bind the source kit, configuration, toolchain, imports and all KO hashes to
   that cohort. Update native-supervisor admission explicitly; never relabel the
   old package or its source kit as the new candidate.
4. On each online authorized SKU, verify actual GPU/browser use, normal Home
   return, sleep/wake and bounded fault cleanup. Check processes, DRM ownership,
   module references and physical GPU power after exit, including the reported
   residual heating. Preserve Y07's stock driver and occupied app data. Record
   offline devices and untested fault paths as pending, not passed.

The [devfreq publication follow-up](CHROMIUM_MALI_DEVFREQ_PUBLICATION_STATUS.md)
now fixes work publication, empty-queue term and failed runtime resume in actual
source and ARM64 checks. Advance independent registration/callback lifetime and
real suspend-reference accounting; these remain unfinished. No new driver was
loaded and the old runtime/source kit is not replaced by that aggregate.

The [independent devfreq helper owner](CHROMIUM_MALI_DEVFREQ_OWNER_STATUS.md) now
owns core-visible profile/table/governor data and closes client callbacks, with
source/ARM64 tests and a new helper build. It was helper-only at `8b5abe9`;
do not deploy that helper alone as a completed driver fix. The
[actual-client follow-up](CHROMIUM_MALI_DEVFREQ_CLIENT_STATUS.md) now connects
init/unwind/term and corrects the real descending OPP contract. Advance fatal
queue/governor drain and suspend-reference accounting before final reset return
and matched runtime admission; neither new artifact has been loaded.

The [owned reference/queue follow-up](CHROMIUM_MALI_DEVFREQ_REFS_STATUS.md) now
tracks actual core count changes, rejects failed/closed retries and returns an
owned suspend only after client callbacks close. Whole init/term/fatal lifetime
serialization, coordinator wiring and final reset PM/module return remain the
next gates. Orange has reconnected; all three are read-only inventoried, not
new-candidate hardware acceptance. Do not repeat finished count tests instead
of completing that lifecycle boundary.

This batch is complete only with reproducible artifacts and version-bound
device evidence, not another unchanged probe or host-only test report. It is
one milestone of the full browser goal, not permission to drop UI/input/media
or lawful-delivery work. No new KO is authorized solely by this document.

The earlier diagnostic/screen-cycle tasks have the
[typed-input/release follow-up](CHROMIUM_STOCK_GPU_LIFECYCLE_STATUS.md):
the actual injector test fails before size restoration and passes afterward;
one then three consecutive normal-input Y02 display cycles pass with zero
extra touch records and complete owned return. Preserve the earlier failure
controls. Advance the remaining lifecycle and per-SKU/media/source gates rather than
repeating this corrected test as substitute for bound-driver suspend or faults.

The [matching stock-source follow-up](CHROMIUM_STOCK_GPU_SOURCE_STATUS.md) now
exports the actual26-patch driver and v4 helpers with complete fixed base
objects. An isolated archive-based rebuild reproduces all three runtime KO
hashes. This replaces neither the pending fault/suspend work nor actual public
source delivery: the kit is local, binary/public gates remain false, and the
older managed-kernel companion is not relabeled as the stock module's source.

The [counter-terminal candidate](CHROMIUM_MALI_COUNTER_TERMINAL_STATUS.md) now
returns the failed reset's completed counter-disable reference without hardware
restart, rejects late acquisition/dumps and passes real-source/ARM64 checks.
It is not loaded: global PM/module, protected/adaptor references and full
context/fence/storage retirement remain pending. Advance that coordinated
return and actual fault acceptance; do not call this counter-only step complete
GPU recovery or rebuild it unchanged instead of closing those owners.

### Remaining Milestones

- **Per-SKU platform/GPU:** test each online authorized serial independently;
  verify actual scoped Mali composition, cooperative hole output, four
  directions, touch and control-center/Home arbitration. Preserve Y07's stock
  driver and occupied test-app data; pending package replacement requires the
  unresolved user decision. Offline devices remain pending, not passed.
- **Complete browser/input:** finish functional Views menus/settings, Profile,
  tabs/history/bookmarks/Cookie isolation and safe migration; verify native
  iframe focus and textarea/global keyboard paths. Record unavailable native
  selection/composition SDK capability explicitly.
- **Media/capture:** use the supplied non-Android kernel plus
  `/home/ls-jl/dictpen/miniapp-projects/Camera` and
  `/home/ls-jl/dictpen/miniapp-projects/recorder`; verify permissions, system
  volume, camera/microphone, official MPP H.264/H.265 Main8 encode/decode and
  actual browser WebRTC send/receive. Do not substitute native probes.
- **Reproducible lawful delivery:** ship exact corresponding GPLv2 module
  sources/patches/configuration/build instructions and applicable Mali userspace
  authorization/notices, source/dependency/ELF manifests and tested packages.
  GPU is the main development variant; publication depends on actual license
  conditions and safety gates, not an automatic private-only assumption.

### Boundaries And Completion

No system kernel, boot or persistent DT replacement; no forced ABI loads,
foreign-module removal, MiniApp suspension or WPE/user-data overwrite.
Use native supervision, not production `run.sh`. Build locally under
`/srv/wpe-build` with default6 compile/link1 and verified reusable inputs.
Use explicit serials in `ADB_DEVICE_MATRIX.md`; do not operate phones/ARMv7.
Do not consume paid cloud-game time or restart Douyin pressure tests.

Each batch needs scoped changes, actual-implementation tests, artifact identity,
per-device results and owned-resource cleanup. Separate source/build success,
hardware behavior, performance and release approval. Keep JIT/Wasm/isolation
and refresh configuration; no automatic runtime CPU switch to hide GPU faults.
Development no-sandbox permission is not public-release security acceptance.
The goal is complete only when mandatory adaptation and delivery gates pass;
unavailable hardware/SDK and untested behavior must remain clearly pending.

## Previous Goal Reset, 2026-10-28 (After Stock KO Link)

This retained contract records earlier progress. The current reset above
controls execution order. Preserve all work in progress, test evidence,
unrelated changes, WPE rollback packages and user data.

### Required Outcome

Deliver the complete GPU-primary Chromium pen browser on the authorized stock
Linux devices. GPU kernel-driver work is a required deliverable, not an optional
probe or something to skip when `/dev/mali0` is absent. CPU remains a working
compatibility fallback, not a substitute for GPU acceptance.

### Execution Order And Exit Criteria

1. Treat the stock-target link batch as completed at `dacc499`, not as work to
   repeat. Reuse the receipt-bound candidate described in
   [Stock-Target Mali Module Link](CHROMIUM_MALI_STOCK_MODULE_LINK_STATUS.md).
   Compilation, matching imports and selected layouts are not whole-ABI proof,
   hardware acceptance or public-release approval.
2. Advance actual stock-kernel driver testing. Revalidate each device's serial,
   boot identity, current binding, module ownership and relevant ABI evidence;
   reject known incompatibilities rather than forcing a load. Implement a
   dedicated, bounded real-Mali trial with terminal operation receipts and
   ownership-checked reverse cleanup. Resolve the Orange trial before starting
   Y02. Never unload or replace Y07's stock Mali driver. Follow actual bind,
   power, IRQ, fence, counter, context and teardown failures with scoped fixes;
   do not substitute another unchanged helper-only probe for this work.
   A stalled init/exit is not permission for concurrent removal or forced unload.
   The [first real bind/teardown batch](CHROMIUM_MALI_STOCK_BIND_STATUS.md) now
   passes on both Orange and Y02 with the unchanged linked KO. Its follow-up
   also passes actual Mali-G52/EGL/GLES/GBM probes. A real Y02 repeat-admission
   failure exposed unreturned DMA masks; v4 fixes this and passes two same-boot
   bind/probe/return cycles. The subsequent
   [actual Chromium batch](CHROMIUM_MALI_BROWSER_STATUS.md) also passes Orange/Y02
   four-direction output/touch, real Mali WebGL, scoped maps and owned teardown.
   Advance native owned startup integration, sleep/fault/long-run validation and
   the remaining full adaptation, not another unchanged probe. Y07's new-package
   regression is pending because its existing8450 package/data must be preserved.
   These bounded cases are not whole-driver or public-release acceptance.
   The [native ownership component](CHROMIUM_NATIVE_GPU_OWNER_STATUS.md) now also
   passes owned Orange/Y02 load/probe/return and system-owned Y07 borrowing.
   The [native supervisor/assembly follow-up](CHROMIUM_NATIVE_GPU_SUPERVISOR_STATUS.md)
   now passes actual Y02 four-direction browser startup and owned return. It
   fixes a real HaasUI repeated-separator path rejection without weakening worker
   admission. Orange goes offline before this new-package test; Y07's existing
   app/data remains preserved. Advance their pending integration checks and
   actual sleep/fault/endurance/source-delivery gates, not unchanged probes.
   Never attach the native owner to the old helper-kill path.
   The [resume/Home follow-up](CHROMIUM_STOCK_GPU_LIFECYCLE_STATUS.md) now passes
   ten normal Y02 Home restarts and a fresh four-direction GPU regression. It
   fixes a real Frame-onShow/old-owner-stop race. Physical sleep remains failed:
   early wake/new session and one extra unclassified input record need passive
   browser/type-code controls before changes to DRM or kernel power paths.
   Do not call this bound-driver suspend or repeat the same Home proof instead
   of advancing the remaining wake/fault/source-delivery work.
3. After successful driver admission, verify node creation, EGL/GLES/GBM and
   actual Chromium composition/WebGL, including scoped userspace maps,
   suspend/resume and normal owned teardown. A standalone probe does not pass
   browser acceptance. Complete remaining fatal recovery, balanced references
   and retained reset/power-owner obligations before claiming robust support.
   If a stock boundary blocks progress, record the exact evidence and a concrete
   next action or alternative, not merely the absence of `/dev/mali0`.
4. Complete production UI/data/settings and cooperative Weston + MiniApp hole,
   control-center arbitration, four directions, configured multitouch/gestures,
   native IME and both keyboard backends. Missing selection/composition SDK
   capability remains an explicit limitation, not a claimed completed feature.
5. Complete permission-controlled camera/microphone, system volume, official MPP
   H.264/H.265 Main8 encode/decode and actual browser WebRTC send/receive. Use
   `/home/ls-jl/dictpen/miniapp-projects/Camera` and
   `/home/ls-jl/dictpen/miniapp-projects/recorder` as platform references.
6. Deliver reproducible GPU-primary artifacts with exact corresponding GPLv2
   driver source, patches, configuration and build instructions, plus applicable
   userspace notices and manifests. The supplied non-Android driver baseline is
   `/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`.
   Preserve the pinned, conditionally licensed Mali userspace driver; GPU packages
   are not automatically private-only, but publication requires the actual
  redistribution conditions and source obligations to be satisfied.

### Batch Deliverables

For each batch, record the exact source/artifact identity, what was exercised,
per-device results, owned-resource cleanup, remaining failures and the next
action. Commit only the scoped changes after relevant tests. Do not repeat a
completed build unless its verified inputs changed. The full adaptation goal
remains unfinished until the mandatory browser, platform, media and delivery
checks pass; resetting this execution order does not erase pending work.

### Operating And Completion Rules

- Use explicit serials from `ADB_DEVICE_MATRIX.md`; independently test each
  online authorized pen. Never replace/unload Y07's stock driver or operate a
  phone/ARMv7 target. Offline cases remain pending.
- No kernel/boot/persistent-DTB replacement, forced ABI loading, foreign-module
  removal, MiniApp suspension or deletion of WPE/user data. Reversible driver
  tests remain authorized. Keep independent app8450/data and native supervision;
  do not route production integration through `run.sh`.
- Build under `/srv/wpe-build`, default6 compile/link1. Reuse verified inputs,
  avoid duplicate builds and unbounded caches, and make scoped tested commits.
- Record source tests, ARM64 build, device behavior, performance and release
  approval separately. No probe, CPU test or previous binary proves current
  GPU/browser acceptance. Do not weaken JIT, Wasm, isolation or refresh rate.
- Do not consume paid cloud-game time or resume Douyin pressure tests. After
  testing, close owned processes and release owned planes, forwards and modules.
- Completion requires the mandatory functional, per-SKU and artifact checks;
  unmet hardware, SDK, licensing or security conditions must remain explicit.
  Development no-sandbox permission is not public-release security approval.

## Earlier Execution Record, 2026-10-28

The latest reset above controls execution order; this section retains evidence.
The existing tracked goal remains active: it is unfinished and must not be
marked complete merely to replace its text. Preserve current source changes,
in-flight tests, WPE rollback and all user data.

### First Deliverable: Actual Stock-Kernel GPU

Deliver a working Mali/Chromium GPU path on Orange and Y02 without replacing
their stock non-Android kernel. Y07 continues using its existing stock driver;
do not replace or unload it. Compile-only candidates, exported-symbol checks,
read-only observers and CPU menus are intermediate evidence, not this outcome.

Execute in this order:

1. Finish the current reset-result batch using the already-running build/test
   jobs. Verify diagnostic failure reporting without weakening the resource
   retirement barrier; retain failures, receipts and a scoped commit.
2. Complete actual fatal-path recovery: establish physical GPU quiescence,
   drain owned IRQ/work, and coordinate jobs, context destruction, PM references
   and DMA-buffer lifetime. A failed reset, timeout or software power state is
   not permission to return a scanning/writing buffer or free a live context.
3. Establish stock ABI compatibility using each device's actual exports,
   instructions/layout evidence, configuration boundaries and device tree.
   Missing BTF/config does not prove every KO approach impossible; matching
   release strings, symbol names or selected fields do not prove the full ABI.
4. Once admitted, exercise the actual driver: load/bind, node creation,
   EGL/GLES/GBM, Chromium composition/WebGL, suspend/resume and normal owned
   teardown. Record each online SKU independently and retain exact failures.

Do not repeat unchanged guard-only probes or rebuild completed inputs in place
of these deliverables. A demonstrated stock-kernel limitation needs concrete
evidence and an alternative, not a silent omission of kernel-driver work.

The [diagnostic-result split](CHROMIUM_MALI_RESET_RESULT_STATUS.md) now builds
and passes source/real-object separation tests. It does not complete physical
quiescence, context recovery or stock ABI; those remain the substantive next
work before any new Mali load.

The [stock synchronization/QoS/stack evidence](CHROMIUM_STOCK_SYNC_ABI_STATUS.md)
adds fifteen matching offsets from the actual Orange/Y02 Images, bound to live
boot hashes and current compiler constants. This does not prove whole structure
sizes or the complete driver ABI. Advance fatal quiescence/context recovery and
the remaining actual ABI boundaries; do not repeat the same selected-field
checks as a substitute for a working GPU/browser.

The [fatal runtime-stop follow-up](CHROMIUM_MALI_FATAL_QUIESCE_STATUS.md) now
wires the real reset failure branches to owned runtime suspension, physical
readback and IRQ/MMU drain. Source execution and matched ARM64 objects/helpers
pass; this is not hardware-tested quiescence or completed context retirement.
Proceed to terminal jobs/fences/waiters and independent resource return, then
remaining stock ABI and actual GPU/browser admission. Do not repeat the same
compile-only stop tests instead of completing that integration.

The [ring/context-wait follow-up](CHROMIUM_MALI_RING_RETIRE_STATUS.md) now queues
cancelled ring completions only after quiescence and waits for actual context
job/scheduling conditions. Counter restart intent is sealed; it is not full
global context/fence or independent resource recovery. Continue accepted
software-job cancellation/admission, real completion ownership and global
lease return before stock ABI/hardware admission, not another unchanged probe.

The [active-context/admission follow-up](CHROMIUM_MALI_CONTEXT_CANCEL_STATUS.md)
now wires explicit constructor/close references, once-only nonblocking software
cancellation and fatal JD admission/reuse refusal before ring return. Matched
source/ARM64 checks pass, not native fence or full global drain acceptance.
Next resolve closing-context PM resume waits and counter completion, return
global reset and failed power-owner leases, and finish ABI/hardware admission.

The [close PM follow-up](CHROMIUM_MALI_CLOSE_PM_STATUS.md) now uses checked normal
acquisition or a physically quiesced logical lease, with matching final release
and a post-drain wake. Its source/compile evidence does not complete native
counter/fence/global-owner recovery. Advance those remaining real paths and
stock ABI before hardware admission; do not rerun unchanged close-only tests.

The [counter wait/drain follow-up](CHROMIUM_MALI_COUNTER_DRAIN_STATUS.md) now bounds
the reset owner's initial counter wait, physically stops failed DMA before a
software-only error wake, and joins actual counter work before context/ring
return. Source/ARM64 evidence is not native recovery. Finish the ignored hardware
disable acknowledgement, terminal counter/global PM/module lease return and
remaining stock ABI; do not repeat this completed compile-only batch as GPU
acceptance or skip the eventual real driver/browser test.

The [counter hardware-ACK follow-up](CHROMIUM_MALI_COUNTER_ACK_STATUS.md) now
retains DMA identity on failed readiness/OFF acknowledgement, rejects failed
zero-valued reads and queues recovery outside the instrumentation lock. Source
and ARM64 checks are not GPU acceptance. Progress to the full stock-target KO
and per-device ABI/loading gates, while completing terminal counter/global PM/
module/power-owner and real fence/whole-device drain obligations. Do not repeat
unchanged ACK probes or build a replacement kernel to bypass stock admission.

The [full stock-target link follow-up](CHROMIUM_MALI_STOCK_MODULE_LINK_STATUS.md)
now produces a complete Mali KO with unchanged verified native functions and
stock-matching module metadata. Orange/Y02 export/namespace checks pass; this is
not whole ABI or hardware acceptance. Next execute the per-SKU layout/loading
gates and bounded real owned driver/browser tests, while completing retained
fault-reference and whole-device drain obligations. Do not rebuild this unchanged
module or substitute another helper-only probe for actual GPU adaptation.

### Remaining Full Adaptation

- Complete production Views UI, settings, themes/languages, Profile/Guest,
  eight logical tabs, history/bookmarks, Cookie isolation and safe migration.
- Complete cooperative Weston/MiniApp hole, four directions, configured touch,
  multitouch, toolbar gesture, control-center arbitration and native IME with
  textarea/global backends; report unavailable selection/composition SDK scope.
- Complete camera/microphone permissions, system volume, official MPP
  H.264/H.265 Main8 encode/decode and actual browser WebRTC send/receive.
  Reference the supplied non-Android kernel, `../Camera` and `../recorder`.
- Deliver reproducible GPU-primary artifacts with exact GPLv2 driver sources,
  patches/config/build inputs and all applicable userspace license notices.
  Conditional Mali redistribution is not automatically private-only, nor does
  publishing patches alone satisfy every license or public-release gate.

### Acceptance And Non-Negotiable Boundaries

Separate source tests, ARM64 builds, browser/device behavior, performance and
release approval. Test all online authorized serials from `ADB_DEVICE_MATRIX.md`
with explicit `adb -s`; offline or unsupported cases remain pending. Never
substitute a probe, another SKU or an older binary for current acceptance.

Keep native supervision, independent app8450/data and WPE rollback. No kernel,
boot or persistent DTB replacement, forced ABI loading, foreign-module unload,
phone/ARMv7 deployment, MiniApp suspension, user-data deletion, paid cloud-game
time or further Douyin pressure tests. Reversible driver tests remain authorized.
Clean only owned processes, planes, forwards and modules after each test.

Build locally under `/srv/wpe-build`, default6 compile/link1, reusing verified
inputs and in-flight jobs. Each scoped batch requires relevant production-code
tests/sanitizers, build/ABI/manifest checks and an explicit remaining-risk record.
Do not weaken JIT, Wasm, isolation or refresh rate. Memory auto stays baseline
until qualified; development no-sandbox permission is not release approval.

## Active Execution Reset, 2026-10-27

The user requested a goal reset. Keep the full Chromium adaptation objective
active, all existing changes and evidence, and the usable WPE rollback. This
section supersedes earlier execution ordering, not recorded test boundaries.

### Outcome

Deliver a working GPU-primary Chromium browser on the authorized stock-kernel
pens, with complete MiniApp integration, UI, input, media and reproducible,
license-compliant source/artifact delivery. CPU remains a tested compatibility
fallback. Neither helper admission nor a compile-only Mali object completes
this objective.

### Immediate Work: Real Mali Driver Runtime

1. Close the current MMIO batch with its source tests, ARM64 build receipts and
   scoped commit; do not rerun unchanged helper probes or rebuild completed
   artifacts. The managed full repository test exited successfully with status0
   (`pen-mmio-repo-test-20261027.service`); interrupted earlier runs are not passes.
2. Repair the actual runtime failure path: active-job accounting, shared IRQ and
   work draining, and source/DMA-buffer lifetime after power failure. Refusing
   register access does not establish that GPU DMA has stopped. Runtime-PM
   suspended status likewise is not physical power-off evidence.
3. Bind the actual driver and helper inputs to each stock kernel's exports,
   selected structure layouts, configuration and device tree. Name/CRC/release
   checks alone are insufficient. Do not force a load or replace the kernel.
4. When those admission and cleanup conditions are met, test the real driver on
   eligible unbound devices: node creation, EGL/GLES/GBM, Chromium composition,
   WebGL, suspend/resume, shutdown and owned-module removal. Y07's already-bound
   stock driver must not be replaced or unloaded for this experiment.

If a hardware gate fails, record the exact failing operation and retained
resource ownership, fix that path, and rerun its regression. If a stock-kernel
limitation is demonstrated, report the concrete evidence and continue independent
browser work; do not repeat the same admission-only cycle or declare every KO
approach impossible.

### Follow-On Deliverables

The [failed-power MMIO batch](CHROMIUM_MALI_MMIO_GUARD_STATUS.md) now has
actual-source tests, matched ARM64 builds and successful full repository tests.
It does not establish physical DMA quiescence or permit loading. Proceed to
actual runtime failure/drain and stock ABI rather than repeating these probes.

The [checked job-admission follow-up](CHROMIUM_MALI_JOB_ADMISSION_STATUS.md) now
repairs real JM PM-reference acquisition and timestamp soft-job failure handling,
and verifies actual ARM64 caller relocations. Fresh Orange/Y02 stock export
analysis finds no missing direct kernel imports in the current matched set.
Submitted-job DMA quiescence, shared IRQ/work teardown and full stock ABI remain
open; those are the next work, not another unchanged compile/probe cycle.

The [physical power readback follow-up](CHROMIUM_GPU_PHYSICAL_POWER_STATUS.md)
now gates actual resource return on validated RK3562 power/ACK/idle status,
preserving headroom when genpd leaves hardware powered. Orange/Y02 pass owned
read-only observer load/removal with final off/idle classification; these are
not Mali binds, power transitions or DMA-drain tests. Finish fatal quiescence,
shared IRQ/work draining and actual stock ABI next; do not substitute repeated
read-only snapshots for the working GPU/browser deliverable.

The [reset-lifetime follow-up](CHROMIUM_MALI_RESET_LIFETIME_STATUS.md) moves
actual JM retirement after successful hardware reset, checks failure and owns
module/PM references across reset work. Source tests and ARM64 calls pass.
Failed reset still deliberately blocks legacy waiters and retains resources;
complete physical quiescence and coordinated waiter/context recovery next.
This intermediate is not loading permission or full fatal-path acceptance.

- Complete production Views UI, settings, theme/language, eight logical tabs,
  Profile/Guest, history, bookmarks, Cookie isolation and safe data migration.
- Complete cooperative Weston/MiniApp hole, four directions, configured touch,
  multitouch, toolbar gesture, control-center arbitration and native IME with
  textarea/global backends. Keep selection/composition SDK limits explicit.
- Complete camera/microphone permissions, system volume, official MPP H.264 and
  H.265 Main8 decode/encode, and actual browser WebRTC send/receive. Reference
  `Camera/`, `recorder/` and the supplied non-Android kernel sources; standalone
  probes do not substitute for browser acceptance.
- Deliver replayable builds and artifact-bound GPLv2 source, patches, config,
  scripts, userspace license notices and dependency manifests. GPU is the main
  development target, not automatically a private-only distribution; actual
  redistribution remains conditional on all applicable licenses.

### Completion And Operating Rules

Separate source/test, build, device, performance and release results. Each online
authorized SKU needs its own evidence; offline cases remain pending. Do not
mark the full goal complete while mandatory adaptation or acceptance remains.

Use explicit serials from `ADB_DEVICE_MATRIX.md`. Preserve the stock kernel,
boot, persistent DTB, system-owned modules, WPE data and rollback artifacts.
Use independent app8450/data, no phones/ARMv7, no paid cloud games or further
Douyin pressure tests. Keep native supervision instead of routing integration
through `run.sh`. Reversible driver tests remain authorized, but mismatched or
forced ABI loads do not. Clean only this session's owned resources.

Build locally under `/srv/wpe-build` with default6 compile/link1 jobs, reuse
verified inputs, and avoid duplicate builds or unbounded caches. Commit scoped
batches after their relevant tests. Do not weaken JIT, Wasm, site isolation or
refresh rate to pass performance checks. Development no-sandbox permission is
not public-release security acceptance.

## Execution Reset, 2026-10-26

This section defines the next execution order. It supersedes older scheduling
below, not their evidence, safety constraints or unfinished acceptance gates.
The overall adaptation is **not complete**. Keep existing source changes and
receipts; do not mark the previous goal complete merely to reset its tracker.

### First Deliverable: Working Stock-Kernel Mali

Complete one end-to-end GPU path on each supported, online authorized pen:

1. Admit only a compatible module against the actual stock kernel, exports,
   device tree and selected structure boundaries; no forced loading or flashing.
2. Integrate the real Mali driver with owned platform-device handoff, calibrated
   supply/clock/DVFS transitions, thermal protection and explicit failure unwind.
3. Create `/dev/mali0` and verify EGL/GLES/GBM, then Chromium page composition
   and WebGL. A node, module load or standalone shader alone is insufficient.
4. Verify suspend/resume, browser shutdown, owned module teardown and repeated
   startup without leaked processes, rail leases, work or scanout buffers.

Current evidence is narrower: Orange's guarded platform creation, read-only
owner borrowing and normal removal have receipts; Y02 has enabled-device
owner-read controls; details are in the
[platform admission report](CHROMIUM_GPU_PLATFORM_STATUS.md).
Neither is a real Mali bind, powered GPU or Chromium GPU
acceptance. Finish and record this helper batch, then advance to actual driver
power/DVFS integration; do not keep repeating unchanged admission diagnostics.
Do not reuse the known-failing virtual-provider path or unsafe legacy KO pair.

The next source batch now has
[actual Mali startup/exit handoff](CHROMIUM_GPU_DRIVER_HANDOFF_STATUS.md) and a
real ARM64 compile result. It is still compile-only: physical supply/DVFS and
monitor ownership must be repaired before a real driver load. Do not repeat
guard-only tests as a substitute for that integration.

The [owned power/clock controller](CHROMIUM_GPU_DOMAIN_STATUS.md) now builds
against stock exports and has actual-implementation fault tests. It is not yet
connected to Mali; finish module-owned calibration/temperature state and the
real PM callbacks before admitting hardware power or browser GPU tests.

The [calibration and prepare/return follow-up](CHROMIUM_GPU_OPP_POLICY_STATUS.md)
now verifies one bounded Y02 stock-kernel power/clock cycle and normal cleanup.
It creates calibrated metadata but never binds Mali or submits GPU work. Advance
to the actual Mali PM/DVFS/thermal integration; neither that diagnostic nor the
older handoff object is a working stock GPU/browser driver. Orange is offline,
and Y07's existing stock driver must not be replaced by this unbound-device test.

The [actual-entry bootstrap follow-up](CHROMIUM_MALI_BOOTSTRAP_HANDOFF_STATUS.md)
now compiles calibrated preparation before Mali driver registration and reverse
cleanup after unregister. The explicit target remains compile-only, with old
physical imports and loading refusal recorded. Next replace actual PM/DVFS/
monitor paths and propagate power/thermal failures before MMIO; do not load this
intermediate or repeat independent prepare probes in place of real integration.

The [binding-ownership follow-up](CHROMIUM_GPU_BINDING_GUARD_STATUS.md) now guards
enabled stock devices as well as factory devices, uses a nonce-bound Mali name
and holds a same-task device-lock lease across teardown. Unknown binding retains
both physical and metadata owners. Y02's v3 guard/return cycle passes, but no
Mali/power/browser test is inferred. Proceed to actual PM/DVFS/thermal and
power-error propagation; the `g17-binding` aggregate still cannot be loaded.

The [actual owned PM/DVFS follow-up](CHROMIUM_MALI_OWNED_PM_STATUS.md) now connects
the calibrated owner to real Mali power callbacks and devfreq, with ARM64
compile and source-backed failure tests. The `g17-pm` target remains explicitly
compile-only. Next replace legacy initialization and thermal/monitor ownership,
complete runtime job-error handling and prove stock ABI before real loading.
The full goal remains active; this source milestone is not GPU acceptance.

The [observer-only core follow-up](CHROMIUM_MALI_OWNED_RESOURCES_STATUS.md) now
replaces actual `power_control_init/term` without duplicated regulator, clock
prepare or OPP ownership. ARM64/source-backed tests pass; `g17-resources` still
cannot load. Next replace builtin monitor/thermal assumptions and finish
runtime-job failure/drain semantics and stock ABI, then perform real GPU tests.

The [thermal-ceiling follow-up](CHROMIUM_GPU_THERMAL_CEILING_STATUS.md) reproduces
and repairs a missing physical cap: active, stale and reentrant targets now obey
the domain-owned ceiling. Helper/Mali builds pass, but the monitor notifier,
initial sensor read, QoS/work ownership and fatal-job handling remain to be
connected before loading. Continue that actual integration, not another guard
cycle or a claim that thermal acceptance is complete.

The [actual thermal-subscription follow-up](CHROMIUM_MALI_OWNED_THERMAL_STATUS.md)
now connects initial temperature, periodic/notifier sampling, owned QoS, resume
refresh and stopped/drained teardown to real Mali startup/exit. ARM64 helpers
and Mali objects compile with no tracked legacy physical imports. The target
still refuses loading: advance to runtime fatal-job/IRQ/work handling and actual
stock layout/ABI proof before real GPU admission. No new device acceptance is
inferred from these host/source tests.

### Remaining Deliverables

- Complete the independent production Pen Browser UI, settings and isolated
  Profile/Guest, tabs, history, bookmarks, Cookie and migration behavior.
- Complete cooperative MiniApp hole output, four directions, configured touch,
  multitouch, toolbar gesture, control-center arbitration and native IME with
  textarea/global backends. Record selection/composition SDK limitations.
- Validate camera, microphone, system volume, official MPP H.264/H.265 Main8
  encode/decode and real browser WebRTC; probes do not replace browser tests.
- Deliver reproducible artifacts, exact GPLv2 driver source/patch/config/build
  inputs and the licensed userspace notices. Public release additionally needs
  artifact-specific license and security gates; development exceptions remain
  explicit.

### Execution And Completion Rules

Use `tools/ADB_DEVICE_MATRIX.md` and explicit serials for Orange, Y02 and Y07.
Test every online supported pen; leave offline cases pending, never substitute
another SKU's results. Preserve stock kernel/boot/persistent DTB, system-owned
resources, WPE rollback and user data. Use independent Chromium test data and
app8450; no phones, ARMv7, Douyin pressure runs or paid cloud-game time.

Each behavioral batch needs a scoped commit, reproducible tests and measured
device evidence. Report implementation, build, hardware and performance status
separately. Clean only owned test resources. Full completion requires the
remaining adaptation matrix, not merely the first GPU deliverable.

## Current Direction, 2026-10-20

GPU is the primary development, integration and intended release target. CPU
remains a supported startup fallback and compatibility/performance control.
GPU packages are **not categorically private**. This supersedes earlier blanket
GPU-local-only statements, not the measured scope of historical test receipts.

## Device Kernel Boundary, 2026-10-21

The user explicitly forbids modifying the devices' system kernels. Do not flash
or replace kernel/boot/recovery/DTB, and do not make a matched replacement kernel
a prerequisite for continuing browser adaptation. The existing managed candidate
requires OPP APIs absent from stock Orange; it is not a deployment option here.
Do not remove its release/ABI checks or change vermagic to force it into stock.

Keep original source, host-only patch/build/reproduction evidence and GPL source
delivery materials. They are not authorization to install that kernel. GPU work
on these devices must use the existing kernel and a verified compatible driver,
with the licensed userspace and truthful CPU fallback. Prior reversible module
test authorization does not authorize forced/mismatched loads or unloading
system modules. Known legacy unload limitations remain explicit; retain that
diagnostic owner state rather than invent a successful module cycle. Continue
the other functional, input, media and release work without requesting a kernel
replacement again or treating all adaptation as blocked by that candidate.

All other adaptation requirements remain in force:

- Independent production Pen Browser with complete Views UI, menus, settings,
  themes, languages, tabs, Profile/Guest, history, bookmarks and site storage.
- Cooperative Weston/MiniApp hole, configured input, four directions,
  multitouch, toolbar gesture, control-center arbitration and native IME.
- Native spawn/supervisor, session ownership, actual first-frame readiness,
  Home cleanup and controlled rotation/GPU/Profile restarts; no run.sh migration.
- Camera/microphone consent, indicators and revocation; truthful official-API
  MPP H.264/H.265 capabilities, media/WebRTC, audio and system-volume integration.
- Scoped Mali loading, GPU/PM and buffer-lifetime correctness, CPU fallback,
  replayable builds, tests, evidence, performance and two-SKU acceptance.
- Independent app8450/data; preserve WPE8449, rollback artifacts and user data.
  No permanent engine replacement, phone installation, Douyin test or paid
  cloud-game consumption. Clean owned test resources and verified excess cache.

The detailed acceptance matrix remains
[CHROMIUM_ADAPTATION_GATES.md](CHROMIUM_ADAPTATION_GATES.md).

## Userspace And Kernel Delivery Are Separate

The selected userspace driver is already the licensed upstream replacement:
`licenses/mali/source.json` pins revision
`34f626298b0e8f884545365b66bb47678266e8d7`, binary SHA256
`123514cc2e91c52fdb3bf0ac544b0bd2ad2052d359e642ab2e88f5fda2415991`.
Keep the unmodified EULA, copyright notices and exact provenance with the
binary; the conditional redistribution grant is not an open-source/MIT grant.
See [Mali licensing](../licenses/mali/README.md).

Kernel modifications retain their per-file GPL notices. Deliver the exact
preferred source, baseline, all applicable patches, configuration and relevant
build/install scripts through a distribution method meeting GPLv2 section3;
bind the source delivery to each distributed kernel/module. Publishing an
unrelated patch or only a local path is not delivery to binary recipients.

The non-Android reference is
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`,
revision `acdf68dc443a7c9a68be769abc6cf4d85617f283`. Kernel/driver patches live
in `chromium/kernel-patches/` and `chromium/driver-patches/`. The complete
source bundle and verified offline rebuild are recorded in
[source delivery status](CHROMIUM_G17_SOURCE_DELIVERY_STATUS.md).
That local bundle is preparation, not proof of public availability or clearance
of every embedded third-party component.

## Release And Hardware Boundaries

- Replace categorical GPU publication rejection with artifact-specific license,
  notices, source-delivery and provenance checks before release-tool promotion.
  No actual public GPU package is declared approved by this goal reset.
- Keep existing `gpu-private` and `--private` development interfaces until a
  tested tooling change replaces them. Their names are compatibility identifiers,
  not a permanent GPU distribution rule. Do not bypass archive checks.
- Exclude unreviewed firmware blobs and the disputed libv4l-rkmpp plugin from
  official delivery. Codec patents, other dependencies and public security
  requirements remain separate; the no-sandbox development exception stays
  development-only. Private device logs need not become public driver material.
- Keep `existing-device-only` until an ABI/config/DT-matched replacement passes
  hardware acceptance. The managed candidate requires kernel APIs absent from
  stock X7. License permission does not justify force-loading it or flashing a
  new kernel. An unavailable GPU is reported, not falsely marked validated.

## Delivery Order

### Stock Driver Checkpoint, 2026-10-26

The current priority is a stock-kernel module path, not waiting for a pre-existing
Mali node. [Real helper admission](CHROMIUM_GPU_MODULE_ADMISSION_STATUS.md)
passes empty-helper normal load/unload on Orange and Y02. Y02 additionally
exposes the vendor regulator debug-consumer lifetime cycle during a real
read-only provider probe. This is negative evidence against that provider route,
not against all stock-compatible KO approaches. Both pens are restored; no
Mali driver, modified kernel or new browser package was installed by that batch.

Next evaluate independent supply ownership and module-local OPP sequencing
without a new regulator provider or modified built-in API. Keep the provider
negative control, calibration/thermal requirements and full GPU/Mali/browser
acceptance gates; do not fix teardown by guessing reference-count adjustments.

Follow-up: [direct owner-only admission](CHROMIUM_GPU_DIRECT_OWNER_STATUS.md)
now passes native read/normal close on Y02 without a virtual provider. Orange
still needs owned platform-device creation; no GPU-driver/browser acceptance is
inferred. Continue the physical power/DVFS and Mali integration, not another
unchanged provider experiment or an indefinite wait for a pre-existing node.

### Full Delivery

1. Verify the licensed userspace binary and notices; enumerate exact kernel/module
   source and release inputs, including system-GPU operation without a bundled KO.
2. Complete matched-driver and remaining browser/media/input acceptance, with
   GPU as the main path and CPU as a regression control. Record unavailable
   hardware/SKUs honestly; do not promote old receipts to current builds.
3. Bind public GPU packaging to approved artifacts and source publication,
   test rejection of missing/changed inputs, then produce the GPU-primary release
   candidate. Retain CPU fallback without requiring a private GPU fork.

This updates direction only. It does not mark the full adaptation goal complete
or change installed devices, driver loading, existing binaries or public releases.
