# Browser Chrome UI Redesign (feat/ui-enhancements)

Scope: the overflow menu (three-bar button), every `chromium://` internal page
(settings/*, history, bookmarks, confirm, rotation and calibration) and the
native panel colors. Palette is shared with the PenChat-styled keyboard
(`ChromePalette` in `pen_local_keyboard_theme.h`); layout and interaction are
a new design, not a PenChat copy. Keyboard work is recorded in
`CHROMIUM_PENCHAT_KEYBOARD_STATUS.md`.

## DPI / UI Scale

Chromium's device scale factor stays 1x (hard-path audit Q17). Pen-owned UI
scales instead:

- `UiScale(navigation_height,width,height)` in `pen_capsule.h`: the
  navigation bar height (5 mm, from `--pen-navigation-dpi`) over 40, clamped to
  [0.85, 1.8], capped so the logical screen keeps at least 320x220, final clamp
  [0.75, 1.8]. `UiDp`/`UiTouch` (>=44 px) derive from it.
- Internal pages use rem only; the root font size is `16px * scale`.
  `InternalPageLayout` chooses `single` / `wide` / `compact` from the logical
  size and writes it to `<html data-layout>`. Media queries are not used for
  breakpoints because rem in media queries ignores the root font size.
- The menu sheet uses `LayoutMenuSheet` (`pen_ui_geometry.h`) with the same
  scale. Menu and internal pages are rebuilt after a geometry change.

## Overflow Menu

`MenuSheet` replaces the paged `OverflowGrid`: one screen with a current-page
card (title, host, bookmark and site-permission chips), eight destinations and
a power control that needs a second tap within 3 s. Landscape: card at 38 %
beside a 3x3 grid (2x5 when three rows cannot keep 44 px). Portrait: card on
top, 4 columns (3 under 360 logical px), full-width power row. Every band is
inset for rounded screens. `pen_overflow_paging.h` remains for its existing
test and build list; the menu no longer uses it.

## Internal Pages

`InternalPageRow` carries `kind` (section, link, toggle, choice, info, action,
option, primary, danger, hero, note, alert, status, steps, tile, remove,
spacer, loading), `detail`, `value`, `checked`, a computed card `edge` and a
long-list `index`. Rows stay flat script-free `<a>` elements; CSS draws
switches, chevrons, check marks, cards and the calibration illustration.

- Settings home is grouped (Browsing / Device / About) with a one-line hint
  per entry; sub-pages use sections and trailing values.
- Rotation: status card, auto-rotate switch, recalibrate link and four
  orientation tiles. Calibration is a two-step wizard (progress, pen
  illustration, instruction, primary button with spinner while sampling).
  Step 2 now animates a 90 degree counter-clockwise turn, matching the
  direction the sensor calibration actually needs.
- History and bookmarks: tapping a row opens it; a small x in the trailing slot
  deletes (through the existing confirm page). Landscape uses the same
  single-column list as portrait.

### Proxy Page

- A status card names the active mode; while saving it reads "saving", and a
  failed or rejected change shows its reason there (not in the page title).
- Mode is chosen inline (three options), not on a separate choice page.
- The server group appears only in manual mode: the address with a short
  format example, then an error alert for an invalid address or an amber
  caution for a non-loopback proxy (`alert` with `checked`).
- Choosing manual without a valid server opens the server editor first; the
  server and `proxy_mode=manual` are then committed in one `SetSettings` call
  (`proxy_enable_manual_`). The remote-proxy confirmation and validation in
  `ChangePreference` are unchanged; declining clears the pending switch.
- The routing scope is a footnote.

### Scrolling History Window

No page numbers. The browser keeps a window of rows (40 to 120) around what is
visible; a spacer row (`data-index` = rows above the window) holds the scroll
height and is drawn as blank card rows. Rows are a fixed 4 rem so the spacer
height is exact (`attr(data-index type(<number>))`, Chrome 133+).

Linux strips `root_scroll_offset` from render-frame metadata, so the renderer
reports the visible range itself: `CenteredImeFrame::DidChangeScrollOffset`
(100 ms throttle) calls Blink `PenInternalPageVisibleRows` and sends
`InternalPageHost.ReportVisibleRows(route, owner, first, last)`. The browser
accepts it only from the committed primary main frame with the current route
and owner nonce, then `Window::OnInternalRowsVisible` reloads with a 20-row
buffer when the visible range comes within 8 rows of either loaded edge.

## Engine Patch

`chromium/patches/0980-internal-page-structured-rows.patch`:
`WebPenInternalRow` gains the new fields; `PresentPenInternalPage` takes scale
and layout, validates kind/edge allowlists, index range and counts the new
text in the 512 KiB budget, then syncs `data-*`, the root font size and
`data-layout`. Adds `PenInternalPageVisibleRows`. Checked with
`git apply --check` against the pinned files after the full series.

## Verification And Limits

- Host tests: `test_proxy.py`, `test_async_panel_replies.py`, `test_internal_page.py` (structure, edges, scale/layout, update
  path, remove/spacer rows), `ui_geometry_test.cc` (UiScale, menu sheet
  invariants over five screens x five navigation heights), plus the focused
  embedder source suites.
- Visual review used production HTML from
  `test_internal_page.py --render-dir` in headless Chrome (936x280, 568x1210,
  280x936; DPI unknown/244/400; light and dark).
- Not compiled here: Views (`MenuSheet`), mojo and Blink changes. They need a
  `pen_browser` build and a device trial before acceptance.
