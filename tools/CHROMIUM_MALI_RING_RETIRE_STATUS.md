# Quiesced Mali Ring Cancellation And Context Drain Waits

2026-10-28. This source batch queues cancelled completions after the preceding
physical-stop/IRQ/MMU proof, and makes context termination wait for its actual
jobs/scheduling state. It does **not** establish complete fence/context recovery,
return independent power owners, release the failed reset's global leases or
qualify a driver for loading. No device, WPE runtime or AMR is changed.

## Production Changes

Compile-only `g17-retire` adds patch0023 and `PEN_GPU_STOCK_RING_RETIRE` to the
existing `g17-quiesce` chain.

- Fatal reset handling now seals `protected_mode_hwcnt_desired=false` under the
  hardware lock. The ring entry refuses retirement while that intent remains
  enabled. This prevents a pending protected-counter worker from re-enabling
  counters merely because the synchronous enable sites were suppressed.
- `kbase_backend_fail_quiesced_jobs()` requires FAILED, physical quiescence,
  backend power off and no prior ring retirement. It checks every ring before
  any completion: invalid counts, null/unsupported entries or invalid states
  retain all atoms rather than partially completing earlier slots.
- It uses the actual release/dequeue path and `kbase_jm_complete()` to queue
  `BASE_JD_EVENT_JOB_CANCELLED` for every ring atom, including ones not yet
  submitted to hardware. `will_fail_event_code` is also cancelled, so an old
  override cannot convert this into success. It does not use ordinary reset's
  keep-unsubmitted/re-enable-counters behavior.
- Existing protected-mode logical reference cleanup remains, but fatal atom
  release leaves counter-enable requests disabled. The normal path is unchanged.
- The worker invokes this entry with PM/hardware locks after its fatal IRQ/MMU
  drain. `pen_reset_ring_retired` means ring callbacks were queued, not that
  per-context work/fences completed. The reset module pin and optional JM active
  reference remain retained until coordinated global recovery exists.
- After the termination timeout requests a reset, `kbase_jm_wait_for_zero_jobs()`
  waits on its own zero-jobs and descheduled conditions instead of the global
  reset result. A successful reset only queues CPU work; conversely a failed
  device can drain a context without becoming healthy. The existing signaller
  lock synchronization and subsequent context workqueue flush remain intact.

`kbase_reset_gpu_wait()` itself is unchanged; diagnostic result reporting is not
reused as a resource-release permission. Context waiters do not set job counts,
clear scheduling flags or free a retained context themselves.

## Existing Renderpass Boundary

The pinned build already sets `MALI_INCREMENTAL_RENDERING_JM=0`, and the real
JD submission path rejects START/END_RENDERPASS atoms in that profile. This
batch does not newly disable that feature. The fatal entry defensively rejects
unexpected renderpass entries; enabling incremental rendering now fails this
candidate's compile guard until coordinated renderpass recovery is implemented.
It is not advertised as recovery support for an enabled incremental profile.

## Actual-Source Tests

ASan/UBSan runs32 candidate cases:

- 18 release/ring cases, including all valid ring states, protected transitions,
  wrapped8-bit indices, proof/power/counter-intent refusal and invalid late-slot
  entries. All six atoms are queued once, submitted cycle references return once,
  and no counter is re-enabled. Preflight failures produce zero callbacks.
- 6 actual context-wait cases: normal, fatal, hardware still pending, scheduling
  still pending, already drained and only scheduling outstanding.
- 8 actual worker cases cross checked-PM/reset failure, physical-stop outcome and
  ring error. Pins remain owned; a failed ring operation cannot publish retired.

Four controls execute the preceding source. Ordinary reset is shown unsuitable
as the fatal algorithm (it retains software atoms/restarts counters); the old
worker does not retire rings; the old context method can return after global
reset but before its CPU callbacks. The latter is a wait-contract observation,
**not a native UAF reproduction**: the surrounding teardown also flushes work.
The actual incremental-profile compile guard rejects an enabled build.

An additional failing counter-intent case exposed the missing seal in the first
draft; its log is retained as `mali-retire-counter-desire-failing-20261028.log`.
The final32-case source receipt is `mali-retire-source-final-v3-20261028.json`.
Layouts, hardware, kernel queues and JD event/fence callbacks are explicit spy
boundaries. These tests do not execute real kernel IRQs or finish real DMA fences.
The preceding8 quiesce/14 reset cases and39 compiler guards also pass.

## ARM64 And Repository Validation

The first `compile-only-8nca58rs` aggregate predates the counter-intent seal and
is superseded, not the deliverable. A separate managed v2 build binds the final
patch; use its final receipt below rather than rebuilding or overwriting v1.

| Final artifact | SHA256 / location |
| --- | --- |
| Mali build | `/srv/wpe-build/research/mali-g17/compile-only-8s9sqrc1` |
| ARM64 aggregate | `bb808a65e083c2fa3c298d09db64c681b27ef2c7af6ae862f43b68782deb31f1` |
| Build receipt | `5a45a907a426b89c7e5a298b435d33b51c4e99b5482cd44e4d542e886434f761` |
| Final source-test receipt | `1153632c7336941b67c3815f331b79e01cdd10f86fb5ea017a7db7d6a72fa81c` |

The final build's source/controller/toolchain postchecks pass. Existing helper
`helper-module-tl9no7vw` has identical shared interfaces; undefined imports are
unchanged from the preceding candidate. No helper rebuild is needed.
`mali-retire-source-object-binding-20261028.json` checks every selected patch
and compiler-controller hash against the source test. It explicitly rejects
v1 as a match to the final tested patch. Call-shape checks alone cannot establish
the counter-intent seal; this source/artifact binding is required as well.

`verify_g17_mmio_object.py --ring-retire` requires the fatal-helper/ring/JM
completion calls and two independent context condition waits. It deliberately
rejects a direct global-reset/result wait in that context method. In addition
to CALL26/JUMP26 metadata, actual BL/B instructions must match; static worker
branches are decoded as before. The four prepare/finish and two ordinary/
two timeout schedule calls belong to the pinned GCC10.3 output; do not blindly
transfer that count gate to a different compiler. Call shape/addresses are not executed control
flow or physical proof.

Six negative object controls reject the preceding object, ordinary-reset
substitution, missing cancelled completion, fake call metadata, a removed
condition wait and object-digest mismatch. Earlier fatal-quiesce object controls
also regress. The current matched helper interfaces/imports are unchanged;
there is no reason to rebuild an unchanged helper or install a new engine.

Full repository unit `pen-retire-repo-test-20261028.service`, invocation
`b520477f7afb490aa1cede5234e912e4`, reaches terminal exit0 at2026-10-28 02:31:32
CST. Final native build `pen-retire-mali-build-v2-20261028.service`, invocation
`288e1ce49e6a452aae4293ed0afaab3b`, reaches terminal exit0 at02:33:33.
`npm run check` exits0 with the existing cnpm advisory. The final counter-intent
source/object cases are separate explicit runs after that addition, not implied
by the earlier npm invocation. Existing hardware-dependent skips remain pending.

Local evidence lives under `/srv/wpe-build/chromium-pen/logs/`, notably
`mali-retire-source-final-v3-20261028.json`,
`mali-retire-object-tests-final-20261028.json`,
`mali-retire-source-object-binding-20261028.json` and the regression/build/npm
logs. Source, userspace Mali, original kernel and WPE delivery artifacts remain
preserved; no whole browser/AMR is rebuilt or installed.

## Remaining Mandatory Work

- Stop/cancel accepted software and soft jobs on active, non-closing contexts;
  prevent new accepted work after the fatal error, not merely GPU submission.
- Verify the real JD completion/fence chain, context ownership and asynchronous
  counter work, then return the global reset PM/module leases safely.
- Recover or explicitly retain independent clock/supply ownership, cover fatal
  system-sleep races and finish stock ABI before actual module/browser tests.
- Preserve source, config and artifact binding in the GPL corresponding-source
  package, including patch0023 and the selected preceding chain. Old source
  companions do not cover this candidate.

The full GPU-primary adaptation and per-SKU hardware/performance/release goals
remain active. Do not replace Y07's stock driver or force a candidate on Orange/Y02.
