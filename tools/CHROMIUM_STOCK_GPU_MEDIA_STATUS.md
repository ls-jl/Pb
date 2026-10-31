# Normal Stock-GPU Browser Media

2026-10-29, parent `b3a5126`. Continues the
[source-rebuilt normal cohort](CHROMIUM_GPU_THERMAL_CLIENT_FAILURE_STATUS.md),
not a replacement kernel, driver, browser engine or memory strategy.

## Latest Idle Client Integration, After a97b7a6

The [private encoder client](../chromium/mpp-driver-patches/README.md#idle-client-controls-2026-10-29)
now uses the independently pinned bounded-idle helper for explicit reset
fallback, distinguishes rejected preflight from uncertain posted writes, and
rejects existing leases before reset MMIO. File operations pin their module;
busy helper exit stops the tested common teardown. Actual client bodies plus
the complete helper pass12 positive/three old-code/nine mutation controls under
sanitizers, with separately compiled source-matched ARM64 objects and matching
interface hashes. No KO is produced or loaded. Ordinary domain-PM can still
call the stock provider; task/IRQ/DMA/RCB and binding lifetime remain open.
This is not browser hardware encoding, physical fault recovery or Linux-unbind
cancellation. Exact receipts and remaining gates are in the source guide.

Y02/Y07 only receive read-only checks; boots and MiniApp identities are
unchanged, no named browser/candidate module is running. Orange is offline.
No device data, stock driver, package or runtime is replaced. Existing GPU/
decoder browser results retain their original scope. Active-browser GPU fault
recovery and independent browser/capture acceptance must continue separately,
not wait indefinitely for every experimental encoder gate.

## Earlier Independent Idle Follow-Up, d9745d5

The [independent idle component](../chromium/mpp-driver-patches/README.md#independent-idle-controls-2026-10-29)
implements private-binding admission, active-use PM borrowing, VEPU-only hiword
requests, bounded two-sample completion and retained-owner retry.63 full-source
ASan/UBSan cases and13 mutations pass; a separate source-matched ARM64 object
imports no vendor-idle/resume/suspend API. This helper is **not yet wired into
the encoder or browser**. Existing encoder patches still use the vendor path;
do not claim physical fault recovery, a new KO or current browser acceptance.
Full source-enabled `npm test`/`npm run check` exit0; exact receipts and existing
optional skips/advisories are recorded in the source guide.

Y02/Y07 receive read-only checks with unchanged framework identities and
VI12/VEPU10 values; no module/process/plane is created. Orange remains offline.
Caller/factory lifetime, clocks, activation, DMA/IRQ and client-close recovery,
ABI/link/admission and actual media remain required. Existing normal GPU/decoder
results and WPE/user data keep their original scope and remain untouched.

## Reset/Rate Backend Follow-Up, 797fca7

The [actual backend patch](../chromium/mpp-driver-patches/README.md#resetrate-backend-controls-2026-10-29)
checks task-owned reset, GRF, soft/hard reset and IOMMU failures; availability
and ISR metadata no longer report failed retirement as available. No-policy
firmware keeps assigned rates, and configured setters propagate errors without
publishing failed metadata.52 actual-source cases,11 old-code failures and
13 mutations pass; the expanded power/probe suites and source-matched ARM64
aggregate also pass. Providers/MMIO/atomic/locks remain explicit host boundaries,
not physical reset, IRQ/DMA or hardware encoding acceptance.
Full source-enabled `npm test` and `npm run check` exit0; the source guide
binds exact logs, skipped external suites and existing environment advisories.

Static supplied-source and retained Y02 Image evidence exposes a vendor PMU
idle-timeout path to `panic`. No provider/fault is invoked. Returned-error tests
cannot qualify that behavior; bounded owned idle and initial activation,
quarantine/IRQ/RCB/input/ABI work remain required before any encoder load. This
does not invalidate or replace earlier normal GPU/browser receipts.

Orange remains offline/pending. Y02/Y07 only receive read-only checks, retaining
original framework identities, stock drivers and data. No new KO, engine,
runtime or AMR is installed. Full browser/media/capture/release goals remain.

## Task-Power Follow-Up, 3bd93f4

The [private encoder's task-power patch](../chromium/mpp-driver-patches/README.md#task-power-controls-2026-10-29)
binds PM/clock/wake references to a task and returns start errors through the
real worker/default/slice/poll GET paths. Started work is not retired as a
pre-start failure; unknown retirement retains its queue owner. Actual-source
ASan/UBSan checks cover64 candidates,11 old-code failures and nine mutations;
the prior probe suite and matching ARM64 aggregate also pass. Reset and run
providers/IRQ/DMA are still explicit host boundaries, not hardware acceptance.
Actual reset/frequency backends, active fault/RCB teardown and quarantine
recovery remain necessary before any new driver load. No production binary
or AMR is rebuilt or installed by this source-only batch.
Full source-enabled `npm test` and `npm run check` exit0; exact logs and
unchanged optional skips/advisories are bound in the source guide.

Orange disconnects before the new live-symbol census; its current status is
pending, not approved from retained receipts. Y02/Y07 remain read-only, with
unchanged MiniApp identities, no named browser/candidate modules and Y07 stock
GPU suspended. No user data, WPE or stock driver is changed. Full browser,
capture, independent RTC, lifecycle and release requirements remain active.

## Encoder Probe Follow-Up, fd985ba

The [isolated encoder's initial-probe patch](../chromium/mpp-driver-patches/README.md#initial-probe-controls-2026-10-29)
now checks exclusive MMIO, required IOMMU, PM and all three clocks before HW-ID
read/publication. It balances quiescent probe references and refuses invalid
RK3562 metadata or identity. Actual-source ASan/UBSan tests pass56 scenarios,
ten old-code contract failures and nine guard-removal controls. A new ARM64
aggregate matches all four host-tested full source files;160 real stock export
dependencies resolve, with the ungenerated `__this_module` still unresolved.
This remains compile-only, not an admitted KO or browser encoding result.
Full source-enabled `npm test` and `npm run check` exit0; exact logs, unchanged
optional skips/advisories and receipts are recorded in that source guide.

Three fresh read-only checks retain original device/MiniApp identities and no
named browser/candidate modules. Y07's stock encoder/GPU and occupied8450 data
are preserved; Y02 still has only loopback. No runtime/AMR/driver/plane is
installed or replaced. Reset activation, active-task PM/run errors, IRQ/DMA
drain, full ABI and userspace routing remain open before any new encoder load.
Earlier GPU/decoding receipts below keep their exact artifact scope. The full
browser goal is not narrowed to this source milestone.

## Collector Admission Repair

The rotation collector previously prohibited all native-owner media actions,
and its H264 preflight required CPU-copy capability even for GPU rendering.
That capability is only used by the supervisor when graphics acceleration is
off. It is not proof of the active output path.

The new gate admits exactly one isolated H264 or HEVC-MSE workload with the
measured Orange/Y02 serial/profile, native GPU owner, fixed loopback fixture,
600-second diagnostic package and no startup override or WPE-data import.
Lifecycle/trace/remote-host/foreign-owner combinations remain refused. GPU
playback still must prove actual MPP, `output=dmabuf cacheable_requested=0`,
scoped Mali maps, pixels and retained DRM geometry. CPU tests still require
their cached-SHM capability and actual SHM evidence. No acceptance threshold,
driver allowlist, codec implementation or runtime policy is relaxed.

New tests fail first against the missing gate/preflight, then pass through the
actual functions and CLI before device IO. Existing lifecycle, media-route and
pixel checks pass. Frozen-code `npm test` passes; log SHA256:
`a19257131254774244ff167674e37017527de5efb8347b5382acc0ca4261d487`.
`npm run check` exits zero with its existing cnpm advisory.

## Fixed Production Inputs

The existing normal runtime/AMR is revalidated read-only and reused:
`pen-m150-e6fc82ad5800-b08e647d59bdfa06`, app8450 package `miniapp-kmz8h6yv`,
AMR SHA256 `bd8e505d933440ad58798734d89013cb249fdc3a0d3c0cab20b3fcc2aafab43c`.
No production source or binary changes, new Ninja build or repackaging is
claimed for this collector batch. WPE, kernel/boot/DT, GPU userspace and user
data remain untouched. Y07's occupied8450 data is not overwritten.

Fresh generated fixtures under `/srv/wpe-build/chromium-pen/fixtures` are
`stock-media-h264-20261029-a` and `stock-media-hevc-20261029-a`. They contain
controlled H264720p30 and HEVC Main8 adaptive representations, plus exact
tracked HTML/JS snapshots. Only the explicit route allowlist is served; source
manifests are not routes. These are not camera/microphone or paid-game sources.

## Initial Hardware Evidence

Private receipts under `/srv/wpe-build/chromium-pen/logs`:

| Case | Result | Receipt SHA256 |
| --- | --- | --- |
| `stock-media-h264-orange-20261029-a` | Four directions pass; restored, module guard verified, test app/owned modules removed. | `12342e3f3a4c740bf8268581af1ac0823ada29fd4637b0f04bfb0f9ef1b26dbc` |
| `stock-media-h264-y02-20261029-a` | Failed RTC sampling; restored and owned modules/test app removed. Not RTC acceptance. | `5e70b035b6ec32a0072bf5d0985e21ee920193164a56784a5c931aedc5c8a0cd` |

Orange verifies local720p H264 and local-peer H264/Opus/DataChannel in each
direction. Actual decoder logs show DMA-BUF, with native MPP progress and
scoped GPU/device ownership; retained scanout's three RGB samples are
33/150/243 and geometry/letterbox checks pass. The RTC canvas source is
320x180/15fps, not720p. Native mode observes307 decoded frames,312 presentation
callbacks,1022 audio packets and eight exact echoes each way; these are
distinct counters, not a zero-drop or frame-conservation claim. Audio RMS is
upstream of gain, not acoustic-volume proof. Hardware encoding is not approved
by these receive/loopback checks; no native encoder-ready log is observed.

Y02's file decode passes, but RTC has zero video/packet/echo evidence before
the original `No diagnostic source/decoded color sample` failure. Its `new`
connection fields are fixture defaults, not direct proof of the ICE state;
sampling begins only after setup finishes. The native log contains mDNS startup
and NV12 allocation errors. A later read-only network census finds only `lo`
on Y02, versus a WLAN IPv4 interface on Orange. This does not establish which
error caused the failure, when WLAN disappeared or whether a user disabled it.
No Wi-Fi module/service is unloaded or modified. Preserve this failed receipt;
improve setup-stage evidence before another targeted attempt.

Independent-peer/current-cohort fault recovery, actual native encoding,
capture, performance/endurance and public-release gates remain open. No phone,
live Douyin or paid cloud session is used. The complete adaptation goal
remains active.

## HEVC Main8 GPU Follow-Up

Both measured stock-owner devices complete the same independent trials:

| Receipt under `/srv/wpe-build/chromium-pen/logs` | SHA256 |
| --- | --- |
| `stock-media-hevc-orange-20261029-a/receipt.json` | `995830e73985ba4a340524d4cb8908f9dfbb57e1b1d10bdbe635c3121b29dcfc` |
| `stock-media-hevc-y02-20261029-a/receipt.json` | `6f166b4c52462d2f2f505888061fd73446d3f5a158eb27b71fcea7e1811e664d` |

Both outcomes are `verified-four-direction-native-stock-gpu-hevc-mse`. The unchanged
normal AMR, source-bound module owner and official MPP decoder are used in
native/90/180/270. Every mode observes six HEVC decoder initializations with
`output=dmabuf cacheable_requested=0`, native decoder frame reports and scoped
Mali maps. The720p/360p adaptive sequences include seeks, pause/resume, EOS and
restart. Two stopped scanout captures per mode match the verified source frame
barcode and letterbox, not only an HTML screenshot.

Observed native/90/180/270 presentation-order samples are782/747/747/750 on
Orange and754/720/722/722 on Y02, with zero reported backwards or invalid
timestamps. These are bounded presentation-order
observations, not a claim of zero dropped frames or continuous optical capture.
Each device has four distinct browser sessions. Both actors return the owned
modules, disable their plane, remove the fresh test app and report restored=true
with module_guard_verified=true. WPE/user data and the MiniApp primary remain
untouched. This is decoding/adaptation/rotation acceptance only: no HEVC
encoding, live peer, capture, fault or long-duration approval.

## Setup Failure Evidence

The real media collector now checks trusted activation, sustained presentation,
RTC/DataChannel/audio progress and the actual compositor before attempting
texture readback. Thresholds are unchanged. A stalled setup must not be
misreported as an empty color sample. The fixture records the current awaited
setup phase; these are diagnostic phases, not substituted ICE state or a new
connection timeout. Direct tests of the collector mock only CDP/HTTP/clock
boundaries and cover stalled setup, missing echoes, valid pixels and advancing
media with invalid pixels. The last case still fails.

The H264 `stock-media-h264-20261029-b` fixture retains the original encoded
MP4 bytes and recipe from `a`, with the new tracked HTML snapshot. It is not a
new encoding or a changed production runtime. Earlier receipts remain intact.

Y02's targeted native-only `stock-media-h264-y02-20261029-b/receipt.json`
has SHA256 `57d3841f8dac69f40b69bc40c46f3352a282232905e0db5e936461574d9eeed4`.
It fails, with restoration, module return and test-app removal verified.
Local file decode again advances beyond600 native decoder frames. RTC reaches
`phase=running`, proving the awaited SDP setup completed, but presented/decoded
video, packets and echoes remain zero with both sampled connection states
`new`. The final census still sees only `lo`; the native log records mDNS
startup failure. The NV12 allocation error is also retained, not silently
discarded. This evidence localizes a pre-media/connection failure but does not
prove its ultimate cause. Do not call this RTC success or change GPU output
policy to mask it. Preserve the failed receipt before an isolated candidate/
network control. No Wi-Fi driver or service is changed.

The two original negative collector tests fail before the ordering repair;
all four current tests pass, including invalid pixels. Full `npm test` passes
with the final code (including applicable actual-source ASan/UBSan checks):
`stock-media-activity-npm-20261029-b.log`, SHA256
`841981dd9b5c16352ff948803cba3495189df18d7ee27ba1a7878dc4d574d81a`.
`npm run check` exits0 with the existing optional cnpm recommendation; it is
not a warning-free environment report. No new engine build is needed for this
diagnostic-only change, and the original sealed AMR remains unchanged.

## Stock Encoder Boundary

Read-only three-device receipt:
`/srv/wpe-build/research/mpp-stock-20261029/inventory.json`, SHA256
`e1d6720547be16dcc7600259d88730259c4bac4df3f705b23f79568e1baf061c`.
This is not module admission or hardware encoding acceptance. Orange is in
the owned HEVC trial during this census; the census is not its final cleanup.

Orange and Y02's pulled `/system/lib/modules/rk_vcodec.ko` files are identical:
207312 bytes, SHA256
`a8b4065858351f858167569e097ce56b8682882b1b47dae7d698169c4052dd75`,
srcversion `90CC72D841E227FAB4A114B`, recorded MPP version `0d40b4ed5cee`.
Their ELF export-name section contains exactly `rockchip_rkvdec2_driver`,
`rockchip_vdpu2_driver` and `rockchip_jpgdec_driver`. MPP core functions are
present as local live-module symbols but are **not module exports**. The live
trees omit `rkvenc@ff360000`, leave its `iommu@ff36f000` disabled and register no
encoder driver. No stock module is unloaded, replaced or copied into Git.

Y07 instead has the enabled encoder node/IOMMU and registered RKVENC
`0x50603313`; its existing8450 data and built-in GPU/MPP drivers are preserved.
This census does not revalidate its earlier browser encoder results.

The supplied non-Android source is
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`.
Its `drivers/video/rockchip/mpp/Makefile` links encoder, service and common
objects into one `rk_vcodec`; `mpp_rkvenc2.c` calls the non-exported core APIs.
`mpp_common.c:mpp_attach_service()` also shares the service task queues and
reset groups. Three configured queues do not prove a usable/exported add-on
ABI. Consequently an encoder-only KO cannot simply import these core symbols.
An independent service would need its own audited queue/reset/device lifetime,
distinct userspace routing and temporary node/IOMMU ownership, not a kallsyms
function-pointer bypass or replacement of the stock service. This boundary
does not prove the encoder silicon is absent or all module approaches
impossible. No such module is built or loaded in this batch.

The pinned official MPP source selects `vepu540c_no_hevc` for RK3562. Retain
that explicit HEVC-encoding limitation; do not advertise HEVC encoding from
successful Main8 decoding. Complete capture, native encoding, independent RTC,
endurance and lawful-release verification remain part of the active goal.

## Y07 Component Control And Final Return

Without replacing Y07's occupied app, `stock-media-codecs-y07-20261029-a`
executes the source-bound official MPP diagnostic and production encoder C API
from their isolated temporary directory. Receipt SHA256:
`a46a9ddea19434d70d7eff54974386f29a7fd486a99f10302b7e32cbe28d75bf`.
The decoder/encoder candidate manifests equal the manifests embedded in the
sealed normal runtime. The diagnostic builder reuses its fingerprint-matching
probe; it does not rebuild Chromium. Both component directories separately pass
AArch64 ABI/closure checks through GLIBC2.36/GLIBCXX3.4.29.

Official H264 encode/decode completes12 synthetic frames with pixel markers
and EOS. Independent Main8 input decodes12 frames with markers/EOS. H265
encoding returns the exact pinned RK3562 unsupported result, **not a pass**.
The production H264 adapter completes two cycles,72 encoded/decoded frames,
ten keyframes and two rate changes. The existing actor verifies original
MiniApp/camera-service identities, empty encoder sessions, owned-process return
and unchanged taint0. It does not capture/save real camera/microphone media,
load/unload modules or alter the installed app. `browser_accepted=false` remains
explicit: this is not current-browser capture/send or WebRTC acceptance.

Final three-device read-only records under `/srv/wpe-build/chromium-pen/logs`:

- `stock-media-final-health-20261029-a.json`, SHA256
  `0c040cd68f07ebf8145de3c86814d9d3af206376e9c1fe4ecd5c7de046073356`:
  original boots and MiniApp identities, no named browser/codec processes or
  candidate modules, no host forwards. Orange/Y02 have no Mali node; Y07's
  original node and empty encoder sessions remain. `adb reverse --list`
  returns `error: closed` on these firmware versions; it is recorded as an
  observation failure, not proof of an empty reverse list. These actors use
  their owned HTTP bridge rather than ADB reverse.
- `stock-media-final-drm-20261029-a.json`, SHA256
  `a25585fddc0447f4f15c0630848927d7394358d777d34ff088019f909bfb5849`:
  plane75 FB0/CRTCnull on all three, MiniApp-owned plane54 preserved and Y07's
  resolved stock GPU device `ff320000.gpu` runtime-suspended. The first health
  record's guessed GPU-PM path was absent, not treated as suspended; this
  supplemental record resolves the real device before reading PM state.

No user data or paid/live service is used. Native encoder enablement on
Orange/Y02, Y02 RTC network/candidate diagnosis, current-browser capture/send,
faults, endurance/performance and complete public delivery are still open.

## Candidate Enumeration Control, After cbaa80a

The diagnostic fixture now snapshots each peer's real connection/ICE/gathering
state, candidate totals, end-of-gathering events and at most eight numeric error
codes. Snapshots are independent copies, available even before the statistics
timer starts. No candidate addresses, SDP, STUN URLs or input text are recorded.
The production networking policy, permissions, driver and engine are unchanged.
The real fixture runs in the Node test with WebRTC/audio/DOM boundaries mocked:
missing fields fail before this change; counts, errors, copy isolation and
privacy checks pass after it. This is not a simulated hardware acceptance.

The `stock-media-h264-20261029-c` snapshot uses the same encoded file/recipe,
fresh tracked HTML/JS and the unchanged normal AMR. Independent native-only
controls under `/srv/wpe-build/chromium-pen/logs` show:

| Receipt | Observed outcome | SHA256 |
| --- | --- | --- |
| `stock-media-h264-y02-20261029-c/receipt.json` | Failed; zero candidates on both peers, `gathering/new`, no RTP/DataChannel progress. Restored and removed. | `0bdf4dc83a3bfc2bbe66f2c9e54a775ac26a6d50bbbf7f0d506ae8fdc0ba3f07` |
| `stock-media-h264-orange-20261029-c/receipt.json` | Passed native-only; candidates3/1, both gathering complete/ICE connected, decoded318/presentation319, eight exact echoes each way, actual MPP DMA-BUF and retained DRM pixels. Restored and removed. | `7d9e9a3fef593f5c93ece7d03777ef1b33a2127de57379e6e386b670e1e1b4f1` |

Y02 still exposes only `lo`; Orange has WLAN. The fixed Chromium source skips
loopback addresses in `net/base/network_interfaces_linux.cc`, and Blink adds
explicit RTC loopback networks only when `AllowsLoopbackInPeerConnection()`
permits them. This supports investigating interface/candidate enumeration
before changing decoding, but is not a controlled Wi-Fi or loopback-switch
causality result: the pens also differ. No Wi-Fi service/module, ICE policy,
test-only loopback switch, memory budget or codec path is changed. Preserve the
Y02 failure and do not keep rerunning media until a relevant input changes.
Orange's result is synthetic same-browser receive/loopback, not hardware
encoding, independent-peer/capture, endurance or four-direction acceptance.

The isolated encoder-service [compile controls](../chromium/mpp-driver-patches/README.md)
add a possible path around the stock MPP private-API boundary without replacing
the stock service. They produce no KO or hardware result. All lifetime/ABI/
temporary-node/userspace-routing gates listed there still apply.

Full `npm test` passes for the final code; log
`stock-mpp-rtc-npm-20261029-a.log` SHA256
`58974d6f0e93e0beea1e08a4f9f518f9d4af4a7e189d1a573c991c1ee1c03c34`.
The sealed AMR remains
`bd8e505d933440ad58798734d89013cb249fdc3a0d3c0cab20b3fcc2aafab43c`;
no new production build/repackaging is claimed. `npm run check` exits0 with
the existing optional cnpm recommendation.

Final `stock-rtc-encoder-final-health-20261029-a.json` SHA256
`17d5d165c21a85b8e3d845d95d126ddd9351d84ece68aa7ff047d172553f5b72`
records the original three boots/MiniApp PID-birth identities, unchanged taint,
no named browser/codec processes, candidate modules or host forwards, plane75
disabled and MiniApp plane54 retained. Orange/Y02 have no Mali node outside an
owned session; Y07's stock GPU is suspended and encoder sessions empty. WPE and
all existing user data remain untouched. The complete goal remains active.

## Mandatory Encoder Acquisition Follow-Up

The isolated [encoder candidate](../chromium/mpp-driver-patches/README.md#mandatory-acquisition-boundary)
now rejects failed/duplicate clock acquisitions and failed exclusive reset
lookups, preserves deferred-probe errors, fixes its RKVENC2 GRF slot and
propagates policy errors. Actual-function ASan/UBSan45/42 scenarios, six old
contract violations, six guard-removal controls and a fresh ARM64 compile pass;
the tested full C files are byte-identical to the compiler inputs. Complete
policy ownership, powered activation, probe/DMA unwind and real loading remain
unaccepted. Live Y07's absence of OPP/supply metadata establishes the no-DVFS
compatibility case addressed by the following source-only patch. This does not
simply suppress initialization errors or modify the stock driver.

This follow-up only re-reads all three pens; it adds no browser/media/device
acceptance or new AMR. The source README records exact receipts, current Image
export checks, full source-enabled `npm test` and remaining steps. All earlier
media failures and scope limits above are preserved, not converted into passes.

## Optional Encoder Policy Follow-Up

The source [policy classification](../chromium/mpp-driver-patches/README.md#optional-policy-classification)
now permits the measured empty-policy case without OPP/regulator/monitor
registrations. Declared fixed supplies remain explicitly unsupported until an
owned implementation exists. Configured policies require a declared core rail
and a valid enabled descriptor before registrations; mandatory backend errors,
including deferred probe and configured `ENOENT`, are not recast as absence.
Actual policy/remover/init-chain tests cover40+40 cases and nine new negative
mutations; prior acquisition tests remain. Full C source files match the fresh
ARM64 object inputs. This is not powered activation, backend cleanup, an
encoder KO or browser media acceptance. The source README keeps exact evidence
and all remaining loader, PM, DMA, routing and public-delivery requirements.
The final source-enabled `npm test` passes; the source README records its hash
and the new aggregate/source-binding receipts. Three fresh read-only pen
observations preserve the same boots/PIDs and Y07's empty policy metadata.
No test driver is loaded and no new browser/codec/capture acceptance is claimed.
