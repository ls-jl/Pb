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
