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
