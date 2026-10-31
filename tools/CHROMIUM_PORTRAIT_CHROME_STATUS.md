# Portrait Native Chrome Verification

## Defects Reproduced

Fresh app8450 on the first ARM64 SKU, portrait logical panel 266x960:

- `portrait-chrome-cpu-20261016-a/b` fail after creating/selecting/closing native
  logical tabs and replacing Tabs with the overflow menu. Tapping the left blank
  area does not dismiss it. The b captures show the menu still present after
  both taps; the webpage receives neither click nor raw touch. This is not a
  coordinate/stretch failure or a click leaking through the menu.
- The native dismiss Button had no compositor layer. Pinned Views
  `Widget::ShouldDescendIntoChildForEventHandling` consults overlapping layered
  Views before descending into native child windows. The scroll panel itself
  has a layer and works; the transparent left-side dismiss View did not.
- Screenshot review finds `? Light` / `? 深色`: the settings table uses
  `ui_theme`, but the translation entry was named `theme`. A sanitizer test over
  the actual production settings table reproduces the missing key.
- Combining the Renderer caption and value in one disabled button truncates the
  English GPU state at this width. A toggle alone cannot establish the renderer.

Baseline engine is `445e453b72f4...`; failed receipts remain failed and preserved.

## Repair

- DismissButton uses a transparent `LAYER_NOT_DRAWN` layer: it participates in
  Aura hit testing above the native WebContents but draws no overlay pixels.
  Existing panel, event-blocking, toolbar and ownership rules remain unchanged.
- The unused translation ID is replaced by the real `ui_theme` preference key.
  The host test compiles the real preference table and message catalog, checking
  Chinese/English for every declared setting and overflow-menu entry.
- Renderer and About information use readable two-line static labels in the
  same 48px rounded rows. They do not become misleading enabled commands or
  resize the webpage. Preference/toggle row indices remain unchanged.

## Hardware Test Scope

`miniapp_rotation_trial.py --chrome-actions --fixture-directory ...` extends the
real exit-72/four-direction test. It refuses existing app data and WPE import.
The production-store setup helper seeds only a local Home and fixed toolbar,
with **zero initial tabs**. All eight tabs, selections, closes and settings are
then operated by physical configured evdev input, not SQL writes or DOM editing.

For both portrait directions it checks:

- Native eight-tab creation; first/middle/last selection; inactive/active close;
  ninth-tab rejection; one actual WebContents. Eight rows fit this 880px content
  viewport, so max offset is correctly zero, not proof of portrait list scrolling.
- Tabs half-width and overflow 2x3/two-thirds-width layout captures, mutual replacement,
  second-page Rotation and fixed toolbar hit targets.
- Blank-area dismissal consumes all raw/click events; a later trusted webpage
  tap works. Before/after DOM counters and retained scanout captures are saved.
- History, Bookmarks, Profiles, Privacy, Settings, destructive-action Cancel,
  dark/light themes, Chinese/English UI and actual navigator.language changes.
- Existing corner/circle pixel geometry checks still cover all four directions;
  GPU runs additionally require real Mali/WebGL progress and scoped mappings.

The intermediate dismissal-only build `fd850517296f...` passes CPU four-direction
and both portrait UI paths in `portrait-chrome-cpu-20261016-fixed`. Its captures
expose the label issues above; it is not the final UI-delivery artifact.

## Build And Evidence

Final unstripped engine SHA256:
`4f1c36cb223b91f6a6eea0491e99f223bebc038d0d7c3ec257f559b2f9e54228`.
Stripped SHA256:
`6c0b40bae827880d4530958850f5c221ea3f17d4a9d2955c11d1fa6623768786`.
`portrait-chrome-final-build-20261016.json` binds CPU/GPU AMRs and runtimes.
Private receipts/images are under `/srv/wpe-build/chromium-pen/logs`; final
hardware results are added only after the corresponding collector completes.

Final receipts `portrait-chrome-final-cpu-clean-20261016` and
`portrait-chrome-final-gpu-private-20261016` both pass all four direction checks
and both portrait Chrome paths. `portrait-chrome-final-device-20261016.json`
links the exact AMRs/results. Each dismiss sequence records zero web clicks,
touches and cancels for the closing tap, then one trusted TL click on the next
tap at client `(44,37.879)`. Both themes and language returns are confirmed by
native completion logs, read-only settings queries, navigator.language and
retained scanout images. Screenshots now read `Theme Light` and the complete
`SKIA CPU · GPU OFF` or `MALI-G52 GPU`, not `?`/truncated status. About uses the
same new info row, but the physical category screenshots here target Appearance.

Functional ready observations, **not cold-start/performance promotion**:

| Mode | CPU Seconds | GPU Seconds |
| --- | --- | --- |
| native | 1.155 | 2.017 |
| rotate90 | 1.106 | 2.327 |
| rotate180 | 1.566 | 2.114 |
| rotate270 | 1.080 | 2.108 |

All eight original mode sessions are distinct. Current-page marker/circle pixel
checks pass; GPU receipts additionally show real Mali/WebGL and GPU/Weston-only
driver mappings. This does not accept sustained frame pacing or tearing.
The existing two-tab session-restoration test remains separate evidence; do not
infer complete eight-tab power-loss persistence from this UI-focused trial.

Host tests exercise the real Home-only helper under ASan/UBSan (zero seeded
tabs, existing DB unchanged/refused), the actual label/settings tables and the
real CLI's refusal of existing app data/import. No oracle-only geometry result
is promoted to physical second-SKU acceptance.

Generated staging is compared to sealed retained AMRs before deletion:
`portrait-chrome-stage-prune-20261016.json` records 20 trees, zero mismatches and
2690389584 logical bytes. All AMRs/receipts, current and rollback runtimes, source
and SDK remain. Test cleanup/recovery receipts remain separate from UI success.

Final `npm test` passes, including actual production-table label tests, ASan/UBSan
fixture tests and existing-data/import preflight cases. `npm run check` exits zero
but retains the optional-cnpm recommendation, not a warning-free check.
`portrait-chrome-recovery-20261016.json` verifies all children, owned modules,
plane 75, forwards, IPC and app8450 were released before normal reboot. Afterward
stock MiniApp is running and kernel taint is zero; reboot is not used to conceal
a resource-cleanup failure. No Douyin/cloud-game test or WPE-data change occurs.

Builds use local jobs6/link1, the same pinned revision/25 patches and 11023-target
production dependency gate. No Shell/test IPC, new UI library, run.sh, GPU driver,
input rotation formula, browser memory policy or media protocol is introduced.
WPE/default data remain untouched. This batch does not certify another SKU,
textarea firmware, sustained performance, arbitrary IME composition or release/
security/license gates; the full adaptation goal remains active.
