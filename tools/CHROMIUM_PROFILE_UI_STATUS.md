# Integrated Profile And Guest Data Evidence

The subsequent `CHROMIUM_EXTENDED_PRIVACY_STATUS.md` adds actual secure-loopback
third-party Cookie read/write/request controls, Service Worker/CacheStorage
isolation and current-Profile clearing. Its first-SKU CPU scope does not promote
the other firmware, GPU, orientation or release gates in this record.

## Actual Scope

2026-10-15, first ARM64 SKU only: `MEB0400008900794`, native 960x266 orientation,
CPU renderer, appId 8450 and the actual global system keyboard. Native Views
buttons, list scrolling and confirmation controls are physically activated.
CDP reads fixture state and navigates controlled URLs; it does not fake native
Profile choices, write cookies, set DOM text or claim address-bar coverage.

`native-profile-matrix-20261015-b/receipt.json` under the private log root proves:

1. DEFAULT writes its own `base` marker by a trusted button click into persistent
   Cookie, LocalStorage and IndexedDB.
2. Native New Profile opens the system keyboard. Physical pinyin/selection and
   confirm create `你好`; the retained Profiles capture renders real Chinese
   glyphs. Selecting its row triggers controlled code 75 restart.
3. The new Profile starts empty, writes `named`, and retains it when selected
   again. DEFAULT continues to contain only its own `base` values.
4. Guest starts empty, accepts temporary `guest` values, and starts empty after
   leaving/re-entering. It does not change the last persistent Profile.
5. Manage Active and confirmation delete only the Profile created by this suite,
   after switching/restarting into DEFAULT. Its site-data directory is removed;
   DEFAULT still retains its data.
6. The suite then exits Home from Guest. A fresh native browser session restores
   DEFAULT, not Guest, with Cookie/LocalStorage/IndexedDB `base` intact.

All seven Profile/Guest transitions retain supervisor PID birth and host session;
Home creates a new session as expected. This is not all settings/history/
bookmarks/migration acceptance.

## Offline File Audit

Both Home exits stop all browser children before read-only SQLite inspection:

- One remaining DEFAULT Profile; active persistent ID 1. Deleted test ID 2 and
  its directory are absent.
- No Guest tabs/history/bookmark rows or persistent site-data files.
- Browser database, Cookie key and Cookie database have mode 0600.
- The synthetic Cookie has zero plaintext bytes and 67 encrypted bytes. This
  verifies the real persisted CookieJar, not just a JS cache or key-file test.

The collector now refuses any pre-existing Chromium test-data directory or link
before install/start/cleanup. Its actual preflight is tested through a fake
read-only ADB boundary. Physical coordinates are explicitly first-SKU-only and
refuse other screen/touch configurations. No foreign test app is replaced.

## Artifacts And Cleanup

Runtime unchanged: `pen-m150-231546dbaf86-d7f2115b`.
Archive `miniapp-jp_c_5xn/8001779591038450.1_0_0.amr`, SHA256
`9305bab330afdf6fec2d7072333375cd6d67187c9721ff667242d45eca4718d6`.
Original trial `-a` passed UI/state assertions; strengthened `-b` retains each
observed marker plus file audits. The subsequent broader-directory preflight
guard has a host rejection test, not a different device artifact claim.

Use `miniapp_session_trial.py --touch-actions --profile-actions --rounds 2
--media-fixture-directory <curated-directory>` with the matching package URL
`/data-seat.html?marker=base` and fresh private output. The server exposes only
this fixture. Markers use a dedicated namespace; no diagnostic page is packaged.

Presentation samples 0.931/0.934s, Home cleanup including audit 0.901/0.888s are
functional observations, not performance matrix results. MiniApp 1831/birth 1316
stays running/unpaused; all owned children, plane, forwards, server, transfer
files and test installation are cleaned up. No GPU module is loaded, taint zero.
Only fresh suite-owned 8450 data is removed by test uninstall; WPE app/data are
not installed over, deleted or modified.

Full `npm test`, existing native ASan/UBSan, server routes/shutdown, actual
preflight rejection, Python syntax and diff checks pass. No new engine/JSAPI
compilation is claimed for a collector/fixture-only batch.

## Missing Migration Entry And Other Gates

The backend accepts `--pen-import-wpe-db` and its SQLite backup/import has real
host sanitizer/WAL tests, but the integrated supervisor/JSAPI/MiniApp start chain
does **not** yet supply that path. The current device has a legacy WPE database
at its installed 8449 data path (read-only existence check only). This matrix
does not migrate it or prove users' WPE data appear in Chromium. The next batch
must wire a scoped, read-only source path and verify the fork without modifying
the source or silently reusing existing Chromium state.

Profile rename, Cookie policies, per-Profile clearing/history/bookmarks/settings,
eight-Profile limits, Service Worker/cache isolation, other directions/SKU,
package upgrades and full migration/performance remain unaccepted. Development
no-sandbox/private-media licensing gates and the full adaptation goal stay open.
