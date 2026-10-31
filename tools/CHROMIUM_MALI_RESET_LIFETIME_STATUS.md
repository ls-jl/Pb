# Mali Reset Before Job Retirement

2026-10-28. The real JM reset worker previously called `kbase_backend_reset()`
before `kbase_pm_init_hw()` and ignored the latter's error. Its backend reset
completes hardware-submitted atoms and can make their storage reusable before
reset completion. This source batch repairs that ordering. It is **not an
admitted driver**: failed-reset recovery, fatal IRQ/work draining and stock ABI
remain unfinished. No device module load, kernel/boot change or browser launch.

## Implementation

Explicit compile-only target `g17-reset` applies patch0020 after the existing
PM/resource/thermal/MMIO/job chain. Original vendor source remains untouched;
the patch and canonical PM overlay are the editable sources.

- The worker retains submitted atoms while invoking hardware initialization/
  reset. Only a successful return permits backend retirement, address-space
  restoration, interrupt/counter re-enabling and scheduling to resume.
- Capture the protected-entry override before initialization, preserving the
  existing special case that must not retire those atoms. Do not infer success
  from a cleared protected-mode flag or from merely issuing a reset request.
- Hardware-init error no longer re-enables protected-mode counters on exit.
- Checked PM acquisition distinguishes positive suspend refusal from negative
  permanent power error. A failed acquisition does not own an idle reference.
- Canonical `pen_mali_pm_abort()` latches the first error and seals the owned
  domain without claiming power-off or performing a new physical transition.
- Reset failure enters `KBASE_RESET_GPU_FAILED`, leaves hardware slots blocked
  and retains all unknown-DMA atoms. It records whether this reset owns a PM
  reference; it does not idle an unowned reference or release a held one based
  on a failed reset.
- Normal and silent reset admission acquire a module reference before accepting
  the reset. Busy/closing refusal returns its temporary reference. Successful
  completion and ordinary suspend refusal release their one reference. Fatal
  reset retains its reference, preventing code unload while work/storage remain
  unresolved. Repeated refused preparations do not accumulate references.

The existing `kbase_reset_gpu_wait()` intentionally still waits for NOT_PENDING.
FAILED is not reported as completion: callers such as context destruction would
otherwise free storage while hardware ownership is unknown. Such waiters can
remain blocked and the faulted module pinned until recovery/reboot. **This is
safe retention, not a completed error-reporting or shutdown design.** Coordinated
physical quiescence, waiter/context error propagation and subsequent release
must be implemented before loading this target.

## Actual-Source Tests

Two old worker controls reproduce retirement while the hardware-reset spy still
reports live DMA; an old actual hardware-init control reproduces counter restart
after a reset error. Fourteen candidate ASan/UBSan cases pass:

- Ten complete worker/entry/slot/wait-method cases: ordinary/silent success,
  reset failure, power-acquisition failure, suspend, protected override,
  normal/silent module-closing refusal and normal/silent busy refusal.
- Four complete hardware-init-method cases: healthy, reset error, power-on
  error and protected override.

The real method bodies are replayed/extracted from the pinned source; kernel
workqueues, waits, reference primitives, layouts and hardware services are
explicit fixture boundaries. A blocked wait is represented as blocked, not
turned into reset success. These are not real IRQ delivery, ARM64 execution,
physical reset/DMA or complete context-destruction tests.

The inspected real completion chain is backend reset -> JM/JS completion ->
JD done work. `kbase_jd_done_nolock()` can post external-resource completion
before the done worker's final PM-idle call; the reset worker's PM lock is not
treated as a universal storage-release fence. Exact native unmap/fence timing
and physical corruption were not reproduced by these host spies.

The coupled real PM/domain/supply suite passes25 cases, including explicit
abort, first-error preservation, no further physical IO and independent retained
ownership. Stock inline/callback controls pass separately. Build guards pass36.

## ARM64 Evidence

Pinned GCC10.3/config and patch replay produce an AArch64 relocatable object;
source, controller/overlay/patch and toolchain postchecks pass. No new undefined
imports appear relative to the preceding candidate. Module references still
require actual stock ABI/admission, not just symbol availability.

| Artifact | Location / SHA256 |
| --- | --- |
| Mali build | `/srv/wpe-build/research/mali-g17/compile-only-tnalzffg` |
| Mali aggregate | `5fdf354f1467a1bca0e3633cccfdc8585d83ff9f339e9a73f3688d9c7a4c2802` |
| Compile receipt | `c4e3fbf333e78e69f37cd349a83c8b59e08f16653333ac248e776f1f2d8c2efb` |
| Patch0020 | `ce7cefcacb41b6a31f194dd1aa62025ffbf945dfaa3c220867e385cb708e15c1` |

`verify_g17_mmio_object.py --reset-lifetime` requires actual worker, failure and
entry call relocations, including the original MMIO/job gates. In this object,
reset call161032 precedes retirement call161132. The worker's common module-put
tail can appear earlier in linear code layout; its address is **not** treated
as branch/lifetime proof. Source execution tests cover that behavior. The old
object is rejected. ELF inspection does not execute control flow or establish
physical quiescence.

Private receipts under `/srv/wpe-build/chromium-pen/logs/`:

- `mali-reset-source-tests-final-20261028.json`:
  `c232170abd7331a33942dd87f2c648d05e557bc1a4af77188f96db8671ae29bf`
- `mali-reset-real-pm-tests-20261028.json`:
  `d1158d0c17a503b1fa5f5784ecc438b2a0fb3c6006b77da097827bc6361c398a`
- `mali-reset-object-calls-20261028.json`:
  `0589f837fb77ad53a74909de22a9670d3e52b2f23d2d4f1089c421cc4615f137`

No helper, engine, userspace Mali or AMR is replaced. The unchanged matched
power helper remains the physical-readback version; tests on the existing WPE
rollback artifact cannot count as new browser acceptance.

Full `npm test` passes in `pen-reset-repo-test-20261028.service`, invocation
`c9e09b203dca43f98fdee77f4ce86fef`, terminal exit0 at2026-10-28 00:37:42 CST.
Log: `/srv/wpe-build/chromium-pen/logs/mali-reset-npm-20261028.log`.
`npm run check` exits0 with the existing optional cnpm advisory. Existing
hardware-dependent skips remain unaccepted, and no whole browser is rebuilt.

## Next Gates

Finish physical quiescence and fatal shared-IRQ/work handling, then propagate
failure through waits/context teardown without either premature frees or
permanent close hangs. Do not unblock waiters merely by assigning NOT_PENDING.
Then complete actual stock structure/module ABI and real Mali/browser tests on
eligible devices. Do not replace Y07's stock bound driver or force-load a
candidate on Orange/Y02.

Future corresponding GPL source must include patch0020, the preceding selected
patches, canonical PM overlay/helpers, config and build scripts. Historical
source companions do not cover this candidate. The full Chromium adaptation,
per-SKU performance and public-release goals remain active and incomplete.
