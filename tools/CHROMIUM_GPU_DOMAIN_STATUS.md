# Owned GPU Power And Clock Controller

2026-10-26. Follows the [Mali driver handoff](CHROMIUM_GPU_DRIVER_HANDOFF_STATUS.md).
This batch implements the physical sequencing component needed by that stock
driver. It is **not yet connected to Mali's calibrated OPP/PM callbacks** and
has not run physical power transitions on a pen. No GPU/node/browser acceptance
or complete adaptation is inferred from compilation or host fault tests.

## Production Component

`chromium/kernel-compat/pen_gpu_domain.c` is compiled into `pen_gpu_power` beside
the independent supply owner. It uses public clock/regulator APIs, not private
OPP/regulator structures or new built-in interfaces. Its bounded catalogue is
copied from the caller, which must supply validated calibrated OPPs. Admission
requires an unbound RK3562 Mali device, one rail and four named clocks. The caller
must hold the admitted device and exclude competing driver attachment.

The controller owns its device/module references, rail consumer and four clock
handles, independently of kbdev. A registry rejects another owner of the same
OF node, including a recreated platform object. At most eight contexts and32
OPPs per context are allowed. The current contract requires increasing rates,
nondecreasing positive voltages and valid voltage caps; it is not a universal
multi-rail/board adapter.

| State/operation | Actual behavior |
| --- | --- |
| OFF | Target/floor updates are cached without hardware IO. |
| prepare | Read current frequency, use the voltage required by its ceiling OPP and the pending target/floor, establish the owned rail lease, then prepare/enable all four clocks. Never set SCMI frequency before PM-domain attach/resume. |
| PREPARED | New target/floor may raise voltage headroom but cannot lower it or set frequency. |
| activate | Caller has completed PM resume. Raise voltage before frequency increases, verify the resulting clock rate, then lower excess voltage only after frequency is safe. |
| ACTIVE | Serialized target/floor changes use the same ordered transition. Unexpected clock changes fail closed. |
| deactivate | Caller drains jobs before PM suspend. Preserve the original RK3562 200MHz SCMI standby request and enter PREPARED; subsequent DVFS caches targets without changing frequency. Voltage headroom stays until PM is down. This is not a rendering/refresh cap. |
| power_off | Refuse ACTIVE state. After caller finishes PM suspend/detach, return only acquired clock leases in reverse order, then the rail lease. |
| put | Prepared/active close returns EBUSY without consuming the pointer; OFF closes normally. |
| UNKNOWN | Failed/indeterminate voltage, clock, rail-return or caller PM/drain retains independent owners and all handles. No rollback to a higher frequency, retry IO or freeing unknown resources. Put consumes the caller pointer into bounded retention. |

APIs require sleepable caller context. The caller remains responsible for GPU,
IRQ/work and PM-domain draining; this controller does not pretend to prove that
draining occurred or attach a PM domain itself. UNKNOWN status reports the last
verified frequency, not a claim about the current physical frequency.

## Failure Tests And Original Monitor Evidence

`python3 chromium/tests/test_gpu_domain.py` compiles the production controller
and supply owner together under ASan/UBSan, with instrumented kernel boundaries.
Its46 scenarios cover constructor unwinds, foreign/shared references, prepared
headroom, ordering, four individual clock failures, voltage/readback errors,
no high-clock rollback, caller PM abort,10 repeated cycles and concurrent target
updates and standby caching/failure. Prepared-floor/target tests initially fail and are fixed by immediate
headroom raising without frequency programming. This is not hardware testing.

The separate actual-source regression
`test_g17_monitor_allocation.py --source-root <pinned-kernel>` extracts the real
OEM parser/register/set_opp/unregister functions unchanged. Normal registration
passes; parser allocation failure leaks its table reference; registration then
ignores that error and reaches a sanitizer-confirmed NULL access. The control
receipt deliberately says `monitor_fixed=false`. No pen is crashed to reproduce
this source defect. Private receipt:
`/srv/wpe-build/chromium-pen/logs/stock-monitor-oom-20261026.json`, SHA256
`8b98ed2d5510d2269272afcdee06fa411224a17543fe0554ae9619db48a84ce6`.

## Original-Compiler ARM64 Build

Final isolated output:
`/srv/wpe-build/research/mali-g17/helper-module-zx_o8_mk`.
The pinned GCC10.3.1/preparation config/reference symvers flow is unchanged.
The symvers is not an original stock export dump and does not establish full
kernel ABI. All source/controller/toolchain post-checks pass. The constructor
is still exactly return-zero; merely loading this helper performs no power IO.

| Artifact | SHA256 |
| --- | --- |
| `pen_gpu_power.ko` | `faef6636b05bfacfaff93cdb033a31e89e77467acdda87530bf81042c05fd564` |
| `pen_gpu_probe.ko` (unchanged) | `a3ac21c21dbe08f0262aea280b8ec5337857927a3e91f725995a96ff483f9cd5` |
| `pen_gpu_platform.ko` (unchanged) | `cc7bbe47d570c232f931c24ca458eb74a236d7f15dc179d0f76f39417d710ffb` |
| Build receipt | `46a1c38659c8d54a1889708767ce9ba1b4aa8d37aa5e126ba38ef4fed145a273` |

Module scaffold and actual imports resolve against both audited Orange/Y02
stock kernels. Compilation now requires the clock ownership operations, so
silently omitting this component does not pass the build gate. Previous output
`helper-module-pnzho3tp` lacks the final abort/log/gate changes, and
`helper-module-4iv1tpcr` lacks the standby state gate; both are intermediate.
No driver, engine, runtime or AMR is replaced or installed in this batch.

Full `npm test` completes successfully; the last standby addition is then
checked separately by rerunning all46 domain sanitizer cases against the final
source. Unchanged supply/ELF/build guards retain their full-suite results.
The joint production owner + actual vendor regulator functions also pass10
separate sanitizer scenarios, including shared consumers and failed returns.
`npm run check` exits0 with the existing optional cnpm advisory. These source
tests and scaffold checks do not claim physical clock/regulator acceptance.

Read-only final-device checks still show stock aarch64/5.10.160 on Orange/Y02,
the same boot IDs and MiniApp PIDs2103/221, rail users4 and existing taint4096.
Neither has a Mali node or a test power/platform module loaded. Y07 is offline.
No hardware load job, reboot, MiniApp pause or user-data operation occurs here.

## Next Required Integration

Build module-owned OTP/named-OPP selection and temperature state using the
available public NVMEM, OPP metadata, QoS and temperature-notifier APIs. Both
audited stock export sets contain the18 inspected APIs for this route. Preserve
NVMEM bitfields, per-device PVTM/MBIST/OTP calibration, low-temperature floor,
thermal cooling and source ownership. Do not call the unsafe OEM monitor
registration, guessed extra puts or measurement routines that bypass this owner.

Wire the resulting catalogue before real Mali registration, activate after
PM resume even when `pm_runtime_get_sync()` reports already-active, deactivate
before suspend, and finish GPU/PM drain before power_off/put. This independent
controller cannot make freeing an undrained kbdev/IRQ/work safe; the Mali-side
failure paths still need their own verified ownership. Then admit real node,
EGL/GLES/GBM, browser composition and repeated native suspend/unload. Do not
repeat unchanged read-only probes or report this unconnected component as a
working Mali driver. Full adaptation remains active.
