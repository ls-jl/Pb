# Stock GPU Resume And Home Lifecycle

## Typed Input And Release Follow-Up, 2026-10-28

The early-wake investigation now has a test-tool cause and a passing bounded
Y02 browser case. The browser, AMR, native supervisor, Mali and modules retain
the exact bytes below. No kernel power/DRM setting is changed.

Evidence is under `/srv/wpe-build/research/mali-g17/`:

| Case | Result and scope |
| --- | --- |
| `native-stock-y02-passive-power-20261028-a` | GPU browser without any corner/pair injection stays off until the explicit wake; natural onShow, actual Mali/WebGL/scoped maps and pixels pass; restored. Not touch acceptance. |
| `native-stock-y02-typed-power-20261028-a` | Unfixed injector reproduces early wake. The only extra touch record is `EV_ABS(3)/ABS_MT_TOUCH_MAJOR(48)`, not a new contact or key. Failed and restored. |
| `native-stock-y02-fixed-release-power-20261028-a` | Corrected injector, normal corner/pair input and one screen-off/wake pass. Typed touch records are zero in the18s observation window; only the two intended power press/release pairs occur. Actual GPU/input/pixels and owned return pass; restored. |
| `native-stock-y02-fixed-release-power3-20261028-a` | Three consecutive normal-input screen-off/natural-onShow wake cycles, four distinct GPU sessions; all three typed windows clear and all owned resources returned. Completed and restored. |

Receipt SHA256 values, in table order:

- `597d60ae80d3253f5932a3eba7839d6db22965dd95811c0e94256d7f84e45ec9`
- `06b05a8ddbe18e7ca1757ebb146df3bfb684c88efcb532a1c58b22b1bfe7290a`
- `030a990addb2a269e39fecf9ab4701fd18250d93708328eb395944bde7818ffa`
- `2377277f6d948c5434fdbe96f584d3b5a9f985b253736335e5cba9a8116f9bc5`

`evdev_touch_injector.c` sets contact size20 on DOWN but previously omitted its
reset on UP. The actual-function ASan/UBSan regression fails before the fix
with size20 remaining. UP now restores size0 before tracking/key release and
attempts all remaining release writes even if one fails. Tap/pair and failed
size-write cleanup tests pass afterward. This is a diagnostic correction, not
a GPU-driver power fix. The supplied non-Android tree does not contain this
exact Sitronix driver, so its firmware suspend implementation is not claimed
audited. The A/B observations support the injection-residue cause; no human
input is inferred from the extra event.

The read-only activity observer now publishes version2 typed bounded counters:
key release/press/repeat and ABS type/code; coordinate, pressure and tracking-ID
values remain redacted. Missing/overflowed/inconsistent counters invalidate the
observation. Both power presses and releases must exactly match intended keys.
A passive control is explicitly separate and cannot count as normal touch
acceptance. The normal trial still verifies real trusted taps/two contacts.

The single-cycle release observation is2.211s. Its post-wake ready observation
starts after waiting for the18s counter deadline:0.405s is **not** a startup-time
benchmark. This exercises module unload/rebind across framework display
visibility, not system suspend while Mali remains bound, fault recovery,
endurance, all media/input or public-release acceptance. Earlier failed receipts
remain failed. The three-cycle follow-up observes release in2.190/2.154/2.182s;
each cycle has three off-screen samples with no owned processes/modules and
unchanged platform/DT/shared-rail state. Each wake verifies fresh native owner
identity, actual advancing Mali WebGL, scoped maps, retained pixels and real
trusted taps/two contacts. Each typed window counts only the intended two power
presses and two releases; touch meaningful counts are zero in all three windows.
No new recognized kernel faults occur, Y02 MiniApp218/boot and taint4096 remain
unchanged, and the test app/fixture/forward/owned modules are removed. Y07's
stock driver and occupied app/data are untouched; Orange remains offline.

The independent read-only final device/source/binary audit is
`/srv/wpe-build/chromium-pen/logs/typed-input-release-device-audit-20261028.json`,
SHA256 `e5c02af2a57cf866571bd35faef87397c7188338d545ab736dea36e806928479`.
It binds the old/new injector binaries and current test sources to all four
receipts. Y02 has no owned native process, candidate module, Mali node, test
app or forward. Y07 retains MiniApp273, taint0 and its original node/occupied
app, with GPU runtime status `suspended`. The Y02 backlight path does not exist
on Y07; that read error is retained, not a claim of Y07 display validation.
Orange is offline. Browser/driver/runtime/media binaries and the AMR are not
rebuilt for this diagnostic-only batch; the modified diagnostic helpers are
cross-compiled and transported separately.

Final `npm test` exits0 with `check_repo: all checks passed`; log
`typed-input-release-fixed-npm-20261028.log` under
`/srv/wpe-build/chromium-pen/logs/`. It executes the real helper/IO-boundary
ASan/UBSan regressions, typed observer validation and passive-scope tests.
Three pre-existing source-companion tests require an explicit external bundle
and remain skipped; this is not matching-source/public-delivery acceptance.
`npm run check` exits0 with the existing cnpm advisory; its log is
`typed-input-release-fixed-check-20261028.log`. The unchanged runtime passes
read-only manifest/ELF/ABI/static-dependency/one-engine checks in
`typed-input-release-fixed-runtime-20261028.log`. No whole-engine/kernel sanitizer
or sustained performance acceptance is inferred.

## Earlier Resume And Home Batch

2026-10-28. This batch fixes an actual Frame resume/owned-teardown race and adds
bounded real-device lifecycle tests. Y02 passes ten normal Home/restart cycles
and a fresh four-direction GPU regression. **Controlled display sleep/wake does
not pass:** an early wake/new session and one additional input record remain
unresolved. Do not equate these results with bound-driver system suspend,
fault recovery, endurance, full media adaptation or public-release acceptance.

## Production Fix

The first physical Y02 case reaches normal host-stop143 and returns all three
modules, but an early `onShow` arrives while the old supervisor is stopping.
`BrowserLifecycle.start()` throws `浏览器仍在停止，请稍后重试`, calls `leaveFrame`
and navigates to index. The actual production-controller test reproduces that
unexpected leave before the fix.

- A current `stopping` session now defers startup by250ms; it does not navigate,
  spawn over the owner, signal it or claim cleanup completion. No arbitrary
  teardown timeout is introduced.
- Known display-off state is checked before attaching to an existing session.
  Off-screen startup uses the existing1000ms defer policy. Waiting does not
  spend the first-presentation deadline.
- Retry callbacks belong to the startup generation. Hide, stop, destruction and
  leave clear both timers. Reentrant native getters/errors cannot arm a stale
  timer or navigate a new session. Native supervisor/worker release rules remain
  unchanged; this is not a way around pending module operations.
- Normal WPE behavior is retained. The new stop/display deferrals are Chromium
  only; general preflight generation checks also protect the legacy path.

The fix is independently useful for legitimate rapid wake/reentry. It **does
not solve or explain** the remaining early physical wake: the updated package
still reproduces that condition, now without the erroneous stopping-state leave.

## Artifact Identity

MiniApp:
`/srv/wpe-build/chromium-pen/packages/miniapp-sxlo5vvg/8001779591038450.1_0_0.amr`.
SHA256 `b23b1ef8a7b4917464abc6e017a917d224ae47c4d4727e5b88dc4d46213f4dc5`.
The package source receipt binds `src/utils/browser-lifecycle.js` SHA256
`3d31abdd86ba4b47357677459e3bb5ac3aa0cab10710f5c763c328cdbd3744ef`.

Runtime remains
`/srv/wpe-build/chromium-pen/runtimes/pen-m150-e6fc82ad5800-a74ab166226c84ed`.
Packaged runtime manifest SHA256 is
`0bd87e44d6f3a439e9d775bde2242e94d8e5d28cdc1c51e47ef1032247d26b2a`.
Chromium, Weston/platform, supervisor, worker, Mali and KO bytes are unchanged
from the [native ownership integration](CHROMIUM_NATIVE_GPU_SUPERVISOR_STATUS.md).
There is no new engine/kernel build, rendering-policy change or WPE install.
The595,340,756 bytes of expanded package duplicates are verified against the
sealed AMR before pruning; the AMR/source receipts are retained.

## Successful Y02 Cases

Evidence directories are under `/srv/wpe-build/research/mali-g17/`.

| Evidence | Exact scope |
| --- | --- |
| `native-stock-y02-home10-20261028-a` | Ten explicit launcher/Home restarts, eleven distinct native sessions including the initial/final instance; GPU, storage barrier, owned release and no launcher autostart required each time. |
| `native-stock-y02-resume-rotation-20261028-a` | New frontend's native/90/180/270 GPU output, aspect ratio, trusted corner taps, two contacts, rotation72 and final owned cleanup. |

Home receipt SHA256:
`68b4c36a12b2e40ceac289d3303a76218e3dfd17aa7be402226f93c8bb8fa39f`.
All ten measured transitions have orderly native storage callbacks and host-stop
receipts, complete owner journals and matching release ACKs before the next
explicit start. The final instance is also released in cleanup. Observed release
times are1.474-1.537s; next presented/input-ready observations are1.907-2.208s.
These are diagnostic/warm observations, not controlled startup benchmarks.

Rotation receipt SHA256:
`f3d197e44389a53ac643f6c0f270375313b529d2e74feb65601c0ad3c7a5bee6`.
Observed readiness is2.650/2.770/3.286/2.738s. All cases require actual advancing
Mali WebGL and scoped maps, retained DRM marker/circle pixels and real input,
not merely the string `gpu`. The worker itself stays neutral.

Both receipts report restored resources, unchanged boot/MiniApp218, no new
recognized kernel faults, and returned module/node/platform/DT/rail state.
The Y02 platform inode stays4743, override `(null)`, shared-rail consumer count4
and taint4096. MiniApp before/after ten-cycle observations are FD76/76,
threads47/47, Swap24432/24432KiB; RSS302044 to302792KiB. These endpoints do not
prove zero allocation growth or peak-memory behavior, but show no accumulated
FD/thread count in this case. Owned processes, modules, test app and forwards
are removed after testing; WPE user data is not imported or changed.

## Failed Sleep Cases And Controls

Preserve all failed cases, not just the successful Home subset:

- `native-stock-y02-lifecycle-20261028-a`: old frontend returns a complete owner
  release, then reports the stopping-state leave described above. Display is
  already0 before the diagnostic's intended wake. Cleanup is restored.
- `native-stock-y02-lifecycle-20261028-b`: fixed frontend no longer leaves on
  `stopping`; a new browser is already active during the expected off window.
  The first diagnostic incorrectly waits on global browser PIDs and describes
  this as an unreleased old owner. Its receipt is retained as a failed case,
  not driver-hang evidence. Cleanup is restored.
- `native-stock-y02-lifecycle-20261028-c`: corrected diagnostic records the new
  session immediately instead of blaming the old owner. An18s read-only evdev
  window sees exactly one injected power-key press, zero new tracking IDs and
  one additional meaningful touchscreen record (`records=2,meaningful=1,
  contacts=0,keys=0,dropped=0`). Additional-input clearance is false; sleep is
  not accepted. Cleanup is restored. Receipt SHA256:
  `e1ad1a6765dd7c66e8f1cbc56d9c8f109b1a28664822a1a28290ec47cc5b3a9f`.

The existing counter merges EV_KEY and EV_ABS into `meaningful`; it does not
record type/code/value. That lone record might be a key release or absolute-axis
event. An earlier conversational description as specifically ABS was too strong.
It is neither proof of human contact nor proof that the GPU causes wake.

Two no-browser controls use the same finite key tool and read-only activity
counter. `y02-idle-power-control-20261028-a` observes the system Home;
`y02-index-power-control-20261028-a` plus its `index-context.json` observes the
same new package's pure index page. Each remains at bl_power4 for twenty samples
over about5.7s, until the explicit paired wake. Each records only the two injected
power presses and zero touchscreen records. MiniApp, boot, module state and
awake state are restored; the control test app is removed. The local finite
actor is `/srv/wpe-build/research/mali-g17/power-control-actor-20261028.py`;
its source/tool hashes and actual compiler commands are bound in the receipts.
No sysfs setting, global input grab, kernel, boot or persistent DT is changed.

## Tests And Next Work

The actual JS controller runs with timer/native IO boundaries replaced, not a
parallel lifecycle model. It covers stop-in-progress deferral, off-screen old
sessions, reentrant stop/errors, wake, cancellation and stale callbacks. The
negative record is `native-stock-resume-lifecycle-negative-20261028.log` under
`/srv/wpe-build/chromium-pen/logs/`.

Python tests execute the actual diagnostic/context code, including old/new
session distinction, unknown owner, lost key reply, restoration, orderly exit,
wrong source, dropped input, extra input and fresh per-cycle namespaces. Native
evdev accounting/read tests run the existing production diagnostic under
ASan/UBSan. Counts contain no keyboard text or touch coordinates.

`npm test` on final sources exits0 (`native-stock-resume-npm-20261028-b.log`);
`npm run check` exits0 with its existing cnpm advisory. The current AMR passes
source/runtime hashes, AArch64 ABI, dependency and one-engine packaging checks.

Next, classify the extra input by type/code and compare a passive browser run
with no pre-sleep tap/pair injection before modifying DRM or driver power code.
Then distinguish input shutdown, late presentation/disable and firmware wake
behavior. Do not force screen-off, disable system touch wake, pause MiniApp,
discard the failed cases or claim driver system suspend has passed. Orange is
still offline; Y07's occupied8450 app/data and stock Mali remain untouched.
GPU fatal recovery, actual bound-driver suspend/endurance, media/input matrix
and complete source/license/security/public-delivery gates remain open.
