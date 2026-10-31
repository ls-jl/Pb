# Mali Module Power-Lifecycle Investigation

## Scope And Current Decision

2026-10-17, only ARM64 landscape serial `MEB0400008900794`, kernel5.10.160.
Y07 and the ARMv7 device receive no installation, module operation or injected
touch. WPE remains default; its data and shared GPU script are unchanged.

**Runtime-PM waiting was not a sufficient fix and is reverted.** Experimental
commit `3cd4c59` added a Chromium-only GPU owner fence; `49ed08e` removes it
after real browser failure. No dormant production switch or replacement KO is
left behind. The failed source/package/logs remain private and in Git history.

## Controlled Probe Evidence

Tests use the existing canonical Mali/KO/probe/state binaries and auxiliary GPU
owner, without Chromium, MiniApp pause, modeset or plane submission. The probe
creates/removes its own framebuffer for import validation; it never scans it
out. Only previously absent modules loaded by this owner are removed.

The debugfs regulator observations below concern the shared vdd_cpu_npu_gpu
rail, not all GPU or kernel allocations. Visible stock CPU/NPU consumers and
open-handle counts are checked; the aggregate use counter must not be confused
with bytes or unique allocations.

| Case | Stop Timing | PM Observation | Regulator Use Before/After | New Recognized Kernel Diagnostic |
| --- | --- | --- | --- | --- |
| `meb-gpu-power-isolation-20261017-a` | Owner held after probe | suspended; module references0; GPU consumer use0 | 4 / 4 | None |
| `meb-gpu-power-immediate-20261017-a` | stop queued before launch, consumed immediately after probe | Not sampled before stop | 4 / 5 | None |
| `meb-gpu-power-candidate-20261017-a` | Same queued stop, experimental fence | Four polls to stable suspended | 5 / 5 | None |

No-warning alone is insufficient: the immediate-stop case leaves an unexplained
aggregate enable-reference difference even though GPU consumer entries and
modules disappear. The candidate does not repair that preceding difference.
These cases do not prove browser acceleration, media or long-term safety.

All three cases release their modules/node and diagnostic DRM resources.
Before browser testing, ownership cleanup is proven, the temporary stage is
removed and a normal recovery reboot restores regulator use4 and taint0.
That reboot is setup after failed experimental state, not acceptance evidence.

## Experimental Implementation And Host Checks

The experiment waits for two consecutive suspended observations100ms apart,
with a20-poll ceiling. It verifies the misc-device parent belongs to
bifrost_kbase. Unknown status or timeout retains owned modules and returns
cleanup failure93; a failed probe cannot silently publish CPU fallback while
cleanup is unknown. Existing/system-owned modules are neither polled nor removed.
Its polling sleep budget is2 seconds within the native owner's8-second
allowance; sysfs IO and scheduling are not claimed to have a hard2-second bound.

Seven focused tests execute the real fence/legacy cleanup under controlled IO,
including owner-only flags, active/suspended transitions, unknown status,
timeout, remove failure and the actual GPU owner on probe/cleanup failure.
Host ASan/UBSan, full repo tests, runtime/ABI/manifest/source/overlay checks and
private assembly pass. This does not override the failed hardware result.

An initial attempt to put the fence in the shared WPE script correctly fails
the WPE native-build source fingerprint check. It is restored byte-for-byte,
SHA256 `a760b4407742db9750dcd7a49afbef02c157fa7892916cf2665a011abe5bec6e`.
No old build manifest is edited to attest a new native build.

## Real Browser Failure

Experimental runtime `pen-m150-9996b05a161c-c36135ef`, package `miniapp-qk7o03_9`:

- AMR SHA256 `e5258da2a2d4138e1b23bd5edbe00e7992509210f8da9ea4bad10589722d6172`.
- Runtime manifest `be4335e9df2a8c85f89c4b20480c92eceb08b8cb3661f296b34007c8eb362642`.
- Engine9996, JSAPIa0e, supervisor, probe, state helper, libdrm, all five Mali
  libraries and two KO files remain byte-identical to the prior runtime.

`meb-current-ordinary-gpu-idle-20261017-b` starts from the recovered baseline.
There is no reboot/reset between its two browser sessions. First presentation
takes2.702/1.996 seconds; both sessions show real Mali rendering and scoped
GPU/Weston-only Mali maps. These are functional observations, not performance
or full ordinary-package acceptance.

Round1 naturally confirms unchanged about:blank and exits by power/code74 in
1.327 seconds, restoring the launcher label. The retained kernel log nevertheless
contains regulator underflow at108.938702 during that session's teardown.
Final aggregate regulator use is3 rather than the initial4. The second cleanup
log confirms the experimental four-poll suspension wait; the first session's
full native log is overwritten by startup2 and is not reconstructed from it.

Round2 stops on the collector's missing exact-request page_hide log before its
planned natural Cancel. Cleanup's physical Cancel does receive the matching
current native completion. This is not proof that the keyboard failed to open,
nor a completed second acceptance round. Global firmware may supply terminal
evidence without that visibility callback; the collector assumption needs a
separate correction that preserves UUID/session checks.

Raw receipt remains failed/restored=false, SHA256
`d6c10085013563d8da5cf6321728ad576b0ad3631a6a48d07cb589327a759006`.
Kernel-after SHA256:
`aabd0dd0f76d4de0edddbc2a0ecb3a23055871a657a933b6fce44830364b7ca0`.
The candidate is rejected, not promoted based on its host or probe passes.

## Driver Evidence And Next Action

The actual shipped KO reports g17p0-01eac0, srcversion
`4667E398C639FBA28A919A9`. Its relocation-bearing disassembly confirms
power_control_term calls dev_pm_opp_put_regulators; the platform termination
cancels delayed power-off work. Its custom OPP helper adjusts voltage/clocks
without a regulator_enable call. These are observations of the actual binary,
not assumptions based on a similarly named source file.

The local Android13 SDK is g18p0, not a verified matching source tree. Its OPP
core conditionally disables regulators when its enabled flag is set. An OPP /
platform reference-ownership mismatch is a working hypothesis, **not yet an
established cause or a safe patch**. Do not substitute that SDK, binary-patch
structure offsets, force a regulator state or add another blind sleep.

Next: trace the actual regulator-disable caller/consumer on a bounded owned
cycle with tracing state preserved, locate matching GPL kernel/KO sources,
and repair enable/disable plus delayed-work ownership there. Retest warning
and counter balance before repeating ordinary UI/Profile/GPU-restart cycles.
Keep source/driver experiments separate from rendering and keyboard changes.

### Pinned Reference Source And Instrumentation Limit

The isolated read-only reference checkout is
`/srv/wpe-build/research/mali-g17/kernel-g17`, at official Rockchip commit
[`25b2037af22f36400c9004481b9e44c02c30c8e1`](https://github.com/rockchip-linux/kernel/commit/25b2037af22f36400c9004481b9e44c02c30c8e1).
Only Bifrost and OPP paths are sparsely checked out; no browser build, SDK
replacement or device module installation follows from fetching this source.
Its Kbuild identifies `g17p0-01eac0`; the source's GPL notices remain intact.
The local g18 SDK is not modified.

Reference file SHA256 values, relative to that checkout:

| File | SHA256 |
| --- | --- |
| `drivers/gpu/arm/bifrost/Kbuild` | `9c789926855aeaf012e4cdd5d7dab74ffee3eb720458077cf0d40635816e43f0` |
| `drivers/gpu/arm/bifrost/mali_kbase_core_linux.c` | `20f9261a771a4be6dd393215a126b9c1d9631ce814afb46dc8fc39e9728fe78d` |
| `drivers/gpu/arm/bifrost/backend/gpu/mali_kbase_devfreq.c` | `63005dd161365a2372b5a99691f4e6356f738b1f195389522cdfcbd8e44deddc` |
| `drivers/gpu/arm/bifrost/platform/rk/mali_kbase_config_rk.c` | `9847587090e804231fd101224c05a4851d8ce0faf4cb94394e58acdb5a4116d0` |
| `drivers/opp/core.c` | `73acf11ba828a5310eee33b3a19def7406be56471a438d7958a88e1707895554` |

The reference contains the same delayed-work cancellation and custom OPP
regulator-ownership pattern seen in the shipped KO disassembly. This narrows
research, but does not prove source identity or kernel ABI compatibility.
The OPP custom-helper success path marks its table enabled without traversing
the generic regulator-enable branch; teardown conditionally disables those
OPP-owned handles. Separately, platform power callbacks own their own regulator
handles. An aggregate shared-rail counter or `regulator_is_enabled()` cannot
establish either consumer's reference ownership. A simple extra enable call,
private-structure offset patch or cancellation delay is not a validated fix.

Read-only firmware checks on `MEB0400008900794` find no tracefs support in
`/proc/filesystems`, no tracing directory, no exposed kprobe/ftrace registration
symbols, no `/proc/config.gz` and no kernel BTF. Consequently the proposed
standard live tracing route is unavailable on this firmware. No kernel memory
access, forced regulator operation, tracing mount or replacement kernel is
attempted. A matching build/config/generated headers and Module.symvers remain
necessary before an independently rebuilt KO can be hardware-tested safely.
This device-specific module path remains unaccepted; Y07's built-in GPU is a
separate path and is not assigned this failure by association.

## Recovery And Delivery

All owned processes, modules, planes, temporary directories and app8450/data
are released before a final normal recovery reboot. Afterwards MiniApp is
1831/birth1306, sole DRM master; shared use/open counts are4/4, taint0 and the
preexisting crash counter remains1. No taint or regulator counter is manually
cleared. Original failed evidence is retained; reboot does not make it pass.

Private delivery `deliveries/meb-gpu-pm-investigation-20261017` retains rejected
source and exact-g17 disassembly. The post-revert full suite passes in
`gpu-pm-rejected-final-npm-20261017.log`. Existing data/driver binaries and
all failed/passing probe observations remain. Overall adaptation stays open.
Four newly generated asset/library subtrees are removed after826 copied files
match the retained candidate AMR:592,861,674 logical bytes, no physical-space
claim. Its archive is rehashed unchanged after pruning; the rejected canonical
runtime, SDK, source archive and raw observations are retained.

## Read-Only Firmware And OPP Reference Follow-Up, 2026-10-18

No GPU module, browser or test app is started in this follow-up. All device
operations bind landscape serial `MEB0400008900794`; Y07 gets only identity/
health reads and ARMv7 gets no operation. There is no flash, reboot, tracing
mount, MiniApp pause, kernel-memory access or regulator operation.

The current cmdline selects slot `_b`. Sysfs partition metadata independently
identifies `boot_b` as `/dev/mmcblk0p7`, 65536 sectors. Its bounded32MiB read
matches the device-side SHA256:
`7a18773f0b319a9d67a5768ec04607b5d52976c27f6ad3b102a6fde8989c63c9`.
This firmware does not support ADB exec-out; those failed reads produce empty
host files, not evidence. The successful read uses device base64 through the
shell, then host decode and exact length/hash verification. Nothing is written
to either boot slot.

The FIT parser bounds-checks structural tokens and external payload ranges,
and verifies both declared SHA256 payload digests. Kernel payload is an
uncompressed10440712-byte ARM64 Image, SHA256
`ec6bb49633f8041467bebd949231ccd1f7c50d3682b862a1437e2fea94841459`.
Its GNU note matches the live `/sys/kernel/notes` Build ID
`ced1bf1edd3947804c5a05bb153d5b4b78fce44d` exactly. Version is5.10.160,
built with GCC10.3.1. No standard `IKCFG_ST` configuration is embedded.
This establishes a firmware-binary identity, not a recovered `.config`, exact
source tree, generated headers, Module.symvers or safe replacement-module ABI.
The vendor FIT RSA signature is not independently authenticated by this parser.

The Image's entry branch and live `primary_entry` symbol locate offline
instruction addresses without reading kernel memory. Disassembly of the
Build-ID-matched Image confirms the conditional regulator-disable loop in
`dev_pm_opp_put_regulators`, and the custom-helper return path reaching the
OPP enabled-state write without the generic regulator-enable branch. These
are static control-flow observations, not a live caller/consumer trace or
proof of the unique cause of the measured rail-counter change.

An independent reference-lifetime defect is also actionable. Exact shipped-KO
relocations in `power_control_init/term` include set_regulators, register_helper
and put_regulators, but no paired unregister_helper in termination. The pinned
g17 source additionally overwrites the valid regulator-table pointer with the
helper API's error pointer before trying to return the regulator reference.

Source-only candidate
`chromium/driver-patches/0001-g17-balance-opp-helper-reference.patch` preserves
the valid pointer on registration failure, unregisters the acquired helper on
normal termination and clears the owning field. It is **not applied by runtime
builders**, does not change the shipped KO, and does **not fix regulator
enable/disable or delayed-power-work ownership**. Loading a replacement remains
forbidden by the unpassed ABI/power gates; no hardware pass is inferred here.

The explicit host regression hashes the exact original source, checks/applies
the patch only in a temporary tree, then compiles its real original/patched
initialization and termination functions under ASan/UBSan. Kernel API boundaries
are instrumented stubs. Both Rockchip and generic Linux5.10 branches exercise
success, helper registration failure, regulator setup failure and repeated term:
16 executions total. Original success retains one helper reference/callback;
original helper failure records an invalid cleanup argument and retained
reference. Every patched case returns zero test-owned references, clears the callback and
avoids invalid cleanup. This is actual driver-function testing, **not real
Linux regulator/PM, a kernel build, or hardware module acceptance**. The initial
harness compile fails for missing of_node/CSTD_UNUSED declarations; it is
corrected before the successful run, without changing production source.

Patch SHA256:
`23adf65187c96cf5d6516b336ba6c2b197bc7c6f5b1d51d95aace1f7ccf4f5fd`.
Private reference result `meb-kernel-20261017/opp-lifetime-source-test.json`
SHA256 `49d8487c481dfe58a5ce3d109dc8bceee0de5c62d6e2438d2a27c99500bf19da`;
FIT inspection SHA256
`c835ffd1db6d1a35ea8133b004bf0db6c55534c8bdb18ff6d0dce46200660839`.
Raw boot image, live notes, symbol data, disassembly and parser stay private in
`/srv/wpe-build/research/meb-kernel-20261017`, not Git or AMR. Upstream GPL and
Linux-syscall-note texts are retained byte-for-byte; the root license inventory
now identifies this unapplied source candidate separately from userspace Mali.

Read-only postchecks retain landscape MiniApp1831/birth1306 and Y07
MiniApp3037/birth2040343, crash1/taint0 on both, no owned browser or module.
No running-kernel state is repaired or manually cleared. Matching build material
and a regulator-ownership fix are still required before bounded hardware
retesting. WPE and its data stay unchanged; overall adaptation remains open.

Full `npm test` passes separately from that explicit external-source regression;
log `meb-kernel-source-npm-20261018.log` SHA256
`5fd77b14a7c7e00624e28e5e6a235b941f8b1c67cf2376f73ae34ff5d059856a`.
`npm run check` returns0 with existing optional cnpm/Node warnings. This is not
a new Chromium/KO build or a hardware-validated package. The driver-patch Git
attributes exempt only unified-diff context's space-before-tab representation;
the actual patched source still passes `git apply --whitespace=error-all`.
Upstream license bytes, including the exception's final blank line, are kept.

### Migrated Kernel Output Inventory (2026-10-18)

An ignored-file-inclusive search finds generated headers, configuration and
some Module.symvers under the separate Android13 SDK. They were missed by the
earlier source-only search. None of the five existing vmlinux Build IDs matches
the live MEB firmware ID `ced1bf1edd3947804c5a05bb153d5b4b78fce44d`:

| Directory Under `x7pro/android13_sdk` | GNU Build ID | Build Version |
| --- | --- | --- |
| `kernel_out_dictpen_usbdiag` | `e8a951a8ee83e015ccd2aba1ab358122a9df0810` | #74, 2026-08-26 |
| `kernel_out_x7pro` | `54b5289fc3323914887f35d9c73a76b388bc3094` | #50, 2026-08-19 |
| `kernel_out_aw883_probe` | `d9fdcb8b7e2b1f581abd614a93a32c5fce92547f` | #38, 2026-08-24 |
| `kernel_out_x7pro_hybrid_base` | `b6e8f99f1a587a6f63089a7e16b70ae361f4d280` | #3, 2026-08-19 |
| `RK3562_Android13.0_SDK/kernel_out_x7pro` | `3efbf2704de8d0d7f66ae3d33041a845c3482c5e` | #7 PREEMPT, 2026-08-19 |

All five report release5.10.160 but Android Clang14.0.6/LLD14.0.6, unlike
the stock firmware's GCC10.3.1/2025-11-03 build. The first two contain top-level
Module.symvers; the other three do not. These are different builds, not recovered
stock build material. Different Build IDs do not by themselves prove every
module ABI incompatible, but release equality does not prove compatibility
either. No matching generated-layout/configuration proof has been established.
The shipped KO has neither DWARF nor a `__versions` section to recover that
missing proof. No shared SDK file is changed, no replacement module is built or
loaded, and the existing power-lifecycle acceptance remains open.

## Native Chromium Autoload Containment (2026-10-18)

The preceding investigation does not justify leaving known-unvalidated module
autoload in newly delivered native Pen Browser packages. The new auxiliary
GPU session only probes an already-existing character `/dev/mali0`; it never
sources the WPE loader and has no module load/unload path. There is no new
force-autoload environment switch. Auto with no node publishes
`cpu-unavailable`; an existing node with a failed EGL probe publishes
`cpu-fallback`. Required still refuses non-GPU startup through the actual native
supervisor. An existing system driver is never claimed or unloaded by Chromium.
The control pipe still accepts stop/retain, rejects unknown commands and reports
unexpected EOF as93. Browser lifecycle remains native spawn/supervisor, not
run.sh. Preferences, rendering, media, display and input policies are unchanged.

New native GPU assembly omits the two KOs and `runtime/gpu-runtime.sh`, and
records `gpu_kernel_policy=existing-device-only`. Validation rejects a KO or
legacy loader in that policy. CPU declares `not-packaged`; the old Content Shell
diagnostic path is explicitly separate. Older immutable runtime inventories
remain readable for historical evidence, but new GPU AMR packaging refuses their
missing/legacy policy **before external commands or staging**. The WPE loader
and its original hash `a760b4407742db9750dcd7a49afbef02c157fa7892916cf2665a011abe5bec6e`
remain unchanged. This is containment, **not a repair or acceptance of the g17
module, regulator balance, ABI or missing-node GPU capability**. Restoring
autoload still requires the actual driver/ownership fix and bounded hardware
power-lifecycle validation, not another sleep or a release-string allowlist.

### Production-Path Tests

Six host tests execute the actual auxiliary script and real native atomic state
writer. Only the character-device predicate is redirected in the positive IO
fixtures; a separate missing-node case runs the unmodified script. They cover
absent/regular/existing nodes, probe failure and node loss, stop/retain, invalid
mode/command, EOF and TERM. Forbidden loader/module-command sentinels never run;
state remains0600 and the probe alone receives Mali LD settings. The native
writer is tested under ASan/UBSan, not replaced with a successful printf.
The probe is an IO fixture, **not real EGL or kernel-driver verification**.

The actual ASan/UBSan supervisor test additionally composes the unmodified
auxiliary script with the real writer on this host without Mali: auto launches
only the neutral CPU browser fixture, required launches no browser, neither
loads a module or performs a spurious GPU retry, and IPC is released. Browser
and compositor remain fixture children; this does not certify MEB hardware.
The first integration assertion incorrectly expected a newline; the real
WriteSessionFile format is exact payload bytes, and the test is corrected to
that contract without changing production output. Initial harness compilation
also exposes the writer's C++20 requirement and unavailable Clang sanitizer
runtime; it uses the existing host C++ sanitizer toolchain, not an unsanitized
fallback. Twenty-four distribution tests include actual packaging-entry refusal
of missing/legacy policies before any external command.

The final frozen full suite passes in
`existing-gpu-policy-final-npm-20261018.log`, SHA256
`d70fff8d466ac26e4cfd824668a0ada7fe2c8db6aa5db492280912bf02e0f195`.
`npm run check` returns0 with existing optional cnpm/Node warnings. The earlier
failed harness/integration logs are retained. No kernel module is rebuilt or
loaded in this batch; no kernel/sysctl/firmware state is modified.

### Existing-GPU Hardware Regression

New private runtime `pen-m150-9b0fccdf8731-a525641d`, manifest SHA256
`5cc32bb0f2005c57439b27edf70edef8166b6506e8931eac9c4d0bff378fe90c`,
retains the exact9b0f engine and **every retained ELF** from the earlier
bb23b99d runtime. Inventory comparison shows only the auxiliary script changed;
the two module ELFs and shared loader are removed, with no added file. No
engine, firmware, driver blob or browser settings are replaced to make this pass.

AMR `miniapp-xwytlgb1/8001779591038450.1_0_0.amr` SHA256 is
`ea8f39855ee6039dd0fa957721b88b2d021c95cebeae7ac54025edf9ab27cc85`.
It has configured touch and automatic keyboard discovery, with no CDP, browser
capture endpoint, fixture URL, import, GPU override or deadline. Only Y07 serial
`7G12000010905426` is installed and physically touched. MEB and ARMv7 receive no
mutation in this batch; no claim is borrowed from Y07 for their driver paths.

Receipt `y07-existing-gpu-policy-ordinary-20261018-a/receipt.json` SHA256
`a2b6106c488e63d5aec4a962f29d5e09fe7b9b94be974a7123545e7e0a2bbd26`
passes two native-direction ordinary launcher/menu/owned textarea Done-Dismiss/
power/reentry rounds. Real renderer remains GPU/essential1/hardware1/enabled/
Mali1, and live maps keep Mali only in GPU/Weston. Ready observations are
2.267/2.185s and power child-exit0.720/0.729s, not matched performance results.
No natural IME terminal, character/selection/composition, rotated UI, all-frame
pixel or media/performance claim is reassigned to this narrower observation.
The previous real WebGL/media evidence retains its original runtime identity.

MiniApp3037/birth2040343, crash1 and taint0 remain unchanged. Owned test app,
children and plane are released, no forwarding is created, playback PCMs close and no module
is owned. Existing built-in Mali remains system-managed. WPE/default/user data
stay untouched. Overall adaptation, legacy module enablement and public release
remain unaccepted; development no-sandbox permission is not security approval.

## Home Driver Source And Real OPP Reproduction (2026-10-18)

The user identifies another migrated source location, outside the Android13 SDK:

```text
/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/
  rk3562-linux-5.10.160-g17p0/   # full source
  rk3562-dictpen-5.10.160/       # prepared output, source symlink to the above
  gpu-modules-5.10.160/         # existing module binaries
```

The source's tracked worktree is clean at
`acdf68dc443a7c9a68be769abc6cf4d85617f283`, dated2023-05-12,
`arm64: dts: rockchip: add rk3562 dictpen test3 v20 board`. This is not the
previously inspected Android SDK output. It still contains Android-common
ancestry and CONFIG_ANDROID; its directory name is not proof of a different
upstream lineage or exact stock-firmware source identity.

The adjacent bifrost_kbase.ko SHA256 is
`a06aeccd04f13038b4473c30dfb3073e4126354a03945a99509954cbe7e5607f`,
byte-identical to the shipped g17 KO, with srcversion4667E398C639FBA28A919A9.
Adjacent x7_gpu_dt_enable.ko SHA256 is
`07c6e10025fa7e6e14b61a1d259c04d4b18236db485def4d6280da946934a938`.
This establishes binary material identity, not a reproducible source-to-KO build.

Kbuild, mali_kbase_core_linux.c, platform/rk/mali_kbase_config_rk.c and
drivers/opp/core.c have the exact pinned-reference hashes listed above.
The local devfreq file SHA256 is
`ca4456f9abaf0b72c4611bdac0e8b4d2d0733a578eaa7466077f124bc7d6e6c5`:
its thermal/IPA initialization and error-label placement differ from the pinned
reference. Its custom OPP helper itself is byte-identical. Do not assign the
whole local tree the other reference's revision or silently discard this delta.

The prepared output has .config and generated autoconf/utsrelease headers, but
no Module.symvers or compile.h. It is not a full stock kernel build. Its generated
Makefile still includes `/home/pve/rk3562-linux-5.10.160-g17p0/Makefile`.
Configuration identifies GCC10.3.1, no MODVERSIONS and Mali Bifrost built-in;
the compiler string alone does not establish that these headers produced the
running kernel or the adjacent module. No old path/config/header is rewritten.
Configuration SHA256:
`be1316e388224bbdb7c44005e7fcacbee34949d98909f337a9149b7cde777076`;
autoconf.h SHA256:
`7b0d4e52d552a047254fba483b1c179d699665b8748063dc5d034b338166f7cd`.

### Consumer Ownership, Not Shared-Rail State

`chromium/tests/test_g17_opp_power.py` compiles eleven actual functions from
the accepted sources together: the OPP set-rate/custom/generic/rate-zero/cleanup
chain, Mali's custom helper and Rockchip's regulator enable/disable functions.
Source bodies and notices are retained verbatim in a temporary translation unit;
source files and extracted bodies are hashed. Kernel resource lookup, PM,
regulator, interconnect and clock boundaries are instrumented. The harness keeps
distinct platform and OPP consumer handles even when a physical rail is shared.

ASan/UBSan runs24 cases per source tree: custom one/two-regulator paths and a
generic one-regulator control, with rate-zero or direct cleanup, plus voltage,
clock and bandwidth errors. Results and every extracted function hash are
identical between the local tree and pinned reference. This is execution of the
real functions with simulated API boundaries, not a model-only check, full
Linux regulator implementation, kernel build or hardware caller trace.

| Successful Set-Rate Case | OPP Table Enabled | OPP Handle Enable References | Invalid Disable Attempts At Cleanup |
| --- | --- | --- | --- |
| Mali custom, one regulator | yes | 0 | 1 |
| Mali custom, two regulators | yes | 0 | 2 |
| Generic control, one regulator | yes | 1 | 0 |

An explicit rate-zero call on the custom path also attempts an unowned disable;
it is not a safe pre-unload fix. Injected voltage/clock failures do not mark the
table enabled. The generic bandwidth-failure control additionally exposes an
enable reference left behind after the real generic helper succeeds but the
later bandwidth call fails before setting table.enabled. This injected case is
not evidence that the device's GPU has an interconnect failure. Both directions
show why adding unconditional enable/disable or polling rail state is unsound.

The first harness build exposes its WARN_ON stub and an upstream GCC-O1
maybe-uninitialized warning. The warning stub is corrected; the source-function
test uses O0 with all warnings as errors and both sanitizers, without modifying
upstream bodies. Initial expectations are corrected to the real custom helper's
-EINVAL clock result and the observed generic bandwidth-error leak. Original
driver defects remain visible; an expected reproduction pass is not a fix.

Private reports under `/srv/wpe-build/research/mali-g17`:

- `home-g17-opp-power-20261018.json`, SHA256
  `3ff72377bd6cbcf7e579793db7ed7ef451da38a32017d59fb5240c62cdae9ff7`.
- `reference-g17-opp-power-20261018.json`, SHA256
  `ac9a2450898ac3ca2ef09d92990d1542e495246799bd1f05d9d2e3f3206eac43`.
- The earlier reference-lifetime patch is rerun against this local source;
  `home-g17-opp-lifetime-20261018.json` has the same SHA256 as the prior report,
  `49d8487c481dfe58a5ce3d109dc8bceee0de5c62d6e2438d2a27c99500bf19da`.

No device is touched, no module is built/loaded, no large tree is copied and no
runtime/AMR is changed in this batch. The next driver work must account for
custom-helper and platform ownership across successful and failed transitions,
not merely pair helper references or add a delay. A module-only implementation
must respect the stock OPP contract without accessing private layouts; if that
cannot be established, do not pretend a kernel-only fix is a deployable module.
Keep the existing-device-only production guard until a full source build, ABI
review and bounded real owner cycles prove the replacement safe. Full Chromium
adaptation, the missing-node GPU path and hardware power acceptance remain open.

The full repository suite passes in `home-g17-source-npm-20261018.log`, SHA256
`010ca84b6e3a6fc27bf8793af4ed4efc7cd4c963ecd9e408cf4d88b4e407fca4`.
The explicit external-source regressions above run separately; npm test does not
download a kernel or silently substitute fixture bodies for the external source.
`npm run check` returns0 with the existing optional cnpm recommendation and Node
http_parser deprecation warnings; those are not changed by this batch.

## Platform Acquisition Failure Fix (2026-10-18)

Source-only candidate `0002-g17-unwind-platform-power-on-failures.patch` repairs
separate, deterministic acquisition errors in the same g17 platform file:

- On negative pm_runtime_get_sync, return its still-acquired usage reference,
  unlock the Rockchip monitor and unwind clocks/newly acquired regulator enables.
- On partial regulator/clock enable failure, unwind earlier successful entries
  in reverse order. Do not overwrite an early clock error with a later success.
- Preserve an already-held platform regulator reference. Successful return0
  (already active) and return1 (reinitialization required) semantics remain.

The patch does not alter the OPP core, custom helper, delayed-work termination,
regulator disable-error semantics or the production loader. It does not fix the
OPP consumer mismatch reproduced above. No runtime builder applies either driver
patch, and no replacement module is packaged or loaded.

`test_g17_platform_power.py` compiles five actual original/patched functions with
strict warnings and ASan/UBSan. Twenty-seven scenarios per variant cover one/two
regulators/clocks, existing rail ownership, PM enabled/disabled/already active,
PM resume failure, first/second enable failure, retry and repeated power-on.
The original code reproduces the monitor-lock/PM-reference leak, partial enable
leaks and a false successful power-on after the first of two clocks fails.
Every patched acquisition failure returns to its pre-attempt ownership; retries
then succeed without duplicate references. This is54 executions per tree, not
hardware PM or successful teardown acceptance. The identical platform file in
the pinned reference produces identical function hashes/results. The first
harness compile flags unused original unwind functions; the fixture explicitly
references them without suppressing warnings or modifying source bodies.

Patch SHA256:
`6cb0f9771ac835b4b5a2242ec0eef4077cb6e1f27427576dcf3a95346d566931`.
Private source-test report `g17-platform-power-20261018.json`, SHA256
`7a44abc49c2af0c76be260318112a046d2c1c0148fd6f9723d5a0b55e20641fe`;
reference report SHA256
`396355ba3ef0b210cd1bee895a8d7d540ba02dbcb03bcdaabac5aa47831f3094`.
Both reports bind their controller, extraction helper, harness and function hashes.

### Real ARM64 Compile, Not A Loadable Module

`chromium/scripts/compile_g17_candidate.py` prepares a new private output under
`/srv/wpe-build/research/mali-g17`, copies only Bifrost, and applies both patches
in that copy. The original source/configuration is unchanged. It requires the
clean inventoried revision/config, rejects a build root within source, uses
six compile jobs and only one aggregate link, and never runs modpost or creates
a KO. Three actual CLI guard tests run in npm test without external kernel source.

Final compile `compile-only-21wnl_ww` completes against real kernel headers using
Clang18/LLD18 and the regenerated configuration. Receipt SHA256:
`d6737d6b16eb6806e4fe8449745fdd801f95d5b8a1adc6207b0e5d9166b54bbc`.
It binds tool binaries/versions, all copied source hashes, both patches,
controller, generated config and159 Kbuild command records. Its retained
AArch64 REL object has SHA256
`a9cdbca23778ab6a09da767ede96a920f1fff115d2ff0df3f5330a5679afaad4`.
Original/config/controller/patches revalidate unchanged at completion. The first
compile `compile-only-kw2_8gsd` is a separate prototype controller/receipt, not
retrospectively assigned the final controller's provenance.

This proves the whole Bifrost source compiles, not stock GCC10.3 ABI, resolved
kernel exports, a firmware build or a safe module. The only config is the
inventoried preparation config, not newly recovered running-kernel metadata.
No old Makefile is repaired in place, no SDK is replaced, and no binary is
copied to assets/staging/AMR/device. The private compile directories are about
25MiB each, not duplicate Chromium/WebKit trees. GPL/exception notices remain;
the license inventory identifies both isolated source candidates.

Read-only ADB discovery now finds the landscape ARM64 pen and an Android phone;
Y07 is offline. Only the landscape pen's architecture/config/process identity
is read. Neither device receives a module operation, installation or touch.
The existing-device-only runtime guard and all hardware/power/second-SKU
acceptance boundaries remain unchanged. Overall Chromium adaptation is open.

Full npm test passes in `g17-platform-power-npm-20261018.log`, SHA256
`d2efc99670d0cd6bb8080e72fcfca087a7b930601fe8d6593128d329570677f7`.
The external-source sanitizer executions and ARM64 compile above are separate
commands, not silently replaced by the three source-independent CLI guards.
`npm run check` returns0 with its existing optional cnpm/Node warnings.

For the next original-compiler comparison, the
[ARM HTTPS archive](https://developer.arm.com/-/media/Files/downloads/gnu-a/10.3-2021.07/binrel/gcc-arm-10.3-2021.07-x86_64-aarch64-none-linux-gnu.tar.xz)
is downloaded once to `/srv/wpe-build/downloads`, not home or the shared SDK.
Its116348148 bytes have SHA256
`1e33d53dea59c8de823bbdfe0798280bdcd138636c7060da9d77a97ded095a84`, matching
the checksum published in the
[Buildroot maintainer history](https://lists.buildroot.org/pipermail/buildroot/2023-July/355039.html).
Archive metadata has6211 entries and668924360 expanded regular-file bytes.
Private download receipt `gcc103-download-20261018.json` SHA256 is
`6cd7112762f255dc9a3e55c6cbdf81bdd053457d3839b1dc68cd1b3c640cf9aa`.
It is not extracted or used yet, and its OpenPGP signature is not independently
verified. No current receipt is edited to pretend the Clang compile used GCC.

The subsequent original-compiler reconstruction is now recorded separately in
`CHROMIUM_GPU_BUILD_REPRODUCTION.md`: the archive is independently staged, the
historical config is reproduced byte-for-byte and the old module's function
code/direct relocations match. That stronger source evidence does not accept
its known power faults or authorize restoring module autoload before repair.

The next source-only ownership candidate and its failure/concurrency checks are
recorded in `CHROMIUM_GPU_OPP_REFERENCE_STATUS.md`. It does not authorize driver
deployment: queued power-off, monitor and initialization cleanup remain gates.
