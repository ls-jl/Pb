# Chromium Chrome And Settings Adaptation

This is the initial implementation snapshot. Later installed settings, request
language, zoom/font, desktop/mobile and GPU preference evidence is recorded in
`CHROMIUM_SETTINGS_PARITY_STATUS.md`; Profile, input and platform gates have
separate newer native-session reports. The outstanding list below is historical,
not a declaration that those later adaptations are absent.

## Implementation

The full adaptation goal remains active. This batch extends the independent
Views browser; it does not replace WPE or declare the final 8450 AMR ready.

- Toolbar has five native controls: back, forward, rounded numeric Tabs,
  reload/stop/new-tab/power and more/close. Missing power/more/count shapes are
  drawn in Skia; ordinary icons use Chromium Material vector assets.
- Tabs and overflow are mutually exclusive. Overflow occupies the right two
  thirds, with six cells/page: landscape 3x2, portrait 2x3. Horizontal dragging
  snaps in 120ms; rotation is the seventh item on page two. Native overlays block
  the WebView's Aura event target, not merely its painted region.
- Internal pages use full-width 48px rounded rows and a fixed 32px back/title
  bar. The bar requires its own compositor layer above the native WebView.
  Layer-backed custom grid contents must paint a real background or their
  otherwise-opaque layer appears black.
- Settings cover appearance, Web, startup/search, privacy, language and about.
  Theme/GPU/toolbar preferences are global; Web settings are Profile-owned.
  JavaScript, font size, autoplay and scroll animation use actual WebPreferences.
  Cookie policy updates real NetworkContexts/CookieManagers. Language updates
  Accept-Language and RendererPreferences. UA plus UA-CH and native engine zoom
  distinguish desktop requests/layout without changing DRM dimensions.
- Search templates require HTTPS and exactly one `%s`; queries are UTF-8 encoded.
  Address navigation has an allowlist; main navigation/redirect throttles reject
  unsupported schemes without logging authentication URLs. Trusted popups/links
  become logical tabs; foreground child WebContents are adopted, not hidden.
- History/bookmarks/Profile panels use the independent browser database.
  Dangerous deletion/cache/site operations have confirmation. Site/cache removal
  uses asynchronous BrowsingDataRemover results, scoped to the current context.
- Home/search/Profile name edits register a native TextInputClient with the same
  keyboard session machinery as web fields. Old editor targets are invalidated
  before views are rebuilt; there is no DOM value-setter injection.
- Fullscreen hides the toolbar and resizes content once. Automatic scroll hiding
  uses a quiet endpoint rather than resize on each input update.

## Supervisor And Data Ownership

`pen_state` is a small native atomic writer, not another browser. It only writes
approved files in a private owned directory, with fsync/rename and mode 0600.

Normal Content shutdown returns 72/73/74/75 for rotation/GPU/close/Profile.
The supervisor releases owned browser/compositor groups and GPU modules before
re-exec for 73/75, preserving its PID/birth identity and avoiding an old URL
override of restored tabs. Exit 74 publishes `user_shutdown`; 72 publishes
`rotation_change` for the future MiniApp display-resolver integration, without
implementing a second rotation algorithm in Chromium.

Guest selection is process/session-scoped and is cleared on a fresh supervisor
launch. Profile deletion selects DEFAULT and defers deleting the old independent
site-data directory until the previous session has exited. WPE data paths are
never deletion targets. GPU preference is mirrored to private `gpu-mode` before
the next WebKit-free Chromium startup.

## Evidence

- ARM64 build, no-test-dependency graph, source/overlay replay and static runtime
  ABI/closure checks passed (83 ELF files, including `pen_state`).
- `npm test` passed with production preference/search/exit ASan/UBSan tests.
- `test_supervisor_restart.py` executes the actual shell supervisor and native
  writer with **fake browser/compositor** processes: 73/75 retain one parent
  identity; 74 terminates owned children and publishes a private exit JSON.
  This is lifecycle protocol evidence, not Mali/Profile hardware acceptance.
- Connected ARM64 X7, native CPU trial `native-menus-20261015-c`: physical evdev
  taps opened overflow/settings, changed JS off/on, selected dark theme, then
  powered off. Page checks found `inputResult` undefined when JS was disabled
  and restored when enabled. SQLite retained JS=1 and global theme=dark.
  Exit JSON was `user_shutdown`, code 74. Retained DRM screenshots show the
  settings and native toolbar. MiniApp remained healthy; children/plane/forward/
  probe were released and no GPU module was loaded.
- Exact private runtime:
  `/srv/wpe-build/chromium-pen/runtimes/pen-m150-eb4357f47a76-1ddbd195`.
  Stripped engine:
  `2697686c7f4220b692424877eb481e21d16b97c39750f13c45b99ad3292d11b3`.
- Earlier trials a/b are failed trials, not accepted results. They exposed a
  black custom layer, a header hidden below WebView, and a collector probing CDP
  after power-off. Cleanup now restores MiniApp before optional DB assertions.

Raw device evidence stays under `/srv/wpe-build/chromium-pen/logs`, not in Git.

## Remaining Acceptance

- Physical Profile create/rename/switch/delete, Guest isolation and restart;
  CPU/GPU toggle/recovery, Cookie policy and asynchronous data-clear coverage.
- Language/HTTP headers/navigator language, mobile/desktop portrait layout,
  zoom/font/autoplay/popup/search behavior, and full menu paging on both SKUs.
- Continuous keyboard cancel/reopen/IME composition and managed-editor tests;
  known stale firmware UUID behavior is not claimed fixed by these UI changes.
- Auto-hide and fullscreen animation/performance; two-finger triple-tap is not
  connected yet. Its settings row is deliberately not shown as a nonfunctional
  switch until input integration is implemented.
- MiniApp engine selection, rotation 72 handoff, ready/status/generation,
  posix_spawn/broker, low-cost visibility arbitration and the final single-engine
  test AMR remain outstanding. Guest restart/transient-state behavior also needs
  explicit regression coverage.
- GPU/media/WebRTC/system-volume/performance matrices, second SKU and public
  licensing/security gates are still unaccepted. No Douyin or cloud-game test
  was performed in this batch.
