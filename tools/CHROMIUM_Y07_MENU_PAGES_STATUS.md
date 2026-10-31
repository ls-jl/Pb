# Y07 Renderer-Aware Menu Pages, 2026-10-17

## Evidence And Scope

`CHROMIUM_Y07_MENU_TRACE_STATUS.md` records ca254's real native timing: Mali
portrait tails are mainly before the next Weston repaint/root-sized client
buffer, not 100ms renderer calls. The old menu also moves seven item bounds and
invalidates its full raster on each update. Cached native pages are a controlled
hypothesis, not a claim that the GPU driver or every stall is diagnosed.

The source remains solely `chromium/embedder/pen_window_menus.cc`. Two page Views
share one layout/paging model. GPU moves cached page layers by integer transform
and repaints the indicator only when its selected page changes. Software moves
ordinary page bounds and keeps conservative repaint. Selection comes from the
actual `gpu_compositing` feature status, not the user's GPU preference, model
string or a runtime switch to CPU. Diagnostic construction logs distinguish
`layer-pages` / `raster-bounds`. All geometry, thresholds and 120ms snaps remain.

## Retained Failed Experiment

Unconditional layer engine `35da9c2983a0411507f0441f6406a94af58e67c44c4d650ccd291a2868e49b1b`
passes Mali's new untraced comparison: portrait 20.16 to 22.49fps, P95 101.40 to
67.51ms; landscape 21.27 to 22.81fps. Sampled interburst PSS+SwapPss does not grow.
But CPU portrait falls 23.23 to 17.98fps, and landscape 19.84 to 18.30fps.
This variant is **not accepted**. Do not hide the CPU failure behind GPU results.
Both comparisons and raw `y07-{cpu,gpu}-menu-pages-{control,candidate}-20261017-a`
receipts remain in `/srv/wpe-build/chromium-pen/logs`.

Its Mali UI trial `y07-gpu-menu-pages-ui-20261017-a` passes portrait native UI,
four-direction geometry/touch/restart and actual short-swipe snap interruption
in all four modes. That receipt stays tied to the 35da engine, not its successor.
Long performance strokes alone do not prove partial-snap interruption; the
current UI actor now adds the original three 60ms reverse pairs and requires a
nonzero >=8px interruption, stable model and stopped pixels/no webpage input.

## Current Renderer-Aware Candidate

Unstripped engine:
`9996b05a161cd693f3f9b41d50336834f0f258d4f12326991c7fef89e7dda0d1`.
CPU runtime `pen-cpu-m150-9996b05a161c-df071ac1`;
GPU runtime `pen-m150-9996b05a161c-b72a3bdd`.
CPU AMR `miniapp-51gnq3x1` SHA256:
`415c51ba7e8abe3859c7e3670c921e09dfb44a28bf87b593245f50d5f93ab645`.
GPU AMR `miniapp-i0krjcqr` SHA256:
`0083024f57da5b9c7b2e5369fc00c80f1e125139a78d908d4c376bc89f418fa5`.
Both are isolated 8450 AMRs under the private package root. The session-host
JSAPI, platform, media/driver and memory policy
are unchanged; runtime/source replay, dependency, ABI and closure checks pass.

The only initial compilation failure was `auto*` deduction from `raw_ptr`, fixed
before device deployment. `y07-menu-pages-compile-failed-20261017.log` retains it.
Assembly lock refusal is also retained; no parallel Ninja/assembly is restarted
while it owns the output.

## Frozen Measurement Driver

Adding short-swipe UI coverage must not silently change the ongoing performance
cohort. The immutable Git snapshot at
`/srv/wpe-build/chromium-pen/diagnostics/menu-benchmark-cf5f69b` is extracted from
commit `cf5f69b`, made read-only and checked file-for-file against **both original
control receipts' actual probe hashes**. Archive SHA256:
`3e2c5de64b4299640ab43cdeb43327d67b12df8bde59a731a10eee7a1c1bd837`.
`menu-benchmark-snapshot-20261017.json` records the checks. Original reports and
fingerprints are not edited. This is a frozen input artifact, not another
editable source mirror. Run its actor with `PYTHONDONTWRITEBYTECODE=1`; fixture
inputs remain the same current local files. Use the live repository actor for
the expanded UI suite. Verify helper binary hashes as well as source hashes.

`compare_menu_performance.py --source-change menu-pages` accepts only a change
to `pen_window_menus.cc`; default panel-layer comparisons still allow only
`pen_window.cc`. All other frontend, source, SDK, policy and library equality,
three rounds, 5% limits, 20fps floor and rejection of traced samples remain.
No arbitrary source-exclusion option is added. Controls that miss an absolute
floor themselves are retained, not rerun until they pass.

## Renderer-Aware Untraced Results

Both strict same-path comparisons pass, recomputed from all three prescribed
warm rounds using the immutable driver and original controls. The expanded live
UI actor is not used to silently relabel these inputs.

| Path/Layout | Control FPS | Candidate FPS | Control/Candidate P95 |
| --- | ---: | ---: | --- |
| CPU portrait | 23.23 | 23.10 | 67.54/67.53ms |
| CPU landscape | 19.84 | 20.48 | 84.31/67.56ms |
| Mali portrait | 20.16 | 21.25 | 101.40/67.61ms |
| Mali landscape | 21.27 | 22.94 | 67.61/67.52ms |

CPU FPS changes -0.57%/+3.19%, and interburst median PSS+SwapPss +0.03%/+0.07%.
Mali FPS improves 5.40%/7.86%, medians -0.93%/-0.64%; sampled maxima also do not
grow. Each path passes the 5% limits and candidate 20fps floor. The control's
19.84fps case remains visible. These are warm native-menu observations, not
heavy-page/game, cold-start or physical scanout/input-to-photon acceptance.
The fixed order is not a fully interleaved thermal-controlled study.

Raw candidate directories are `y07-{cpu,gpu}-menu-hybrid-candidate-20261017-a`;
comparisons `y07-{cpu,gpu}-menu-hybrid-comparison-20261017-a.json`. Helper
executables, not just source files, match the controls byte-for-byte:
touch injector `9bdbc3d8035597a98d104f0ab0d2ec6d3dd439faf09bddb24d6827fd40b2a695`,
SQLite setup `f6bc8918a4b40cfa32e10c2eb3e9c8d8bb1be2b117e5cfe6266f26525d413c9b`.
Live native-phase reads confirm CPU `raster-bounds` and Mali `layer-pages`.
End-of-run `chromium.log` is recreated during rotation, so an empty final grep
is not proof no path was selected; do not invent four-direction log coverage.

Both `y07-{cpu,gpu}-menu-hybrid-ui-20261017-a` receipts independently pass the
expanded live UI suite. They exercise eight tabs and ninth rejection, selection/
closure, menu replacement, consumed outside dismissal, readonly library/Profile/
privacy/settings, destructive cancel, dark/light and Chinese/English menus with
persisted settings and navigator.language. Full UI actions remain portrait-only;
all four directions separately verify raster geometry, trusted touch, scoped
Mali/WebGL where enabled, menu-driven 72 restart and real rapid reversals.

Each path delivers six native short-drag beginnings in every direction and
actually interrupts a snap at >=8px nonzero offset. Models match visible
positions, stopped menu pixel error is zero in all eight path/direction cases,
and no menu input reaches the webpage. All 28 internal-page seam checks pass.
Corner comparisons against ca254 are within RGB 1 on CPU and 0 on Mali.
`y07-menu-hybrid-ui-summary-20261017.json` records these independent checks.
The earlier all-layer CPU failure is not erased by these passes.

The bounded extra log observer catches only rotate180/rotate270 on Mali and
retains `complete:false`; its recorded sessions match the actual UI receipt.
The CPU observation records one real UI session and also matches its receipt.
Those are limited branch observations, not fabricated four-direction log
coverage. Full functional/geometry evidence comes from the real actor above.

The final normal six-job/one-link build, fixed source/overlay/26-patch replay,
11023-target production dependency gate, ARM64 ABI/closure and all AMR hashes
pass. `y07-menu-trace-npm-20261017.log`, `y07-menu-pages-npm-20261017.log`,
`y07-menu-pages-final-npm-20261017.log` and `y07-menu-hybrid-npm-20261017.log`
pass, including native ASan/UBSan modules. `npm run check` exits zero with the
existing cnpm/Node warnings. This is not a fully sanitized Chromium build.

`y07-menu-hybrid-cleanup-20261017.json` confirms MiniApp 3037/birth 2040343 stays
alive, owned browser processes/plane 75/forwards/app 8450 are gone, the primary
568x1210 CRTC is unchanged, no browser-loaded modules remain, taint is zero and
the preexisting crash counter remains one. Framework-retained extension DSOs
are not claimed unloaded. WPE/user data is untouched. Archive-checking and
pruning only 16 new duplicate asset/library trees reclaims 2193866424 logical
bytes; `y07-menu-pages-stage-prune-20261017.json` keeps the hashes/allowlist.
All AMRs, canonical runtimes, raw results and the small frozen driver remain.

## Remaining Scope

- This closes only this same-device warm menu comparison and its expanded UI
  regression. Do not transfer the 35da or older media/IME receipts to 9996.
- P95 still approaches 68ms and this is not 60fps or physical input-to-photon
  acceptance. Heavy webpages/games, cold start, sustained resources, first-SKU
  current comparison and landscape full UI remain separate gates.
- Fresh exact-9996 CPU/Mali four-direction media regression is recorded separately
  in `CHROMIUM_Y07_MEDIA_STATUS.md`; it is not inferred from this menu test.
- IME range/composition, natural Y07 terminal, the earlier firmware Skia crash,
  dynamic volume and the full adaptation matrix remain open. No paid cloud
  game, Douyin, MiniApp pause, modeset or permanent WPE replacement is used.
