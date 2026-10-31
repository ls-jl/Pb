# Mali Fatal Sampling Producer Drain

## Scope

2026-10-28, based on `bef51ec`. Continue the stock non-Android GPU driver work,
without replacing boot, kernel, persistent DT, installed engine or user data.
This is a prerequisite of global reset retirement, not permission to load a
new Mali cohort or an assertion of completed Chromium GPU adaptation.

The previous fatal reset path stopped the hwcnt backend but did not join the
vinstr/kinstr sampling producers before context cleanup. Ordinary suspend alone
is insufficient: its matching resume, interval ioctl or rescheduler can rearm
periodic sampling. Its nesting also belongs to other normal PM callers.

## Implementation

- Patch0032 adds a separate, mutex-protected `pen_failed` state to each sampling
  context. The contexts are zero-allocated by their original constructors.
  Normal suspend counts are neither borrowed, cleared nor decremented.
- New private `kbase_vinstr_fail()` and `kbase_kinstr_prfcnt_fail()` APIs first
  seal rearm, then join the timer, then join its worker outside the context
  mutex. Joining work before its timer would permit a final timer callback to
  enqueue another worker. Repeated calls remain safe.
- Gate ordinary resume, rescheduling, and vinstr interval changes. Kinstr's
  client interval changes already pass through its gated rescheduler. Timer
  callbacks remain covered by the timer join, including callbacks already in
  flight; no periodic producer can rearm after stop returns.
- `pen_mali_instrumentation_stop()` requires FAILED, proven physical stop,
  GPU off and no pending/owned reset counter disable. It marks completion only
  after both adaptors stop. The serialized reset worker invokes it after failed
  counter-disable return and before context cancellation/drain.
- The existing hwcnt failed latch still prevents backend re-enable. The new
  state governs periodic sampling; it is not new hardware-DMA acknowledgement
  and does not bypass the counter, IRQ/MMU or physical-stop proof.
- Explicit `g17-instrumentation` inherits the client-error, privileged, context,
  fence and counter gates. Implementation is one project overlay plus an
  upstream patch, not a second editable kernel tree.

## Evidence

`test_g17_instrumentation.py` stages the clean pinned reference and applies the
real production patches. It executes the actual adaptor suspend/resume,
rescheduler/interval/failure methods and reset quiesce body, with explicit
timer/work/RPM/IRQ/counter boundary fixtures. The existing watchdog dump-disable
body is also executed to check timer-before-backend disable and idempotence.

The 24 candidate backend/scenario pairs pass ASan/UBSan, including normal rearm,
retained normal nesting, maximal counts, repeated failure, a last timer callback
queuing work during cancellation, worker rescheduling during join and a real
pthread resume racing the failure join. Physical/counter failure does not enter
context cleanup. The two old reset controls reproduce live sampling producers;
ten private source mutations fail their intended assertions. Kernel timer/work
execution and hardware counter/DMA completion are boundaries, not claimed host
coverage of the full kernel or a device fault test.

Pinned GCC10.3, modular driver, six workers:

```text
/srv/wpe-build/research/mali-g17/compile-only-aslureo7
aggregate SHA256 f90f912bd3dc3609815eea0d89fa29953836086d9c84f88067bed9e1387ca571
receipt SHA256   d1cb3d1cb6e068ddfc3ba7400a6c6095666ef133e78f138d2fd6c75d10c3e791
```

Source, controller/patch and toolchain postchecks are true. Undefined imports
are unchanged from the preceding `g17-client-error` aggregate. This remains an
aggregate-only build: no new loadable Mali KO or browser package was produced.
The first attempt, `compile-only-l7gdg1v4`, failed because the new kinstr prototype
was missing. The declaration and a source header gate were added; that failed
receipt is not promoted or overwritten.

`test_g17_instrumentation_object.py` checks real AArch64 call opcodes/relocations,
counter-stop/adaptor-stop/context ordering, and timer-before-work joins. For the
pinned compiler/config it checks the actual terminal-byte store under the
mutex and ordinary resume's conditional branch for that byte, rather than the
normal suspend count. Thirty native negative controls reject deleted calls,
swapped joins, unowned module puts, missing/cleared latches and inverted/missing
resume branches. Inlined interval/rescheduler gates also require the source
tests; this is not general control-flow, DMA or physical scanout acceptance.

Private logs and source/native reports are
`/srv/wpe-build/chromium-pen/logs/instrumentation-*`.
The stable-source `PEN_G17_SOURCE=<reference> npm test` run exits0, as does
`npm run check` with the existing optional cnpm advisory. All 49 compile guards
pass, and the inherited client-error and privileged-object controls still pass.
The final binding checks that the methods actually compiled are byte-identical
to the methods exercised by the source fixtures. Report
`instrumentation-final-binding-20261028.json` SHA256:
`8102643472ba7e1b08d91b5c0addef4cec5bdf58486c9733cfc674e25615bf70`.

## Remaining Gates

The subsequent [PM wait/drain batch](CHROMIUM_MALI_PM_DRAIN_STATUS.md) addresses
the logical PM waiters, worker joins and early waitqueue publication below.
It still retains the failed reset's final references and deployment gates.

No new driver is loaded on Y02/Y07. Their ADB identities are inventoried; Orange
is offline. Y07's stock Mali and existing app remain untouched. The previous
helper/source kit and admitted runtime remain paired with their old modules.
Do not replace one member of that cohort with this aggregate.

Global reset PM/module references remain held. Next, make PM waiters observe
permanent failure without pretending a successful reset; stop/join poweroff and
PM/protected-counter work, preserve each real disable owner, and then publish
failed-but-retired permission before returning only the reset's own references.
The reset workqueue join, module-return lifetime and exported-fence RCU barrier
must remain intact. A counter/adaptor stop alone must not unblock storage
retirement or normal hardware powerup.

Also audit initialization publication: JM late init currently initializes
`reset_wait` after PM powerup, while reset work is prepared earlier. Move/verify
the waitqueue initialization before interrupt-visible failure paths, and do not
reinitialize an already observable waitqueue. This remains unmodified here.

After source/native acceptance of that whole path, link and admit the matched
driver/helper/factory, update its source kit and native supervisor, and perform
real browser, failure, sleep and removal tests per SKU. GPU/MPP/media/input/UI
and public release goals remain open; this batch is not their acceptance.
