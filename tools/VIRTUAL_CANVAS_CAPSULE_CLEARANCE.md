# Virtual canvas capsule clearance

Date: 2026-12-03. Branch: `dev`. Functional change: `7f2fe91`.
App ID and version remain `8001237796221269` / `1.1.2`.

## Cause and behavior

- The native Window excluded every non-original ratio from fresh page-head
  pulls and manual capsule expansion through `!page_ratio_` guards.
- PageCanvasView always reserved the capsule inset for ratio viewports and
  disabled their animated head translation. Its pan path also replaced that
  translation with the bare canvas geometry origin.
- Original, 16:9, 4:3 and 9:16 now share head visibility. Landscape starts
  without a head reserve. Manual expansion or a fresh eligible root-head pull
  reveals it; reaching the head during an existing drag is not sufficient.
- A panned virtual canvas must return to its own top before it can reveal the
  head. Fixed portrait navigation remains fixed. System input ownership,
  nested/iframe scroll-consumption rules and fullscreen policy are unchanged.
- Animation moves the native origin without resizing on each animation frame.
  Ratio geometry is refitted at committed endpoints, including full-fit mode.
  Rail dragging changes position only. Drawing, hit testing and keyboard
  bounds use the same actual WebView origin. Selection dragging pins layout.

## Focused host validation

| Check | Result |
| --- | --- |
| Actual PageCanvasView, ASan/UBSan | 128 screen/rounded/ratio/fit scenarios passed |
| Actual toolbar lifecycle, ASan/UBSan | 74 gesture/timer/late-callback/restart cases passed |
| Existing page-safe-area sanitizer and canvas geometry tests | Passed |
| Production embedder suite | 23 tests passed |
| Reintroduced old ratio exclusion in a temporary test source | Correctly failed fresh-root-pull eligibility |
| AArch64 build, patch/overlay and production dependency gate | Passed |
| glibc 2.31 target-provider resolution, runtime, ABI and package gates | Passed; no missing symbols |

The 128-case matrix uses 960x266, 266x960, 936x280, 280x936, 568x1210,
1210x568, 640x260 and 2048x600. It executes the production view class with
explicit Views, animation and surface seams; it is not physical-panel evidence.

## Physical validation

Ordinary Y02, 936x280, configured rotation 270 degrees. Native configured evdev
input went through Weston/Wayland; screenshots came from the actual DRM overlay.
The disposable local page had a known-color top marker, a fixed bottom button,
resize counters and a click counter. CDP observed layout and positioned the
disposable page between cases; native taps and drags operated browser controls.

| Ratio | Full fit off | Full fit on |
| --- | --- | --- |
| Original | Passed | Passed (same original geometry) |
| 16:9 | Passed | Passed |
| 4:3 | Passed | Passed |
| 9:16 | Passed | Passed |

All eight final-source cases passed head positioning and an actual bottom-button
click. Each overflowing ratio reached the bottom using its native rail without
changing DOM viewport dimensions or the resize counter. Full-fit cases stayed
within the available area. The settled expanded head was 54 logical pixels;
9:16 full fit additionally had one pixel of aspect-ratio centering.

Initial operator attempts are retained, not counted as acceptance: launcher and
target assumptions were corrected; the ordinary translated page was not required
to expose its fixed footer until its head reserve retracted. Fast setup scrolling
could leave inertia in flight, so final setup used a slow collapse, a native tap
to stop residual motion, then repeated stable root-head observations before the
fresh pull. Gesture admission was not relaxed to make these tests pass.

Temporary pull tracing was removed in `6e8b129`. The final native run used the
already-built, source-admitted functional sources without that instrumentation.
Its production source bytes match `7f2fe91`; no old manifest was relabeled.

## Evidence and cleanup

Local evidence: `/srv/Pb-build/Pb/builds/canvas-clearance-20261203/`.
Final result and DRM PNGs: `native-attempt8/result.json` and
`native-attempt8/devices/y02/`. Earlier attempts remain separately identified.
`delivery-final-source.json` identifies the private temporary validation AMR:

`7265bdf0b23811e806b96f865524775e600951b54f20daa0aa60a1e1eced976f`

The original installed AMR was restored and its manifest and browser database
hash rechecked. Isolated test data, remote helpers and the CDP forward were
removed. Browser/supervisor/Weston processes were gone, overlay plane 75 had no
framebuffer/CRTC, module inventory was unchanged, and MiniApp/boot identities
remained unchanged. The previous screen-off state was restored when applicable.

No release, version increase, push or permanent device update was performed.
Physical testing was ordinary Y02 landscape in CPU composition mode, not a GPU
performance test. Other devices and physical portrait behavior remain unverified
in this batch; their geometry and fixed-navigation behavior have host coverage.
This was focused validation, not the full release regression suite.
