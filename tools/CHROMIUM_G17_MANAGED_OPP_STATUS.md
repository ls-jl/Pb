# G17 Managed OPP Consumer Integration

2026-10-19, source-only driver0011, requiring kernel candidates0001-0004.
The ordinary driver target still ends at0010. No runtime, AMR, installed kernel,
module or WPE/Profile/Cookie data is replaced. This is not GPU hardware acceptance.

The later `CHROMIUM_G17_COHERENT_KERNEL_STATUS.md` adds a matching private
kernel+module link and resolved exports. Its distinct release is not admitted
on the current stock kernel; object-only results below retain their scope.

## Driver Ownership And Lifecycle

`0011-g17-use-core-owned-opp-registration.patch` replaces the OPP registration/
termination path rather than logging and continuing after an unconsumed return:

- Check kernel retirement before resource acquisition. Initialize transaction
  and close mutexes once; repeated initialization of the same owner is refused.
- Accept only known optional-resource absence (`ENODEV/ENOENT`). Other supply,
  clock and prepare errors propagate after local unwind. A failed initializer
  cleans its own stage because normal stage teardown does not follow it.
- Positive supply counts use `dev_pm_opp_manage_regulators()` before OPP/rate IO.
  Both registration refs belong to the core; G17 retains a borrowed pointer and
  cookie, never an extra reference for legacy unregister/put.
- With no supplies, register no custom helper. Own only an ordinary table lookup
  ref, paired after removing this caller's successful static registration. This
  is not managed-supply quarantine; ordinary borrowers own device lifetime.
- Track successful static-table addition, so rejection before registration does
  not remove another owner's OPPs. Errors during OPP initialization are fatal,
  not silently returned as successful partial initialization.
- Drain/mark the broker closing under its transaction lock, then release that
  lock before static removal/notifiers. A separate close lock joins concurrent
  terms. Reentrant rate notifications reject without reacquiring an OPP lock.
- Close by cookie, passing exactly the failed first-transition enable ledger.
  The core clears its callback and either frees or retains resources before
  G17 clears its borrowed fields. Repeated term performs no provider IO.
- Keep only checked temporary transaction module guards. Remove OPP's driver
  heap quarantine and permanent self-pin: the core already owned the group
  before IO. **Platform** quarantine/module guarding from0009 remains independent
  and unchanged; no claim is made that every failed Mali module can unload.

The private state gains close serialization and explicit cookie/static/clock-only
ownership. This changes private driver layout and requires rebuilding all affected
objects. User ABI and all vendor/kernel layouts still require independent review.
No opaque kernel enable counters or private OPP fields are modified by the driver.

## Matched Build, Not A Stock KO

`compile_g17_candidate.py --target g17-managed` copies Bifrost, OPP and Rockchip
roots, stages the unique API header in a real private directory, replays both
series and compiles all three relocatable objects against one isolated kernel
output. Supporting headers remain read-only. Inputs/config/toolchain/commands and
ELF hashes are recorded. Nothing is written through the original include symlink.

The actual G17 ELF must import `dev_pm_opp_check_regulator_release`,
`dev_pm_opp_manage_regulators`, `dev_pm_opp_finish_managed_regulators`, and must
not import old supply/helper registration/release APIs. Ordinary metadata table
lookup/put remains valid. There is no silent stock-API fallback.

The actual private-header gate is preprocessed for seven cases: revision2 with
required configs succeeds; revision1, absent API and each missing OF/REGULATOR/
PM_OPP/DEVFREQ config rejects. This fragment check is not a full alternate-config
kernel build. The source variant uses the pinned pre-6.0 layout, not every Mali
or5.10.160 kernel. Normal `g17`/`opp` targets retain their previous patch scopes.

```sh
python3 chromium/tests/test_g17_managed_opp.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17

python3 chromium/scripts/compile_g17_candidate.py --target g17-managed \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --config /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-dictpen-5.10.160/.config \
  --build-root /srv/wpe-build/research/mali-g17 --jobs 6
```

## Actual-Function Fault Evidence

The host suite executes real G17 init, broker, custom helper and term together
with patched OPP registration/finish/rate, real static removal, node kref
destruction and table destructor. Real public OF add/remove wrappers preserve
the registration reference/count protocol; parsing and supplier IO are fixtures.
Unlike a per-node lookup-owner model, these static nodes do not invent table
refs: registration owns the table, each node has its real separate kref.

The suite has153 invocations for each generic/Rockchip initializer branch under
ASan/UBSan, including zero/one/two supplies and zero/one/two/four platform clocks:

- Deferred/IO/prepare/core acquisition/map/OPP failures unwind completely. A new
  owner at the same identity can initialize/rate/close after ordinary errors.
- Valid repeated rates and same-initial-rate acquisition, module-going refusal,
  voltage/clock/BW errors, partial enable and failed enable rollback.
- Persistent committed or first-transition disable failure; error remains
  reported and the core retains handles rather than putting active consumers.
- Foreign existing tables/helpers are preserved after managed admission rejects.
  Nested/foreign helper invocation does no extra IO. REMOVE notifications enter
  the real broker while term is active and are rejected without deadlock.
- Paused rate IO overlaps two term callers. Both return only after one complete
  close; repeated terms do no further provider work. Static counts and node/
  table refs are checked through real destruction.
- Borrowed-table tail after actual heap destruction of `kbdev`; ordinary
  clock-only borrowers explicitly pin their device. Managed groups use the
  core's actual device pin, not a fixture pin masking missing ownership.
- Failure records survive driver destruction with no callback/module self-pin.
  Same identity is rejected before new resource acquisition; another distinct
  supplied identity can initialize normally. This does not detect arbitrary DT
  aliases of the same physical GPU registers.

Each branch has11 explicitly retained terminal cases. No invocation puts an
enabled handle or leaves a transaction module reference. Retention can keep
power/resources until reboot and is not recovery or successful hardware off.
The deliberately residual-OPP failed-parser fixture tests defensive containment
of a broken callee, not the normal Linux parser rollback contract.

Task/module/provider/clock/DT parsing are instrumented, not real Linux probe,
regulator electronics or module text unloading. The RK initializer boundary
delegates to the actual OF wrapper, not full SOC fuse/analogue calibration;
those modules have separate tests. Monitor/PM/platform/buffer lifetimes are
compiled but not jointly exercised here. Strict warnings remain enabled, with
only the pinned stock destructor signed path-count loop locally exempted.
No runtime benchmark or kernel-fault recovery result is inferred.

## Validation Receipts

Private root: `/srv/wpe-build/research/mali-g17`.

| Evidence | Path | SHA256 |
| --- | --- | --- |
| Joint host/guard report | `g17-managed-20261019-g.json` | `8d24b342876d209b40274a05883decfbc23ad0f3814d8345cca63b82379b41de` |
| Clang18 G17 object | `compile-only-0348lq7n/module/drivers/gpu/arm/bifrost/bifrost_kbase.o` | `f4ab7abae55388f76e45d1a1d846536e2ee373e1484b5fe074adfa5f8c54fb5a` |
| GCC10.3.1 G17 object | `compile-only-vzp2r2f1/module/drivers/gpu/arm/bifrost/bifrost_kbase.o` | `fab0d1b84135f53d717957ad82058e35e137337e2bbc937765e589be97a51942` |
| Clang receipt | `compile-only-0348lq7n/receipt.json` | `7c80b60d88586fc36f5515e47e9ae9a6e67f5133633f6a0e335125af24c49462` |
| GCC receipt | `compile-only-vzp2r2f1/receipt.json` | `fb88850ed687e5f0838664af3c5bfa1163243bc068c1557c2d942e612f826717` |

Both receipts confirm input/config/controller/patch/toolchain stability and
the expected managed imports. Their companion OPP hashes are Clang
`b8935d3d3d860c0ecf978296f3271678383457c7d76649e6de8be55d2da43b29`,
GCC `5b3bdebd0c0f0cd7375c9cb55ee1d2a3ffe98117767035a5f1a4a19dceb66a52`.
Companion Rockchip hashes are Clang
`d63d2c3d7b94ed1166897eff183310c443e3b3fc446d6041160ebb8a2765ad6e`,
GCC `7127dd017568b8e7f324c010820a153a302a44954c48b1f741e422fd4b43f203`.
Do not substitute objects from another target/config. The broad receipt field
`opp_consumer_ownership_fixed` remains false: import/source tests do not accept
the entire GPU/platform/kernel/hardware lifetime.

Driver0011 patch SHA256:
`c4f1938c14e85d8809936d979540c4aea4abdb99e2f0e40b2b0ff3c17f4dc7a6`.
Independent ordinary-G17 recheck `compile-only-gvd04ofs` retains exactly
`018e257d7fd37b41461462c25eeb5bb9d0dc1cc2ec79ca9ed6f95aead890ed60`;
receipt `2178799b1963f424f5a88772ea54557bc25aac9c69bcaed26db5bf7733d60b4f`.
This is a default-target regression check, not deployment of legacy teardown.

Shared-fixture regression reports preserve their old patch scopes:

| Report | Cases | SHA256 |
| --- | --- | --- |
| `opp-managed-bridge-fixture-regression-20261019.json` | 224 | `f3fe33b418b0a38e74f7df7be2a0084c39aa474d73f52aebcea83d63be9d98f3` |
| `rockchip-calibration-bridge-fixture-regression-20261019.json` | 76 per variant | `71ff800978ca669a1990e44672d68a0e2e98a32f38dc00f88886d1b203ba214e` |
| `rockchip-resources-bridge-fixture-regression-20261019.json` | 77 control /81 candidate | `2601b014fea0d63e7174c1548da45b9a93f86950691c638cd1c47f2da193ea75` |

Full `npm test` exits0, including17 compiler/staging/import guards; the joint
source-dependent suite runs separately. Private npm log SHA256
`67a23beb73a9e1422ec4cd31585261b370ee2618457f53de85cb521e6c20c721`.
`npm run check` exits0 with existing optional cnpm/Node-deprecation warnings;
its log SHA256 is `bc9e19b2beabef6c3f4eeed53a8ac5c00fad86a4f2dcbda671dd2335ac16ae3e`.
Logs are under `/srv/wpe-build/chromium-pen/logs/g17-managed-{npm,check}-20261019.log`.
Earlier fixture drafts exposed missing test declarations, ordinary clock-borrower
device ownership and an incorrect fixed table-allocation expectation on early
failure. These are retained as drafts, not promoted as passing results.

## Device And Remaining Gates

Read-only X7 `MEB0400008900794`: aarch64, no `/dev/mali0`, no Mali module in the
module inventory. `/proc/kallsyms` exposes old `dev_pm_opp_set_rate` but none of
the three required new symbols. A matching version string cannot admit this
candidate on that stock kernel. No insmod/rmmod/flash was attempted.

The transport also reports host exit0 for `adb shell false` and a failed remote
`test -c`; explicit `ls` output proves the node absent. Device checks must inspect
validated payload/status sentinels, not infer success from this transport's exit
status. Current symbol/node findings use explicit output, not the misleading test.

Before deployment: coherent matching-kernel/full module build, modpost/versioned
imports, affected-client/header layout review, DT/MMIO/supply identity admission,
actual PM/monitor/IRQ drain and repeated physical power/load/unload tests.
Provider voltage/clock restore failures, analogue calibration, Mali userspace ABI,
GPU rendering and media still need their own acceptance. No user data or existing
modules may be sacrificed to make an incompatible KO load.

Runtime selection remains existing-device-only; default/WPE packages and unrelated
worktree changes are untouched. Rollback is a fresh replay without0011, not a live
private-counter edit or forced unload. Original per-file GPL/syscall-exception
notices remain unchanged; the exception is not applied to plain-GPL platform
files. Matching corresponding source/build inputs, Mali distribution scope,
codec patents, sandbox and complete browser release gates remain open.
