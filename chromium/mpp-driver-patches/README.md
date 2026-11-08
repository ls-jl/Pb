# Isolated Stock-Kernel MPP Encoder Candidate

Current Chromium builds use `/srv/chromium-build`. Dated output paths below
remain historical evidence; see the [migration index](../../tools/CHROMIUM_DIRECTORY_SEPARATION_STATUS.md).
Generate new receipts for a new build instead of editing the old paths.

This is a **compile-only research target**, not a loadable driver or a runtime
option. Do not rename the aggregate `.o` to `.ko`, replace `rk_vcodec`, call
private functions through kallsyms, or enable it just because `uname -r` matches.
No builder, package or supervisor selects it for a device.

## Why A Separate Service

Orange/Y02's actual stock `rk_vcodec.ko` exports three decoder-driver objects,
not the MPP core API. Adding only `mpp_rkvenc2.o` cannot import that API. This
candidate combines the official service, common, IOMMU and encoder objects so
their internal calls resolve inside one aggregate. Patch0001 restricts service
registration to the encoder and assigns distinct class/device/proc/driver names:

- Service OF compatible: `pen,rk3562-mpp-encoder`.
- Encoder OF compatible: `pen,rk3562-rkvenc`, retaining RK3562's540c data.
- Device/proc name: `pen_mpp_encoder`; class: `pen_mpp_encoder_class`.

It does not match stock service/encoder nodes, register stock decoder drivers,
create DT/platform devices or implement userspace routing. A missing stock
encoder node is not evidence of absent silicon. Y07's built-in encoder must not
be replaced or rebound.

## Mandatory Acquisition Boundary

Patch0002 checks the actual clock provider result, preserves errors including
`-EPROBE_DEFER`, rejects a duplicate clock acquisition and leaves existing
metadata untouched on failure. The encoder stops at the first missing/failed
clock or exclusive reset. It selects the RKVENC2 GRF slot registered by its
private service. Reset acquisition no longer uses the shared-group helper that
also deasserted resets; powered activation must perform checked reset changes
later. Optional/default rate metadata is unchanged, not a validated or applied
frequency policy.

Policy initialization errors now propagate instead of being logged and ignored.
0003 adds the metadata distinction below. The legacy configured policy's
reference cleanup and active-task teardown remain unfixed; do not load this
intermediate object.0004 adds the initial-probe transaction below, not complete
driver lifetime acceptance.

## Optional Policy Classification

Patch0003 implements an explicit no-policy branch for the measured Y07-shaped
metadata without disguising configured failures:

| Metadata | Candidate policy result |
| --- | --- |
| No OPP, no declared supplies | Policy no-op succeeds; no regulator/clock-table/monitor registrations. |
| No OPP, declared supplies | `-EOPNOTSUPP`: owned fixed-supply support is still pending, not an invalid-hardware claim. |
| OPP present, no declared core rail | `-EINVAL`: this candidate cannot use implicit aliases/dummy regulators. |
| OPP phandle unresolved or disabled | Reject before registrations; return the temporary descriptor ref exactly once. |
| Configured, valid OPP/core rail | Retain one/two-supply registration and mandatory backend errors, including `-EPROBE_DEFER` and `-ENOENT`. |

The fixed-clock classification does not set a frequency or voltage and does
not validate hardware-safe rates.0002 still requires clocks/resets; powered
activation must later validate and use the owned profile. No dummy OPP or rail
is synthesized. Optional-monitor error behavior is source-compatible, **not**
proof of thermal/monitor lifetime safety. Configured backend ownership remains
unaccepted. This is metadata compatibility, not a ready-to-load encoder.

The pinned core registration API uses `regulator_get_optional()`. The old empty-
policy failure proves an unnecessary lookup, not actual dummy allocation. A
valid firmware alias without a declared supply is not globally invalid; this
intermediate candidate does not admit implicit aliases. Fixed-supply and alias
ownership still need implementation where required, not a fabricated pass.

## Checked Initial Probe

Patch0004 binds the private RK3562 profile to HW ID `0x50603313` and a minimum
`0x6000` register region. It uses exclusive `devm_ioremap_resource()` rather
than inheriting the stock decoder-alias exception. A required IOMMU failure
is fatal; missing service/IOMMU devices defer probing without losing the
underlying error. Invalid reset-group metadata cannot publish a queue member.

HW-ID reads require successful runtime PM and all three clocks. Partial clock
enable unwinds only acquired references in reverse order. Failed PM get returns
its usage reference with `put_noidle`; successful get is balanced before HW ID
publication. Wrong/zero ID, clock-off or PM-put failure cannot publish success.
Failed initial probes unwind initialized hardware, IOMMU refs and queue/PM
state. IOMMU reference return is idempotent for this quiescent probe boundary.

This does not implement reset assertion/deassertion, safe rates, active-task
shutdown, fault/IRQ joining, configured-policy cleanup or module-load admission.
The supplied Rockchip reset controller has no status callback; do not invent
reset-state readback or claim an unchanged original reset state. Provider spies
can check reference accounting and error propagation, not prove physical
quiescence when a real provider fails to turn hardware off.

## Task Power And Terminal Errors

Patch0005 serializes the private single-active-task power state and binds PM,
clock and wake references to the owning task. Failed PM get returns only its
usage reference; a failed clock activation unwinds PM without publishing an
owner. Duplicate acquisition/return and an old task returning a newer task's
lease are rejected before provider calls. Failed PM retirement closes further
activation. An unknown clock retirement retains its PM/task queue owner;
retention is a bounded fail-closed condition, **not recovery or clean unload**.

The real common worker checks activation, frequency callback, IOMMU activation
and `run()` results. A pre-START failure unwinds only acquired resources,
publishes one terminal errno and wakes GET without reading result registers.
Normal and encoder slice/poll waiters return that error, including an error
arriving while waiting. A callback failure after START stays in the completion/
timeout path; it cannot be unwound as an unstarted task. Task reuse resets the
error. Publication includes kernel memory barriers; host tests mock those
barriers and do not prove ARM concurrency correctness.

Completion preserves callback/retirement errors. Timeout clears its stale
current-task pointer only after reported successful reset. Both paths retain
the running task reference when reset/clock callbacks report unknown retirement.
This tests the caller's
response to a reset result, not whether the real backend stops DMA. The vendor
`mpp_dev_reset()`/`rkvenc_reset()` and frequency helpers still hid underlying
errors at0005;0006 adds the checked backend contract below. Actual provider,
IRQ/fault and rate/voltage ownership remain unaccepted before load. Do not call a mocked successful reset physical quiescence or a
quarantined task a recovered encoder.

The internal power-helper signatures change only for this isolated Kbuild
aggregate. Unregistered decoder sources are not a supported build target with
these private headers; do not apply this as a generic stock `rk_vcodec` patch.
No userspace wire layout or stock module export is changed.

## Checked Reset And Rate Backends

Patch0006 binds reset to the task's powered lease, checks GRF/reduction/reset/
IOMMU errors and leaves `reset_request` pending on failure. The real RK3562
ops table supplies `reset_done`: availability/handshake metadata is published
only after IOMMU restoration, not from the low-level reset. The threaded ISR
also refuses to mark failed/retained retirement available. State observations
use acquire reads; host atomic spies are not ARM concurrency validation.

Soft-reset polling remains the first path. Hard fallback checks all reset
descriptors and every returned idle/assert/deassert error. An attempted idle
request stays owned until confirmed release; partial assertion never advances
to deassertion. Unknown completion does not publish availability or silently
reenter reset. The private hard fallback requires the idle handshake and
explicitly refuses the unqualified `skip_idle` case. This is not initial
powered reset activation, reset-state readback, quarantine recovery or proof
that a successful provider return physically stopped DMA.

Firmware without OPP or supply metadata keeps system-assigned encoder rates:
no default300/600MHz or debug rate is applied by `rkvenc_set_freq`. Configured
clock helpers propagate returned failures, reject zero rate readback and
publish metadata only after success. Multi-clock rollback, exclusive rate/
rail ownership and configured-policy cleanup remain required before loading;
successful host setters do not qualify those policies on hardware.

### Fatal PMU Provider Boundary

The supplied `drivers/soc/rockchip/pm_domains.c` calls `panic()` on idle timeout.
The retained Y02 Image plus its previously anchored symbols independently show
a direct BL to `panic` at byte236 of the384-byte `rockchip_pmu_set_idle_request`
routine and the matching diagnostic string. Private evidence
`stock-mpp-backend-pmu-image-20261029-a.json` SHA256 is
`b9bb8026561d6c6e4eff9f9044ef1801208a07f8071e8b85b2c37301166870a9`.
This is static Image evidence, not live RAM, a provider invocation, or a new
device crash. It does not prove the existing normal GPU cohort uses this path.

Returned-error spies cannot catch a kernel panic. Before admitting encoder
fault recovery, implement/qualify a bounded owned idle path without replacing
the stock kernel; do not knowingly use the fatal vendor path as a recovery
test or count a reboot as successful retirement. No new encoder KO is loaded.

## Independent Bounded Idle Component

`idle-helper/pen_mpp_idle.c` is the sole editable implementation of a separate
GPLv2 helper module. Patches0001-0006 do not call it;0007 wires the private
encoder to it as described below. No packaged browser selects this candidate.
Do not add the helper object to the encoder's flat
link: its self module reference must pin the independent helper, not prevent
the client from reaching normal remove/put.

The constructor validates the private encoder binding, root-bus resource,
PD10 under PD12, PMU format/address and syscon; it performs no register access.
One registry slot prevents competing physical owners. The object owns its
device/node/helper-module refs and stores no dereferenced client/task callback.
The caller must preserve binding, clock ownership, factory/release-code
lifetime and system-PM exclusion, and join every caller before final put.
This component does not establish those external lifetimes itself.

`begin(owner)` conditionally borrows an already-active, in-use PM reference;
it never resumes a sleeping device. Stable powered VI/VEPU and unclaimed
request/ack/idle are required before posting. Only VEPU's bit7 is written using
the bit23 hiword mask; parent/GPU/decoder/power/clock registers are not written.
Two matching samples of request **and** ack **and** idle are required. Polling
has one10ms elapsed budget plus a512-iteration cap. This bounds polling, not a
blocking regmap operation or scheduler delay; even late matching data cannot
be accepted after expiry.

From the first write attempt, errors retain the token, conditional PM use and
independent object. Other tokens/duplicate requests cannot overwrite its error
or return refs. `end(owner)` permits same-owner retry, checks the returned bit
and drops its reference with `put_noidle`, never a PM suspend callback. End
requires **caller-proven DMA/reset quiescence**; the tests prove idle-lease
retry only, not whole-encoder recovery. Active/unknown objects cannot be put.
The owner/factory, initial activation, normal domain PM, client task pins,
IRQ/DMA drain and module-close recovery still need integration before loading.

## Bounded Idle Client Integration

Patch0007 acquires the independent helper after mandatory clocks/resets and
before policy registration, returns it on policy failure, and releases it
before common teardown. Busy/unknown leases refuse put and keep the helper,
policy, IOMMU, queue and PM teardown path from advancing in the tested common
caller. The helper is separately compiled: five imported GPL APIs must remain
undefined in the client, never resolved through a flat link or private address.

The read-only `owned(token)` query distinguishes an unowned preflight rejection
from a posted write with unknown completion and from a foreign token. It does
not touch registers or clear the saved error. Existing leases reject reset
before even soft-reset MMIO. Hard fallback calls bounded begin/end, not the
vendor idle API; an unsuccessful begin/end retains attempted ownership. Normal
runtime-PM callbacks can still enter the stock domain provider, so this removes
only the explicit reset fallback's fatal call, not every PMU panic boundary.

The file-operations table now pins the client with `THIS_MODULE`. That covers
an open file, not asynchronous work after release. Returning a common remove
error does not make Linux cancel unbind or devres release. Factory/binding
lifetime, task/module/timer/IRQ references, RCB ordering, DMA quiescence and
configured-policy unwind are still unqualified. Do not load either aggregate
or present these source tests as browser hardware encoding.

## Reproduce Without Modifying The Reference

Pinned non-Android source revision:
`acdf68dc443a7c9a68be769abc6cf4d85617f283`.
The controller verifies the clean checkout, preparation config and GCC10.3
archive/tree, stages only the MPP directory, patches that copy and generates
headers in a new private output. It does not build a kernel or invoke target
modpost/modules. The default is six compiler jobs with20GiB disk reserve.

```sh
python3 chromium/scripts/compile_mpp_encoder_candidate.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --config /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-dictpen-5.10.160/.config \
  --gcc-root /srv/wpe-build/research/mali-g17/gcc103/gcc-arm-10.3-2021.07-x86_64-aarch64-none-linux-gnu \
  --gcc-archive /srv/wpe-build/downloads/gcc-arm-10.3-2021.07-x86_64-aarch64-none-linux-gnu.tar.xz \
  --jobs 6
```

`--unpatched` is a negative control subject to the same inspector, not a bypass.
To compile only the independent idle component, add `--idle-helper-only` to
the command above. This selects exactly its three regular source files and
Kbuild, applies no vendor/encoder patch and builds `pen_mpp_idle.o`, never a KO.
The two target modes remain separate; `--unpatched --idle-helper-only` is
rejected. The helper inspector rejects vendor idle and other runtime-PM imports
except `pm_runtime_get_if_active`. The default encoder now applies0007, copies
only the exact helper header and requires all five separate helper imports,
no vendor idle import and no helper implementation definitions. Both receipts
bind that interface hash; neither generates a loadable module.
The receipt records source/toolchain/config/patch/Kbuild hashes and commands,
all strong imports and required owned definitions. It asserts no KO is created
and rechecks the original inputs even after failure. Preparation config is not
claimed to be either device's complete stock configuration.

Run `python3 chromium/tests/test_mpp_encoder_candidate.py` for inspector gates.
These Python checks do not simulate hardware. The actual ARM64 compile controls
are recorded below; browser evidence stays in the
[stock media status](../../tools/CHROMIUM_STOCK_GPU_MEDIA_STATUS.md).

The acquisition test requires the pinned external source rather than a second
copy of its implementation:

```sh
python3 chromium/tests/test_mpp_encoder_acquire.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0

python3 chromium/tests/test_mpp_encoder_probe.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0

python3 chromium/tests/test_mpp_encoder_power.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0

python3 chromium/tests/test_mpp_encoder_backend.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0

python3 chromium/tests/test_mpp_idle.py --receipt

python3 chromium/tests/test_mpp_idle_client.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0

PEN_MPP_SOURCE=/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 npm test
```

Without `PEN_MPP_SOURCE`, the portable suite explicitly reports this external
source test skipped. It does not manufacture kernel/hardware acceptance.

## Required Before Any Load

- Audit exact stock struct layouts and export license classes, not only names.
- Replace or correctly balance configured OPP/regulator/monitor acquisition;
  the vendor backend does not return all registration refs.0003 avoids those
  registrations only when no policy/supplies are declared. Implement fixed-
  supply ownership separately; do not treat its explicit refusal as support.
- Complete powered reset activation, actual rate/voltage ownership and provider
  PM semantics.0002 checks acquisition and0005 checks task-owned activation/
  retirement accounting, not physical quiescence or a hardware-safe profile.
- Qualify a bounded owned PMU idle implementation instead of assuming the
  fatal vendor provider returns errors.0006 checks returned errors only; its
  host provider spies and retained Image inspection are not panic recovery.
  The independent idle component is now wired by0007 at source level;
  independently qualify caller/factory/PM/clock lifetimes and normal domain PM.
- Validate the exclusive encoder MMIO, required IOMMU and checked initial
  probe from0004 against actual stock structures/providers and powered reset
  ownership. Host spies and an aggregate compile do not admit those resources
  on hardware or replace the remaining active-job lifetime work.
- Own temporary service/encoder/IOMMU nodes and their complete failure unwind;
  refuse existing owners and preserve stock decoder queues/reset groups.
- Drain file sessions, tasks, IRQ/work and DMA before removing resources. Fix
  RCB ordering: upstream frees backing pages before removing their IOMMU map.
- Audit ioctl/request arithmetic and register/class bounds before exposing the
  service. The legacy `mpp_check_req` overflow clamp is not a validated input
  contract; no current aggregate is admitted to handle untrusted requests.
- Route only encoder contexts to the new service without changing decoder
  routing, and verify official MPP/prod C API/browser encoding separately.
- Provide fault, unload, PM and independent source-rebuild evidence before
  proposing a source-bound device owner policy or corresponding-source kit.

All `stock_abi_accepted`, `module_load_accepted` and `hardware_accepted` fields
remain false. Export-name availability is not admission. RK3562's pinned
userspace capability remains `vepu540c_no_hevc`; do not advertise H265 encoding.

## Namespace-Only Controls, Before0002

Private outputs are under `/srv/wpe-build/research/mpp-stock-encoder/`:

| Output | Result / receipt SHA256 |
| --- | --- |
| `compile-only-5wcvvjdx` | Unpatched aggregate is rejected for importing the three stock decoder objects. Receipt `7ce9917a3133f7472f9600f0e11d5c80d5d31ec2226d51062de9283f80966a23`. |
| `compile-only-rujmxepg` | Patched AArch64 aggregate passes internal-symbol and isolated-ID checks; no KO. Receipt `b9c7725b48240cf7d10cf6e048355a5aaab6e7525f4b52f229549a468d2f86e4`. |

The patched object SHA256 is
`5c658b87ca6f883a3620264f294b90eeccf32c93085b4c850d1b14de72e099c9`.
Both controls preserve the source/config. Direct inspection of both actual
objects also rejects the old OF matches and accepts the new private matches;
`namespace-controls-20261029-a.json` SHA256 is
`f2e698071216b56314f541d99c08b0b79f019ea6fb85704792f1e518dc290670`.

Current Orange/Y02 kallsyms are reacquired read-only with boot IDs checked on
both sides. The previously extracted, pinned stock Images match7699/7741 live
export anchors. `inspect_stock_kernel_exports.py` checks the new aggregate:

- Orange `orange-exports.json` SHA256
  `a469d2f90e7def683e82bc364e54029f774a6d76f4ca55a2a777073d8ebe49d3`.
- Y02 `y02-exports.json` SHA256
  `e8fca8bf59b8c9817ae7ce505c01f9e2e884fcb8fd429c57fcd03301abc6861e`.

Of162 strong undefined names,161 match kernel exports. `__this_module` is
deliberately unresolved because there is no generated `.mod.o`/target modpost.
This is not an ignored missing export or completed module link. License export
classes, complete kernel structure ABI and all required lifetime work above
remain unaccepted. No helper, DT change, module or new userspace routing is
built/deployed by these controls; GPU/decoder runtime bytes remain unchanged.

The final code also passes full `npm test` (including the applicable actual-
source sanitizer suite), log `stock-mpp-rtc-npm-20261029-a.log` SHA256
`58974d6f0e93e0beea1e08a4f9f518f9d4af4a7e189d1a573c991c1ee1c03c34`.
There is no claim that this unexecuted kernel aggregate itself ran under a
sanitizer. `npm run check` exits0 with the existing optional cnpm advisory.

## Acquisition Controls, 2026-10-29

`test_mpp_encoder_acquire.py` compiles the actual getter, metadata setter and
initializer, preserving upstream notices. Clock structures and enums are
extracted from the real header. Kernel providers, other device/service fields,
devres release and the policy backend are explicit boundaries, not full kernel
struct ABI or whole-probe tests. ASan/UBSan cover45 policy-enabled and42
policy-disabled scenarios. Six old-code contract violations are reproduced;
six targeted removals of new guards are also rejected. A preliminary harness
type error is not counted as a regression control; the accepted control uses
the real header declarations.

Private `stock-mpp-acquire-final-20261029-a.json` SHA256:
`4559087616e215a28ac5573bb81e35646d0339f1f0c3a4cc6ee6390534fb4501`.
The final record explicitly leaves backend ownership, whole-probe unwind,
module loading and hardware acceptance false.

Fresh six-job ARM64 build: `/srv/wpe-build/research/mpp-stock-encoder/compile-only-6edrv3yj`.
Receipt SHA256 `a417df5851fd327c8569212c20aa336a137f8eee0586f7f67bc374bdab6fea0b`;
aggregate SHA256 `cdb22b768da9d6dcb8ed322babca20181c101e94db01a3a6d5a517962caa6c0f`.
The builder snapshots staged sources before make and rejects changes during
compilation. `source-binding.json` SHA256
`a8804dc9e770f84afec9f5ac2e7611703caa81d811444048c9e163dc2983a42d`
confirms that both complete C files in the host test equal the actual ARM64
compilation inputs. Original source/config remain unchanged; no KO is created.

Current-image export comparison again finds161 actual kernel dependencies and
only the ungenerated `__this_module` missing, with7699/7741 Orange/Y02 anchors.
As above, this is not module linking, complete ABI/license-class approval or
device execution. No runtime, GPU module, decoder, MiniApp or user data changes.
New export receipts in that build directory have SHA256
`e5e070bf7d6012c978d211ddf31028db37362c53555aba16a0a45bb96ee94640`
(Orange) and `26152178fcf2b0b9c139e686957af196f2699c0e64ec49f54e9745b9a7e39c53`
(Y02).

Full `PEN_MPP_SOURCE=... npm test` passes with the final code, not the portable
skip path. Log `stock-mpp-acquire-npm-20261029-a.log` SHA256 is
`a82a92df0f7b5c0dfad67ade9b63c742fafddb695b6770b345690b069994e513`;
it contains all45/42 actual-source scenarios and the controls/mutations.
`npm run check` exits0 with the existing optional cnpm recommendation.

The current three-device **read-only** receipt is
`stock-mpp-acquire-three-device-readonly-20261029-a.json`, SHA256
`e8bdf528f634e0ddd912366c9cad438a3ed833422af36036aabdc2e0f595bbc3`.
Original boot/MiniApp identities and measured display configurations remain;
no named browser processes/candidate modules are seen. Y07's stock GPU is
suspended and Y02 still has only `lo`. No module, browser, capture or encoder
workload is started on any device by this source-only batch. Do not transfer
previous GPU/browser hardware results to this uninstalled encoder object.

Live Y07 metadata receipt `stock-mpp-y07-live-policy-20261029-a.json` SHA256
`fbe2ec736e61ad3d0664c8d3cf116d98cc157ff8bbe0bcd27c40393a4598ff50`
records its stock-bound `mpp_rkvenc2`: assigned rates297/297MHz, normal
rates297/0/297MHz, no `operating-points-v2`, `venc-supply` or `mem-supply`.
Idle aclk/core readings are297MHz; encoding-load clock measurements are not
claimed. The supplied `rockchip_init_opp_table()` returns `-ENOENT` without an
OPP descriptor. These facts require an explicit no-DVFS policy path, not a
blanket exception for failed policy initialization.0002 alone did not implement
that distinction;0003 adds it without transferring old hardware acceptance.

## Policy Controls, 2026-10-29

The actual-source runner now also executes the vendor policy initializer,
policy remover and real acquisition-to-policy call chain. OF, mandatory
resource providers and OPP/monitor services are explicit spies. The original
four metadata failures reproduce before0003; the new code passes40 policy
and40 real-init-chain cases, including all eight property topologies,
invalid/disabled descriptors, one/two supplies, backend failures and optional
monitor behavior. The empty-policy path repeats init/remove five times without
acquiring policy resources. Descriptor lookup refs are balanced on every new
preflight path. Nine targeted policy-guard removals fail. Original45/42
acquisition cases, six original controls and six acquisition mutations remain.

Private `stock-mpp-policy-final-20261029-a.json` SHA256:
`e5479e1043946acb08409095b9655c74a4e60cf7a78b0e66e823bd2cd4d9c979`.
These tests do not certify actual regulators, backend registration cleanup,
whole-probe unwind, module ABI, powered hardware or encoding.

Fresh six-job build:
`/srv/wpe-build/research/mpp-stock-encoder/compile-only-a5qafr_g`.
Receipt SHA256 `9e6a84695683a9c7b409636f5b8c20add267251f4413667edefa51bc3a264651`;
aggregate SHA256 `69e01fd28a6e2d0a452c12e29612dfa131f68030e21e4ba536736028fd2f0438`.
`source-binding.json` SHA256
`4c99d1190a133eeb2dc43941869e553b30d42e6800aa521b5f24360987ecc17c`
binds both tested full C files to the unchanged ARM64 compilation inputs.
The original source/config remains pristine; no KO is generated. Fresh
Orange/Y02 Image/current-kallsyms checks again find161 real kernel dependencies
and only the ungenerated `__this_module` missing. This adds no new built-in API
requirement, but is not complete ABI/export-license-class or load admission.
Current export receipts in that output directory have SHA256
`37f57460ce7b3ff94e26dbc6c6f3dd3fe773e9053c4b776f56bcebe21d40b29c`
(Orange) and `1ecf84e6fc18744a9697b079bdaa1a0e5769f271449e3ccdd2aca7cc0f546839`
(Y02).

Full source-enabled `npm test` passes, including40/40 policy/direct-init-chain
cases rather than the portable source-test skip. Log
`stock-mpp-policy-npm-20261029-a.log` SHA256:
`1c9b4625bef13436ba2a0699e08c41d3ca25a0dce801643bf5228d79ccd68387`.
`npm run check` exits0 with the existing optional cnpm advisory. No production
engine, runtime or AMR is rebuilt or replaced in this source-only batch.

All three pens are online in
`stock-mpp-policy-three-device-readonly-20261029-a.json`, SHA256
`4442ba36683b9184cb9bcd33f23c8d19b21a3baec104d2a573655f21e6c53d9a`.
Original boots/MiniApp PIDs persist; no named browser/candidate-module activity
is observed. Y07 still lacks all three encoder policy properties, its stock
GPU is suspended and encoder sessions empty. Y02 still has only `lo`.
These are read-only observations, not new driver/device acceptance. No
module, process, plane or forwarding is created by this batch, and WPE/user
data remain unchanged. The next implementation must address checked powered
activation, task completion/failure and DMA/probe unwind before any real load.

## Initial-Probe Controls, 2026-10-29

`test_mpp_encoder_probe.py` executes the actual service attachment, IOMMU
probe/remove, encoder clock on/off, generic HW-ID probe and device probe/remove
bodies, including the real RK3562 metadata initializer. Kernel structures,
providers, devres, PM, clocks and MMIO are explicit test boundaries. It passes56
candidate scenarios, ten old-code contract violations and nine targeted guard
removals under ASan/UBSan. Every negative control must compile, then exit on a
contract assertion, not a sanitizer crash. The earlier missing host errno
definition and an unused-label mutation failure remain failed test attempts,
not accepted regression evidence.

Private `stock-mpp-probe-final-20261029-a.json` SHA256:
`526f75eef526c67e2dbaee926149f31c7fef7b465d02d024fc11f31da79ce734`.
The host fixture does not execute full active-task, IRQ or reset transactions;
provider cleanup errors test software accounting, not physical idle hardware.

Fresh six-job ARM64 aggregate:
`/srv/wpe-build/research/mpp-stock-encoder/compile-only-n4ghy5tq`.
Receipt SHA256 `3f297b418cedf832de3a3bc9e40bbf7aa40e24a7a5cd0aee25224f0ee91f72de`;
object SHA256 `f3b972084f511e2656927f7c8ccecca527c2bdecb7eb93f743bc70fa555057e8`.
`source-binding.json` SHA256
`6bf9517352ec96bf7a461ce3e0853e05edfa499161c7b099737caf208c9e1d02`
binds the host-tested full `mpp_common.c`, `mpp_common.h`, `mpp_iommu.c` and
`mpp_rkvenc2.c` to actual ARM64 compilation inputs. Reference source/config
remain unchanged and no KO is generated.

Fresh live/Image checks retain7699/7741 Orange/Y02 anchors. Of161 strong
undefined names,160 are actual stock exports; the only unresolved name is
the deliberately ungenerated `__this_module`. New exclusive mapping adds
`devm_ioremap_resource`, replacing `devm_ioremap`; the old runtime-idle import
also disappears. This is still not module linking, full struct ABI or export-
license-class approval. Current export receipt SHA256 values are
`9db443fc5698a099f5a5b13697c174ef4bed7426b8d579ed6c7fbd11553f11cd`
(Orange) and `874fd4dce09fef7e0635bfb456c7137f45b8bdc74991c8e69ed369b47b037a53`
(Y02).

The read-only census `stock-mpp-probe-three-device-readonly-20261029-b.json`
has SHA256 `be449e3c879bf8084096d08aa520c9e4b877f85d5c5a1845c8c7da270308683e`.
All three keep their original boots/MiniApp identities, with no named browser
or candidate module observed. Y07 retains its stock encoder, empty encoder
sessions and suspended stock GPU; Y02 still has only `lo`. The earlier `a`
census used a nonexistent `supports` proc entry and is retained as an error;
`b` reads the actual `supports-device`, not an inferred missing service. No
device module, process, forwarding, capture or plane is created by this
source-only batch. WPE, occupied8450 data, runtime, engine and AMR remain unchanged.

The next source work must handle powered reset ownership and actual task PM,
run failures, IRQ/timeouts and DMA drain before driver load/routing. The current
common task path still ignores activation/run errors; do not extrapolate this
initial-probe fix to active jobs or hardware encoding support.

Full `PEN_MPP_SOURCE=... npm test` exits0 with the final code, including both
actual-source MPP runners, applicable sanitizers, runtime and patch checks.
Other optional external suites keep their explicitly reported skips; this is
not full kernel/hardware coverage. Log `stock-mpp-probe-npm-20261029-a.log`
SHA256 is `101148fd6b7e4837910986ada32038b210d7b3339522a135ddb06af8c2ea70b2`.
`npm run check` also exits0, retaining the existing cnpm recommendation and
Node deprecation warnings, not a warning-free environment. Its log SHA256 is
`946f5047cfed8c53ad7cee3226b99b2bee88811e8e82f2f9513f58622b733fe7`.
All host build/test sessions have exited; no new engine/runtime/AMR build or
device driver test is claimed.

## Task-Power Controls, 2026-10-29

The actual-source task runner executes clock on/off, task-owned power helpers,
common run/worker, init/finish/timeout and both default and encoder slice/poll
GET bodies. Task-state enums, power-state enums and slice request declarations
come from the real headers/source. Providers, atomic/queue/refcount primitives,
reset, MMIO/run callback, IRQs and waits are explicit boundaries, not complete
kernel struct ABI or actual DMA execution. It passes64 candidate scenarios,
11 old-code contract failures and nine guard-removal controls under ASan/UBSan.
Preliminary host declaration errors and a non-unique mutation selector remain
failed harness attempts, not passing controls. Quarantine scenarios deliberately
retain modeled ownership; no physical recovery/unload acceptance follows.

Private `stock-mpp-power-final-20261029-a.json` SHA256:
`47b3eb1c949e655c0a3b71b4d1fe5315ff6e0577db60cbcdd4071d42f82c3e4d`.
The existing56-case probe suite also passes against all five patches; its
receipt `stock-mpp-power-probe-final-20261029-a.json` SHA256 is
`bdbed89a01eb5273f47e5ac4b2e51b3d51c2e0879a37abf4da1dfb199622c938`.

New six-job aggregate:
`/srv/wpe-build/research/mpp-stock-encoder/compile-only-gpgtey2q`.
Receipt SHA256 `f5948dc69ef1053057d766813e9bc3135688b9812e94305c2bbdb2aa5e365333`;
object SHA256 `3f5c4e84b284369583eac4754776962e7461c9553a6ea19d52105378a4822bde`.
`source-binding.json` SHA256
`4421be2f46d279f740b40d236003ac63e1a2426372680f06e18d53c3785682ad`
binds both host suites' complete source files to ARM64 inputs. No import names
are added/removed relative to0004. Original source/config remain pristine and
no KO is created.

Y02's fresh Image/live-symbol comparison again has7741 anchors,160 actual
kernel dependencies and only the ungenerated `__this_module` unresolved.
Its `y02-exports.json` SHA256 is
`d5d7ad268fb10df83a2cd42a4242b75d45a699670aa413e7cc3e34ca9bf0404c`.
Orange disconnects before a fresh acquisition. Its independently pinned Image
and **retained previous** kallsyms still match7699 anchors and the same imports,
but are not a current device check. `orange-retained-exports.json` SHA256 is
`1a65066b43017dfefbdb291a9ecff0e43c6dfccba654cd92544a4e077f8d9630`.
Do not relabel that result as fresh Orange/ABI/hardware acceptance.

The read-only inventory `stock-mpp-power-device-readonly-20261029-a.json`
SHA256 is `d98fb993838a5671574cf9806f16d59579e4ba20695244f7d010690aaee70dfe`.
Orange is offline/pending; Y02/Y07 retain original boots, MiniApp PID/birth
identities, no named browser or GPU/encoder candidate modules. Y07's stock
GPU is suspended and encoder sessions empty; Y02 still has only loopback.
No test process/module/forward/plane is created on either online pen. No
runtime, AMR, WPE, occupied8450 data or stock driver is replaced.

The next implementation must fix actual reset/rate backends, exclusive reset
activation, IRQ/fault callback drain, DMA/RCB teardown and quarantine recovery;
then prove ABI, module link, device/helper ownership and userspace routing.
Current kernel/backend/provider boundaries remain unaccepted. This batch does
not turn a component test or object into a loadable encoder or browser media
approval.

Full `PEN_MPP_SOURCE=... npm test` exits0 with all three actual-source MPP
runners, applicable ASan/UBSan, patch and runtime checks. Optional external
suites retain their reported skips, not fabricated hardware coverage. Log
`stock-mpp-power-npm-20261029-a.log` SHA256:
`8aac3d7fa41e05ee4d87ed254d80aa68dcc4ea0740de1b33b6d94b8587a367c3`.
`npm run check` exits0 with existing Node deprecations/cnpm advisory; log
SHA256 `8f1bfa759be0d718420b3a5c15c6f73adf7f8b977c7a0c9b9a6e087e9e3a81e6`.
All host sessions have exited. There is no new production engine/runtime/AMR
build, codec job or driver load on a device in this batch.

## Reset/Rate Backend Controls, 2026-10-29

The actual-source runner executes soft/hard reset, common reset, GRF writes,
clock-rate resolution/setter, encoder rate callback, IOMMU refresh and threaded
ISR. It also compiles the actual RK3562 ops initializer, not a manually wired
substitute. Enums/clock metadata and reset constants come from the real source.
MMIO/polling, reset/clock/PMU providers, locks/atomics and ISR completion are
explicit boundaries.52 candidate scenarios,11 old-code contract failures and
13 guard-removal controls pass ASan/UBSan. Initial declaration/formatting errors
remain failed harness attempts, not passing controls. This does not exercise a
real PMU provider, concurrency, physical DMA stop or quarantine recovery.

Private `stock-mpp-backend-final-20261029-b.json` SHA256:
`6b941b179f8d7b8b7324671afc818b90227b2f0ffb1490ff9c487c41b08ba059`.
The power suite now adds real fallback-GRF error cases:66 candidate scenarios,
12 old-code controls and its nine guard-removal checks pass. Its final receipt
SHA256 is `ce1663271e9cb9ce099e1ebe517fcd464ce467f68604cbbbf40da2a0e68f4dbe`.
The56-case probe suite also passes against all six patches; its receipt SHA256
is `ee5d17594663349df60e610c078cc8e379f11ff3bab646d5be8962a8e9098118`.

Fresh six-job aggregate:
`/srv/wpe-build/research/mpp-stock-encoder/compile-only-9jrgd42m`.
Receipt SHA256 `cf715111d3c31530e76bfbdcb991acbd3952c70c952a49717c756aba6cd23800`;
object SHA256 `5c376c2acfe6f80231a956912247f45dc0bdbcfa849d91465a4daac4936d2957`.
`source-binding.json` SHA256
`7375ac4f722cd137043a3f9e96f21e4ca9824fd054c073279ffa8fd8548bfa28`
matches all three host suites' full source files to actual ARM64 inputs. The
original source/config remains pristine; no KO is generated or import added.

Y02 fresh symbols match7741 Image anchors and160 real imports; the deliberately
ungenerated `__this_module` remains unresolved. `y02-exports.json` SHA256 is
`35fd7957aa69f1e462b541cb54d398dbdfcfb3d989ed56e33eeb9272df22543e`.
Orange is still offline. Its **retained**7699-anchor comparison has SHA256
`ba26c3e31ad77730389c5e526da20a819c0aaa646780cbdd02a0147a77b59ec6`,
not fresh device acceptance. Export license classes and full ABI remain open.

The read-only `stock-mpp-backend-device-readonly-20261029-a.json` SHA256 is
`55e5b62082b9ddac87d9d562f2b3e64454e7a062f1f5a67c1fa31ba0d1fd642c`.
Orange stays offline/pending. Y02/Y07 retain original boots and MiniApp PID/
birth identities, with no named browser/candidate modules; Y07 stock GPU is
suspended and encoder sessions empty. Y02 still has only loopback. No new
device workload/module/forward/plane, production runtime, engine or AMR is
created or installed. WPE, stock drivers and occupied8450 data remain intact.

Full source-enabled `npm test` exits0 with all four MPP runners, applicable
ASan/UBSan, runtime and patch checks; optional external suites retain their
reported skips. Log `stock-mpp-backend-npm-20261029-a.log` SHA256 is
`6332d29900d8bbd54b56ffc8e9847c59843df56aa6f86b470b3d7c757ccf271a`.
`npm run check` exits0 with existing Node/cnpm advisories; its log SHA256 is
`7800ce197df3e548f11f1a230bdc6cd0b4b3e79179916e51105a8aa09dc7b274`.
All host sessions finish before committing. These are source/build results,
not active-driver, whole-engine or physical-fault acceptance.

## Independent Idle Controls, 2026-10-29

The portable test includes the entire helper source, not a parallel state
model. DT/regmap/PM/ref/mutex/time services are explicit spies.63 cases and13
guard-removal controls pass ASan/UBSan, including constructor faults, foreign
requests/tokens, conditional-PM failure, request-only/ack-only/idle-only states,
write errors before/after effect, timeout, late confirmation, retained refs,
same-owner lease retry and five repeated cycles. Every mutation must compile
and fail a contract assertion, not crash in a sanitizer. The initial missing-
implementation/declaration attempts are failed test setup, not old runtime
failures or hardware evidence.

Private `stock-mpp-idle-final-20261029-a.json` SHA256 is
`63912e7ddcf294d62486683e4d8beba03ace5a9c861dff5925cbbf1e9d98f30e`.
Caller binding/clock/release-code lifetimes, real kernel concurrency, physical
DMA quiescence and client integration are not tested by those provider spies.

Six-job independent object:
`/srv/wpe-build/research/mpp-stock-encoder/compile-only-y_lye2rw`.
Receipt SHA256 `a1cc81c15c1202af11f0319761fc17d80c75223534896924e42345bcc44a66a1`;
object SHA256 `a6e0ddff41a93cec998e6075ecadbedd2e39f2f4df1911c75a6dc0ad0d86626d`.
`source-binding.json` SHA256
`467c7c6e779172f048e117f718cc266623fe7d20602a416d380acb67d7ba4a6b`
matches both complete host-tested helper files to ARM64 inputs. The reference
kernel/config and helper inputs remain unchanged; no KO is created or linked
into the encoder. The ELF has no vendor-idle/resume/suspend import.

Y02's fresh Image/live check matches7741 anchors and26 real imports; only the
ungenerated `__this_module` remains unresolved. Receipt SHA256 is
`f03435cc84199dcd06e35ccc3d2d84a6cad9c3d0b256f5588d0484697fba0e34`.
Orange is offline; its **retained**7699-anchor comparison has SHA256
`45f35bf2e958bba47fe327888ff0ac3af80b04a341cefd29de051acdf394d2ce`,
not current-device acceptance. Export license classes, full ABI and load
admission remain false; no generated `.mod.o` or final module is claimed.

Read-only `stock-mpp-idle-device-readonly-20261029-a.json` SHA256 is
`5fbda9ad67e4828b8751f73020059cdb27b9ff228daf12abf24c41a3bdeac8bb`.
Y02/Y07 retain their original boots and MiniApp PID/birth. Actual BE32 `reg`
values confirm VI12/VEPU10, not an inference from node names. No named browser
or candidate module is observed; Y07 stock GPU is suspended and encoder
sessions empty. Orange remains offline. No module/plane/process/forward or
new browser/runtime/AMR is created on a device; WPE and occupied8450 data stay.

Full `PEN_MPP_SOURCE=... npm test` exits0 with the new portable helper test,
all four external-source MPP runners and applicable sanitizer/runtime/patch
checks. Other optional external suites retain their explicitly reported skips.
Log `stock-mpp-idle-npm-20261029-a.log` SHA256:
`23f110bb57e47e2f63d142c39402247f7b8fc22dbf066f26f108c775abb041fd`.
`npm run check` exits0 with existing Node/cnpm advisories; log SHA256 is
`9b7008c1e089c78a4acb907ad22d53c28455e6743e1f9185fb979cda7f041459`.
All host sessions are finished; no client-cohort link, final KO, active-provider
or browser verification follows from these results.

## Idle Client Controls, 2026-10-29

The new client fixture extracts actual patched init/reset/exit/common-remove
and file-operations definitions and includes the complete preferred helper C
implementation.12 positive cases, three pre0007 contract failures and nine
guard-removal mutations pass under ASan/UBSan. Clock/policy/reset-provider,
regmap/DT/PM/reference/locking/time and caller-established quiescence remain
explicit host boundaries. It is not a kernel concurrency or DMA retirement
test. A diagnostic post-failure helper retry assumes independently established
physical quiescence; it is not an implemented client recovery path.

Private receipt `stock-mpp-idle-client-final-20261029-b.json` SHA256:
`c7cdcc6e7a9d516af3283a83e5806d614a13cbba9e01715a6e480820504fc28d`.
The standalone63-case/13-mutation helper suite also passes with the read-only
ownership query; `stock-mpp-idle-query-final-20261029-a.json` SHA256:
`f49f5da32d02ec9e1cb9c46c77f7b643e897a9997cb310de7f783dd805a3d560`.
Existing acquisition/policy/probe/power tests remain enabled. Backend controls
now include53 positive cases,11 old-code failures and13 mutations. A separate
latched-client-error case tests the boolean guard independently of the helper's
second ownership check; deleting either required guard must have observable
consequences rather than counting a safely rejected mutant as a regression.

Separate pinned ARM64 outputs:

| Object | Private output | Object SHA256 / receipt SHA256 |
| --- | --- | --- |
| Encoder | `compile-only-hpis1fll` | `94bf29b2472da8ef6974535c5d28ef0eaf0da29b9d1571f49c72e8b45e81f030` / `33b8b5f20cb6ec8e860af25a971d427e68e672ceb9b9b3d45779935f43bdb204` |
| Idle helper | `compile-only-c_xfiu1r` | `20b0f30e24e52b7e31a4b2656481df3473ecacb144959b83dde6fb5fdac700b7` / `b33a84691e6d4f1aeaab8dea48c7eaaf8b2133ee6e02c3ad6f084504dc7390c8` |

Both outputs are under `/srv/wpe-build/research/mpp-stock-encoder`. The client
has165 strong undefined imports, including the five separately owned helper
APIs and ungenerated `__this_module`; the helper has27. No vendor idle import
exists in either. This does not resolve client imports from the stock kernel
or admit a loadable cohort. Both receipts bind header SHA256
`8088ddfc163fd1d621fd990eb65226747bc7660d03a37eb5b893c26677fb5472`;
host-tested full client sources match the compiled sources. Neither output
contains a generated KO and all stock-ABI/load/hardware acceptance stays false.
Earlier `compile-only-6z9kaon7` predates the pre-MMIO ownership guard and is
superseded, not the final candidate.

Independent review found a copy-before-hash receipt race. The final controller
snapshots the interface (or all helper-only files) before copying, validates
staged bytes before make and after compile, and checks late source changes
against that same snapshot.11 focused inspector/snapshot tests pass, including
pre-copy mutations, staged mismatch and late-source changes. This is not a
filesystem lock or detection of malicious change-and-restore between checks.
The final two ARM64 recompiles preserve the earlier actual object hashes while
binding the corrected controller. Old matching receipts are retained, not
rewritten to claim the new check ran earlier.

Full `PEN_MPP_SOURCE=... npm test` exits0, including all five actual-source MPP
runners, applicable sanitizers, runtime integrity and patch/overlay checks.
Log `stock-mpp-idle-client-npm-20261029-a.log` SHA256:
`ff3d59ba30a96d2681072745e618295f5a5b3d88aacb0b023fe5e2a423a2db61`.
That run precedes the final snapshot-controller review fix; its11 focused tests,
real client-source fixture and both ARM64 compiles are rerun afterward. Other
optional external suites retain explicit skips. `npm run check` exits0 with
the existing deprecated Node HTTP parser/cnpm advisory; log SHA256:
`2458f36b73182bfd67405ff86d1097474384ab74c4d05677d767b7082a5c7732`.
No new browser runtime/AMR is built for this source-only batch. Concurrent GPU
process-loss harness work is separately qualified, not covered by these results.

Y02/Y07 receive only read-only architecture/boot/MiniApp/process/module checks:
both retain the recorded boot and framework PID, no named browser or candidate
module is running. Orange is offline. There is no new browser/runtime/AMR,
forward, plane or module load; stock drivers and occupied8450/WPE data remain
untouched. This batch does not replace existing normal GPU browser evidence.

## IRQ Metadata Publication, 2026-10-30

Patch0008 fixes a separate early-interrupt NULL dereference. Both
`rkvenc_probe_default()` and `rkvenc_core_probe()` previously registered their
shared IRQ before assigning `enc->hw_info`. The common top half calls
`rkvenc_irq()` even without a current task, and it immediately dereferences
that metadata. Registration may invoke the handler before returning.

Both paths now initialize the metadata before IRQ publication. No clock, PM,
reset, MMIO, DMA, userspace routing or failure-unwind policy is changed. Original
Rockchip notices are retained. This does not fix powered-off MMIO, shared-IRQ
ownership, callback/task/DMA drain, RCB lifetime or Linux unbind/devres teardown;
the candidate remains **not loadable/admitted**.

The actual-source test extracts both probes, `mpp_dev_irq()` and `rkvenc_irq()`.
The registration spy invokes the supplied real top half before returning,
with bounded fake MMIO and explicit provider boundaries.18 positive cases,
two old0007 contract failures and three guard-removal controls pass ASan/UBSan.
Old/mutated paths must return exact42 with the expected contract text before
unsafe UB; arbitrary crash/sanitizer termination is not accepted as a control.
Independent review finds no remaining issue within this narrow patch scope.

Durable private evidence is
`/srv/wpe-build/chromium-pen/logs/stock-mpp-irq-source-20261030-a/receipt.json`,
SHA256 `5ab55b476f29eb4733d2d0609aa939015fa8b629bbd5631a036b3fded4652faf`.
It is a byte-exact copy of the original tmpfs receipt/source/host binaries;
paths inside that original receipt are not rewritten.

The six-job aggregate at
`/srv/wpe-build/research/mpp-stock-encoder/compile-only-o3g5a4w9` uses the clean
supplied **non-Android** kernel
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`,
the pinned preparation config and GCC10.3, applying patches0001-0008 afresh.
Object SHA256:
`dee2b63166cd2c5d791bf0854b8076738e43d101fcf8a8d99dfd4f9bd975b5e2`;
compile receipt SHA256:
`3f097f4c3b2eea239a0201b387989ba12e2a5b80b2ccd2de0f5e6595782aca25`.
`irq-source-binding.json`, SHA256
`85c9cb560f8cc798fd96515bd373e576ab4f8eb591b7b814c9ae110e0827298a`,
compares the complete host-tested common/encoder sources with the ARM64 inputs.
There are still165 strong imports, including the independent helper and
ungenerated `__this_module`; no final KO is generated or loaded. Current
Orange/Y02 GPU qualifications and existing browser payloads remain unchanged.

The final combined source-enabled `npm test` exits0 with the new real-source
IRQ test and existing five MPP runners; controlled sources remain unchanged.
Log `stock-system-av-mpp-irq-npm-20261030-b.log` SHA256 is
`07c478e69109a15f48a82faacd686b6435961a7f9ef8c8e59cdbce0df2a89a38`.
`npm run check` exits0 with its existing cnpm/Node advisories. Separate
[GPU joint-AV trials](../../tools/CHROMIUM_STOCK_GPU_CAPTURE_STATUS.md) exercise
the existing normal GPU modules and stock capture sources, not this encoder
object. Their success does not supply this candidate's missing load/ABI/DMA
qualification.

## Notices And Delivery

Patched Rockchip files retain their original `(GPL-2.0+ OR MIT)` SPDX and
copyright notices. Both Kbuilds and the independent idle component are
GPL-2.0-only; the existing full
[GPLv2 text](../driver-patches/LICENSES/GPL-2.0) is preserved. Original project
tooling/tests retain their own SPDX terms where present, otherwise the root
project license. No stock module, firmware,
device-private symbol dump or compiled aggregate is committed here. A future
binary needs complete matching source, configuration, tools/build description,
original notices and dependency review; this patch is not public-release
clearance or a substitute for those materials.
