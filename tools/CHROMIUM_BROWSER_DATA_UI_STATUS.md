# Chromium Browser Data And Views UI

This records the storage/Tabs batch. Later fifth-button, overflow/settings and
controlled-exit work is tracked in `CHROMIUM_CHROME_SETTINGS_STATUS.md`.

## Current Scope

This batch adds the independent browser database and the first functional
Views toolbar/Tabs implementation. It is not the complete browser migration.
The full adaptation goal remains active; WPE packages and user data are retained.

## Data Ownership

- Chromium browser data lives at `<pen-workdir>/chromium/browser.sqlite3`.
  Persistent site data/Cookie keys live at
  `chromium/profiles/p<id>/site-data`, never WPE's profile runtime directories.
- `pen_browser_store` uses Chromium's existing SQLite library and the WPE
  `user_version=1` browser tables. It preserves Profile IDs, settings, tab IDs,
  active selection, URL navigation stacks, history and bookmarks.
- Explicit `--pen-import-wpe-db` performs a read-only SQLite backup into a private
  staged file, validates it, then publishes without replacing an existing target.
  Missing/invalid/BUSY sources do not cause DEFAULT creation or deletion of WAL.
  Existing independent databases are never reimported. No WPE Cookie or site
  storage is copied, renamed or removed.
- An exclusive private lock prevents concurrent session owners. Failed integrity,
  schema, permissions or IO checks stop startup; there is no destructive recovery.
- Session save requires a successfully loaded Profile. A lower tab count requires
  an explicit close epoch. UI scroll/press/progress updates do not save tabs.
- Guest sessions/settings/history/bookmarks are not written to SQLite. Persistent
  Profile settings and browser-layer records are isolated by ID.
- Store APIs cover create/rename/select/delete Profile, preferences/global
  settings, history (1000 entries per Profile), title updates and bookmarks.
  These APIs are groundwork; their complete UI and controlled Profile restart
  are still pending. Default/active Profiles cannot be deleted directly.

## Views Implementation

- One active WebContents and up to eight logical tabs. Switching destroys the
  old WebContents, cancels its keyboard target and restores the selected URL
  navigation stack. Nonactive tabs do not retain live hidden pages.
- Geometry is shared by layout and Views hit regions: landscape toolbar 44px,
  portrait 80px with a full address row and a second button row. WebContents
  starts below the toolbar. A 3px native progress bar overlays its top edge.
- Back/forward and reload/stop use Chromium Material vector assets, centered in
  rounded controls. Tabs display a count; while open, reload becomes new-tab plus.
- Tabs occupy the right half, with 56px rounded rows, close controls, native layer
  scrolling and a left-side dismissal target. No Tabs title/footer-plus is added.
- Opening selects top/last/center positioning; title changes preserve the previous
  offset. The content's preferred height and hidden-but-enabled scrollbar must
  be configured before scrolling. Layout alone does not establish a scroll range.
- The WebView/native Aura target is disabled while a native panel is open;
  visual overlay stacking alone does not guarantee input isolation.
- Current native labels and colors read Profile language/global theme. Full
  settings controls and web-language application have not been accepted.
- The toolbar currently has four controls; the fifth overflow button and its
  full menu/settings stack are the next UI stage, not an empty placeholder.

## Verification

`npm test` includes production-store ASan/UBSan tests using an actual live WPE
fixture with WAL still owned by its original process. DB/WAL hashes remained
unchanged after backup. Tests cover imported four-tab navigation, monotonic IDs,
accidental tab reduction, Guest non-persistence, Profile isolation, Unicode names,
history pruning, lock/BUSY errors, corruption preservation and symlink rejection.
Geometry tests cover six landscape/portrait SKUs and both current/final button
counts. Production ARM64 compilation and the no-test-dependency gate passed.

Device evidence is kept privately under `/srv/wpe-build/chromium-pen/logs`.
Earlier `native-tabs-20261014-a/b/c` trials exposed collector/correctness defects:
a omitted the capture device argument; b verified eight tabs then nonactive close,
but current-row positioning had not applied; c exposed outside-click leakage.
Those results must not be described as full Tabs acceptance. The updated source
fixes preferred-size scrolling and native event targeting; final retest results
are recorded separately below when available.

`native-tabs-20261014-d` passed the CPU first-SKU diagnostic: native actions
created eight tabs; closing active tab 8 selected tab 7; the independent SQLite
database retained IDs 1..7 and active 7; CDP found one live page target. A tap on
the underlying webpage button while dismissing the menu produced zero webpage
clicks. Retained DRM captures show the final selected row at the bottom. All
owned processes, overlay, forwards and the probe were released; MiniApp remained
healthy, no GPU module was loaded, and kernel taint remained zero.

For layer-backed scrolling, ScrollBar thumb position is not the authoritative
content offset (it can even be negative while hidden). The final source preserves
offset using `ScrollView::GetVisibleRect().y()`; tests must distinguish scroll
content state from thumb geometry. This final two-line offset/diagnostic change
was compiled after trial d; that exact binary still needs a follow-up device run.

## Remaining Gates

- Full overflow/settings/History/Bookmarks/Profile/Privacy UI, language/theme
  switching and actual Chromium settings behavior.
- Profile controlled restart, site-data deletion after session release, and
  real-device WPE data migration (only host fixtures were imported this batch).
- First/middle/last positioning and gesture/selection/cancel behavior on both
  hardware SKUs, GPU and all four directions; quantitative UI/performance tests.
- Final MiniApp engine selection/supervisor/readiness, gestures, input arbitration
  optimization, production IME lifecycle and the independent 8450 AMR.
- Media/system-volume regression, licensing/public CPU/private GPU delivery,
  security and performance gates remain as described by the full goal.
