# Chromium Browser Data And Views UI

This records the storage/Tabs batch. Later fifth-button, overflow/settings and
controlled-exit work is tracked in `CHROMIUM_CHROME_SETTINGS_STATUS.md`.

Standalone scope, 2026-10-31: WPE data import is retired. This versioned record
retains original storage/UI evidence, not current import instructions or a new
binary/device pass. See [source boundaries](REPOSITORY_SNAPSHOT.md).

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
- The historical import path performed a read-only SQLite backup into a private
  staged file, validated it, then published without replacing an existing target.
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

- One active WebContents; the eight-tab product limit was removed on 2026-11-03.
  Logical tabs are limited by available resources and representable IDs, not a fixed count. Switching destroys the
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

## 2026-11-03: Remove The Eight-Tab Limit (1.0.3)

This acceptance record supersedes the historical eight-tab product cap above,
not the unrelated pending platform/security gates. Native creation, website
popups, extension tab APIs and SQLite session restoration no longer impose a
fixed logical-tab count. Representable ID/index checks, beforeunload, session
ownership and accidental-tab-loss protection remain. The eight-Profile limit
is unchanged; only one WebContents remains active. Inactive tabs retain their
URL/navigation records, not hidden live pages.

Host checks exercise 9/64/128-tab database round trips, native creation beyond
eight, extension tab operations, ID exhaustion and overflow-safe list geometry.
The real ARM64 engine and all six affected translation units compiled. The
ordinary package passed current-source launch, runtime dependency/ABI and
license-notice checks. Installation preserved each device's existing data.

- Y02 (`MEA2300009007113`): passed ordinary startup, physical address-bar
  open/cancel and orderly Home exit. Native Tabs created two additional tabs
  (8 -> 10), closed only those two and restored the original eight tabs,
  navigation, active selection, settings and bookmarks. This database/UI
  trial does not independently measure the number of live WebContents.
- Orange (`MEB0400008900794`): installed the same ordinary 1.0.3 package;
  startup, physical address-bar open/cancel and orderly exit passed. Initial
  cold loading added only the expected out-of-tree-module taint bit (4096),
  which stopped the strict unchanged-taint trial. The subsequent trial passed
  with its naturally existing taint unchanged. No gate was relaxed or kernel
  replaced. A greater-than-eight-tab UI trial was not separately run here.
- Y07 (`7G12000010905426`): installation/data-preservation passed. Runtime and
  Tabs acceptance remain pending: a persistent rounded dark panel occluded the
  actual launcher button through the bounded 15-second observation period.
  A PenChat hole page was also mounted, but its responsibility is unproven.
  No hidden-coordinate click, unrelated-app shutdown or framework restart was
  used to force acceptance.

All three devices were confirmed AArch64. After trials there were no remaining
`pen_browser`, `browser-supervisor`, `weston` or `pen-vis-copy` processes; successful
trial cleanup also verified owned plane/module release.

Qualified artifacts (outside Git):

- Engine SHA256: `c7f59dc1b8d082aa530baca3fe558b037c192fd1077a0bcb0104c7292b03448e`.
- Runtime: `/srv/wpe-build/chromium-pen/runtimes/pen-m150-c7f59dc1b8d0-56b44042d8c40321`.
- AMR: `/srv/wpe-build/chromium-pen/packages/tabs-ordinary-1.0.3-20261103/miniapp-01nbjlud/8001779591038450.1_0_3.amr`.
- AMR SHA256: `c7e1f6a13c5685ac23c4391047eb8df4a579fe3273c984c116369667fb1ec7cb`.
- Device reports: `/srv/wpe-build/chromium-pen/tabs-1.0.3-{y02,orange,y07}-retry1/`.

The engine build resumed with one compile job after host memory exhaustion;
the repository's default concurrency was not changed. These results do not
certify every orientation, second-device tab stress, or public/sandbox release.

Final host regression: `npm test` passed (exit 0), including enabled ASan/UBSan,
shell syntax and standalone-source checks. Optional source/hardware-dependent
cases retained their explicit skips. The earlier retry stopped at extension
fixture admission because two generated `__pycache__` files had polluted its
source directory. Only those bytecode files were removed; rerunning with
`PYTHONDONTWRITEBYTECODE=1` passed without relaxing admission or test timeouts.
The final log is `/srv/wpe-build/chromium-pen/logs/tabs-1.0.3-npm-test-final.log`.
The installed-launcher host checks also passed (13 cases), and the installed
Tabs helper passed 24 host cases. Orange was returned to the user after its
completed trial; no further device access was performed afterward.
