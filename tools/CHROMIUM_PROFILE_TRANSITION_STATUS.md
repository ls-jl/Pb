# Atomic Profile Selection And Single Pending Restart

## Reproduced Defects

The production-store sanitizer regression fails on the old SetActiveProfile:
a competing writer releases after 250ms, but selection fails immediately instead
of waiting. An open SELECT cursor was retained while SetGlobal tried to upgrade
the connection to a writer. SQLite documents the read/write-upgrade distinction
in its [transaction reference](https://www.sqlite.org/lang_transaction.html).

`profile-active-contention-baseline-20261015.log` retains the actual failed
production assertion. The fixed function validates the Profile and updates meta
with one INSERT/SELECT write statement. The normal busy timeout applies, the
existence test/update are atomic, and SQLite errors are no longer misreported
as a missing Profile. No schema or data-directory migration is involved.

That repair exposes a separate UI race. With engine 57be13fcf9b8 (SQL fix only),
two physical selections during a real writer lock both enqueue. The first is
LEFT/id 2, second RIGHT/id 3; after release the browser opens 3. The failed
`native-profile-transition-race-baseline-20261015-a` receipt records 0.867s for
the two taps, safely inside the normal two-second SQLite busy timeout.

## Pending Restart State

Profile selection/deletion, rotation 72 and GPU 73 now enter one pending restart
before asynchronous work. Further restart requests cannot enqueue. Relevant
rows, choices, toggles, address/toolbar and back controls are disabled until
exit or failure; panel dismissal and F9 cannot change the pending panel. The
existing dismiss shield stays active and webpage event targeting stays blocked:
the whole root is not disabled in a way that could expose the webpage behind it.

A failure clears pending state and rebuilds usable controls. Successful callbacks
still respect weak-window/exiting checks; Home remains a supervisor stop, not a
new browser launch. Guest is still an off-the-record BrowserContext, never a
disk-backed workaround for controlled-restart data loss.

## Actual ARM64 Evidence

First SKU/native, fresh 8450 data only:

- `native-profile-transition-fixed-20261015-a`: two taps in 0.829s retain first
  selection 2. A second owned lock deliberately lasts past busy timeout; after
  2.44s the browser is still ready in 2 and read-only SQL confirms metadata 2.
  Release/retry selects 3. Both helper processes finish by normal rollback;
  supervisor PID/birth/session remain unchanged. Ready 0.860s, orderly Home 0.572s.
- The lock helper only holds BEGIN IMMEDIATE/ROLLBACK. It publishes its actual
  PID atomically after acquiring the lock and is owned through a live foreground
  ADB child, executable and birth checks, with a ten-second last-resort deadline.
  Profiles are preseeded through the production store before launch; this is not
  Profile-creation UI evidence. No user DB is opened by this fixture.
- `profile-transition-profile-regression-20261015-a`: actual system keyboard
  creates a Chinese Profile; native Profile/Guest switches, deletion, Cookie,
  LocalStorage and IndexedDB isolation pass. Guest exit/reentry is empty; Home
  restores DEFAULT with its marker. Two read-only file audits find no Guest rows
  or site files, no deleted Profile directory, mode-0600 stores and encrypted
  persistent Cookie bytes. Both Home exits are orderly.
- `profile-transition-rotation-regression-20261015-a`: real menu/exit-72 path
  passes native/90/180/270 corner touches, failed-pair replay, owned-buffer color
  samples and circle aspect checks; returns native. This is not a performance
  or physical-panel tearing benchmark.
- `profile-transition-gpu-restart-regression-20261015-a`: real Appearance toggles
  off then auto, after the initial 31-second deadline, return CPU OFF then Mali
  under supervisor 3753 and the same session. GPU composition/WebGL and scoped
  GPU/Weston-only Mali mappings pass before/after. Gesture, control-center and
  final natural keyboard checks also pass. Its explicit gate-admission fixture
  manipulates only the test gate; that part is not separate firmware-visibility
  evidence. Ready 1.626s, orderly Home 0.834s are functional observations only.

Earlier transition baseline a/b failed collector process ownership/readiness,
not product assertions; c correctly acquired the lock but selections failed on
the read-to-write defect. These receipts remain failed, not relabelled. The
later SQL-only race baseline and final passing receipt are separate artifacts.

## Build And Artifacts

Local six-job/one-link builds, 20-patch replay, unique overlay, 11020-target
production dependency gate, full npm test and native ASan/UBSan pass. Host tests
exercise the actual store with competing connections, preserve WPE WAL sources,
check missing IDs and test lock-helper cleanup/data immutability. Every mode of
miniapp_session_trial now refuses existing test data; physical actions require
this SKU's exact
screen/touch configuration. Public CPU and private GPU packaging remain separate.
Startup uses native ELF supervisor/spawn, never run.sh.

- Final unstripped engine SHA256:
  `26531957af29517f8b75c9ee2a7878905db8024f70f647ce3445f5cc6652dd2d`.
- Stripped engine SHA256:
  `21b305b93900a26a603d07c9dfdef57ebb303bc95d0b6bf8edc9c682a2dba2b4`.
- CPU/GPU runtimes: `pen-cpu-m150-26531957af29-ba0caed1` /
  `pen-m150-26531957af29-8beb35f5`, 75/85 verified AArch64 ELFs.
- Race/retry AMR SHA256:
  `32ae0fe9e329e91321911358c5b034c1605ceecb93bccb031165faec84421acf`.
- Profile/Guest regression AMR SHA256:
  `cf79547de9fbd9a24bf6ecb61d5ff4b172b94fb3b090128c4a100e53724fb21d`.
- Rotation regression AMR SHA256:
  `7c1337191a9ef6ddb1d1a715d2c8c8db3bf472c6e45e8406d9937be48c994ff6`.
- GPU restart AMR SHA256:
  `a92d901ef6224b677b9523abd6ca90a917fa3f78b0dabb7c7f7b8b9dc44c990a`.

Private artifacts/receipts stay under `/srv/wpe-build/chromium-pen`. After each
trial, owned processes/plane/forwards/server/installations are removed and stock
MiniApp 1822/1316 remains running. GPU's unsigned-module taint 4096 is expected;
it is never manually cleared. Post-cleanup normal reboot/recovery restores stock
MiniApp 1821/1313 and taint zero. WPE/default data are not modified.

## Disk And Remaining Gates

Before building, 36 sealed historical stages are compared byte-for-byte with
their AMRs. Only identical assets/Falcon-assets copies are pruned, reclaiming
20702960578 logical bytes. Sources, AMRs, receipts, canonical runtimes, libraries
and rollback artifacts remain. The exact allowlist/hash receipt is
native-profile-transition-stage-prune-20261015.json; skipped count is zero.
Six stages produced in this batch undergo the same archive-byte verification;
their duplicate generated assets reclaim a further 2988580062 logical bytes.
profile-transition-current-stage-prune-20261015.json records their allowlist.

Guest site-data lifetime across rotation/GPU restarts is still unresolved; the
preference question is pending. File-publication failures after a DB selection,
Home during blocked transition, other SKU, arbitrary caret/composition, official
CPU/VPU, full performance and release/security/license gates are not accepted by
this batch. The complete adaptation goal remains active.

The later `CHROMIUM_PROFILE_HOME_SHUTDOWN_STATUS.md` reproduces and repairs the
blocked-Home timeout and records first-SKU held/released-writer evidence. It does
not close the unrelated Guest, firmware, performance or release gates above.

Source recheck, 2026-10-16: the pinned Chromium StoragePartitionConfig forces
off-the-record contexts to use in-memory partitions; process/context teardown
destroys their site data. The current Guest BrowserStore also deliberately skips
tab/settings writes, so those process-local values do not survive an engine
restart either. Merely changing the path cannot preserve this state, and making
Guest a normal disk-backed Profile would change its privacy semantics. No such
substitution has been made. The requested Guest lifetime boundary is awaiting
clarification; this remains separate from the completed persistent-Profile tests.
