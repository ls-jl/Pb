# Mali Reset Counter Wait And Quiesced Error Drain

2026-10-28. Patch0026 advances the real reset/fatal path beyond its previously
unbounded initial counter-disable call. This is compile/source evidence only,
not a Mali bind, native recovery or GPU/browser acceptance. No KO or AMR is
installed; WPE/user data and Y07's stock driver remain untouched.

## Implementation And Ownership

- `pen_mali_counter.c/.h` is the unique editable implementation. Patch0026 adds
  only native integration and the software-only instrumentation error function;
  `g17-counter` copies the overlay and selects `PEN_MALI_OWNED_COUNTER=1`.
- Reset queues the existing real `kbase_hwcnt_context_disable()` on a separate
  system-unbound work item. The reset owner waits at most2000ms, not forever and
  not on its own serialized reset queue. Only one operation may be outstanding.
- Timeout does **not** complete/cancel DMA, change the disable reference count,
  or free a work item/dump. It leaves pending ownership and enters the real fatal
  power-stop path. The existing reset module/device ownership must outlive it.
- After physical off/ACK/idle and shared IRQ/MMU drain, the fatal helper calls
  `kbase_instr_hwcnt_on_quiesced_error()` under `hwaccess_lock`. It refuses any
  missing proof, marks the instrumentation terminal, clears its no-longer-live
  GPU address/owner and wakes waiters with **EIO**, never valid sample data.
  It does not touch registers or reuse the legacy hardware-writing callback.
- Reset then waits for the actual disable operation to finish, again bounded.
  Success joins the final `complete()` signaller using `flush_work()` before
  returning work ownership. Only then may the fatal path wake close waiters,
  cancel contexts and retire rings. Second-wait failure retains those resources.
- Normal/suspended reset returns only its own completed disable reference via
  `pen_mali_counter_enable()`; a FAILED reset cannot re-enable it. Fatal paths
  record and retain the disable lease for subsequent terminal/global cleanup.
- Reset init initializes the per-device work/completion once. Reset termination
  joins the reset queue before joining counter work. It warns about retained
  ownership rather than silently clearing it; forced unload is not permitted.

## Source Tests And Limits

65 candidate executions under ASan/UBSan:

- Eight actual instrumentation abort/wait/disable cases cover dumping, idle,
  disabled, existing error, fault, still-powered, undrained and healthy states.
- Eight full canonical counter-owner cases cover normal/repeated operation,
  timeout/late completion, fatal enable refusal, queue refusal, absent ownership
  and a forced completion-signaller race with real pthread execution.
- Forty-three actual reset-worker cases cover counter/queue/power/reset failure,
  stop/abort/join failures, context/ring failures and healthy/suspended/override
  paths. No close/ring return is accepted before physical and counter drain.
- Six coupled cases execute the real accumulator disable/disable-count functions
  through actual instrumentation wait/error/disable. A stalled dump and a held
  accumulator lock resume after terminal physical-stop signalling without sample
  reads or MMIO. Successful dump, existing disable references, no enabled backend
  and request failure retain their actual reference semantics.

Three source controls reject the legacy post-off MMIO callback, the synchronous
reset-disable stall boundary and missing final-signaller join. Host workqueue,
completion, scheduling, PM and device operations remain explicit boundaries.
The coupled test uses pthread locks/waits and adapter spies; it does not execute
the whole JM watchdog adapter, native kernel IRQs or real GPU DMA.

## Native Artifact And Input Binding

| Artifact | SHA256 / location |
| --- | --- |
| ARM64 build | `/srv/wpe-build/research/mali-g17/compile-only-tj8ey44w` |
| Aggregate object | `9327dd0f126589cbb1f1b9d9f4bfeecf7fddf09d4ec4e799d899d31eb6b174f3` |
| Build receipt | `2320e2b7cb4d51058ba2c47afc8b9482be4207b3b4d2f71b298bd267cf348882` |

`pen-counter-mali-build-20261028.service`, invocation
`8f8a067d1f364792904e7f83198194cc`, finishes exit0 at2026-10-28 03:51:10 CST.
Source, controller/patch and toolchain postchecks pass; no compiler warning/error
appears. Shared power-helper inputs/interfaces do not change or get rebuilt.

`verify_g17_mmio_object.py --counter-drain` checks actual ARM64 calls/instructions
for start, bounded wait, callback completion/join, init/term and quiesced abort.
It refuses the old synchronous reset disable/enable and hardware calls from the
new software-only abort. Linear ordering covers off/drain -> abort -> counter
join -> close wake -> context cancellation. This is not executed native flow.
Twelve real-object controls reject the old aggregate, ten missing call sites and
digest mismatch; previous close/lifetime object controls also pass.

Only three imports are added: `complete`, `system_unbound_wq` and
`wait_for_completion_timeout`. Receipt-bound original Orange/Y02 export tables
contain all three with empty namespaces. This is export evidence, not proof of
completion structure layout or the whole stock ABI.

Local receipts are under `/srv/wpe-build/chromium-pen/logs/mali-counter-*20261028`.
The source/object binding receipt matches the four suites' actual bodies,
canonical overlay and patch/controller hashes to this build.42 compiler guards
and previous close-PM, close-worker and ring/context regressions pass.
`npm run check` exits0 with the existing cnpm advisory.

Full repository test `pen-counter-repo-test-20261028.service`, invocation
`992d61588a2e47e5b833400016e4a2f5`, finishes exit0 at2026-10-28 03:59:44 CST with
`check_repo: all checks passed`. Source-root-dependent cases above are separate
explicit executions, not implied by the generic npm run; hardware skips remain
pending, not acceptance.

## Remaining Mandatory Work

- Complete real JS/JD/fence/watchdog and global reset PM/module ownership drain.
  Return the retained counter-disable lease without restarting a failed backend.
  Verify whole-device/probe-unwind teardown order as well as module pinning;
  a module reference alone does not prove that every platform unbind preserves
  `kbdev` and the counter context until the new work has joined.
- Verify normal hardware disable acknowledgement: the legacy register-disable
  helper ignores `wait_prfcnt_ready()` failure. This batch fixes the stalled wait
  and post-off abort, not every pre-existing instrumentation failure contract.
- Recover/return independent failed clock/supply owners and establish remaining
  stock ABI, including the actual completion/layout boundary, before admission.
- Test real load/bind, EGL/GLES/GBM, Chromium/WebGL, sleep and owned teardown on
  eligible Orange/Y02. Online Y07 keeps its stock driver. Source tests or module
  exports cannot substitute for the GPU/browser result.
- Add the exact new patches/overlays/configuration to corresponding GPL source
  delivery; historical source companions do not cover this candidate.

All three authorized pens remain ARM64 Linux5.10.160 with unchanged boot IDs and
taints at read-only recheck. Orange/Y02 still lack a Mali node; Y07 retains its
stock node. No browser, touch injection, GPU module, forward or paused MiniApp
is left by this batch. The complete GPU-primary Chromium adaptation stays active.
