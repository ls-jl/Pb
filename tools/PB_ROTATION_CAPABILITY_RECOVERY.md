# Rotation Capability And Rollback Recovery

## Scope

2026-12-08, dev, application 1.1.4 and appId unchanged. Implementation revisions:
`9070068` (sensor/rollback), `32590fb` (bounded stage evidence), `2c4785f`
(CPU repaint ordering). This batch changes sensor admission and rotation
recovery/presentation ordering, not GPU selection, Smart0 ownership, panel mode,
touch calibration or firmware files.
Ordinary Y02 and Y07 remain excluded from device operations at the user's request;
both are being used for separate Android experiments. This batch operates only
on CHERRY.

## Confirmed Defects

### An Unavailable Sensor Could Look Enabled

CHERRY has no `/sys/kernel/gsensor/axis_data`. The reference package nevertheless
published `automatic=1, sensor=unavailable` and enabled the settings toggle. The
old UI only checked whether the orientation IPC existed, not sensor capability.

The platform now makes one foreground, bounded capability check even when a
saved direction lock is active. A real valid sample establishes availability;
the probe ends after that sample when no auto/calibration/web lease needs it.
No sample within two seconds, helper/control/read errors, busy sampling or a
missing interface leave automatic rotation off. Failed sampling does not start
a periodic retry loop. Returning to the foreground permits another capability
check but does not silently restore an automatic preference disabled on failure.

Settings, page tools, the browser request client and platform controller all
use the same capability rule. An unavailable/checking sensor cannot enable auto
rotation or calibration. Manual direction selection remains independent.
Sensor thresholds, mapping, Camera-compatible ownership and reporting-state
restoration are unchanged. No model whitelist was introduced.

### A Delayed Rollback Ack Could Permanently Block Recovery

The old transaction checked the rollback deadline before its acknowledgement
path. Once rollback itself exceeded two seconds, every later tick took the
timeout branch and could never apply a valid restoration reply. A transaction
that had already changed output geometry could remain stuck instead of restoring
the committed direction.

The original two-second deadline still rejects a new orientation. Its separately
numbered rollback can now consume a late, current-session/current-generation
acknowledgement and restore only the previously committed geometry. Old target
epochs remain invalid. There is no periodic resubmission, forced GPU finish,
new mode-setting or early buffer release.

### CPU Animation Damage Was Cleared By Core

The first sensor/rollback candidate passed 17 real GPU settings-button rotations,
but the explicit CPU path reproduced a portrait-to-landscape timeout on CHERRY.
The failed transaction returned to the previous portrait geometry; another
landscape request timed out too. This is a separate defect from sensor admission.

For a native blocking CPU commit, `complete_present()` ran inside Weston's
backend repaint callback and immediately advanced the rotation animation. That
called `weston_output_damage()` for the next animation frame, but pinned Weston
clears `repaint_needed` after the backend callback returns. A static settings
document could stop producing frames mid-animation and reach the deadline.
GPU fence completion happens outside that callback and did not share this loss.

Native CPU rotation notification now runs from the existing finish event, after
core's post-repaint boundary. The next-frame damage survives. Physical commit,
buffer ownership and invalid-frame rejection remain unchanged; GPU and parent
completion keep their existing asynchronous notification and do not double-notify.
The production callback regression reproduces the old order as an assertion
failure and passes the repaired order under ASan/UBSan.

Rotation timeouts and changed surface commits also emit bounded numeric records
through the existing sanitized log producer. Stage 40 records readiness/ownership
flags and animation time (`presented` in this stage is the prepared-frame flag,
not independent physical-presentation proof); stage 41 packs width/height as
`(width << 16) | height`.
No client text, URL or pointer coordinates are recorded.

## Evidence And Limits

- A frozen reference-source control passed its existing transaction cases.
  Adding a delayed rollback acknowledgement to that same production
  implementation reproduced the deadlock as an assertion failure. The repaired
  production transaction passes that case under ASan/UBSan, together with stale
  epochs, in-flight ownership, sensor failure, locked-start probing and foreground
  recovery. The production native toggle handler is also executed in a test;
  Views and sensor/Wayland/KMS boundaries are explicitly mocked there.
- The reference package completed 12 real settings-button direction changes on
  CHERRY. DRM captures retained a 60x60 test square at 1:1 in every settled
  direction, so persistent distortion was not reproduced in those ordinary
  reference windows. This is not evidence that every reported failure had the
  same cause as the confirmed rollback defect.
- The repaired ARM64 engine, platform and native bridge compile. Firmware ABI,
  dependency, license, patch/overlay and content-bound package gates are retained.
  Device verification uses a private diagnostic package and isolated test data;
  it does not replace physical gravity-sensor acceptance on a sensor-equipped pen.

An additional native delayed-ack injection was not executed: its test-only resume
guard could not be started reliably, before any SIGSTOP was sent. Those attempts
are retained as invalid auxiliary tests, not passes. The source-bound delayed-ack
regression above remains the accepted evidence for that edge case.

## Final CHERRY Results

The final `2c4785f` package passed the following native-device checks:

| Check | Result |
| --- | --- |
| Missing sensor | Auto toggle off/disabled, disabled tap ignored, stale native enable rejected |
| Explicit CPU, real settings tiles | 17 successful changes: three four-direction cycles and additional same-size/180-degree transitions |
| GPU, real settings tiles | Four successful direction changes with actual GPU ownership/mappings |
| Local keyboard open | Two changes, same document, focused field, text and selection retained |
| Real webpage fullscreen | Four changes, fullscreen retained, viewport dimensions and square aspect correct |
| Settled rendering | 60x60 square remained 1:1 in all checked directions |
| Backend restoration | Explicit CPU followed by successful GPU restart in the disposable test Profile |
| Exit/install | New ordinary package installed, normal Profile/Cookie/site-data hashes unchanged |
| Cleanup | Host/boot unchanged, no new kernel issues or retained owned modules; tools, forwards and owned processes removed |

The CPU test is the important before/after comparison: the earlier candidate
failed on its second CPU direction change; the final one completed all 17.
The tests use the same local static fixture and native input, not a webpage
content modification or a model-specific fallback. They are not a claim of
physical optical capture throughout every animation frame or real automatic
gravity rotation on CHERRY, which has no sensor interface.

Source-bound ASan/UBSan checks passed for the orientation transaction, native
toggle, shell lifecycle and production display callbacks. Both the old late-ack
deadlock and the old blocking-CPU callback order have explicit negative controls.
The final ordinary AMR passed source binding, AArch64, firmware glibc 2.29 provider
closure, dependencies and licensing checks. No release-wide suite was run.

Ordinary test AMR (138,823,266 bytes):

```text
/srv/Pb-build/Pb/builds/rotation-repair-20261208/packages-r3/normal/8001237796221269.1_1_4.amr
SHA256 33ad6e20be39f69755495f76c556b3460c8ce1eccebd6afee2e0a1a9ffec4d95
```

Private build and evidence roots:

```text
/srv/Pb-build/Pb/builds/rotation-repair-20261208/
/srv/Pb-build/Pb/acceptance/rotation-repair-20261208/
```

The ordinary test AMR has no diagnostic port or timed exit, and is built without
log-upload credentials for local validation. No version bump, main merge, push,
release or OTA publication is part of this batch.
