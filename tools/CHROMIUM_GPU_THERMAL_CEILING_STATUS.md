# Owned GPU Thermal Ceiling Enforcement

2026-10-26. Follows [observer-only initialization](CHROMIUM_MALI_OWNED_RESOURCES_STATUS.md).
This is a prerequisite for replacing the old monitor, **not completion of the
temperature notifier/QoS lifecycle or device GPU acceptance**. Current Mali
targets remain compile-only; no new module was loaded or runtime/AMR replaced.

## Reproduced Failure And Fix

The previous temperature helper published `maximum_hz` but only applied the
voltage floor to the domain. A real-source regression selected700MHz, published
a500MHz high-temperature limit, and observed that the hardware boundary still
reported700MHz. The test failed before the fix. A target selected from an older
policy snapshot could also restore700MHz after the update.

- New GPL-exported `pen_gpu_domain_set_constraints()` atomically applies the
  validated voltage floor and frequency ceiling under the domain mutex. Active
  clocks are clamped immediately with the existing voltage/rate ordering;
  prepared/off domains cache the safe target without unproved powered IO.
- Every `set_target()` enforces the current ceiling under that same mutex,
  including stale and OPP-notifier-reentrant requests. Constraints do not rely
  on an eventually delivered QoS callback for hardware safety.
- Floor-only updates retain the ceiling. Invalid catalogue frequencies or
  voltages change nothing. Zero ceiling removes the constraint without silently
  raising frequency; a later normal target may request more performance.
- Hardware failures retain the existing unknown-state ownership and refuse
  further IO. Temperature metadata is published only after successful physical
  constraint application, without holding Mali's target/platform locks over
  synchronous OPP notifications.
- The actual Mali PM target returns the domain's effective nominal target, not
  its older requested selection. A temperature-change injection between policy
  lookup and target application verifies the returned/cache/applied500MHz match.

The canonical helper sources are the single implementation; no duplicated
driver patch body or new builtin kernel API is added. Helpers and Mali must be
built from matched inputs; do not mix this helper with an unreviewed older
binary or force-load anything into stock kernels.

## Tests And Builds

Actual production domain/supply tests pass59 scenarios, including eight new
constraint cases: active/prepared/off operation, invalid requests, voltage/rate/
readback failures and concurrent target/ceiling updates. Joint OPP tests pass42
cases, including the reproduced ceiling failure and synchronous metadata
notification re-entry. Actual PM/helper tests pass20 cases, including the stale
selection injection. All use ASan/UBSan; clocks, regulator IO, genpd and kernel
services remain explicit boundaries, not physical GPU tests.

```sh
python3 chromium/tests/test_gpu_domain.py
python3 chromium/tests/test_gpu_opps.py
python3 chromium/tests/test_pen_mali_pm.py

# Explicit diagnostic requiring the retained c4ddc43 Git history:
python3 chromium/tests/test_thermal_ceiling_regression.py

/srv/wpe-build/chromium-build/venv/bin/python -B \
  chromium/tests/test_pen_mali_pm.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0
```

The source-backed PM variant also compiles actual RK callbacks and pinned PM
inlines/recommendation logic. Its receipt is
`/srv/wpe-build/chromium-pen/logs/mali-thermal-ceiling-pm-source-20261026.json`,
SHA256 `8396129b7352650411bdba99cec444a5821e1851e1e1cead250f073297f765a3`.
The receipt also binds the actual PM/helper sources and fixture actors and
checks them unchanged during execution.
It is not complete runtime-job recovery or real kernel PM concurrency testing.

The history-backed diagnostic compiles the actual pre-fix helper files from
`c4ddc43` and the current helpers against the same fixture. Both old direct and
reentrant ceiling cases reproduce their expected assertions; both fixed cases
pass. Its receipt is `mali-thermal-ceiling-history-control-20261026.json` in the
same log directory, SHA256
`6f3382ed9ee1be91e5a98557dda7a27ffcc37c8a1573015c9508feebdec45082`.
It remains separate from default tests so source archives need not carry Git
history. Normal fixtures retain the new regression cases.

Full `npm test` passes, including existing runtime/AMR integrity and patch checks.
`npm run check` exits0 with the existing optional cnpm advisory. The final PM
input-fingerprint fixture was also rerun separately. This is not a new AMR build
or whole-engine sanitizer/device acceptance result.

Pinned GCC10.3 ARM64 builds pass source/controller/patch/overlay/toolchain
postchecks. The helper links against the coherent **reference** symvers, not a
complete stock ABI proof. Its new function has a GPL export and real code in
the ELF. The Mali object still retains the explicit loading refusal.

| Artifact | Location / SHA256 |
| --- | --- |
| Helper output | `/srv/wpe-build/research/mali-g17/helper-module-n25o31id` |
| `pen_gpu_power.ko` | `0dd0171583a79a5e39c5c35383ab58da5647454048789db4632ebd1551e02be2` |
| Helper receipt | `28cac454152774bb8f6c3b6b02f9ff052461359d0b21ae3c0fff548480227b30` |
| Mali output | `/srv/wpe-build/research/mali-g17/compile-only-yrpm4rpy` |
| Mali aggregate | `d1a0ea37a0c4d497253ce747ad4dffae2a77d417180ded850097272c2b975d50` |
| Mali receipt | `57b7c5d5eb133d5c2c75e8ccf3a05e304f84e5cd0f9a70d9b4cbc53f329aa6d8` |

The platform helper remains byte-identical to the prior version, and the new
power helper's undefined kernel-import set is unchanged from the
previous guarded helper. This reduces the changed ABI surface, not a complete
stock layout/ABI proof. Browser,
userspace Mali, WPE rollback and user data are untouched. Future corresponding
GPL source delivery must include the exact changed domain/policy sources and
interfaces, PM overlay and applicable prior patches, config and build scripts.

## Remaining Integration

Read-only Y02 and Y07 queries both report `soc-thermal` in the actual
`rockchip-system-monitor/rockchip,thermal-zone` property, matching thermal_zone0;
battery is a distinct zone. Orange remains offline. These observations select
the configuration-driven temperature source; they are not module tests.

Next create and drain module-owned monitor notification/work/QoS state, perform
an initial configured-zone read before admitting jobs, preserve cooling, and
propagate initialization errors rather than continuing without devfreq. Avoid
holding target/platform locks across metadata or QoS notifications. Cache
publication after external thermal transitions and full runtime fatal-power/job
handling still need integration; this ceiling guarantees hardware constraints,
not that every observational cache remains instantaneous under concurrency.

Finish final stock export/layout/ABI and teardown proof before actual driver
loading, node/EGL/GLES/GBM, Chromium GPU composition, suspend/resume and removal.
No full-engine/media/performance or public-release acceptance is claimed here.
