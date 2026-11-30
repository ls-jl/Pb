# ADB Device Matrix

## Native Self-Update Acceptance (2026-12-01)

The explicit current trial scope is Y02 `MEA2300009007113` and Y07
`7G12000010905426`. Both pass source-bound temporary `1.1.1 -> 1.1.2` native
Falcon installation, exact installed-build checks, fresh browser/JSAPI loading,
session/cookie/localStorage recovery, CRC rejection, stop-failure refusal and
Home-after-submission recovery. Original `1.1.1` AMRs/data/display state and owned
resources are restored; MiniApp PID/start time and boot ID remain unchanged.
There is no release/version bump, update upload, commit or push. Admission is
restricted to the two measured framework/Falcon hash pairs; historical PenChat
or CLI/helper evidence does not qualify this backend. See
[the source, evidence and remaining scope](CHROMIUM_UPDATE_BRIDGE_STATUS.md).

## Three-Device Heap And Memory Follow-Up (2026-11-28)

The user's explicit Y02/Y02-1/Y07 request governs this batch, superseding the
historical scopes below. All three now have ordinary `1.0.13` AMR SHA256
`e7a362774651fdf0ad50415d6455ca929f1159c3409c5c85581cb871478befde`.
Orange is not updated in this batch. Retained dense-page/WebGL pixels, g29
presentation, scoped Mali mappings and owned exit cleanup pass on each.
Y02 owns KMD/heap, Y02-1 borrows KMD and owns heap, Y07 borrows both. Y07 never
loads the independent allocator. Final runtime/JSAPI file checks pass on all.

The investigation separately proves Y02-1 host OOM and firmware Home whitelist
uninstall, adds session memory containment, and records same-binary local
performance and bounded actual-game-entry observations. See
[the investigation and limits](Y02_1_GAME_MEMORY_INVESTIGATION.md). No full
gameplay FPS, system-policy exemption, release or public safety claim follows.

## Orange Allocator Follow-Up (2026-11-28)

Orange alone receives ordinary AMR SHA256
`66b9fc7769ff7f4e468141dd364025370cc1c515a3ed9d0e8f56779924b7abd7`,
still version `1.0.13`. Bounded heap recovery replaces the preceding allocator;
retained dense-page/WebGL pixels and the ordinary GPU first frame pass, with
32/32 native allocations under bounded test-owned pressure. Outer retries do
not trigger in this device run; production-function fault tests cover them.
Other devices retain the preceding package. See
[results, rejected candidate and limitations](ORANGE_HEAP_RECOVERY_STATUS.md).

## Installed GPU Provider Follow-Up (2026-11-28)

The user's explicit four-device trial covers Y02-1 `MFB0500010603813` as well
as Y02, Orange and Y07 below. All four receive the same source-bound ordinary
`1.0.13` package, SHA256
`14ae9e4dcb59963d4df287284078047c38de66d8d23f64a813a12eb7c4a343ca`.
Actual installed Chromium dense-page and WebGL content passes retained DRM
scanout pixel checks; each ordinary package also presents a GPU first frame.
The test does not pause MiniApp, substitute the backend or manually insert KOs.

Y02-1 retains its system KMD and temporarily supplements the independent heap;
Y02/Orange use the owned bundle and independent heap; Y07 borrows its system
KMD/heap. Owned resources are released and user data retained. Orange records
one startup allocator page-allocation warning, not an all-clear memory result.
See [the bound results and limits](GPU_PROVIDER_PRESENTATION_STATUS.md).
No version bump, release publication, main merge or push is made. This is not
new four-direction, gameplay, touch/IME/media or public-release qualification.

## Current Application Identity (2026-11-22)

New source builds target `8001237796221269`. The former Chromium ID
`8001779591038450` is retired and must not be installed over, uninstalled or
used as a data fallback. Historical device receipts below keep their original
IDs and hashes; they do not qualify new-ID binaries. See the
[identity change](CHROMIUM_APP_ID_CHANGE.md). This source batch does not install
or test devices. Hardware serials and calibration records are unchanged.

## Active Poki Goal Scope (2026-11-07)

The latest explicit user instruction overrides the historical all-online-device
policy below: **automatic testing on Y02 `MEA2300009007113` only**. Do not wake,
install, inject input or test Y07/Orange until the user changes this boundary.
Use qualified source-bound trials, preserve user data and restore the ordinary
package plus owned resources after each bounded diagnostic session.

## R11 Install And Smoke Scope (2026-11-06)

All three online AArch64 devices received the same ordinary1.0.7 R11 AMR,
SHA256 `8515ba4b8ac390063b3a18410cc7282dbb1496cb4dcebcd72a1628418c02d75f`.
Current-source launch binding, installed engine/JSAPI and data-preserving
installation checks passed. This batch's explicit user boundary overrides the
general all-online-device testing policy below: **Y02 was install-only**.
It was not launched, woken, touched or functionally tested, and no further Y02
device access was made after the install-only actor completed.

Y07 and Orange passed ordinary physical-launch smoke checks, reported actual
GPU presentation, opened/cancelled the native address keyboard, opened site
permission management without changing grants, and exited orderly via Home.
Y07 used native568x1210/touch180; Orange used native960x266/touch270 with its own
calibration. First presentation was2.426s and3.195s respectively. Owned modules
returned, plane75 was disabled, MiniApp/boot/taint were unchanged, and Y07's
initial asleep state was restored. The ordinary updated app remains installed.

Private evidence: `/srv/chromium-build/chromium-pen/acceptance/install-20261106`.
Orange needed staging space; only two verified unused1.0.0 Chromium AMRs were
retired, releasing250684KiB. Its application data,1.0.6 rollback AMR, old runtime
directories and system images were retained. Source hashes and paths of the
retired archives are recorded in that private batch, not device logs in Git.

This is basic launch/render/input/keyboard/permission-entry/exit acceptance,
not full rotation, cloud-phone/VIA, audio/video/capture, performance or endurance
requalification on Y07/Orange. The detailed R11 invisible-focus fix test remains
the separately scoped Y02 evidence from2026-11-05; it was not repeated on Y02
in this batch. No commit, push, version bump or release was made.

## Persistent Identities

Recorded from live system configuration and evdev/DRM queries on 2026-10-25.
The user requests testing **all three when online**, not substituting one SKU's
result for another. Names are human/board identities; the shared ADB marketing
identity `Nexus_4 / occam / mako` is not hardware evidence.

| Device | Explicit ADB serial | Native panel / direction | DRM envelope | Configured touch / measured range / slots |
| --- | --- | --- | --- | --- |
| Y07 | `7G12000010905426` | `568x1210 / 180` | `568x1210` | `hyn_ts`; X `0..568`, Y `0..1210`; 5 |
| Orange | `MEB0400008900794` | `960x266 / 270` | `480x960` | `hyn_ts`; X `0..480`, Y `0..960`; 5 |
| Y02 | `MEA2300009007113` | `936x280 / 270` | `280x936` | `sitronix_ts_spi`; X `0..279`, Y `0..935`; 2 |

Touch paths are `/dev/input/by-path/<name>` above. All three currently run
Linux AArch64 `5.10.160`; equal kernel release strings do **not** establish
module ABI compatibility. Re-read configuration after firmware/device changes.
Orange needs its measured Y scanout offset107 and X touch offset113/crop;
neither offset belongs to Y02. Y02 uses the independent `--device-profile y02`
test oracle, not the `x7-landscape`960x266 calibration. Y07 uses `--device-profile
y07`. Touch direction currently matches framework direction on all three.

## GPU And Test Boundaries

- The [2026-10-30 normal-GPU system-AV follow-up](CHROMIUM_STOCK_GPU_CAPTURE_STATUS.md)
  passes native-direction camera/mic consent, real callbacks, independent stops,
  control-center revocation, owned utility loss and active Home on Orange/Y02.
  Current formats remain2592x1944/3264x2448 NV12 respectively, with48kHz/stereo
  audio. The original Browser/GPU/Weston identities and scoped Mali persist;
  microphone, format, native module/power and MiniApp ownership return. Same A4
  AMR, no experimental encoder KO, raw-media recording or transmission. Y07's
  occupied8450 remains untouched. Encoding, quality, all rotations and sustained
  capture/independent transport are not inferred from these short cases.

- Latest [2026-10-30 stock-kernel GPU qualification](CHROMIUM_STOCK_GPU_LOAD_STATUS.md)
  closes the defined Orange/Y02 GPU gates: native cold KO startup, scoped actual
  Chromium Mali/WebGL, four-direction input/output, repeated Home/display,
  retained normal reset and GPU-child recovery, retained-browser callbacks/deep
  PM, coherent captured frames,15-minute per-device GPU load, physical swipes
  and complete owned return. The latest A4 supervisor/owner fixes process-group
  retirement; graphics/paired normalf7 KO inputs match the earlier normal cohort.
  Frozen source-enabled regression, runtime ABI/closure and final census pass.
  Canonical packages/source bindings remain; only the verified expanded host
  cache is retired. This is for the two measured stock kernels, not universal
  release-string compatibility, optical no-tearing proof, all media/browser
  features or public sandbox/release approval. Y07 remains read-only and its
  occupied8450 is preserved. Earlier entries below retain their batch boundaries.

- The [2026-10-30 normal-cohort requalification](CHROMIUM_NORMAL_GPU_REQUALIFICATION_STATUS.md)
  records Orange/Y02 online with independently rebuilt normal drivers and
  matching source. Each passes four directions, fresh Mali/WebGL completion,
  retained DRM markers, trusted input, three display sleep/wakes and ten Home
  restarts with native owned return. Actual retained-browser normal reset
  evidence is recorded separately there. Its subsequent measured-canvas
  follow-up also passes one GPU-child crash/recovery on each Orange/Y02 with
  unchanged Browser/Weston/page/native owner and complete owned return.
  These are not a general5.10.160 ABI,
  active-browser deep-suspend, endurance or public-release approval. Y07 is
  excluded from fault/reset/unload tests and its occupied app stays untouched.

- The [native browser process-loss batch](CHROMIUM_GPU_BROWSER_PROCESS_LOSS_STATUS.md)
  passes one actual Y02 GPU-child crash/recovery with the existing normal
  admitted modules: unchanged Browser/Weston/session/owner, new GPU child,
  observed lost/restored presentation, advancing Mali WebGL, retained DRM
  pixels, trusted input and orderly Home/owned return. Test app/forwards are
  removed; framework/WPE data are preserved. This is not kernel-fatal, media,
  endurance or performance acceptance. Orange is offline and Y07 untouched.

- The [idle client integration](../chromium/mpp-driver-patches/README.md#idle-client-controls-2026-10-29)
  wires the separate helper into private encoder source and passes actual
  client/helper sanitizer controls plus two separate ARM64 object checks. It
  creates no KO and supplies no hardware acceptance. Y02/Y07 receive only
  read-only boot/framework/process/module census; Orange is offline. No
  browser, plane or module is started and occupied8450/WPE data stays intact.
  Normal domain-PM, task/IRQ/DMA/RCB, binding ownership and ABI gates remain;
  earlier normal GPU browser evidence is neither replaced nor expanded.

- The [independent idle component](../chromium/mpp-driver-patches/README.md#independent-idle-controls-2026-10-29)
  passes source/ARM64 checks only and is not wired/loaded into either encoder
  or browser. Y02/Y07 read-only BE32 domain values are VI12/VEPU10, with original
  boots/MiniApp identities and no candidate modules or browser workloads.
  Y07 stock GPU remains suspended; Orange is offline. Component leases are
  not DMA/fault recovery, binding lifetime or public module admission.

- The [reset/rate backend source follow-up](../chromium/mpp-driver-patches/README.md#resetrate-backend-controls-2026-10-29)
  tests real reset/GRF/IOMMU/rate/ISR methods and matches ARM64 sources, but
  does not load a KO. Static Y02 Image evidence confirms a vendor PMU panic
  call; returned-error provider spies are not hardware fault recovery. Orange
  remains offline; Y02/Y07 retain original framework identities, stock drivers
  and no new workloads. Bounded idle, initial reset activation, IRQ/DMA/RCB and
  full ABI/routing remain unaccepted before load. Earlier GPU results retain
  their original runtime scope.

- The [task-power source follow-up](../chromium/mpp-driver-patches/README.md#task-power-controls-2026-10-29)
  adds task-owned activation and terminal errors with actual-source/ARM64 tests,
  not a new admitted encoder KO. Orange disconnects before fresh checks and
  remains pending. Y02/Y07 keep original boots/MiniApp PID/birth, no named
  browser/candidate modules, and Y07 stock GPU suspended with empty encoder
  sessions. No source-only result is transferred into browser hardware approval;
  real reset/rate/IRQ/DMA and quarantine recovery remain open before loading.

- The [normal stock-GPU media follow-up](CHROMIUM_STOCK_GPU_MEDIA_STATUS.md)
  passes Orange's four-direction local H264/RTC receive loopback and both
  Orange/Y02's four-direction HEVC Main8 adaptive playback, with actual MPP
  DMA-BUF, scoped Mali, retained DRM pixels and owned cleanup.
  The RTC sender is a synthetic same-browser canvas, not
  proof of native hardware encoding. Y02's H264 RTC attempts fail after local
  file playback; the phase-instrumented control reaches completed SDP but no
  media/DataChannel progress. Both failures are retained and cleaned rather
  than weakening acceptance. The read-only stock MPP inventory distinguishes
  Orange/Y02's encoder-less service from Y07's registered encoder; absence in
  the service is not proof that silicon or all add-on approaches are absent.
  This does not approve active-media fault recovery, capture, endurance or
  public delivery. Y07's isolated current-candidate MPP control passes H264
  encoding/decoding and Main8 decoding; its pinned H265 encoder remains
  explicitly unsupported, not accepted. This is component evidence only.
  Y07's occupied8450 data and stock drivers remain untouched. Final all-three
  checks find no owned processes/modules/forwards, plane75 disabled and the
  MiniApp primary preserved; Y07's stock GPU is runtime-suspended.
  The later [mandatory encoder acquisition](../chromium/mpp-driver-patches/README.md#mandatory-acquisition-boundary)
  is actual-source/ARM64 evidence only. All three receive read-only inventory;
  no new encoder KO or browser test is performed. Live Y07 has no encoder
  OPP/supply metadata. The following source-only policy patch now distinguishes
  that empty-policy case from configured errors, but PM/DMA/routing and module
  admission remain pending. Existing GPU/media results keep their original
  runtime scope; no hardware result is transferred to this encoder object.
  The next initial-probe patch checks PM/clocks, exclusive MMIO and required
  IOMMU with actual-source failure tests and a matching ARM64 aggregate. All
  three receive only read-only census; no KO is generated or loaded. Source
  probe correctness does not approve active-task reset/IRQ/DMA teardown or
  change any earlier browser hardware result.

- The [2026-10-29 thermal-client repair](CHROMIUM_GPU_THERMAL_CLIENT_FAILURE_STATUS.md)
  separates a sealed GPU client from actual provider failures. Its diagnostic
  fault path now returns all owned modules on Orange/Y02 without reboot. Both
  diagnostic and normal source archives independently reproduce every KO.
  The normal non-diagnostic AMR passes actual four-direction Mali browser
  output/rotation/input/owned cleanup on Orange/Y02; Y02 additionally completes
  one idle bound-driver RTC deep cycle and Orange three retained-context resets.
  The normal AMR also passes three display sleep/wakes and ten Home/reentry
  cycles on each Orange/Y02; final owned plane75 is disabled, modules/processes
  returned and the MiniApp primary preserved. These display tests are not
  active-browser deep-suspend acceptance.
  Y07 only receives the new normal owner's borrowed-system-driver probe/return;
  its existing8450 data is not overwritten. These results are not active-media
  fatal recovery, endurance or public-release acceptance.

- The [one-shot init-failure follow-up](CHROMIUM_GPU_RESET_FAULT_STATUS.md)
  is source/ARM64-only, not a device fault test. A fresh read-only census sees
  all three online, no named browser/diagnostic processes, Orange/Y02 without
  candidate modules/nodes and Y07 stock Mali suspended. Orange's new boot
  `97a9b38e-b904-4f96-ae99-b1ff5bd49e2d` requires fresh admission; prior
  normal-reset owner identities cannot be reused. No new KO or app is installed.

- The [normal-reset retained-context follow-up](CHROMIUM_GPU_RESET_CONTEXT_STATUS.md)
  passes three synchronous debugfs reset requests on each Orange/Y02 with one
  retained EGL context/program/VBO, disjoint counters2/4/6/8 and three distinct
  correct post-reset pixels. Actual client exit and owned module/platform/rail
  return pass. There is no forced clock/quirk change, new KO or system PM
  overlap. This is not fatal/in-flight/browser/media recovery. Y07's stock
  driver is not reset; occupied data remains preserved.

- The [idle bound-driver deep-sleep follow-up](CHROMIUM_GPU_DEEP_SLEEP_STATUS.md)
  observes final13.569s/14.111s suspended intervals on Orange/Y02 with an owned
  RTC wake alarm, `pm_test=none`, unchanged bound-module/worker identities,
  complete platform/CPU phases, post-resume Mali probes and normal removal.
  Temporary settings and original disabled RTC alarms are restored. This is
  two observed idle cycles per target (one with the final RTC-expiry predicate), not active-browser/context or media
  suspend, fatal recovery or endurance. Y07's stock driver/RTC/app remain
  untouched by this diagnostic.

- The [bound-driver PM follow-up](CHROMIUM_GPU_BOUND_PM_STATUS.md) passes real
  `pm_test=devices` callbacks on Orange/Y02 using the reset cohort: unchanged
  live owner/module identities across suspend/resume, successful post-resume
  Mali probe, restored temporary PM settings and normal owned removal. Failed
  USB-transport/diagnostic controls are retained separately. No new AMR/kernel/
  driver build is substituted. This is **not physical deep sleep**, active-game
  suspend or fatal recovery; Y07's stock driver is not exercised by this test.

- The [reset-cohort native follow-up](CHROMIUM_MALI_RESET_OWNER_STATUS.md)
  passes new three-module load/probe/reverse-return component cases on Orange
  and Y02, and a borrowed-stock-driver component case on Y07. The freshly built
  native-supervisor AMR then passes actual four-direction Mali WebGL, scoped
  maps, retained DRM marker/aspect, trusted input and owned cleanup on Orange
  and Y02. Both fresh test apps are removed; all candidate modules/planes/
  processes are returned. Y07's existing8450 data and stock driver are preserved;
  this new AMR is not installed there. These normal paths do not approve fatal
  recovery, bound-driver sleep, endurance or public delivery. The older
  read-only/pending entries below retain their original batch scope.

- The2026-10-28 read-only checkpoint: Orange, Y02 and Y07 are all online and
  still AArch64/5.10.160 with the recorded screen/touch configuration. Orange
  has a new boot identity: prior boot-bound admission cannot be reused. No
  browser-related process names are present; Y07's stock Mali node reports
  runtime suspended, Orange/Y02 have no Mali node or matching loaded modules.
  Y02 retains the expected out-of-tree taint from preceding work. No new KO,
  app, input injection or driver operation is performed. See the private
  `devfreq-refs-three-device-readonly-20261028.json` and
  [reference/queue scope](CHROMIUM_MALI_DEVFREQ_REFS_STATUS.md). These observations
  do not pass the new candidate's GPU/browser/fault acceptance; archived Image
  API evidence is not automatically admission on Orange's new boot.

- The [devfreq lifecycle follow-up](CHROMIUM_MALI_DEVFREQ_LIFECYCLE_STATUS.md)
  repeats only the explicit-serial read-only inventory on all three pens.
  Boot/config/taint and GPU ownership remain unchanged, with no named browser
  processes. No new module, app, driver transition or input injection occurs;
  patch0037 remains source/ARM64-aggregate evidence, not device acceptance.

- The [failed reset reference follow-up](CHROMIUM_MALI_RESET_REFS_STATUS.md)
  again records all three online with unchanged boot/taint/GPU ownership and no
  named browser processes. This is read-only inventory, not new KO execution;
  patch0038's matching source-kit/cohort and actual hardware tests remain open.

- The [matching reset cohort follow-up](CHROMIUM_MALI_RESET_COHORT_STATUS.md)
  links and independently reproduces all three KOs from its source archive.
  All three pens receive only a fresh read-only census: unchanged boot/taint,
  no named browser process, Orange/Y02 without a node and Y07's existing node
  preserved. New native-owner admission, installation and hardware acceptance
  remain pending; source reproducibility is not a device result.

- The [2026-10-27 physical readback follow-up](CHROMIUM_GPU_PHYSICAL_POWER_STATUS.md)
  verifies read-only PMU observer load/removal on Orange/Y02: GPU power-status,
  ACK and idle indicate off/idle even with request bit0. This is not a Mali bind,
  power transition or DMA-drain test. Both final observers and temporary files
  are removed; MiniApp/boot identities remain the same. Expected out-of-tree
  taint4096 remains until reboot. Y07 receives no observer/replacement module;
  its DT alone is checked in this batch and stock bound Mali remains untouched.
- Y07 has a stock `/dev/mali0`; test real scoped Mali plus CPU controls.
- Orange and Y02 have no Mali node outside an owned session. The measured
  [stock driver/browser batches](CHROMIUM_MALI_BROWSER_STATUS.md) pass both;
  [native supervisor ownership](CHROMIUM_NATIVE_GPU_SUPERVISOR_STATUS.md) now
  passes the new four-direction GPU package on Y02 as well. Orange is offline
  for that follow-up. These are explicit boot/ABI-bound development paths, not
  generic5.10.160 admission or completed fault/endurance/public acceptance.
  Y02's enabled DT alone is not evidence of a usable driver.
- The [resume/Home follow-up](CHROMIUM_STOCK_GPU_LIFECYCLE_STATUS.md) passes Y02
  ten normal GPU Home/restarts and the updated frontend's four directions.
  Earlier physical sleep failures are retained. Typed/passive controls identify
  the extra event as `ABS_MT_TOUCH_MAJOR` after injected UP left contact size20.
  Correcting the diagnostic release passes one then three consecutive normal
  touch/screen-off/wake cases, actual Mali/input and owned return. This is
  unload/rebind across host visibility, **not bound-driver system suspend** or
  fatal/endurance approval. Orange is offline; Y07's existing app is preserved.
- Do not load a KO just because `uname -r` matches. Do not modify kernel, boot,
  DT or firmware; do not unload stock modules or kill another application's
  native processes. Y02 initially had a separate `penchat-lvgl` application.
- Only install independent app`8001779591038450` after checking its registry
  and all data/package locations are unused. Preserve WPE`8001779591038449`
  and user data. Use local fixtures, not paid cloud games or Douyin.

## Input-Stream-Loss Batch, 4ce4d28

Evidence root (local, not a bundled runtime):
`/home/ls-jl/dictpen/chromium-artifact-archives/input-stream-cancel-20261025-cc/`.
`three-device-readonly.json` binds the measured ranges, boot IDs and helper hash.

| Device | Trial | Result |
| --- | --- | --- |
| Y07 | `candidate-y07`; `y07-ui-four` | Real evdev-overrun repair and four-direction Mali/UI subset pass; restored. |
| Orange | `orange-ui-four` | Four-direction CPU/UI subset pass; restored. |
| Y02 | `y02-ui-four` | Attempted, failed/restored at native-direction input admission; four-direction UI remains unverified. |

These are functional subsets, not complete IME/media/performance or public
release acceptance. See [input-gap scope](CHROMIUM_INPUT_GAP_STATUS.md).

Y07/Orange checks cover retained scanout marker pixels and aspect ratio, four
trusted corner clicks, failed-candidate two-finger replay, native menu controls,
portrait Tabs, themes/languages and controlled rotation restarts. Y07 also
requires actual advancing WebGL and scoped Mali maps. All output-direction
sessions are distinct; a successful build is not counted as these observations.

Y02 did present its native936x280 page through the cooperative plane, but never
obtained input-ready admission. Native scene log state3 means a fresh
`PEN_HOST_UNSUPPORTED` publication, not clear scene state3. Later normal display
sleep (`bl_power=4`) caused `onHide` and orderly host-stop143; do not call that
a browser crash. No test touch was injected before readiness. MiniApp216/birth89,
kernel taint0 and absent crash counter remained unchanged, and the foreign
`penchat-lvgl` process was not killed. Its plane was released by a normal Home
switch before the browser test.

Read-only `y02-framework-abi.json` binds local firmware ELF SHA256
`91e23dcef405d849e17757656cd2603ecc21cc9d20437bf38937c6b13b664a58`.
The38 adapter symbol offsets coincide with known Orange offsets, but four
implementation fingerprints differ: `WindowManager::dispatchTouchEvent` and
the top, bottom and left-back gesture handlers. Matching offsets alone cannot
authorize their protected-region rules. Next Y02 work must audit those actual
implementations, preserve unknown-firmware refusal, then rebuild the bridge and
repeat scene/control-center/keyboard and four-direction input checks. Do not
replace expected hashes blindly or report Orange/Y07 evidence as Y02 success.
The local firmware ELF is diagnostic material, not included in Git or runtime.

## Audited Y02 Firmware Follow-Up

See [the implementation proof and failed controls](CHROMIUM_Y02_FRAMEWORK_STATUS.md).
Only the bridge changes to `5abc793e...`; the engine, platform, Mali and MPP
remain the preceding batch's exact bytes. Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/y02-framework-20261025-cd/`.

| Device | Actual trial | Result |
| --- | --- | --- |
| Y02 | `y02-ui-four-v3`; `y02-host-scene-v2` | Four-direction CPU/UI subset and native control-center block/recovery pass; restored. |
| Orange | `orange-ui-four` | Four-direction CPU/UI regression pass; restored; original crash counter1 unchanged. |
| Y07 | `y07-ui-four` | New bridge's four-direction Mali/WebGL/UI regression pass; restored; stock GPU suspended. |

The old unsupported-firmware receipt remains failed, not rewritten. The new
profile is based on the exact ELF/function/constant proof, not changed expected
hashes alone. Y02 natural IME, capture, media, GPU and performance remain
separate unverified scopes; this table does not replace whole-device acceptance.
`three-device-health.json` confirms the same three MiniApp PID/birth/boot IDs,
taint0, no active touches, owned processes/planes/modules, installed test app or
host forwards after the trials. Foreign applications and WPE remain untouched.

## Dark Theme Border Follow-Up

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/dark-chrome-border-20261025-ce/`.
Final engine `438692b5028c...` updates the address/menu custom borders during
live theme changes. Full internal pages also paint a matching background behind
their rounded corners; Tabs/overflow retain their transparent dismissal area.
Only `pen_window.cc` and `pen_window_menus.cc` change in the engine. Platform,
bridge, Mali, MPP and memory-policy inputs remain the preceding batch's bytes.

| Device | Final trial | Result |
| --- | --- | --- |
| Y07 | `y07-ui-four-final` | Mali/WebGL, four-direction UI and light/dark round trips pass; restored. |
| Orange | `orange-ui-four-final` | CPU, four-direction UI and light/dark round trips pass; restored. |
| Y02 | `y02-ui-four-final` | CPU, four-direction UI and light/dark round trips pass; restored. |

Each trial validates six straight border samples and four corner-background
samples in both themes, in all four directions: 240 retained DRM pixel checks
across the three pens. The old `f73b528f...` capture fails the border oracle;
the border-only `a3404ec4...` intermediate still fails the corner oracle and is
not the final candidate. Both negative controls remain archived. Post-theme
half-menu captures retain the underlying webpage marker, not an opaque shield.

`npm test`, AMR builds, source/dependency replay, ABI and runtime checks pass.
`npm run check` exits0 with the existing optional cnpm recommendation. The final
health record confirms unchanged boots/MiniApp identities/taint/crash counters,
zero active contacts, released owned planes/processes/modules and removed test
apps/forwarding. Y07's stock GPU is suspended; Y02's foreign application remains
untouched. Orange/Y02's `penchat-lvgl` can reuse the former browser plane75;
the health check verifies its current framebuffer owner and DRM clients rather
than disabling a foreign plane merely because its numeric ID matches.
This is native-theme/UI acceptance, not new media, performance,
optical tearing, GPU-driver or public-release acceptance. WPE/user data remain
unchanged; the full Chromium adaptation goal remains open.

### Supplemental Control Outlines

`StyleChromeTextfield()` now applies the same explicit theme background and
rounded border to the address field, settings editor and JavaScript prompt.
History/bookmark actions, recovery buttons and native dialog actions no longer
inherit the platform's light outline. Danger borders and keyboard focus rings
remain unchanged. The production setters have a dedicated ASan/UBSan test;
its Views boundaries are mocks, not pixel-rendering coverage.

The supplemental build and retained DRM captures are under
`/home/ls-jl/dictpen/chromium-artifact-archives/dark-chrome-controls-20261025-cy/`.
Engine `d274a0153ca9...` and test AMR `b2550eb2c3e3...` are bound by the generated
manifest. The artifact includes the separately pending Profile-storage changes;
this UI batch does not certify their negative/error paths. Y02's
`y02-ui-four-final` and Orange's `orange-ui-four` each pass all four directions
and 80 light/dark border/corner samples (160 total). Both retain MiniApp identity,
boot/taint and crash-counter state, remove the test app and restore display-off;
no browser process, forwarding or owned GPU module is left behind.
The first attempt used an incomplete archived fixture directory and
failed before installation; the final trial uses the current repository fixtures.
Y07 is offline, so this supplemental build has no new Mali acceptance. Standard
tests, ARM64 ABI, notice discovery, runtime closure and AMR packaging pass.

## GPU Real-Source Sending Follow-Up

The [ordinary four-direction sender](CHROMIUM_REAL_SOURCE_SEND_STATUS.md#four-direction-gpu-follow-up-2026-10-25)
adds four fresh Y07 GPU camera/PDM-to-independent-host cases on the same438
engine and audited bridge. Native H264/Opus/DataChannel, real consent/Stop and
Home cleanup pass; failed controls and measurement repairs remain separate.
Evidence root is `chromium-artifact-archives/gpu-real-send-rotation-20261025-cf/`
under `/home/ls-jl/dictpen`. Orange/Y02 receive only read-only configuration,
audio/device-node/boot checks in this batch; neither gains GPU/codec acceptance.
No KO, kernel/DT, WPE data or ordinary user Profile is changed. Long calls,
physical media quality, continuous loader scope and complete public release
remain separate requirements.

## Independent GPU-Loss Follow-Up

The [four-direction ordinary recovery matrix](CHROMIUM_RTC_ENCODER_RECOVERY_STATUS.md#ordinary-independent-four-direction-follow-up-2026-10-25)
uses Y07's same stock GPU/438 engine and ordinary AMR. Each fresh case signals
only one proven owned GPU child, requires new presented GPU/native H264 output
and continued same-peer real capture, then physically stops and exits. Final
four-direction results pass; an earlier metadata-binding failure stays separate.
Orange/Y02 remain read-only and gain no new GPU/media acceptance. Evidence is
under `chromium-artifact-archives/independent-gpu-recovery-20261025-ch/` in
`/home/ls-jl/dictpen`. No kernel/module, WPE or user-store change occurs.

## Ordinary Y02 Lifecycle Follow-Up

The [native lifecycle record](CHROMIUM_NATIVE_CENSUS_STATUS.md#measured-y02-follow-up)
adds ten same-install native-layout Home cycles each for the unchanged ordinary
GPU package (actual `cpu-unavailable`) and CPU control (`cpu-off`). Both preserve
eight tabs/stacks and metadata, finish orderly, and pass the passive no-restart
wait. The CPU control also crosses a real log rename rotation without losing
the matching MiniApp renderer observation. Fresh test8450/data are removed;
MiniApp216/birth89, boot, absent crash counter and taint0 remain unchanged.
These CLI cycles do not accept physical launcher buttons, IME, media or Mali.
Y07 is offline; Orange receives read-only health checks only in this batch.

## Current e6 UI And Measured Y02 Media

The [toolbar lifecycle candidate](CHROMIUM_TOOLBAR_LIFECYCLE_STATUS.md) uses
engine `e6fc82ad5800...`, audited bridge `5abc793e...` and diagnostic AMR
`06a8dcaa80fd...`. Its actual2026-10-25 receipts are rehashed on2026-10-26:

| Device | Actual trial | Verified scope |
| --- | --- | --- |
| Orange | `toolbar-lifecycle-20261025-di/orange-four-v2` | Four-direction CPU UI, trusted input, theme/language, portrait Tabs, landscape lists and menu reversal; restored. |
| Y02 | `toolbar-lifecycle-20261025-di/y02-four` | Same four-direction CPU/UI scope using936x280 calibration; restored. |
| Y07 | Offline | No e6 Mali/UI/media/performance acceptance; older GPU receipts retain their own engine versions. |

These packages are GPU-capable with explicit GPU off for the no-Mali devices,
not CPU-clean releases or GPU tests. Each direction passes native scene admission
and stopped menu-pixel checks. MiniApp identities, crash counters and taint stay
unchanged; test8450, owned processes/planes and forwards are removed. Y02's
temporary wake helper restores its initial sleep and is deleted.

Separate8095-engine receipts add the previously missing Y02 media scopes:

- [HEVC](CHROMIUM_Y02_HEVC_STATUS.md): cold MP4 and MSE each complete60 synthetic
  Main8 frames with actual `PenMppVideoDecoder`/MPP-device evidence; WebCodecs
  verifies12 timestamp/luma/chroma frames. CPU graphics and VPU SHM output only.
- [System joint-AV](CHROMIUM_Y02_CAPTURE_STATUS.md): real960x720 NV12 camera and
  PDM `plughw:1,0` callbacks, independent stops, native Stop, revocation after the
  measured control-center gesture, owned service-loss isolation and orderly Home.
  Source format/volume restore; no raw media is saved or transmitted. This actor
  does not add a separate positive covered-scene assertion or encoding result.

As of the2026-10-26 read-only check, only Y02 is online, with the same boot,
936x280/270 configuration and no `/dev/mali0`. Orange/Y07 remain pending when
offline. This availability observation is not another functional test. Natural
IME, current-Mali, sustained/performance and public-release gates stay separate;
no kernel/KO, WPE or user-data change is made.

## Repeatable Procedure

1. Run `adb devices -l`; address every command with `adb -s <serial>`. Offline
   devices remain explicitly pending; never redirect their tests to another pen.
2. Verify architecture, boot ID, cfg, touch slots/ranges, active applications,
   free space, DRM planes and GPU state before installation. Revalidate identity
   and permissions before injection; do not overlap a user's physical touches.
3. Run collectors sequentially: their host fixture/CDP ports are shared. Record
   per-device package hash, actual renderer, directions and unsupported cases.
4. Always inspect each receipt, including failures. Verify owned browser/helpers,
   input contacts, forwards and planes are released; MiniApp identity, taint and
   original modules remain unchanged. Restore Home without globally cleaning
   unrelated apps. Update this matrix with evidence, not optimistic status.
