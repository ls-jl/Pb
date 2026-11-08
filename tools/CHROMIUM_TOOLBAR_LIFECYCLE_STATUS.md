# Toolbar Lifecycle Barrier

## Confirmed Timing Defect

2026-10-25, based on `82fb3d0`. A scroll-end120ms toolbar callback survives
entry into rotation/GPU/Profile restart or shutdown. `SetToolbarVisible()` did
not reject these states; `OnGestureEvent()` could also arm another callback.
The old production method therefore changes toolbar visibility and lays out
WebContents during teardown. This is not established as the cause of every GPU
white tile, tearing, latency or thermal report.

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/toolbar-lifecycle-20261025-di`.
`baseline-runtime-red.json` executes the original methods and returns5 with
`late hide resized terminal/restarting view`. The earlier `baseline-red.log`
is a fixture pointer-wrapper compile error, not runtime evidence.

## Repair And Tests

Only `chromium/embedder/pen_window_menus.cc` changes in production:

- Stop `toolbar_timer_` when accepting restart72/73/75 and beginning Exit.
- Reject toolbar visibility changes and new scroll gestures while closing,
  exiting or awaiting restart. Already-dispatched callbacks also hit this gate.
- Retain ordinary hide/reveal, contact/fullscreen/panel guards, endpoint layout
  and existing timings. No compositor, fence, MPP, driver or memory policy changes.

Nineteen actual-method cases cover late callbacks, new gestures, all three
restart codes, rejected restart and normal controls. Twenty actual Exit plus
SQLite cases additionally check timer cancellation with valid/failed restore,
five exit reasons, storage partitions and duplicate exit. These use ASan/UBSan;
Views/Content/timer/clock boundaries are explicit mocks, not a sanitized engine
or physical timing test. Full `npm test` exits0, retaining the existing three
skipped cases. `npm run check` exits0 with its optional cnpm/Node warnings.

## Build Binding

The local6-job/one-link ARM64 build replays55 engine patches plus the WebRTC
dependency patch and checks11061 production GN nodes. New raw engine SHA256:
`e6fc82ad58002c5a91739bf20688d4d9c40a4343d3bc31506b5a239ffa6b572d`.
Source-bound notice discovery retains274 components and282 original files.
ABI, dependency closure, runtime and packaging checks pass; these are not legal,
sandbox or public-release approval.

New canonical runtime:
`/srv/wpe-build/chromium-pen/runtimes/pen-m150-e6fc82ad5800-a64e60f0fc21541f`.
Against8095, all698 inventoried payloads are hashed on both sides: only
`pen_browser` and `share/licenses/chromium-engine/notice-manifest.json` differ.
The separate runtime manifest also changes its bindings. Mali, Weston, MPP,
supervisor and JSAPI are unchanged. The first comparison used an incorrect
notice-directory spelling; `payload-diff-final.json` records the corrected check.

Diagnostic app8450 AMR SHA256:
`06a8dcaa80fd2286cf763edb081a65863128f6b8a3001ce31ce23f90d02850ee`.
It is GPU-capable with explicit GPU off for these two no-Mali devices, not a
CPU-clean distribution or a GPU hardware acceptance. Development diagnostics
and the existing no-sandbox exception remain explicit.

## Device Results And Cleanup

Orange and Y02 each pass native/90/180/270 through actual menu72 restarts,
calibrated touches and retained DRM captures. Portrait eight-Tabs operations,
menu replacement, theme/language and landscape list controls pass. Each direction
passes interrupted menu reversal and stopped-pixel error0. No same-timing physical
Home/scroll race, Mali, optical no-tearing or matched performance is inferred.

| Receipt | SHA256 |
| --- | --- |
| `orange-four-v2/receipt.json` | `1762c0f28f49238694f2d3ea174999605ba6950a462d31b655c62e707051fe8e` |
| `y02-four/receipt.json` | `3eae335fe681e30c59f65c2648fc8d543eaa20c9066cced13388818f37a56ba9` |

The first Orange CLI attempt passes mutually exclusive diagnostic flags and is
refused before device IO; its log remains. Corrected invocation uses only
`--chrome-actions`, which already includes the reversal checks. No gate is relaxed.
Both final receipts report restored=true, unchanged crash counters and taint0.
Owned app/processes/plane/fixtures/forwards are removed. Y02's verified short-key
helper restores its initial sleep and is deleted. WPE8449, user data, firmware
and system modules stay untouched. Y07 is offline; current Mali remains pending.

Sealed-AMR-identical staging is pruned. The older9ab/35f expanded cache is first
archived; GNU tar comparison and a second streamed SHA/type/mode inventory check
match all1092 entries/699 regular files before/after retirement. Archive SHA256:
`7ad41caad5273f7f5c3a35b2cff59b103083a5d24874e35d52a0e11850cd3b85`.
The current8095 rollback and new candidate remain expanded. Raw baseline engine,
AMRs, source, SDK and evidence remain; the20GiB build-disk reserve is preserved.

## Page Loading Line (2026-11-04, 1.0.6)

The page progress view now owns a nonopaque compositor layer, so the embedded
WebView cannot paint over it. It uses the existing Chrome blue, a transparent
track, square edges and a shared 3px height. Actual toolbar layout anchors it at
y44 in landscape, y80 in portrait, or y0 with the toolbar hidden. Content geometry
does not reserve another3px; completion therefore leaves no gap. It never accepts
pointer/touch events. Start resets progress; completion, stop/cancel and WebContents
replacement hide it. Late callbacks while not loading cannot show it again.

`test_page_progress.py` executes actual initialization, style, layout, reset and
load callbacks under ASan/UBSan. It covers24 layout combinations, finite-value
handling, repeated loads, cancel, recovery and shutdown, with executable negative
controls for missing layers, misplaced geometry and post-stop resurrection.
Neighboring toolbar, permission, address-edit, renderer-publication, theme and
launcher tests pass, as do19 production-embedder tests and standalone source
policy (2,337 files). This follow-up uses focused regression, not a new full
`npm test` claim. Views/layers/Content are mocked in these host tests.

- Build engine: `c228eb0c03515b4de583136dde28961335ab4d97546156983fc162cea8386920`.
- Runtime: `/srv/wpe-build/chromium-pen/runtimes/pen-m150-c228eb0c0351-ae37b573ea6b3337`.
- AMR: `/srv/wpe-build/chromium-pen/packages/page-progress-ordinary-1.0.6-20261104/miniapp-e9yvghwm/8001779591038450.1_0_6.amr`.
- AMR SHA256: `eb77effc9768bc26cbde3e18c1658e0be0eb4d1999963d67f8ea06371ac34bae`.

ARM64 compilation, production dependency/patch replay, source-bound notices,
ABI/closure and content-bound packaging gates pass. One assembly attempt correctly
refused while the notice audit held the shared lock; it was retried only after
that audit exited. No gate was relaxed. Both pens receive a data-preserving update.
Y02 passes actual GPU presentation, address touch, keyboard cancel and Home exit
in its saved native936x280/touch270 mode. Y07 remains blocked before the launch tap
by the existing obscured launcher; installation passes, startup remains pending.
Ordinary-package trials do not certify captured progress pixels or its optical
appearance. No retained-capture gate was bypassed to obtain a screenshot.

Receipts: `/srv/wpe-build/chromium-pen/page-progress-1.0.6-{y02,y07}/result.json`.
Read-only cleanup/hash census: `/srv/wpe-build/chromium-pen/page-progress-1.0.6-health.json`.
Both have the packaged engine hash, unchanged boot/MiniApp/taint, no named owned
processes and disabled plane75 at test end. Source/build logs share the
`/srv/wpe-build/chromium-pen/logs/page-progress-1.0.6-` prefix. Orange is untouched.
