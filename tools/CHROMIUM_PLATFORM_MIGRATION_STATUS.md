# Chromium platform migration

## Baseline frozen on 2026-10-13

Repository baseline: `1c430e0`; engine revision:
`d3091a1912a6669eb7bf4afac17352c9c314b04d`.
Existing binaries are retained in place; no additional full-runtime backup is
created on the nearly full data volume.

| Retained input | SHA256 |
| --- | --- |
| WPE AMR `8001779591038449.1_0_0.amr` | `b3ce392beac43480dba0ada9ac01289a692a2dfb57c71905f9c588bd889b2cf1` |
| Packaged WPE WebKit | `c21f52147ec9ae082da3fa719e8f1cd5e5646eec855c01d04db1f4698de98811` |
| Packaged WPE launcher | `f87ba999fd8f23847a163c908c454135671c00928c77cc31f9b43b6157f8c89d` |
| Packaged JSAPI | `ae690d6f2527d2625b52e430e8a4b5169ae08ca49faed021b45a64806e53ed69` |
| Existing private Pen Browser | `3e433c302e829a0684cb322f2824370a772df0e7f4ad889aef279d7c261d9499` |
| Existing Pen runtime manifest | `54cbeda96c6932dcd2322368999e4b04bd5228346840d9327b046128986a3492` |
| Engine patch series index | `f6a32935a2ad0c136fd9bc3421dffef01a18ff27f59f9d1e8a806ab0762ecf79` |

The existing private runtime is
`/srv/wpe-build/chromium-pen/runtimes/pen-m150-00e13c1f6878-7c8bd2ba`.
Its manifest retains per-file ELF hashes, source and build configuration.

## Batch 1: cooperative output infrastructure

Implemented an external libweston-10 backend in `chromium/platform`. Weston's
headless **configuration ABI** is mapped to this module; output is a real KMS
overlay, not an offscreen headless rendering result. The stock DRM backend
remains unchanged and is used only by the old exclusive diagnostic mode.

- Borrows an already active CRTC; rejects ambiguous CRTCs, invalid geometry,
  occupied planes and missing zpos/atomic properties. Selects a free overlay
  below all occupied planes on that CRTC.
- Never acquires DRM master, modesets, switches VT, enumerates input seats,
  changes connectors, or clears primary/cursor planes.
- First presentation performs a plane-only TEST_ONLY commit. Blocking plane
  replacement confirms completion before freeing the previous buffer.
- Revalidates current mode and owned FB before replacement/disable. Failure
  retains the current FB; it does not publish a new generation or clear someone
  else's plane. This is not a kernel lease: concurrent foreign plane claims
  remain a hardware integration gate, not an exclusive ownership guarantee.
- GPU composites directly to linear GBM buffers, with no readPixels/CPU rotation.
  Native fence readiness is monitored by Wayland FD/timer sources; errors and
  the 2-second deadline terminate this bring-up rather than reuse unknown BOs.
- CPU composites to alternating dumb buffers. Both paths repaint the complete
  output and keep scanning buffers unwritable.
- No input backend is installed yet. No browser-ready marker is published from
  the socket/PID; real UI first-frame readiness is a later integration step.

Build: `bash scripts/build_chromium_platform.sh`.
Output: `/srv/wpe-build/chromium-pen/platform-stage/pen-backend.so` and
`platform-inputs.json`. The receipt binds the source, private/public Weston
headers, exact libweston ELF, compiler and actual command line. Hardware and
input acceptance remain false.

After a matching successful **Pen Browser** build, the assembler can include the
backend with `--private --engine pen_browser --platform cooperative`. It refuses
stale platform inputs. It does not generate or install a MiniApp AMR.

Bring-up must explicitly set `CHROMIUM_OUTPUT_MODE=cooperative`,
`CHROMIUM_PLATFORM_BRINGUP=1`, `CHROMIUM_PEN_GPU_LIBRARY_SCOPE=scoped` and the
existing development no-sandbox acknowledgement. Panel width/height/rotation,
calibrated `CHROMIUM_SCANOUT_X/Y` and `CHROMIUM_DRM_DEVICE` are mandatory.
The runner derives physical buffer dimensions, configures Weston transform,
and keeps logical surface origin at zero. It refuses MiniApp pause. Calibration
must come from the eventual MiniApp display adapter, not a copied 107px value.

## Verification and gates

- Production KMS code is linked against a fake libdrm transport. Tests assert
  exact plane-only object/property requests, TEST_ONLY failure, replacement and
  disable failure, foreign ownership, changed mode, bounds and missing caps.
- ASan/UBSan passes for KMS and the production nonblocking fence classifier.
  Fence tests cover waiting/readable FDs, invalid FDs and HUP.
- Preflight tests cover all four rotations, explicit calibration, malformed
  geometry and refusal to pause MiniApp or silently promote an incomplete path.
- AArch64 backend cross-link succeeds with no undefined symbols. The current
  backend's highest GLIBC requirement is 2.17.
- These tests do not exercise real Mali/EGL/Weston repaint or physical scanout.
  They do not certify UI performance, input arbitration or GPU fallback.

ADB has no online device at this batch. Do not install an incomplete test AMR
over WPE or mark the platform accepted. No device processes were started.

## Batch 2: ARM64 bring-up and retained DRM capture (2026-10-13)

The first X7 is now online. A temporary diagnostic MiniApp (`8001779591038451`)
was built/installed independently and removed after each trial. The intended
full Chromium test app (`8001779591038450`) and WPE were not overwritten.
Existing Pen Browser is hardlinked into session-owned diagnostic directories;
unchanged libraries/resources are read-only symlink references. This is a lab
deployment shortcut, not the installed-package runtime layout for delivery.

Fixed actual device failures before counting evidence:

- This firmware's CLI takes `index`, not `--index`. The latter was loaded as a
  missing JS filename. Earlier opaque captures are failed probes, not hole success.
- Mali's dummy GBM rejects the LINEAR **surface allocation flag**. Request a
  normal scanout/render surface, then validate each actual BO's linear modifier
  before presentation. Nonlinear BOs remain rejected; no readback fallback.
- A symlinked engine resolves `/proc/self/exe` to the old runtime and fails the
  scoped GPU wrapper's exact-program check. A hardlink preserves the new path
  without copying or modifying the engine.
- Wait for supervisor completion, not just child PID disappearance, before
  asserting GPU modules were unloaded. Some earlier result files sampled this
  too early; the subsequent independent audit was clean.

Verified observations, with no MiniApp pause or modeset:

- Hole capture contains 255360 transparent pixels for the plain 960x266 probe.
- MiniApp stays on plane 54; Weston uses plane 75 at zpos 0. The physical
  scanout is 266x960 at +107+0, where 107 is read from this device's cfg.
- CPU local workload: 30.03 updates/s, P95 34.4ms. Mali workload: about
  30.04 updates/s, P95 34.4ms; these are page-clock measurements, not a physical
  scan-frequency measurement or complete performance acceptance.
- Browser content is 960x222 with the existing minimal 44px toolbar. Full
  toolbar/menu/portrait UI has not been migrated.
- New `pen-drm-capture` reads an actual completed **Weston scanout**, including
  native toolbar, from a short-lived capture lease. It validates DRM FB metadata,
  pairs DMA-BUF read sync and requires RELEASE ACK before publishing a PNG.
  It is not a screenshot of the composed panel, other planes or CDP content.
- Capture temporarily defers repaint. Release restores full damage and completes
  a deferred cycle without fabricating a presentation timestamp. The initial
  missing-damage version stalled a CDP capture; the fix preserves subsequent
  animation (~30.04 updates/s) and is covered by production-callback ASan/UBSan.
- Timeout/disconnect resumes rendering; backend shutdown does not resume a
  closing output. A pending GPU render cannot be leased. Idle capture clients
  have a 2-second limit, and no capture server exists without explicit diagnostic
  configuration.

### Direction bug found through real framebuffer capture

The SDK-rendered red upper-left marker is at physical `(107..118,948..959)`;
the blue lower-right marker is at `(361..372,0..11)`. Directly feeding the DRM
rotation into Weston placed Chromium's toolbar on the opposite side (180 degrees
wrong). Weston describes the inverse scanout-to-logical transform. Invert only
this conversion: 90 becomes rotate-270, 270 becomes rotate-90, 0/180 are unchanged.
The corrected scanout puts the web header at x=44..75, after the toolbar at x=0..43,
consistent with the native markers. Layout templates and touch rotation are not
changed. Other absolute directions still need device acceptance.

### Input arbitration gate is still open

Control-center screenshots show a native floating UI covering the hole while the
probe's application lifecycle remains resumed. `getTopApp()` explicitly excludes
keyboard/pull-down globals, so neither it nor page `onHide` is sufficient.
Do not forward raw touch using those signals alone. A reliable window-visible
provider or validated DRM-alpha ownership guard must be implemented and tested
before real input is enabled. The configured device is `hyn_ts`, MT slots 0..4,
raw ranges 0..480 and 0..960; it was inspected without a grab or event fallback.

The optional diagnostic lifecycle observer uses only SDK APIs and does not
install hooks. Its small code mapping is retained until MiniApp exits because
the SDK does not document callback-drain guarantees on unregister. Sessions
unregister callbacks and discard event data. Do not ship this observer in the
production runtime or count its code residency as a browser child leak.
The initial check-unload=0 implementation makes this firmware log/retry every
two seconds. It is superseded by a verified RTLD_NODELETE mapping promotion:
SDK dlclose can complete, but already dispatched callback code remains mapped.
The real pin helper is tested by invoking a callback after dlclose. Old already
loaded observer versions still require a MiniApp restart to clear their retry
loops; do not patch mapped code. The user subsequently authorized reversible
device tests, including controlled framework/device restarts.

Private evidence under `/srv/wpe-build/chromium-pen/logs`:
`cooperative-cpu-20261013-c`, `cooperative-drm-capture-20261013-b`,
`cooperative-system-menu-20261013`, `cooperative-native-direction-20261013`.
Raw captures/logs stay private. Browser children, owned plane, ADB forwards and
browser-loaded GPU modules are cleaned up. No cloud game or Douyin was opened.

## Batch 3: configured touch seat and cancellation (2026-10-13)

Added `pen-evdev` and `pen-input` to the cooperative backend. The decoder emits
panel-native coordinates using the existing absolute touch transform, supports
up to ten type-B slots (this device exposes five), assigns contact IDs independent
of reused slots, and resynchronizes tracking/positions/current slot after
`SYN_DROPPED`. Startup-held contacts, foreground loss and disconnect cancel or
suppress input rather than inventing DOWN events. There is no device enumeration,
event fallback or EVIOCGRAB.

This is explicit diagnostic bring-up, not completed framework arbitration.
`CHROMIUM_INPUT_BRINGUP=1` requires the configured device/crop/rotation and the
platform bring-up acknowledgement. A private `0600` one-byte `input-enabled`
file controls the test seat. Normal runtime input remains off. Control-center
and IME visibility still need a real provider; this file does not solve that gate.

Tests exercised actual production code under ASan/UBSan and caught two errors:

- Re-enabling input while all contacts were already up initially swallowed the
  first new tap. Resume now clears suppression before decoding a new contact,
  while fingers held across the transition remain suppressed.
- Pinned Weston 10's default touch grab has an empty cancel callback. Calling
  notify_cancel alone neither sends a wire cancel nor balances active contact /
  idle counts. The adapter sends `wl_touch.cancel` to focused resources and
  clears only this seat's state; tests protect unrelated idle inhibits.

Bounded local input trials passed on CPU and scoped Mali, using the same engine:

- A raw `(257,760)` tap reached Chromium's button at client `(199.79,100)`.
- A drag scrolled the content by about 116-119px; two contacts were observed.
- Every observed event was trusted. Blocked taps produced no new DOWN/click.
- Blocking a held finger produced one web touchcancel, not a click. The first
  tap after recovery worked; final totals were seven DOWN, six UP, one CANCEL
  and three button clicks. Every checkpoint was required before trial completion.
- The native toolbar/web header was captured from completed plane 75, and
  MiniApp remained alive. These results are input routing evidence, not physical
  scanout/performance or full-system foreground acceptance.

Evidence: private `cooperative-touch-20261013-e` and
`cooperative-touch-gpu-20261013-a` under the build logs directory. Earlier a-c
are failed trials; d passed available checks but lacked the last checkpoint and
is superseded. No cloud game, Douyin, WPE data or default package was touched.
Backend SHA256: `e79a6dec8adcb1e90f257605b8de1e82e941c340dd979bdacaa7fc8811947daf`;
highest GLIBC requirement is 2.33. `npm test` and the ARM64 cross-link pass.

### Framework restart / kernel taint interaction

The existing `/userdisk/PenLaunch/restart.sh` safely cleared the old diagnostic
observer mappings, but this installed launcher refuses process transitions after
unsigned GPU modules have tainted the kernel. It fell back to stock rather than
bypassing that check. A normal device reboot cleared taint and restored the
existing plugin launcher with its settings intact. The fixed NODELETE observer
then returned unload=1 on this firmware without periodic retry logs. After the
GPU trial, reboot again restores a clean kernel/host state. Do not edit launcher
guards or patch mapped diagnostic libraries. WPE AMR, WebKit and JSAPI hashes
still match the frozen baseline.

## Remaining ordered work

1. Finish other-direction and second-SKU cooperative rendering acceptance;
   existing single-SKU evidence is not complete cutover acceptance.
2. Finish foreground-provider performance and multi-SKU/edge-gesture acceptance;
   then dual-finger gesture and native IME request/writeback adapter. Configured
   seat, cancellation and single-SKU control-center occlusion tests now pass.
3. Full Views UI, all settings, Profile/Guest and SQLite backup migration.
4. Session-safe posix_spawn supervisor, first-presented UI ready status, Home,
   rotation/Profile/GPU restart semantics and keyboard foreground grace.
5. Independent test AMR `8001779591038450`, collision check, full single-engine
   manifest/ABI and two-SKU functional/performance acceptance.

Do not continue old Douyin tests or enter a cloud game. WPE remains the default;
no permanent engine switch is authorized. Existing dirty Douyin status/script
and `.claude/` are unrelated and are not included in this batch's commit.

## Batch 4: foreground occlusion and keyboard prerequisites (2026-10-14)

Implemented a read-only `pen-visibility` guard. It verifies that the upper plane
is the single MiniApp primary on the expected CRTC, above our owned overlay,
with linear ARGB8888 and 1:1 geometry matching the DRM envelope. It checks every
pixel's alpha inside the browser rectangle, compares plane snapshots around the
read, pairs DMA-BUF START/END and releases all exported/GEM references. Format,
geometry, owner or sync uncertainty blocks and cancels input. The source primary
is never written or committed. A 50ms clear interval suppresses transition noise.

Only property descriptions/IDs are cached. Pixel mappings are not cached by FB
ID, since numeric IDs can be reused. Host ASan/UBSan tests cover opaque pixels,
outside-ROI pixels, owner changes, covering planes, scale, XRGB, failed sync and
100 repeated reads with no FD/GEM leak. This is not a kernel lease and does not
prove that a transparent frame cannot change immediately after sampling.

The diagnostic MiniApp now publishes onShow/onHide permission through a scoped
broker. Only its appId may attach. Paths, `0700` directories and `0600` regular
files are checked without following links. End/destroy blocks its session; stale
contexts cannot write another owner's permission. Broker filesystem tests run
under ASan/UBSan. These files belong to temporary sessions, not WPE user data.

Single-SKU CPU and scoped Mali tests passed native control-center open/close,
blocked taps while covered, restored taps, held-contact cancellation and web
input focus. Native overlay and framework remain separate, with no modeset or
MiniApp pause. The close gesture must originate at the panel's bottom handle;
the earlier mid-panel reverse swipe did not close it. Failed/contaminated trials
remain failed evidence, not acceptance.

Keyboard prerequisites now include a real Weston keyboard seat, initial map
focus and touch-to-main-surface keyboard focus. The diagnostic page reuses the
production textarea/global bridge and JSAPI file methods, but never starts WPE.
It keeps native objects/controller back-references outside Vue observation.
The build stages utility sources from their single production location; it
does not introduce copied utility implementations into the repository.

### What the keyboard tests actually establish

On this firmware, textarea focus produced no reliable IME evidence and auto
fell back to global. A visible keyboard and complete `123456` confirmation were
observed after a framework restart. File response, completion ACK and deferred
UUID close all completed. The latest explicitly global probe also confirmed the
complete seed. These are **MiniApp backend** checks with a mock consumer, not
Chromium web-input insertion, OOPIF, Chinese composition or selection acceptance.

Some earlier trials lacked final confirmation before the deadline; one was
contaminated by extra physical touches. A UUID alone is not display evidence,
and a capture taken too early is not proof that a dialog never appeared. No
framework/backend regression is claimed from these trials alone. The diagnostic metadata override initially used
the wrong nesting and the framework did not expose it through the expected
app-meta path. The probe now reads its own packaged debug config explicitly;
production remains auto and unchanged. Repeated-session reliability is open.

Next implement one native IME request/commit path (TextInputClient or Wayland
text-input integration), bind focus/session/sequence, and verify actual iframe
text insertion. The current compositor still logs that text-input-v3 is absent.
Do not mark keyboard migration complete or reintroduce JS value setter fallback.

### Performance and retained evidence

The initial byte-at-a-time alpha scan cost about 28ms. Vectorizable word reads
and property-schema caching reduced observed reads to roughly 5-8ms, but this
remains too costly to declare foreground performance accepted. Do not promote
it silently as a zero-cost production provider. Leading system gestures and
second-SKU layouts still need explicit arbitration tests.

Private evidence: `cooperative-visibility-20261014-c/d`,
`cooperative-host-20261014-a`, `cooperative-visibility-gpu-20261014-a`, and
`cooperative-keyboard-host-20261014-d/f`. The last keyboard probe was
`hole-probe.792AKf/8001779591038451.1_0_0.amr`, SHA256
`1fbdebaedf2071fca989ae468148f11664a18f1c59528d336680efe0ffc9810f`.
Backend SHA256 `bdbb900cbfc20cac9ac1e97a577438e969b964cad6ea7230451343417f0b03c1`;
highest GLIBC requirement remains 2.33. Native shell is now built and fingerprinted
with the platform module. Full `npm test`, cross-build and probe packaging pass.
The final log-reason-only rebuild is
`30c0e7998a7eae6bab04aa2265c5fd3a9346273793b4816216f20ccd073b4fec`;
it separates page-permission blocking from real visibility IO errors. Device
evidence above belongs to the preceding backend hash, not this final rebuild.
The WPE AMR, WebKit and JSAPI hashes still match the retained baseline. No Douyin
or cloud-game session was started, and Chromium is not the default package.
