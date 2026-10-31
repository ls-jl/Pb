# Mali Platform Context And Power-Off Drain

2026-10-19, source-only continuation of `CHROMIUM_GPU_POWER_INIT_STATUS.md`.
No device, module, AMR, runtime or user-data mutation occurs in this batch.

## Verified Defects And Normal Repair

Actual g17 platform term disables runtime PM and clears platform_context before
cancelling delayed work. A queued job is discarded without returning its PM,
clock or regulator references. A running callback can reach suspension after PM
has been disabled. Attributes remain registered until after their context is
freed. Initialization also leaks its allocated context on workqueue/sysfs error,
and publishes attributes before the context/mutex can serve them.

Candidate `0005-g17-drain-platform-power-before-detach.patch`:

- Initializes the mutex and publishes the fully allocated work/wake context
  before attributes; errors unpublish and free it after owned resource cleanup.
- Removes attributes before context detach, synchronously cancels/waits for
  queued/running work, and invokes the same power-off routine to return any
  remaining successful power-on references before runtime PM is disabled.
- Makes repeated term a no-op. If PM has since reached suspended while the
  platform is already logically off, returns its still-held regulator enables.
- Does not guess a sleep, change regulator counters, add force suspend, unload
  a module, or alter the separate OPP reference repair.

Patch SHA256:
`e2bf39f457470bd374abc2730a5d2aec680937149bc56d7efe39a917fad51dc1`.
All runtime delivery remains existing-device-only; candidates are not packaged.

## Actual-Source Tests And Remaining Faults

`chromium/tests/test_g17_platform_drain.py` replays0001 through0004 into a
temporary control, then adds0005 to the candidate. It compiles eleven real
platform/attribute/power functions and the real rk_context under strict warnings,
ASan/UBSan and pthread mutexes. Both generated source notices remain. Kernel IO
and workqueue boundaries are instrumented, not a Linux worker/devres emulator.

Each tree executes 64 cases per variant: one/two resources, repeated term,
allocation/workqueue/both sysfs failures, idle, queued/unqueued/completed/running
power-off, later external-user suspension, absent monitor and 128 power cycles.
The running case uses a condition-variable barrier, not a timing sleep. Its PM
boundary preserves RPM_GET_PUT's counter-before-suspend behavior, but does not
execute the kernel PM core. Attribute hooks verify publication/removal order,
not every sysfs handler or real kernfs callback concurrency.

The repaired variant fully cleans 48 normal/error-init cases. Sixteen deliberately
failed-PM/regulator/external-user cases continue to report incomplete cleanup;
these are outstanding deployment gates, never counted as cleanup successes:

| Injected condition | Retained result with two supplies |
| --- | --- |
| Runtime suspend fails | PM usage returned; two regulator enables remain |
| Another PM user remains active | Its usage1 untouched; two enables remain |
| First regulator disable fails | One actual enable remains despite old flag |
| PM disabled before power-off | One usage and two regulator enables remain |

Before0005, the control also reproduces leaked initialization allocations,
queued clocks/PM references, a running put after disable, and later-suspended
regulator references. Fixture-only disposal happens after recording old leaks,
so ASan can remain enabled; that disposal is not claimed as driver cleanup.

Full driver/module/hardware acceptance remains false. The next ownership repair
must account for partial regulator-disable failure, exact PM acquisitions and
retained-resource lifetime; it must not decrement external users or free an
uncertain live supply. The system-suspend kbase_platform_rk_enable_regulator
entry also sets the platform flag without taking its lock, and its suspend
caller ignores failure. The earlier "probe-time" attribution was wrong: the
full enclosing function is kbase_device_suspend, not the preceding probe. It is
not executed by this eleven-function fixture; cover that actual entry and its
overlap with delayed work in the next ownership repair.
Monitor registration/unregistration remains separate.
Do not restore module autoload on the strength of the normal cases.

## Source And Compile Records

Private final source reports under `/srv/wpe-build/research/mali-g17`:

- `g17-platform-drain-20261019.json`, SHA256
  `630fa0b2367091b168acd3e35a068ce154ea612bda198fd293d48f2155923cd9`.
- `reference-platform-drain-20261019.json`, SHA256
  `592b4214192393e9e06c75a638812683c9e367c474acf65387c83b84bb944a48`.

Both accepted source trees have identical extracted functions, context and
128 control/candidate results. Kernel/regulator IO and worker scheduling remain
fixtures; no Linux module, kernel PM core or physical voltage acceptance follows.

Full isolated aggregate-object builds, six jobs/one link:

- GCC10.3/historical config: `compile-only-6sh6fl9p`.
  Object SHA256 `3b77529a103d25f90c283ecbaa17e7df981a4b078992839c24d1c8e1bcd1e645`;
  receipt SHA256 `4a7e1cbc052db1c1ab00abcedbc2fb0e640b28b1dee52a2980922c80cf0032ed`.
- Clang18: `compile-only-5cmlroyq`.
  Object SHA256 `4995743d780034a719e9def9d5a2546cb9d06b43b7e11663c48fc22b0ca3c1c3`;
  receipt SHA256 `8b98a759723c81fa0e8399800544a26a469715ef8f5dc3b4db45efa62dca9c05`.

Inputs remain unchanged; these are AArch64 relocatable objects, not KOs. Compared
with the preceding GCC object, no undefined imports or function names are added
or removed. Actual code/relocation and allocated-section differences remain in
`platform-drain-object-comparison-20261019.json`, SHA256
`da903a976dc088d61fb329d8272d03872452d61698e9acfc6dd3b1df21c1d230`.
This comparison does not establish full module-layout or kernel ABI acceptance.

Full `npm test` completes with `NPM_TEST_EXIT=0` and `check_repo: all checks
passed`. Log `g17-platform-drain-npm-20261019.log`, SHA256
`ed09349eafbe8fbde86a92e0f6aeab1f860133715a38c9b9f2942204658cea31`.
`npm run check` exits0 with the existing optional cnpm recommendation/Node
HTTP-parser deprecation. The original source Git tree remains clean. No device
actors, browser test sessions, forwards or module ownership need restoration.
