# Rockchip OPP Initialization Resource Ownership

2026-10-19, source-only kernel candidate0003, following the
[managed supply contract](CHROMIUM_KERNEL_OPP_MANAGED_STATUS.md).
This does not replace G17's legacy teardown or accept a device module.

## Verified Failure And Repair

The pinned `rockchip_init_opp_table()` discards the reference returned by
`rockchip_set_opp_prop_name()` and never balances its auxiliary `of_clk_get()`
handles. MBIST adjustment also misses its successful OPP table put. These can
keep the OPP table/clock resources alive even after a future managed supply
close succeeds. Fixing only the driver call site would leave these owners lost.

`0003-rockchip-release-opp-initialization-references.patch` changes:

- Save/check the property registration result, propagate setup errors, then
  drop only that setup reference. Do not call `put_prop_name()` while parsed
  OPPs still need the suffix. The actual final OPP destructor frees any remaining
  table-owned suffix; an earlier explicit property put clears the pointer first.
- Register a device-managed put immediately after each auxiliary clock get.
  The action receives only its clock handle, never `info` or `kbdev`. Prefix
  acquisition and action-registration failure are balanced by devres; a failed
  action registration invokes its reset release exactly once.
- Clear failed clock slots and initialize `num_clks/clks` before acquisition.
  Bulk prepare/enable retains the kernel bulk API's own prefix unwind; normal
  initialization balances its local prepare/enable before returning.
- Return MBIST's table lookup reference and check `IS_ERR()` before accessing its
  mutex. A closing/busy table must not be mistaken for a valid pointer.

Clock actions are registered after the devm array and therefore run before its
release. They remain valid after the driver's containing `opp_info` is freed.
The accepted config has `PM_OPP=y` and `ROCKCHIP_OPP=y`; other configs still need
normal dependency/unload review. This is not a new clock-disable policy or a
physical power-off result.

## Actual-Function Tests

`test_rockchip_opp_resources.py` verifies the pinned non-Android revision's OPP,
Rockchip source and public/private headers, applies0001/0002 as control, and
adds0003 for the candidate. It compiles actual Rockchip initializer/property/
MBIST functions and real OPP construction, lookup, property APIs and final kref
destruction with strict warnings, host ASan/UBSan. Public/private struct bodies
are extracted from those same inputs, not independently maintained models.

DT, devres, bulk-clock operations, fuse/calibration and other hardware boundaries
are instrumented. The clock release ordering is a devres fixture, not actual
Linux driver-core execution. The control intentionally retains observed leaks
as reachable resources; it does not silently repair them to make ASan pass.

There are77 control and81 candidate invocations. Fifty-two control invocations
retain table or clock references; none of the candidate invocations do. One
ordinary two-clock/suffix control leaves one table and three clock handles:
two auxiliary gets and the table's own clock. This is fixture accounting, not
a measured device RSS saving or a claim of three physical clocks left enabled.

Coverage includes zero through three clocks, no-info/no-suffix paths, missing DT,
array/property/action allocation failure, deferred clock gets at every prefix,
bulk-enable failure, OPP-add failure, an externally owned property name, late
borrowed refs, explicit property put followed by final destruction, MBIST
mutation and four candidate-only busy-lookup cases. The driver's heap `info` is
actually freed before release actions, and borrowed suffix contents remain
readable until the last real table put. No enabled regulator fixture is involved.

Only the unchanged stock signed destructor path-count loop and six-byte property
formatter warnings are locally suppressed. Shared fixture unused boundaries are
locally exempted; new initializer/callback/MBIST code has no warning exemption.
The shared `kfree` fixture now accepts `const void *`, matching Linux, instead of
weakening const checking. Its separate224-case managed OPP suite was rerun.

Run from the repository:

```sh
python3 chromium/tests/test_rockchip_opp_resources.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

Source-dependent tests run explicitly, not inside npm and do not download kernels.
Original source trees/configs and previous reports are not overwritten.

## Compile Boundary

The explicit `compile_g17_candidate.py --target rockchip-opp` stages both
`drivers/soc/rockchip` and `drivers/opp`, plus its own real new-header directory.
Clock/devfreq/base header references point read-only at the original source;
patches apply only to copied sources. It compiles both `rockchip_opp_select.o`
and companion `core.o`, checks AArch64 relocatable format, records their hashes
and command inputs, and rejects any KO output. Fifteen controller guard tests
include the new staging boundary. Default G170001-0010 and OPP0001-0002 selection
remain unchanged. There is no full kernel link, modpost or installed ABI proof.

## Validation Receipts

Private root: `/srv/wpe-build/research/mali-g17`.

| Evidence | Path | SHA256 |
| --- | --- | --- |
| Host control/candidate report | `rockchip-opp-resources-20261019-c.json` | `d6db51e0f91c1ab3b4b9dbc257964b52ae2d32127cfcebffd11dcd00ac238a35` |
| Clang18 Rockchip object | `compile-only-8q0dmhoq/module/drivers/soc/rockchip/rockchip_opp_select.o` | `f56d1ab62d75183a539dcd1411166ecec5291352a9911a11eda6d6816a6a5412` |
| Clang companion OPP object | `compile-only-8q0dmhoq/module/drivers/opp/core.o` | `b8935d3d3d860c0ecf978296f3271678383457c7d76649e6de8be55d2da43b29` |
| GCC10.3.1 Rockchip object | `compile-only-zn9lx6rs/module/drivers/soc/rockchip/rockchip_opp_select.o` | `5cc1c466782a6b379770e92b6e609ef449de06b18d331bee0da64b4dca0f8d53` |
| GCC companion OPP object | `compile-only-zn9lx6rs/module/drivers/opp/core.o` | `5b3bdebd0c0f0cd7375c9cb55ee1d2a3ffe98117767035a5f1a4a19dceb66a52` |

Clang/GCC receipt hashes, respectively:
`eb2053b1984317ea7427164e76e44d755b876ab2d0feb34a2ad5ce913bbf2a2d`,
`429f99a73dd27bbdaa3806be1de85a468371003f0f98edab457fa52c4b993a7d`.
Both verify source/controller/patch/toolchain inputs unchanged. Patch0003 SHA256:
`962908816dd83bb45b56940070680a2903be1d623af64b071b7712197e41d35e`.

An independent default-G17 rebuild in `compile-only-g9lwxwhu` still yields the
previous exact aggregate object hash
`018e257d7fd37b41461462c25eeb5bb9d0dc1cc2ec79ca9ed6f95aead890ed60`.
Receipt hash `f0959f4d79eb600f2af6ed45384c1f40169b53f7fb3fa9268c995da31fff7ee9`.
This demonstrates the compile-entry boundary, not G17 integration with0003.

The224-case managed-OPP recheck after correcting the shared fixture's `kfree`
prototype is `opp-managed-const-kfree-regression-20261019.json`, SHA256
`430fc5d0884079feab653b80b2c9bec9a5f585737da5d7c330e75479b2bc7da2`.
It still applies0001/0002 only. Earlier reports retain their original actor hashes.

`npm test` exits0 including15 staging/controller guards. Private log
`/srv/wpe-build/chromium-pen/logs/rockchip-opp-npm-20261019.log`, SHA256
`01d6e1b58abe3a38101e3c1be7a61d339de338f75c7a79d2b41fec0e77867e6b`.
`npm run check` exits0 with existing optional cnpm/Node-deprecation warnings;
its log hash is `6d9499e3f2f1fea0db9c8812411748c35e299bbd6841f9377a87717456d9ba52`.
This is not warning-free host acceptance. The first compile failed on a truncated
patch context line; prototype b builds/reports predate the MBIST fix. They remain
historical artifacts, not relabeled final successes.

## Remaining Gates

The whole Rockchip initialization/calibration path is **not accepted**. At this
0003 baseline, source review finds NULL-only OPP lookup checks in PVTPLL info/calibration/length,
IR-drop and OTP helpers, and a separately allocated PVTPLL info array without a
complete owner-release path. Those need their own actual-function fault tests
and repairs; calibration is not validated by the stubs in this suite.
[Kernel0004's follow-up](CHROMIUM_ROCKCHIP_CALIBRATION_STATUS.md) addresses these
lookup/snapshot/node lifetimes with separate tests and receipts; it does not
retroactively turn the0003 fixture into physical calibration acceptance.

G17 still needs a matched source variant using the managed supply API, balanced
initialization failure, correct static OPP ownership and exact private-helper
rollback ledger. Its old void release must not be used as a fallback. External
monitor/devfreq drain, kernel config/DT/symbol ABI closure and real GPU
load/unload/physical power cycles remain mandatory before deploying a KO.

No live device command changed drivers, no capture/browser was started, and no
MiniApp was paused in this batch. WPE8449, test8450, rollback packages and user
Cookie/Profile data are untouched. Do not flash/load based on this compile check.

Rollback is a new source replay ending at kernel0002, not live counter edits or
replacing the read-only reference. Core source keeps GPL-2.0-only and Rockchip
keeps GPL-2.0+ with original notices. Matching corresponding source/build inputs,
Mali distribution, codec patent, sandbox and complete Chromium release gates
remain separate; this source-only patch is not public-delivery approval.
