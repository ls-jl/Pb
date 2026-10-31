# Current Landscape Ordinary-Package Checks

## Device And Fixed Packages

2026-10-17, only `MEB0400008900794`, AArch64 landscape SKU, panel960x266,
framework/touch270, touch offset113,0 and configured `/dev/input/by-path/hyn_ts`.
DRM envelope remains480x960. Neither Y07 nor the connected ARMv7 receives an
installation or touch injection in this batch. WPE/user data remain untouched.

The existing ordinary packages contain engine9996 and JSAPIa0e, the same
combination as the current Y07 tests. They have no fixture URL, CDP listener,
browser capture endpoint or deadline, and do not import WPE data. No engine,
frontend, GPU driver or runtime file is modified or rebuilt.

- CPU `miniapp-4kq_9ckz`, AMR SHA256
  `458b82890a296656274902d9054a211d8ce7760df97698cc0057eb922cdf881d`.
- Mali `miniapp-ndk54bew`, AMR SHA256
  `11eabd424297b8d1679bfd3ce78744c5d1cfeef801fdab4b053eb4048b3a4152`.

## Collector Protection And Actual Actions

Commit `ba3bfbf` fixes the ordinary collector's missing primary-install-root
check and hardcoded Home ID. It refuses existing app/data or symlinks in both
installation roots, rejects ARMv7/other geometry before writes, and requires a
unique registered system Home. Receipts identify serial, hostname, screen,
touch device, source/helper hashes and host PID/birth/crash/taint observations.
Injected touches require no existing contacts and an explicit successful remote
status. Unit tests execute the actual preflight, including uncertain-install
cleanup; they do not install their synthetic archives.

Only fresh owned app8450 is seeded through the real BrowserStore helper with
an offline about:blank home. There is no web fixture server, CDP navigation or
test text written into a live editor. Physical clicks start the launcher, open
Tabs/overflow/Settings/Appearance and request the address keyboard. Round1
naturally confirms its unchanged address; after power exit and physical
launcher reentry, round2 naturally cancels it. Both require exact-request global
call acceptance, bridge/browser terminal agreement, restored input authority,
saved storage and user_shutdown/code74. Actual launcher glyph crops must return
to their pre-start label, not merely expose a visible button.

This first-SKU collector uses framework captures of static launcher UI; it is
strictly not used on Y07. These captures do not establish browser scanout,
physical tearing or input-to-photon latency.

## CPU Result

`meb-current-ordinary-cpu-20261017-a` passes both ordinary rounds without
reboot/reset between them. Actual renderer is cpu-off/disabled_software; the
GPU toggle is not mistaken for acceleration. Driver maps pass the CPU path.
The learned global backend survives ordinary page destruction and reentry.

Presented-start observations are1.469/1.165 seconds; power child-exit is
0.712/0.727 seconds. These are functional samples, not a matched performance
claim. Both natural global terminals return input authority, and both launcher
labels recover. MiniApp1804/birth1289, crash counter1 and taint0 stay unchanged.

Raw receipt SHA256:
`4010c66f7c2c639f07c75ef3767e2028377d9eaf0538f2148dac0161d60299a7`.

## Mali Attempt And Health-Check Correction

`meb-current-ordinary-gpu-20261017-a` remains **failed**, not reclassified.
The ordinary launcher starts a presented session in2.261 seconds. Before its
first menu action, the new strict health check rejects a taint change0->4096.
MiniApp PID/birth and crash counter do not change. No Mali ordinary menu or IME
acceptance follows from reaching that first frame.

The retained supervisor/kernel logs show browser-owned x7_gpu_dt_enable and
bifrost_kbase loading, successful Mali-G52 probing, then orderly owner cleanup.
4096 means out-of-tree module loading, not WARN; WARN is512. Taint remains after
unload. These meanings are defined in the
[Linux kernel taint documentation](https://docs.kernel.org/admin-guide/tainted-kernels.html).
The original collector guard was too strict for this permitted KO path.

The follow-up guard permits only that added bit, only for an explicit GPU
trial with both exact owned-load log records. Unknown values, clearing bits,
WARN/Oops and other additions still fail. It separately saves before/after
kernel logs and requires continuity of the last16 baseline lines; lost or
ambiguous continuity cannot prove clean operation. New WARN/BUG/Oops or regulator
underflow diagnostics prevent acceptance even when module taint is expected.
Focused tests cover these actual helpers and refusal paths.

**A separate unload diagnostic remains:**
`vdd_cpu_npu_gpu: Underflow of regulator enable count` appears during owned
module cleanup, before the helper's removed record. It is not explained away
by4096.
No retry or recovery reboot is used to hide it. The local Android13 SDK has a
g18p0 Rockchip reference with delayed power-off work, while the shipped KO
reports g17p0; that is not proof of the exact cause or a safe replacement.
Do not patch the unrelated SDK or substitute an ABI-unknown module. Next work
must inspect actual GPU idle/runtime-PM and owned unload ordering.

Failed receipt SHA256:
`50cf2f080236d42e8b67f78f1ca7c1d547261ecaa754b2ade29779e354f4c76f`.
Private dmesg-after SHA256:
`e8cef8a8b900df091dde7ba4ae79f3eec4020d039904b17357190117a3404f81`.
The later health-check changes are host-tested, not a passing hardware rerun.
Ten focused ordinary-controller tests and full `npm test` pass; final log is
`meb-ordinary-kernel-health-final-npm-20261017.log`, including native-module
ASan/UBSan and ABI/runtime/patch checks, not a full Chromium sanitizer build.
`npm run check` exits0 with the existing optional cnpm recommendation.

## Cleanup And Remaining Scope

Both owned installations/data directories, browser/compositor/supervisor,
transfer directories and loaded modules are gone. Plane75 is detached;
MiniApp remains sole DRM master, primary54 intact. CPU's original receipt says
restored; Mali's original receipt stays restored=false because taint changed.
Independent postchecks distinguish actual resource release from identical
kernel metadata. Taint4096 persists; it is not manually cleared or called0.

Normal confirm/cancel is not the known programmatic-Home/global-editor orphan
fix. The isolated public firmware close API still lacks a reliable dismissal
ACK. Character/Chinese input, selection/composition, wider settings/data,
rotation, current full performance and public security/license gates are not
accepted by these ordinary-launcher checks. The overall adaptation stays open.

## Request-Specific Terminal Evidence Correction

The collector no longer requires `page_hide` before allowing a physical
Confirm/Cancel action. Some global IMEs return a valid terminal without that
visibility callback. A single matching nonempty UUID proves only call
acceptance. Before the physical action the native request must still be open
and the input gate blocked; afterwards both MiniApp bridge and native browser
must report exactly one matching terminal. Only then is learned `global`
validated. Other request IDs, duplicate opens, wrong/duplicate terminals and
UUID-only evidence cannot pass. Actual `page_hide` observations remain explicit
booleans, not fabricated visibility claims. Host regression tests cover the
no-hide branch; this does not retrospectively pass the rejected Mali trial.

Each successful round saves its own Chromium, Weston and keyboard logs before
the next browser start. Pillow is checked before any device access. A first
attempt with system Python lacked Pillow and stops before browser startup;
receipt `meb-ordinary-terminal-evidence-cpu-20261017-a` retains that failure and
successful owned cleanup. Use the existing build venv, not a new system install:

```sh
/srv/wpe-build/chromium-build/venv/bin/python chromium/tests/ordinary_package_trial.py \
  --serial MEB0400008900794 \
  --archive /srv/wpe-build/chromium-pen/packages/miniapp-4kq_9ckz/8001779591038450.1_0_0.amr \
  --output /srv/wpe-build/chromium-pen/logs/NEW-UNUSED-TRIAL-NAME
```

`meb-ordinary-terminal-evidence-cpu-20261017-b` passes both ordinary CPU rounds,
without reboot/reset between them. First presentation is1.204/1.234 seconds;
power child exit is0.731/0.743 seconds. Natural unchanged-address Confirm and
Cancel both agree in the bridge/browser, restore input authority and restore
the launcher label. Both happen to report `page_hide` on this run, so the
terminal-without-hide path is host-tested, not claimed as exercised here.
MiniApp1831/birth1306, crash1 and taint0 remain unchanged; no Mali maps or owned
modules, test installation, browser processes or owned plane remain. Y07 and
ARMv7 receive no mutations. No new engine, runtime or JSAPI is built.

Receipt SHA256:
`3fe19deffb8f3eeaf377310120c0b39e9876fa18dc4f1bdf2482f44d3adfcfc9`.
The13 focused collector tests and full `npm test` pass, including the existing
native ASan/UBSan checks. This is functional evidence, not a CPU/GPU performance
comparison, text-editing/selection acceptance or resolution of the separate
GPU module power-lifecycle failure.

## Diagnostic CPU Four-Direction Menu Follow-Up

This follow-up is **not ordinary-package acceptance**. It reuses the existing
CPU-clean engine9996/JSAPIa0e diagnostic archive `miniapp-io2lvdos`, SHA256
`58d8ad8cb586228ba10827df23d251da1d1bbcebc70ae9cdfb3e0db72b75a9ce`.
It has configured touch, capture/CDP, auto keyboard, no WPE import and a600s
session deadline. No engine, frontend, runtime, driver or AMR is rebuilt.
Only `MEB0400008900794` receives an install/input; Y07 and ARMv7 stay untouched.
The current independent loopback server serves three allowlisted fixture files;
no Wi-Fi, live website, Douyin, paid game or dense benchmark is used.

The first run `meb-current-four-direction-ui-cpu-20261017-a` remains failed.
Its initial top two corner taps precede Weston's actual clear-scene admission;
the lower two follow it and reach the page. This is not evidence of bad touch
rotation: the ready file, input permission file and a qualifying page query
do not themselves prove the upper MiniApp plane has become transparent.
Native logs show that the browser correctly withholds input while covered.
The collector now also waits for the existing enabled/clear scene-gate receipt
before these UI actions, and checks current session, permission and no held
physical contacts before every injected Chrome action. It does not force a gate,
add a sleep to production, alter coordinates or weaken the ready contract.

Preflight now refuses the entire app/data path or symlink in **both** package
roots, before device writes. Real controller tests cover both occupied roots
and preserve the existing no-mutation assertions. The old subprocess test peer
is updated to model that earlier refusal; its initial failures are retained in
the host logs rather than treated as device regressions.

`meb-current-four-direction-ui-cpu-20261017-b` passes:

| Mode | Panel | Toolbar | Absolute Output | Functional Ready Observation |
| --- | --- | --- | --- | --- |
| native | 960x266 | 44px | 270 | 1.241s |
| rotate90 | 266x960 | 80px | 0 | 1.169s |
| rotate180 | 960x266 | 44px | 90 | 1.459s |
| rotate270 | 266x960 | 80px | 180 | 1.157s |

Both landscape layouts physically open History, Bookmarks, Profiles, Privacy,
Settings and Appearance; toggle dark/light; scroll the six-row Settings list
to its previously off-screen Language child; persist both locales and observe
the active webpage's matching navigator.language. Both portrait layouts also
exercise eight logical tabs/ninth rejection, first/middle/last selection,
active/inactive closure, menu replacement, consumed outside dismissal and
cancelled destructive privacy action. No successful text is injected by a peer.
All four directions retain trusted corner taps, failed-pair multitouch replay,
correct marker colors and circle spans differing by at most2 pixels.

Thirty actual internal-panel images have zero fixture-marker pixels across the
header seam. Four real partial-snap reversal cases preserve the3x2/2x3 menu
geometry, consume webpage input and return stopped pixels with zero difference.
This is not physical tearing, continuous-animation FPS or full settings/IME
acceptance. A separate complete portrait process-map sample has no Mali/private
video mappings; an earlier sample lands in a rotation gap and is rejected as
incomplete, not counted as passing or relabeled. No GPU module is loaded.

The passing receipt SHA256 is
`0e04aece1adbcba45400a90b6d9126ac26f4c780ea16d09c6ae50e9efaa4f413`;
failed-a is `834c20e916536423d88fb5a968c200a0411130cbdda9c9e65cf6a9c3b7b3dcc7`.
Receipts pin the actual collector/helpers, transport checks and served files.
All source hashes still match after the run. Final independent inspection finds
MiniApp1831/birth1306, crash1/taint0, primary54/CRTC68 preserved, plane75 detached,
no owned browser/modules/fixture/forward and no8450 path in either install root.
Y07 remains MiniApp3037/birth2040343, crash1/taint0. This batch does not assert
an uncaptured native orderly-exit receipt or new post-Home data durability.

Final full `npm test` passes, including existing native ASan/UBSan and the real
preflight peer. Log `landscape-menu-scene-gate-npm-20261017.log` SHA256:
`8eeec7201590a532d5b95093c4c30657c6ff5f30e2e040ba5b4c1e70dd792057`.
The32 geometry/preflight tests and two existing scene-gate helper tests pass;
`npm run check` returns0 with existing optional cnpm/Node warnings. This is not
a sanitized full Chromium build. WPE and user data remain unchanged; Mali PM,
native IME range/composition, broader performance and full adaptation stay open.
