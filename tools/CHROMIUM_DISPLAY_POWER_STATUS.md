# Chromium Display Power: Scoped Evidence

## Scope

This batch leaves Chromium, Weston, Mali and MPP rendering behavior unchanged.
It adds a read-only startup admission check and an explicit, finite physical
power diagnostic. It does not establish energy, temperature, universal suspend,
long-duration or complete-browser acceptance.

Use explicit ADB serials. Y07 is `7G12000010905426`; Orange is
`MEB0400008900794`. Do not operate another connected device by omission.
Neither device may receive a kernel/boot/DT change or the known-unsafe Orange
GPU module. Orange currently has no Mali node and is a CPU/VPU control.

## Actual Observations, 2026-10-24

The earlier four-direction codec trial failed before the codec began: native
presentation existed but its input scene gate stayed blocked with the screen
asleep. That retained failure does not prove that normal Home/sleep leaks a
browser process.

Fresh Y07 trials use the existing diagnostic engine SHA256
`540b040ad2f0d624439016e76ae4d079ca6192702bfe22b64aa2bd1a74015ac5`
and unchanged cooperative platform, scoped Mali and direct MPP:

- `display-power-baseline-20261024-bz/y07`: awake RAF and KMS counters advance;
  approximately one second after a verified short power key, owned browser
  processes are absent, the CRTC is inactive and stock GPU runtime state is
  `suspended`. Five further off-screen seconds retain that state. Waking causes
  normal MiniApp `onShow` startup with a new browser session.
- `display-off-start-20261024-ca/baseline-y07-v2`: explicitly start Frame while
  asleep, observe three seconds, then wake. All three samples show no owned
  browser process and a suspended GPU. This old package **did not reproduce**
  an off-screen startup leak; the observation window is not a universal proof.
- `display-off-start-20261024-ca/candidate-y07`: the new frontend/bridge passes
  that same finite case and the separate live sleep/wake case; cleanup restores
  the host, removes app8450 and releases this trial's resources. This is startup
  hardening/regression evidence, not a claimed fix for all historical heating.

Artifact directories above are under
`/home/ls-jl/dictpen/chromium-artifact-archives/`. Retain failed preflights:
the first off-start attempt lacked Pillow in the system interpreter; a later
CPU media preflight rejected a GPU-containing package. Neither is device
acceptance; the latter correctly requires a separate `cpu-clean` runtime.

### Orange Regression

`display-off-start-20261024-ca/candidate-orange-v2` uses the same diagnostic
engine, the new bridge/frontend and a separately assembled `cpu-clean` runtime:
`pen-cpu-m150-540b040ad2f0-106be81b2b2d90ff`. It is not a Mali test or a power-key
test; Orange's backlight class is `backlight`, not Y07's `dcs-backlight`.

All four real direction sessions pass panel/viewport geometry, retained DRM
marker/circle pixels, trusted taps, two contacts and cancel. Native/180 use
960x266; 90/270 use266x960 with the80px two-row toolbar. Presented/input-ready
observations are1.152/1.278/2.004/1.943 seconds, not cold-start benchmarks.
Each direction passes local H264 and generated receive-only RTC H264/Opus plus
8 DataChannel echoes. Real MPP FD/library/decoder evidence and retained scanout
pixels agree; local frame reports reach600 and RTC reports240. This does not
certify H264 encoding, HEVC, camera, long-duration quality or GPU on Orange.

Both measured MiniApp processes/births and kernel boots/taint are unchanged.
No modules were loaded/unloaded; the known-unsafe KO was not attempted.
Both test installations, owned browser processes and ADB forwards are absent
after cleanup; Y07's stock GPU is suspended. WPE8449/data remain untouched.

## Startup Guard

`browserPlayer.getSystemDisplayConfig()` additionally reports
`displayPowerKnown` and `displayPower`. The native reader accepts only one
backlight class entry, a bounded readable `bl_power`, and exact `0` or `4`
with whitespace. Missing, malformed, ambiguous and failed reads are unknown;
brightness, device-name guesses and sysfs writes are not used.

Before preparing or spawning a new Chromium session, `BrowserLifecycle` defers
only a known power-off result. It retries after one second or normal `onShow`;
the presentation timeout has not begun. The retry belongs to the startup
generation: hide, stop, destruction and stale/reentrant native results cannot
launch a later browser. Unknown/older API results preserve existing behavior.
WPE and already-running Chromium lifecycle handling remain unchanged.

## Diagnostic And Tests

`tools/diagnostics/evdev_wake_key.c` remains wake-only by default. Explicit
`--sleep` additionally permits a short transition after verifying a character
input device named `rk805 pwrkey`, KEY_POWER support, no held key and readable
0/4 power. Down/up is paired even on a short write; no input grab, settings,
backlight write, long press or module operation occurs.

`miniapp_rotation_trial.py --display-power-actions --display-off-start`
requires the isolated measured Y07 GPU fixture. The helper restores wake in
failure cleanup. Page sampling does not draw or read pixels. Stopped processes
and changed sessions are explicit outcomes, never fabricated zero-frame deltas.

`npm test` includes actual lifecycle timer/generation cases, the native power
reader under ASan/UBSan, key-transition fault cases, bounded WebGL-fixture tests
and diagnostic recovery/guard tests. Host mocked WebGL is not device evidence.
The host requires GCC's non-PIE sanitizer runtime; Clang sanitizer libraries are
not installed. Failed manual PIE/runtime attempts are not counted as passes.

## Remaining Limits

No long-duration power/thermal measurement, physical scanout continuity or
screen-off capture policy is promoted. Orange GPU/KO compatibility, public
sandbox prerequisites, natural Y07 IME range/composition metadata, heavy-page
pacing and the intermittent RTC encoder rate rejection remain independent
open items. Preserve WPE8449 and user Profiles/Cookies; no paid cloud game or
Douyin is needed for these cases.
