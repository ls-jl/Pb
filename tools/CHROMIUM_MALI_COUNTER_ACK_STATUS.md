# Mali Counter Disable Acknowledgement

2026-10-28. Patch0027 fixes real instrumentation stop semantics on top of the
bounded counter-worker path. It remains a source/ARM64 compile candidate, not
stock-kernel module or Chromium GPU acceptance. No runtime/AMR is replaced.

## Failure And Implementation

The old register helper ignores `wait_prfcnt_ready()` failure, writes OFF, then
clears the context/address without checking whether hardware accepted it. A
guarded register read can also return zero on a lost bus and be misread as idle.
The old unrecoverable callback assigns its terminal state before testing the
previous state, so its supposed already-disabled test is ineffective.

- `wait_prfcnt_ready()` checks the non-sleeping PM/MMIO error gate both before
  and after each status read. A failed zero-valued read is no longer readiness.
- The private disable helper returns an error. It checks bus/device availability,
  waits before writing OFF, waits again afterward, reads back the low mode field,
  and rechecks bus/device state before clearing the DMA owner/address. Unknown
  hardware removal is not treated as successful disable.
- `QUIESCE_PENDING` is appended to the private instrumentation enum; existing
  values keep their numbers. An unacknowledged disable retains the actual owner,
  VA and length, prohibits new commands and keeps `triggered=0`. A late sample
  IRQ or repeated unrecoverable callback cannot turn it into valid completion.
- `kbase_instr_hwcnt_disable_internal()` publishes DISABLED only after successful
  hardware acknowledgement. On failure it releases the instrumentation lock,
  requests reset under `hwaccess_lock`, then waits. An already-active reset is
  not queued twice. This covers normal counter-client/PM-worker close, not only
  calls made by the reset worker itself.
- The unrecoverable callback wakes failure waiters only after a successful stop
  or an already-empty DISABLED state. A partial owner in DISABLED still requires
  acknowledgement. Failed acknowledgement remains pending until the existing
  physical-stop/IRQ/MMU drain and software-only error wake can safely release it.

The implementation lives only in patch0027. `g17-counter-ack` inherits all prior
PM/counter/context/ring gates and overlays. It adds no foreign kernel API import
or external structure field. It does not return the outstanding global reset,
counter-disable or power-owner leases; those remain explicit work.

## Production-Code Tests

38 candidate cases run under ASan/UBSan:

- 31 cases execute the actual ready, register-stop, internal-disable, error,
  sample-IRQ and post-quiescence functions. They cover pre/post busy hardware,
  ignored OFF writes, zero-valued failed reads, entry/write IO loss, removal,
  empty/partial owners, late IRQs and an already-active reset. Both gate and
  reset-request ordering are exercised with explicit lock/physical-stop spies.
- 7 coupled cases execute actual accumulator disable/reference code through
  actual instrumentation wait/error/disable. The added ACK-error case retains
  the owner/count while waiting, then completes only after physical-stop error
  wake. Real pthread locks/waits are used; the hardware-stop adapter is a spy.

Seven source controls reject four old premature-owner clears, missing post-write
wait, missing mode readback and missing post-read IO validation. Tests compile
the actual patched enum, not a separately maintained pending-state number.
Kernel scheduling, physical DMA, full watchdog adapters and whole-device
teardown remain outside these host fixtures; this is not native GPU acceptance.

Previous six accumulator cases,43 reset-worker cases and8 canonical counter-owner
cases also pass.43 compiler guards pass. Source-root-dependent suites are explicit
runs and are not implied by a generic npm invocation.

## Artifact And Verification

| Artifact | SHA256 / location |
| --- | --- |
| ARM64 build | `/srv/wpe-build/research/mali-g17/compile-only-zuorza6z` |
| Aggregate object | `e1f3dd7f9e30dcd6537fa1a311b7aba8c1f252e2bf23520ea545d2b98a1701b9` |
| Build receipt | `20dd14ec60f90149f554dd374c0e253d47ae3e34983ca165513c30f0a7b21aec` |

`pen-counter-ack-build-20261028.service`, invocation
`1a4b007b4ea84d278dfce600309500e5`, finishes exit0 at2026-10-28 04:12:17 CST.
Source/controller/patch/toolchain postchecks pass, with no compiler warning/error
and no added or removed imports. No unchanged power-helper build is repeated.

`verify_g17_mmio_object.py --counter-ack` verifies real calls and resolved static
ARM64 branches, not just relocations. It requires both readiness checks, both
mode/mask reads and writes, four bus checks, two device checks and actual recovery
prepare/queue calls. Those exact call counts are specific to pinned GCC10.3;
they are not compiler-independent proof of executed branch/data-flow correctness.
Nine real-object controls reject the old aggregate, seven missing calls/branches
and digest mismatch. The prior twelve counter-object controls also pass.

`mali-counter-ack-source-object-binding-20261028.json` binds the tested actual
functions/enum, patches and controller to the build. Receipts/logs are local under
`/srv/wpe-build/chromium-pen/logs/mali-counter-ack-*20261028`. The object report
also records the inspector hash. `npm run check` exits0 with the existing cnpm
advisory. Full repository test `pen-counter-ack-repo-test-20261028.service`,
invocation `b1e319e75d94405a8730c0d56ac6342e`, finishes exit0 at2026-10-28
04:25:41 CST with `check_repo: all checks passed`. The source-root-dependent
suites and updated object inspector also run explicitly; do not infer those
executions from npm alone. Device-dependent skips remain pending.

## Next Deliverables And Limits

- Progress to the full stock-target KO build and per-device ABI/export/loading
  gates. Do not repeat this completed ACK compilation as a replacement for a
  working Orange/Y02 GPU/browser. Kernel/boot/DTB replacement and forced ABI
  loading remain forbidden; Y07 retains its stock driver.
- Complete terminal counter/global PM/module and failed power-owner return,
  real JS/JD/fence/watchdog drain, and whole-device/probe-unwind lifetime. This
  patch is not permission to free a still-owned context or forcibly unload it.
- Complete native bind, EGL/GLES/GBM, Chromium composition, sleep, owned teardown
  and all other UI/input/media adaptation and per-SKU acceptance requirements.
- Keep exact patches, overlays, configuration and build inputs in corresponding
  GPL source delivery. Prior companions do not cover this new candidate.

This batch does not launch a browser, inject touch, load/unload GPU modules, pause
MiniApp, change user data or create ADB forwards. The full goal remains active.
