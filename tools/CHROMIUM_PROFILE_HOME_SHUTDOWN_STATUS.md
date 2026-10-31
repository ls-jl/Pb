# Home During A Blocked Profile Transition

## Reproduction

Baseline: `c6f09d9`, stripped engine
`09abdb8517887aabaf6c24635b8913b88be321c7b529adb0a025e2eebc47231d`.
This is independent of the earlier 600-second lifetime repair.

The sequenced database worker could wait two seconds in SelectProfile, then
another two seconds in the final SaveSession. Window's two-second shutdown timer
quit the UI loop, but BLOCK_SHUTDOWN work still held the process. The supervisor's
three-second grace then escalated termination.

- The actual production-store ASan/UBSan baseline measured 3.955s for those two
  operations under a competing writer and failed the shutdown bound.
- `profile-home-held-baseline-20261016-a` physically selected LEFT under an owned
  BEGIN IMMEDIATE lock, then invoked Home. Logs show save failure and subsequent
  supervisor timeout: `143/host_stop/shutdown=timeout`, not orderly shutdown.
- The failed baseline still proved no stale restart, retained DEFAULT and its
  tab, a healthy database and final resource cleanup. It is not a passing result.

## Repair

BrowserStore::BeginShutdown is the only cross-sequence store operation. It sets
one atomic monotonic deadline without touching SQLite from the UI thread.
Duplicate calls cannot extend it. The busy handler retains ordinary two-second
lock tolerance; during shutdown, pending operations and final save share a 1.5s
cutoff. The remaining 0.5s is reserved for the database barrier and storage
callbacks before Window's existing 2s timer. Supervisor grace remains 3s.

An unreleased writer produces SQLITE_BUSY and explicit exit 76, not a claimed
successful save. Transactions roll back normally; no WAL deletion, database
replacement, schema change, forced checkpoint or synchronous UI database access
is introduced. Early release permits both writes to finish. Existing exiting/
weak-window guards discard late replies. Rendering, media and user paths are
unchanged; startup remains native supervisor/spawn, never run.sh.

## Verification

Real production-store ASan/UBSan tests:

| Case | Result |
| --- | --- |
| Lock retained; repeated stop at +500ms | Both writes fail after 1.501s; original Profile/tab preserved |
| Lock released early | Both writes succeed in 0.177s; final title/choice persist |
| Ordinary lock released after 1.7s | Both writes succeed in 1.707s; shutdown limit does not apply |

First ARM64 SKU, native 960x266, fresh reserved app8450 data:

- Held writer: Home 1.818s, `76/crash/shutdown=exited_with_error`. No escalation,
  stale restart or changed session. Profile 1/tab remain; quick_check is `ok`.
- Released writer: Home 0.517s, `143/host_stop/shutdown=orderly`. Profile 2 commits,
  but its late callback does not restart after Home; Profile 1's session is saved.
- Ordinary Profile race/timeout/retry passes, including first-selection ownership
  and failure recovery; final Home is orderly in 0.583s.
- Appearance GPU off/auto restarts retain supervisor 2707 and the same session,
  actually select CPU OFF then Mali, and retain WebGL/scoped GPU/Weston-only
  mappings. Touch, gestures, control-center recovery and natural global keyboard
  still pass. Final Home is orderly in 0.814s; this is not a media/performance test.

Use `profile_home.home_seconds`: general `home_cleanup_seconds` includes menus,
helper-lock setup and database audit in this mode, not just Home latency.

Private evidence: `profile-home-budget-{red,green,final}-20261016.log`,
`profile-home-device-20261016.json` and referenced trial receipts/native logs,
under `/srv/wpe-build/chromium-pen/logs`.

## Build And Boundaries

Unstripped engine SHA256:
`445e453b72f433a0b6e94c0f0ccc4fa7e62dd688b3b64bbc4a35cbd426299e19`.
Stripped SHA256:
`479cf3cc275d5a08833f5c40ea71f609092b928913179aa22f961aaef539d60a`.
`profile-home-build-20261016.json` binds both AMRs, manifests and engine hashes.
Jobs6/link1, 25 patches, unique overlay and 11023 production dependency targets
remain. Native owner, graphics backend, GPU/MPP libraries and JSAPI are unchanged.
Both runtime variants undergo ARM64 ABI/closure/archive checks.

Full `npm test` passes twice, including production-store ASan/UBSan and the actual
collector's existing-data protection for both Home modes. `npm run check` exits
zero with the existing optional-cnpm recommendation. Trial cleanup releases all
owned children/plane, forward/server/IPC, test installation and loaded modules
before normal GPU-taint recovery; `profile-home-recovery-20261016.json` verifies
taint zero and stock MiniApp afterward. No cloud-game or Douyin time is used.

Twelve generated staging trees are byte/hash-checked against preserved sealed
AMRs before deletion, reclaiming 1596477428 logical bytes; no mismatches are
skipped. `profile-home-stage-prune-20261016.json` records the allowlist. Both old
rollback runtimes and new canonical runtimes, all AMRs, receipts and source remain.

This does not prove power-loss/disk-error durability, arbitrary SQLite execution
cancellation, Guest storage across engine restarts, another SKU/textarea firmware
or remaining performance/security/license gates. WPE remains default; only fresh
test data is locked/removed. The full adaptation goal stays active.
