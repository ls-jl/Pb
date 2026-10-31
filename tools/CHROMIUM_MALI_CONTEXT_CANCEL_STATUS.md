# Mali Context Cancellation, Admission And Close Ownership

2026-10-28. `g17-cancel` wires fatal cancellation of published, non-closing
contexts before ring return, with references that exclude constructor/close
races. It rejects later JD admission without requiring an already powered GPU.
This remains compile-only: global PM/counter/owner recovery, real fences and
stock hardware admission are unfinished. No KO, browser or AMR is installed.

## Implementation

Patch0024 supplies native integration only. The unique implementations are
`chromium/driver-overlays/pen_mali_context.c/.h` and the canonical PM client.
Kbuild explicitly selects the context object with `PEN_MALI_OWNED_CONTEXT=1`;
the target defines `PEN_GPU_STOCK_CONTEXT_CANCEL` along with the preceding
owned-PM/quiesce/ring guards.

- Constructor initializes reference/wait/cancel state before partial unwind is
  possible, and publishes readiness only after all context initializers succeed.
  A linked but partially initialized context cannot be selected.
- The fatal worker requires physical off plus IRQ/MMU drain, then queues context
  cancellation **without GPU/PM/device-list locks**, before returning ring atoms.
  Closing/unready/already-seen contexts are skipped. Late publication cannot
  accept new JD work after the admission latch; closing owners retain teardown
  responsibility. No weak `filp` reference is acquired or resurrected.
- Context selection/ref acquisition and close exclusion use `kctx_list_lock`.
  Closing first removes readiness, prohibits new references, then waits for
  existing references. Final decrement/wake runs under the same device mutex;
  close rejoins that signaller before context/waitqueue memory can disappear.
  A zero count alone is not the whole lifetime barrier.
- `kbase_jd_cancel_context()` contains the real existing JS/soft-job/timer/debug
  cancellation body, serialized once by a context-owned mutex. It does not wait
  for GPU jobs. Existing `kbase_jd_zap_context()` invokes it and then performs
  the real context drain wait. Normal close and fatal cancellation cannot issue
  duplicate cancel operations.
- Fatal cancellation wakes each atom-completion queue so blocked submitters can
  observe the admission error without faking atom completion or changing counts.
- `pen_mali_pm_job_error()` is non-sleeping and allows healthy idle GPUs; unlike
  the MMIO gate, lack of current power is not itself an admission failure. It
  preserves a domain/platform first error and refuses closing/unbound state.
- The whole JD submit path checks entry, locked acceptance and busy-ID reuse.
  A fatal error also ends the reuse wait. Busy atom metadata is not overwritten:
  flush ID is stored only after reuse is safe and admission still qualifies.
- File release now joins cancellation references **before** debugfs/memory-profile
  teardown. `kbase_destroy_context()` also joins before its PM/teardown callbacks,
  covering internal callers; repeated joins cannot acquire new references.

## Source And Concurrency Tests

41 candidate case executions under ASan/UBSan:

- 6 context cases cover normal/repeated cancellation, late publication, closing/
  unready exclusions, missing physical proof, concurrent close and real file
  release ordering. The forced zero-before-wake window shows why the final
  signaller mutex join is needed. Cancellation returns without waiting for jobs.
- 6 cases execute the **whole actual JD submit function**, including entry/copy/
  second-atom/reuse-wait failures, normal acceptance and bad userspace input.
  Invalid/busy atoms are not falsely marked complete or overwritten.
- 16 actual reset-worker cases enforce physical drain -> context cancellation ->
  ring return and preserve retained leases on any failure.
- 13 coupled actual PM/domain/supply cases include healthy idle admission under
  held locks, missing binding, latched domain errors and closing refusal.

Six source controls fail as expected: removed final-signaller join, old file
release ordering, two old submission paths, old worker ring-before-context and
old runtime resume acceptance. These are controlled source-level observations,
not native UAF/IRQ/fence reproductions. Kernel queues/layouts, user copy, scheduler,
PM core and hardware remain explicit fixture boundaries. No whole context
constructor/teardown or real GPU is executed by the host fixtures.

The previous32 ring/wait cases,25 real-inline PM cases and40 compile guards also
pass. Source-dependent cases are explicit runs, not implied by npm alone.

## Artifact Evidence

| Final artifact | SHA256 / location |
| --- | --- |
| Mali build | `/srv/wpe-build/research/mali-g17/compile-only-h99acxkh` |
| ARM64 aggregate | `4f758bd656f5e864ac342e3586be251813f84091b3bf3c14b7e718fef13e28a2` |
| Build receipt | `e3c91ee209e8e1f849b3dc9393d4a2dec8af3ee1c765cbbdfa43196087a0c89d` |

The first `compile-only-gdj6jp7a` draft lacks the early file-release barrier and
is superseded. The actual final file entry inlines into `kbase_release`: lifetime
call66908 precedes debug teardown66916/66924 and context destruction66932.
Fatal drain/context/ring calls are161644/161676/161740. Native inspection checks
actual BL/B instructions, not only symbol names or relocation tags.

`verify_g17_mmio_object.py --context-cancel` additionally checks constructor,
destructor, reference/wake, nonblocking cancel and JD admission calls. Its two
destroy mutex-lock/unlock pairs and five JD guard call sites are specific to
the pinned GCC10.3 profile, not generic compiler-independent counts. Linear
addresses are not executed control-flow or native lifetime proof.

Seven object controls reject the actual incomplete v1, removed worker/constructor/
file barriers, missing signaller join, missing admission and object mismatch.
Earlier ring-object controls also pass. `mali-cancel-source-object-binding-20261028.json`
binds the selected patch/controller inputs and tested PM/context sources to the
final object; source/toolchain postchecks pass. Shared helper interfaces and
undefined imports are unchanged, so no unchanged helper is rebuilt.

Full repository test `pen-cancel-repo-test-20261028.service`, invocation
`e0e8496491cd4d76853013bf9e7e739f`, reaches terminal exit0 at2026-10-28 03:12:36
CST. Final build `pen-cancel-mali-build-v2-20261028.service`, invocation
`4623f77f8a76444387214df87f90f8e9`, reaches terminal exit0 at03:13:12.
The final file-order/source/object cases run separately after that refinement;
do not imply the earlier npm invocation executed those additions.
`npm run check` exits0 with the existing cnpm advisory; hardware skips are pending.

Evidence is local under `/srv/wpe-build/chromium-pen/logs/`: the
`mali-cancel-context-final-v2`, `mali-cancel-submission-final-v2`,
`mali-cancel-worker-final`, `mali-cancel-admission-final`, object/binding and
build/npm/check receipts, each suffixed `-20261028.json` or `.log`.

## Remaining Mandatory Gates

- Closing contexts still rely on normal cancellation/PM progression. Resolve
  the failed-device/system-suspend resume wait while preserving logical PM
  accounting; skipping closing contexts is not full global drain acceptance.
- Verify actual JS/JD/fence/counter completion and finish global reset PM/module
  lease return. Handle a fault that stalls the initial counter-disable itself.
- Return or explicitly retain failed clock/supply owners, prove remaining stock
  ABI and then test real module, GPU/browser, sleep and unload on eligible pens.
- Include this exact patch/overlays/config/build inputs in corresponding GPL
  source. Historical source companions do not cover the new candidate.

WPE/user data and Y07's stock driver remain untouched. The full GPU-primary
browser/media adaptation, per-SKU performance and public release remain active.
