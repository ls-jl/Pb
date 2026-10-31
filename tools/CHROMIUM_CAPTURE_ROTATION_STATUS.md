# Four-Direction Native Capture Acceptance

2026-10-20, based on `a4a88ce`. Extends `CHROMIUM_CAPTURE_FRAME_STATUS.md`
to the real native rotation-menu restart path. Scope is current X7 **diagnostic
CPU capture**, not GPU, Y07, ordinary no-debug, media codec or public release.
The browser engine, JSAPI, platform backend and production rotation algorithm
are unchanged; only test fixtures/orchestration are extended.

## Test Integration

- `miniapp_rotation_trial.py --capture-frame-actions` accepts only isolated
  measured X7/system-discovery/CPU trials. Other workloads/SKUs/GPU reject before
  device mutation. Actual runtime, app occupancy, source guards and scene/input
  gates are checked; no foreign input device is guessed or grabbed.
- Existing geometry checks still require four trusted corner clicks, replayed
  multitouch, retained-frame colors and a round rasterized circle. Capture runs
  after those checks in each mode. Panel touch callbacks reuse the same existing
  mapper, not an independent capture rotation formula.
- The external capture page now fits narrow266px views: two responsive buttons,
  responsive iframe and no unused main-document camera button. Child resize
  acknowledgements remain mandatory before a click is computed.
- Each orientation repeats real parent PDM/OOPIF camera grants, Deny isolation,
  live-child removal, fresh-child consent and two-document native Stop. Fresh
  active sources are then left for the actual menu rotation restart.
- After each new session becomes ready, PDM must be closed/MIC OFF and no
  browser camera FD may remain **before** diagnostic navigation. Session IDs
  and idle checks are recorded. End-of-run Home is allowed to exit orderly,
  rather than immediately sending the supervisor a competing TERM.

## Preserved Failures

`capture-rotation-meb-20261020-a` is failed/restored=true. It completes native
capture and the first menu restart; observed portrait viewport266x880 is correct.
The collector wrongly expects the initial color-page URL, but normal tab restore
retains the capture page. Production restore must not be changed to satisfy this
test. The repaired collector accepts only the exact owned restored URL with the
expected viewport, verifies idle hardware, then explicitly navigates to its
color fixture. It navigates at most once per new session. It does not silently
replace arbitrary user URLs or use navigation to hide a source leak.

The first repository run also exposes an old wait_ready mock missing the new
explicit flag. Its namespace now explicitly sets false; the35 geometry tests
pass again. New tests cover narrow panel callbacks without double rotation,
owned URL/viewport qualification and rejected mixed capture invocations.

## Real Matrix

Passing receipt `capture-rotation-meb-20261020-b`: X7 `MEB0400008900794`,
AArch64 stock5.10.160/#5. MI6 is inventory-only; WPE8449/user stores remain
untouched. Native toolbar is44px landscape and80px/two rows portrait.

| Mode | Panel | Absolute output | Content | Real camera frames before each restart |
| --- | --- | ---: | --- | ---: |
| native | 960x266 | 270 | 960x222 | 7 |
| rotate90 | 266x960 | 0 | 266x880 | 7 |
| rotate180 | 960x266 | 90 | 960x222 | 7 |
| rotate270 | 266x960 | 180 | 266x880 | 7 |

Every mode verifies independent audio/video documents and newly identified
OOPIFs after recreation. Parent audio continues after child removal; fresh
restart samples reach84992/86016/87040/86016 audio frames respectively. Sensor
video remains960x720; this tests UI/input orientation and advancing actual
frames, not camera pixel orientation, color fidelity or acoustic quality.

Retained scanout corner colors pass in all directions. Circle bounds are
100x98 or98x100 pixels, within the existing2px coverage tolerance. The90-degree
portrait image was also visually inspected: two toolbar rows and no page stretch.
This does not certify LCD tearing, GPU behavior or performance. Ready observations
include source checks and diagnostic navigation, so are not startup benchmarks.

Four menu restarts use five distinct browser sessions including the final native
return. All four transitions record sources idle after restart, before navigation.
The existing rotation72 code path is reused; transition records themselves do
not contain four old numeric exit receipts. Final Home has an actual orderly
host_stop143 receipt. Camera format, MIC OFF/closed PCM, MiniApp birth and crash
counter0 remain unchanged. Existing taint4096 remains; no driver/module work,
firmware setting, raw-media saving/transmission, paid game or external-site test
occurs. Fresh8450, helper/server, processes and forwarding are removed.

## Evidence And Reproduction

Final full `npm test` exits0 with `check_repo: all checks passed`. Private log
`logs/capture-rotation-final-npm-20261020.log` SHA256
`9fb1bda03674123930a751d303bce03facbb6d946d8ca19350f7d0f1317cf8c6`.
The first failed mock run is retained as `capture-rotation-npm-20261020.log`,
SHA256 `794f8fd74e480f46bebbd4afdc7917f466fb9fc4210a01797b16bd2128fd8674`.
AMR assembly and ABI checks pass with the existing optional native-module/theme
warnings, not a warning-free or new engine build.

Six generated runtime copies from the ordinary/native/four-direction package
stages were removed only after complete byte comparison to their retained,
receipt-hashed AMRs. This removes1460081856 logical bytes, not canonical
runtimes, AMRs, receipts, SDK, source, rollback or test evidence. Private cleanup
receipt `diagnostics/capture-rotation-package-prune-20261020.json` SHA256
`7b311fc8390bd13a08860a4fce323850c0c93a314bbb03d4913481f4d95ba8d3`.

Private root `/srv/wpe-build/chromium-pen/`:

| Item | SHA256 |
| --- | --- |
| Failed `diagnostics/capture-rotation-meb-20261020-a/receipt.json` | `196f4248037650f53067426103e4db248f309c72469414936cc8370e8fea47d2` |
| Passing `diagnostics/capture-rotation-meb-20261020-b/receipt.json` | `393a60f47bc3c16ee9416b2ca23d82fa8b7a44e85de5892646b3e97cfb94c6fc` |
| `packages/miniapp-eb2b03i8/8001779591038450.1_0_0.amr` | `d7d50eee25316b1cf8f9bbe2509b0d49c8a434863b5f2eed256a95ed5910dc74` |

Same28bd7bffbc6c engine,3b54c955 CPU runtime and087983f91f0b JSAPI as the
earlier capture report, but a separate diagnostics/capture/600s AMR pointing to
the color page. External fixtures and collector inputs are hashed separately;
current sources match the passing receipt. Earlier binary/draft scopes are not
reassigned to this result.

```sh
python3 chromium/tests/miniapp_rotation_trial.py \
  --serial MEB0400008900794 \
  --archive /srv/wpe-build/chromium-pen/packages/miniapp-eb2b03i8/8001779591038450.1_0_0.amr \
  --output /srv/wpe-build/chromium-pen/diagnostics/<new-owned-trial> \
  --capture-frame-actions --fixture-directory chromium/tests/fixtures
```

Requires fresh8450, no browser/server and no concurrent manual touch. The full
goal remains active. Ordinary no-debug rotated capture, GPU/other SKU capture,
independent-peer/long-duration media, full IME selection/composition, matched
kernel hardware, performance, license/patent and sandbox gates remain open.
