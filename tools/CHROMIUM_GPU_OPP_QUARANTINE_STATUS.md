# OPP Rollback Ownership Beyond Device Teardown

2026-10-19, source-only candidate0010, following the separate
[platform regulator quarantine](CHROMIUM_GPU_REGULATOR_QUARANTINE_STATUS.md).
No runtime, AMR, installed module, device or WPE/user data is changed.

## Actual Failure And Repair

The0003-0009 rollback ledger is embedded in `kbase_device`. Persistent failure
keeps a module/device/table reference, but the real owner can subsequently be
freed: its ledger, table pointer and release responsibility then disappear with
that object. Earlier tests only retry term while their stack owner still lives;
that is not acceptance after actual owner destruction.

`0010-g17-retain-opp-rollback-outside-kbdev.patch` adds independent storage:

- After checking closing/retained state and acquiring the existing checked
  transaction module guard, reserve one small heap object before the first OPP
  lookup or hardware IO. Allocation failure returns `-ENOMEM`, puts that guard
  and performs no lookup/enable; a later retry can succeed normally.
- Reuse the reservation across successful transitions and late failures. Do not
  allocate on every frequency change or during teardown's failure handling.
- Term waits for the broker lock, marks closing and retries the exact failed
  rollback enables. Unregister the helper callback before detaching its owner.
- If returns still fail, transfer the reserved object, retained handles/count,
  remaining OPP table reference, a device reference and the **already acquired**
  module guard to a mutex-protected module list. Clear the embedded pointers and
  ownership bits; do not put the transferred module guard.
- Free unused reservations under the state lock. Repeated term has no dangling
  reservation or duplicate transfer. Detached records contain no `kbdev` pointer,
  worker or callback into the old GPU.
- A nonempty list rejects fresh `power_control_init()` before resource lookup,
  and rejects other broker transactions before allocation/lookup. Repeated
  rebinds cannot grow the failed population. Concurrent already-admitted GPUs
  remain bounded separately; this is not a global one-GPU assumption.

These are rollback references on **OPP-owned handles**, not platform enables;
0009 retains the separate platform consumer. No kernel-private counters or
opaque OPP fields are used in the driver. New fields append to private state;
the new internal function is not exported as a kernel API.

Quarantine retains resources and can leave power enabled until reboot. It does
not mean recovery, successful release, unload availability or physical PM
acceptance. There is no late unconditional module pin, retry timer, forced
unload or runtime autoload change.

## Tests And Limits

`test_g17_opp_quarantine.py` verifies exact migrated source hashes, replays0001
through0009 for the control and adds0010. It compiles actual broker, helper,
core term and Linux OPP set-rate/put functions together under strict warnings,
ASan/UBSan and pthread boundaries. Original source notices remain in generated
translation units. Kernel IO, table/clock/module/device resources and callback
unregister boundaries are instrumented; this is not execution inside Linux.

There are68 invocations per variant, covering:

- One/two supplies, both enable failures, bandwidth rollback, full/partial
  persistent disable failure and recovery before term.
- Allocation failure before IO, allocation retry, going-away and uninitialized
  rejection; same-task duplicate and foreign-task helper rejection.
- Thirty-two repeated valid transitions without another reservation or enable;
  late voltage/clock/bandwidth failure preserves committed ownership.
- A paused OPP transaction overlapping term; close must wait, and later broker
  calls must perform no lookup.
- Repeated term, **real heap free of `kbdev`**, then independent inspection of
  retained records/table/handles. Another initialized broker is rejected sixteen
  times after quarantine, without allocations or OPP lookup.

Five0009 controls lose their embedded failed-reference metadata. The0010
candidate loses none: five cases retain independent records holding six failed
consumer references in total. Normal/recovered cases free their reservations;
module/device/table references agree with retained ownership. The whole retained
table keeps its handles, including supplies already disabled in a partial unwind.
Retained objects
remain reachable, not hidden from the report or relabeled as freed.

The initializer's new early gate is compiled, but this fixture does not execute
full `power_control_init()`, Linux probing, monitor teardown or simultaneous
platform/OPP hardware failures. Independent earlier tests cover those modeled
boundaries, not real kernel concurrency. The old reference fixture is shared,
not copied; its separate45 patched scenarios and two expected negative controls
are rerun with unchanged behavior.

Run against the read-only original source:

```sh
python3 chromium/tests/test_g17_opp_quarantine.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

Private final report `g17-opp-quarantine-20261019-d.json`, SHA256
`26a0ce5c92ae13ba719e7b31bfa83e02f2d16d162f91d2b27d2f460e53d876cb`.
Earlier52/56/68-case reports a/b/c remain historical, not overwritten. Reference
recheck `g17-opp-reference-boundaries-recheck-20261019.json`, SHA256
`c56c28833cc51a72c37fc2f1105476b713d81cf40caa044533e643315bf94e06`.

## Explicit Remaining Failure

The same fixture reproduces a **different, unrepaired** fault: after a successful
OPP transition, old Linux `dev_pm_opp_put_regulators()` ignores disable errors
and continues putting enabled handles. Four fixture invocations across one/two
supplies retain this witness in both variants; `active_puts` is nonzero and the
report explicitly says `committed_disable_failure_repaired=false` and
`resource_cleanup_accepted=false`.

The exact implementation is `drivers/opp/core.c:1824` in the matched source,
file SHA256 `73acf11ba828a5310eee33b3a19def7406be56471a438d7958a88e1707895554`.
Its void API cannot report a failed per-handle return to the driver. Rollback
quarantine does not repair it, and platform references cannot compensate for it.
A checked teardown/retention contract needs its own kernel-source/ABI review and
failure tests; do not use private structure access, change counters or pretend
the old void API succeeded. Driver deployment remains blocked by this defect.

The following [kernel-owned API candidate](CHROMIUM_KERNEL_OPP_SAFE_RELEASE_STATUS.md)
starts that separate contract with actual-function failure tests. It does not
yet replace G17's call site or retroactively accept the old-API witness above.

## Compile And Delivery

The controller replays0001 through0010 in new outputs against unchanged migrated
revision `acdf68dc443a7c9a68be769abc6cf4d85617f283`, six compile jobs/one aggregate
link. Both receipts revalidate source, config, patch/controller and toolchain
inputs unchanged. No old tree, config or build output is overwritten.

| Compiler | Private output | AArch64 aggregate object SHA256 |
| --- | --- | --- |
| Clang18 | `compile-only-z1e4ft3_` | `018e257d7fd37b41461462c25eeb5bb9d0dc1cc2ec79ca9ed6f95aead890ed60` |
| Matched GCC10.3.1 | `compile-only-apabexfu` | `ce1b9bf9b23ec1eda6cdee4130a18edbb3b0bf24f398d2b3e8eafefd0aac6004` |

Receipt hashes respectively:
`953f2521d90e73f1f92a7acfa63d0c42de62655bf7df90b0cef8af7095e8e30e`
and `5890ac6ed069576b9a7755a6ada09d889480eab300e176f14bcb8950dbc9d104`.
Patch SHA256:
`a41dd3f06a2181c92644cbffc94065340f715ef3e3f1da9d5c79559dea2f8fdd`.
GCC comparison adds the internal quarantine query and no undefined imports;
changed instructions/relocations/data remain recorded, not called ABI equality.
Comparison `opp-quarantine-object-comparison-20261019.json`, SHA256
`a9a04af8e77b98a5d4a5117f5116c9eb8c225e7554e8dfb48324bbb740b59817`.

These are relocatable objects, **not KOs**: no modpost, matching stock export or
layout closure, module metadata, load/unload, physical power or GPU/browser test.
Existing-device-only delivery remains. Public GPU, codec patent, sandbox and
full browser acceptance are still separate gates. Source patch notices and the
original GPL/exception texts remain unchanged; no private blob is added.

Full `npm test` exits0 with `check_repo: all checks passed`; private log
`/srv/wpe-build/chromium-pen/logs/g17-opp-quarantine-npm-20261019.log`, SHA256
`45ceaf8abb9d388e6e8a2017fe5c711a8cba39c6e25d42fea93a64a0e3815007`.
External driver tests above run separately against explicit pinned inputs; npm
does not download those sources or certify a kernel driver. `npm run check`
exits0 with the existing optional `cnpm` recommendation/Node deprecation, not a
warning-free environment acceptance.

Rollback is a separate source replay ending at0009, never editing the reference
tree or replacing an installed module. WPE/default packages remain untouched.
