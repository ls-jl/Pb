# Mali Source-Only Rebuild Candidates

The dated results below keep their original paths. Chromium-owned host inputs
have moved to `/srv/chromium-build`; use the
[migration index](../../tools/CHROMIUM_DIRECTORY_SEPARATION_STATUS.md) for new
builds, not a compatibility link or an edited historical receipt.

## Diagnostic Cohort And Corresponding Sources, 2026-10-29

The one-shot profile now has explicit opt-in linking and a diagnostic-only v3
source kit. A separate archive-derived rebuild reproduces all three KOs exactly,
without replacing the production cohort or admitting hardware use. Native
return/mutex/module-argument checks and independent source verification remain
distinct from device acceptance. See [artifacts, sparse-rebuild controls and next owner gate](../../tools/CHROMIUM_GPU_FAULT_COHORT_STATUS.md).

## One-Shot Diagnostic Init Failure, 2026-10-29

`g17-reset-fault` adds0040 only under an explicit diagnostic flag. A privileged
debugfs request arms one synthetic `kbase_pm_init_hw()` error and uses the real
reset worker's failure/drain path. Early errors and suspended skips seal unused
arms before state publication, preventing a later unrelated fault. Source
sanitizer and ARM64 mutation tests pass; this is not an admitted/loadable cohort.
See [scope, negative controls and next hardware gates](../../tools/CHROMIUM_GPU_RESET_FAULT_STATUS.md).

## Read-Only Reset Retirement Status, 2026-10-29

`g17-reset-status` extends the unchanged `g17-reset-refs` target with0039 and an
explicit compile guard. Root-readable `reset_status` distinguishes idle,
pending, failed-retained and failed-retired without invoking MMIO, reset or PM.
It is a diagnostic snapshot, not an unload/release token or browser-ready flag.
The real worker/getter source tests and pinned ARM64 negative tests pass; no
new KO is linked or loaded. See [interface, evidence and remaining fault gate](../../tools/CHROMIUM_GPU_RESET_STATUS.md).

## Matched Reset Cohort And Source Delivery, 2026-10-28

The stock linker now has an explicit complete `g17-reset-refs` profile and
`helper-devfreq` inspection role, retaining the old ACK/return-zero checks.
Canonical native proof lives in `scripts/verify_g17_retirement.py`; negative
tests import that production implementation rather than owning a second copy.

The version2 matching source kit independently rebuilds all three exact KOs.
Its explicit `--unpackaged-modules` mode describes kernel-cohort source delivery,
not browser packaging or loading approval. See [artifacts, hashes and remaining
native-supervisor/hardware gates](../../tools/CHROMIUM_MALI_RESET_COHORT_STATUS.md).

## Failed Reset Reference Return, 2026-10-28

`g17-reset-refs` adds0038: return only the failed worker's own PM/module leases
after successful physical/context/PM/devfreq drain. Keep FAILED permanent and
publish separate safe retirement with release/acquire ordering. Failed proof,
invalid count or duplicate return cannot release the reset's owners again.

```sh
python3 chromium/tests/test_g17_reset_refs.py --source-root <pinned-tree>
python3 chromium/tests/test_g17_reset_refs_object.py \
  --candidate <g17-reset-refs>/receipt.json --helper <matching-helper>/receipt.json \
  --control <g17-devfreq-lifecycle>/receipt.json
```

See [actual source/native evidence and pending cohort admission](../../tools/CHROMIUM_MALI_RESET_REFS_STATUS.md).
This remains an aggregate-only candidate; no runtime or device approval follows
from a successful build or simulated fault test.

## Serialized Devfreq Lifecycle, 2026-10-28

`g17-devfreq-lifecycle` adds0037: serialize actual init/term/fatal drain, reject
pre-existing and late PM errors, and publish client retirement only after
successful detach and repeated PM proof. The actual reset coordinator invokes
it after context/PM drain. New state is appended without moving existing fields.

```sh
python3 chromium/tests/test_g17_devfreq_lifecycle.py --source-root <pinned-tree>
python3 chromium/tests/test_g17_devfreq_lifecycle_object.py \
  --candidate <g17-devfreq-lifecycle>/receipt.json \
  --helper <matching-helper>/receipt.json --control <g17-devfreq-refs>/receipt.json
```

See [source/native evidence and remaining reset ownership](../../tools/CHROMIUM_MALI_DEVFREQ_LIFECYCLE_STATUS.md).
Global reset PM/module return and the new matching cohort/source-kit/runtime
admission remain pending. This is not a driver-loading approval.

## Devfreq Reference Ledger, 2026-10-28

`g17-devfreq-refs` adds0036: own the real suspend count even on error, consume it
once on resume, reject repeated failed/closed requests, and return a remaining
owned count only through the helper's closed-callback API and ACK. The eight
new private bytes require its own pinned native templates and matching cohort.

```sh
python3 chromium/tests/test_g17_devfreq_queue.py --source-root <pinned-tree>
python3 chromium/tests/test_g17_devfreq_client.py --source-root <pinned-tree> --refs
python3 chromium/tests/test_g17_devfreq_refs_object.py \
  --candidate <g17-devfreq-refs>/receipt.json --helper <matching-helper>/receipt.json \
  --control <g17-devfreq-owner>/receipt.json
```

See [real core count semantics, source/native cases and remaining global drain](../../tools/CHROMIUM_MALI_DEVFREQ_REFS_STATUS.md).
Whole init/term/fatal serialization and reset PM/module return remain pending;
the target is still not a loadable or admitted browser driver.

## Independent Devfreq Client, 2026-10-28

`g17-devfreq-owner` extends publication with0035 and the copied helper API header.
Mali uses helper add/detach exclusively, returns its private table on every
unwind/term, and no longer lends its embedded profile to delayed core release.
The updated helper accepts Mali's descending OPP table without reordering.
Do not use the preceding helper just because its exported names match.

```sh
python3 chromium/tests/test_g17_devfreq_client.py --source-root <pinned-tree>
python3 chromium/tests/test_g17_devfreq_client_object.py \
  --candidate <g17-devfreq-owner>/receipt.json \
  --control <g17-devfreq-publication>/receipt.json
```

See [real init/unwind/term, paired artifacts and remaining fatal drain](../../tools/CHROMIUM_MALI_DEVFREQ_CLIENT_STATUS.md).
The target still refuses loading approval; suspend-reference accounting, fatal
devfreq/governor drain and final reset PM/module return remain pending.

## Independent Devfreq Helper Owner, 2026-10-28

The optional supply-bridge `--devfreq-helper` builds GPL-owned profile/table/
governor storage and callback detach, independent of Mali's device allocation.
It includes an audited ARM64 core-release tail transfer and a sleeping final
retirement worker. Unknown registration release is bounded and retained, never
guessed complete. This helper is not yet consumed by a Mali patch or runtime.

```sh
python3 chromium/tests/test_gpu_devfreq.py
python3 chromium/tests/test_gpu_devfreq_legacy.py --source-root <pinned-tree>
python3 chromium/tests/test_gpu_devfreq_object.py --receipt <helper-build>/receipt.json
```

See [owner contract, real core failure, ELF evidence and remaining integration](../../tools/CHROMIUM_MALI_DEVFREQ_OWNER_STATUS.md).
Existing source kits/runtime admission remain unchanged; this is not loading or
complete fatal recovery approval.

## Devfreq Publication And Resume Errors, 2026-10-28

`g17-devfreq-publication` inherits the PM-drain candidate and adds0034.
Initialize the devfreq work before publishing its queue under the enqueue lock;
join only non-NULL detached queues. Failed runtime power-on returns its error
without publishing resumed state or starting metrics/devfreq RESUME.

```sh
python3 chromium/tests/test_g17_devfreq_publication.py --source-root <pinned-tree>
python3 chromium/tests/test_g17_devfreq_object.py \
  --candidate <g17-devfreq-publication>/receipt.json \
  --control <g17-pm-drain>/receipt.json
```

See [actual source/native evidence and pending registration lifetime](../../tools/CHROMIUM_MALI_DEVFREQ_PUBLICATION_STATUS.md).
This does not yet return final reset PM/module references, resolve delayed
devfreq profile callbacks, or authorize a new KO/runtime deployment. The old
admitted runtime and its corresponding source kit remain separate.

## Privileged Context Owners, 2026-10-28

`g17-privileged` extends context drain with0031 and
`pen_mali_privileged.c/.h`. Both real privileged-retain sites publish an owned
reference. Requests return checked errors, including late failures; counter
and dummy-job creators unwind instead of publishing an unusable context.
Terminal retirement revokes new requests and consumes that owner once; later
ordinary teardown cannot return it again. A temporary PM lease spans release,
and proven-fatal last-idle returns no longer invoke hardware power policy.

```sh
python3 chromium/tests/test_g17_privileged.py --source-root <pinned-tree>
python3 chromium/tests/test_g17_privileged_object.py \
  --candidate <g17-privileged>/receipt.json \
  --control <g17-context-drain>/receipt.json
```

See [actual methods, client error branches and remaining reset leases](../../tools/CHROMIUM_MALI_PRIVILEGED_STATUS.md).
This remains source/aggregate evidence, not new KO loading or browser approval.

## Context Completion Barrier, 2026-10-28

`g17-context-drain` inherits fence ownership and adds0030. A separate lifetime
list spans partial constructors, legacy-list removal, actual job/workqueue
cleanup and closing PM return. Failed/late constructors cannot publish a new
context after the fatal gate closes. Only fully drained contexts count as
retired; a held scheduler reference, live job or incomplete close retains the
reset owners instead of being guessed complete.

```sh
python3 chromium/tests/test_g17_context_drain.py --source-root <pinned-tree>
python3 chromium/tests/test_g17_context_drain_object.py \
  --candidate <g17-context-drain>/receipt.json \
  --control <g17-fence-owner>/receipt.json
```

See [scope, evidence and remaining PM/privileged-context work](../../tools/CHROMIUM_MALI_CONTEXT_DRAIN_STATUS.md).
This is still aggregate-only, not a new runtime/KO admission. It does not drop
the reset module/PM leases or authorize releasing external counter owners.

## Exported Fence Ownership, 2026-10-28

`g17-fence-owner` inherits the terminal-counter candidate and adds0029 plus
`pen_mali_fence.c/.h` and an ARM64 release trampoline. Each JM output fence
owns a module reference independently of the device/stream file. Last put
tail-transfers to core RCU; the callback returns the pin, and driver exit joins
callbacks before driver text can disappear. The measured ARM64 profile is
explicit; CSF/old fence APIs and unvalidated CFI are rejected.

Actual allocation, ops, export/error cleanup and exit methods run under
ASan/UBSan with instrumented kernel services:

```sh
python3 chromium/tests/test_g17_fence_owner.py --source-root <pinned-tree>
python3 chromium/tests/test_g17_fence_object.py \
  --candidate <g17-fence-owner>/receipt.json \
  --control <g17-counter-terminal>/receipt.json
```

The second test needs pyelftools and checks real ARM64 code/relocations, not
the host adapter. Neither test grants loading approval or completes fatal
context/PM/reset retirement. See [evidence and remaining gates](../../tools/CHROMIUM_MALI_FENCE_OWNER_STATUS.md).

## Guarded Binding, 2026-10-26

`g17-binding` extends the bootstrap compile target with0014. Both enabled and
factory devices use the v3 platform helper and `pen-mali-<trial>` name. Real
Mali cleanup holds the helper's same-task device-lock lease; changed binding
retains physical owners and OPP metadata without IO. Enabled guard removal
returns the original platform object/override rather than unregistering it.
See [exact build, tests and native scope](../../tools/CHROMIUM_GPU_BINDING_GUARD_STATUS.md).

Add `--guarded` to the actual-source bootstrap test command below. Legacy raw
PM/DVFS/monitor controls are still present: this target remains aggregate-only,
has `driver_loading_allowed=false`, and is not a deployable Mali driver. Neither
the new helper sources nor0014 are in the older published source companion.

## Calibrated Entry Bootstrap, 2026-10-26

The explicit `g17-bootstrap` compile-only target extends `g17-handoff` with0013.
It prepares the public-API calibration/domain owner before real platform driver
registration and returns it after unregister. Only the three canonical helper
interface headers enter private staging; helper implementation remains in its
own module. The aggregate still contains legacy PM/DVFS/monitor controls, and
its receipt says `driver_loading_allowed=false`. Do not link/load or package it
as a working Mali replacement. See [actual-entry evidence and remaining gates](../../tools/CHROMIUM_MALI_BOOTSTRAP_HANDOFF_STATUS.md).

The new actual-source sanitizer command is
`python3 chromium/tests/test_g17_owned_bootstrap.py --source-root <pinned-tree>`.
Its old-entry control fails preparation order; the candidate's22 cases exercise
the real Mali entry and production helper stack, with explicit bus/factory IO
boundaries. This patch is not in the older published managed source companion.

## Stock Platform Handoff, 2026-10-26

`0012-g17-guard-stock-platform-handoff.patch` is a separate stock-path
compile-only follow-up, **not part of the previously published managed bundle**.
The explicit `g17-handoff` target applies0001-0010 plus0012 and copies the single
`chromium/kernel-compat/pen_gpu_platform.h` interface into isolated staging.
It does not apply0011, link a Mali KO, modify the kernel or stage a runtime.

With `PEN_GPU_STOCK_PLATFORM_HANDOFF`, Mali requires a valid trial token. Enabled
stock nodes retain their original device; disabled Orange nodes require the
nonce-bound guarded factory. Registration is synchronous and must actually bind
the expected device. Unregister/drain precedes guard restore, device put and
symbol put. The factory independently pins itself/device during admission;
unknown ownership remains retained even when the client returns its references.
No general sysfs unbind/override operation is introduced.

```sh
python3 chromium/tests/test_g17_platform_handoff.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
# Add --target g17-handoff to the explicit compile-only command below.
```

This exercises the actual patched Mali entry functions together with the
production helper under ASan/UBSan; driver registration/probe IO are boundaries.
The old real entry returns success when the probe fails; the new entry refuses
that result. **Old physical regulator/OPP ownership is still present** in this
compile-only candidate and must be replaced before loading a real Mali module.
This handoff is not GPU power, ABI, node, shader or browser acceptance.

The subsequently published source-only companion contains all15 kernel/driver
patches, exact configs, original build scripts and notices:
https://github.com/ls-jl/WPE4YDPv2/tree/source/g17-managed-20261020
See [current publication and cold-rebuild evidence](../../tools/CHROMIUM_G17_PUBLIC_SOURCE_STATUS.md).
This is not a runtime/KO publication, stock-ABI or hardware approval. Historical
aggregate-only and private-complete-snapshot records below keep their own scope.

These patches are **not applied or shipped by the browser runtime builders**.
The installed KO, userspace driver and WPE rollback are unchanged. Do not load a
replacement using only a matching `uname -r` or DDK label as its ABI proof.

The explicit full-link follow-up now builds a private managed kernel and Mali
module together; see [coherent build evidence](../../tools/CHROMIUM_G17_COHERENT_KERNEL_STATUS.md).
It does not change runtime selection or admit that new-interface KO on a stock
kernel. The aggregate-only entries below retain their original scope.

`0001-g17-balance-opp-helper-reference.patch` targets the pinned official
[Rockchip g17 source](https://github.com/rockchip-linux/kernel/commit/25b2037af22f36400c9004481b9e44c02c30c8e1).
It fixes a leaked OPP-helper reference/dangling callback and an error-pointer
cleanup path. It deliberately does **not** claim to fix the separately observed
regulator underflow, power-off work ownership or kernel/module ABI compatibility.
The upstream file's GPL-2.0 WITH Linux-syscall-note and ARM notices remain;
unmodified license/exception texts are included in `LICENSES/`.

Run the actual-source host regression without touching the source checkout:

```sh
python3 chromium/tests/test_g17_opp_lifetime.py \
  --source-root /srv/wpe-build/research/mali-g17/kernel-g17
```

The test requires the exact source SHA256, applies the patch in a temporary
directory, and compiles the real original/patched initialization and teardown
functions under ASan/UBSan. Kernel APIs are instrumented stubs: the test proves
reference/error-path behavior, **not** voltage, PM, kernel ABI or device safety.
The external reference checkout is an explicit input, not an npm-test download.

A hardware candidate still requires matched kernel build/configuration,
generated headers and Module.symvers; a real regulator-ownership repair; then
kernel build and bounded owner-cycle acceptance before browser deployment.
No binary patch, kernel-memory access, counter correction or blind wait is used.

## Local Source And Consumer-Level Reproduction

The migrated, non-Android-SDK source is also available at:

```text
/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0
```

Its clean tracked revision is `acdf68dc443a7c9a68be769abc6cf4d85617f283`.
The adjacent `gpu-modules-5.10.160/bifrost_kbase.ko` matches the shipped KO's
SHA256 exactly. This is not proof that the full tree/configuration matches the
running stock kernel. The adjacent `rk3562-dictpen-5.10.160` is a prepared output
directory, not a second source tree; its generated Makefile still names
`/home/pve`, and it has no Module.symvers or vmlinux. Leave it unchanged.

Run the consumer-level reproduction against that source explicitly:

```sh
python3 chromium/tests/test_g17_opp_power.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

This compiles the actual OPP set-rate/cleanup, Mali OPP helper and Rockchip
regulator functions together, without modifying their bodies. It hashes the
accepted source files and extracted functions and uses ASan/UBSan. Kernel lookup,
clock, regulator, interconnect and PM boundaries are instrumented; no module is
built or loaded. Twenty-four cases reproduce per-handle enable/disable ownership,
including generic-helper controls, one/two regulators, rate-zero and failures.
An expected-bug reproduction passing does **not** mean power ownership is fixed.
See `tools/CHROMIUM_GPU_PM_LIFECYCLE_STATUS.md` for results and remaining gates.

## Platform Power-On Error Unwind

`0002-g17-unwind-platform-power-on-failures.patch` independently repairs the
Rockchip platform's acquisition failures. A failed runtime resume must return
the usage reference acquired by `pm_runtime_get_sync`, unlock the monitor, and
unwind only newly acquired clocks/regulators. Partially enabled arrays unwind
in reverse order; a later clock success must not overwrite an earlier failure.
An already-held regulator reference and the successful return0/1 semantics are
preserved. This does **not** fix the separate OPP consumer-ownership mismatch.

Test the actual original/patched functions, including failure then retry:

```sh
python3 chromium/tests/test_g17_platform_power.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

Compile the candidate series against real kernel headers without creating a KO:

```sh
python3 chromium/scripts/compile_g17_candidate.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --config /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-dictpen-5.10.160/.config \
  --build-root /srv/wpe-build/research/mali-g17 --jobs 6
```

The compiler requires the clean pinned tree and inventoried config, copies only
Bifrost source to a new directory, sequentially applies the series, and prepares
an independent kernel output. Clang18/LLD18 produce `bifrost_kbase.o`, an AArch64
relocatable object, not a loadable module. It does not run modpost, resolve stock
kernel exports, install, insmod, flash or package anything. Its private receipt
binds tools, source, patches, generated config, actual Kbuild command records and
object hash. This is compile evidence, **not GCC10.3 stock-ABI or power acceptance**.
Never copy this object into runtime or rename it to `.ko`.

## Original-Compiler Reproduction

To compare against the shipped module, use an independently extracted copy of
the pinned Arm GCC10.3 archive, not an Android SDK or an installed toolchain
selected by its version string alone. Provide both `--gcc-root` and
`--gcc-archive`; every extracted member, symlink and executable bit is verified
against archive SHA256
`1e33d53dea59c8de823bbdfe0798280bdcd138636c7060da9d77a97ded095a84`.
The compiler never downloads or extracts it implicitly and never falls back to
Clang after a GCC failure.

Add `--unpatched --historical-config` to the existing compile command, together
with those two GCC arguments, for the original-source control. Historical mode
preserves the preparation config, uses its original warning wrapper, and selects
the external module through Kbuild's `CONFIG_MALI_BIFROST=m` command-line value.
Remove `--unpatched` to compile the candidate series with otherwise identical
inputs. Canonical macro-prefix mapping keeps the copied source paths reproducible.

Use the existing pyelftools Python environment for the read-only ELF comparison:

```sh
/srv/wpe-build/chromium-build/venv/bin/python chromium/scripts/compare_g17_objects.py \
  --original /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/gpu-modules-5.10.160/bifrost_kbase.ko \
  --candidate /srv/wpe-build/research/mali-g17/compile-only-qng6mnfx/module/drivers/gpu/arm/bifrost/bifrost_kbase.o
/srv/wpe-build/chromium-build/venv/bin/python chromium/tests/test_g17_object_comparison.py
```

Six real ELF fixture tests cover duplicate local names, instruction and
import changes, wrong architecture and generated module references. This is an
explicit dependency-backed test, separate from npm's eight source-independent
compile guards. The comparison records all allocated-section differences and
normalizes only the generated `__this_module` reference, retaining its original
definitions for review. It never reports kernel ABI or hardware acceptance.
See `tools/CHROMIUM_GPU_BUILD_REPRODUCTION.md` for actual results and limitations.

## OPP Regulator Ownership

`0003-g17-own-opp-regulator-enables.patch` adds driver-private tracking for the
pinned pre-6.0 custom-helper path. Only a brokered, task-bound nonzero DVFS
transaction may acquire enables on the OPP core's own regulator handles. The
first successful transaction transfers those references to OPP table teardown;
failed transactions return only their new references. Repeated frequency changes
do not repeatedly enable supplies, and nominal-cache updates share the API lock.
No private OPP table field, physical-rail counter or is-enabled heuristic is used.

A temporary `try_module_get()` protects each transaction, rejecting a going-away
module before IO. Rollback failure transfers that reference into bounded
quarantine; cleanup unregisters the helper callback even if resources must remain
retained. There is no unconditional reference resurrection during module exit.
The appended embedded state preserves old field offsets without a new allocation.
The macro guard is API compatibility, **not** acceptance of other kernel builds.

```sh
python3 chromium/tests/test_g17_opp_references.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

The actual-source ASan/UBSan test includes old-path negative controls, failed/late
transitions, concurrent requests/close and explicit retained-resource cases.
See `tools/CHROMIUM_GPU_OPP_REFERENCE_STATUS.md`. This candidate is not sufficient
for module deployment: queued power-off and monitor cleanup still need repair
and hardware acceptance. Initialization is addressed below; existing-device-only
runtime policy remains.

## Initialization Ownership

`0004-g17-unwind-prepared-clock-references.patch` clears a failed prepare's
released clock pointer. Deferred probing unprepares only the successfully
prepared prefix; it never disables clocks whose enable references belong to
another consumer. Both regulator and clock defer paths clear returned pointers
and reported acquisition counts. Existing partial/non-defer success is retained.

```sh
python3 chromium/tests/test_g17_power_init.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

This executes the real series initialization/termination functions and appended
state under ASan/UBSan for generic and Rockchip branches; kernel IO is modeled.
Original controls reproduce stale handles, invalid cleanup and foreign-enable
changes. It does not execute Linux probing/devres or pending power-off/monitor
cleanup. See `tools/CHROMIUM_GPU_POWER_INIT_STATUS.md`; deployment stays gated.

## Platform Context And Pending Power-Off

`0005-g17-drain-platform-power-before-detach.patch` repairs normal context
ownership. Initialize/publish the context before creating its attributes, free
it on initialization error, remove attributes while the context is still live,
drain queued/running work and finish owned power-off before disabling runtime PM.
Repeated term is harmless. If another PM user has already suspended the device,
the idle worker can return its still-held platform regulator references.

```sh
python3 chromium/tests/test_g17_platform_drain.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

The actual-source fixture uses pthread barriers for a running worker and records
remaining suspend, external-user, disable and disabled-PM failures explicitly.
Those are **not fixed or accepted** by this normal-drain patch. No runtime
builder loads the candidate; monitor and failure ownership remain deployment
gates. Platform source is plain GPL version 2, not covered by the syscall note
in the separate core/definitions files. See the per-file third-party notices.

## Runtime PM And System Suspend

`0006-g17-track-runtime-pm-and-drain-suspend-work.patch` appends a private PM
ownership bit without moving old rk_context fields. Successful power-on always
owns one usage reference: synchronous get when runtime PM is enabled, noresume
get when disabled. Power-off returns that reference once using the corresponding
enabled/noidle operation; PM enable state is not evidence of prior ownership.

The public ensure-supply helper is called by **system suspend**, not probe.
It drains preexisting delayed power-off after the common GPU core is quiesced,
then checks/enables its supply under the platform lock. A shared locked power-off
function avoids recursive locking. Repeated idle ensure calls do not cycle power.

```sh
python3 chromium/tests/test_g17_suspend_references.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

The test also compiles the real enclosing system suspend/resume callbacks.
Kernel/common-PM/devfreq operations remain IO fixtures. Ignored supply errors,
failed regulator lifetime and monitor teardown remain unaccepted; this source
candidate does not authorize autoload. See `CHROMIUM_GPU_SUSPEND_REFERENCE_STATUS.md`
under tools for exact scope, old-path counterexamples and retained evidence.

## Monitor Lifetime And Per-Device Profiles

`0007-g17-drain-and-unregister-per-device-monitor.patch` applies only to the
matched migrated devfreq/thermal layout. The sparse reference branch has different
IPA error-unwind labels and is refused, not patched by name-only matching.

Monitor publication and teardown serialize separately from readers. Each reader
keeps its exact monitor pointer until the voltage unlock completes. Unregister
detaches the pointer, waits for those references without holding a platform or
devfreq lock, then invokes the real kernel unregister before freeing the copied
profile. Native kernel monitor readers still synchronize through its list rwsem.
Each device owns a profile; the old mutable global becomes a const template.
All post-registration error paths and normal devfreq teardown pair unregister.

```sh
python3 chromium/tests/test_g17_monitor_lifetime.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --monitor-source /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0/drivers/soc/rockchip/rockchip_system_monitor.c \
  --work-dir /srv/wpe-build/research/mali-g17
```

This compiles actual full devfreq init/unwind/term and actual kernel monitor
register/unregister, with modeled IO and pthread synchronization. It is not
kernel/hardware, populated thermal-model or regulator-error-lifetime acceptance.
See `tools/CHROMIUM_GPU_MONITOR_LIFETIME_STATUS.md`. No runtime autoload is restored.

## Platform Regulator Enable Ledger

`0008-g17-account-platform-regulator-enables.patch` tracks enables on each
platform consumer. A bit is set only after enable succeeds and cleared only
after disable succeeds. Rollback returns only newly acquired bits, attempts all
owned returns in reverse order and retains the failed ones. Recovery must first
return uncertain references before acquiring fresh ones; persistent failures
block new power-on IO rather than incrementing enable counts again.

```sh
python3 chromium/tests/test_g17_regulator_ledger.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

This is per-context accounting, **not final quarantine/lifetime acceptance**.
The real later core term still returns enabled handles on persistent failure;
the test records that defect instead of claiming cleanup. Runtime remains
existing-device-only. See `tools/CHROMIUM_GPU_REGULATOR_LEDGER_STATUS.md`.

## Failed Platform Returns Beyond Core Teardown

`0009-g17-retain-failed-platform-regulator-returns.patch` adds a checked module
guard **before enable**, returning it only after all platform enables return.
Term does not resurrect a module reference. Persistent failures transfer only
owned handles out of `kbdev` into a retained platform context with a device
reference and no live work/callback. Reprobe/new power acquisition is rejected
after quarantine, preventing repeated bind failures from growing retention.

```sh
python3 chromium/tests/test_g17_regulator_quarantine.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

The actual-function ASan/UBSan fixture frees `kbdev` and ordinary contexts on
the real heap before inspecting retained ownership. This is **safe containment,
not recovery**: permanent failures retain power/resources and block ordinary
module removal until reboot. Never force unload. OPP retention, actual kernel
IO/concurrency, final module ABI and hardware remain separate deployment gates.
The compile-only controller includes0009; runtime builders still do not apply
it or produce/load a KO. See
`tools/CHROMIUM_GPU_REGULATOR_QUARANTINE_STATUS.md` for evidence and rollback.

## Independent OPP Rollback Retention

`0010-g17-retain-opp-rollback-outside-kbdev.patch` reserves storage before OPP IO.
Persistent rollback transfers that storage, failed OPP-owned handles, table,
device and the existing transaction module guard to an independent list before
the core owner is freed. Normal cleanup frees the unused reservation; fresh
initialization/broker work is refused after quarantine. No late pin or timer is
added. Platform consumer retention remains0009's separate responsibility.

```sh
python3 chromium/tests/test_g17_opp_quarantine.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

The actual-function fixture frees `kbdev` on the real heap and checks independent
ownership, OOM before IO, recovery, late failures and close overlap. It also
explicitly reproduces **unrepaired successful-transition teardown**: the old
kernel's void OPP release ignores regulator-disable failure. Green witness tests
are not permission to deploy a KO. Runtime builders do not apply this series;
the controller produces only aggregate objects. See
`tools/CHROMIUM_GPU_OPP_QUARANTINE_STATUS.md` for exact evidence and remaining gates.

The separate `../kernel-patches` candidate adds a checked, kernel-owned release
contract. It is **not integrated through0010**, the ordinary/default target. It requires a
matching rebuilt kernel/header and correct consumed/unconsumed ownership handling;
do not substitute it into a stock-kernel KO or silently retain the old void API.

## Explicit Managed-Kernel Variant

`0011-g17-use-core-owned-opp-registration.patch` is selected only by the new
`--target g17-managed`. That target replays kernel0001-0004 and driver0001-0011
in copied source roots, then compiles G17, OPP and Rockchip objects together.
The ordinary `g17` target still ends at0010; no runtime builder selects0011.

Supplies and their helper become core-owned at initialization; G17 keeps a
borrowed table and non-reused cookie. Initializer failures clean local prepared
clocks/consumer handles and propagate errors. Teardown removes only a successfully
added static-table registration, then closes by cookie with the exact failed
first-transition enable ledger. No legacy unregister/put is mixed in. The
clock-only path owns an ordinary table reference and registers no custom helper.

The two locks have different roles: the close mutex joins repeated/concurrent
term calls, while the transaction mutex first drains the broker and marks closing.
The transaction mutex is released before OPP REMOVE notifications, so a callback
into the broker is rejected instead of deadlocking. Failed OPP handles live in
the built-in core after owner destruction, not in a self-pinned GPU-module list.
The separate platform-regulator retention from0009 is deliberately unchanged.

```sh
python3 chromium/tests/test_g17_managed_opp.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17

python3 chromium/scripts/compile_g17_candidate.py --target g17-managed \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --config /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-dictpen-5.10.160/.config \
  --build-root /srv/wpe-build/research/mali-g17 --jobs 6
```

The compile gate requires OF/REGULATOR/PM_OPP/DEVFREQ, pre-6.0 layout and managed
API revision2. Actual object imports must contain the three checked APIs and no
legacy supply/helper ownership imports. No KO/modpost/full kernel is produced.
See [integration evidence and limits](../../tools/CHROMIUM_G17_MANAGED_OPP_STATUS.md).

## Stock Owned PM Variant

The explicit compile-only `--target g17-pm` replays guarded stock patches0012-0014
and `0015-g17-route-runtime-pm-through-owned-domain.patch`. Its only editable PM
implementation is `chromium/driver-overlays/pen_mali_pm.c/.h`, copied through the
compiler's explicit overlay map, not duplicated in patch bodies. Real RK
power callbacks and devfreq now call the calibrated owner; selected early,
reset and resume paths propagate power errors before register access.

Runtime-PM usage, wake ownership and target-lock ordering have actual-source
ASan/UBSan tests. The aggregate must define nine PM entry points, import the
owned transitions and preserve all input hashes. Legacy initialization, thermal
monitor ownership, full runtime job-error handling and stock ABI remain open;
the compiler refuses Mali KO linking/loading. No ordinary runtime build selects
this target. See [evidence, commands and remaining gates](../../tools/CHROMIUM_MALI_OWNED_PM_STATUS.md).

`--target g17-resources` adds patch0016 and the canonical
`chromium/driver-overlays/pen_mali_resources.c/.h`. Actual core init/term now
acquire/return observer clock references only; the calibrated root retains all
physical and OPP ownership. The object gate rejects legacy core ownership
imports and requires both real resource definitions. Source-backed tests
reproduce the old duplication and cover failure unwind without foreign-state
changes. Thermal/monitor, job-error and stock ABI gates remain open, so this
target is also compile-only; see [resource evidence](../../tools/CHROMIUM_MALI_OWNED_RESOURCES_STATUS.md).

The canonical domain/OPP helpers now enforce thermal ceilings for active, stale
and reentrant requests; the PM overlay returns the effective target. Rebuild
matched helpers and Mali rather than mixing historical artifacts. This is not
the missing owned monitor/QoS integration or hardware permission; see
[thermal-ceiling scope and evidence](../../tools/CHROMIUM_GPU_THERMAL_CEILING_STATUS.md).

`--target g17-thermal` adds patch0017: real startup/exit uses the independent
`pen_gpu_thermal` controller, required devfreq errors propagate, and system
resume samples temperature before jobs. Build its matching helper explicitly
with `--thermal-helper` alongside the existing helper-link arguments; ordinary
helper targets do not include it. Old per-device monitor/calibration imports
are rejected, while cooling remains enabled. Runtime-job and stock ABI gates
still forbid Mali loading. See [actual thermal wiring and receipts](../../tools/CHROMIUM_MALI_OWNED_THERMAL_STATUS.md).

`--target g17-mmio` adds patch0018 and the canonical IRQ-safe PM error gate.
Actual JM register reads/writes reject failed power; the GPU-removal predicate
distinguishes refused zero from a real register result. Matched helpers expose
the non-sleeping owned-domain error accessor. Actual-source sanitizer tests and
AArch64 call-relocation inspection pass, but neither proves DMA quiescence.
This remains compile-only pending job/IRQ/drain and stock ABI work; see
[MMIO implementation and receipts](../../tools/CHROMIUM_MALI_MMIO_GUARD_STATUS.md).

`--target g17-jobs` adds patch0019. Actual JM scheduling uses checked PM
acquisition; negative errors do not own an active reference, while suspend
remains a separate positive refusal. Timestamp soft jobs cancel on permanent
power failure, and IRQ kicks stop pulling new atoms on a latched error. Legacy
void callers retain their accounting contract until coordinated fatal/DMA
teardown exists. This target is still compile-only, not loading permission;
see [job admission, real ARM64 calls and stock import evidence](../../tools/CHROMIUM_MALI_JOB_ADMISSION_STATUS.md).

The canonical PM/domain overlays also enforce physical power readback before
releasing clocks/voltage. Validated off/ACK/idle status allows return; on or
unstable status preserves prepared headroom with EAGAIN, which real Mali PM
handles as deferral. The opt-in `--pmu-probe` links a separate read-only observer,
never into the runtime. Rebuild matched helpers/Mali; no new kernel image patch
is required for these module-owned sources. See [physical status evidence and
remaining DMA gates](../../tools/CHROMIUM_GPU_PHYSICAL_POWER_STATUS.md).

`--target g17-reset` adds patch0020. The actual JM worker retires atoms only after
successful hardware reset, retains unknown-DMA work on failure and owns one
module reference across accepted reset work. Fatal power is sealed through the
canonical PM overlay. FAILED remains blocked for legacy waiters until proper
quiescence/error propagation is implemented; this target must not load yet.
See [reset ordering, retention and ARM64 evidence](../../tools/CHROMIUM_MALI_RESET_LIFETIME_STATUS.md).

`--target g17-result` adds patch0021. The real JM debugfs diagnostic uses a new
terminal-result wait; the legacy context/resource wait remains unchanged and
cannot mistake FAILED for safe retirement. Actual-source sanitizer cases and
ARM64 call-relocation corruption controls cover the split. Fatal context/IRQ/
DMA recovery and stock ABI still forbid loading. See
[diagnostic result and remaining gates](../../tools/CHROMIUM_MALI_RESET_RESULT_STATUS.md).

`--target g17-quiesce` adds patch0022 and the explicit fatal-PM macro. Real reset
failures consume only an owned runtime reference, freeze runtime PM, require
physical off/ACK/idle and then synchronize shared handlers/flush MMU work outside
GPU locks. The matched helper exports the new read-only fatal-state confirmation.
Job/context retirement and broader ABI/hardware gates remain unresolved; this
target is compile-only, not loadable acceptance. See
[fatal-stop implementation, controls and receipts](../../tools/CHROMIUM_MALI_FATAL_QUIESCE_STATUS.md).

`--target g17-retire` adds patch0023. Proven-off rings queue cancelled completions
without retaining software ring entries or re-enabling counters; context close
waits for actual jobs/descheduling, not global reset success. The current
incremental-renderpass-disabled profile remains unchanged and explicitly gated.
Global active-context/software/fence recovery and failed-owner return still
forbid loading. See [ring/wait implementation and scope](../../tools/CHROMIUM_MALI_RING_RETIRE_STATUS.md).

`--target g17-cancel` adds patch0024 and the canonical `pen_mali_context.c/.h`.
Published contexts hold explicit cancellation references across close; cancellation
queues JS/soft-job work before ring return, while fatal JD admission/reuse is
refused. File teardown joins references before debug cleanup. Global PM/fence/
counter/owner and actual ABI/hardware gates still forbid loading. See
[context ownership, controls and artifact binding](../../tools/CHROMIUM_MALI_CONTEXT_CANCEL_STATUS.md).

`--target g17-close` adds patch0025. Healthy context close still waits for resume;
fatal close requires confirmed physical/IRQ drain and owns a balanced logical PM
lease without restarting hardware. The fatal worker publishes the matching wake.
The same counter/fence/global-owner and stock ABI gates still forbid loading.
See [close PM ownership and remaining gates](../../tools/CHROMIUM_MALI_CLOSE_PM_STATUS.md).

`--target g17-counter` adds patch0026 and canonical `pen_mali_counter.c/.h`.
The initial reset counter-disable runs as owned independent work with a bounded
wait. Fatal physical/IRQ drain precedes software-only error wake and the final
counter join; failed waits retain work/disable/module ownership, not fake DMA
completion. Native counter/fence/global-owner and ABI/hardware gates still apply.
See [counter drain, artifact binding and pending contracts](../../tools/CHROMIUM_MALI_COUNTER_DRAIN_STATUS.md).

`--target g17-counter-ack` adds patch0027. Register disable must acknowledge OFF;
failed readiness/readback retains the DMA owner in QUIESCE_PENDING until physical
stop. Ready checks reject guarded zero-valued IO failures. Internal close requests
recovery only outside the instrumentation lock; late IRQs do not fake completion.
See [ACK semantics, controls and remaining admission](../../tools/CHROMIUM_MALI_COUNTER_ACK_STATUS.md).

The complete stock-target KO can now be linked by
`chromium/scripts/link_g17_stock_module.py` without building/replacing a kernel.
It preserves the verified aggregate, uses independently checked stock export
names/namespaces plus explicitly labeled reference link rows, and compares all
native functions and module scaffolding. Linking is not loading approval. See
[stock-target link inputs, artifact and remaining gates](../../tools/CHROMIUM_MALI_STOCK_MODULE_LINK_STATUS.md).
