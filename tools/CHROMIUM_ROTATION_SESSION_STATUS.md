# Chromium Rotation, Session Restoration And Keyboard Identity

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
