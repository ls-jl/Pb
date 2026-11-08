# g29 native allocator ownership: development checkpoint

## 2026-11-09 Orange Admission Correction

This section supersedes the historical Y02-only allocator admission and g13
default statements below for the current development branch; it is not a public
release or an all-device performance qualification.

The stock GPU owner already admitted Orange's exact stock boot, but the separate
heap gate still hard-coded Y02. Orange therefore returned
`heap-unmeasured-board` before loading the allocator or GPU. The runtime now uses
an explicit board/boot allocator table for both measured stock-owner devices.
The table is source-bound into assembly and the runtime manifest. Its board/boot
set must exactly match the stock GPU table: adding a GPU target without an
explicit allocator policy fails construction instead of silently shipping an
unusable GPU configuration. A system-only (`owned=false`) policy never allows
loading the custom allocator. Unknown boots and cross-board boot pairs remain
rejected. A real pre-existing firmware heap remains preferred and unowned;
regular files and symlinks do not count as native heaps.

Only Orange was operated in this batch. Read-only export/layout checks and the
pinned allocator's real CPU/FD/VMA plus DRM import/export self-tests passed on
its stock boot. Unload was refused while each held reference remained, then
succeeded normally at zero references and charge. No plane was committed by
that component test. Neither kernel sources nor KO bytes were changed.

The fresh ordinary development package reused engine `90e8a18214cc...`, rebuilt
native ownership/metadata, and passed current-source launch, ARM64 ABI, runtime
dependency and license validation. It was installed preserving the existing
test app's data. Physical launcher presentation reported `gpu`, not CPU
fallback; configured-seat address editing and normal Home cleanup passed.

In a separate ordinary-browser local WebGL2 test, the actual renderer was
`ANGLE (ARM, Mali-G52, OpenGL ES 3.2)`. The expected pixel was exactly
`[51,153,230,255]`, with no GL error. Mali mappings were confined to GPU and
Weston. The nested observer verified both allocator and GPU ownership while
active and terminal `complete` state on exit; original module/platform/heap
state returned, kernel-log continuity held and no new fault was detected.
This short correctness test is not a game-FPS, tearing or long-run acceptance.
An initial screenshot attempt used a dumb-buffer-only helper on GBM and failed;
that UI capture failure did not invalidate the separately recorded GPU/WebGL
and ownership results. A CPU-synchronized PRIME read was then used solely to
identify and close the added test tab, not as leased scanout/timing evidence.
After cleanup, all 11 original logical tabs, URLs, titles, order and active
selection matched the pre-install database. The install actor separately proved
byte-identical data preservation. Temporary device helpers/backups were retired,
the MiniApp identity remained unchanged and no test browser was left running.

Targeted regression results: 12 allocator input tests including the real pinned
candidate, 5 nested-observer tests, 11 native GPU-owner tests, 22 allocator-owner
scenarios and 6 supervisor tests. Native owner scenarios use ASan/UBSan. Tests
include omitted/duplicate/mismatched policies, unknown firmware, native heap
preference, fake nodes and source/manifest tampering. No full release matrix was
run. Y02 behavior has source coverage but was not re-tested on hardware; Y07 and
other connected devices were not operated.

Private evidence: `/srv/chromium-build/chromium-pen/acceptance/orange-g29-20261109/`.
The package SHA256 is
`b6243e8ea57eea43ddb7505c73d5d8c3519ddc875fa3ebbed35380f064718d2b`.
There was no version bump, engine rebuild, kernel/boot/DT/system-library write,
release, main merge or push. Public-release gates remain unchanged.

## Scope

This checkpoint adds native ownership of the removable `pen_system_heap`
allocator required by the measured Y02 g29 experiment. It reuses the bounded
resource coordinator, leaving the normal three-module GPU ownership interface
unchanged. Admission requires the pinned board, boot identity, module hash and
build note, plus explicit bounded experimental launch settings.

The owner journals before mutation, pins the allocator device while active, and
checks device/module identity, references and allocated bytes before removal.
Busy or ambiguous resources are retained, never forcibly unloaded. GPU modules
must return successfully before allocator cleanup begins. No kernel, boot image,
device tree or system library is written.

## Verification And Limits

- The actual allocator adapter and coordinator have 13 host fault scenarios
  under ASan/UBSan, with redirected kernel interfaces and fake module syscalls.
  These tests never load or unload a host kernel module.
- The existing native GPU owner suite has ten tests. Run the suites against the
  staged source snapshot as well as the development working tree.
- An earlier development snapshot cross-compiled for AArch64 and passed ABI
  checks. A subsequent profile-header change requires a fresh source-bound
  build; that earlier binary is not acceptance evidence for this checkpoint.
- This checkpoint is not a qualified runtime, AMR or hardware acceptance.
  Runtime staging, manifest validation and supervisor startup integration are
  unfinished. The allocator path must remain unavailable in ordinary packages
  until those gates are implemented and verified.
- The g13 default remains unchanged. Local g29 improvements do not establish the
  real-game FPS, latency or same-state memory promotion requirements.

## Remaining Work

1. Bind the reviewed allocator receipt, source delivery and licensing to an
   explicit experimental assembly descriptor. Reject unexpected extra modules.
2. Wire supervisor admission to native allocator ownership without bypassing
   ordinary runtime or public-release checks.
3. Test invalid descriptors, unmarked payloads, cleanup failures and diagnostic
   owner conflicts; rebuild the helper and source-bound trial package.
4. Verify the new ownership lifecycle on Y02 only, restore the ordinary package,
   and record independent device evidence before any driver promotion.

Keep unrelated migration changes and unfinished assembly work outside this
checkpoint. No release, push or installation is implied by the source commit.

## Focused Admission Checkpoint

The next source checkpoint binds the reviewed compile receipt, module ELF hash
and build note, exact allocator sources and the original kernel license texts.
It adds an independent staging/verification module, keeping ordinary runtime
admission closed to unmarked allocator files. The stock GPU inventory can admit
exactly this additional module only after its complete experimental descriptor
has passed; other extra modules still fail. Fault-owner and ordinary sessions
cannot use the allocator marker.

Verification for the development working tree:

- Eight allocator input/admission tests pass, including the real reviewed
  compile receipt and ELF, ten staged payloads, source and permission checks,
  malformed manifests, modified/linked inputs and rejection without resealing.
- The allocator adapter now has nineteen scenarios under ASan/UBSan, adding
  real entry-point rejection for incorrect policy/protocol/marker, missing
  diagnostics, excessive timeout and the wrong GPU launch mode.
- The existing ten native GPU owner tests pass. The shared native session
  predicate is also exercised under ASan/UBSan.
- Three complete supervisor/owner startup tests pass under ASan/UBSan. A
  test-only syscall wrapper makes heap absence deterministic; no kernel module
  is loaded and no display plane is touched. The positive case reaches the
  real owner's host architecture rejection, receives `cpu-unavailable`, and
  proves clean shutdown instead of treating CPU fallback as a g29 measurement.
- The current development owner cross-build is AArch64 and passes the
  `GLIBC <= 2.36 / GLIBCXX <= 3.4.29` check. Dependency closure is not certified
  by that component-only check. Its ELF SHA256 is
  `0ebb5f9b60dc3e1ab8afa934bd017aff5c21930840535ab432be9ee486a11efb`.

Working-tree assembly now has an explicit `--native-system-heap BUILD_DIR`
input, and supervisor routing distinguishes native ownership from the older
externally supplied heap path. These integration changes overlap earlier,
uncommitted build/migration work; the independently committed admission core
does not by itself deliver that complete integration. Commit boundaries must
not be mistaken for a qualified package. The source-only core checkpoint is
tested separately from its index export before committing.

No new runtime or AMR has been assembled or installed for this checkpoint.
Fresh GPU helper receipts, complete runtime/source-bound package validation,
Y02 native loading/unloading, ordinary-package restoration, and valid matched
real-game performance/memory windows remain pending. g13 stays the ordinary
default; the performance goal is not achieved.

## First Integrated Y02 Trial

Fresh g13 and native-allocator g29 runtimes passed patch/overlay, ARM64 ABI,
dependency-closure and source-bound package checks, using the unchanged
`741085d156f1...` engine. Ordinary restoration was prepared before device
mutation. No other device was operated.

The g29 attempt failed **before browser creation**, so it produced no valid
performance window. It did expose real lifecycle differences absent from the
earlier host fixture:

- Firmware changes the owned heap node to `root:root 0660`. The owner required
  0600, failed its probe and then refused removal for the same reason. The
  retained journal identified the exact loaded allocator; GPU modules never
  entered the active set.
- After a proven zero-reference, zero-charge ordinary unload, devtmpfs also
  removed the empty `/dev/dma_heap` parent. Treating that absence as a removal
  failure would likewise prevent a successful completion receipt.

The trial's module was recovered with ordinary `rmmod`, after checking its
retained owner session, boot, module inode, build note, zero references/charge,
and absence of consumers. No forced unload, permission change or journal rewrite
was used. The failed isolated evidence was exported, only that trial's data and
helpers were retired, and the original user-data hashes matched. Boot identity
and taint stayed unchanged. This recovery is not full kernel fault-continuity
or driver/performance acceptance.

The source fix accepts only 0600 or the measured root-group 0660 mode; it now
also compares node UID/GID as part of identity. World-accessible modes and group
changes still reject removal. A parent already retired by devtmpfs is accepted
only as absent; a remaining parent must still match the recorded inode before
an ordinary empty-directory removal.

Four additional actual-adapter scenarios cover hotplug mode transition,
devtmpfs parent removal, world-writable mode and group change. Three regressions
were reproduced against the preceding implementation; all 23 scenarios pass
under ASan/UBSan after the fix. The private trial actor now refuses to replace
an installed recovery package while any owned module remains, and preserves
startup evidence even when no first-frame session was established.

Detailed private build/trial/recovery evidence is under
`/srv/chromium-build/chromium-pen/acceptance/poki-native-owner-20261108/`.
The corrected source still needs its fresh native-owner trial and matched
real-game performance/memory windows. g13 remains the default.

## Corrected Integrated Y02 Result

The corrected, source-bound v3 cohort passed its short native-owner trial on
Y02. No external heap-loading actor was used. Native supervision created and
owned the allocator, then the three GPU modules, and presented the real browser.
The recorded renderer was ARM Mali-G52 g29p1 through ANGLE; Mali mappings were
limited to GPU and Weston processes, with the conservative sync preset verified.

The deterministic mixed WebGL/Canvas workload is capped at 30 updates/s. It ran
for 20.003 seconds, with these **local fixture**, not game, observations:

| Observation | Result |
| --- | --- |
| JavaScript updates | 30.046/s |
| JavaScript interval P95 | 33.700 ms |
| Completed KMS commits | 576 over 19.194 s |
| KMS commit rate | 30.009/s |
| KMS interval P95 / P99 | 33.694 / 50.359 ms |
| Post-window WebGL known-pixel error | 0 |

This does not provide matched real-game or total-memory acceptance. In
particular, the observed allocator charge (4,284,416 bytes at initial readiness)
is not Chromium total PSS, peak memory, or all GPU allocation.

On Home exit, both ownership journals reached `complete`, no owned module or
heap node/parent remained, the owned plane was disabled, and consumer processes
and the CDP forward were gone. The combined GPU/heap observer proved resource
identity restoration, continuous kernel-log coverage with no new faults, and
unchanged boot/taint. Original user-data hashes matched. A current-source ordinary
g13 package was restored and Y02 was verified asleep; other devices were untouched.

The source-only checkpoint and the integrated working-tree artifact remain
distinct: the full frozen source inventory, compiler/dependency bindings and
package qualification are in the private `build-inputs-v3.json` evidence. The
scoped commits do not claim to capture every earlier uncommitted build/migration
change in this repository.

Evidence under the private acceptance root:

- `native-trial-result-v3.json`, SHA256
  `58b588352603868cb731461dbb82f0e1716d4cad78b51236e121d9b869e80e22`.
- `build-inputs-v3.json`, SHA256
  `3b58936a174d533e10c5d65302ef885525ed59f4e4a72806284e11b9a662bd7e`.
- `packages-v3/ordinary/miniapp-x4bqwe54/8001779591038450.1_0_7.amr`, SHA256
  `682fce41a0325a5aeab13b8fed8e90bd1120849f0248b7d207743585c51f4195`.
- `packages-v3/g13/miniapp-dq9lsool/8001779591038450.1_0_7.amr`, SHA256
  `5041b4b843575d188f510380e6acfcf859d6f003df9db8183e91414b723c1bc8`.
- `packages-v3/g29/miniapp-92g0dylw/8001779591038450.1_0_7.amr`, SHA256
  `3bf065960a6ae4bdcc57b8fa5eb5aa8e7a5cc5affe5f1386e99e571dfc09507b`.

The allocator's preferred sources are now delivered as a deterministic
`SOURCE.tar.gz`, preserving all five original filenames and bytes, alongside
unaltered kernel license texts and the compile receipt. Nine input/admission
tests pass, including archive reproduction, and the global runtime ban on loose
SDK/development files was not relaxed.

Next use these qualified v3 g13/g29 envelopes for actual game sampling, not the
retired external-lease envelopes. Test/controller-only changes do not require
another engine rebuild; production edits still require fresh qualification.
Remaining work is valid matched gameplay windows, memory comparison, physical
input correlation and the original promotion thresholds. No driver default,
main merge, push or release was performed.
