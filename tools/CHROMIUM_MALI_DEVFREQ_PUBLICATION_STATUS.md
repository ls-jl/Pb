# Mali Devfreq Publication And Runtime Resume

## Scope

2026-10-28, based on `e431a23`. Continue GPU-primary Chromium on the supplied
stock non-Android kernel without replacing the system kernel, installed runtime,
user data or stock Y07 driver. This is a source/ARM64 aggregate correction, not
deployment or completion of fatal devfreq retirement.

Three concrete production defects are addressed by patch0034:

- `kbase_devfreq_work_init()` publishes its queue pointer before `INIT_WORK`.
  A concurrent runtime callback can enqueue an uninitialized work item.
- `kbase_device_runtime_resume()` records resumed state and starts metrics/
  queues RESUME even when the platform power callback returns an error.
- `kbase_devfreq_work_term()` passes NULL to `destroy_workqueue()` on an empty
  queue. The supplied kernel's destroy function does not accept NULL.

## Correction And Tests

Allocate the queue privately, initialize its work item, then publish the pointer
and initial request/acted state under the same hardware-access lock used by
enqueue and term. No initialization write follows publication. Term clears the
pointer under that lock and joins a non-NULL queue outside it; this does not
claim concurrent callers all wait for an already-running destroy.

A nonzero runtime power callback result returns immediately, preserving the
original error and skipping resumed-state publication, metrics start and
devfreq RESUME. Successful and absent-callback behavior stays unchanged.
No devfreq suspend-count or foreign PM reference is adjusted in this batch.

`test_g17_devfreq_publication.py` replays the production patches and executes
the actual enqueue/init/term/resume bodies under ASan/UBSan. Five old failure
controls reproduce; 36 candidate cases cover both optional DVFS/devfreq services,
each independently and neither. Four private source mutations fail the intended
assertions. Workqueue, locking and power services are explicit host boundaries;
the unlock hook exercises request arrival at publication, not kernel scheduling.

`g17-devfreq-publication` inherits all preceding source, counter, context,
sampling and PM gates and adds0034, without changing private struct layouts.
The supplied clean reference remains `acdf68dc443a7c9a68be769abc6cf4d85617f283`.

```text
/srv/wpe-build/research/mali-g17/compile-only-op0m3sj4
aggregate SHA256 b2ca37af849b2d7358e8defd46675371483b6d387a7caf7c3c82516a5082e4b9
receipt SHA256   c33d9b1d2076a6fec1af6fc7c7589d83423db27bf0eca21cbd37631b91ab1a81
```

Pinned GCC10.3 ARM64 JM, six workers. Source/controller/toolchain postchecks
pass; undefined imports are unchanged from the preceding PM-drain candidate.
No KO was linked or loaded. `verify_g17_devfreq_object.py` checks the actual
nonzero-error branch to the return epilogue, initialized-work/publication order,
real worker address relocations, locked detach and conditional queue join.
Its 48 native instruction/relocation mutations and parent-target refusal pass.
These are deliberately pinned GCC/JM templates, not generic ABI or full
control-flow proof. Optional configurations require the source execution tests.
Inherited native PM/counter/context checks also pass.

The stable-reference `npm test` run passes, including the new source fixture;
`npm run check` exits0 with the existing optional cnpm advisory. Private evidence
is `/srv/wpe-build/chromium-pen/logs/devfreq-publication-*`.
The final binding verifies the tested method bodies against the actual staged
compiler sources, current patch/controller inputs, native aggregate and unchanged
imports. `devfreq-publication-final-binding-20261028.json` SHA256:
`e05a89c90e28eba3d3e4391379c58645802be3b2f7150c482f14af3d275943eb`.

## Remaining Devfreq Ownership Work

This does not fix the separate registration/profile lifetime or fatal producer
drain. In the supplied core, `devfreq_remove_device()` calls `device_unregister()`;
external references can delay the final release and `profile.exit`. The Mali
profile is embedded in `kbdev`, and its callbacks are module text. An add-device
error can arise either before registration or after asynchronous removal, so
an ERR return alone cannot prove that callbacks no longer exist.

Do not unblock final reset/module return with a guessed timeout, field clearing
or an unconditional self-pin. The next batch must give registration storage and
late callbacks independent ownership, close callback admission and join active
calls before Mali detach, including failed initialization. Prove which object
and module keep each late callback alive; unknown release must remain retained
and bounded, not reported as cleaned up.

The suspend/resume queue also needs explicit reference accounting: the core
increments/decrements suspend_count before operations that can fail. A failure
is not proof that no reference changed. Preserve foreign counts, prevent blind
retries, join the queue and governor activity, then complete the final reset PM/
module-owner return. The new publication fix does not solve these obligations.

## Devices And Delivery

Read-only inventory confirms Y02 and Y07 online, AArch64/5.10.160; Orange is
offline. Y02 has no Mali node outside an owned session; Y07 retains its existing
Mali node and application. No input injection, package install, module operation
or browser launch occurred in this batch. Old matched source kit/runtime remain
unchanged; do not relabel them as the new candidate. Fault, physical power,
browser performance and per-SKU acceptance of this aggregate remain pending.
The complete Chromium/input/capture/MPP/WebRTC and lawful-delivery goal remains
active.
