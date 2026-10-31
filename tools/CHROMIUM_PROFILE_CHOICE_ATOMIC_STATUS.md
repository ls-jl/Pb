# Atomic Profile Choice And Safe Deletion Intent

## Reproduction And Repair

The actual `profile-mode-publication-baseline-20261015-a` fails: making only
the fresh test application's legacy `profile-mode` path unwritable leaves the
database selected Profile 2 while the live UI remains Profile 1. The failed
receipt remains evidence, not a passing result.

`BrowserStore::SelectProfile` now commits active persistent ID and
`session_profile_mode` in one SQLite transaction. Guest preserves the last
persistent ID. The native supervisor reads both mode and GPU preference from
one database snapshot, checks SQLite types before text conversion, and never
uses the legacy Profile sidecar as authority. Ordinary launches resume the last
persistent Profile; explicit controlled resumes can retain Guest mode.

Deletion atomically commits fallback selection, persistent mode and a versioned
`v1:<target>:<default>` intent. Startup only executes a valid committed intent
under its actual default fallback. Old numeric markers cannot prove that the
old selection completed; they are retained and logged without deleting data.
Malformed intents fail closed. There is no schema or WPE data-directory change.

This preserves Guest selection, not Guest site data across full engine restarts.
Guest remains a real off-the-record BrowserContext, not a disk-backed substitute.

## Tests And ARM64 Evidence

- Production-store ASan/UBSan tests inject a failing second SQL write and verify
  complete rollback for persistent choice, Guest and deletion. Parser coverage
  includes canonical IDs, overflow, malformed and legacy intents.
- Native supervisor sanitizer tests cover stale/conflicting sidecars, ordinary
  versus controlled Guest resume, absent metadata and invalid TEXT/BLOB values.
- `profile-choice-atomic-fixed-20261015-a`: ignored legacy directory, retained
  legacy deletion target, successful selection, injected SQL failure/rollback
  and release/retry all pass. Ready 0.869s; orderly Home 0.570s.
- `profile-choice-profile-regression-20261015-a`: natural system keyboard,
  Chinese Profile creation, Profile/Guest switching, valid deletion and
  Cookie/LocalStorage/IndexedDB isolation pass. Guest reentry is empty; Home
  restores the persistent marker. Two file audits find no Guest site files,
  deleted Profile directory or plaintext persistent Cookie value.
- `profile-choice-migration-regression-20261015-c`: both fresh sessions retain
  eight tabs, 711 original history entries, 14 settings and inactive navigation
  stacks. The source has no bookmarks to test. Original DB and WAL hashes are
  unchanged; only the missing persistent session-mode metadata may be added.
  Ready 1.079/1.096s; orderly Home 1.169/1.006s.
- `profile-choice-gpu-restart-regression-20261015-a`: real Appearance off/auto
  restarts select CPU OFF then Mali under supervisor 1366 and the same session.
  Composition, WebGL and GPU/Weston-only Mali mappings pass before/after.
  Touch, gesture and final natural keyboard checks pass. The explicit test-gate
  manipulation is not independent firmware foreground-visibility evidence.
  Ready 1.976s; orderly Home 0.968s are functional observations, not benchmarks.

Migration attempt a stopped on an overly restrictive collector assertion;
attempt b accepted stale ready/session files on round two. Neither is called a
full pass. The collector now requires a new presented session, complete scoped
identity and a matching live executable/birth. Production status already checks
session ownership. Full `npm test`, launcher checks, patch/overlay replay,
production dependency audit and ARM64 ABI/closure checks pass.

## Build And Delivery

Local build uses six jobs and one link. The 20 engine patches are unchanged;
the production embedder overlay is the single editable source. Two initial
builds rejected unsafe raw-buffer parsing; a bounded GLib parser passes without
warning suppression. Failed builds were not accepted as runtime inputs.

- Unstripped engine SHA256:
  `5964dff071074cd683d0d4b9673b175ddfddc94ec32aca80093cbe4a006bb833`.
- Stripped engine SHA256:
  `3b3cd735d3151cb42eed183475a8d365c91a99e5bdb76f8b9e5e2c8ef6d20d98`.
- CPU runtime: `pen-cpu-m150-5964dff07107-8c34feec`, 75 checked AArch64 ELFs.
- Private GPU runtime: `pen-m150-5964dff07107-eb9ee17f`, 85 checked ELFs.
- Shared normal/fault/Profile AMR SHA256:
  `7a9b3208bfec9081c4e9d3a1fd0dabb8dc8fc92e4f2e2168898d5a15e2f41206`.
- Migration AMR SHA256:
  `e94082f915f723de2059494853c03be5d1b14c3181b4ac1c0721a17f2d6ae686`.
- GPU restart AMR SHA256:
  `40c812c1af3d2e1c4b787fba3abb8d00ef8eef87152caf46b278cffd626d6d2e`.

Receipts and private artifacts remain under `/srv/wpe-build/chromium-pen`.
Startup remains JSAPI posix_spawn -> native browser-spawn -> native
browser-supervisor -> cooperative Weston/Pen Browser, never run.sh.

## Boundaries

Only the first ARM64 SKU was tested using fresh reserved app 8450. WPE 8449,
its package and user data remain untouched. Trials release processes, plane 75,
forwards, fixture servers, test installation and owned GPU modules. Unsigned
module taint 4096 persists after unload; normal recovery reboot is recorded
separately rather than claiming runtime unload clears it.
The recovery receipt confirms stock MiniApp 1823/birth 1312, a different boot ID,
taint zero, no browser children/modules, no test installation and an unused
plane 75 after normal reboot. The original stock process did not survive reboot.

Eight generated asset trees from four sealed stages are compared byte-for-byte
with their hash-verified AMRs before removal, reclaiming 2023255646 logical
bytes. The explicit allowlist is in `profile-choice-stage-prune-20261015.json`.
AMRs, receipts, source staging, libraries and canonical runtimes remain intact.

Guest site-data lifetime through controlled restarts, second SKU/textarea
firmware, arbitrary caret/composition, power-loss durability, Home during a
blocked transition, full performance/media and public security/licensing gates
remain open. This batch does not complete the full adaptation goal.
