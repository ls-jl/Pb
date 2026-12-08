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

### Bookmarks

- Same continuous list, scrolling window and trailing x (delete confirmation)
  as history. Each bookmark is a `site` row: a rounded letter tile from
  `pen::SiteMark` (first Han character or ASCII letter/digit of the title,
  else of the host without `www.`, else a dot), the title, and host + path,
  so two pages of one site are distinguishable. Hairlines start after the
  tile, including in the unloaded spacer above.
- Empty bookmarks show an `empty` card (star mark, `还没有书签`, and a hint
  to use the menu's Bookmark action) instead of a muted "empty" line. History
  rows are unchanged.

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

### Remaining Internal Pages (2026-12-07)

All internal pages now emit structured roles; no page relies on the
"unstyled row becomes info/action" fallback for its layout. Callbacks, enable
conditions, ids and action keys are unchanged unless noted.

- Update: status card (stage, target version), progress as a `task` card
  with a bar, the main command as `primary` and later/cancel as quiet text
  buttons; then `版本` (app version, test channel as a toggle labelled
  `测试通道` with the current channel below) and release notes as info rows.
  Consent: question card, source, primary accept, cancel.
- Diagnostics: problems (alerts) and the auto-upload toggle first, then
  `本地日志` (sizes/counts as values), upload as `primary`, retry/clear as
  quiet buttons (clear red); the two long explanations moved to `说明` notes
  at the bottom. Guest is a note under the toggle.
- Site permissions: `当前网页` origin, then one row per device (state on the
  right, reason and a differing requesting origin below) with its control,
  reset, and the scope text as a closing note. New colon-free labels; the
  capture prompt keeps its own.
- Manage extension: name/version card, `启用` toggle, `操作` group, remove as
  a `danger` button. Local install: picker shows the path, parent/reload,
  "choose this folder" as `primary` with cancel beside it, then folder
  contents (folders as links, packages marked installable); confirmation
  shows name/version, a caution for local packages, `将获得的权限`, install.
- Audio output: current output (alert when unavailable), follow-headsets as
  a toggle (off selects the speaker), outputs as options with the active one
  checked (speaker included), then gain and a mute toggle.
  `AudioRouteState::speaker_only()` is a new read-only accessor.
- Profiles: `切换用户` (profiles and guest as options) and `管理`.
  Privacy/manage profile: settings, `清除数据` as red rows, delete profile as
  a `danger` button.
- Confirm: a question naming the target (`ConfirmationSubject()`: page
  title, profile or extension name) and its consequence.
- Missing page: `empty` card with "!" (an `empty` row's value replaces the
  star).
- Shared CSS: danger rows in cards are ordinary red rows; disabled card rows
  fade content, not the card; only the one or two actions right after a
  primary/danger button become quiet text buttons; in two-column layouts a
  main button starts a row on the left (not beside the calibration figure).

### Store Sources (2026-12-07)

- Sources page: an explanation note, `已添加的来源 · N / 32`, one `site`
  card per source (letter tile, full root; "in use" for the store's current
  source, "unencrypted" with a red tile for HTTP) with its remove x, then
  add as `primary` (disabled with a note at 32). No sources: `empty` with a
  hint. Ids, edit/remove actions and the HTTP/remove confirmations are
  unchanged. Site rows in remove lists keep their detail on one line.
- Native edit panel (all text edits): errors appear in red under the field
  instead of in the title, `store_source` shows what to enter, and a
  primary Save button does what the keyboard's enter does.

### Native Surfaces (2026-12-07)

The four Views surfaces that are not internal pages now use the chrome
palette (`ChromePalette`) and the Pen UI scale (`UiScale`/`UiDp`) through
shared helpers in `pen_chrome_controls`: `ChromeFont`, `StyleChromeButton`
(roles row / primary / danger / quiet, one touch target tall, pill buttons,
14dp cards) and `StyleChromeEditor` (card fill, accent outline).

- Tabs: each tab is a palette card (radius 14, scaled 17dp title); the
  current tab is accent-tinted with bold accent text and close icon. Row
  geometry and virtualization are unchanged.
- Panel header (edit/native panels): one touch target tall (ChromeLayout
  and the back button agree), scaled back arrow, bold 18dp eliding title.
- Edit panel: the text field is a 52dp card with an accent outline and
  18dp text; audio gain's confirm is the primary button.
- Web and native dialogs: page-colored scrim, 20dp-radius card, bold
  title, muted origin, 16dp message; confirm is primary (leaving a page with
  unsaved input: danger), cancel quiet. `WebDialogBounds` takes the UI scale
  (default 1 keeps the reference geometry; full-size buttons stay >=44px).
- Capture consent: the same card, title, muted device line and scaled
  message as the dialogs. Allow and deny are equal-weight neutral pills
  (`ChromeButtonRole::kChoice`) so consent is not nudged; deny keeps the
  initial focus and the 30 s timeout still denies.
- Diagnostics confirmation: question in bold, send as primary / clear as
  danger, quiet cancel, the explanation below in muted small text. Enable
  conditions are unchanged.

Host coverage: `test_chrome_native_styles.py` runs the helpers at three
scales in both themes; `web_dialog_state_test.cc` checks scaled dialog
geometry. Views pixels still need device coverage.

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

### Dev Integration (2026-12-08)

- Merged `feat/ui-enhancements@1b93429` onto `dev@37ae1df`, retaining the
  sensor-capability guards and CHERRY CPU rotation completion fix.
- Resolved the update fixture's includes and duplicate fixture members.
  Adapted button fonts, textfield colors and child pointer access to the
  pinned Views API; the style fixture now keeps `label()` protected and
  uses the real public textfield color method.
- Passed focused store, native style, strings, internal-page/scroll,
  extension UI, control theme, update, toolbar lifecycle, audio route and
  display callback tests, plus the orientation suite. Applicable native
  fixtures ran with ASan/UBSan.
- All nine modified embedder translation units passed syntax checks with
  the actual ARM64 compiler commands. The internal-page Blink patch stack
  replayed and its modified `web_element.cc` compiled to an ARM64 object.
- These checks are not a full engine link or physical-screen acceptance.
  No package, installation, version change, device operation or release
  was performed for this integration.
