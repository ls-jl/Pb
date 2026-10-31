# Native Mali Comparison And Driver Cadence

## Actual First-SKU Trials, 2026-10-15

Three independent app installations used the same engine, native Views shell,
960x222 content viewport, visible toolbar and deterministic 30Hz scroll fixture
as the CPU baseline. MiniApp stayed running/unpaused during each trial. GPU
composition and real scoped mappings were checked, not inferred from a switch.

Private receipts: `/srv/wpe-build/chromium-pen/logs/native-gpu-performance-20261015-{a,b,c}/receipt.json`.

| Trial | KMS Commits/s | KMS P95 ms | Over 50ms | Median PSS MiB | Peak PSS MiB | CPU, One Core |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| a | 29.98 | 34.19 | 4.32% | 264.73 | 269.12 | 75.91% |
| b | 29.92 | 50.95 | 5.21% | 263.55 | 268.33 | 76.44% |
| c | 30.02 | 34.23 | 4.84% | 262.20 | 267.13 | 74.74% |

Page updates remain about 30.03/s, RAF about 58.77/s, page-update P95
34.4–34.6ms. KMS P99 remains about 51.10ms. SwapPss is zero. System available
memory minima vary 296.64–346.45MiB; PSS collection wall time is 299–304ms.

The CPU trials had KMS median about 34.05ms, over-50ms intervals 11.27–11.48%,
median PSS 218–219MiB and CPU 75.54–75.73%. This workload has a 30Hz update ceiling:
equal average FPS does not prove equal headroom. Mali reduces long-interval
frequency here but costs more memory; no universal GPU speed/memory claim follows.
P95 jumps between two and three scan periods when the long-tail share crosses
5%; the complete distribution is more useful than selecting one best P95.

## What GPU Means Here

All three report `gpu_compositing=enabled`, renderer
`ANGLE (ARM, Mali-G52, OpenGL ES 3.2 v1.g13p0-01eac0.49c924c346122d8a11ebffb23bb597ac)`.
Actual Mali mappings occur only in GPU and Weston, not browser, renderer,
zygotes or utilities. Upstream feature status reports software rasterization;
these results prove Mali composition, not that every paint operation uses GPU.
WebGL/video-decode capability reports are not substitutes for actual game/video
acceptance; those have separate functional evidence.

No rendering policy, JIT, memory budget, refresh cap or driver was changed in
this batch. The collector now accepts one GPU round per installation, records
actual renderer/features/scope, and rejects occupied data before any module load.
Native supervisor remains the launch path; no run.sh is involved.

## Independent Vblank Observation

The new test-only `pen_vblank_probe.c` uses resource/CRTC reads, capability query
and relative WAIT_VBLANK. It never sets master, mode, plane or framebuffer.
It refuses ambiguous multiple active CRTCs and has a bounded sample count/alarm.

After all browsers/modules were released and the stock system recovered, 120
driver timestamp samples on CRTC 68 gave:

- Mode-derived nominal rate: 59.999173Hz.
- Driver vblank rate: 58.740891Hz; median period 17.023ms, P95 17.053ms.
- Monotonic timestamps: yes. Browser was stopped, MiniApp remained running.

Receipt: `/srv/wpe-build/chromium-pen/logs/vblank-observation-20261015.json`.
Probe SHA256: `71db3520eff3c0754845671368fac899b3cbe9282ea0c76c19ba298baf4b51a7`.
This is driver-event observation, not a photodiode measurement. It explains the
17/34/51ms scale but does not by itself locate the missed-frame cause. The
approximately 58.8Hz RAF cannot simply be labelled an accidental browser 60Hz cap.

## Read-Only Sequence Query, 2026-10-16

The diagnostic now checks `drmCrtcGetSequence()` after each legacy vblank wait.
It verifies the 64-bit sequence against the legacy 32-bit sequence, nanosecond
versus microsecond timestamps, monotonic age, counter continuity and query
duration. A later vblank during the query is allowed only with a newer matching
timestamp. Genuine unsupported API errors are reported explicitly; permission,
IO, malformed timestamps or loss of a previously working query fail the run.
No modeset, plane write, DRM master acquisition, browser or GPU-module load is
introduced. The existing sample/alarm limits still apply.

The current-source first-SKU run is
`/srv/wpe-build/chromium-pen/logs/vblank-sequence-trial-20261016-c.json`:

- CRTC68, 120 coherent queries, no API errors; monotonic timestamps.
- Driver cadence 58.740833Hz; vblank interval median/P95 17.023/17.051ms.
- Query mean/max 0.006079/0.015458ms; maximum observed timestamp age 0.130666ms.
- Full DRM before/after bytes are identical in this run. MiniApp PID/birth/boot,
  modules, taint and forwards are unchanged; owned temporary files are removed.

The two earlier wrappers (`vblank-sequence-trial-20261016{,-b}.json`) retain their
failed strict whole-state comparisons: MiniApp plane54 alternates its own FB125
and FB127 plus the associated allocation address. Their 120-query observations
are coherent but those attempts are not relabelled whole-state passes. The
final wrapper also records an explicit configuration/ownership comparison for
exactly those previously observed MiniApp buffers; it does not erase the raw
snapshots or ignore other plane changes. Full equality happens to hold in the
final run, without relying on that allowance.

ASan/UBSan executes the actual probe main through mocked syscall/DRM boundaries:
supported and unsupported queries, 32-bit counter wrap, a concurrent later
vblank, future/zero/mismatched timestamps, backwards sequence, mid-run query
failure and permission rejection. Existing argument/device-path checks remain.
The actual final helper is AArch64 and passes the target ABI ceiling check.
Helper SHA256: `30f177066dbd4fe74919475eddb2df1484215c6db20caaa6a009e11349501969`;
source SHA256: `b543456f434e45ca7ea93b6b745afa14e00b598950c41209176f15ce3b9d10b5`.
Full `npm test` passes, including patch/overlay, runtime and licensing gates.

This establishes that a real, inexpensive display timestamp is available on
this SKU. It does not change production scheduling, prove an individual atomic
commit's presentation time, or accept another SKU. The next scheduling experiment
can use that real timebase instead of moving the idle software timer; it must
still handle query errors without fabricating successful presentation or
releasing buffers early. No physical input/pixel or smoothness claim follows.

## Cleanup And Evidence Limits

Home cleanup is orderly: 0.791s, 0.949s and 0.954s. Each trial first proves no
owned children/modules, no test app/forwarding and plane 75 disabled. Only then
a normal reboot clears the unsigned-module taint; recovery.json records distinct
boots and stock MiniApp PID/birth. Reboot is not used to conceal resource leaks.
Final stock PID/birth is 1809/1309, taint zero. Diagnostic transfer files are removed.
WPE/user data are retained, and no Douyin or cloud game is opened.

GPU runs are fresh installations with intervening recovery boots; CPU rounds
reused one installation without reboot. Thermal/system background conditions and
sampling cost are not controlled sufficiently for final percentage promotion.
Neither mode yet meets all presentation/input/performance gates. Physical drag
latency, heavier pages, long runs, another SKU and public security/license gates
remain unaccepted. The full adaptation goal stays active.

Source review found the CPU Pixman path composites directly into its dumb-map
target. Cached ARGB raster followed by a sequential copy is a candidate A/B, not
a confirmed fix. Do not blindly enable upstream use_shadow: that allocation is
XRGB and must not silently discard the current ARGB semantics.

Follow-up: `CHROMIUM_CPU_CACHED_EXPERIMENT.md` records the actual candidate and
same-boot control. It did not improve pacing and cost more CPU; the candidate was
fully rolled back. Do not treat the earlier hypothesis as an accepted optimization.

Runtime: `pen-m150-940d82e4a52c-c9916d58` (unchanged from CPU measurement).
Private GPU AMR: `miniapp-6ey23_nf/8001779591038450.1_0_0.amr` under the package root;
archive SHA256 is recorded in each receipt. Host tests cover real collector
preflight, distribution overlap/coverage rejection, and sanitized diagnostic
arguments; platform/engine fingerprints, ARM64 ABI and existing regression tests
remain applicable. No test result here promotes public delivery.

The current-engine six-round full/edges sampling control is recorded in
`CHROMIUM_NATIVE_PERFORMANCE_STATUS.md`. It preserves the 30Hz workload and does
not eliminate the CPU tail or pass every Mali P95 run. Do not treat reduced
diagnostic sampling as an accepted rendering optimization.
