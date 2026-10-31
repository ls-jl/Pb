# Mali Runtime PM Ownership And System Suspend

2026-10-19, source-only continuation of the platform-drain batch. No device,
module, browser runtime, AMR or user-data change occurs in this batch.

## Corrected Caller And Verified Context

The previous report's probe attribution was incorrect. The full enclosing
function around the only call to kbase_platform_rk_enable_regulator is
**kbase_device_suspend**; kbase_pm_ops maps it to `.suspend`, not `.suspend_late`.
The production probe does not call this helper. The old document is corrected
in place with the attribution retained explicitly as an error, not rewritten
as a previously proven probe failure.

The pinned PM core runs a runtime barrier before normal system suspend and
disables runtime PM in the later suspend phase. A delayed platform job can cross
that boundary. This does not mean runtime PM is always disabled before the
driver's normal suspend callback. The fixture deliberately tests both states;
it does not execute kernel system suspend or prove a physical suspend cycle.

Actual source counterexamples after0005:

- Enable PM on power-on, disable it before power-off: the old worker skips its
  put and retains usage despite owning a successful get.
- Disable PM on power-on, enable it before power-off: the old worker puts a
  reference it never acquired, either underflowing zero or consuming another
  user's reference.
- The old system-suspend helper returns while an earlier off job is queued or
  running; that job can subsequently undo the requested supply hold.
- Idle ensure-supply enables regulators without the lock used by power callbacks.

## Candidate Invariants

`0006-g17-track-runtime-pm-and-drain-suspend-work.patch`, SHA256
`813125c67f7fd8ea7359f7ad7aec67c228efa7fab5085a3ffb3d257f0a83bfdd`:

- Appends pm_ref_held to the private platform context; old field offsets and
  public ioctls stay unchanged. This is not full module ABI acceptance.
- Successful power-on owns one usage ref in both enabled and disabled states.
  A failed synchronous resume still returns its increment through the0002 path.
- Power-off clears and returns its own ref once, regardless of the current PM
  enable flag; never guesses ownership from a physical-rail or usage count.
- Factor the existing power-off body into a lock-held function, shared by its
  delayed callback and the system-suspend supply helper.
- The supply helper waits for earlier work, drains owned power while the common
  GPU core is already quiesced, then ensures supply under its lock. No old queued
  job survives to undo the hold. An idle repeated ensure does not blink supply.
- No force suspend, direct counter correction, guessed timer or force unload.

## Real-Function Tests

`test_g17_suspend_references.py` sequentially replays0001 through0005 for its
control and then adds0006. It compiles real platform functions, public supply
helper, rk_context, and the actual enclosing kbase_device_suspend/resume with
strict warnings, ASan/UBSan and pthread IO boundaries. Shared fixture extensions
are compile-time opt-in; the earlier 64-case drain regression still passes with
that mode off. Its new receipt is separate from the historical005 receipt.

Each tree executes 126 cases per variant. Counter tests cross enabled/disabled
power-on/off in all four combinations with one/two supplies, zero/three external
usage refs, and a single cycle or 128 cycles on the same context. Callback cases
cover queued, unqueued, completed, barrier-paused running and idle power states,
early common-suspend refusal, native devfreq ordering, resume and repeated term.
Repeated idle holds keep supply without an extra disable. Invalid old puts are
intercepted at the IO boundary and reported, not allowed to wrap the fixture's
unsigned counter or accepted as a sanitizer crash. The control has no ownership
field: final receipts encode it as null, not a false assertion of no ownership.

The repaired cases show zero underflow attempts and no unlocked supply enables;
external usage remains unchanged until the fixture explicitly ends its users.
The six supply-failure cases still reproduce **ignored errors in the real caller**:
system suspend returns0 while the requested hold is absent. This gate remains
false, not a successful suspend acceptance. The harness models common PM,
runtime callbacks and devfreq IO; it does not execute their kernel implementations,
physical domains, sysfs concurrency or voltage changes.

Private reports under `/srv/wpe-build/research/mali-g17`:

- `g17-suspend-references-final-20261019.json`, SHA256
  `94a9591537eb3f8b7200919ffc359e0af9311284552b083b1619a28978300fff`.
- `reference-suspend-references-final-20261019.json`, SHA256
  `190283526f06023e4e1820bfb4811c40fbe0889359ee1ab0e83fcc113bf76249`.
- `platform-drain-shared-regression-20261019.json`, SHA256
  `a3e6b00ed5d53d1508d1217bf73797e3965ab993cf9a370f8ff6d51929b3fa36`.

Local/reference extracted functions, context, actors and 252 scenario results
match. External source and patches remain unchanged. These tests do not close
regulator-disable/rollback lifetime, ignored suspend errors, monitor unregister,
module import/layout or device acceptance. Runtime stays existing-device-only;
no new KO may be inferred from the passing host tests.

## Full ARM64 Compile Records

The final006 patch replays after0001 through0005 in independent outputs.
Both full Bifrost builds use six jobs/one aggregate link and report unchanged
source, patches/controller and toolchain inputs; no modpost/KO/staging occurs.

- Pinned GCC10.3/historical config: `compile-only-rnvd26fw`.
  Object SHA256 `a7f964c15a6f5e16ac55180a612000622ee632e635ed25bacd95225e7a3bb9bb`;
  receipt SHA256 `3a68af8c253ed634a91c206b2c45a1935e7032aa30aecc2f0e2dd3ee60df5c8d`.
- Clang18: `compile-only-3e0t9d5r`.
  Object SHA256 `179c9c71ad617630f7aaa78459920ea04d1206e689ce755c101c68b434d91a3a`;
  receipt SHA256 `c7e5b1ef31a65c4b52cfb05ad847ab5a61b80ba9a2d6ac8afd8d564c5e04ab13`.

Read-only GCC comparison with005 adds/removes no undefined imports. It adds the
internal locked power-off body and a materialized pm_runtime_put_noidle inline;
actual code/direct relocations and all allocated-section differences are retained,
not claimed equivalent. `suspend-reference-object-comparison-20261019.json`, SHA256
`9cddee3c5991d2bfd3760b6f2f84a6514f159ea321dc275ab9735741a0d550c3`.
Module layout/import resolution and hardware acceptance remain false.

The final frozen `npm test` finishes with `NPM_TEST_EXIT=0` and `check_repo: all
checks passed`. Log `g17-suspend-reference-final-npm-20261019.log`, SHA256
`0096c1e833b809721d222285312c3d5514c69519b8772bbf5b72b68c9ece4241`.
`npm run check` exits0 with the existing optional cnpm recommendation and Node
HTTP-parser deprecation. The original source Git tree remains clean. No device
actors, loaded modules, browser sessions or forwards were created in this batch.
