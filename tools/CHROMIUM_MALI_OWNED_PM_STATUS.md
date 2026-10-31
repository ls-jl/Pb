# Actual Mali Owned PM And DVFS

2026-10-26. Follows [binding ownership](CHROMIUM_GPU_BINDING_GUARD_STATUS.md).
This batch connects the calibrated owner to actual Mali callbacks, not only a
standalone power probe. It remains **compile-only**, with
`driver_loading_allowed=false`. No kernel, boot, persistent DTB, browser runtime,
AMR or device was changed by this batch; no GPU hardware acceptance is claimed.

## Implementation

- `chromium/driver-overlays/pen_mali_pm.c/.h` are the single editable source.
  The explicit `g17-pm` compiler target copies them into isolated Mali sources
  and applies driver patch0015 after the guarded-binding patches. Both original
  and copied hashes are checked after compilation; ordinary runtime builds do
  not select this intermediate target.
- Real RK power-on/off and devfreq target callbacks use the owned calibrated
  domain. The root owner outlives driver unregister/drain; no helper callback
  into destroyed Mali storage is introduced. A sticky first error prevents
  further transitions whose state cannot be proved.
- PM callbacks hold the existing platform mutex. DVFS uses a separate target
  mutex, which is never held across synchronous runtime PM: that operation can
  flush devfreq work which itself needs the target mutex. Cache publication is
  serialized with domain transitions.
- Resume prepares calibrated headroom before runtime PM, then activates the
  pending SCMI target even when `pm_runtime_get_sync()` returns1. A failed get
  returns its acquired usage reference with `put_noidle`; activation failure
  retains the reference until PM disable/drain. Normal off enters standby
  before suspend and releases physical owners only after confirmed suspension.
- Disabled runtime PM is not evidence of powered hardware. Only the actual
  internal system-resume phase permits that path. System suspend retains
  prepared headroom for later genpd transitions. Foreign PM references are not
  released, and wake/usage ownership is balanced once.
- Early register access, property reads and reset/clock acquisition now reject
  negative power results before MMIO or publishing `gpu_powered`. Positive1
  means successful state loss, not an initialization error; a regression test
  caught accidental reuse of that result as the reset method's generic `err`.

## Tests And Evidence

The actual PM client and production OPP/domain/supply implementations pass19
ASan/UBSan scenarios: normal/already-active resume, resume/activation/target/
suspend errors, foreign references, disabled PM, thermal cap, system sleep,
cached targets, shutdown and10 normal cycles. RPM core, genpd, clocks, regulator
IO and Mali structures remain explicit harness boundaries.

The source-backed mode additionally compiles the real RK callback bodies,
seven pinned kernel PM inline functions and real `devfreq_recommended_opp()`.
An old real callback reproduces the missed activation on return1. Concurrent
target workers inside the synchronous PM boundary verify the lock ordering;
this does not claim real kernel workqueue or hardware concurrency coverage.

```sh
/srv/wpe-build/chromium-build/venv/bin/python -B \
  chromium/tests/test_pen_mali_pm.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0

/srv/wpe-build/chromium-build/venv/bin/python -B \
  chromium/tests/test_g17_power_error_propagation.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

The second test reproduces four old power-error failures and passes12 candidate
cases with negative/zero/positive callback results. It uses complete early and
feature methods, but only literal acquisition prefixes of reset/clock methods;
it is **not complete runtime job-recovery coverage**. Compiler guards pass30.

The full `npm test` run passes all repository groups, including the new PM
fixture and existing runtime/AMR integrity checks. `npm run check` exits0 with
the existing optional cnpm advisory. The source-backed PM test was rerun after
the final acquisition-prefix fix. These are host/source/build results, not a
whole-engine sanitizer run or a new device/performance acceptance result.

Final ARM64 GCC10.3 aggregate:
`/srv/wpe-build/research/mali-g17/compile-only-aoo4buqp`.
All source/controller/toolchain postchecks pass. The ELF defines all nine
required PM entry points and imports the owned activate/deactivate/target and
runtime-PM operations. It is a relocatable object, not a loadable approved KO.

| Evidence | SHA256 |
| --- | --- |
| Aggregate object | `4e375bd7c03b25932a61ec063c77172c0c87f2d9c833de53740f10e86ad4a277` |
| Compile receipt | `79e02db2d6c86eb7920ddffe8893b6918b089fb0e30501e1085f5c097a289b25` |
| Driver patch0015 | `870b2d2749af64bdc6b78adc922397ab42ff80d506c64f64a8127f91f5aba0e5` |
| PM implementation | `094c2ee64fffa4bd59c08bec62f0de0980c40e256bcd5499b2599bbc16a9c76d` |
| Source-backed PM receipt | `c85eead03b9ac4a219e479de80f1559356c0d6b679dcccae45f4c5e6b4f72a70` |
| Power-error receipt | `6f6feb8861060861c5a3c9ddd221feda66f4260d78b0a0c5b979725263ae870d` |

Receipts live under `/srv/wpe-build/chromium-pen/logs/` with names
`mali-owned-pm-source-tests-final-20261026.json` and
`mali-owned-pm-power-errors-final-20261026.json`. Original reference kernel
revision/config and all selected input hashes are in the compile receipt.

## Next Required Integration

1. Replace legacy `power_control_init/term`: use root-owned calibrated metadata
   and borrowed/read-only trace clock references, not duplicate regulator,
   prepare/enable or legacy OPP-helper ownership.
2. Replace builtin Rockchip monitor registration with explicitly owned thermal,
   QoS, notifier/work lifetime and error propagation. Do not hold target/platform
   mutexes across OPP metadata notifications that can reenter devfreq.
3. Complete runtime fatal-power/job handling and drain IRQ/work/devfreq/PM before
   destroying callback storage. Void active-context callers need coordinated
   failure semantics; decrementing counts alone would cause later underflow.
4. Prove final stock exports/layout/ABI and normal linking before hardware
   admission. Then validate node, EGL/GLES/GBM, actual Chromium composition,
   suspend/resume and normal owned-module removal on each eligible device.

The final object still imports legacy clock preparation, optional regulator,
OPP registration and `rockchip_system_monitor_register`; this is evidence of
unfinished initialization, not justification to bypass the loading refusal.
No repeated guard-only trial substitutes for completing these source paths.
Include the exact overlays, patch0015, helper sources, configuration and build
scripts in the future matching GPL source delivery; older published source
snapshots do not automatically cover this new binary.
