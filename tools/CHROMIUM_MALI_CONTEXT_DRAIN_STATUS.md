# Mali Context Completion Barrier

## Scope And Reproduced Failure

2026-10-28, based on `f79551e`. This continues stock GPU teardown work without
changing the running kernel, WPE, browser package, user data or driver worker
hashes. The pinned non-Android source remains
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`,
revision `acdf68dc443a7c9a68be769abc6cf4d85617f283`.

JM reverses `context_init[]` during teardown. It removes `kctx_list_link` before
`kbase_context_flush_jobs()`, before destroying the job workqueue and before
the final `kbase_pm_context_idle_for_teardown()`. Neither an empty legacy list
nor zero `job_nr/work_count` proves complete software retirement. An initializer
can also still be running before that legacy list ever contains its context.
The old actual constructor fails the new lifetime-accounting control.

## Implementation

Patch0030 and `pen_mali_context_drain.c/.h` add a separately gated
`g17-context-drain` target, inheriting all fence/counter/physical-stop gates.

- Register before the first fallible context initializer. Admission and final
  publication check permanent failure; rejected late publication uses the full
  PM-aware destructor, not a default context or an untracked free.
- Keep an independent lifetime list and pending count through actual partial
  unwind/teardown, rather than borrowing the legacy device-list boundary.
- Count closing contexts once even when both file close and context close enter
  the hook. Return this separate close lease only after final PM idle, using a
  saved device/boolean because context memory is already freed at that point.
- After physical/counter/IRQ/MMU and ring retirement, close admission, hold each
  live context reference, cancel, wait for real job and scheduling conditions,
  join signallers, flush the entire completion worker and recheck work count.
  The completion worker's trailing PM idle matters even after work_count drops.
- Constructors/closing contexts are not dereferenced by the drain worker while
  their state is incomplete. Their real unwind/close publishes completion.
- Release a held context reference on every error. Timeouts, failed conditions
  or unknown physical state do not mark it drained or return reset/PM/module
  owners. Join the final count signaller before reporting success.
- Use one jiffies snapshot for each remaining-time calculation. A double read
  can cross the deadline and underflow unsigned subtraction; test the final
  tick, expiration and clock wrap rather than relying on fast test timing.

The2-second deadline bounds condition waits; `flush_workqueue()` remains the
kernel join operation and is not claimed to have a universal wall-clock bound.
No GPU/PM/device-list lock is held across cancellation, condition waits or the
workqueue join. There is no healthy-frame polling or steady-state timer here.

Neither online device exposes `/proc/config.gz`. Read-only checks of the two
previously hashed Orange/Y02 stock Images instead verify the actual exported
conversion instructions: `jiffies_to_msecs(j)=(j*10+2)/3` and
`jiffies_to_usecs(j)=j*10000/3`. Both therefore use HZ300, matching the candidate's
generated `CONFIG_HZ=300`;2 seconds is600 jiffies. This selected timing evidence
is not whole-kernel ABI approval or a measurement of Y07's kernel. Private
`context-drain-stock-hz-20261028.json` SHA256 is
`e667ec04bc819f5829e361cacbd1a4f765365c312e0e3eba5d154f63fec2e4d2`.
Y02's boot ID remains `93a6d3fb-aeb5-46c2-bd8b-c1fbf63b8d3a`.

## Tests And Build Evidence

`test_g17_context_drain.py` compiles the actual constructor table, complete
constructor, partial unwind, full destructor, list removal, JD cancellation and
production tracker. Kernel PM, scheduler, waitqueue and workqueue services are
instrumented boundaries, not hardware emulation.

Fifteen candidate cases pass ASan/UBSan: ordinary drain, initialization failure,
failed admission, late constructor, repeated close entry, legacy-list removal
before work completion, freed context before PM return, concurrent live drain
and close, final-signaller race, pending jobs/scheduler/work, physical/ring
refusal and three clock boundaries. The old constructor and six mutations fail
their intended assertions: early close-lease return, omitted publication gate,
missing workqueue join, missing ring guard, missing final signaller join and
double clock read. Test lock assertions track the calling thread's ownership;
another legal concurrent mutex owner is not mistaken for a caller-held lock.

The earlier draft aggregate `compile-only-y0esbf6n` retains the double clock
read and is NOT final. The completed corrected modular build is:

```text
/srv/wpe-build/research/mali-g17/compile-only-amaqu_zn
aggregate SHA256 5a6451a48050f3af1fc1d716b97ecadff3c69fd09826bf10f465f932e6a412e9
receipt SHA256   9379e8ee22f5f4a6ca630e1c3e1fa638f858e30fbf9c233a9dc780183fc72313
```

It uses pinned GCC10.3,6 workers, `CONFIG_MALI_BIFROST=m`, no historical-config
override. Source/controller/toolchain postchecks are true. There are no new
undefined symbols compared with the preceding fence-owner aggregate.

The actual ARM64 inspector verifies inherited fence/reset/counter edges, both
admission hooks, constructor rollback, real workqueue/condition joins, close-end
after PM idle, drain after ring retirement and single-snapshot clock loads.
The corrected code has one jiffies load in live drain, and two in all-drain
(deadline creation plus final remaining time), instead of2/3 in the draft.
`test_g17_context_drain_object.py` mutates private aggregate copies; the retained
draft also serves as the real double-clock-read negative control. All17 controls
are refused. This is native call/instruction evidence, not hardware approval.

Private logs use `context-drain-` under `/srv/wpe-build/chromium-pen/logs/`.
The first full npm run correctly refused input changes made while refining the
tests; it is preserved as failed. The subsequent stable-input
`context-drain-npm-test-20261028-b.log` run exits0, explicitly including all15
new source cases. `npm run check` exits0 with the existing cnpm recommendation.
The final byte-binding report confirms current patches/overlays, source test
inputs, actual aggregate and native inspector match their receipts:
`context-drain-final-binding-20261028.json`, SHA256
`d8cd35b7b7f7c8ba094cead721b143dbed14083b84ddbcd9189978a9f40c1e78`.

## Still Required Before New KO Admission

No new KO is linked, loaded or installed. Orange is offline at the inventory;
Y02 and Y07 are online, and Y07's stock Mali/application are untouched. Existing
source kits remain bound to their original binaries, not retroactively relabeled.

The barrier is not yet permission to release the global reset module/PM token.
The counter backend's privileged context owns an extra runpool reference until
`kbasep_js_release_privileged_ctx()`; software job cancellation cannot simply
steal it. Correct terminal ownership transfer and creator-side no-double-put
must be implemented and tested, along with counter/adaptor callbacks and normal
job PM return on a permanently quiesced device. The independent power-domain
owner must also distinguish proven stop from unresolved physical ownership.

Continue those actual owner paths, explicit new-target link/admission and native
worker deferred-fence handling, then real load, browser, sleep/wake, failure and
unload tests. Do not increase timeouts, clear reference counts or relax loading
gates to turn an incomplete drain into a passing result. GPU/browser/media,
multi-device and public-source/license goals remain active.
