# Mali Fatal Runtime Stop And Owned IRQ/Work Drain

2026-10-28. The actual failed-reset path now attempts normal runtime suspension,
confirms physical GPU power/ACK/idle, and only then performs an added fatal-path
IRQ/MMU drain. Ordinary reset's earlier pre-reset synchronization remains; it
is not treated as proof of physical quiescence. This change does
**not** retire unknown-DMA jobs, unblock context destruction, return retained
clock/supply owners or authorize loading. Hardware and remaining ABI gates are
still open. No device module load, browser run, kernel/boot change or AMR update
occurs in this batch.

## Production Path

Explicit compile-only `g17-quiesce` adds patch0022 and
`PEN_GPU_STOCK_FATAL_QUIESCE` to the preceding result/reset/job/owned-PM chain.
Canonical PM/domain sources remain the single editable implementations.

1. Existing failure handling latches the first error, seals domain transitions
   and publishes FAILED for diagnostic readers, not retirement completion.
2. Both real reset-worker error branches call `kbasep_reset_quiesce()` outside
   the GPU PM/hardware/runpool/MMU locks. In particular the hardware-init error
   branch drops `pm.lock` before entering this path.
3. `pen_mali_pm_quiesce()` cancels owned delayed power-off work and runs the
   runtime-PM barrier outside platform/target locks. Under the platform lock it
   consumes exactly its own runtime usage reference, or requests suspension
   without a decrement when it owns none. Other references are not exhausted.
4. It disables runtime PM once and records ownership of that disable level.
   Already-disabled external state is refused; final platform teardown does
   not add a second owned disable. It does not use force-suspend, private PMU
   writes, guessed regulators or shared-IRQ-line disabling.
5. RPM_SUSPENDED is necessary but insufficient. New
   `pen_gpu_domain_confirm_off()` requires the latched-error state and performs
   the existing validated physical power/ACK/idle read. On/unstable/error
   results retain resources. This reader does not change domain ownership or
   clear the original error.
6. Only confirmed off clears platform power/wake ownership. The worker then
   marks backend GPU power false with the hardware lock, leaves fault IRQ
   flushing enabled, synchronizes registered shared handlers and flushes MMU
   queues without GPU/PM locks. Its `pen_reset_quiesced` flag describes this
   stage only, not complete context/resource recovery.

The real owned runtime-on callback now returns the latched error, rather than
accepting a later resume after failure. JM's runtime-suspend callback does not
require GPU register access. Genpd may still refuse/retain physical power even
after returning success, which is why hardware readback remains mandatory.
This does not establish exclusion across every system-sleep transition.

## Tests And Build Evidence

Actual-source ASan/UBSan execution:

- Two old worker controls reproduce the missing physical-stop attempt.
  Eight candidate worker cases cover checked-PM/hardware-reset failure crossed
  with successful stop, busy, still-powered and read-error outcomes. They check
  lock release, stop-before-fatal-drain, no added fatal drain on failed stop and unchanged
  retirement/module/JS-active-reference barriers.
- An old actual runtime-on callback accepts a latched error. Twelve new coupled
  PM/domain/supply cases cover normal/repeat, missing-context/nonfatal rejection,
  foreign/no owned reference, put failure, physical on/unstable/read error,
  external disable and closing. Real stock PM inline helpers are extracted;
  Linux PM core, genpd, layouts and PMU/hardware services are explicit spies.
- The preceding14 reset and25 real-inline PM cases regress successfully;
  the domain suite's62 cases and38 compiler guards pass.

These are actual C implementations, not physical stop/IRQ execution or complete
context teardown. The worker fixture mocks its PM-stop boundary; the separate
coupled fixture exercises the actual PM/domain path, not native kernel PM core.

| Artifact | SHA256 / path |
| --- | --- |
| Mali build | `/srv/wpe-build/research/mali-g17/compile-only-xwefm__3` |
| Mali aggregate | `0db0fe61d80b15ef328378e37e6181357637ed725fc4adc987f314adbea7bb36` |
| Mali receipt | `22c86f187b3668401e2c73843bf8cb72d307c4f64cbe6578f073c675782e55ed` |
| Matched helper build | `/srv/wpe-build/research/mali-g17/helper-module-tl9no7vw` |
| `pen_gpu_power.ko` | `32958bd3db730eb886df3eaeca2dd3ef1cb7840df84d0e821fb1a7f063f456af` |
| Helper receipt | `d331d132c1c10ca793479c15dffb30b82a1a4619fdbf7dd8075ff74b146cd7c2` |

Both builds preserve source/controller/toolchain inputs. The helper actually
defines and exports `pen_gpu_domain_confirm_off`. New consumer imports are
that symbol and `pm_runtime_barrier`; remaining kernel imports are present in
both audited stock export tables without new namespaces. `__this_module`
remains an aggregate/modpost placeholder. This is not full layout/CRC approval;
the helper is reference-linked diagnostic material, not an admitted stock KO.

`verify_g17_mmio_object.py --fatal-quiesce` verifies the actual PM/IRQ/MMU calls
and the assembler-resolved worker branch (160612). In the helper, physical-stop
call160312 precedes IRQ160404 and MMU160412. Linear addresses alone are not
control-flow or hardware proof. Five negative object controls reject the old
aggregate, absent physical-confirmation/resume-gate relocations, removed actual
worker branch and digest mismatch. Previous result-object controls also pass.

Local receipts/logs are under `/srv/wpe-build/chromium-pen/logs/`:
`mali-quiesce-worker-final-20261028.json`, `mali-quiesce-pm-final-20261028.json`,
`mali-quiesce-object-tests-20261028.json`, `mali-quiesce-imports-20261028.json`
and the corresponding build/regression/check logs.

Full repository test `pen-quiesce-repo-test-20261028.service`, invocation
`cf1543c2eb5d4ef99cd07ab453b64d9e`, reaches terminal exit0 at2026-10-28 01:50:42
CST. Source-root/object-dependent cases above are separate explicit runs, not
implied by npm alone. `npm run check` exits0 with the existing cnpm advisory.

## Remaining Work Before Loading

- Coordinate terminal job/fence events, JS active counts, blocked waiters and
  context/file ownership after confirmed physical stop. Reset module and
  optional JS-PM references deliberately remain pinned; platform runtime usage
  is a distinct reference consumed by this stop attempt.
- Cover fatal entry while counter-disable itself is blocked, all asynchronous
  fault/work ownership and real system-sleep/resume races. Current host spies
  do not establish those properties.
- Implement safe return of independent unknown clock/supply resources after
  sufficient recovery evidence, or retain/report a demonstrably unrecoverable
  failure. No ordinary getter may clear the fatal latch to resume jobs.
- Complete remaining stock ABI and then actual module/GPU/browser tests on
  eligible Orange/Y02. Y07's stock driver stays untouched; CPU tests do not
  qualify this candidate.

Corresponding GPL source must include patch0022, preceding selected patches,
current PM/domain/helper sources, config and exact scripts/inputs. Old source
companions do not cover this candidate. The full adaptation goal remains active.
