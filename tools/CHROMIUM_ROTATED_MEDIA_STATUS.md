# Native Media Rotation And IPC Cleanup

For the later history-fixed `d14ca5f52376...` CPU/GPU sixteen-workload rerun,
see `CHROMIUM_CURRENT_MEDIA_STATUS.md`. This report retains its original
engine/AMR scope and failed evidence; it is not silently updated to a new build.

## Scope And Candidate

2026-10-15, first aarch64 X7 and reserved MiniApp 8450, with MiniApp running
throughout. WPE, user stores and firmware are unchanged. Only the native
supervisor ELF changes; the reused Chromium engine is still `1af20c688696`.
No Ninja/engine rebuild, run.sh lifecycle or media-protocol change is involved.

- CPU runtime: `pen-cpu-m150-1af20c688696-f18c41ac`, 77 validated AArch64 ELFs.
- GPU runtime: `pen-m150-1af20c688696-e44dd87f`, 85 validated AArch64 ELFs.
- Both use the official-API direct MPP experiment, without the disputed plugin.
  CPU cached SHM output remains explicit; GPU must use DMA-BUF without requesting
  the cached CPU allocator. Software-only default selection is unchanged.

## Actual Bug And Fix

Native audio-library initialization can leave an empty `pulse/` inside the
supervisor's private per-generation IPC directory. After media playback,
rotation code 72 was overwritten by cleanup error 93 because the parent could
not be removed. Viewport/DRM geometry was not the cause of this restart failure.

Cleanup now accepts only an empty, owner-matching, mode-0700 directory named
`pulse`, inspected without following links and removed without recursion.
Unknown entries, nonempty directories, ordinary files, links and incorrect
permissions remain untouched and fail cleanup. The existing parent FD/inode
ownership check and child-exit prerequisites remain in force.

The real supervisor test first reproduces code 93 for an empty directory, then
passes under ASan/UBSan after repair. Fault fixtures preserve foreign/symlink,
nonempty, wrong-permission and unknown content. A three-child 73/75/74 sequence
removes each empty directory while retaining the supervisor identity.

The rotation collector also uses the strict shared PID-record parser for stop:
a removed/malformed identity refuses termination instead of raising ValueError
and aborting the remaining cleanup. A missing record never authorizes PID-only
killing. Real device evidence below requires orderly resource cleanup separately.

## Test Method And Failed Evidence

The real rotation menu drives native, 90, 180 and 270, then returns to native.
Each direction first checks raster corner markers, circle geometry and trusted
touch, then navigates the single active WebContents to local H.264 and generated
receive-only H.264/Opus/DataChannel fixtures. Start uses physical evdev input;
CDP only navigates fixtures and reads diagnostics. No paid game or live site is used.

Each workload requires advancing presented frames, actual MPP libraries/device
and native frame reports, expected compositor mode, scoped process mappings,
bounded PSS+SwapPss and system headroom. Original-source RGB and owned retained
scanout samples are checked at three interior points plus the expected
object-fit letterbox, in the actual output direction. No full-screen stretch
can pass this letterbox/geometry check.

Source SHA256: `a8620091ae70b20f09b5bec01fe33059814e616625ff0ef0973ff879647b2a88`.
It is a 30-second 720p30 High/B-frame clip with a moving header and known center.
Source codec, duration and independently decoded center are checked before install.

- `rotated-media-cpu-20261015-a` fails an incorrect ordinary-colorbar fixture;
  its receipt remains failed. The controlled-source gate prevents recurrence.
- CPU `-b` discovers the real empty-directory bug. Its original collector also
  fails parsing the already-removed PID record; `failure-cleanup.json` records
  independently verified recovery, not an invented successful media receipt.
- `rotated-media-gpu-20261015-a` fails an incorrect NV12-header assumption.
  `VideoFrame(video)` exposes a converted BGRX texture on this GPU build. No
  decoder/runtime change is made to satisfy that assumption.

CPU NV12 headers are compared to independently decoded source at the actual
timestamp with the existing maximum two-value tolerance. GPU records BGRX
dimensions and timestamp grid plus RGB/scanout checks; it explicitly does not
claim access to original NV12 bytes or full-header equality. RGB tolerances
are unchanged. Collector fixtures reject wrong format, geometry, colors,
letterboxing, missing output initialization and unsafe package/preflight inputs.

## CPU Device Evidence

`rotated-media-cpu-20261015-c` passes all four directions and all eight media
workloads. Four local headers match exactly (maximum error zero); RGB error
is one, including retained scanout. Every letterbox sample is `(32,33,36)`.
Local presented frames advance from 34–35 to 577–581; RTC from 14–16 to 289–290,
with connected peers, Opus output and eight DataChannel messages each way.
All actual decoder outputs are cached SHM and no Mali is mapped.

Ready times are 1.143/1.267/1.493/1.070 seconds in native/90/180/270 order.
Sampled owned PSS+SwapPss ranges 221024–251572KiB; minimum MemAvailable is
293232KiB. These are bounded diagnostic snapshots, not continuous peaks or a
formal frame-latency comparison. Cleanup restores MiniApp identity, removes
the test app/forwarding/server/children, releases plane75 and keeps taint zero.

## GPU Device Evidence

`rotated-media-gpu-20261015-b` remains **failed**. Native local/RTC and portrait
local playback reach their pixel, decode and mapping checks; after portrait
RTC, the separate scope collector rejects missing/unreadable process maps.
The original receipt and stderr are retained. It did not collect enough identity
context to distinguish an exiting service from another read failure, so no cause
or four-direction GPU success is inferred. Readability checks are not weakened.

The native-to-90 restart after actual playback now completes, which confirms
that specific empty-directory repair on the GPU path too. This is narrower
than a complete Mali media matrix. Remaining GPU directions need a subsequent
stable, fully identified mapping observation and passing full trial; do not use
CPU results or the earlier WebGL-only four-direction suite as a substitute.

### Subsequent Identified Observation

`rotated-media-gpu-maps-20261015-a` now passes all four directions and eight
local/RTC workloads using the **same sealed GPU AMR** above. No engine, driver,
decoder, runtime memory policy or image tolerance changes were made to obtain
this result. The previous failed receipts remain failed.

The collector had a separately reproduced record-framing bug: Linux escapes LF
inside mapped filenames but leaves other control/Unicode separator characters
as data. Python `splitlines()` incorrectly splits those valid records. A real
host mmap/proc regression first fails, then passes with LF-only framing across
eight separator types. Empty/unreadable maps, PID reuse/death/suspension and
incomplete memory counters still fail. Actual CLI success/failure, private
0600 observation files and refusal to overwrite evidence are also tested.

Each media check now records PID/role, before/after identity, read phase, LF
versus legacy record counts and separator counts. All eight device observations
are complete with unchanged live identities, scoped Mali and valid counters.
No separator anomaly occurs in this particular run, so the old device failure
is **not retroactively attributed** to the reproduced parser bug. Mappings prove
loader scope, not GPU composition/decode; the separate real WebGL/compositor,
MPP/device/frame and pixel gates also pass.

- Local presented frames: 32–34 to 556–559; RTC: 13–16 to 293–295, with connected
  peers, Opus/active PCM and eight DataChannel messages each way.
- Every actual H.264 initialization selects DMA-BUF and requests no cached CPU
  allocator. Source/decoded RGB and three retained-scanout interior samples per
  workload match exactly; all letterboxes are `(32,33,36)`.
- GPU public VideoFrame readback remains BGRX with valid geometry/timestamp grid;
  original NV12-header equality is explicitly not claimed.
- Ready: 3.045/2.774/2.765/2.539s in native/90/180/270 order. Sampled owned
  PSS+SwapPss: 280547–315713KiB; minimum MemAvailable: 282584KiB. These are not
  continuous peaks, three-repeat comparisons or startup/performance promotion.

MiniApp identity survives the trial. App, children, fixture server, forwarding,
owned modules and plane75 are released. `maps-record-framing-recovery-20261015.json`
additionally checks IPC namespaces are empty **before** a normal reboot and
verifies stock MiniApp and taint zero afterward. No cloud-game or live-site time
is used. The remaining scope is second SKU/textarea, longer/performance and
all-frame/physical-camera acceptance, not this first-SKU four-direction media gate.

## Artifacts And Limits

AMR SHA256 (CPU, GPU respectively):

```text
5357072c053c87bb7eac39e4c959c5dc5374443aeea8009a44fbf130abfe8b93
4a87ae8f7ad0f36ebfcc592bbd1156fb9e3a225120f92624c08ee55f3a8b0dd1
```

Full npm, source/overlay replay, ABI/closure, archive integrity and both native
launcher rejection gates pass. Raw receipts/captures, red/green sanitizer logs
and recovery records remain under `/srv/wpe-build/chromium-pen/logs`.

`rotated-media-recovery-20261015.json` verifies no browser children, owned modules,
IPC namespaces, forwarding, test app or active plane75 before normal reboot.
After reboot the stock MiniApp is running with kernel taint zero. Reboot is not
used to hide outstanding IPC cleanup or forcibly unload a module.

The two stage-prune reports remove only AMR byte/hash-identical copies: 28
generated trees, 3961722078 logical bytes. Sealed packages, source, SDK, current
runtimes, failed evidence and rollback artifacts remain. Other projects' caches
and runtime environments are not removed.

Second SKU/textarea, longer media/performance sessions, all-frame/physical-camera
validation, Guest state through engine restart and public sandbox/license gates
remain open. The absolute 50ms P95 requirement is not promoted by these functional
checks. Chromium remains an independent private test app, not the WPE default.
