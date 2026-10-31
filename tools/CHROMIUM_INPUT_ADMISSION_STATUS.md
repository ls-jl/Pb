# Chromium Input Admission And Native Launcher

## Scope

This batch preserves the cooperative output, 50ms clear-visibility gate and
existing keyboard backends. It does not replace WPE or accept the full migration.
Pen Browser starts through JSAPI `posix_spawn`, `browser-spawn` and the native
`browser-supervisor`. It does not execute `run.sh`. GPU setup remains a separate
shell helper; it does not own browser startup/restart policy.

## Fix And Regressions

- During the clear-visibility confirmation window, normalized touch events now
  enter a bounded 512-event admission queue instead of being silently discarded.
- Admission replays relative event timing after permission is confirmed. A lost
  permission, uncertain visibility or overflow cancels queued events and contacts.
- Visibility loss also cancels a gesture waiting in its quiet period after all
  physical fingers have lifted.
- Idle visibility polling slows to 250ms only when there are no contacts,
  queued events or gesture deadlines. Every new evdev packet still checks actual
  visibility; pending confirmation re-arms the 50ms timer. CPU savings are not
  measured or accepted yet.
- Assembly no longer copies diagnostic shell launchers into Pen Browser staging.
  Verification requires native supervisor/spawn ELFs and rejects `run.sh`, old
  shell lifecycle helpers or diagnostic launcher metadata, with no fallback.

## Evidence: First ARM64 SKU, 2026-10-15

Private receipt directory:
`/srv/wpe-build/chromium-pen/logs/native-admission-20261015-a`.

Runtime: `pen-m150-dc7ad1ba43f2-5287ec87`.
AMR SHA256: `eb3317143e3048281851a9817f14bccde8f22475171f8a598f5a5b9288f45ee7`.

- `npm test`, real admission/seat ASan/UBSan fixtures and native supervisor tests
  passed. Runtime launcher rejection tests passed against the delivered ELFs.
- The isolated appId 8001779591038450 passed three immediate gate-open taps,
  scrolling, two-contact delivery, covered control-center input suppression,
  recovery, triple-pair toolbar toggles, quiet-period interruption and fullscreen.
- The real Appearance immersive-gesture setting disabled/re-enabled recognition.
- Global keyboard confirmation wrote `q` through the native focused input path.
- Two sessions executed the packaged `browser-supervisor` ELF; UI-ready times
  were 0.881/0.916s and Home cleanup was 0.547/0.541s.
- MiniApp PID 1829/birth 1331 remained running and unpaused. Test processes,
  owned modules and forwarding were absent afterward; kernel taint remained 0.

This verifies CPU/native geometry on the first SKU only. It does not attribute
all earlier intermittent missing touches to admission, prove idle overhead
improvement, accept leading-edge control-center arbitration, or validate GPU,
portrait/other rotations, a second SKU, textarea IME or the full browser feature
matrix. Those remain separate gates.
