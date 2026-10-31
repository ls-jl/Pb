# Calibrated Power In The Actual Mali Entry

2026-10-26. Follows [Y02's prepare/return result](CHROMIUM_GPU_OPP_POLICY_STATUS.md).
This batch connects that owner to the actual Mali module init/exit, before the
platform bus can attach genpd. It is **compile-only**, not a loadable/released
Mali driver, node, GPU job, EGL or Chromium acceptance. No module or package is
installed on either online pen in this batch. Full adaptation remains active.

## Real Entry And Cleanup

`0013-g17-prepare-owned-power-before-platform-register.patch` extends0012 behind
the explicit `PEN_GPU_STOCK_OWNED_BOOTSTRAP` compile flag:

1. Admit the exact unbound device through the existing stock/factory path.
2. Acquire the public-API calibrated OPP owner and copy its nominal catalogue.
3. Construct the independent domain using that catalogue and cold floor.
4. Prepare rail/four clocks and verify PREPARED status before calling
   `platform_driver_register()`. Preparation never changes frequency.
5. Registration must still actually bind the expected device. On failure or
   exit, unregister first; only then return the domain and metadata, restore
   the factory guard and release device/symbol references.

An indeterminate physical return retains the independent helper owners; the
client does not guess counts or force IO to make cleanup appear successful.
Guard-restore failure remains independently retained by the factory. Cleanup
preserves its first error rather than overwriting a power error with successful
guard restoration. No kbdev pointer/callback is stored in the helper.

## Regression And Build Evidence

`test_g17_owned_bootstrap.py` extracts the actual original/new Mali entry blocks
and runs them jointly with production calibration, domain and supply source.
The old0012 entry fails the invariant at the exact mocked bus registration
boundary: no prepared owner exists before genpd could attach. The new entry
passes22 ASan/UBSan cases: enabled/disabled startup, malformed/stale identity,
missing symbols, foreign binding, existing table, calibration/clock/voltage
errors, unsupported rate, registration/probe failure, changed guard, borrowed
OPP metadata and failed drain/voltage return. Retention cases assert the backing
helper references survive after client globals are cleared.

The factory and driver registration/probe/MMIO are explicit mocked boundaries;
this test does not prove full real-driver PM/work/IRQ draining or hardware IO.
The older factory's actual-source tests and Y02's earlier native cycle keep
their separate scope. Source remains in the one production patch, not a second
Mali implementation in the harness.

```sh
/srv/wpe-build/chromium-build/venv/bin/python -B \
  chromium/tests/test_g17_owned_bootstrap.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

The compiler adds a separate `g17-bootstrap` target:0001-0010,0012,0013, with
the three exact project interface headers copied/hashed into private staging.
It does not apply0011, copy a second helper implementation, alter the kernel or
link/install a Mali KO. Default/handoff/managed targets keep their patch sets.
The26 compiler guard tests cover target/patch identity, private header staging,
required actual imports, new-built-in-API rejection and refusal of unpatched or
driver-link shortcuts. Three new guards fail before implementation.

Original GCC10.3.1/config isolated output:
`/srv/wpe-build/research/mali-g17/compile-only-x_5_7mvc`.

| Evidence | SHA256 |
| --- | --- |
| AArch64 `bifrost_kbase.o` | `9e5ab633c8fcd518e91108aaf69e5b442a17edda0318193f2fe9246810bc8fd3` |
| Build receipt | `77f3d917774edd7dd6e5de3d090c0dbbaebf75636822f9cce3aed0488cdd2930` |
| Patch0013 | `675c77dc7c8f80adbd64a738c16b23f21b470879f333219ec24ffdce810293cd` |
| Actual-source test receipt | `02e58c9d0f736ffda72b5d93e920b76199029aa4b6e0059e76aa567d070009ca` |

All source/controller/toolchain post-checks pass. The ELF imports every required
policy/domain preparation and cleanup API; those calls are not compiled away.
Its receipt explicitly records `driver_loading_allowed=false` and remaining
legacy physical imports. Matching the old compiler/configuration does not
establish the full stock kernel ABI. No engine, runtime or AMR is replaced.

Full `npm test` passes with the new26-case compile guard suite and unchanged
runtime/AMR checks. `npm run check` exits0 with the existing optional cnpm
advisory. The old actual-source0012 handoff regression also retains its14-case
pass and identical receipt hash; the explicit0013 joint source test is separate
from npm because it requires the pinned external kernel tree.

## Required Next Integration, Not Optional Optimizations

Do not load this aggregate or simply rename it to a KO. Replace the legacy
physical/monitor paths before actual driver admission:

- Extend guarded ownership to the enabled stock device through preparation,
  binding and error unwind. A momentary unbound check is not exclusive bus
  ownership; a late foreign bind must retain both physical and metadata owners,
  not power down or remove a table used by that driver. Test that race explicitly.
- `power_control_init/term`: retain only independently acquired read/trace clock
  handles, not duplicate clock prepares or regulator/OPP-table ownership.
- Rockchip PM: activate after successful resume including return1; deactivate
  before suspend, and return clocks/rail only after verified PM/GPU/work drain.
- Devfreq: target the independent domain, clamp calibrated temperature/cooling
  limits, preserve honest frequency/voltage caches and drain notifiers/QoS/work.
  Never call the unsafe old system-monitor register or core set-rate helper.
- Handle the discovered error sinks: `kbase_pm_register_access_enable()` drops
  the power callback result, `kbase_pm_clock_on()` converts a negative result to
  a true reset flag, and `kbase_backend_devfreq_init()` ignores failures. Failed
  power/thermal setup must not be followed by MMIO or a false successful probe.
- Validate all init/remove error branches, delayed jobs, IRQs and in-flight work
  before allowing module linking, then apply real stock ABI/export gates and
  bounded load/node/shader/browser/suspend/unload tests on eligible pens.

Y02 and Y07 are online; Orange is offline. Y07's stock bound driver is not an
unbound-device diagnostic target and is not unloaded. Do not substitute Y02's
earlier prepare cycle for a real Mali/browser result. Include this exact patch,
helper sources, configs and build scripts in any future matching GPL source
companion; the previously published managed snapshot does not contain0013.
