# g29 native allocator ownership: development checkpoint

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
