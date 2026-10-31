# Y07 Portrait UI And Panel Layering, 2026-10-17

Latest follow-up: `9996b05a161c...` in
`CHROMIUM_Y07_MENU_PAGES_STATUS.md` preserves this seam repair, fixes the
renderer-specific menu cost and passes the expanded same-device UI suite,
including real partial-snap reversal in all four directions. Media/IME and
general performance remain separately versioned, not inherited by that result.
The original 168/ca254 history and failed gates below remain evidence.

## Reproduced Defect

The old `657bcadc5c12...` CPU trial `y07-cpu-portrait-ui-20261017-a` passes
functional menu checks but leaks webpage pixels along the internal panel's
header/body boundary. Offline inspection of fourteen saved internal-page images
reproduces that defect in every case. At panel y=112, one appearance image has
128 exact red/green webpage-marker pixels. This is not a blank-hole screenshot.

`y07-gpu-panel-seam-baseline-20261017-a` then fails the same new pixel assertion
on the real private Mali package. Its receipt remains failed/restored; it is
not counted as a successful UI run. Both tests leave MiniApp alive and remove
their owned browser/test installation.

## Fix And Oracle

`Window` previously layered the ScrollView viewport, but not its enclosing
background/border. The one-pixel border inset could therefore paint underneath
the embedded native WebView. The fix gives the existing ScrollView its own
nonopaque, rounded and bounds-clipped paint layer. It does not hide WebContents,
change geometry/hit regions, read web pixels back for UI, add a second CPU page
cache or alter the keyboard/media protocols.

`validate_panel_header_seam()` inspects the actual retained scanout at the three
rows around the 32px internal header boundary, transformed for the output angle.
It rejects underlying fixture marker colors and wrong framebuffer dimensions.
The unit tests exercise rejection in both SKU layouts and every angle; device
tests exercise the compiled Views implementation, not only that oracle.

At the correctness checkpoint its rendering/memory cost was not measured.
Do not call it zero-overhead or accept performance from UI clicks.

The subsequent matched native-menu measurement in
`CHROMIUM_Y07_MENU_PERFORMANCE_STATUS.md` now reproduces a CPU regression in
this 168 candidate. The seam fix passes correctness, not performance; retain
the failed receipts and keep any optimized layer as a separate candidate.

## Current Fast Rounded-Layer Follow-Up

The subsequent unstripped candidate is
`ca254cf07da09f1f32583be87f135ada2fb9f97da9b06bdd3171952f8a3a3ec1`.
It retains this seam fix and allows Chromium's existing fast rounded-corner
path instead of requiring another full-panel render surface. The same Y07
CPU/Mali native UI cases pass again, with 28 zero-marker seam images. Four-corner
comparisons against 168 differ by at most RGB 1 on CPU and 0 on Mali.
`CHROMIUM_Y07_MENU_PERFORMANCE_STATUS.md` binds its immutable AMRs, complete
evidence, resource cleanup and unchanged JSAPI to the comparison.

CPU's reproduced regression is repaired within the 5% limits: portrait 23.54fps,
landscape 20.62fps. Mali's relative limits pass but portrait remains 19.25fps,
below the absolute 20fps menu floor. Its P95 is still about 135ms. Do not call
Mali pacing or the full current performance matrix accepted. Media/IME receipts
for 657 below are not reassigned to ca254 by this UI change.

## Original Correctness Candidate

Unstripped engine SHA256:
`168adb2d0a2a32e90613eaafff38474eefdd4504a23f3fde2a1831eb922c2b0a`.
JSAPI remains
`c442a3b238c3d704ef59a472a2fb95d69ae427ec567e8822eadf440535f39978`.
CPU runtime: `pen-cpu-m150-168adb2d0a2a-df071ac1`.
GPU runtime: `pen-m150-168adb2d0a2a-b72a3bdd`.

CPU AMR `miniapp-l05kxi7p` SHA256:
`243e4d6aeba97b31de3c563b6275db7a75efa8d450bee1f4227bedb86eb73b2a`.
GPU AMR `miniapp-xrniuwlw` SHA256:
`fecc15c069485b898349255648ae451f37fc294b723dfe4b3537c2f0ab33a314`.
Both are isolated app 8450 packages; WPE is not replaced.

`y07-cpu-panel-layer-fixed-20261017-a` passes all fourteen seam checks with zero
marker pixels, plus the following actual native UI cases in native and reverse
portrait (568x1210, absolute output 180/0):

- Eight logical tabs, ninth-tab rejection, first/middle/last selection, inactive
  and active close, and returning to eight tabs. Only one WebContents remains.
- Tabs/overflow replacement and left-blank dismissal consumed before a second
  physical tap can reach the webpage; no leaked raw events on dismissal.
- Portrait 2x3 menu entries, History, Bookmarks, Profiles, Privacy, Settings and
  cancelling the destructive site-data confirmation.
- Dark/light themes, English/Chinese menus and active-page navigator.language,
  with settings verified in the fresh test SQLite database and restored.
- Four menu-driven rotation/restart modes, geometry, trusted corner/multitouch
  checks and retained raster, including both landscape directions.

Seven internal images per portrait direction cover lists, dark theme and English
appearance. Full native UI actions are portrait-only; landscape has the basic
geometry/touch/rotation checks, not a relabeled complete UI suite. The helper
seeds only Home and toolbar preference in a fresh owned DB; the tabs and later
settings are exercised through the UI. ASan/UBSan verifies the helper refuses
existing data. Probe and fixture hashes are recorded in the new receipts.

## Remaining Scope

`y07-gpu-panel-layer-fixed-20261017-a` now passes the same native/reverse-portrait
UI cases and fourteen zero-marker seam checks. Both CPU and GPU receipts are
restored; all four GPU orientations additionally verify Mali/WebGL progression
and scoped mappings. Combined, the fixed candidate passes 28 actual internal
panel seam images, not only a screenshot of one theme.

Both suites remove app 8450, owned browser processes, plane 75 and forwarding.
MiniApp 3037/birth 2040343 remains alive, kernel taint stays zero and the earlier
crash counter remains one. WPE and user data are unchanged. Retained extension
mappings are not claimed unloaded.

The local six-job/one-link incremental build completes in 50.1s; this is build
time, not browser startup. Source manifests confirm only `pen_window.cc` changes
among embedder inputs; platform and engine toolchain are unchanged. Full
`y07-panel-layer-final-npm-20261017.log`, fourteen geometry/pixel-oracle tests,
the real setup-helper ASan/UBSan tests, source/dependency and package ABI/closure
checks pass. Runtime and package manifests are generated by the normal builders,
not hand-edited.

The old
657 engine's CJK/OOPIF/media receipts remain version-specific; they are not
automatically reassigned to this new engine. Current matched performance,
landscape full UI, wider Profile/site-data/settings actions and long-duration
stability remain separate gates. Natural Y07 terminal, selected ranges,
composition metadata and the earlier MiniApp Skia fault are not fixed here.
See `CHROMIUM_IME_CONSTRAINTS_STATUS.md` for the confirmed missing native SDK
interface, rather than weakening session checks or fabricating IME support.
