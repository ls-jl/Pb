# GPU Process-Group Retirement

2026-10-30. This fixes native userspace supervision, not the Mali KO or Chromium
renderer. New-runtime device and sustained-load gates now pass; the
[stock GPU report](CHROMIUM_STOCK_GPU_LOAD_STATUS.md) records final qualification.

## Observed Failure

Orange `normal-orange-coherent-frames-20261030-b` verifies six coherent captured
frames in each of four directions, but its final rotate-to-native fails. The
supervisor reports compositor `gone=0`, asks the GPU worker to retain ownership
and exits93. Modules remain loaded and the original receipt correctly keeps
`outcome=failed, restored=false`. Its SHA256 is
`a8eb2cac2d04073eb45277ceb142438fce9359eea3812a67ab5461b4241d7eed`.

The old scanner reads every visible `/proc/PID/stat`. A proc-stat FD can return
ESRCH after its task exits/reaps. Repeated scans can therefore replace an earlier
complete empty-group observation with an unrelated task's disappearing-file
error. A whole-production-source harness reproduces this failure mechanism,
including a real Linux proc-stat FD. The historical Orange errno was not logged;
its exact cause remains inference, not a proved kernel/GPU fault.

The owner copy also previously ignored several read/parse/directory errors,
which could incorrectly treat unknown membership as an empty group.

## Fix And Safety Boundary

- Query `getpgid()` first; only tasks proved outside the owned group skip stat
  reads. Legitimate kernel-thread PGID0 is not an unknown query.
- Retry EINTR, distinguish known ESRCH disappearance and capture read errno
  before close. Other membership, own-stat, parsing, close and directory errors
  remain busy; live R/D/T members still block release.
- Reuse the complete empty-group result instead of redundant final scans.
  TERM5s/KILL2s deadlines and exact leader wait/reap checks remain unchanged.
- Publish bounded failure context (`group/pid/stage/errno/count`), not per-frame
  logs. No forced module unload or larger observation timeout is introduced.
- Correct the PM test's old fault injection: a real pinned own zombie leader's
  EIO/malformed stat must block. A second real group demonstrates no poisoned
  nonmember stat is read. Both leaders are actually reaped.

Host ASan/UBSan passes the complete production-source group harness, existing
finish/default supervisor/native-owner/removal tests and full PM supervisor
suite. The group harness reports24 Python tests, three owner-inapplicable skips,
with no expectedFailure markers. Its log SHA256 is
`e1741116e3e7529f6cfef69adc21dd4091c32142d8f0ca058f9899503fd81046`.
Independent read-only review finds no confirmed new defect; this is not hardware
acceptance. Unknown groups/probes are still not declared returned on timeout.

## Separate Field Reconciliation

After the failed trial, original consumers, supervisor and worker are absent.
Same-boot journal/inode/build-note checks prove the retained three-module cohort
belongs to that trial; borrowed/uncertain are0 and operation is-1. GPU runtime PM
is suspended, context list has only defaults, GPU memory and kbase references
are0, and owned DRM plane75 is disabled.

A closed one-time operator holds both original locks and rechecks these facts,
then performs ordinary reverse-order `rmmod`. A detached tracked job actually
returns0 and exits; no timeout or force flag substitutes for return. The original
journal is archived verbatim, never rewritten to complete. Supplemental receipt
`orange-retained-reconcile-apply-20261030-a.json` has SHA256
`c1c3bdb2e6b8afb207e5485ecddd935cb4668180788e2ab97969ced8d9ca1e2f`.

Modules/node/platform disappear, rail users return to4, DT remains disabled,
boot and taint stay unchanged. MiniApp1903 and the unrelated pre-existing
penchat1989 retain their original birth/executable. No other app is killed or
blamed, no reboot/flash occurs. The fresh8450 test package is then removed with
the framework uninstaller. The original failed receipt remains unchanged.

## New Artifact

`/srv/wpe-build/chromium-pen/runtimes/pen-m150-e6fc82ad5800-a4b0f7f6a9c1d051`
contains the rebuilt supervisor/owner. Chromium, Weston, licensed Mali, paired
normalf7 KO and full MPP encoder/decoder inputs are unchanged. Read-only runtime
verification checks88 ARM64 ELF and the dependency/ABI/manifest bindings.

Sealed frame/soak/physical packages are copied, not moved, into
`/home/ls-jl/dictpen/chromium-artifact-archives/gpu-qualification-20261030-census-fixed/`.
Directories are0700, files0600; the build disk keeps its20GiB reserve and the
delivery filesystem retains more than5GiB. Complete hashes and source/export
bindings are in `gpu-census-fixed-delivery-20261030-a.json` under private logs.
No WPE/user data is migrated or deleted.

## Automatic Requalification

Orange `normal-orange-coherent-frames-20261030-c` uses the new owner/supervisor
and passes all four directions, six coherent framebuffer samples per direction,
real next-RAF WebGL2 readback, scoped driver maps and the final native restart.
Each diagnostic takes56.28-57.26 seconds. Automatic Home returns all owned
modules/node/platform, rail users4, disabled DT and the original boot/taint.
No reconciliation operator is used in this passing run. Its receipt SHA256 is
`ae74a7565c42fa0b319ebf63d4d40a63df5f5ecb0468c3e315d15e7718ea1e28`.
This samples frame consistency, not physical scanline atomicity.

Y02 `normal-y02-gpu-soak-20261030-b` uses the same new ordinary runtime and
completes fifteen one-minute GPU windows plus four-direction checks and orderly
Home. All five core process identities remain stable during the load; released
FD/named-DMA-BUF descriptor counts do not grow. Orange independently passes the
same15-window gate in `normal-orange-gpu-soak-20261030-a`,900.144 seconds,
receipt SHA256 `19939670b90d9f28593ef7aa6cec3240908e2314d4c5d7049ed7c864d4213340`.
Its four-direction checks and automatic Home return also pass. The runtime's
engine and paired KO bytes are unchanged. Final frozen `npm test` also passes;
its21 controlled source inputs are unchanged before/after the run. The
stock report binds its log, final census and canonical archive hashes.

The old sealed diagnostic owner is deliberately rejected against the changed
live compiled source. Historical artifact unit tests reconstruct hash-verified,
read-only source data from pinned Git blobs; they neither execute old Python
nor authorize that owner for current deployment. Independent live rejection,
malformed/missing explicit inputs and normal/diagnostic separation tests remain.
