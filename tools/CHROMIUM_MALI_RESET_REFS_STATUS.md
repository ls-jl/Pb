# Failed Reset Reference Retirement

## Scope

2026-10-28, parent `ccfd12f`. Patch0038 completes the source-level return of a
failed reset worker's PM and module references after all preceding drain stages
succeed. It does not approve loading a new KO or replace the installed runtime.

## Production Contract

- The fatal coordinator returns its actual physical/counter/instrumentation/
  context/PM/devfreq error. It remains out-of-line as a rare failure boundary,
  distinct from the normal recovery worker.
- All four worker failure paths converge on one fatal exit. No GPU/PM locks
  are held while the coordinator joins producers. Any failed drain retains the
  reset's existing owners and never publishes safe retirement.
- `kbase_pm_retire_failed_reset()` takes the actual JM runpool mutex and PM
  mutex, rechecks PM and devfreq retirement, then consumes only a declared
  `pen_reset_has_pm_ref`. Nonpositive active_count with a declared owner is
  `-EUCLEAN`, not permission to decrement. Other active counts remain intact.
- Last logical idle performs only software clock notification and zero-count
  wakeup, never a hardware power-policy callback. No-owner early failures skip
  the decrement, including when unrelated active counts exist.
- Publish a separate `pen_reset_retired` using release semantics only after
  the owned count is returned. Duplicate retirement is `-EALREADY`. New state
  is appended after existing private fields, preserving their offsets.
- The worker wakes retirement waiters after unlocking, then returns its one
  module pin at its last module-text operation. Actual backend teardown calls
  `kbase_reset_gpu_term()` before PM/device release; that function joins the
  reset workqueue before terminating counters. Physical unload remains to test.
- Preserve `KBASE_RESET_GPU_FAILED` and permanent submission rejection.
  `kbase_reset_gpu_wait_result()` still reports the failure. Storage retirement
  wait accepts healthy completion or the acquire-loaded safe-retirement marker,
  not the failure state alone. A proven stop is never reported as a reset cure.

The helper's independently retained core registration is not silently declared
freed. A helper detach failure blocks retirement. This patch neither returns a
foreign reference nor overrides a timeout, stock owner, module CRC or ABI gate.

## Executed Tests

Actual patched worker, coordinator, PM return, JM lock helpers and wait methods
execute under ASan/UBSan:25 positive cases, two old retained-reference controls
and15 source mutations. Covers normal/suspended/rejected entry, early counter
and power errors, late reset error, foreign PM/module references, invalid owner
count, all drain failures, lost final proof, duplicate return and delayed-safe
wait semantics. Mutex primitives and hardware/core services remain spies; this
is not actual kernel execution or a system-suspend test.

The final ARM64 aggregate passes281 instruction/relocation negative controls.
These include inherited lifecycle gates, real paired lock implementations,
physical/client proof, count/owner/marker ordering, coordinator result, worker
error branches, `__this_module` relocation, module-put return epilogue, waits and
workqueue teardown. Separate inherited reference/ACK and PM checks refuse80
and46 native mutations respectively.
Pinned GCC/JM templates are not a general control-flow interpreter or stock ABI
proof. The56 compile guards and unchanged reset/PM source regressions pass.

Test-development failures remain in private logs rather than being overwritten:
one mutation initially selected another function, an input drift check caught a
controller edit, a missing-unlock mutation hit an earlier valid assertion, and
an underspecified native pattern matched multiple calls. Final checks scope the
actual worker, use stable inputs and the exact return epilogue. No production
gate is weakened. The first compiled aggregate inlined the fatal coordinator
and failed the native boundary check; it was never used on a device. The final
candidate keeps that boundary explicitly out-of-line.

```text
Mali: /srv/wpe-build/research/mali-g17/compile-only-acodwcl6
ELF SHA256 c0a92aba2cacda4112ed4552801af14cb6e3b88d148af9393a2fdb616b1fdc84
Helper reused: /srv/wpe-build/research/mali-g17/helper-module-vrzx_e2_
KO SHA256 35af35ffc45f1c5e4554c84f07ea990c5073541a4b243df0c7770f89fbcc0554
```

Private evidence: `/srv/wpe-build/chromium-pen/logs/reset-refs-*`.
The helper's code/header remains unchanged; its original producer is32ecdd3,
not the new Mali controller. No new imported kernel API is required.

`npm test` passes the default repository suite; `npm run check` exits0 with the
existing optional cnpm recommendation. The full optional kernel-source suite
is not enabled inside npm. New actual-source cases and parent reset/PM
regressions run separately against stable current inputs. Final binding checks
the current controller, patches, overlays, source-tested/compiled method bodies,
real JM lock helpers, helper/header/tool/config pairing and all report hashes.

```text
Mali receipt SHA256
a48b0834a887f234c2a309ac607469ac7a7312fa1a6c43847489c35d5526687c
reset-refs-final-binding-20261028.json SHA256
69ed84c10e02fd541cd02931e9d43305de9287990ff9f56ad1fde75960c2a5af
```

## Remaining Admission And Hardware Work

The [matching cohort/source follow-up](CHROMIUM_MALI_RESET_COHORT_STATUS.md)
now links the candidate and independently rebuilds the three KOs from the
exported source archive. Native-supervisor admission and actual device testing
are still pending; this historical source/aggregate record is not relabeled.

Link the matching helper/factory/Mali cohort, reproduce the GPL source kit and
update native-supervisor admission using the new proof rather than just adding
a hash to an allowlist. Existing link/export paths still pin the old counter-ACK
target; neither that old source kit nor its runtime is relabeled as patch0038.
Keep loading approval false until the new cohort's actual stock ABI is checked.

All three authorized pens remain online in this batch's read-only inventory,
with the preceding boots/taint and no named browser process. Orange/Y02 have no
Mali node; Y07 retains its stock node. No module, input, app or user-data change
occurs. Orange needs fresh boot-bound admission; Y07's driver must not be
replaced. Actual GPU/browser, failed-reset, suspend, unload and endurance tests
remain pending, as do the full Chromium adaptation/public-release gates.
