# 1.1.0 Focused Native Back And Inertia Trial

## Scope

Date: 2026-11-29 (Asia/Shanghai). Branch: `dev`, executable source commit
`8d9efed`, including rejected-edge timestamp fix `f7dc823`.
Installed ordinary application: `8001237796221269`, version `1.1.0`.
AMR SHA256:
`4d2a8c11fda72615e8550e42b9169fb01e47609529a869d5bda218acb8dbd428`.

This was a focused device trial, not release qualification. No browser source,
driver, firmware, version, main branch or publication was changed in this trial.
The pre-existing audit-document worktree changes were preserved.

## Method

- Verified four registered AArch64 devices and the installed runtime binding.
  Used their configured evdev nodes and native display geometry. Ordinary
  foreground permission remained authoritative; no permission file was forced.
- Used an owned deterministic HTTP page with two real same-tab history entries.
  The page only observed native touch, scroll and pageshow events; it did not
  synthesize scrolling, prevent touch defaults or implement a fling animation.
- Recorded the actual injected physical UP interval and subsequent page scroll
  timestamps. A positive inertia sample required more than 20 CSS pixels of
  further movement and a scroll event later than 100 ms after UP. The first
  35 ms after UP were excluded as potentially in-flight direct movement.
- Per device: three center vertical flicks, three left-edge vertical flicks,
  three actual left-edge Back operations, plus short-edge and non-edge horizontal
  negative cases. Back had to produce actual `back_forward` pageshow evidence;
  the consumed gesture could not produce a web touchstart on the source page.
- Retired the first interrupted Y02 observation: its HTTP fixture process exited
  before navigation/scroll observations completed. Repeated it using a separate
  bounded service and verified that service remained alive.

## Results

| Device | Native geometry | Back | Negative cases | Initial inertia |
| --- | --- | --- | --- | --- |
| Y01 / Orange | 960 x 266 | 3/3 | 2/2 | 6/6 after session restoration |
| Y02 | 936 x 280 | 3/3 | 2/2 | 0/6 after creating a test tab and navigating |
| Y02-1 | 936 x 280 | 3/3 | 2/2 | 0/6 after creating a test tab and navigating |
| Y07 | 568 x 1210 | 3/3 | 2/2 | 0/6 after creating a test tab and navigating |

All accepted Back operations consumed the gesture: no source-page touchstart.
The failed inertia samples still contained an ordinary DOWN/UP and direct
scrolling, without a web touchcancel. They are not missing-touch samples.
Orange's positive tails lasted approximately 357-375 ms. These different-sized
gestures are functional observations, not cross-model performance comparisons.

## Y07 Same-Package Isolation

Without changing any executable, firmware, preference or driver:

1. Exit and restart, restoring the same test tab without typing its URL:
   inertia passed 6/6. Tails lasted approximately 1.54-1.70 seconds.
2. Open the built-in address keyboard, cancel it, then flick: 3/3 retained
   inertia. Merely opening/closing the keyboard is not a sufficient trigger.
3. Open the address keyboard and confirm the unchanged URL: 3/3 retained
   inertia. Address confirmation alone is not a sufficient trigger either.
4. Create another logical tab and close it, restoring the original test tab,
   without using the keyboard: all three subsequent flicks lost inertia again.
   The user independently observed the missing inertia during this run.

The repeatable failing boundary is live WebContents replacement/restoration,
not simply screen orientation, a particular firmware, or rejected Back replay.
Audit `Window::CreateContents`, live-tab activation/restoration, new widget
input/focus ownership and fling scheduling next. This is a narrowed reproduction,
not proof of which individual focus/observer/scheduling operation is wrong.
Do not declare the inertia issue fixed or use process restart as its production
workaround. The edge timestamp regression fix remains necessary but insufficient.

## Limits And Cleanup

- No historical same-device latency baseline, physical scanout timing or P95
  performance acceptance is claimed. Read-only sampled DRM images were only UI
  observation aids, not leases or tearing evidence; Y07 aids were downsampled.
- Removed only the test-created tabs and temporary device helpers. Retained
  original logical tabs, Profile, Cookie and site data. Issued normal Home stops
  and checked owned browser/supervisor/Weston/GPU-owner exit and overlay release.
- Stopped the owned HTTP fixture. No cloud-game time, production telemetry
  substitute, release installation, main merge, push or publication was involved.
- Raw observations remain outside Git in the private `dev110.PaYOXiTr` trial
  directory. This report intentionally excludes device serials, raw logs,
  credentials, binaries and personal page contents.

## Follow-Up: Confirmed Pointer-ID Failure And Fix

2026-11-29, `dev`, source changes through `906b8ac`. This follow-up supersedes
the earlier interpretation of the WebContents boundary, not its failed device
observations. Creating tabs and typing their addresses consumed enough contacts
to expose a separate counter limit; WebContents replacement was not sufficient
evidence that focus ownership caused the loss of inertia.

The evdev decoder deliberately assigned monotonically increasing internal
contact generations. `pen-input.c` previously forwarded those numbers directly
as Weston/Wayland touch IDs. Pinned Chromium's `MotionEvent` permits pointer IDs
only through 31; `VelocityTrackerState::GetVelocity` returns zero outside that
range. Failing device observations included native web touch IDs 49, 50 and 51,
ordinary DOWN/UP and direct movement, but no fling. Restarting reset the counter,
which explained why the same binary could initially scroll with inertia again.

Commit `5e62ea3` adds `pen-touch-ids.h` to the production delivery path. Internal
contact generations remain unique; active client IDs are mapped to 1..31. The
mapping survives MOVE, preserves distinct simultaneous contacts, and retires an
UP's ID until the next source report. Unknown/duplicate/exhausted mappings cancel
rather than overwrite an active contact. It is not a modulo operation. Existing
gesture recognition, frontend authority, calibration and client immediate-touch
dispatch remain unchanged. Enabling Wayland client frame batching would require
separate protocol qualification.

### Source And Build Evidence

- Actual production mapping: 100,000 contact lifetimes; actual `deliver()`:
  1,000 source IDs above 10,000. Includes simultaneous contacts, same-report
  replacement, exhaustion, cancellation and recovery under ASan/UBSan.
- `test_evdev_seat.sh` passes, including existing authority, replay, resync,
  decoder, gesture and readiness regressions. No permission bypass is used.
- The ordinary source-bound AMR also contains the context-scoped JSAPI creator
  (`0bf558e`) and removed About project-address row (`a894828`). The native
  context fixture includes 1,000 cycles and a required old-singleton negative
  control; lifecycle and late/hidden-return regressions pass.
- Rebuilt Chromium, platform and JSAPI; qualified AArch64/glibc 2.31 dependency
  providers, runtime closure, production GN graph, patch/overlay inputs and
  standalone launch contract. This is focused development verification, not
  release qualification or a glibc 2.31 physical-device claim.

Application/version remain `8001237796221269` / `1.1.0`.
AMR SHA256:
`0e26e3a82a8410ae56179bb43850ffdc4416e0a34dbee064388b0600a23b2acd`.
Runtime manifest SHA256:
`2ee5b1315c8a29b60c1ffe0af1beecc24880514933f551be9f1bc90e23960c52`.
Launch-contract SHA256:
`3071e828f5bc81e0710af0bf5ad2a5b60766c8aa00bf4819131693061f14e87f`.

### Follow-Up Device Matrix

Use the same ordinary AMR, real configured evdev input, passive DOM observations
and actual UP timestamps. Each completed device includes 160 additional native
taps in one session, short/center/left-edge flicks, real history Back and negative
cases, web keyboard cancel/confirm, live tab replacement, and all four display
modes. Do not infer physical frame timing or a historical P95 improvement.

| Device | Install | Inertia / Back | Reentry and cleanup |
| --- | --- | --- | --- |
| Y02 | Passed; data hash unchanged | 51/51 flicks, Back 3/3, negative 2/2; four directions | Four mode reentries; MiniApp unchanged; original four tabs restored; owned resources released |
| Y01 / Orange | Passed; data hash unchanged | 51/51 flicks, Back 3/3, negative 2/2; four directions | Four mode reentries; MiniApp unchanged; original three tabs restored; owned resources released |
| Y02-1 | Passed; data hash unchanged | 51/51 flicks, Back 3/3, negative 2/2; four directions | Four mode reentries; MiniApp unchanged; original one tab restored; owned resources released |
| Y07 | Passed after reconnection; data hash unchanged | 51/51 flicks, Back 3/3, negative 2/2; four directions | Four mode reentries; MiniApp unchanged; original eight tabs restored; owned resources released |

The initial follow-up harness included a preceding Top-button contact in one
counting window; all six fling tails were positive but that window is retired,
not counted as six accepted samples. Corrected the private reset control to
explicit `window.scrollTo` and isolated samples by the actual DOWN/UP interval;
the subsequent six center and six short samples passed. No browser behavior or
acceptance threshold was changed to obtain those results.
The final Y02-1 Back/edge matrix was also rerun with this exact DOWN-window
isolation; its earlier windows containing a delayed reset contact are retired.
All six accepted replacement samples contain exactly one DOWN/UP and no cancel.

An Orange live-tab actor initially mistook an already-expanded capsule for a
compact one and returned to the original Poki tab instead of the fixture. Its
three no-event samples are invalid page-selection windows, not inertia results.
Repeated that boundary with screenshot-confirmed creation of the extra logical
tab and closure of only that new row: all three subsequent flicks passed. Final
read-only database checks confirm that the original three tabs and active item
are preserved. The actor no longer closes rows after unverified UI creation.

All four completed devices have same-session native presented-renderer evidence
(`gpu`, flags 510), actual rendered DRM UI samples, Mali mappings confined to the
Chromium GPU child rather than Browser/Renderer/Zygote/utility processes, and
`run-log-status=ok`. About top/bottom samples confirm version 1.1.0 and the absent
project-address action. New framework-log windows contain zero disabled-object,
keyboard-profile-read or browser-stop failures. Device boot and MiniApp PID
remain unchanged. Installation preserves the existing data-tree hash; final
read-only database checks preserve original Profile, tabs and active item.

The two-finger failed-candidate check preserves distinct IDs 1 and 2 and balanced
lifetimes on all four devices. The existing recognizer can first cancel an
already-dispatched single finger, then replay both complete contacts; these
observations do not claim a newly changed gesture protocol or six-event-free
triple-tap behavior.

Stopped the owned HTTP fixture and removed only this trial's device helpers.
No ADB forwarding was created. All four owned browser/supervisor/Weston actors
are gone, overlay 75 is unbound, and the original module-name sets are restored;
borrowed system modules remain. No system host restart, firmware mutation,
uninstall or whitelist bypass is involved. Y07 was initially absent from ADB,
then reconnected by the user after the first three-device receipt. Verified its
identity and installed the identical archive; the matrix above includes that
later acceptance. Its full-resolution native DRM About sample shows all six
remaining rows and no project-address action. The original eight tabs, active
item and borrowed system module set are preserved. This does not revise the
earlier failed inertia observations from the old archive.

Raw evidence and temporary actors remain outside Git in the private
`inertia-final110.EMPMG7mR` trial directory. All four have actual device evidence. No
release, push, main merge, firmware/whitelist change or production telemetry
substitute is involved.
