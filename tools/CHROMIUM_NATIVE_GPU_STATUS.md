# Native MiniApp GPU Session Acceptance

## Implemented Changes

Pen Browser still uses the native supervisor, never `run.sh`. The independent
appId 8001779591038450 package does not replace WPE or import/delete its cookies.

- The supervisor watches the first successful Views presentation. In `auto`, a
  GPU failure before that receipt may retry CPU once, only after both child
  groups, GPU owner and generation IPC have safely finished cleanup. The CPU
  retry preserves the original navigation and reports `cpu-fallback`.
- A first-frame wait is limited to 10 seconds after browser spawn. A presented
  session, `required`, deliberate exits 72/73/74/75 or failed ownership cleanup
  cannot trigger this automatic retry. Runtime slow frames never switch CPU.
- `gpu-profile` is atomically published for CPU-off as well as GPU/fallback, so
  a previous GPU receipt cannot masquerade as the new CPU generation.
- MiniApp gives each `ready -> starting` transition a new presentation deadline.
  Stable readiness clears it; polling cannot extend it. The 60-second overall
  budget includes probing, a GPU presentation attempt, cleanup and one CPU try.
- Readiness polling uses 100ms only while awaiting presentation, then returns
  to 1 second. The watchdog has its own cancellation token. This removes the
  previous idle-poll delay in re-enabling host input without permanently
  polling JSAPI ten times per second.

## Production Code Tests

`npm test` executes the real native supervisor under ASan/UBSan with fixture
children. Early GPU exit and first-frame timeout retry once; required GPU,
post-presentation crash and GPU-owner cleanup failure do not. The same parent
PID survives the CPU retry and the original URL is retained. Existing 73/75,
74, host-stop and neutral-environment tests remain in place.

The lifecycle regression first failed with the old startup deadline and idle
one-second readiness poll. It now covers separate restart deadlines, cancellation,
non-extension, finite timeout and fast transition to presented state.

These are actual production-controller tests, not injected Mali/DRM hardware
failures. Fault cleanup and first-frame recovery on hardware remain unaccepted.

## First-SKU Hardware Evidence

Device: ARM64 RK3562 dictionary pen, kernel 5.10.160, panel 960x266,
direction 270, DRM 480x960. Test URL is a private LAN fixture, not a live site.

Receipt `native-gpu-20261015-a` establishes first native GPU presentation,
configured input/gesture/fullscreen and Home cleanup. Receipt
`native-gpu-20261015-e` additionally establishes real Appearance GPU off/on
switches through physical evdev input, not database edits or synthetic DOM.

- `gpu_compositing=enabled`, Mali-G52 ANGLE renderer, real shader/readback and
  continuing WebGL RAF progress were verified before and after restarting GPU.
- Maps contain Mali only in the GPU process and Weston. Browser, renderers,
  zygotes and utility processes do not. This proves scope, not memory savings.
- Off/on use profiles `cpu-off/gpu`, with one supervisor PID/session and the
  same active URL. The second switch waits for the host input permission to
  return as well as the presentation receipt.
- Off/on test waits beyond the original 30-second startup deadline. It would
  previously have been susceptible to the stale-deadline shutdown.
- Native two-contact delivery, three immediate admission taps, control-center
  coverage, triple-pair gestures and immersive setting propagation also passed.
- In the e receipt, first UI-ready was 1.916s and Home cleanup was 0.924s.
  These single samples are not performance promotion or physical refresh rate.

Private evidence resides under `/srv/wpe-build/chromium-pen/logs/`.
Runtime: `pen-m150-dc7ad1ba43f2-96ee9e2a`.
The e archive SHA256 is
`98c0246cba593316fca32791c18aa3fd361f1e0e664b0bf02a8052961928e4f7`.

The final `native-gpu-20261015-f` trial repeats off/on on the 60-second-budget
package and additionally verifies physical global-keyboard `q` confirmation
through the native focused input after GPU restart. It passes scope/readback,
input/fullscreen/menu setting checks and Home cleanup (0.735s). Latest tested
archive: `/srv/wpe-build/chromium-pen/packages/miniapp-kjr4bs7j/8001779591038450.1_0_0.amr`,
SHA256 `14cb439687153a5a5efaf939766f2ad8bcba89e7738485f87c129e34172826be`.
The later source-only watchdog branch preserves WPE's original interval instead
of changing it to Chromium's adaptive timeout; Chromium behavior is identical.

Earlier b/c/d switch trials failed test admission/coordinates: the GPU row was
offscreen, a tap preceded host permission, or a fling moved the target. Their
partial results are not switch acceptance. The corrected injector uses a
stationary hold before UP for deliberate list positioning, and retains normal
swipe semantics for scrolling tests. DRM snapshots corroborate the targets.

After every trial the owned processes, decoder descriptor, modules, forwarding
and test app were cleared; MiniApp remained running and unpaused. Unsigned
module loading leaves kernel taint 4096 even after unload. Normal reboot,
without changing PenLaunch guards, restores a clean kernel/plugin host. No
cloud-game minutes, Douyin, WPE data or default package were used.

## Still Required

- Second SKU, portrait and all four physical rotations.
- Fault-injected hardware startup/cleanup and longer repeat/performance tests.
- Complete native IME including textarea, Chinese, empty/selection/cancel/OOPIF.
- Integrated H.264/MPP, WebRTC/DataChannel, system volume and media lifecycle.
- Full Profile/Guest/Cookie/settings/data-import UI matrix.
- Public CPU/private GPU release separation, sandbox and disputed media-plugin
  licensing gates. This remains a private no-sandbox development package.
