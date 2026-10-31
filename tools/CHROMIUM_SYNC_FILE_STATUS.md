# Chromium Legacy Sync-File Experiment

## Decision And Scope

2026-10-17, Y07 `7G12000010905426`, AArch64,568x1210/framework180 only.
**Explicit private experiment, default off; not a frame-pacing fix or a
production promotion.** Landscape ARM64 and ARMv7 receive no mutations.
WPE, its user data, the driver, memory policy, raster settings and refresh are
unchanged. Browser entry remains native spawn/supervisor, not run.sh.

The pinned M150 client recognizes syncobj but not Weston's older sync-file
extension. Patch `0260-pen-wayland-sync-file.patch` restores that distinct path
behind `--pen-wayland-sync-file`; it does not pretend a syncobj manager exists,
remove fences or bypass the kernel-version guard on implicit-sync interop.
The pinned protocol XML and Chromium BSD notices are retained. Historical
[M130 surface code](https://github.com/chromium/chromium/blob/130.0.6723.58/ui/ozone/platform/wayland/host/wayland_surface.cc)
is reference material, not copied wholesale into this implementation.

## Ownership And Implementation

- Bind the advertised legacy manager only with the explicit switch. Syncobj
  remains preferred when available. Only DMA-BUF handles select the new method;
  SHM retains ordinary release behavior.
- Send the actual acquire fence and request a release for the attachment.
  Explicit release FD reaches the existing FrameManager/GPU release-fence path.
  Legacy `wl_buffer.release` is ignored for this method: it cannot substitute
  for the explicit fence. Normal and syncobj paths remain separate.
- A bounded C queue owns at most32 release proxies per surface. Completion
  removes its node before invoking callbacks, including reentrant destruction.
  Teardown cancels listening; it never synthesizes immediate-release success.
  Native callbacks retain weak surface/buffer identities, not a new buffer
  looked up by a stale numeric ID. Borrowed acquire FDs remain caller-owned;
  received release FDs transfer ownership once.
- A C-only GN target omits the C++ find-bad-constructs/raw_ptr plugin, which
  cannot express C pointer fields. No Wayland C++ target loses that check.
  Compiler safety flags and actual C-queue ASan/UBSan tests remain enabled.
- Runtime assembly requires explicit `--wayland-sync-file`, private GPU,
  cooperative output and Pen Browser. It records the flag and exact supervisor
  compiler define. Default and CPU builds do not pass the browser switch.

The first ARM64 build stops on that C/C++ plugin mismatch. The opt-in native
supervisor test also catches a misplaced guarded flag before packaging. Both
are corrected before hardware deployment; failed build/test logs are retained.

## Test Boundary

`test_sync_file_peer.py` extracts the real C implementation from the production
patch and compiles it with sanitizers. Six isolated cases use actual libwayland
marshaling against a stub release peer: reordered fenced/immediate events,
queued events after cancellation, limit/duplicate prepare, destruction inside
completion, invalid arguments and disconnect. FD balance and ownership are
checked. The peer's eventfd tests descriptor transport, **not** kernel dma_fence
validity, compositor buffer semantics or GPU pixels.

Actual native-supervisor tests compile both variants and observe spawned argv:
only opt-in GPU receives the switch; default GPU and opt-in CPU do not.
Assembly rejection tests refuse CPU and non-native profiles before staging.
The independent comparison gate permits only that compiler define and the
supervisor ELF to differ; engine, platform, drivers, media, settings, served
fixtures, actor hashes and host/device identities must match. It recomputes
metrics from raw active/edge samples, KMS counters and stopped-image pixels.
Native-only results never set migration, startup or physical-scanout acceptance.

## Fixed Artifacts

Both variants use unstripped engine
`9b0fccdf873146fe60f66d264f7b9b925e1baa8b882c94fd1921930684a413bb`,
28-patch replay,6 build jobs/one link, JSAPIa0e and the same platform-system-edges
and official-API MPP adapter. Source, overlay, no-test-dependency, ABI, closure
and runtime checks pass. Runtime inventories differ only in supervisor ELF
and corresponding configuration/build metadata.

| Variant | Runtime Suffix | Package | AMR SHA256 |
| --- | --- | --- | --- |
| Control | `9b0fccdf8731-bb23b99d` | `miniapp-ycoigk8t` | `ee1ee3b56a8dfdbbe089a5263afdfd3ee427140f371b2d048dbeccf03efdfd2e` |
| Opt-in | `9b0fccdf8731-e1fc6307` | `miniapp-czt8qcf1` | `4a61066d0a0b0b17a413f5845b68f728d2cacec582992c7e533ef66724bbbf72` |

These8450 archives explicitly enable diagnostics/capture and a600-second
deadline. They are neither ordinary nor public packages. Canonical runtimes,
packages and raw evidence stay under `/srv/wpe-build/chromium-pen`.

## Observations

Candidate then control each complete three20-second native dense trace windows,
four-direction geometry/touch, Mali/WebGL and orderly Home checks. Control has
1611 ID/process-verified fence-wait frames; candidate has1622 verified direct
frames. Native logs confirm legacy manager binding; candidate traces show
matching prepare/release activity, actual fenced releases and maximum queue2.
All selected frames retain complete chronological/native-ID correlation.

Median across the three instrumented P95 values: post-submit-to-send falls from
9.965ms to0.220ms; generated-frame-to-KMS falls from65.137ms to58.875ms. These
are diagnostic observations, not physical input latency or untraced FPS.

Untraced order is control then candidate, three20-second native windows each:

| Median / Sampled Peak | Control | Opt-in |
| --- | ---: | ---: |
| Page updates/s | 28.587 | 28.480 |
| KMS completions/s | 28.739 | 28.653 |
| KMS interval P95, ms | 67.545 | 67.552 |
| Stable simultaneous PSS+SwapPss, MiB | 311.050 | 311.276 |
| Sampled active/edge peak PSS+SwapPss, MiB | 333.124 | 333.316 |
| CPU, one-core percent | 173.619 | 173.926 |

The native warm nonregression screen passes; the absolute50ms KMS tail does
not. There is no demonstrated FPS or memory reduction. Three windows within
one installation are not independent cold-start runs or a thermal-controlled
confidence interval; kernel/driver allocations and unsampled peaks are unknown.

Functional rotate90 ready observations are2.878/2.876s with opt-in versus
2.337/2.304s control. These are not a controlled startup benchmark, but the
possible regression must be investigated, not hidden by steady-state results.
Keep the switch off by default pending matched cold/warm startup, all-layout
untraced comparison, media/WebRTC, IME, sustained resources and another SKU.
Do not remove real waits or boost worker priority: the earlier worker queue
was typically sub0.3ms. The remaining pacing problem is not resolved by merely
changing fence transport.

Startup probes must locate first GPU submit/fence/presentation, not rely only
on wrapper ready seconds. The acquire-fence path's producer-flush contract on
Mali is an investigation point, not an established cause; do not add glFinish,
sleeps or capability overrides based on this observation alone.

Comparison `y07-sync-file-performance-comparison-20261017-a.json` SHA256:
`697e995f816362815626fbd6bec398cde92203b50f859429a63d571aabb7522d`.
It binds both sealed AMRs, raw receipt hashes and actual analysis sources.
Raw cases are `y07-sync-file-{trace,control-trace,control-performance,candidate-performance}-20261017-a`.

All four cases restore MiniApp3037, crash1/taint0, primary54 and released
plane75; independent final inspection finds no8450 install/data, owned
processes, modules or forwarding. No recovery reboot is used. After file-by-file
AMR verification,1648 generated package/staging asset and library copies are
removed (1,185,717,656 logical bytes); archives, runtimes, SDK and evidence remain.
This is not a net or physical disk-space claim. Full adaptation stays open.

## Scoped Startup Observation Follow-up

The old `ready_seconds` is not a first-frame timestamp: it starts after the
CLI command or final rotation-tap helper returns, and ends only after fresh
session/ready files, verified supervisor identity, input permission, actual
touch geometry and a successful page query all qualify. The production ready
file still comes from `RequestSuccessfulPresentationTimeForNextFrame`, via
an IO task. Neither that contract nor runtime code changes in this follow-up.

`--startup-observations` adds bounded host-monotonic observations only for an
isolated Y07 GPU fixture run. It separates session, presentation-receipt,
input-permission and fixture-query phases. A positive presentation receipt
requires a new generation and verified live owner. The input file alone is
not compositor scene authority. Bounds include serial ADB reads and identity
checks; a first successful page query is left-censored, not its true ready
instant. Ordinary tests do not enable the extra reads.

Six fresh-app runs reuse the exact two archives above in order
control1, opt-in1, opt-in2, control2, control3, opt-in3. Frozen actor, helper and
fixture hashes match across all six; no dense performance workload is started.
All pass four-direction pixels/geometry, WebGL, touch and scoped exit checks.
Fresh app data does not imply cold OS/driver caches or thermal control.

| Layout | Control: Median Receipt Observation Bounds, s | Opt-in: Median Receipt Observation Bounds, s | Median Delay From Receipt Observation To Qualified Query, ms (control / opt-in) |
| --- | --- | --- | --- |
| Native | 1.370-2.155 | 1.367-2.136 | 114 / 114 |
| 90 | 2.893-3.626 | 2.539-3.259 | 80 / 77 |
| 180 | 2.485-3.261 | 2.019-2.744 | 77 / 78 |
| 270 | 2.010-2.760 | 1.959-2.705 | 75 / 80 |

Bounds are component-wise medians of three observation intervals, not exact
native durations or confidence intervals. Rotation trigger helpers themselves
take about554-582ms, excluded from the legacy ready field. All24 page queries
succeed on their first attempt; the slowest takes73ms. One opt-in native run
observes input permission after the receipt and qualifies519ms later.
Thus the earlier possible90-degree delay does not reproduce as a consistent
opt-in regression here, but the broad overlapping intervals cannot establish
startup equivalence or a speedup. No glFlush/glFinish, sleeps, priorities or
capability overrides are added. Startup acceptance remains false and the
sync-file switch remains off by default. Exact native milestone telemetry and
matched all-layout performance/media/IME coverage are still outstanding.

The read-only final audit again finds Y07 MiniApp3037/birth2040343, crash1,
taint0, primary54 intact, plane75 detached, no owned processes/modules,
no8450 package/data in either package root and no ADB forwards. Landscape
ARM64 `MEB0400008900794` remains MiniApp1831/birth1306, crash1/taint0 with
no test processes/modules; it receives no mutations. ARMv7
`JDA0700006552216` receives no install or input. All three advertise the same
misleading `Nexus_4` model, so every device operation binds an explicit serial
and validates architecture/configuration before installation.

Private evidence: six `y07-startup-stages-{control,candidate}-20261017-rN`
receipts and `y07-startup-stage-comparison-20261017.json`, SHA256
`e9f9294217099a5285c4a6c47fae5875c01ef2fd2d21392d1b17e895a4212843`.
The comparison rechecks archive/runtime inputs, exact device/host/fixture/probe
cohort, unique sessions, cleanup and observed bounds; it records raw receipt
and analysis-source hashes. No new runtime, AMR or default WPE change is made.

Frozen-source `npm test` passes; log `startup-phases-final-npm-20261017.log`
SHA256 `22f9bcc5d9fcd7696e4f10f22efd27420dfcbf1df7cc5e3a31278869a96b0dee`.
Readiness unit tests4/4 and rotation/guard tests30/30 pass. `npm run check`
returns0 with the existing cnpm recommendation and Node deprecation warning.

Final frozen-source `npm test` passes, including native module ASan/UBSan,
protocol-peer cases, supervisor opt-in/CPU behavior, matched-input/gate tests,
source/overlay/patch, ABI, dependency and packaging checks. Log
`sync-file-frozen-final-npm-20261017.log` SHA256:
`88445cb78e27f71a90de3f64701e8da8518ef023ee0de027c5b7689cfe43962c`.
`npm run check` returns0 with the preexisting cnpm advisory. This is not a
fully sanitized Chromium build, another-SKU test or public-release approval.

## Matched Functional Media Follow-up, 2026-10-18

Y07 only; engine9b0f, JSAPIa0e and the two canonical runtimes above are reused.
No engine, driver, platform, media protocol or ordinary/default package changes.
New private600-second8450 diagnostic archives use the same reviewed LAN URL,
auto keyboard, no WPE import and identical frontend/source inputs:

| Variant | Package | AMR SHA256 |
| --- | --- | --- |
| Control | `miniapp-0gq4jlga` | `7ab7c3553e3d6a299c72afb3296ad039b40e9f384e1c94c87569db7856ebd6f1` |
| Opt-in | `miniapp-kn7015xt` | `a14077c8932a9cbfd1df37ab5f2e00c08b97995eca9fda3485de7c988a29a0bd` |

The existing strict comparison validates that only the supervisor define/ELF
and corresponding metadata differ. Assembly checks native manifests, AArch64
ABI, dependency closure, a single engine and every archived runtime file. The
first build with system Python refuses before staging because pyelftools is
absent; the existing build venv succeeds. No system package is installed and
no manifest is edited to attest different inputs.

The physical actor now requires the real enabled/clear Weston scene gate for
every startup, not only Chrome-menu tests. A fresh session/ready/permission file
alone cannot admit a covered MiniApp plane. A host test executes the actual
nested wait_ready function: the old non-Chrome path queries a covered scene
and fails; the new path waits for the current clear state. Input-readiness
source hashes and per-mode scene verification are recorded. All Y07 scopes
now capture/check crash and taint baselines, including media/volume scopes;
the previous per-workload condition could omit that baseline. This changes
diagnostic readiness, not native ready semantics or touch admission policy.
Older startup/media receipts retain their original actor hashes and timings.

Sequential control then opt-in each pass eight workloads: local H.264 High
1280x720/30fps/900frames/two B-frames, and two page-local RTC peers with a
320x180/15fps canvas source, in native/90/180/270. All sixteen verify trusted
physical start, real direct MPP/library/node ownership, advancing decode,
DMA-BUF output, scoped Mali, retained colors/letterboxing and stable current
session identity. RTC verifies H.264, Opus, connected peers, eight messages
each way, decoded audio RMS and active ALSA playback. This is not independent
host-peer/high-resolution RTC, acoustic output or a real cloud-game result.

| Bounded Observation | Control | Opt-in |
| --- | --- | --- |
| Local first/final callback counts | 32-34 / 557-563 | 33-34 / 559-564 |
| Local newly dropped frames | 8-15 | 13-17 |
| RTC first/final callback counts | 12-15 / 286-292 | 13-16 / 288-292 |
| RTC newly dropped frames | 0 | 0 |
| Maximum sampled simultaneous PSS+SwapPss, KiB | 311026 | 311487 |
| Minimum sampled system MemAvailable, KiB | 315092 | 319436 |

Candidate logs bind the actual legacy manager in all eight media logs; control
does not. These untraced runs do not count per-attachment prepare/release/fence
events. GPU VideoFrame readback is converted BGRX, not original NV12-byte proof.
The fixed sequential order and sparse samples do not establish a performance
improvement or no-drop playback; there is no new FPS/startup/pacing promotion.

Raw receipts `y07-sync-file-{control,candidate}-four-media-20261018-a` have
SHA256 `75ff712c1933581837cda898659054e2c1d10c0180e8025e1e0034e4bb8ffc0d`
and `c416bed317fc78241182f269b2b647203ae7034675e20b20c309d3b6ad13994a`.
Independent `y07-sync-file-media-comparison-20261018.json` binds those receipts,
archives and actual probe/fixture/analysis inputs, SHA256
`852f3c8d9986f0c5d0ab00f761a87dd4c1ad1ef3aa2c1bdf780b9116ca1c58c7`.
It explicitly leaves promotion, startup, performance, physical scanout,
acoustic and full-adaptation acceptance false.

Both actors restore Y07 MiniApp3037/birth2040343, crash1/taint0, remove8450,
owned processes, IPC, forwards and the LAN fixture server. Independent checks
find primary54/CRTC68 preserved, plane75 detached, both playback PCMs closed
and neither package root containing8450. Post-controls are Master134/134 and
aw_dev_0_switch1. No initial amplifier baseline was taken, so amplifier-state
restoration is **not accepted**; no unowned control is forced to an old value.
The default mixer query initially selects unavailable PulseAudio; explicit
hw:0 reads succeed. No browser volume setting is changed by these reads.
Landscape receives only read-only inspection; its observed MiniApp3206/
birth1118209 differs from the older1831 baseline. Cause/timing is unestablished,
and no new landscape result or unchanged-host claim is inferred. ARMv7 is not used.

Final full npm test passes; `sync-file-media-frozen-npm-20261018.log` SHA256
`4f8c16c153b0704b3dac194f98b9e031012d45a4ccf9747b66d956a920125ea6`.
Focused readiness/geometry33, media-geometry5, fixture-server8 and existing
Y07-volume6 tests pass; npm check returns0 with existing cnpm/Node warnings.
This includes native-module sanitizers, not a fully sanitized Chromium build.
After archive verification,1648 generated assets/libs copies are removed
(1185717656 logical bytes, zero mismatches); both sealed archives rehash
unchanged. Canonical runtimes, SDK, WPE rollback and all evidence remain.
Copy-prune receipt SHA256:
`8f4b4285bd50790bca13039229bce91e529d74b4c78440bcfcc2b4871e0979f3`.

The sync-file switch remains **off by default**. Broader IME/UI, independent
peer media, all-layout matched/sustained performance and ordinary-package
acceptance are not supplied by this functional screen. Full adaptation stays open.
