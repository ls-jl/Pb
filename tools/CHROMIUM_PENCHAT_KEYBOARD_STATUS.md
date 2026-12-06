# PenChat Keyboard And Rounded Display Adaptation

## Source And Scope

Implemented on `dev`, app version remains `1.1.0`. PenChat was read only;
neither its branches nor its worktrees were modified. Shared layout/style
references were reviewed at `409c23e2acc3c8750254d46ba0099ef58983d17c` and
compared with the newer platform branch `69165ea`. Its additional differences
are unrelated chat features, not different wide/portrait key geometry.

Authoritative browser code remains in `chromium/embedder/`. No LVGL, Falcon
drawing, PenChat runtime, build-time sibling-project dependency, OCR, chat voice
or emoji integration was introduced. Existing Chromium IME, native text preview,
selection, password masking, official-keyboard handoff and input ownership remain.

## Layout

- Wide landscape uses PenChat's left-key/right-editor split, staggered QWERTY,
  T9 rail, fixed utility widths and remaining-space key. Candidates are above
  preedit; expanding them replaces the right preview without moving keys.
- Portrait grows the key region by 50%, lifts it, and puts the language globe
  and Done separately below the key rows. Candidate/action rows share the same
  band; actions return when composition ends, including zero-candidate queries.
  Expansion covers the keys but retains the globe and Done. No key rebuilding
  is required for ordinary Shift changes or candidate updates.
- Retained the browser's unfocused multiline preview rather than PenChat's
  chat-specific in-place editor. It never becomes a second TextInputClient.
- Narrow 266/280px portrait panels keep the verified 32px system-edge reserve;
  the bottom lift and utility widths adapt so the globe, Done and keys do not
  overlap. Short portrait and compact landscape retain the compact layout when
  the enlarged key region plus minimum editor/IME controls would not fit.
- Drawing, targeting, popups and the diagnostic exporter use the same geometry.

## Optical Mask

- The platform reads the bounded device-tree model once per browser launch and
  passes `--pen-rounded-display` for PenChat's reviewed `RK3562 Y07 ` identity.
  Unknown models do not acquire this capability from dimensions/aspect ratio.
- The pure ScreenSafety model ports the provisional 20% radius, 1.5% margin
  and 8% corner inset, with fitting in either output orientation. This is an
  optical UI calibration, never touch/GPU/module/capture permission evidence.
- Keyboard keys, utility controls, candidate overlays, language/punctuation
  popups, the text magnifier, capsule/navigation, native panels and capture
  indicator respect it. WebContents keeps the full panel; no webpage zoom,
  framebuffer scaling or second touch-coordinate transform is added.
- The MiniApp launcher and system-owned keyboard are not redesigned here.

## Attribution And Build Binding

`chromium/licenses/PenChat-UI-source.json` records original source hashes.
`PenChat-UI-NOTICE` records adaptation and omissions. The existing full Apache
license is byte-identical to the reference; upstream notices are unchanged.
Normal runtime assembly includes the notice and binds the platform header.
Overlay/GN and keyboard fingerprints include the new geometry header.

The new `engine-metadata-d309-penchat-keyboard.json` is a source review profile
for the header-only GN source-list addition, not a rebuilt runtime manifest.
Run the real GN/dependency/resource/license audit against the rebuilt tree with
that profile before packaging. Existing artifacts/receipts are not rewritten.

## Focused Verification

- ASan/UBSan: geometry/action/expansion matrix and exporter, actual View update,
  candidate visibility, zero-candidate composition, key reuse, native contacts,
  official-controller stale replies, popup/target routing and preview/magnifier.
- Optical tests cover bounded model reads, absent/oversized/symlink sources,
  explicit capability, both panel orientations, all key families and pages,
  expanded candidates, popup bounds and 101 capsule animation positions.
- Real ARM64 Chromium flags compile the modified Views/controller/window units
  into isolated temporary objects. The supervisor passes ARM64 syntax checking
  against the glibc 2.31 sysroot. These are not final linked-binary ABI proofs.
- Embedder host regressions pass 23 cases; production capsule tests and keyboard
  source binding also pass. No release-wide test suite was requested or run.
- A visual diagnostic was generated from the actual C++ geometry and inspected
  at 936x280, 960x266, 568x1210 and 280x936. It is not a Views/device screenshot.

No AMR was built or installed for this change. Physical Y07 corner visibility,
real keyboard input and four-device acceptance remain pending. The separately
reproduced loss of inertia after live WebContents replacement is still open;
this keyboard adaptation does not claim to fix it. No main merge, push or release.

## Visual And Selection Style (feat/ui-enhancements)

Reference: PenChat `477362f` (read only). Provenance and hashes are recorded
under `visual_adaptation` in `chromium/licenses/PenChat-UI-source.json`; the
notice is extended in `PenChat-UI-NOTICE`. No new embedder source files, GN
entries or overlay paths were added.

- Palette (`pen_local_keyboard_theme.h`): PenChat `theme.hpp` semantics for
  both themes. Translucent LVGL caps are precomposited into opaque Views colors
  (dark cap `#242424` = 60% `#303030` over `#111111`; light caps white over
  `#e6e9ef`). Primary/Done is text-on-inverse; selected toggles use the border
  color; disabled primary uses PenChat disabled colors. Keys have no outline
  except an accent focus ring. PenChat's light muted hint is 4.43:1 on the
  keyboard background; it is kept only for secondary status/composition text.
- Keys: Material ink drops off; pressing swaps the cap color in both themes.
  Radius 9 (Done 10); captions start at 23px (keys) / 17px (controls).
- Candidates: PenChat `candidateRows` packing (rows/pages span the viewport,
  no trailing gap), transparent resting cells, 6px pressed cap, 1x26px
  dividers, 5px accent correction dot and 38px corrected padding.
- Popups: PenChat panel (popup fill, 1px border, 16px / 24px portrait radius);
  layout menu and clipboard rows are pills with highlight/pressed colors.
  The layout entry reads "9键拼音".
- Preview editor: PenChat caret colors and 500ms blink; selection grips are a
  circle with a square quadrant toward the caret, 18..40px, inside 44px touch
  targets, with a 2px accent stem. Edit menu: popup fill, 1px border, 10px
  radius, 20px (22px tall-display) labels, horizontal width 88px per command.
  Lens: 180x58, 12px radius, 1px border, 448/256 zoom, top 96px above the
  caret (+58px portrait).
- Open animation: 120ms (180ms portrait) ease-out layer slide; the View
  transform is final immediately, so hit testing is unaffected.
- Web/native selection (patch `0970-penchat-touch-selection-style.patch`,
  `--pen-runtime` only): opaque `#3464ef` Chromium handles (same round/square
  shape), PenChat lens metrics, 10px menu corners and 88x44 buttons.

Already equivalent before this change and left unchanged: 450ms/180-20n
Backspace repeat, 400ms Shift lock, 2s globe cycle, 500ms globe menu.
Not ported: portrait pull-to-dismiss, correction long-press hint, exit
animations, PenChat bubble colors in Chromium's selection menu.

Verification: host ASan/UBSan keyboard suites (theme, theme view, layout,
candidates, preview, view, press, surface, controller, actions, contacts,
modes, targeting, touch routing, edge input, focus/history pages, system
handoff, Y07 layout/profile, blink syntax, pinyin inputs) pass. Patch 0970
applies after the full series to pinned `d3091a19` sources fetched for
ui/touch_selection and ui/views/touchui. No pen_browser/Chromium compile, AMR,
install or device trial was performed; Views API use is unverified by build.
`render_local_keyboard_theme.py` QA reports the pre-existing "Official IME"
overflow and overlap issues, unchanged from the base commit.
