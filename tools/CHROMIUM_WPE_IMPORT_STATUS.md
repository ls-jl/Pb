# Historical Chromium Import And Storage Safety Evidence

## Retired Feature Boundary, 2026-10-31

Standalone Chromium no longer provides WPE data discovery/import. This record
is retained for its historical storage-safety, initialization, Tabs and lifecycle
evidence, not as startup instructions or a migration requirement. Original
hashes/results below apply only to their recorded artifacts. The source cleanup
does not rebuild those artifacts or establish new hardware acceptance. See
[standalone provenance](REPOSITORY_SNAPSHOT.md).

## Historical Scope

The 2026-10-15 integration discovered the sibling app's database only for an
absent independent Chromium database. BrowserStore used a read-only SQLite
backup, validated/fsynced a private stage, and published without overwriting.
Existing Chromium state won; invalid sources failed closed. Cookies/site
storage were not imported or removed. This behavior is retired, not optional
in current standalone packages.

## Verified Evidence, 2026-10-15

- Production supervisor ASan/UBSan tests execute discovery and child arguments:
  initial import across 73/75, existing destination, absent source, source link,
  invalid mode/workdir and explicit opt-out.
- Production BrowserStore tests cover live WPE WAL, profiles, tabs/navigation,
  history/bookmarks/settings, private permissions, BUSY and invalid-source refusal.
- ARM64 metadata-only probe used the actual installed WPE database on the first
  SKU, then reopened the independent copy. All rows in profiles, settings, tabs,
  navigation, visits, bookmarks and meta matched (except the intentional engine
  marker). Result: 1 profile, 8 tabs, 65 back/3 forward entries, 14 active settings,
  711 history entries, 0 bookmarks. No URLs, names or content were logged.
- Original database SHA256 remained
  `55562b1168d824db0c2e25dff0b5dca275b92d19b2b52a6e99da06e3a7300ee7`;
  WAL remained
  `9bf5f67d87d1139f7418d521055cb0963fab4e730897024b545093b5180daaaa`.
  Read-only SQLite may update SHM read marks; no claim of byte-identical SHM.
- Private evidence: `/srv/wpe-build/chromium-pen/logs/native-wpe-migration-20261015-a`.
  Probe and copy were removed, no WebContents/site data created, no modules loaded;
  MiniApp PID 1831/birth 1316 remained running.

## Build And Limits

Native runtime: `pen-m150-231546dbaf86-814301e9`, unchanged engine SHA256
`231546dbaf8634bba742430fef5a04ac4003446f3bcb183a5fc57148dbe59f64`.
New JSAPI SHA256:
`2663b9f65bc6055a895cddafb570c6e39e131a86d0427710fad774d8dfeca341`.
Runtime validates 85 AArch64 ELFs, ABI and dependency closure. No run.sh or second
engine was introduced; original WPE outputs remain unchanged.

The new import-disabled package (`miniapp-g2m1tcmd`, SHA256
`007f8b1ada21f77a7ee307aa0c0d6fa27d320369620cf40fb8d85efaab4ebfa9`)
passed two first-SKU native CPU startup/Home rounds: ready 0.848/0.928 seconds,
Home cleanup 0.590/0.561 seconds. Evidence:
`/srv/wpe-build/chromium-pen/logs/native-import-wiring-lifecycle-20261015-a`.
It was uninstalled after owned children/plane cleanup; MiniApp remained unpaused,
kernel taint 0, no owned modules or forwards. This is lifecycle evidence, not an
integrated import trial or a comparative performance benchmark.

`npm test`, production probe ASan/UBSan, JSAPI provenance and runtime checks pass.
`npm run check` exits 0 but reports the CLI's recommendation to install global cnpm;
that recommendation was not treated as a clean environment check or used to alter
the existing host Node installation.

## Installed Import And UI, 2026-10-15

The first installed-import attempt failed (`native-first-import-ui-20261015-a`):
Chromium's SQLite defaults to EXCLUSIVE locking, unlike the system SQLite used
by the earlier standalone probe. Reading the external WPE WAL failed, and the old
version check masked the read error as `unsupported_schema`. No empty replacement
database was created, and the original DB/WAL remained unchanged.

BrowserStore now explicitly uses NORMAL locking for the read-only external source
and its independent destination. Version-read failures preserve their SQLite
error code. Host ASan/UBSan tests install an auto-extension that sets EXCLUSIVE
on every connection, reproducing the production default while the live WPE
fixture remains a separate NORMAL writer. The BUSY blocker uses NORMAL explicitly.

Window startup restores entries without fetching the old active URL when an
explicit destination is supplied. The pinned NavigationController implementation
only installs entries in Restore/FinishRestore; LoadIfNecessary is the separate
fetch operation. MainParts then loads the requested local fixture. Ordinary
startup and tab switching still load their restored entries.

The installed package passed two import/Home/re-entry rounds on the first SKU
(`native-first-import-ui-20261015-b`, then strengthened receipt `-d`). Native session and actual Tabs menu both
contained 8 tabs, with logical ID 35 still selected. Screenshots show the half-width
menu, centered selected row, count button and disabled new-tab action at capacity.
Read-only post-Home audits proved:

- Profile rows, all 14 settings, global meta and bookmarks preserved.
- 711 existing history rows retained; normal local test navigation adds its own visit.
- All inactive URLs/titles/navigation stacks identical after normalizing database
  row IDs; active original back stack retained. The active tab intentionally commits
  the local test URL, not a saved user page.
- Original database and WAL SHA256 remained the values recorded above.
- The real browser command line contains the import source only in round 0;
  round 1 restores the independent database without reimporting. Child roles are
  classified with the shared GPU-scope reader, including flattened process titles.
  An intermediate collector assertion (`-c`) misclassified those titles as extra
  browsers; its failed receipt and cleanup evidence are retained, not counted as
  a browser failure or acceptance sample.
- MiniApp PID 1831/birth 1316 stayed unpaused; owned children, plane, forwarding,
  HTTP server, modules and test installation were cleaned up; kernel taint 0.

Current engine SHA256:
`2a43fbc5565c9e196059bbfe65d3fe84cfe1089b9be640cef75480bea25a8a45`.
Runtime `pen-m150-2a43fbc5565c-814301e9`; package `miniapp-u22_rd56`, SHA256
`d021096c3a563606a11b185144e70b6c5e86ae70892b4b7fa2cbd8e0935d1adf`.
The build uses jobs 6/link 1, verified 18 engine patches, unique embedder overlay,
11020 production dependency targets and 85 AArch64 runtime ELFs/ABI/closure.
`npm test` passes; the failed attempt and successful evidence remain private.

The historical dedicated migration collector required fresh test data, an
explicit local page and a bounded owned fixture server, preserving source hashes
even after a failed assertion. Audits rejected lost history, settings, tabs,
navigation or bookmarks without printing private values. This is evidence of
that retired collector, not a command to run against the standalone package.

Package-upgrade persistence, second SKU, actual behavior of every imported setting
and full browser adaptation/performance remain unaccepted. In particular, audit
the accepted numeric serialization of WPE settings (e.g. g_ascii_dtostr zoom values)
and global GPU preference versus native supervisor sidecars before claiming all
settings behave identically. Cookie/site data intentionally start fresh in Chromium.
This private package still does not pass public licensing or sandbox gates.

## Missing Database With Orphaned Data, 2026-10-16

A host regression reproduced an unsafe first-start path: after the Chromium main
database disappeared, Open created a new DEFAULT even when its Profile directory
still existed. Reusing numeric IDs could attach an old site's storage to that new
identity. Orphaned WAL/SHM also must not be adopted into a new database.

Before creating or importing a missing main database, BrowserStore now checks
`profiles`, `browser.sqlite3-wal`, `browser.sqlite3-shm` and
`browser.sqlite3.migration` with `lstat`. Any existing entry, including an empty
directory or dangling symlink, causes `orphaned_state` / `SQLITE_CANTOPEN`.
Other stat errors fail closed. No orphan is opened, deleted or renamed; only the
normal private session lock may be created. Recovery requires explicit inspection,
not automatic data deletion or reassignment. An existing healthy database still
opens normally with its Profile storage and does not reimport WPE.

The regression uses the real production BrowserStore, a separate live-WAL WPE
fixture and SQLite's production EXCLUSIVE-default emulation. It verifies fresh
and import attempts, sentinel bytes, missing main DB, dangling links and healthy
reopen behavior. The original failure and all later test attempts remain in
private `orphan-store-*-20261016*.log` receipts. The final targeted ASan/UBSan
test and complete `npm test` pass. `npm run check` exits 0 with the existing
cnpm recommendation and Node deprecation warnings. At that source-only checkpoint
no ARM64 engine/package had been assigned; the subsequent build is recorded below.
Existing e5b0/1242 binary receipts do not certify this fix. Device testing is paused while the user
prepares another ARM64 input-method firmware/model.

## Atomic First Initialization And Publication, 2026-10-16

A second production-code regression proved that a denied CREATE statement left
the canonical empty/partial database behind. Restart then refused its version-zero
schema. Fresh initialization now uses an exclusive, private
`browser.sqlite3.initializing-XXXXXX` stage. It completes the schema transaction,
validates the database, closes SQLite and fsyncs the stage before publication.
The parent directory must sync before Open reports success. Failed stages remain
inspectable and are never reused as trusted data; a retry uses a new private name.
Eight retained initialization stages block further creation pending inspection,
so repeated failures do not allocate stages indefinitely. Existing corrupt or
empty canonical databases still fail closed and are not silently replaced.

Both fresh creation and WPE metadata import publish using Linux
`renameat2(RENAME_NOREPLACE)`. This prevents overwriting a competing file or
symlink and removes the old link/unlink crash window that could leave the
canonical database with two links. Unsupported kernel/filesystem operations fail
closed rather than selecting an overwriting fallback. No existing WPE/Chromium
database, CookieKey, WAL or SHM is renamed or deleted for recovery.

The new bootstrap test executes BrowserStore itself under ASan/UBSan with SQLite
authorizer faults and the production EXCLUSIVE-default emulation. It covers
schema denial, process `_exit` during schema creation and a fresh-process retry,
fresh/import destination collisions and links, private single-link files, retained
stages, their limit and preservation of legacy empty databases. Linker-injected
`fsync` EIO exercises the actual file and directory publication-sync failure
branches. The separate live-WAL import regression still checks original DB/WAL
hashes. These are process/IO-fault tests, not physical power-loss or storage-device
fault certification. Initial red and C++17 compatibility failure receipts are
retained under private `store-bootstrap-*-20261016.log` paths.

The combined orphan/atomic candidate builds with jobs 6/link 1, verifies all
26 engine patches and 11023 production dependency targets, and passes the complete
`npm test` after fixing a C++17 diagnostic-target compatibility issue. Unstripped
engine SHA256 is
`741fc1223314b9b636849b4e386d8e53b66bf388c16d864b47da8d9621f44b27`.
Versioned runtimes `pen-cpu-m150-741fc1223314-23a6c668` and
`pen-m150-741fc1223314-7aa53218` validate 77/85 AArch64 ELFs, ABI, dependency
closure, manifest and exact overlay/patch inputs. This does not certify physical
power-loss durability, the new device filesystem or any current-engine hardware
performance/IME/media result. WPE, earlier verified packages and user data remain
untouched; no ADB command ran during this host-only batch.
