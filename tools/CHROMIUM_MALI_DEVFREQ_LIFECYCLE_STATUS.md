# Serialized Mali Devfreq Lifecycle

## Scope

2026-10-28, parent `32ecdd3`. Patch0037 extends the owned-reference candidate
with one per-device init/term/fatal-drain mutex. It is not a new installed KO or
browser release. The complete GPU-primary Chromium goal remains active.

## Production Changes

- Initialize lifecycle state at the start of device miscellaneous setup, before
  hardware probing or reset/runtime-PM work can expose a failed device.
- Append private state at the end of `kbase_device`; existing fields, including
  patch0036's queue ledger, retain their offsets.
- Serialize whole devfreq initialization, ordinary teardown and fatal drain.
  Check permanent PM error before initialization and again before publishing
  success. A late error joins the newly created client under the same mutex.
  Failed initialization or teardown permanently closes subsequent admission.
- Close queue admission before joining cooling, OPP notifier and suspend/resume
  work. Record helper unregister errors separately from the now-detached client
  pointer. Repeating teardown does not unregister the same registration twice.
- Fatal drain requires PM-drained proof both before and after client cleanup.
  Only zero detach error and absent client/workqueue/owned suspend reference
  permit release-publication of the client-drained marker. Its reader uses an
  acquire load. The marker alone is **not** physical/global retirement proof.
- The actual reset coordinator invokes devfreq drain only after successful
  context and PM drains, outside GPU/PM locks, and propagates its error.

Unknown core unregister/release ownership remains independently retained by the
helper, not reported as successful cleanup. Exact successful-add ownership is
still a precondition of its API. No stock GPU replacement, counter rewrite,
forced module load or timeout-based release is introduced.

## Source And Native Evidence

The actual patched init/term/work/drain functions execute with the real owned
helper in ASan/UBSan fixtures: 15 positive cases, two old publication failures
and nine source mutations. Real pthread contention covers init-vs-drain,
term-vs-drain, drain-vs-term and double drain; hooks verify that the first caller
already holds the lifecycle mutex before the competitor begins.

The extracted production reset coordinator has 11 success/error cases and five
mutations. It proves service ordering, lock boundaries and error propagation;
physical PM and kernel services are explicit mocks, not hardware execution.
The 55 compile guards pass and require the explicit `g17-devfreq-lifecycle`
target with all inherited gates and the three new entrypoints.

Pinned GCC10.3/JM ARM64 checks refuse 116 lifecycle instruction mutations,
80 inherited reference/ACK mutations and 46 inherited PM mutations. These
checks cover actual lock arguments, initial/late failure gates, constructor
ordering, detach result, release/acquire marker and coordinator calls. They are
specific instruction templates plus real-source tests, not whole-kernel ABI or
physical recovery proof.

The first PM-negative test selected an already-PM-enabled artifact as its old
control; its outer negative assertion correctly failed. The retained
`invalid-control` report records this selection error. The corrected run uses
the instrumentation-only parent; no production/checker assertion was weakened.

```text
Mali: /srv/wpe-build/research/mali-g17/compile-only-qzzfy3zk
ELF SHA256 a3aa58fcb85f090ef117ca8f5fbc33dc55591bd77db43b73a63e9688855e06bf
Helper reused: /srv/wpe-build/research/mali-g17/helper-module-vrzx_e2_
KO SHA256 35af35ffc45f1c5e4554c84f07ea990c5073541a4b243df0c7770f89fbcc0554
```

The helper is not rebuilt unnecessarily: its producer controller is bound to
`32ecdd3`, every current helper source and client header matches, as do config,
GCC tree and target tools. New Mali/source/controller/toolchain postchecks pass.
Private evidence: `/srv/wpe-build/chromium-pen/logs/devfreq-lifecycle-*`.

`npm test` passes the complete default repository suite; `npm run check` exits0
with the existing optional cnpm recommendation. The optional full kernel-source
suite is not enabled inside that npm invocation. The new lifecycle/coordinator
suite and changed client/queue source regressions run separately and pass.
Final binding matches current patch/overlay/controller bytes, compiled and
source-tested methods, unchanged321 imports, reused helper and report hashes.

```text
Mali receipt SHA256
5ad49429e8cde466dc090392f82d07b8f1994fd445120f8abc92717521e5e585
devfreq-lifecycle-final-binding-20261028.json SHA256
8476d6c6c4cf8987d657c394a8c9a1b1735ec2a4da11e78bdab681cfe6907b2d
```

## Remaining Deployment Work

The [patch0038 follow-up](CHROMIUM_MALI_RESET_REFS_STATUS.md) now implements the
source-level reset PM/module return and safe-retirement wait. Its new artifact
still needs matching cohort/source-kit/supervisor admission and real testing;
the historical artifact and scope here are unchanged.

Finish the reset-owned PM/module reference return, then link/admit the matching
factory/helper/Mali cohort, source kit and native-supervisor metadata. The old
runtime/source kit is not relabeled as this candidate. No new AMR or runtime is
installed in this batch, and WPE/user data remain unchanged.

All three authorized pens are online in this batch's explicit-serial read-only
inventory. Boot IDs, configuration, taint and GPU ownership match the preceding
inventory; no named browser process is present. Orange/Y02 still have no Mali
node; Y07 retains its stock node. Orange's new boot still requires fresh
admission, not an earlier boot's receipt. These observations do not accept this
candidate's loading, GPU rendering, suspend/fault or browser behavior.
