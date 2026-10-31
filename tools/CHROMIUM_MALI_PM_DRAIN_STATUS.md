# Mali Fatal PM Wait And Worker Drain

## Scope

2026-10-28, based on `9ef3421`. Continue GPU-primary Chromium on the stock
non-Android kernel without replacing boot, kernel, persistent DT, installed
runtime or user data. This batch closes PM wait/worker prerequisites; it does
not yet release the failed reset's final PM/module references.

Actual old methods reproduced eleven host failures: PM waits turn permanent
errors into timeout/reset attempts, policy/clock/shader work continues after
failure, poweroff work rearms policy, reset error waits do not observe failure,
a positive vendor reset callback hides a concurrent error, and the reset worker
publishes success despite a failed final PM wait. Reset-wait initialization also
occurs after powerup in the old JM late initializer.

## Implementation

- Patch0033 makes desired-state/L2 waits check the permanent error at entry,
  in their wait predicates and after waiting. Healthy completion, genuine
  timeout and signal interruption remain distinct. Permanent failure does not
  request another timeout reset.
- Failure notification wakes desired-state and reset-IRQ waiters without setting
  `reset_done`. The actual reset operation checks errors before I/O, after a
  positive vendor callback and after both soft/hard waits. Error returns join
  and destroy the stack timeout timer before leaving its scope.
- The reset worker checks its final PM result, routes failure through the fatal
  coordinator and keeps its references. Move the normal disjoint-state return
  after that successful wait so failure cannot return it twice.
- Failed policy/shader/clock work does not restart normal power transitions.
  In-flight poweroff work still finishes its logical work bookkeeping, but does
  not interpret that as proof of physical off.
- `pen_mali_pm_drain()` requires FAILED, physical/IRQ/MMU stop, ring retirement,
  sampling stop and no owned/pending reset counter disable. After context drain
  it seals rearm, joins reset/shader timers and shader/protected/PM/optional-clock/
  poweroff work outside GPU/PM locks, then rechecks stop proof under locks.
- Return only protected-mode's recorded counter disable. Normal PM's disable
  remains for `kbase_hwaccess_pm_term()`; foreign references are untouched.
  A late loss of stop proof retains ownership and refuses publication.
- PM halt skips its ordinary hardware path only with the validated drain marker.
  A stale marker on a healthy device is not sufficient. No reset/storage success
  or module-reference return is implied by this marker.
- Initialize `reset_wait` once in reset initialization, before workqueue creation
  and powerup exposure; remove the later JM reinitialization.

The explicit `g17-pm-drain` target inherits sampling/client/privileged/context/
fence/counter guards, patch0033 and the project-owned PM drain overlay. The
non-Android reference stays at `acdf68dc443a7c9a68be769abc6cf4d85617f283`.

## Evidence

`test_g17_pm_drain.py` replays the production series and executes actual PM wait,
policy, poweroff, shader, protected-counter, halt/term, reset-init, reset-IRQ and
full reset-worker bodies. The new drain/wake implementation is also executed.
Forty-five candidate cases pass ASan/UBSan. Sixteen private source mutations
fail their intended assertions, including missing wait predicates, stale result
overwrites, skipped joins, stolen PM disables, premature publication, missing
stack-timer joins, ignored late PM errors and duplicate disjoint return.

Kernel waits, scheduling/timers, hardware I/O and hwcnt core services are explicit
host boundaries, not physical kernel execution. The reset-tail fixture checks
that even a completed PM drain leaves the strict retirement waiter blocked and
the actual reset references retained. The hwcnt terminal backend itself remains
covered by the preceding actual-source/native tests.

Pinned GCC10.3, modular ARM64 JM, six workers:

```text
/srv/wpe-build/research/mali-g17/compile-only-vj9hakxv
aggregate SHA256 b9c224d9701129d8609f82dc1e8bdc0b29330ef11145af0701b6d36389eec46a
receipt SHA256   afe77aa03ee6689c57b072981d8dc8acfbe6cba06c4b15d950b265380acad369
```

All source/controller/patch/toolchain postchecks pass. There are no new core
imports compared with the preceding sampling candidate. No Mali KO is linked.

`test_g17_pm_drain_object.py` refuses 46 native negative controls. It checks real
call instructions, repeated failure checks, init-before-workqueue ordering,
absence of late waitqueue reinitialization, timer/work arguments and the optional
clock initialization gate. It checks the protected-disable owner branch and
clear, and follows the reset worker's saved PM result through its conditional
branch to the actual failed handler, rather than merely finding a symbol.

Argument/layout templates are specific to the pinned GCC/JM build, not a general
ARM64 interpreter or proof of another kernel ABI. GCC inlines `do_reset` into
`kbase_pm_protected_mode_disable` and the poweroff helper into its worker; those
real wrappers are inspected. The optional clock callback is not emitted in this
pinned JM configuration; its source case is not claimed as hardware/CSF/DVFS
acceptance. Full control-flow semantics still require the source tests.

Private evidence: `/srv/wpe-build/chromium-pen/logs/pm-drain-*`.
The stable-source `PEN_G17_SOURCE=<reference> npm test` run exits0, as does
`npm run check` with the existing optional cnpm advisory. All 50 compile guards
pass; inherited sampling and privileged native regression controls also pass.
The final binding checks fixture method bodies against actual compiler source
inputs, including the reset tail and stack-timer path, and binds the object to
the current inspector. Report `pm-drain-final-binding-20261028.json` SHA256:
`47c03f5f2fb28e242fb900205c56a3592e1381392df3775b0d40a3fff3f637ce`.

## Remaining Work

No device driver or package is replaced. Y02/Y07 are online at inventory; Orange
is offline. Y07's stock driver/application, the admitted old cohort and WPE
rollback remain untouched. This source-only candidate is not a deployment.

Next, return only the reset-owned optional active lease after the completed PM
and context joins; verify zero-count signaller lifetime, preserve foreign and
cycle-counter owners, and publish FAILED-but-retired permission separately from
reset success. Return the reset module pin last, while preserving the reset
workqueue join and exported-fence RCU barrier. No forced unload or field-zeroing
may substitute for an owner's real return.

Include devfreq's separate queue in that audit: JM runtime suspend enqueues its
SUSPEND work, and runtime resume currently publishes resumed/enqueues RESUME even
when its power callback reports an error. This batch's PM marker does not claim
that queue is joined; validate its normal term and fatal ownership before final
reference return. The owned JM runtime-off callback itself is void/no-I/O, not
the CSF active-count suspend path.

Then link/admit a matching helper/factory/Mali cohort, update source kit/native
supervisor ownership, and test normal use, real failure, sleep and removal per
online SKU. Compilation and these host tests are not EGL/browser/fault/endurance
or public release acceptance. The complete Chromium/input/media/MPP goal stays
active.
