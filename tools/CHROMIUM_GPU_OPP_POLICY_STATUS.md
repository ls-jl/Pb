# Stock GPU Calibration And Prepare/Return

Follow-up: [physical thermal-ceiling enforcement](CHROMIUM_GPU_THERMAL_CEILING_STATUS.md)
corrects the original metadata-only frequency limit described below. Historical
prepare/return hashes and hardware scope remain unchanged; the new helper has
not received a device acceptance result yet.

2026-10-26. Follows the [owned power controller](CHROMIUM_GPU_DOMAIN_STATUS.md).
The new helper now performs a real calibrated prepare/return cycle on Y02's
stock kernel. This is **not a Mali bind, GPU job, node, EGL or browser pass**.
Orange is offline; Y07 has a stock Mali driver and is not an eligible target
for this unbound-device diagnostic. Full Chromium adaptation remains active.

## Public-API Calibration Owner

`chromium/kernel-compat/pen_gpu_opps.c` owns a fresh, per-device metadata table.
It preserves the original Rockchip attribution and GPL notices and uses public
OF/NVMEM/OPP APIs, not private core structures or new built-in interfaces.

- Decode the real PVTM, MBIST and OPP-info cells, including NVMEM bitfields,
  per-child named/default voltage properties and calibrated voltage limits.
  The measured Y02 cell selects L2; Orange's earlier read-only cell selects L1.
- Reject pre-existing tables, even empty ones; keep explicit module/device and
  property/table references. Failed table creation unwinds through the public
  API. Teardown verifies that static OPPs and borrowers are drained before
  releasing the table/property handle. Unknown borrowers retain bounded owners.
- Keep immutable calibrated nominal OPPs separate from the cold voltage floor.
  Temperature changes apply the physical floor before publishing new metadata;
  a separate snapshot lock permits synchronous OPP-notifier re-entry.
- Preserve cold hysteresis and high-temperature frequency limits. Unsupported
  AVS/shared/multi-rail or measurement-based calibration fails explicitly rather
  than guessing. This is not a universal board adapter.
- Validate the exact domain device/catalogue before temperature writes. The
  helper stores no borrowed kbdev/domain pointer or callback into Mali.

Mali still must own and drain temperature/QoS/notifier/devfreq integration,
apply the published frequency ceiling and bypass its unsafe old monitor path.
This component alone does not subscribe a notifier or establish that lifetime.

## Physical Controller Corrections

Prepare now verifies actual rail voltage after enabling and rereads the main
clock after all four clock leases are acquired. Unexpected frequency changes,
read failures or insufficient voltage cannot publish a false PREPARED state.
Failures retain independent ownership; no high-clock rollback is attempted.

After clocks are returned, shutdown withdraws **only its own** voltage vote with
the public `regulator_set_voltage(0, INT_MAX)` operation before disabling its rail
lease. Actual stock core functions reproduce that disabled consumer requests
otherwise remain effective. CPU/NPU constraints stay authoritative; the code
does not force a captured rail voltage or alter foreign counters/references.

## Explicit Native Diagnostic

`pen_gpu_bootstrap.c` is opt-in (`prepare_probe=1` and a trial nonce), not part of
the runtime. It creates calibrated metadata, prepares the domain, exposes a
bounded readiness record, and normally returns all resources on unload.
It never activates the GPU, sets a clock rate, binds Mali or submits jobs.
The companion actor checks same-build hashes, stock exports, active boot and
selected ABI witnesses before normal loading. It never force-loads or races
removal against a live timed-out kernel job.

Final isolated output: `/srv/wpe-build/research/mali-g17/helper-module-7kx50_fc`.
Pinned GCC10.3.1/config/source/reference-symvers inputs are unchanged; source,
controller and toolchain post-checks pass. The symvers is not the original stock
build's complete ABI proof. Kernel helper init itself still performs no IO.

| Artifact | SHA256 |
| --- | --- |
| `pen_gpu_power.ko` | `32bdfb57d1b9f539d1be6483759efc064392153fa042c6938b8abb0e60b06010` |
| `pen_gpu_bootstrap.ko` | `199cd16e5c6f1cc08f392af11b621c238939f6e1e0067f7d30cb000a3b924936` |
| `pen_gpu_platform.ko` | `cc7bbe47d570c232f931c24ca458eb74a236d7f15dc179d0f76f39417d710ffb` |
| Build receipt | `2c499479365b353ba650c505c2716334f806ec8d8ffb70eee22d31196529a37c` |

Earlier `rwq89z6k` fails real kernel compilation because `current` is a kernel
macro; the member is renamed `published`, and the host boundary now reproduces
that macro. `n4vtsve0` compiles but fails the import gate on compiler-generated
`memmove`; both stock export sets contain it. `cx2i62yv` predates final readiness
checks. These failures/intermediates remain separate, not promoted or rewritten.

Reproduce the isolated build using the pinned source/config/GCC arguments in
the [driver build guide](../chromium/driver-patches/README.md), adding:

```text
--target supply-bridge --historical-config --link-helper
--bootstrap-probe --platform-helper --reference-symvers <verified-reference>
```

This enables only the research diagnostic, not automatic runtime loading.
`gpu_module_trial.py --help` describes the paired module, same-build receipt,
stock export and per-device boot/layout evidence required before device IO.
Never substitute another pen's witness because its kernel release matches.

## Y02 Hardware Result

Evidence: `/srv/wpe-build/research/mali-g17/opp-bootstrap-20261026-h/y02-native-a`.
Receipt SHA256:
`4cd9555aa2dda3f4d54a38840654ec8ca3e186561dbd5cd7fbb1c908edb05ea4`.

| Observation | Before | Prepared | After normal removal |
| --- | --- | --- | --- |
| Shared rail users | 4 | 5 | 4 |
| Rail voltage | 825000uV | 925000uV | 825000uV |
| Owned clocks | 0 | 4 | 0 |
| Calibration | not installed | selector2, five OPPs, cold floor925000uV | removed |
| Main rate | not programmed | observed500MHz, no rate request | no rate request |

The nonce-matched ready and exit_status=0 markers both exist. Boot and MiniApp
identity remain unchanged, existing taint4096 gains no bit, no new warning or
oops occurs, all owned modules and temporary files are removed. The existing
enabled GPU platform object and DT status remain unchanged. No browser, WPE
data, package, boot/kernel image, persistent DTB or GPU workload is changed;
MiniApp is not paused.

## Tests And Remaining Gate

Production implementations run jointly under ASan/UBSan:51 domain scenarios,
37 policy scenarios and13 bootstrap scenarios. Kernel interfaces are boundaries,
not simulated claims about physical hardware. Separate actual-source stock
regulator tests cover three disabled-vote/foreign-vote/failure cases. ELF,
actor and compile guards cover7,11 and23 cases respectively. Full `npm test`
and `npm run check` pass; check retains its existing optional cnpm advisory.

Next connect this calibrated owner to the real Mali init, PM, target and thermal
paths before linking/loading a driver. Prepare before bus PM-domain attach;
activate after successful resume even when runtime PM returns already-active;
deactivate before suspend and drain jobs/work/IRQ/PM before returning resources.
Old raw regulator/OPP controls and duplicate borrowed-clock cleanup must be
bypassed in stock mode. Independent helper retention cannot make freeing an
undrained kbdev safe. Only then test real Mali/node, EGL/GLES/GBM, Chromium and
repeated suspend/unload. Include these exact GPL sources and build inputs in any
future source companion; the older published managed bundle does not contain
this new code and is not automatically an exact companion for these modules.
