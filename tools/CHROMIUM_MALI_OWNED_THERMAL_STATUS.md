# Actual Mali Owned Thermal Subscription

2026-10-26. Follows [physical ceiling enforcement](CHROMIUM_GPU_THERMAL_CEILING_STATUS.md).
The actual Mali entry path now uses a module-owned temperature/QoS controller,
not a builtin per-device monitor instance. This is still **compile-only Mali**:
runtime fatal-job/IRQ/work draining and final stock ABI remain open. No module
load, device write, browser launch, engine/runtime or AMR replacement this batch.

## Implementation And Lifetime

`chromium/kernel-compat/pen_gpu_thermal.c/.h` are GPLv2-only canonical sources.
The helper is selected explicitly by `--thermal-helper`; historical helper
builds do not link it. Driver patch0017 is selected only by `g17-thermal`, after
the guarded PM/resource chain. Ordinary runtime selection is unchanged.

- Find exactly one available `rockchip,system-monitor` DT node and copy its
  `rockchip,thermal-zone` property. Reject missing, empty, oversized or ambiguous
  configuration; never guess a sensor from a marketing model.
- Validate domain/device/catalogue identity and an off/prepared domain. Read the
  configured zone and apply calibrated temperature policy synchronously before
  power preparation and Mali driver registration. Read again after subscribing
  to close the initial sample/subscription gap.
- Own one maximum-frequency QoS request, early module/device references and a
  bounded per-device list entry. Only validated physical constraints are
  published to QoS; existing devfreq/cooling remain enabled. Required devfreq
  initialization failures now propagate instead of continuing without it.
- The system monitor's public blocking notifier only schedules/coalesces work.
  One freezable work item rereads the configured sensor every2 seconds, including
  when the builtin monitor suppresses small temperature changes. No stale event
  payload becomes the authoritative temperature.
- Only the controller's apply mutex spans temperature/OPP/QoS updates. Mali
  platform, target and devfreq mutexes must not span synchronous notifications.
  Fault tests reenter the actual domain target from QoS without deadlocking.
- Actual system resume calls a synchronous thermal refresh before restarting
  GPU jobs: freezable polling may not have thawed yet. This is outside Mali PM
  locks. Temperature failures seal the domain and prevent new transitions;
  `pen_mali_pm_error()` also observes external domain failures before its
  already-powered shortcut.
- Stop serializes repeated callers, marks the controller stopped, unregisters
  the notifier and joins the work outside GPU/device locks. Scheduling and the
  stop flag use the same mutex; no requeue is possible after completed stop.
  QoS remains alive until driver/devfreq/job drain, then normal put removes it.
- Unknown binding or failed QoS removal consumes the stopped controller into
  bounded independent retention. Borrowed policy/domain pointers are cleared;
  no late callback can touch freed Mali/root storage. It retains its own device,
  module pin and live QoS memory until reboot. Never force unload that state.

The real exit path stops thermal callbacks before `platform_driver_unregister`;
release also stops before acquiring the guarded device-lock lease. The foreign-
binding branch retains QoS without new physical/metadata operations. Legacy
Rockchip monitor registration, monitor voltage adjustment and calibration calls
are excluded from this target, not silently invoked against uninitialized
`opp_info`. Historical targets retain their original source controls.

## Tests And Negative Controls

- The pinned actual old monitor still reproduces its OOM NULL access and table
  reference leak. Those controls were recorded before replacing the caller;
  no stock kernel function was patched or installed to hide the failures.
- 35 actual thermal/policy/domain/supply ASan/UBSan cases cover initial samples,
  subscription failures, work coalescing, cold/hot limits, synchronous refresh,
  two concurrent stops, stop during a blocked sample, partial QoS acquisition,
  removal failure and independent retention after root objects are freed.
- 31 source-backed actual Mali startup/exit/controller cases cover preparation
  before bus registration, original error propagation, failed probes, unknown
  binding, thermal failure, owned teardown and the required-devfreq wrapper.
  Resume call ordering is additionally inspected in the actual source. The
  bus/probe/factory services are mocked; real Mali jobs are **not** exercised.
- 21 actual PM/helper cases include an external thermal/domain failure while
  `platform->is_powered` is still true; a repeated power-on must return the
  error without another power operation. Real RK callback and pinned PM inline
  variants pass separately. Compiler guards pass32; the old27-case guarded
  startup control still passes.

The fixture APIs model providers, QoS/notifier registration and work scheduling;
these are not actual kernel scheduler, full-engine sanitizer or hardware tests.
Final receipts bind production helpers, interfaces, fixture actors and patches
and verify the inputs remain unchanged while testing.

Full `npm test` passes, including the default thermal fixture and existing
runtime/AMR and patch checks. `npm run check` exits0 with the existing optional
cnpm advisory. Final input-fingerprint and root/PM fixtures were also rerun
separately; this is not a new whole-engine build or device acceptance result.

```sh
python3 chromium/tests/test_gpu_thermal.py
python3 chromium/tests/test_gpu_thermal.py --receipt

/srv/wpe-build/chromium-build/venv/bin/python -B \
  chromium/tests/test_g17_owned_bootstrap.py --thermal \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

## ARM64 Build Evidence

Pinned GCC10.3, original config and coherent reference symvers; source,
controller/patch/overlay and toolchain postchecks pass. That reference symvers
is not a complete stock ABI witness. The helper defines all six real thermal
APIs and imports sensor, notifier, work and QoS operations. Mali imports those
APIs and defines the actual resume hook; its tracked legacy physical import
set is empty. `driver_loading_allowed=false` and
`runtime_job_failure_pending=true` remain explicit.

The first helper build rejected `init_timer_key` and `delayed_work_timer_fn`,
which `INIT_DELAYED_WORK` introduces. Both were checked against the measured
stock export inventory before admitting them. No symbol check was disabled.

| Artifact | Location / SHA256 |
| --- | --- |
| Helper output | `/srv/wpe-build/research/mali-g17/helper-module-u_39ciub` |
| `pen_gpu_power.ko` | `924a2c74bffbe447b6a4023acc59fdcd3cf8b60edd79a235e1d82570a03c1bd4` |
| Helper receipt | `b3c222cdf85cdcadc14fea3a03c0524e0bedefcbc8dd3ca61727d676c1a26f92` |
| Mali output | `/srv/wpe-build/research/mali-g17/compile-only-oud4mfaw` |
| Mali aggregate | `a39cafe2f1afeada3ff4412a15950ba0eb7dcdf6c1942c8be0afe12765750c30` |
| Mali receipt | `5d0d991335dadf5d3f5c0b211d214988276009635928a2fb65d6de68f1fab36b` |
| Driver patch0017 | `611c7cbc5a3fb62cb599c23be4a110b039884ea1b95b64a56962941d87a31da5` |

Test receipts under `/srv/wpe-build/chromium-pen/logs/`:

| Receipt | SHA256 |
| --- | --- |
| `mali-owned-thermal-controller-tests-final-20261026.json` | `23ce613d615560f2513e0b4c69b451a3b03d12ebabb34fa538558216910362f5` |
| `mali-owned-thermal-root-tests-final-20261026.json` | `ee2fe65210450979fd19db77e96bb6a4aa366c07cd929e1a4ac142bc34b70e4e` |
| `mali-owned-thermal-pm-source-final-20261026.json` | `5d385293af41a33b658a12028b2452c823816043dfe33feb4b10117dc7bef711` |
| `mali-owned-thermal-old-monitor-20261026.json` | `8b98ed2d5510d2269272afcdee06fa411224a17543fe0554ae9619db48a84ce6` |

## Remaining Gates

1. Complete runtime fatal-power handling through real active-context/job/IRQ/
   reset paths. Do not decrement active counts without updating void callers;
   they would later idle an unowned reference. Thermal failure detection alone
   does not cancel already submitted jobs.
2. Prove the actual stock export and embedded QoS/notifier/work/timer/device
   layout boundaries and final module metadata. Equal release strings or this
   reference link do not authorize loading. Preserve Orange's separate factory
   boundary and Y07's existing stock driver.
3. Then link/admit actual Mali and test node, EGL/GLES/GBM, Chromium GPU work,
   cooling/QoS, long suspend/cold resume, sensor readiness, shutdown and normal
   owned module removal on eligible devices. Do not repeat guard-only cycles
   instead of advancing the actual driver.

Future corresponding GPL source delivery must contain this exact helper,
Makefile option, patch0017, prior applicable patches, canonical overlays, config
and build scripts. Older source companions do not cover this new binary.
WPE rollback/user data, userspace Mali licensing, full browser/media adaptation
and public security/performance acceptance remain separate unfinished gates.
