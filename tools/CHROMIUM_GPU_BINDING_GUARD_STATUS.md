# Stock GPU Binding Ownership

2026-10-26. Follows [actual Mali bootstrap wiring](CHROMIUM_MALI_BOOTSTRAP_HANDOFF_STATUS.md).
This batch closes the enabled-device admission and teardown races identified
there. The real Mali aggregate is still **compile-only**: legacy PM/DVFS/monitor
controls remain, and `driver_loading_allowed=false`. A native guard cycle below
is not a Mali, power-transition, node, EGL or browser GPU acceptance result.

## Production Changes

- `pen_gpu_platform`, version `guarded-platform-3`, now accepts exactly one of
  `admit_disabled=1` (existing guarded factory) or `admit_enabled=1` (borrow the
  original enabled unbound stock device). Borrowing validates resources, bus,
  identity and original override; it neither registers nor unregisters that
  device. Normal removal restores the exact original override and reference.
- Admission supports legacy `mali` and the exact `pen-mali-<trial>` name. The
  new Mali target always uses the nonce-bound name and the helper for both
  enabled/disabled devices, before calibrated preparation. Another ordinary
  Mali driver cannot match that private override during the preparation window.
- New begin/end release APIs keep **device_lock held by the same task** across
  domain/OPP teardown. Successful end restores the private guard atomically;
  failure end unlocks but preserves independent admission/device/module pins.
  Wrong-task/token end cannot unlock someone else's lease. Callers hold their
  symbol/device references and must end every successful begin without nesting
  another device lock.
- If binding/override is already unknown at begin, real Mali performs no power
  or metadata teardown. `pen_gpu_opps_abort()` seals the policy into bounded,
  independent helper retention without removing its table; domain abort likewise
  retains physical owners. No helper stores a callback into unloaded Mali.
- Patch0014 connects these APIs to actual Mali init/exit. Only the new explicit
  `g17-binding` target applies it. Historical targets remain available as controls;
  there is no runtime selection change or driver-link/install shortcut.

This is not protection against arbitrary kernel-memory writes. Binding and
override writers must honor the kernel device lock. GPU/work/IRQ/devfreq/PM
drain remains the real driver's responsibility, not something a lock proves.

## Tests And Negative Controls

The actual0013 Mali control releases physical/OPP resources after a simulated
late foreign bind. The new source instead retains all owners and records zero
post-unregister power/metadata operations. The joint actual-entry/policy/domain/
supply test passes27 ASan/UBSan cases, including missing lease symbols, enabled
helper absence, changed ownership, failed cleanup and lock-held release.
Bus/probe/factory calls are explicit boundaries, not full real-Mali hardware.

Production helper tests pass41 cases (21 factory +20 existing-device cases),
including competing admission, lock-blocked binding, wrong-task end, original
NULL/empty override identity and10 repeated cycles. Policy tests pass40 cases,
including three non-mutating abort cases. Domain51, bootstrap13, actual old
handoff14 and old bootstrap22 regressions remain passing. Compiler guards28,
real ELF fixtures8 and actor guards12 pass separately.

The final full `npm test` run, after the kernel-namespace rename, passes all
repository groups and existing runtime/AMR checks. `npm run check` exits0 with
the existing optional cnpm advisory. These are source/build checks, not a
whole-engine sanitizer run or a new browser/codec performance result.

```sh
/srv/wpe-build/chromium-build/venv/bin/python -B \
  chromium/tests/test_g17_owned_bootstrap.py --guarded \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

The first real GCC build (`helper-module-r7okh3o_`) fails because the ownership
variable reused the kernel's `release_task()` name. It is renamed
`pen_release_owner`; the host boundary now declares that real kernel function
and rejects the old name too. The failed build and same-GCC syntax-only
diagnostic are preserved; warning/ABI gates were not disabled to promote it.

## Exact ARM64 Artifacts

All original GCC10.3/config/source/controller/toolchain post-checks pass.
Helper output is `helper-module-zbjxj1z4`; Mali aggregate output is
`compile-only-d5mo97ba`, both under `/srv/wpe-build/research/mali-g17`.

| Artifact | SHA256 |
| --- | --- |
| `pen_gpu_platform.ko`, v3 | `5d133b3e20412c220dc5016d709132b4157e773693ca571a1f04891614e58d93` |
| `pen_gpu_power.ko` | `80a0db29f629d836a59d80759addfaec6878ffd22c7517efd7de5e249cb333da` |
| Helper receipt | `e0cb9c24f8e9b6929aede113bb0bb7e4ad201233c967f9e46cc50ad1c271aded` |
| `bifrost_kbase.o` | `ea44037813537c4fbff22d722d26b5fc646d8eba911f275d6185a3d9b0a0583d` |
| Mali compile receipt | `72610f20e10a069f5e4814b49ee7561023933c4cbf8ac5e03bd1074ca7e69af7` |
| Patch0014 | `286f4f2d3e96e08e9c5e952c529e6b659b20ed7736ab4717b59ebc6d681e16b9` |
| Joint actual-source receipt | `373d5145fc6e75acbb515029837067393d6266c248245d1473c6d8a03e956b60` |

The inspector binds v2 to its three exports and v3 to its five exports; enabled
guard trials specifically require v3. The native actor verifies same-build
module hashes, active stock boot, selected layout witnesses and actual exports.
These do not establish full Mali/kernel ABI or erase the remaining raw physical
imports recorded in the aggregate receipt. No engine, runtime or AMR changes.

## Native Scope And Cleanup

Evidence: `/srv/wpe-build/research/mali-g17/guarded-binding-20261026-i/y02-native-a`.
Receipt SHA256 `af74b814ece583e3fb0a4e6920c91442eaf257d5bdbd4e3c744d2cb6d0ab8bf5`.

Y02's new enabled guard loads/removes normally. Original device inode4743 and
override `(null)` are restored; rail users4/825000uV, boot, MiniApp221/birth85,
DT status and existing taint4096 remain unchanged. Matching borrowed/returned
kernel markers exist, with no new warning/oops, owned module or temporary file.
This cycle changes no clock/voltage, attaches no PM domain and binds no Mali.
The begin/end cross-module release lease is host-tested, not exercised by this
guard-only native actor; its real-driver acceptance remains pending.

Y07 receives only read-only health checks: stock Mali remains bound, node
present, MiniApp273/boot/taint0 unchanged and no test module. Orange is offline.
Neither gains new GPU/driver acceptance from Y02. Kernel/boot/persistent DTB,
WPE/user data, MiniApp activity and browser runtime remain untouched.

## Next Required Work

Replace the actual legacy regulator/clock/OPP/monitor paths with this calibrated
owner; integrate PM resume/standby and temperature/cooling without duplicate
leases. Propagate power/thermal failures before MMIO, then verify job, IRQ,
workqueue and PM draining before admitting a real Mali KO. Keep the compile-only
gate until that is done; do not repeat guard-only probes as GPU acceptance.
Future matching GPL source delivery must include these exact helper sources,
patch0014, interfaces, config and build scripts, not only the older published
managed snapshot. Full adaptation/public-release requirements remain open.
