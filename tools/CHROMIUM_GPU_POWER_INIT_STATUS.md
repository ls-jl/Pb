# Mali Initialization Unwind Candidate

2026-10-19, source-only. Continues `CHROMIUM_GPU_OPP_REFERENCE_STATUS.md`;
no installed module, runtime, AMR, device or user data is changed.

## Real Source Defects

In the pinned g17 power_control_init, failed clk_prepare puts the clock but
leaves its pointer in kbdev. A later normal power_control_term can unprepare
and put the already returned handle. Deferred clock probing also calls
clk_disable_unprepare despite acquiring only prepare, potentially subtracting
another consumer's enable. Deferred regulator/clock paths leave stale pointers
and acquisition counts after returning their references.

Candidate `0004-g17-unwind-prepared-clock-references.patch`:

- Clears the failed-prepare pointer immediately after its sole clk_put.
- Deferred clock probing calls clk_unprepare/clk_put only for the successful
  prefix, clears those pointers and resets the count; no clk_disable is added.
- Returns only acquired regulator handles, clears pointers and resets count.
- Preserves optional-supply and partial/non-defer behavior, OPP registration,
  locking and the existing zero/negative return convention.

Patch SHA256:
`ea9e6a72f5cc9c9cd7fdeeafa145b20d44dd0a68b7be5da3130bd94681dfdfe0`.
The compile-only controller now applies0001 through0004 sequentially. Runtime
builders do not apply this candidate or generate/load a KO.

## Actual-Function Regression

`chromium/tests/test_g17_power_init.py` checks accepted source hashes, copies
only source inputs into a temporary tree and extracts real initialization,
termination and private-state definitions after sequential patch replay.
Both control and repaired variants compile under strict warnings, ASan/UBSan
and pthread mutex boundaries. The control includes0001/0002/0003; only0004
differs. Kernel IO fixtures record ownership errors without invoking undefined
behavior, so an expected control failure is not a sanitizer crash.

Each variant executes 66 cases per generic/Rockchip branch: normal and repeated
term, zero/one/two optional supplies, both acquisition positions, ordinary and
deferred regulator-get/clock-get/prepare failure. Successful paths preserve the
expected prefix/count and actual lookup/prepare calls. Failed init does not call
term, matching real probe semantics. Assertions check zero remaining references,
no stale pointers, no invalid cleanup and no change to seven modeled enable
references belonging to another clock consumer. OPP table/helper references
also balance; the real new mutex initialization is exercised.

Both the migrated and pinned reference trees pass 132 repaired executions each;
their controls reproduce all three defect categories. There is no real kernel
probe/devres, PM workqueue, voltage, module import or hardware acceptance here.

Private reports under `/srv/wpe-build/research/mali-g17`:

- `g17-power-init-20261019.json`, SHA256
  `85738638c1104c1447731b0c07dbec2e6c04b4d35724887b688a5518828e2e63`.
- `reference-power-init-20261019.json`, SHA256
  `3bc29935927f4cbdc050a784cf4b7fe08641f425a1c335d23e1a6a18302f700b`,
  records the same extracted bodies and 264 control/repaired results.

## ARM64 Compile Evidence

The full series compiles with both existing isolated toolchains, six jobs and
one aggregate link. Source, config, toolchain and patch/controller inputs remain
unchanged. These outputs are AArch64 relocatable objects, not modules:

- Pinned GCC10.3/historical config: `compile-only-j14iykp_`.
  Object SHA256 `0b737bb1b825812168eeeb6a74de1461b0ea301a0814efab2f1f0300347adeab`;
  receipt SHA256 `9b4490d99eeb7e758741753ebe4135aed89bfcff47d3ec3fd47927fed6730297`.
- Clang18: `compile-only-48hp_6xa`.
  Object SHA256 `4b06a772d6ac46ae8baa8b9b45456dbdd4b4ecc5307c8cba314cf9b0ac893cf6`;
  receipt SHA256 `85feba4c55ff45597029bc34e3b5ba310f6aa2e8c4cd44cd8dc903cac54b753c`.

Read-only ELF comparison against the preceding GCC candidate adds/removes no
undefined imports or function names. Its complete function/relocation and
allocated-section differences remain recorded, not treated as full ABI proof.
Report `power-init-object-comparison-20261019.json`, SHA256
`f27c907fe12f6c32f7a36ffac4c78b25fb2e8cf7c98df875f5940acc69be0128`.

Full repository regression finishes with `NPM_TEST_EXIT=0` and `check_repo: all
checks passed`. Private log `g17-power-init-npm-20261019.log`, SHA256
`71ac17f60d8704f65cb109bbe263e0753249921e4b34b6c30199471954b3e3ae`.
`npm run check` exits0 with the existing optional cnpm recommendation and Node
HTTP-parser deprecation. No framework, delivered package or source input changed.

## Remaining Gates

Queued power-off, successful monitor registration/unregister ordering and their
actual work cancellation/race paths remain separate repairs. The new OPP module
import, real regulator/PM state and final kernel ABI are not accepted. Do not
rename the aggregate object to KO, restore auto-insmod, change counters, force
unload or remove a helper beneath live kbase users. Runtime remains
existing-device-only; WPE/default packages and prior user data stay intact.
