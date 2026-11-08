# Portrait Compatibility, 2026-11-05

## Scope And Evidence

The reported site is `https://cg.163.com/`. Its public index bundle reads
`window.orientation` and registers `orientationchange`; the pinned Linux Blink
default does not expose that Android-stable runtime feature. This is a concrete
API compatibility gap, not proof that every cloud-game input problem has the
same cause. No account, game session, page injection or site-specific coordinate
override was used to inspect it.

The production RendererClient now enables Blink's native `OrientationEvent`
default before Blink initialization, retaining the extensions base hook. Values
come from the existing ScreenInfo, including native 270-to-minus-90 conversion.
This applies to renderer processes, including cross-site frames; it does not
grant sensor permissions or claim support for screen-orientation locking.
CSS-transformed content continues to use Chromium's own hit testing. The DRM
transport transform must not be applied again to web pointer coordinates.

## Menu Change

The shared native geometry makes portrait Tabs and overflow panels full width,
from below the toolbar to one fifth of the panel height above the bottom.
The existing dismiss view consumes touches in the uncovered area. Landscape
half-width Tabs and two-thirds-width overflow panels are unchanged. Internal
Settings/History/Profile pages keep their existing full content-area geometry.
Installed-trial coordinate helpers and their native geometry oracle were updated
with the production layout, not independently guessed visual positions.

## Scroll Investigation

The other chat's November 4 Y02 baseline found about 59.5 RAF fps in both
orientations with a proper viewport. Missing viewport metadata amplifies CSS
layout area, but did not reproduce the reported severe delay. Auto-hide was
disabled, only four physical-touch timing samples were collected per layout,
and no optical input-to-scanout measurement was taken. This does not clear real
Baidu/GitHub scrolling, toolbar reflow, event backlog or tile/paint stalls.

One concrete native scheduling hazard was found: automatic toolbar resize was
armed 120ms after the Aura fling-start event, even while Chromium continued
inertial scrolling. The Window now observes live frame widgets (including
cross-site widgets), restarting that quiet timer on native scroll/fling input
and ACKs. New touches, keyboard opening, navigation, widget destruction and
shutdown cancel the pending decision; an epoch rejects stale timer callbacks.
Inactive UI schedules no extra timer. This preserves the existing thresholds
and actual endpoint resize; it is not a claim to solve every heavy-page stall.

Do not change viewport scaling, refresh rate, raw touch timing, GPU policy or page
contents merely to hide this unmeasured issue. Remaining real-site comparison:
same device/page/profile/zoom in portrait and landscape; toolbar fixed visible,
fixed hidden, then auto-hide. Record actual viewport/scale, native input and
presentation timing, pending input, resize events and memory/CPU. Use bounded
traces; page RAF alone is insufficient evidence of physical smoothness.

## Build And Device Acceptance

The independent-root baseline build was already active when these fixes began.
Only authoritative project sources changed; the compiling upstream tree was
not hot-edited. Its saved input gate must reject mixing that baseline binary
with the newer source. After the baseline completes, stage the new overlays,
incrementally rebuild with fresh input fingerprints and qualify a new AMR.
Do not start another Ninja or rewrite the old manifest to bypass the gate.

`chromium/tests/fixtures/orientation-compatibility.html?rotate=90` supplies four
native-touch targets in a CSS-rotated container. Test rotations 0/90/180/270,
portrait and landscape, and both ordinary/fullscreen states. Its probe records
screen and legacy orientation, viewport, target centers, trusted pointer events
and DOM hit targets. `&lock=1` explicitly records lock acceptance or rejection;
unsupported lock is not reported as success. Use the local fixture first rather
than consuming paid cloud-game time.

Source geometry and hook tests are not Blink integration, new-binary or hardware
acceptance. The cloud-game fix and portrait-scroll root cause remain **pending
rebuilt-binary/device validation**. No package was installed or user data changed
for this source batch.

Source checks passed: shared production geometry and renderer-hook boundary
tests, actual toolbar quiet/ACK/cancellation methods under ASan/UBSan, 23 existing
toolbar lifecycle cases, 24 installed-Tabs protocol cases, profile geometry and
rotation UI fixture sanitizer checks. The mock Content/timer boundaries do not
certify real renderer dispatch or physical touch-to-presentation latency.
The complete production-embedder suite passed all 21 tests. Rotation trial
geometry passed all 61 cases after updating the obsolete narrow-menu assertions;
the native menu-performance and physical-scroll suites passed 6 and 11 tests.
The orientation fixture's JavaScript syntax was checked, not browser-rendered.

## Incremental Qualification

The independent-root baseline completed all 40,133 Ninja actions and linked
`pen_browser` successfully. Its engine SHA256 is
`ac5194ecf5124cf123587705aa6b42f312246763bcf72ae5851093ff443ba916`.
The following package stage correctly stopped with `Project inputs changed
during engine build`; no mixed-source AMR was assembled.

A fresh incremental qualification is prepared in
`/srv/chromium-build/migration-20261105-portrait`. It captures current inputs,
restages the authoritative embedder, reuses the completed object files, and
generates new build receipts. The old baseline receipts/log are retained, not
rewritten. The sequence then builds locked host-test dependencies, runs full
source/sanitizer checks, and assembles/verifies separate CPU/GPU packages under
`chromium-pen/migration-acceptance/20261105-portrait`. Deployment/publication is
not part of this managed sequence. Actual progress is in `full-build-status.json`
and `managed-build.log` in the new qualification directory. Do not edit project
inputs during that sequence or bypass its unchanged-input check.

The first full-suite runs stopped on extracted-method test fixtures that had
not added the new toolbar cancellation dependency (update UI, then navigation).
The affected update, navigation, panel-stack, content-reset and final-save
fixtures now execute the real cancellation method, with assertions for timer,
pending decision and epoch changes rather than a no-op stub. Their targeted
ASan/UBSan runs passed. The follow-up full qualification uses
`/srv/chromium-build/migration-20261105-portrait-r3`, retains the failed logs,
and additionally snapshots test inputs. These are test-boundary corrections,
not a reason to bypass full regression or claim device acceptance.

The next full run reached a migration-related normal-GPU reset test: its default
still selected a retired source kit while the runtime pins selected the freshly
rebuilt cohort. Normal reset tooling now requires an explicit source-kit path,
checks the current source pins and verifies the full source closure. The C
actor's historical source-kit comment is not used as a live authorization pin.
All 18 binding tests and 8 real-C-actor host tests passed with the reviewed new
kit, including rejection of absent, wrong and tampered source input. Retired
receipts/kits were not rewritten. Follow-up qualification is in
`/srv/chromium-build/migration-20261105-portrait-r4`, with the kit explicitly
provided alongside the cohort receipt. No hardware GPU policy was changed.

## Y02 Ordinary-Package Follow-Up

The r6 GPU AMR passed source-bound launch/ABI/dependency/license checks and was
installed preserving Y02 data. The physical launcher, native presentation,
GPU profile, address tap, local keyboard cancellation and orderly Home/owned
process/module return passed. Installer SONAME/RUNPATH rewriting was checked;
code/data/symbols were unchanged. This is not full browser or cloud-game approval.

An isolated-data portrait trial verified a 280x856 web viewport, native
portrait-primary/angle0 and numeric legacy orientation0, plus four trusted
corner clicks in a local CSS-rotated90-degree page. The first diagnostic page
incorrectly sized itself from its own transformed overflow; using the layout
viewport removes that fixture feedback. No third-party page was modified.

The same trial exposed a real menu bug: the outer portrait panel was shortened
but OverflowGrid still requested the old full content height. A tap at the
Settings cell entered Profiles (panel10 instead of3). Tabs reported the correct
12-row positioning (active6, offset23, max109). Original user data hashes,
framework/boot, modules and process cleanup were preserved after all trials.
Evidence is under `chromium-pen/acceptance/y02-portrait-functional-122159`.

The fix derives preferred grid dimensions from the same panel geometry, minus
the ScrollView border, instead of root width/height. Native geometry and the
actual preferred-size statements have focused ASan/UBSan regression coverage.
A new r7 build/package and Y02 reinstallation/retest are required; the r6 AMR
must not be relabeled as containing this follow-up fix.

## R7 Qualification And Y02 Installation

The follow-up r7 engine, complete `npm test`, ASan/UBSan, GPU source-cohort,
license, runtime ABI/dependency and current-source launch checks passed. File
access traces passed with the retired build/project roots masked. Retained
release and rollback artifacts were unchanged. Separate CPU/GPU packages were
qualified; only the GPU package was installed on Y02, preserving existing data.
No release was published, and Y07/Orange were not changed by this follow-up.

Installed AMR SHA256:
`5c2dc168e107281f16e53f43b573729722a8eaaea3b1af1e60879560c11a372e`.
Qualification: `/srv/chromium-build/migration-20261105-portrait-r7`.
Installation evidence:
`chromium-pen/acceptance/portrait-fixes-20261105-y02-r7-install`.
Isolated functional evidence:
`chromium-pen/acceptance/y02-portrait-functional-130613`.

Physical launcher startup presented in 3.493 seconds with the GPU profile.
Address-bar touch, local keyboard cancellation and orderly Home exit passed.
The temporary local Profile then verified:

- Portrait panel280x936 with viewport280x856, legacy orientation0 and four trusted
  clicks matching DOM hit targets inside CSS-rotated90-degree content.
- Twelve Tabs with active6 centered at offset23/max109; the uncovered bottom
  area dismissed the panel without leaking pointer events into the page.
- The Settings cell now opened panel3, not Profiles/panel10.
- Fullscreen entry restored viewport280x936; exit restored280x856. Four transformed
  corner clicks remained correct in both states.
- The real rotation menu restarted into native936x280 with viewport936x236,
  legacy orientation90 and correct transformed corner clicks; GPU remained on.

Original data files were restored with matching hashes. Browser/compositor/GPU
owner processes exited, the owned plane75 had FB0/no CRTC, and the module set and
kernel taint matched the pre-test baseline. Framework/boot identity was unchanged
and the prior display sleep state was restored.

These results supersede the earlier pending-build/install status only for the
checks above. They do not establish optical pixel correctness, all four output
directions, actual NetEase game compatibility, orientation-lock support or
heavy-page scrolling performance. Those remain separately pending; no paid
cloud-game session was used.

## NetEase Manual Gameplay Capture (2026-11-05)

The user opened the game and supplied all touches. A source-bound r7 diagnostic
package with input enabled was installed with unchanged data-file hashes. The
bounded passive capture did not navigate, inject touches or change the site's
coordinate code. This used the user's ad-earned game allowance, not the isolated
local fixture. The user reported that dragging did not control the game.

Private evidence is under
`chromium-pen/acceptance/netease-touch-20261105/session-192957` (not committed).
It contains 248 geometry samples, 1296 bounded/deduplicated DOM events, five page
screenshots and a read-only inspection of the registered SDK listener's closure.
The event ring is sampled; its event count is not a lossless dispatch metric.

- In native landscape, hiding chrome changed viewport936x236 to936x280.
  The settled video rectangle was x0/y21.5/width936/height237, without CSS rotation.
- The live SDK cached the same rectangle, with scaleX3.050213675 and
  scaleY3.037974684 for its 2855x720 control space. The decoded video was2856x720.
  This observation does not support a stale rectangle or90-degree transform as
  the cause in this particular settled landscape state. It does not validate
  portrait, transitions or physical finger-to-pixel alignment.
- Trusted pointer/touch DOWN, MOVE and UP reached VIDEO; two VIDEO touch-cancel
  events were also recorded. Receiving DOM events does not prove that the SDK
  processed or transmitted remote-control commands. The send gate, channel state
  and actual outgoing control sequence were not captured and remain unverified.
- `ontouchstart in window` was false although maxTouchPoints was10. The actual
  SDK nevertheless registered video touch listeners and identified mobile mode;
  the feature-detection mismatch alone is not an established root cause.

The ordinary r7 package was restored with a preserving installation and left at
the launcher. Owned processes exited, plane75 was disabled, forwarding was
removed, and module/taint state was unchanged. No production input fix was made
from this capture. NetEase gameplay touch compatibility remains **failing**;
do not reopen a billable session merely to repeat these already recorded facts.

### Local Control-Transport Isolation

`chromium/tests/fixtures/cloud-control-probe.js` adds an original, local-only
canvas control surface to the orientation fixture. Real touches are transformed
back through the CSS matrix, encoded into a1920x1080 control space, sent through
two native RTCPeerConnections and echoed back. It does not use NetEase code,
real capture devices or an account. The private actor temporarily isolates the
app data, then restores all original data-file hashes and owned resources.

Y02 r7 evidence `chromium-pen/acceptance/y02-cloud-control-195349` passes native
landscape and portrait with a CSS90-degree board. Both record complete trusted
DOWN/MOVE/UP sequences and exact RTC echo; endpoint rounding is within3 encoded
pixels in these cases. This is not proof of all intermediate evdev packets or
remote-game command delivery. A second local r8 trial additionally passes with
`touch-action:auto` and without preventDefault, as well as explicit touch capture;
its evidence is under session200450's `y02-cloud-control-200820`.

The first r8 capability candidate used an unrecognized literal startup switch:
hardware still reported `ontouchstart` absent. That candidate is **not a fix**.
The corrected source uses Chromium's `kTouchEventFeatureDetection` and
`kTouchEventFeatureDetectionAuto` constants (`--touch-events=auto`), retaining
explicit diagnostic overrides. ASan/UBSan tests execute the production startup
branch; successful hardware capability detection must still be asserted.

Session200450's real-game attempt was interrupted by a framework onHide and
host-stop before gameplay capture. Ordinary data-preserving restoration passed;
it supplies no SDK/send-path approval. The next diagnostic additionally observes
the SDK send gate, active slots, native RTC channel state and getStats message
counters, plus WebSocket frame totals only (no payloads or authentication URLs).
Local success must not supersede the user's real-game failure report.

## Wide H.264 Decode and Apparent Input Latency (2026-11-05)

The next capture established a separate, reproducible latency defect. The live
stream was2856x720, beyond the adapter's arbitrary1920-pixel H.264 width limit.
MPP initialization was followed by software fallback. Client receive-to-video
callback delay reached4.8 seconds median and10.9 seconds maximum. This is video
backlog, not a measurement of network round trip or complete touch latency.
Trusted event timestamp-to-handler delay was15.7ms median/35.2ms P95; this does
not include delay hidden by earlier timestamp translation or remote processing.

The production H.264 capability, MPP frame validation and CPU-copy width guard
now accept up to3840x1088. HEVC remains1920x1088. Stride, format, allocation,
consumer lease and DPB limits remain bounded. Actual adapter tests first failed
on the old limits, then passed under ASan/UBSan, including excessive-width and
HEVC rejection. On Y02 the real native adapter decoded60-frame2856x720 and
3840x1088 H.264 samples with EOS, no drops and retained-frame lifecycle checks.
These probes are correctness evidence, not decoder throughput benchmarks.

R10 qualification passed targeted production/MPP regressions, patch replay,
dependency checks, ARM64 ABI, license, manifest and source-bound launch gates.
Full `npm test` was not rerun in this narrow batch. Ordinary R10 AMR SHA256:
`9f5a2fdb646e7ab23d181506d6f656d1c304e56ac77e7c26d2171dc65c578e3c`.
It is installed on Y02 with user data preserved, diagnostics disabled and no
diagnostic timeout. No Y07/Orange installation, commit or release was performed.

The diagnostic real-game session continuously decoded2856x720 through MPP,
without software fallback. In the final30-second sample, receive-to-compositor
submission was19.8ms median/28.1ms P95; receive-to-estimated-display was51.1ms
median/58.7ms P95. Native processing was9ms median/14.5ms P95 at30fps. Estimated
remote capture timestamps still showed a multi-second offset and are not a
validated remote clock. These figures must not be presented as touch-to-photon
latency or physical scanout measurements.

Private ordinary-package evidence is under
`chromium-pen/acceptance/netease-touch-20261105/normal-212221`. Real evdev touches
dismissed the activity and announcement, entered the existing game, opened and
closed its settings menu, and rotated the camera in both directions. The menu
first appeared in a DRM sample0.789s after beginning a180ms hold (absent at0.366s),
including command/capture overhead; this is only a coarse response bound. The
normal-rate camera trial used30 move steps over500ms. The earlier camera trial
accidentally requested500 steps and is not a representative input-rate sample.
Continuous MPP output exceeded19000 frames with held counts2/3 and no fallback.

The read-only snapshot tool also needed a diagnostic fix: `/dri/0/clients` can
contain non-master render-node clients (minor128) while MiniApp owns card0.
These no longer invalidate an otherwise verified master table; unknown/control
minors, a render master and a missing/wrong primary master still fail closed.
The real snapshot implementation passes ASan/UBSan regression tests. Old output
must not be reused after capture failure; the tool deliberately refuses to
overwrite files. Dynamic DRM snapshots are not retained leases or optical
tearing evidence.

The top/bottom bands persist: a2856x720 remote picture occupies approximately
936x237 within936x280. A toolbar/stream-aspect transition is a hypothesis, not a
confirmed cause; no stretching or site-specific coordinate patch was applied.
Full portrait gameplay, precise physical touch latency and the bands remain
pending. These results supersede the earlier failing landscape drag status only
for the specific native-landscape controls exercised above.

Final ordinary-session cleanup passed: no browser/supervisor/Weston/GPU-owner
processes, plane75 disabled, no ADB forwards, and owned diagnostic files removed.
MiniApp PID/birth, boot identity and kernel taint were unchanged; the original
display sleep state was restored. The source-qualified ordinary R10 package
remains installed. Evidence: `normal-212221/cleanup.json` in the private tree.

## Keyboard Return Half-Frame Capture (2026-11-05)

The user confirms the R10 latency is no longer visibly problematic. A separate
failure is now reproduced: in native-landscape browser mode the cloud phone is
rendered sideways by the page; opening its VIA browser input invokes the local
Chromium keyboard, and after closing that keyboard the picture becomes partly
black and appears stuck. This user confirmation does not approve portrait or
all cloud-phone input/rotation transitions.

Read-only Y02 evidence is under the private
`chromium-pen/acceptance/netease-touch-20261105/current-risk-221053` (complete
sideways cloud-phone launcher) and `current-risk-221140` (failure). The latter
DRM snapshot contains content only in approximately the top112px of936x280,
with the remaining area black. Both captures use the current user's same browser
session. There was no injected touch, navigation, refresh, installation or
browser shutdown during this inspection.

The owned DRM plane still has a full280x936 framebuffer and full-size source
and destination; this is not evidence of a shortened plane. The local keyboard
logged open and a confirmed `local_done` termination. MemAvailable was about
291MiB at the nearby sample; no OOM, MPP failure or software-fallback message
was found in the captured interval. These observations do not identify which
upstream layer first generated the black region.

Repeated WebRTC no-decodable-frame/keyframe requests and exhausted NACK retries
were already present before the keyboard transaction and continued afterwards.
They are a separate reception/recovery risk, not proof that closing the local
keyboard caused packet loss or that the connection had no media. The current
production package has no remote-debugging endpoint, so DOM viewport, scroll,
video dimensions and receive statistics were not available in this inspection.

Inspection of the site's public run script/CSS shows an invisible input outside
the video container, used for remote text entry. This makes focus-induced scroll
and transformed ancestor clipping relevant hypotheses. The native keyboard is
a Views overlay and its close path does not itself resize WebContents; neither
a missing native viewport restoration nor a site error is established yet.
Do not add a NetEase-specific scroll/blur/CSS patch from this evidence alone.

An independent source limitation remains: current H.264 admission accepts wide
3840x1088, but not tall720x1920/1080x1920 streams. This is a real capability
asymmetry, not a proven cause of the observed half-frame, which requires actual
stream-size evidence. Extending it requires codec/layout bounds and native
portrait sample validation, not merely swapping the advertised dimensions.

The next diagnostic reproduction must correlate pre-focus, keyboard-visible
and post-close WebContents/layout/visual viewport, document scroll, transformed
video/container rectangles and decoded frame layout. Compare the browser image
with physical DRM output, then test remote keyframe/decoder recovery separately.
The half-frame and freeze remain **unfixed**; no production change or hardware
fix claim was made by this read-only inspection.

## Invisible IME Proxy Scroll Fix (2026-11-05, R11)

Follow-up R10 diagnostic evidence `netease-touch-20261105/session-222234`
establishes the immediate cause of the half-screen image. Focusing the real
transparent input changed document scrollY from141 to309, while both layout and
visual viewports remained936x280. The video rectangle moved from y0 to y-168;
only112px remained visible. The1280x720 source video was complete. This is not
a cropped DRM plane or a half-decoded source frame. The controlled diagnostic
focus call reproduces the displacement before keyboard closure itself.

The page rotates its container and video in opposite directions. Focusing its
invisible proxy invokes Blink's ordinary focus/selection reveal, moving the
whole transformed presentation. A stock host Chrome also reproduces the
authored local fixture's hidden-focus scrolling; this is an integration policy
for the full-panel native keyboard, not a claim that all upstream Chrome focus
scrolling is broken. No site's script, style or SDK coordinates are patched in
the production fix.

Patch `0650-preserve-invisible-ime-proxy-scroll.patch` adds one shared policy
used by text-input focus reveal, selection/caret reveal and focused-editable
auto-scroll. Only editable controls under a computed opacity-zero ancestor are
suppressed. They retain focus, selection, composition and input. Visible and
partially transparent controls retain ordinary reveal; explicit scrolling APIs
are unchanged. Flat-tree ancestors include local shadow boundaries.

The browser enables `pen-invisible-ime-no-scroll` only in renderer children of
the native runtime using its built-in keyboard. System-backend and non-runtime
launches retain previous behavior. Explicit diagnostic rollback is
`--pen-allow-invisible-focus-scroll` on the browser. Neither this setting nor
the underlying switch is a normal user preference.

Production-policy and child-launch boundary tests pass ASan/UBSan. The standard
source suite now includes them. The engine built successfully from67 replayed
patches, and the production dependency gate checked12255 targets. Qualification
ran23 production regressions plus the2 new policy tests, then validated engine
notices,88 runtime ELF/ABI/dependency entries and current-source AMR binding.
Full `npm test` and all-SKU/all-direction acceptance were not rerun this batch.

Y02 R11 evidence `netease-touch-20261105/session-224513` verifies:

- The actual NetEase proxy retains scrollY0 and unchanged video bounds on focus.
- The real local Views keyboard opens; native touch on Done closes it once.
  Both toolbar-visible936x236 and toolbar-hidden936x280 cases retain full video
  bounds. DRM screenshots include the real keyboard and complete returned page.
- An original temporary srcdoc fixture exercises input, textarea and
  contenteditable in the installed renderer. Hidden focus, text insertion,
  selection and blur preserve scroll. A fully offscreen visible editor still
  reveals, and explicit scroll remains effective. The temporary frame is
  removed and parent geometry is unchanged. This is not cross-origin OOPIF or
  every editor/framework acceptance.

One initial fixture incorrectly required a partially visible control to scroll
in an embedded frame. The corrected visible-control test uses a genuinely
offscreen editor; this does not remove the visibility control or change the
production policy. The original half-screen screenshot and failing R10 focus
trace remain retained as the regression evidence.

Qualified ordinary AMR SHA256:
`8515ba4b8ac390063b3a18410cc7282dbb1496cb4dcebcd72a1628418c02d75f`.
Qualification directory: `/srv/chromium-build/migration-20261105-ime-r11`.
The ordinary package is installed on Y02 with diagnostics off, timeout0 and
user data preserved through installation. Tests ended at the launcher; browser,
Weston and GPU-owner processes stopped, modules/taint were unchanged, and the
diagnostic forward was removed. No commit, push or public release was made.

This supersedes the unfixed status for the observed invisible-focus half-frame
path only. Existing aspect-ratio bands, other output directions/SKUs, tall H.264
capabilities and WebRTC loss/keyframe recovery remain separate work. Repeated
keyframe/NACK warnings must not be claimed fixed by suppressing focus scroll.
