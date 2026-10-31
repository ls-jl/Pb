# Devfreq Reference Ownership And Queue Seal

## Scope

2026-10-28, driver baseline `f432f94`; the independent fixture correction is
`4b504db`. Patch0036 adds explicit suspend-reference ownership, error/close gates
and a closed-callback terminal return API. This is a prerequisite for the still
unfinished global fatal drain, not a completed driver/runtime deployment.

## Actual Count Semantics

Core `devfreq_suspend_device()` increments suspend_count before governor/target
operations that can fail. Resume decrements before its fallible operations.
An error is therefore not proof that no reference changed. The supplied core
method bodies execute alongside the real Mali queue in the new sanitizer test.

Archived Orange and Y02 Image export/kallsyms anchors also locate the actual
180-byte suspend and188-byte resume implementations. Both contain the audited
atomic increment/decrement before governor/target dispatch; normalized full
instructions match across the two images after resolving external lock/target
calls. This is fixed-image static evidence, not a claim about every5.10.160
kernel or actual module execution. The private report is
`devfreq-refs-stock-api-semantics-20261028.json`, SHA256
`a2cfd0026a1805adc0ea614a421e0d1524ad4b7c839e479001a5f49bb13575a7`.

## Queue And Terminal Return

- Track one real `suspend_ref_held` independently of `acted_type` and the first
  `transition_error`. Suspend acquires the owned count even on error; resume
  consumes it even on error. Only successful transitions update acted_type.
- Ordered work and the existing hardware-access lock protect the ledger.
  Closed/error/permanent-PM-failure gates reject new requests and skip pending
  transitions. Term publishes closed before detaching the queue and joining it.
  A core call already running still publishes its real count change before
  that join can complete; close must not erase its ownership.
- The helper's new GPL-only `pen_gpu_devfreq_remove_suspended()` validates the
  exact registration, closes/joins client callbacks, returns one declared owned
  count, then unregisters and joins core governor work. An explicit ACK records
  that core resume consumed the count, even if a later target/governor error
  occurred. The API result remains unregister status, not GPU-resume success.
- Normal remove returns no suspend reference. Duplicate/wrong-owner calls do
  not consume one, and unresolved core ownership remains independently retained.
  No direct count writes, foreign-reference consumption or timeout-based release
  is introduced. Exact successful-add ownership remains an API precondition.

The helper never calls the retired Mali target during this logical return:
callbacks are already sealed. A resume target error is logged, not retried as
though the decrement had not happened. Core unregister stops any governor work
that resume could have rearmed. Remaining module/fatal serialization is below.

## Tests And Build

- Actual core/Mali queue:13 positive cases, five old failure controls and eight
  source mutations. Covers suspend/resume governor and target errors, foreign
  counts, duplicates, PM failure, pending-close and close during a core operation.
- Actual helper:24 cases and seven source mutations, including normal/foreign/
  errored owned return, wrong owner, duplicate return and false ACK rejection.
- Actual Mali init/unwind/term plus helper:47 cases across thermal on/off,
  plus six source mutations and the legacy late-profile failure control.
- The paired ARM64 check refuses80 instruction mutations and the parent target.
  The shifted private layout also passes46 inherited PM native negative controls;
  helper RCU/root lifecycle checks refuse18 native mutations. Templates are pinned
  GCC/JM evidence, not a general ARM64 interpreter or whole-ABI proof.

Kernel atomics/governor/target services, device-reference timing, cooling,
notifiers, work and RCU remain instrumented host boundaries. ASan/UBSan passes
do not establish physical GPU/fault/endurance acceptance.

```text
Mali aggregate: /srv/wpe-build/research/mali-g17/compile-only-dmta6ysd
SHA256         cf1a2fd0c5b466c41ab9aef9c1cdab0704631deae7b5198e9918ca1a47276605
receipt        4f6feeccc2e8f3901b42b1d3cdd7a15f1c1534ca5af4015154ac57558bf07661

Helper: /srv/wpe-build/research/mali-g17/helper-module-vrzx_e2_
KO SHA256      35af35ffc45f1c5e4554c84f07ea990c5073541a4b243df0c7770f89fbcc0554
receipt        c41dc26bc670c4f8b59f3b51d5ab65b1f461f9324dbb2ab9e8f74d3779e91a25
```

Fixed non-Android source/GCC10.3, six compile workers. Both source/controller/
toolchain postchecks pass. `g17-devfreq-refs` inherits all preceding gates and
requires the new helper API. The ledger adds eight private kbase bytes; old
targets retain their prior layout. Only the explicitly pinned new-target native
templates change, with renewed argument/gate negative controls. Do not mix old
objects or helper versions. Helper imports103 stock APIs, all present in both
archived export tables; coherent reference symvers is not genuine stock CRCs.

The first full suite stopped at an existing host-marker observation race;
[the separately committed fixture correction](CHROMIUM_CONTEXT_FIXTURE_MARKER_STATUS.md)
retains that failure, verifies its old deterministic control, and repeats the
corrected last-close case50 times. No kernel join or timeout was weakened.
Private evidence: `/srv/wpe-build/chromium-pen/logs/devfreq-refs-*`.
The second stable-source `npm test` run passes all checks; `npm run check`
exits0 with the existing optional cnpm advisory. The first failed log and its
fixture diagnosis remain separate. Final binding verifies current/staged source,
both controller/config/header inputs, actual queue/client bodies, native objects,
core semantics and export reports, and the read-only three-device inventory.
`devfreq-refs-final-binding-20261028.json` SHA256:
`86e7ab080acd369daebda8bf8d35c55315ab108f2153458deac05fff7bb0be2f`.

## Next Mandatory Work

The [patch0037 follow-up](CHROMIUM_MALI_DEVFREQ_LIFECYCLE_STATUS.md) now implements
and checks the init/term/fatal serialization and coordinator step below. Final
global reset ownership and deployment remain open; this historical batch's
artifact and evidence are unchanged.

Serialize whole init/term/fatal devfreq lifetimes, close and join them from the
actual fatal coordinator after proven physical/context/PM stop, and only then
finish reset-owned PM/module returns. This batch does not publish global
retirement permission or claim the remaining initializer/teardown races solved.
Unknown core release remains explicit bounded retention, not successful cleanup.

Then link/admit the matching factory/helper/Mali cohort, exact GPL source kit and
native-supervisor metadata. No new module, AMR, runtime or user data is replaced.
Orange, Y02 and Y07 are now online and were inspected read-only with explicit
serials. No browser-related process names are present; Orange/Y02 have no Mali
node, Y07 retains its stock node and reports runtime suspended. Orange's new
boot needs fresh admission checks; do not reuse an earlier boot's receipt.
These observations are not execution of this candidate. The complete GPU-primary
Chromium/input/capture/MPP/WebRTC goal remains active.
