# Chromium Rotation, Session Restoration And Keyboard Identity

## 2026-12-06 Startup Preference Crash Found During Packaging

The preceding normal package's `pen-update-verify startup-preference` exits with
SIGSEGV (139) on both CHERRY and ordinary Y02 when their existing browser
database is present. This was reproduced using its read-only mode; no Profile
or preference was reset. Chromium's SQLite configuration explicitly enables
`SQLITE_OMIT_AUTOINIT`, whereas the original host regression linked the system
SQLite library and initialized it while constructing the fixture.

`ReadDirectBrowserPreference` now explicitly checks `sqlite3_initialize()` before
opening the existing database, just as BrowserStore already initializes SQLite.
The regression shuts SQLite down after fixture creation and additionally links
the actual Chromium amalgamation with its pinned configuration flags under
ASan/UBSan. Initialization/read failures remain failures and never replace user
data. The MiniApp entry now keeps the offline periodic table on an unavailable,
throwing or invalid preference response, rather than navigating to an error
launcher and unexpectedly skipping the default first page. Explicitly enabled
direct-browser entry is unchanged.

The periodic-table, actual Page entry and cold no-autoinit SQLite regressions
pass. Rebuilt-helper device readback and the new ordinary package are still to
be recorded. CHERRY flicker is a separate investigation: 100 read-only samples
showed valid focus leases (maximum sampled age about 100 ms) and a continuously
bound Smart0 framebuffer. A later withdrawn plane corresponded to actual screen
power state 4, not evidence of flicker or a reason to relax the display lease.

The cold reader then exposed a second production/default mismatch:
`SQLITE_DEFAULT_LOCKING_MODE=1` caused a write-lock request on its O_RDONLY
database FD (EBADF, extended code 3850 / SQLITE_IOERR_LOCK). Like BrowserStore,
the helper now sets connection-local `PRAGMA locking_mode=NORMAL` before reading.
The real-source regression includes both relevant Chromium configuration flags,
not only OMIT_AUTOINIT. Structured fixed-stage/numeric errors contain no paths,
SQL values or input content. Rebuilt read-only helper SHA256
`4c99d525e6bb77c40e21bdc18217befd600dd02b153c7474f1e59f0ae3e7e46c`
returns the expected default result 0 against existing CHERRY and ordinary Y02
data. No preference was cleared or rewritten. A diagnostic using a noncanonical
package/data alias initially failed; subsequent runs use the same native-context
canonical data directory as UpdateBridge.

Six actual CHERRY Smart0 scanout frames were captured via legacy GETFB/PRIME
with DMA-BUF CPU read synchronization. GETFB2 is unavailable on this kernel;
Falcon-only capture shows the hole rather than the browser. The six browser
frames are byte-identical and show the current Baidu page and capsule, with no
captured black frame. This does not establish the absence or cause of an
intermittent/physical flicker. No speculative driver or permission relaxation
was made. Private observations belong to the current build directory.

## 2026-12-06 Follow-up: Static Pages Stall After One Rotation

The installed normal AMR SHA256
`374b8f5f287e6811f666f2f74eabeda73446a1290bcfc572dbf8d3c725faf3b1`
does not include this follow-up. No new AMR or device installation is performed
for this source fix.

After presentation, the shell clears the pending xdg resizing bit. Weston only
updates the committed bit when a client buffer commits. Chromium can ACK an
otherwise unchanged window state with `viz_seq == -1` and produce no new frame.
The shell's idle check then still sees resizing, blocking the next transaction
until unrelated input/page damage supplies a buffer. The old shell test manually
cleared the committed bit, hiding this static-page case.

Patch `0950-complete-state-only-wayland-configures.patch` requests one compositor
redraw after such an ACK for a visible Pb session. Real frame-backed requests,
client-only state changes, hidden/empty windows and non-Pb clients do not gain
extra draws. ACK-time destruction and retirement of the request queue are handled
without accessing stale state. No pending GPU surface state is committed early,
no input is synthesized, and there is no timer-driven repaint loop. The existing
configure/buffer/presentation and input-authority gates remain unchanged.

The actual pinned upstream latch is replayed and executed under ASan/UBSan:
the original fails the new expectation, while the fixed method completes 20
no-input release cycles and passes bounded-redraw and lifetime checks. The
production shell fixture now explicitly distinguishes ACK from buffer commit;
the existing orientation transaction, animation, sensor lease, authority,
cleanup, output-metrics and layout checks also pass. These host boundary tests
are not physical continuous-rotation acceptance. Isolated ARM64 code generation
and full replay evidence belong under
`/srv/Pb-build/Pb/builds/orientation-repeat-20261206.igALMj/`.

## 2026-12-05 Follow-up: Busy Pages, Calibration And Web Sensors

This follow-up changes source on `dev`, not the already installed normal AMR.
No version bump, new AMR, device installation, main merge or publication is part
of this change. Device acceptance of the behavior below remains pending.

- A rotation request now enters PREPARING before waiting for GPU/KMS idleness.
  This freezes new submissions and lets existing owners drain; it does not free
  scanout/fence storage or change geometry early. Continuous video/WebGL must not
  depend on a coincidental idle gap in the 50 ms control timer. Ordinary pages,
  internal pages and fullscreen use the same transaction and two-second deadline.
- The final Aura bounds schedule one coalesced re-layout. Cached overflow grids,
  tab rows and page tools rebuild against the new size. Internal pages update
  their padding in place. Native editors/confirmations resize without destroying
  their widgets or clearing live IME composition; keyboard geometry updates do
  not rerun first-open field centering.
- Calibration detects the current committed mode, shows an upright device and
  Ready, then a lightweight clockwise diagram and Done. Each click arms exactly
  one stable measured pose; extra clicks cannot advance two stages. Invalid
  poses are retryable, losing focus disarms the capture, and Cancel/leaving the
  page preserves previous preferences. Success shows completion, saves the
  mapping and immediately queues the measured target only if automatic mode is
  still enabled. A locked calibration does not rotate or unlock the display.
- Chromium's native generic SensorProvider now reads the platform's single
  sampler through session/generation-bound, bounded IPC records. Web demand
  expires after 750 ms; raw snapshots are published only while subscribed and
  never logged or uploaded. Reads/writes run on one background sequence, are
  capped at the actual 5 Hz sampling rate, and reject stale samples/replies.
  Focus loss, system takeover and calibration pause delivery. Unfinished known
  atomic-write files are removed only from the owned session directory.
- Sensor access requires trustworthy contexts and Content/Blink's existing
  document/iframe permissions policy. Camera/microphone consent is unchanged.
  A measured two-pose mapping is required for natural-display axes and SI
  acceleration units. The snapshot converts logical mode mappings through the
  actual output table to Wayland/Blink screen-angle quadrants; mode zero is not
  assumed to be the physical natural display. Missing hardware or calibration is not fabricated.
  Accelerometer-backed gravity, linear acceleration and relative orientation use
  upstream fusion. No gyro, magnetometer or absolute-heading capability is added.
  A controlled `chromium/tests/fixtures/web-motion.html` covers future secure
  localhost device checks; it is not a shipped page or live hardware evidence.

Focused evidence: ASan/UBSan production transaction, 32 signed calibrated bases,
authority/cleanup, actual panel callbacks and capture-consent tests; internal
document no-reload/IPC tests; host-rendered production calibration HTML at
936x280, 960x266, 280x936 and 568x1210, including reduced motion. The host images
are not DRM screenshots. ARM64 browser/provider/Blink object checks, platform
module and supervisor link checks, generic-sensor GN headers and the production
no-test-dependency gate are recorded under
`/srv/Pb-build/Pb/builds/orientation-web-20261205.fXEO0t/`.
The extra unrestricted global GN include check finds existing Chrome test-target
include errors; the ordinary production generation and focused sensor check pass.
No full engine relink, physical gravity/foreground/media trial or public-release
acceptance is claimed by these checks.

## 2026-12-05 Normal Package And Preserving Installations

The user subsequently requested packaging and installation. Normal app version
`1.1.3`, ID `8001237796221269`, was built from `dev@35f84fc`, including the rotation
animation and committed plugin integration described below. Runtime assembly's
separate shell link command needed the same `-lm` as the platform build; that
omission was fixed before successful assembly. The engine did not require another
rebuild. Source binding, replay, target-provider ABI, dependency, license and
archive launch-contract checks passed without disabling their gates.

Normal AMR: `rotation-animation-20261205.OryLKp/packages/miniapp-cr2tj3yu/8001237796221269.1_1_3.amr`
under `/srv/Pb-build/Pb/builds/`. Size: `138147729` bytes. SHA256:
`0be71d881f32c9994599216bb9fe471399d6a70f6c9904288a6d08af41e34135`.
Diagnostics/capture are off, timeout is zero, native touch is on, and startup
diagnostics retain explicit consent. Standalone plugin prototypes are not
automatically installed or enabled in user Profiles.

| Device | Installation/readback | New app launched |
| --- | --- | --- |
| CHERRY | Passed | No |
| Ordinary Y02 | Passed | No |
| Orange/Y01 | Passed | No |
| Y02-1 | Passed | No |
| Y07 | Offline; pending installation | No |

Each online device was verified as AArch64, received the same AMR using on-disk
private staging, and returned installer success. Readback verified all 1,042
runtime/entry files and the existing strict installed-JSAPI verifier: Falcon's
SONAME/RUNPATH rewrite is allowed, while code, data and symbols must match.
The first private readback script incorrectly expected the unrenamed JSAPI path;
the corrected read-only verification did not reinstall the devices. All selected
existing browser database/Cookie/key/LocalStorage hashes, MiniApp host PIDs and
boot IDs remained unchanged. No browser was started and no functional/visual
acceptance is claimed. Per-device results are in the build's `install-results.json`.

To retain the unchanged assembly disk reserve, 770,277,264 bytes of obsolete
duplicate runtime ELFs were retired with a path/hash index. Current build inputs,
the canonical rollback runtime, all four actual original normal AMRs, source and
test records were retained. Old manifests are evidence, not claims that these
retired expanded runtimes remain launchable. No main merge, push or publication
was performed.

## 2026-12-05 Follow-up: Animation And Plugin Integration

`dev` merges the committed interaction/extension branch through `5409249`:
Bilibili and Douyin prototypes, enabled-extension page restoration, direct
startup preference and shared launcher diagnostics. The plugin worktree's two
uncommitted files are not transferred or edited. The startup settings' direction
label uses live geometry instead of reintroducing the startup command-line cache.
The combined GN license pin was updated after reviewing the merged build target;
no licensing or dependency check was disabled.

Rotation now adds a 240 ms, centered, shortest-path compositor transform with
smooth easing and uniform cover scale. Narrow displays temporarily crop edges
instead of distorting content or exposing uncovered corners; the final pose is
exactly identity. This uses libweston's existing view matrices for both renderers,
not webpage screenshots, CPU readback or a new per-frame viewport size.

The new pose starts only after the fresh xdg configure/commit barrier. Animation
steps are scheduled from completed presentations, not the 50 ms sensor/control
timer. Mode persistence and input release wait for the final untransformed frame
to be painted and presented. Cancellation, rollback and surface/output teardown
unlink the transform. The existing total two-second transaction deadline remains.
Reduced-motion preferences request zero visual duration while retaining the new
frame/presentation barrier. UI acknowledgements have explicit version 2 and a
bounded 0/240 ms field; the paired private shell API is `pen_shell_geometry_v2`.

Validation for this follow-up:

- Production animation math: 4,356 poses across normal, long and extreme aspect
  ratios, inverse corner coverage, finite values and final identity; ASan/UBSan.
- Actual shell callbacks and pinned Weston matrix implementation: fixed center,
  coverage, monotonic steps, stale epochs and destruction during animation.
- Production controller: final-frame gate, reduced/no-motion path, invalid motion
  duration, old presentation, partial-animation Home/rollback and contact gating.
- Bilibili 12 and Douyin 14 unit tests; source/bundle checks, actual extension ZIP
  preparation test, SQLite restore and startup preference, launcher/lifecycle,
  diagnostics UI and controller 101/101 cases. Existing compiler warnings in the
  host controller harness remain visible; they are not new runtime certification.
- ARM64 platform and JSAPI builds plus full engine compilation/link and production
  dependency/replay checks. Engine SHA256:
  `f100fd7b51d5a0d5abc31f06d6d3cd65d119fa34b67009307c0eb273030a8f73`.

No device, packaging, install, release, main merge or push is part of this
follow-up. The real-device hot-cut results below do not certify the new animation's
appearance, CPU cost, media or extension operation. Native animation observations
and extension activation remain pending. Private build/test evidence is at
`/srv/Pb-build/Pb/builds/rotation-animation-20261205.OryLKp/`.

The build initially stopped at the unchanged disk reserve. Inactive sealed
Falcon expansion caches and the two retired, timed private rotation AMRs below
were then removed after hash/marker checks. All four actual device originals,
normal rollback AMRs, source, SDK and test evidence remain. Retirement indexes
are in the follow-up evidence directory; the retired diagnostic AMR SHA256 values
below are audit identifiers, not currently available download files.

## 2026-12-05: Live Rotation Replaces Ordinary Exit 72

The sections below this update are historical restart-path evidence, not the
current rotation implementation or a new fallback authorization.

- `dev` adds a platform-owned orientation controller, four resolver-generated
  geometries, and session/generation/geometry-epoch-bound requests and replies.
  Ordinary manual selection does not emit 72, restart Weston, reload a document,
  rebuild WebGL, change the DRM mode, or change the GPU provider. Exit 72 remains
  understood for old clients only.
- Scanout retains the old framebuffer while the native UI and xdg configure
  barrier prepare the new geometry. New frames carry an epoch and use the
  existing fence/KMS retirement rules. Deadline, rollback and stale-frame tests
  exercise production callbacks; this is a hot cut, not a rotation animation.
- Automatic mode defaults on but requires the two-pose mounting calibration
  before its first sensor-driven change. Manual selection locks only after a
  successful presentation. Preferences and calibration are device/app state,
  independent of browser Profiles. The Camera-compatible guard samples at
  200 ms, requires 600 ms of stable eligible gravity, and restores only reporting
  that it enabled. No Camera runtime, frequency, wake or calibration writes are
  used. Missing/busy/control/read/restore/helper failures remain distinguishable.
- Fullscreen tools default on and expose an orientation lock action. Native
  keyboard reflow preserves the actual editing target, text and selection.
  Touch admission pauses for a transaction and still uses the configured
  evdev/Wayland path, host focus lease and system-edge ownership.

### Device Evidence

Same private diagnostic AMR, version 1.1.3, SHA256:
`2ed3483d8b60a500a4c36ad23619d21f992c92c28ba8d11ad545c982b282bcbe`.
The test data directory and loopback fixtures are separate from normal browser
data; the AMR is not a release or a user distribution package.

Supplemental final engine/UI AMR SHA256:
`fb7ed3294d2d1dc7d0912b0c5c1b984a29ceab82262d8d59f43e8ccd9fe0579f`.
Ordinary Y02, Orange and Y02-1 each additionally passed four GPU and four CPU
turns with that build, including the expected logical canvas quadrant for each
trusted test touch. Their fullscreen side-tool screenshots show the new icon,
retain fullscreen, and record no leaked webpage DOWN for the opening swipe.
The final lock-warning reset followed these windows and has production-state
ASan/UBSan, ARM64 and source-bound runtime qualification rather than another
installation cycle.

The compositor's actual `sigchld_handler` reaps all children with `waitpid(-1)`.
Sensor errors therefore also travel as typed packets on the existing bounded
sampling socket; READABLE+HUP drains the error before closing the channel.
Production callback tests cover an already-reaped child, and real guard tests
cover busy/read failures and borrowed reporting. A final native ARM64 probe on
ordinary Y02, Orange and Y02-1 confirms reporting returns from enabled to its
original 0 and a second guard reports busy over the socket even after its exit
status has been consumed. This is lease/error-transport evidence, not gravity
pose calibration. The test-only probe is not part of the runtime.

| Device | GPU Turns | CPU Turns | Observed GPU / CPU Duration | H.264 |
| --- | --- | --- | --- | --- |
| ordinary Y02 | 20 passed | 20 passed | 242-548 / 247-424 ms | Continuous MPP frames across four directions |
| Orange / Y01 | 20 passed | 20 passed | 270-657 / 284-460 ms | Fullscreen MPP frames across four directions |
| Y02-1 | 20 passed | 20 passed | 239-435 / 242-403 ms | Fullscreen MPP frames across four directions |
| CHERRY | Not accepted | Not accepted | Installation/host control blocked | Not run |
| Y07 | Offline | Offline | Unknown | Not run |

Durations include ADB submission and polling, not isolated native presentation
latency. Each backend window checks document identity, frame progress, screen
geometry/orientation, and native DOWN after the first four geometry commits.
The sequence includes same-size 180-degree changes. GPU windows verify four
known RGBA values, zero context loss/errors, and owned-plane DRM captures.
Sampled completed frames are correct; these captures do not certify every
intermediate physical panel frame. Media properties identify
`PenMppVideoDecoder`, and decoded frame counts increase throughout rotation.
Physical audibility is not certified by decoder/PCM state.

Ordinary Y02 additionally exercised the actual rotation menu through evdev,
fullscreen WebGL/tools/lock, and an open native keyboard preserving controlled
text and selection. These earlier checks preceded the final output-metrics fix.
The final 20-turn windows include the output-metrics fix. Multitouch/system-panel,
official IME, virtual-canvas and Profile-switch continuity still need their full
device matrix; physical gravity calibration/tilt has not been performed.

CHERRY's first installation hit a kernel OOM and restarted MiniApp before the
test browser started. The original AMR/data were restored. A second attempt
staged the AMR on private disk instead of tmpfs, but the firmware Home request
timed out before candidate installation. No further retry, forced host restart
or system change was made. Its original contract/data/boot remain intact;
the first OOM means host-PID continuity cannot be claimed for CHERRY.

### Qualification And Cleanup

Device findings fixed before the completed three-device windows:

1. HaasUI strips ZIP execute bits: explicitly restore the new guard executable.
2. Idle seats do not poll admission: refresh the current lease for rotation
   without weakening focus, freshness, system-panel or input ownership checks.
3. Include rotation records in exact, non-recursive supervisor IPC cleanup.
4. Complete the Wayland output-metrics batch after Weston 10's xdg logical-size
   events; otherwise `screen` dimensions/type can lag one turn behind viewport.

The final lock icon, sensor error categories and additional state validation
were added after the 20-turn windows and are covered by the supplemental
four-turn/device checks. Production state/guard tests run under ASan/UBSan,
and the final engine/platform/JSAPI were rebuilt. Final engine
SHA256 is `7030092a9ecbb18ba734b9eb46e1bffaa30f3d416665edd7796dd003e6f81746`.
Final source-bound runtime, dependency/license replay and actual CHERRY 2.29
provider checks pass. This does not constitute a real glibc 2.31-device test or
physical exercise of every injected failure category.

A supplemental capture initially stopped because the selected plane changed
framebuffers during readback. This was an observer refusal, not a GPU crash.
Correctness captures now hold only the controlled fixture's last drawn frame
after resize, keep the context/document alive, and resume in `finally`; such
windows are not used as performance measurements. GPU/CPU image names are
distinct in the updated actor. The unpaused 20-turn records remain separate.

All four original AMRs and the selected normal SQLite/Cookie/key/LocalStorage
hashes were verified after restoration; this is not a byte inventory of every
site-storage format. Test processes, forwards, test directories and the three
early stale IPC directories were removed. The three exercised owned planes are
released; GPU module-name sets, reporting state, boot IDs and screen timeouts
match their baselines. MiniApp stayed alive on the three completed devices;
CHERRY's initial installation OOM is the exception. No version bump, release,
push or change to another worktree was made.

Private evidence and reproducible actors:
`/srv/Pb-build/Pb/builds/orientation-20261205/`.
Final runtime:
`/srv/Pb-build/Pb/builds/orientation-20261205/pen/runtimes/pen-m150-7030092a9ecb-10503f003720a1a1`.
Superseded private trial expansions/payloads were retired after sealed-AMR/hash
checks; source, device original AMRs, final artifacts and test records remain.

## Fixes

- MiniApp rotation exit 72 deliberately supplies `about:blank` as a restore
  placeholder. The native supervisor no longer sends that placeholder as an
  explicit navigation, which previously replaced a correctly restored page.
  Real HTTP/HTTPS/file URLs still navigate, including a GPU startup retry.
- Rotation restart passes `resumeSession` through the shared display resolver
  and JSAPI as `CHROMIUM_RESUME_SESSION=1`. The embedder receives
  `--pen-resume-session`, so the ordinary restore-on-start preference cannot
  discard active tabs during a rotation. Normal launches still respect it.
- A stopped frame clears its rotation override; cached state cannot override
  a later normal launcher choice. Controlled restarts retain the existing
  generation/timer guards and use native supervisor, not `run.sh`.
- Native keyboard requests/completions now carry the supervisor's 32-character
  host session, rather than an unrelated keyboard UUID. Required invalid host
  IDs disable keyboard opening; standalone diagnostics retain their separate
  UUID path. MiniApp rejects stale/unknown Chromium sessions, with deduplicated
  logs, without changing the WPE keyboard route.

## First-SKU CPU Acceptance

Device: ARM64 RK3562, business 960x266/direction 270, DRM 480x960. The actual
overflow menu was horizontally paged, its Rotation entry opened, and four
directions selected through physical evdev. MiniApp recalculated geometry and
started a new native session after each exit 72; no hot rotation or stretch was
introduced.

| Choice | Panel | Content Viewport | Toolbar | Absolute Output/Touch |
| --- | --- | --- | --- | --- |
| native | 960x266 | 960x222 | 44px | 270 |
| rotate90 | 266x960 | 266x880 | 80px | 0 |
| rotate180 | 960x266 | 960x222 | 44px | 90 |
| rotate270 | 266x960 | 266x880 | 80px | 180 |

Receipt `native-rotation-20261015-b` first verifies all four geometries and
same URL restoration. Final receipt `native-rotation-20261015-f` adds the current
session-binding build, two logical tabs, native Home editing and restore-on-start
disabled. All modes retain count 2/active logical ID 2 and the same page.

- Four differently colored corner targets receive trusted clicks at the
  expected positions. A failed single two-finger candidate replays both touches.
- Owned-framebuffer capture leases are released. Every scanout is 266x960 at
  calibrated (107,0); transformed corner pixels match all four source colors.
  The delivered 100px circle spans 98x100 or 100x98 (raster antialiasing), not a
  stretched ellipse. This is pixel/DRM evidence, not a camera capture of scanout.
- Native Tabs observations are checked while running. After all child processes
  exit, read-only SQLite checks confirm logical IDs/order/active flag/URLs, Home
  and `restore_tabs=0`. No direct test DB writes or WPE data changes are used.
- Home is set through the native editor and a bounded terminal mailbox test
  peer. This validates native controller/session handling, not physical Chinese,
  textarea or complete system IME acceptance.
- MiniApp PID 1840/birth 1311 stays running and unpaused. Test app, owned
  processes/plane, temporary transfer files and forwarding are removed; no GPU
  modules are loaded and kernel taint remains zero.

Private evidence: `/srv/wpe-build/chromium-pen/logs/native-rotation-20261015-f`.
Test AMR: `/srv/wpe-build/chromium-pen/packages/miniapp-mggfkgsg/8001779591038450.1_0_0.amr`.
AMR SHA256: `1ce7dca4707239c9a63d78751a228756b0228d19bf182bc702f844c66708a745`.
Runtime: `pen-m150-b6accdff5080-516d22f4`.
Staged JSAPI SHA256: `75d7cb2363e965d029c5641b37b19b4f71a720895eb712639d7e13f18962e4b3`.

## Regressions And Test Lessons

`npm test` passes, including actual supervisor and native mailbox/session helper
ASan/UBSan, stale-session MiniApp fixtures, rotation parameter propagation and
the diagnostic coordinate oracle. Build replay/overlay/dependency gates, ARM64
ABI/closure, single engine and archive manifest checks pass.

- Trial a revealed restore-placeholder navigation and failed. Do not count it
  as portrait acceptance merely because backend geometry was correct.
- Trial c rejected the unrelated native keyboard session. Trial d confirms the
  identity fix/native text write, but its live external SQL check was invalid:
  Chromium SQLite holds an exclusive lock. BUSY is not database corruption.
- The Home row opens its editor/IME directly. An extra tap after it opens may
  hit the system keyboard instead; tests must not inject that redundant touch.
- Trial e completed UI/rotation checks but its last assertion compared a
  database surrogate row ID rather than `logical_id`. Cleanup was completed
  manually. The current harness checks logical IDs and guarantees cleanup even
  when the final database assertion fails. Only f is full session acceptance.
- WPE AMR, native library and WebKit hashes remain unchanged.

## Remaining Scope

GPU four-direction/portrait acceptance, second SKU, long-run/performance matrix,
complete IME/OOPIF/selection/Chinese/empty/cancel coverage, full Profile/Guest and
data import, MPP/WebRTC/system volume and public licensing/sandbox gates remain.
Guest marker preservation has host-controller tests, but ephemeral Guest tabs
and site state across a full rotation restart are not verified/preserved by this
proof. The complete Chromium adaptation goal remains active.

First-SKU GPU rendering/gesture/mapping follow-up now has four-direction
evidence in `CHROMIUM_GPU_FOUR_DIRECTIONS_STATUS.md`. It does not promote the
unverified GPU session-data/forced-IME-dismissal or second-SKU requirements.
