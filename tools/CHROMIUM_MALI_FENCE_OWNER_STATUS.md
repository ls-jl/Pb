# Stock Mali Output Fence Ownership

## Scope

2026-10-28, based on `7986e01`. GPU remains the primary Chromium development
target; WPE/runtime/data and stock kernels are unchanged. This batch repairs a
prerequisite for safe driver teardown, not the whole reset recovery path.

The pinned non-Android source is
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`,
revision `acdf68dc443a7c9a68be769abc6cf4d85617f283`. Only private staging
receives patches; the reference checkout is not edited.

## Reproduced Bug And Repair

JM `kbase_sync_fence_out_create()` does not retain its stream FD. Its exported
sync_file can therefore outlive both stream and Mali device files. Previously
the fence referenced module-owned ops/name callbacks without its own module
reference. Finishing jobs or closing the device is not permission to unmap
those callbacks.

Patch0029 and three GPL-2.0-only project overlays:

- Refuse new fences outside `MODULE_STATE_LIVE`; pin before publication and
  return that pin on allocation failure.
- Embed the existing dma_fence in an allocation with an independent RCU head.
  Actual configured headers assert the 16-byte head/embedding offset.
- Bind `.release` to a measured ARM64 assembly tail transfer into core
  `call_rcu`. There is no module return instruction/address left in this
  release path once the callback can drop the last reference.
- Free the allocation in the RCU callback and then return its module pin.
  `kbase_driver_exit()` uses `rcu_barrier()` to join callbacks before unmapping.
- Reject unsupported CSF/old fence interfaces and unvalidated CFI rather than
  silently substituting a C wrapper with an unproven return lifetime.

A normal C release wrapper is insufficient: its queued callback could drop the
last pin before the wrapper has returned. Likewise a final module_put in an RCU
callback needs the exit barrier while that callback is still returning.

## Tests And Native Evidence

`test_g17_fence_owner.py` compiles actual allocator/free, full ops table,
factory, output sync_file creation, atom removal and driver exit. Ten candidate
cases pass ASan/UBSan: held/duplicated FD, close ordering, sync_file/FD/allocation
failures, COMING/GOING/module-get refusal and exit racing the final callback.
The old source reproduces the missing pin. Four mutations reproduce missing
pin, missing LIVE gate, allocation rollback leak and missing exit barrier.
Kernel RCU/FD/allocator services are explicit host boundaries; the host release
adapter is not evidence for ARM64 instructions or real kernel scheduling.

`test_g17_fence_object.py` verifies the actual aggregate and rejects14 controls:
missing allocation/pin/rollback/free/put/join calls, ordinary call instead of
tail branch, wrong embedding offset, incorrect callback relocation, unbound or
incorrect-width ops pointer, put-before-free, old target and digest mismatch.
The inspector checks exact20-byte instructions and callback relocations, the
ops+48 binding and all inherited MMIO/reset/counter guards.

The independently extracted Orange/Y02 stock Images have SHA256 respectively:

```text
ec6bb49633f8041467bebd949231ccd1f7c50d3682b862a1437e2fea94841459
c3901a36375d603a2cfac9cda840a33cbe9904580b7d4e6242bc63b9da0a9e1b
```

Re-reading real PREL32 export tables confirms `call_rcu` and `rcu_barrier`, both
without namespaces. Both core `dma_fence_release` implementations use fence
refcount+56, ops+8, release+48 and return to core after the indirect call. This
is selected-field evidence, not whole-kernel ABI approval or a Y07 module plan.
Private evidence: `fence-owner-stock-fields-20261028.json`, SHA256
`335c0f739f7dc30bb9bc4dca711e289119cb76aaf2fe8804ba278f26c9a6f746`,
under `/srv/wpe-build/chromium-pen/logs/`.

The first historical-config compile refused `-Werror=address`; a local module
pointer fixes the warning without suppressing diagnostics. Its successful
diagnostic aggregate is `compile-only-d93062ab`, SHA256
`fdb8ad94714dd356f41755da7d1337a6bf5e0a932c637e03e5f22e98c2bbb41f`.
This historical configuration still has built-in Mali selected: it is NOT the
production modular link input. The separate completed modular-config build is
`/srv/wpe-build/research/mali-g17/compile-only-lknqbam5`, with
`CONFIG_MALI_BIFROST=m`, `historical_config=false`,6 workers and pinned GCC10.3.
Its aggregate is byte-identical to the diagnostic aggregate above; its own
receipt SHA256 is
`feab71d9904f6996c92ff8aa3c6f46172158c525b174dd8f611010030aeed0e7`.
Source/controller/toolchain postchecks are all true. Actual ARM64 verification
and14 negative controls pass against this modular receipt independently.
Compared with the admitted old ACK object, the only additional undefined
symbols are the two measured stock RCU exports, not new OPP/core kernel APIs.
Raw compile, source, object and repository logs use the `fence-owner-` prefix
under `/srv/wpe-build/chromium-pen/logs/`; receipts remain in their original
build directories and are never edited to claim newer source coverage.

The full `PEN_G17_SOURCE=<pinned-tree> npm test` run exits0, explicitly including
the new actual-source sanitizer suite (not merely the default source-free CI).
`npm run check` exits0 with the existing optional cnpm recommendation.
No Chromium/WebKit or AMR build is needed for this source-only driver batch;
there is no changed engine/runtime package to install.

## Remaining Work And Hardware Boundary

No new KO is linked, installed or loaded by this batch. Production worker
hashes, the accepted old module set, WPE and user data remain unchanged. Source
and receipt gates continue to say loading/hardware acceptance is false.

Next steps remain substantive, not another unchanged probe:

1. Track contexts through actual job/workqueue teardown; the legacy device
   list removes a context before that teardown and is not a global barrier.
   Account for in-progress/late constructors and closing contexts.
2. Return only owned PM/protected-mode/reset references after proven software
   retirement and physical quiescence; do not steal normal powered-off counter
   refs or clear unknown power ownership merely to permit unload.
3. Extend explicit link/admission and native owner handling for the new target;
   preserve compatibility checks and wait for legitimate deferred fence refs,
   rather than force-remove a nonzero module reference.
4. Verify a real retained sync_file across device/stream close, callback drain
   and normal unload on an admitted device; then repeat browser, sleep/wake,
   exit and failure-path tests. Y07's stock Mali is never replaced/unloaded.
5. Create a newly matched source kit for any subsequently accepted binary.
   The previous source kit remains paired only with its original old KOs.

The three-device matrix, Chromium UI/IME/media/MPP goals and public-license
requirements remain active. A module compile or host test is not GPU/browser
acceptance and is not final public-release approval.
