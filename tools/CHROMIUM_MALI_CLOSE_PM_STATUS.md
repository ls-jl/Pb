# Mali Close PM Ownership After Fatal Quiescence

2026-10-28. Patch0025 repairs the actual JM context-close PM path on top of
patch0024. This is a source/compile candidate, not permission to load a Mali KO.
The current stock-kernel GPU/browser, counter/fence and global owner gates remain
unfinished. No module, browser or AMR is installed by this batch.

## Problem And Implementation

The old `kbase_destroy_context()` loops on an unchecked PM acquisition and waits
only for normal resume. A permanently failed GPU can therefore block close
during system suspend; outside suspend it can still invoke the hardware active/
idle path instead of observing the fatal latch.

- `kbase_pm_context_active_for_teardown()` keeps the normal checked acquisition
  and resume wait for a healthy device. It handles failure during acquisition
  using the existing rollback, not an unmatched `context_idle()`.
- A failed device may obtain a **logical** close lease only when reset is FAILED,
  physical quiescence/IRQ/MMU drain has been published and software GPU power is
  false. An error, suspended runtime or power flag alone does not satisfy this.
- Logical acquisition increments the actual PM active count under its existing
  mutex, without powering the GPU or advertising an active clock. The same token
  is returned after the actual context termination callbacks, even though those
  callbacks free the context itself.
- `kbase_pm_context_idle_for_teardown()` returns normal tokens through the normal
  API. Logical tokens decrement only their own count, notify software clock idle
  at zero and wake zero-count waiters without invoking GPU power policy. This
  also covers another normal owner returning while the logical lease is held.
- The fatal worker wakes `pm.resume_wait` only after physical stop and shared
  IRQ/MMU drain. Closing contexts already own their cancellation path; they no
  longer require a future successful resume from a permanently failed device.
- A failed device with **unproven** physical stop still retains/waits. This patch
  neither fakes quiescence nor establishes that all fatal work can reach it.

The native integration is maintained only in patch0025; the compile-only
`g17-close` target keeps all `g17-cancel` overlays, ownership and admission gates.
The new helpers are close-only, not replacements for general job PM APIs.

## Tests And Evidence Boundaries

- Eleven cases execute the actual PM acquisition/release and whole actual
  `kbase_destroy_context()` bodies: normal/nested, healthy suspend/resume, fatal
  close, nested fatal, suspended fatal, missing off proof, off-but-undrained,
  failure while waiting, power-on failure and mixed-owner final release.
- Sixteen cases execute the actual fatal worker across power/reset failures,
  physical-stop failure, context failure and ring failure. A wake before drain
  violates the fixture's phase/ownership assertions; failed stop must not wake.
- Six source controls reproduce the old hardware call and resume-only stall,
  missing physical-drain guard, wrong lease token, missing final clock notification
  and missing worker wake. Host waits are bounded deterministic transitions, not
  native kernel scheduler, counter or interrupt execution.
- ASan/UBSan covers those actual extracted bodies. Kernel layout, power, waitqueue
  scheduling and context-termination internals remain declared fixture boundaries.
  These tests do not prove native suspend, fence completion or module teardown.
- ARM64 object inspection requires actual call instructions for the close pair,
  checked acquisition, condition wait, post-drain wake and software idle callback.
  It forbids direct legacy acquire/idle from context close and checks linear
  lifetime order. Instruction inspection is not executed native control flow.

Receipts and regression results are stored under
`/srv/wpe-build/chromium-pen/logs/mali-close-*20261028.{json,log}`. Final artifact
identity:

| Artifact | SHA256 / location |
| --- | --- |
| Final ARM64 build | `/srv/wpe-build/research/mali-g17/compile-only-mm0lq91k` |
| Aggregate object | `ac1ee8b4df21bf29b0cba2157039e08467e0b343dca74e16a0d83e1ef7de355d` |
| Build receipt | `d3b636dc68ae5ae7187384643e30062d3150d7e43e9d7b78d0b0e93f9342bd0e` |

`pen-close-mali-build-v2-20261028.service`, invocation
`9d5b5a756205455f88f3486bbde357fb`, finishes exit0 at2026-10-28 03:32:29 CST.
The first `compile-only-cm5ubt0i` draft is superseded: it lacks logical final-owner
clock notification and is retained as a rejecting object control. Nine real-object
controls reject old/draft, missing close get/put, checked get, condition wait,
post-drain wake, clock idle and digest mismatch. No kernel imports change from
the patch0024 aggregate; shared helper inputs/interfaces are unchanged.

`mali-close-source-object-binding-20261028.json` proves the source bodies actually
compiled match the tested PM/close/worker bodies, and binds their controller and
patch fingerprints. Build source/controller/toolchain postchecks pass. The
41 compiler guards, previous14 job-PM cases,16 context-worker cases and32 ring/
context-wait/worker cases pass; earlier real-object cancellation controls also
pass against this aggregate. `npm run check` exits0 with the existing cnpm
advisory. Full repository test `pen-close-repo-test-20261028.service`, invocation
`ddf70006bee1443597c348efefdea326`, finishes exit0 at2026-10-28 03:39:02 CST with
`check_repo: all checks passed`. Source-dependent close/worker/object cases above
are separate explicit executions, not implied by the generic npm invocation.
Device-dependent skips remain pending, not hardware passes.

## Remaining Work And Device Boundary

Finish actual JD/JS/fence/counter completion, including faults stalled in the
initial counter-disable call; return the global reset PM/module leases and failed
power owners; establish the remaining stock ABI before hardware admission.
Source-level close progress does not resolve these broader obligations.

The remaining counter stall has an actual source chain, not just a hypothetical
test boundary: `kbasep_reset_timeout_worker()` calls context disable before its
checked PM/fatal stop; the accumulator can enter backend `dump_wait`, which reaches
an unbounded `kbase_instr_hwcnt_wait_for_dump()`. Do not bypass that wait by
inventing completion or free a live dump buffer. The unrecoverable-error callback
also calls hardware-disable after assigning the terminal state; it must not be
blindly reused as a post-power-off software-only drain.

Read-only checks find all three authorized pens online, ARM64 Linux5.10.160,
with unchanged boot IDs. Orange/Y02 still have no Mali node; Y07 has its stock
node and remains untouched. This batch performs no module load/unload, touch
injection, browser launch, MiniApp suspension, user-data write or ADB forwarding.
The full GPU-primary Chromium/UI/input/media goal stays active.
