# One-Shot Mali Init-Failure Diagnostic

2026-10-29, parent `470195f`. This adds the controlled fault source boundary
required after [read-only reset status](CHROMIUM_GPU_RESET_STATUS.md). It is
not installed, linked into a KO, admitted by the supervisor or hardware-tested.

## Separate Diagnostic Profile

Patch0040 and `g17-reset-fault` extend the unchanged39-patch status target.
Only this explicit profile defines `PEN_GPU_STOCK_RESET_FAULT`. Compilation
requires JM, debugfs and the status profile; the production `g17-reset-refs`
cohort, source kit, runtime and native admission are not relabeled or replaced.

Root-only debugfs `mali0/reset_fault` uses protected attributes, mode0600 and a
`CAP_SYS_ADMIN` check. Writing exactly1 requests the diagnostic reset. Other
commands, concurrent resets, existing PM errors, module-going and an already
used quota are rejected without arming or stealing another reset. Preparation
and arming occur under `hwaccess_lock`; dispatch and terminal waiting occur
after releasing it. APIs are internal to the module, not exported for callers
with guessed device pointers.

The real `kbase_pm_init_hw()` consumes the arm only when the reset is HAPPENING,
then returns synthetic `-EIO` before power/clock/register initialization. The
real reset worker handles that error through its existing failure/quiescence,
counter/context/PM/devfreq drain and retirement paths. This does not simulate
every hardware fault or force a physical GPU hang. There is no global allocator
failure, clock/voltage cut, MMIO fault injection or userspace kill pretending
to be kernel recovery.

The per-device atomic state is appended after existing fields:

| `reset_fault` value | Meaning |
| --- | --- |
| 0 | No diagnostic request. |
| 1 | Prepared/armed, not yet consumed. |
| 2 | Synthetic init failure consumed once. |
| 3 | Unconsumed request sealed after an early failure or skipped reset. |

The quota never returns to0 until a new driver instance is initialized. An
error returned from the write is expected, not proof of retirement. Separately
observe `reset_status`:2 retains owners,3 publishes retirement. Neither file
authorizes unloading or proves client/worker completion; actual child closure,
owned removal and resource ACKs remain necessary. Open/read/close each
observation; these files are not subscriptions.

The request quota is bounded. Kernel waits/joins are not promised a hard
execution deadline, and observation timeouts must never be treated as DMA or
module release. Retained/blocked operations remain observable unfinished work.

## Discovered Arm-Lifetime Failure

The first source candidate left state1 behind when reset failed before init or
was skipped because the device was suspended. That could inject into a later
unrelated reset. The stricter source test reproduces the early-counter-error
case in `reset-fault-cancel-before-20261029.err`; the initial ARM64 aggregate
is retained at `compile-only-a_3dyzn4`, never loaded.

The final candidate closes1->3 before publishing FAILED or the skipped reset's
idle state. It preserves2 after actual consumption. Negative source controls
remove each cancellation separately and must fail, including the suspended
case; the native verifier rejects the initial compiled unsafe candidate.
This was a diagnostic-development defect, not a claim about the deployed38-
patch browser driver.

## Actual Source And Native Evidence

`test_g17_reset_fault.py` stages the clean pinned non-Android source and actual
patches. Under ASan/UBSan it executes the real request, consume, debugfs
callbacks, reset worker, fatal coordinator and PM return with kernel/hardware
services mocked. A second boundary executes the full real init-hardware method
rather than the worker's hardware spy.

- 15 pipeline cases cover permission/command rejection, busy/module-going,
 used quotas, provider errors, successful or failed retirement, foreign owners,
 early counter failure, suspended skip and independent devices.
- 9 actual-init cases retain healthy/power/reset/protected behavior and check
 armed, idle, unarmed, consumed and cancelled requests.
- 8 source mutations reject missing permissions, wrong command validation,
 reusable quota, wrong consumption, dispatch under lock, injection outside an
 active reset and missing cancellation on either early path.
- The unchanged parent reference/lifetime source regression passes separately.

The pinned GCC10.3 build produces an ARM64 relocatable aggregate, not a KO.
`verify_g17_fault.py` is separate from the old production worker proof: it does
not weaken that proof to accept this diagnostic profile. Native tests inspect
capability/command checks, locked request and unlocked dispatch, init's early
`EIO`, one-shot consumption, both cancel paths and constructor initialization,
plus unchanged PM/wait/status boundaries.125 checked instruction mutations and
the parent/unsafe aggregates are rejected (127 controls total). These are
specific compiled-path proofs, not complete kernel or ABI acceptance.

Reproduce source and native tests:

```sh
python3 chromium/tests/test_g17_reset_fault.py --source-root <clean-pinned-tree>
python3 chromium/tests/test_g17_reset_fault_object.py \
  --candidate <final-fault-build>/receipt.json \
  --control <reset-status-build>/receipt.json \
  --unsafe-control <initial-unsealed-fault-build>/receipt.json
```

`npm test` runs the source test when `PEN_G17_SOURCE` is supplied; explicit
source/native invocations are required otherwise. No ADB trial is hidden in
these tests.

## Artifact Identity

Local evidence root: `/srv/wpe-build/chromium-pen/logs/`.

- Final aggregate directory:
  `/srv/wpe-build/research/mali-g17/compile-only-3jnnmvks`.
- Aggregate ELF SHA256:
  `78d032583faedf7cc4b11e4c67c589730c98d0cfa2b32b12c6eced6ff55a5c2c`.
- Compile receipt SHA256:
  `4d540bc1f9ac1cd8041df40d98d3449f3a50db81fc435442c89a972ef7a9007e`.
- `reset-fault-sanitizer-20261029-h.json` SHA256:
  `a32deccc6e1ef1d65e8be9952b02f6d85e5ac2361fb3af816040ea392092724f`.
- `reset-fault-native-20261029-a.json` SHA256:
  `41d4383efdcb18e01614ad60e5ee343b9050e4a291d8f7a6336f2e285a890988`.
- Parent source regression SHA256:
  `fbe0d1a61459d5c43788c14c07b0963f841e4af6a281040eafec0613106d17e0`.

Source/controller/toolchain inputs remain unchanged during each build/test.
Fixture compile failures and initial unsealed-arm evidence remain separate;
they are not relabeled as hardware failures or final passes.

The complete `npm test` exits0 and its process is reaped. Log
`reset-fault-npm-20261029-a.log` SHA256:
`38b4684526ddd3741468afa5ab96f2fcc08e5cf43e2a8b92718896504503b9c7`.
The58 build-entry guard tests pass separately. `npm run check` exits0 with
the existing cnpm recommendation and Node deprecation advisories; log
`reset-fault-check-20261029-a.log` SHA256:
`1247707dabf67503e5c996d0700d9e87c8817f9ce43019a94226c000799d037e`.
The explicit source/native runs cover the diagnostic target not built by the
default repository suite.

An explicit-serial read-only census finds all three authorized pens online,
AArch64/5.10.160, without named browser/owner/reset diagnostic processes.
Orange/Y02 have no candidate modules or Mali node; Y07 retains its stock node
in runtime suspend. Orange has rebooted since the preceding normal-reset
trials: current boot `97a9b38e-b904-4f96-ae99-b1ff5bd49e2d` invalidates their
live-owner identities. Y02/Y07 boot identities are unchanged. No device write,
driver load, reset request, package installation or input injection occurs in
this batch; a future trial must re-run admission for the current boot.

## Next Required Work

Qualify the diagnostic profile's complete lifetime/ABI/link and source-delivery
inputs, then create a separately pinned diagnostic cohort and native owner.
Do not expand production admission to arbitrary targets or install this
aggregate as the existing runtime. On owned Orange/Y02 only, use an actual
client and verify consumption, terminal error, retirement observation, client
closure, owned return and physical GPU state. Preserve Y07's stock driver.
Then advance browser/Viz/media recovery and active workload suspend/endurance.
All hardware, package and public-release gates remain false here; the full
Chromium UI/input/capture/MPP/WebRTC objective is unchanged.
