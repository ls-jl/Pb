# Mali Failed-Power Register Access

2026-10-27. Source/build milestone after the owned thermal subscription, not
hardware acceptance. No driver load, device mutation, browser launch or runtime
replacement occurred in this batch. The complete adaptation goal remains active.

## Production Changes

- `pen_gpu_domain_error()` observes the owned domain's latched failure with
  acquire semantics, without taking a mutex. Failure publication uses release
  semantics; object ownership must still outlive IRQ/work users.
- Canonical `pen_mali_pm_io_error()` rejects unpowered, unbound, closing or
  failed contexts without sleeping. Explicit compile target `g17-mmio` adds
  patch0018 to the stock PM/resource/thermal chain.
- The actual JM `kbase_reg_read/write` wrappers gate bus access. Refused reads
  return zero, but `kbase_is_gpu_removed()` checks the error first so that this
  synthetic zero is not misclassified as physical GPU removal.
- A healthy, successful zero GPU-ID read retains upstream removal semantics.
  Neither that result nor this new register gate proves that DMA has stopped.
  CSF register wrappers are not covered; the pinned G52 configuration uses JM.

The compile tool continues to reject Mali linking/loading. Active-job error
accounting, shared IRQ/work drain, physical quiescence and stock ABI remain open.

## Tests And Evidence

Actual-source ASan/UBSan tests reproduce two old failed-power bus accesses and
pass ten guarded cases. Providers, layouts and bus accesses are explicit fixture
boundaries, not hardware. The domain suite passes59 scenarios, including calling
the IRQ accessor while holding the real domain mutex; compiler guards pass33.

Five actual-kernel-method controls exercise `genpd_runtime_suspend()` and
`pm_runtime_force_suspend()`: successful runtime suspension can coexist with a
domain intentionally left on or a failed provider power-off. RPM_SUSPENDED is
therefore not physical power-off proof. No kernel modification is proposed by
these controls.

Final source receipts are under `/srv/wpe-build/chromium-pen/logs/`:

- `mali-mmio-source-tests-final-20261027.json`
- `mali-mmio-genpd-controls-final-20261027.json`
- `mali-mmio-object-calls-20261026.json`

`verify_g17_mmio_object.py` checks real AArch64 CALL26/JUMP26 relocations from
all three register/removal methods to the guard. It accepts the bound current
object and rejects the prior unguarded thermal object. This is relocation
evidence, not executed ARM64 control flow or DMA acceptance.

| Artifact | Location / SHA256 |
| --- | --- |
| Helper build | `/srv/wpe-build/research/mali-g17/helper-module-3h_k2zqb` |
| Power helper KO | `d7a333cabee79b9c550a1c1a97f13e1e92e8a781677f2c8da43322bd5427eba4` |
| Helper receipt | `9ae584a836d561420fe828ede3dd77b71abaeacba3e6b1bacd0e184e0e0bba8c` |
| Mali build | `/srv/wpe-build/research/mali-g17/compile-only-6zwvo4sz` |
| Relocatable Mali aggregate | `3b55f94511d7d4d36ca41dda848d9aadb69edbe0e9dc778af3b69b72d52e979a` |
| Mali receipt | `93466ce61b24e17d71da4084d5c6ed2e9e4c4c2e2cd118f23c360bda5e2868f3` |

Inputs/config/toolchain postchecks pass. The helper uses coherent **reference**
symvers, not full stock ABI approval. Mali remains a relocatable object, not an
admitted loadable module.

Full `npm test` passed in managed unit `pen-mmio-repo-test-20261027.service`,
invocation `ab5837beae0a4e1cb17b2471be3f7438`, exit0. Log:
`/srv/wpe-build/chromium-pen/logs/mali-mmio-npm-systemd-20261027.log`.
The two preceding interrupted npm runs are not passes. `npm run check` exited0
with the existing optional cnpm advisory. No new engine/AMR or device acceptance
is inferred from repository integrity checks on existing artifacts.

## Next Required Work

Repair actual active-context/job/IRQ/reset failure ownership before driver
admission. IRQs are shared; do not disable a whole shared line. Upstream arbiter
GPU-lost handling assumes a hypervisor has already stopped the physical GPU and
is not a substitute for proving quiescence here. Preserve bounded ownership of
any buffer whose DMA state is unknown. Then finish measured stock ABI and real
GPU/browser tests. Deliver this exact helper, overlay and patch chain with future
GPL source bundles; older source companions do not cover these new artifacts.
