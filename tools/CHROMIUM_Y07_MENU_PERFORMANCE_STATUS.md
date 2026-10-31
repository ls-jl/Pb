# Y07 Native Menu Performance, 2026-10-17

## Measurement

`miniapp_rotation_trial.py --device-profile y07 --menu-performance-actions`
measures native overflow motion in native portrait and rotate90 landscape.
Each layout has three warm rounds of six physical forward/reverse pairs, with
32 steps and a requested 480ms per stroke. Actual device CLOCK_MONOTONIC windows
are saved; scheduling overhead is not silently replaced with nominal duration.
The immutable fixture is local and its WebGL animation is explicitly stopped.
Two idle KMS snapshots must agree before opening the menu.

The timed injector checks the existing readonly input gate/session before each
DOWN. ASan/UBSan tests verify revoked permission/session leaves no second DOWN
and never forces admission. The original untimed command/JSON stays compatible.
Native menu beginnings, model/visible positions, identical stopped images and
unchanged webpage events independently verify real menu input, not CDP scrolling.

KMS intervals are reconstructed on the device clock. Only completions during
DOWN-to-UP windows count; host /proc sampling, captures, idle and snap-tail frames
do not inflate active FPS. Per-stroke startup delay is diagnostic, not physical
input-to-photon latency. PSS+SwapPss samples occur between bursts: they are neither
the true gesture peak nor a complete kernel/driver allocation measurement.

`compare_menu_performance.py` verifies sealed AMR/engine hashes, equal frontend,
JSAPI, policy, toolchain, libraries and fixture/probe fingerprints. Only the
`pen_window.cc` source/engine change is allowed. It recomputes raw metrics and
keeps the 5% relative limits and 20fps menu floor; it does not reinterpret a
failure as acceptance. Other webpage/game/startup and input-to-photon gates are
unchanged.

## Reproduced Regression

CPU baseline engine `657bcadc5c12...` package `miniapp-0gq_fuhs` versus layered
engine `168adb2d0a2a...` package `miniapp-fxe16kmf`; both diagnostics have a 180s
per-session limit. Independent app 8450 is freshly owned, with Home and fixed
toolbar seeded only in its new DB; original WPE data is not imported or changed.

| Layout | Baseline FPS | Layered FPS | Baseline P95 | Layered P95 | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| Native 568x1210 | 23.86 | 18.95 | 67.55ms | 151.97ms | Failed |
| Rotate90 1210x568 | 20.24 | 18.32 | 67.64ms | 101.35ms | Failed |

Interburst median PSS+SwapPss changes from 213.13 to 219.14MiB (portrait) and
211.02 to 217.96MiB (landscape). Memory passes 5%, but FPS/P95 and the menu floor
fail. This is a correctness repair with an unacceptable measured CPU UI cost,
not proof the layer is free or the whole browser is stable.

Raw restored receipts:
`/srv/wpe-build/chromium-pen/logs/y07-cpu-menu-perf-{baseline,layer}-20261017-a/receipt.json`.
Comparison: `y07-cpu-menu-perf-comparison-20261017-a.json` in the same log root.
Both keep MiniApp 3037/birth 2040343 alive and remove their owned app/processes.
The Mali comparison is also failed overall: portrait FPS falls from 20.13 to
18.76 (6.80%); P95 remains about 135ms. Landscape changes from 21.73 to 20.78fps
(4.36%) and passes the relative gates, with P95 about 67.6ms. Both paths keep
interburst PSS+SwapPss within 5%. Raw GPU receipts use the equivalent
`y07-gpu-menu-perf-{baseline,layer}-20261017-a` names; comparison is
`y07-gpu-menu-perf-comparison-20261017-a.json`. They are restored, not discarded.

## Fast Rounded-Layer Candidate

Unstripped engine:
`ca254cf07da09f1f32583be87f135ada2fb9f97da9b06bdd3171952f8a3a3ec1`.
The one-property production experiment retains the layered ScrollView and masks,
but opts that layer into Chromium's existing fast rounded-corner mode. Upstream
`cc/trees/property_tree_builder.cc` otherwise creates a rounded-corner render
surface for a masked layer with multiple drawing descendants. The fast property
allows avoiding that surface; it does not guarantee that every nested mask can
be merged or that blending artifacts are impossible. Pixel/performance tests
must decide, not the property name.

Normal six-job/one-link build, source replay, production dependency, ARM64 ABI
and runtime/archive checks pass. Runtime names are
`pen-cpu-m150-ca254cf07da0-df071ac1` and `pen-m150-ca254cf07da0-b72a3bdd`.
CPU AMR `miniapp-a00g6dhp` SHA256:
`af0fb555e45c865d09237aab45d7b6bfff067c8b5dcbd37a645713b635cbb5ce`.
GPU AMR `miniapp-x5d4d5wq` SHA256:
`f9bb9bd10d548ecaff490ce480fef64acf22a3aebff1f706ac051190d4ee9069`.
Both reuse the unchanged session-host JSAPI and direct-MPP runtime configuration.
No engine/driver/media or memory-policy change is mixed in.

The first retained native CPU menu image differs from 168 only at y=1208,
x=194..562, by at most RGB 3. All four sampled 12px corner regions are within
3. This is limited evidence, not acceptance of every theme/internal page.
The bounded performance and UI follow-ups are complete. Do not erase the failed
runs above; the remaining Mali absolute pacing gate is still failed.

| Path/Layout | Baseline FPS | Fast FPS | Baseline/Fast P95 | Relative Gates | 20fps Floor |
| --- | ---: | ---: | --- | --- | --- |
| CPU portrait | 23.86 | 23.54 | 67.55/67.59ms | Pass | Pass |
| CPU landscape | 20.24 | 20.62 | 67.64/67.55ms | Pass | Pass |
| Mali portrait | 20.13 | 19.25 | 135.05/134.98ms | Pass | **Fail** |
| Mali landscape | 21.73 | 21.55 | 67.59/67.55ms | Pass | Pass |

CPU interburst median PSS+SwapPss grows 1.34%/1.51%, and sampled maxima grow
1.85%/1.45%. Mali medians change -0.14%/+0.29%, maxima +0.16%/+0.31%.
These are separate same-path comparisons, not CPU-versus-GPU memory savings.
Each uses all three predefined warm rounds. No failed round is dropped and no
threshold is relaxed. CPU order is baseline/layered/fast; Mali order is
layered/baseline/fast. They are not fully interleaved thermal-controlled trials.

`y07-{cpu,gpu}-menu-perf-fast-20261017-a/receipt.json` contains the raw windows,
KMS rings, physical gestures and process samples. The two strict comparisons are
`y07-{cpu,gpu}-menu-fast-comparison-20261017-a.json`. CPU passes overall; Mali
explicitly remains failed because portrait misses the absolute floor. Rounded
layer CPU overhead is repaired, not every GPU pacing/input issue.

Both full `y07-menu-perf-npm-20261017.log` and
`y07-fast-panel-npm-20261017.log` pass, including the real injector and native
ASan/UBSan suites; direct geometry/preflight checks include fifteen tests.
`npm run check` exits zero with the preexisting cnpm/Node warnings. The build
uses six jobs/one link and completes in 62.1s; this is not startup timing.
After checking every file against the retained, hashed AMRs, only the 24 newly
generated asset/library copies are pruned (3290799636 logical bytes).
`y07-menu-perf-stage-prune-20261017.json` retains the exact allowlist/hashes.
AMRs, package receipts, canonical runtimes, source, SDK and raw results remain.

Next performance work must correlate the remaining Mali portrait stalls with
actual native timing; do not shorten gesture isolation, lower the frame limit,
hide the result with CPU fallback or call a 19.25fps run accepted.

That subsequent native-timing and renderer-aware-menu batch is recorded in
`CHROMIUM_Y07_MENU_TRACE_STATUS.md` and `CHROMIUM_Y07_MENU_PAGES_STATUS.md`.
The 9996 candidate passes its separately frozen untraced CPU/Mali menu comparison
and real rapid-reversal/UI/pixel tests. This retains rather than rewrites the
failed 168/ca254 evidence above; general page/game and physical pacing remain
unaccepted. Its explicit `--source-change menu-pages` comparison permits only
`pen_window_menus.cc`, not arbitrary changes to the baseline/runtime policy.

## Correctness And Cleanup Follow-Up

`y07-cpu-fast-layer-ui-20261017-a` and
`y07-gpu-fast-layer-ui-20261017-a` pass using those same fast-candidate AMRs.
Both exercise native/reverse-portrait eight tabs, rejecting a ninth, first/
middle/last selection, active/inactive closure, menu replacement and consumed
outside dismissal; readonly library/Profile/privacy panels and destructive
cancel; dark/light, Chinese/English menus, navigator.language and persisted
settings. All four modes separately pass geometry, trusted physical corner and
multitouch replay, retained marker/circle raster and menu-driven 72 restart.
Mali modes additionally verify progressing WebGL and actual scoped mappings.
Full native UI is portrait-only; landscape is not relabeled as full UI coverage.

All 28 retained internal panel images have zero underlying marker pixels at the
header seam. Independent `corner-comparison.json` files compare each image's
four 12px corner regions with its 168 reference, after undoing output rotation.
Maximum RGB error is CPU 1 / Mali 0. These stopped-image checks do not prove
moving content never tears or imply all possible alpha scenes are accepted.

All six performance trials and both UI trials preserve MiniApp 3037/birth
2040343, report restored, remove owned app/processes and leave taint zero, with
no browser-loaded modules. Final inspection confirms plane 75 disabled (FB 0),
the unchanged 568x1210 MiniApp primary/CRTC and no ADB forwarding or browser
process. The old firmware crash counter remains one, not cleared or relabeled
fixed. Retained native extension mappings are not claimed unloaded.

## Limits

The existing 28 internal-page seam images still prove the 168 correctness fix;
they do not override this failed performance gate. Full current-engine media,
IME ranges/composition, system-volume dynamics, the prior MiniApp Skia fault,
second-SKU/first-SKU current comparisons and sustained game testing remain open.
No test uses Douyin, paid cloud-game time, MiniApp suspension or a DRM modeset.
