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
beside a 3x3 grid (eight destinations and power). There is no 2x5 fallback,
which left an empty cell: short screens shrink the vertical padding and then
the rows down to 44 px. Tiles shorter than 72 dp put the icon beside the label;
tiles share the largest label size that fits all of them (min 11 dp), and the
chips and privacy tile use short labels. Portrait: card on top, then 4x2 tiles
and a full-width power row, or under 360 logical px a 3x3 grid whose last cell
is power. The portrait panel ends at the sheet's content height (bounded by
the old 4/5 panel, which still scrolls if content is taller), so no empty band
sits under the power control. Every band is inset for rounded
screens. `pen_overflow_paging.h` remains for its existing test and build list;
the menu no longer uses it.

## Internal Pages

`InternalPageRow` carries `kind` (section, link, toggle, choice, info, action,
option, primary, danger, hero, note, alert, status, steps, tile, remove,
spacer, loading), `detail`, `value`, `checked`, a computed card `edge` and a
long-list `index`. Rows stay flat script-free `<a>` elements; CSS draws
switches, chevrons, check marks, cards and the calibration illustration.

- Title: the capsule's address field shows the page title
  (`CapsuleAddressField::SetDisplayTitle`) instead of the `chromium://`
  route, which stays the field's editable text. The page's own `<h1>` is
  kept for the document outline but visually hidden, so content starts
  right under the capsule. (A title beside the capsule was ruled out: the
  expanded capsule spans from the back button at x=20-126 to the tab
  buttons, leaving no room in most layouts.) A pending `status_` that used
  to be appended to the title now leads the page as a note row.
- No status cards that repeat the controls below them; problems lead the
  page as an alert only while they apply.
- Settings home is grouped (Browsing / Device / About) with a one-line hint
  per entry; sub-pages use sections and trailing values. In the `compact`
  layout (short landscape strips) link hints are hidden and the column
  balance ignores them.
- Rotation: auto-rotate switch (its second line shows "changing" or
  "calibration complete"), recalibrate link and four orientation tiles; the
  selected tile is the current orientation. Sensor/storage failures show a
  red alert, "calibrate before first use" an amber one. Compact tiles put
  the icon beside the label, so the page fits 936x280 without scrolling. Calibration is a two-step wizard (progress, pen
  illustration, instruction, primary button with spinner while sampling).
  Step 2 now animates a 90 degree counter-clockwise turn, matching the
  direction the sensor calibration actually needs.
- History and bookmarks: tapping a row opens it; a small x in the trailing slot
  deletes (through the existing confirm page). Landscape uses the same
  single-column list as portrait.

### Two-Column Lists

In `wide` and `compact` layouts, plain settings lists (no hero, tiles, long
list, primary/danger actions or images) flow into two CSS columns instead of
a two-column grid, so odd-sized groups and rows of different height leave no
holes. `Present()` picks one break (`column_break`, `data-break`): between
sections where the column weights come out most even, or, on a single-group
page, between its rows or before a trailing note (the cut card becomes two
cards). Ties keep the longer column first. Status and step rows span both
columns. Blink syncs `data-break` in place (patch 0980).

### Proxy Page

- Mode is chosen inline (three options, each with a one-line description),
  not on a separate choice page. There is no status card: "saving" is a note
  and a failed or rejected change an alert at the top, only while they apply.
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

### Extension Store

New row kinds `search`, `app`, `pager` and `shot` (whitelisted in
`kInternalRowKinds` and in patch 0980; excluded from the two-column flow).
`BuildStoreRows` keeps its actions and guards and reorders the pages so the
catalogue comes first:

- Store: a search pill (query or placeholder), then entries as `app` cards:
  icon, name, two-line summary and a trailing badge (installed / update /
  conflict as an accent pill, otherwise the version). A `pager` line
  (previous, "1 / 3", next) appears only across pages. Loading and errors sit
  under the search. "Retry images" appears only when an image actually
  failed (`Catalog::ImageFailed`). The bottom "Source" group switches between
  sources (options), links to source management and reloads.
- Package: an `app` header (no action: larger icon, name, "version · size"
  in B/KB/MB) beside or above the primary download button (neutral when
  unavailable, e.g. installed), the description as body text, screenshots as
  `shot` cards, then the package's source, management and reload.
- Sources: one row per source (host, full root below; tap edits, x removes
  through the existing confirmation) and an "Add source" button.
- Extensions page: "Get extensions" (store with a hint, local install) and
  "Installed" (each extension with its on/off state).

`test_store_rows.py` runs the production `BuildStoreRows` against mocks.

### Downloads

- Order: startup spinner or error alert, `下载任务`, `已下载的文件`, then
  `下载位置` (folder and reload) at the bottom; previously the folder path and
  reload came first.
- Each task is one `task` card: name, a status line (state, bytes, speed,
  error on its own line) and a progress bar drawn from `data-value` (percent;
  no bar when the size is unknown). Tapping the card pauses a running task or
  resumes a paused/failed one (disabled when not resumable); the trailing x
  cancels. Separate pause/resume/cancel rows are gone.
- `清除已结束的记录` appears only when a finished, cancelled or failed record
  exists. Files are cards with their size and a trailing x that still asks
  before deleting. Empty file list shows `还没有下载的文件`.
- The pager appears only with more than one page (page number, then
  previous/next). Pause/resume/cancel/delete/forget/refresh calls and their
  panel/closing guards are unchanged.
- `test_download_rows.py` runs the production builder (and its `Bytes`
  helper) under ASan/UBSan with the service mocked.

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
