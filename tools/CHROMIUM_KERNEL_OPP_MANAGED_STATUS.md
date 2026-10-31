# Kernel-Owned OPP Registration Candidate

2026-10-19, source-only follow-up to
[checked OPP release](CHROMIUM_KERNEL_OPP_SAFE_RELEASE_STATUS.md).
No installed kernel, module, runtime, AMR or user data is replaced.

## Problem And Ownership Boundary

The v1 checked release can reject preconditions with `consumed=false`. G17's
power termination callback returns void and its caller then frees `kbdev`.
Simply logging that result loses the owner. A late GPU-module reference cannot
repair a module already being unloaded.

Patch0002 moves both supply/helper registration references into the built-in
OPP core **before** any supply enable or frequency change. API revision2 adds:

```c
struct opp_table *dev_pm_opp_manage_regulators(struct device *dev,
    const char * const names[], unsigned int count,
    int (*helper)(struct dev_pm_set_opp_data *), u64 *cookie);
int dev_pm_opp_finish_managed_regulators(u64 cookie,
    struct regulator * const *unreturned, unsigned int count);
```

The returned table is borrowed, not a reference for legacy unregister/put.
Initialization returns a nonzero monotonically allocated cookie only after
complete setup. Exhaustion returns `-EOVERFLOW`; an old cookie cannot close a
new group at a recycled address. No raw caller pointer is consumed by finish.

## Initialization And Close

- Only fresh, exclusive, non-shared tables are accepted. Even a preexisting
  clock-only table is refused untouched; no generic reference counts or foreign
  callbacks are guessed. This restriction needs real firmware admission tests.
- Publish the copied device identity and hold its device before supplier lookup.
  CLAIMING tables reject lookup and close. No table mutex is held across supplier
  acquisition; provider reentry must see busy rather than partial state.
- Supply-get, data allocation or rollback-map allocation failure unwinds only the
  known inactive acquired prefix. No enable/rate IO has been admitted at this point.
- Preallocate the rollback map, register the callback and its owned reference,
  then publish readiness. Rate/bandwidth IO is serialized with managed close.
- Finish freezes future IO and clears its helper before returning resources.
  Successful disable/put clears each slot; failures retain the remaining group,
  table and device in the built-in core, with no GPU callback or late module pin.
- An uncommitted custom helper must supply its **exact** outstanding-enable
  ledger. Malformed, duplicate or foreign entries and residual OPPs quarantine
  the whole group without speculative provider IO. Missing enables cannot be
  inferred from opaque regulator counters; caller ledger correctness is required.
- Close results are terminal, including failure. Concurrent callers drop each
  owned reference at most once. There is no retry worker or force-disable.
- A successful close keeps the device pin until the actual table destructor if
  generic borrowed references remain. Such references cannot reopen IO.

Managed `set_rate(dev, 0)` is explicitly unsupported: the stock zero-rate path
assumes one rail and ignores disable errors. Finish replaces that teardown path
for this new API only. Legacy ordinary tables keep their existing behavior.
External devfreq/monitor/notifier users must still be drained by the driver;
the core IO mutex is not a substitute for their complete lifetime protocol.

## Tests And Reproduction

The optional `chromium/tests/test_opp_managed_release.py` pins and copies the
non-Android `acdf68dc443a7c9a68be769abc6cf4d85617f283` reference, applies0001/0002
with strict whitespace checks, then extracts actual patched private structs and
32 production function bodies. Construction, lookup, registration, IO gates,
finish and final kref destruction run under host ASan/UBSan. DT/provider/clock
boundaries are instrumented; neither a real Linux provider nor GPU is executed.

The suite includes one through three supplies and all failure masks, rollback
after a failed first transition, active/inactive close, repeated/concurrent close,
helper/BW drain, remaining OPPs, invalid ledgers, late borrowed refs, stale
cookies, initialization allocation/defer errors, shared/preexisting tables,
identity limits, claimant races and reentrant supplier lookup.

Run from the repository:

```sh
python3 chromium/tests/test_opp_managed_release.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17

python3 chromium/scripts/compile_g17_candidate.py --target opp \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --config /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-dictpen-5.10.160/.config \
  --build-root /srv/wpe-build/research/mali-g17 --jobs 6
```

Default `--target g17` is unchanged and still applies driver patches0001-0010.
OPP compilation uses an isolated real header directory, never the reference's
read-only header symlink. Object compilation is not modpost, a linked kernel,
an installable KO or proof of stock ABI compatibility. Original sources remain
unmodified.

## Validation Receipts

Final host run:224 invocations, including42 raw checked-release compatibility
cases. Every case asserts zero puts of still-enabled handles. This counts
fixture invocations, not GPUs or physical unload cycles. The actual disabled
PM_OPP header stubs also compile and return unsupported with cookie zero.
Strict warnings stay enabled except the pinned preexisting signed path-count
loop in the stock destructor. No new API code is warning-exempted.

Private evidence root: `/srv/wpe-build/research/mali-g17`.

| Evidence | Path | SHA256 |
| --- | --- | --- |
| Managed host functions | `opp-managed-functions-20261019-k.json` | `ffb93cb6014ccef8f17acdb9d13b44cb688e6db0514e64588fe0c7e3612a0a6a` |
| Clang18 object | `compile-only-ma528sko/module/drivers/opp/core.o` | `d8ab9d46f7be939f31a13044337036de256e55ec1abd4fdba0acaf06a5c6e9bb` |
| GCC10.3.1 object | `compile-only-c92zoz40/module/drivers/opp/core.o` | `68dfab732b0a6774594b91888b959db17320887e55804c75c1253ecf803f398a` |
| Clang receipt | `compile-only-ma528sko/receipt.json` | `bc93bef649f5e3692f8359ad912fd1837fcb1adb167e58f960c56a6b9d93e430` |
| GCC receipt | `compile-only-c92zoz40/receipt.json` | `5d76dc1b1e24cb9ba26a3c7f6e941691af870c4988b1435ae96ecc5d9d5c2a20` |

Both object receipts confirm source/controller/patch/toolchain inputs unchanged.
Patch0002 SHA256 is
`430193d9d3f62d7745c02f00a2866402a10834e3f8b4437071d9a8d50850ebd3`.
The independent v1 suite still produces exactly its earlier final report hash
`e0ba00e6eb2fc1bdebb8f0dd3a58909600bfe0f430cd50a653fde944a76cb595`
at `opp-safe-regression-20261019.json`; that run applies0001 alone, while the42
raw cases above exercise raw safe release with both patches applied. Earlier
prototype builds/reports are not relabeled as the final atomic-fresh API.

Full `npm test` exits0; private log
`/srv/wpe-build/chromium-pen/logs/opp-managed-npm-final-20261019.log`, SHA256
`77fb0dbbe7b460c9f546b08b7be01d48d38a92396262b4c2297f6b723ba7fab5`.
The source-dependent kernel suite above runs explicitly, not inside npm.
`npm run check` exits0 but still recommends optional cnpm and emits existing
Node deprecation warnings; this is not a warning-free environment acceptance.
Its private log SHA256 is
`1a58deae291e2dd30fd92e08e42129e4993852aaf06f8c631d0a1fb1a37e4001`.

## Remaining Gates And Rollback

[Rockchip initialization resource follow-up](CHROMIUM_ROCKCHIP_OPP_RESOURCES_STATUS.md)
separately repairs discarded property/clock/MBIST references in a new explicit
compile target. It does not change this report's0001/0002-only receipts or make
the whole calibration path accepted.

Default G17 is **not integrated**. The explicit
[driver0011 source variant](CHROMIUM_G17_MANAGED_OPP_STATUS.md) now adopts this
contract, with joint actual-function tests and three-object compilation. It is
not runtime/stock ABI/hardware acceptance. Any deploying driver variant must require
this matched API/header, replace its separate registration references, retain
the exact first-transition rollback ledger, drain external callbacks and close
by cookie. It must not also call legacy unregister/put or silently fall back on
stock firmware missing these exports. Platform-regulator retention remains a
separate concern; this patch does not repair provider failures or power rails.

X7 `MEB0400008900794` was read-only inventoried with `/dev/mpp_service`, no
`/dev/mali0`, kernel5.10.160 and preexisting taint4096. The connected MI6 phone
was not operated on. No KO was loaded, no capture was started and no MiniApp
was paused in this batch. There is no new GPU/hardware acceptance claim.

Before any deployment: coherent kernel rebuild, affected-client review,
config/DT/symbol/ABI validation, driver integration and bounded multi-SKU tests.
No kernel flashing is authorized by a successful compile check. Rollback is a
fresh source replay without these candidates, not live table/counter edits.

Kernel source changes retain GPL-2.0-only and upstream notices; tests use their
own MIT notice. Supply the full matched corresponding source and build inputs
before distributing a kernel/module. Mali blob rights, codec patent review,
sandbox and complete Chromium/public-release gates remain separate and open.
