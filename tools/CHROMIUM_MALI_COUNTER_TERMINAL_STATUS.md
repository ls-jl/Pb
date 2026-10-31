# Failed Reset Counter Lease Return

2026-10-28. Patch0028 adds a counter-only terminal lease return to the guarded
JM reset path. Source tests and an actual AArch64 aggregate pass. This is **not**
complete fatal-reset/context/fence/PM/module recovery or permission to load the
candidate. The verified stock runtime, AMR and source kit remain unchanged.

## Problem And Contract

The reset owner can finish its counter-disable worker after physical GPU stop
and IRQ/MMU drain, yet still retain its disable reference permanently. Calling
normal `enable()` is not a valid fix: a final enable may restart the backend.
The old normal counter-owner method deliberately rejects a failed GPU; that
guard remains intact. A baseline actual-method test reproduces the outstanding
reference rather than removing that safety check.

The new `g17-counter-terminal` candidate inherits every ACK/PM/MMIO/context/ring
gate and adds these changes:

- The private counter context has a permanent `failed` latch. The new internal
  API holds accumulator/state locks, returns exactly one completed caller-owned
  disable and never enables or accesses the backend. It does not free a context,
  reset storage, another owner's reference or a module/power lease.
- Empty contexts keep their initial reference; foreign disables remain balanced.
  Duplicate terminal return is rejected, not used to decrement a second owner.
  Subsequent normal enables can return other references but cannot restart the
  backend. Atomic disable remains a software-only reference operation afterward.
- Acquisition and dumps return EIO. Backend initialization outside the locks is
  rechecked before publication; a late successful allocation is terminated and
  not handed to a client. Existing initialization errors retain their original
  cleanup/count semantics.
- `pen_mali_counter_release_failed()` requires FAILED, proven quiescence,
  powered-off state, no pending counter work and the reset's owned disable.
  It runs only on the serialized reset worker, without GPU/PM locks, and clears
  its owner flag only after the actual API succeeds.
- Quiesce calls it only after the counter worker's real completion-signaller
  join and before waking/cancelling contexts. Stop, abort, join or API failure
  keeps the remaining ownership and blocks retirement as before.

The latch is internal to the module, not a new stock-kernel API or userspace
ioctl. Successful resets/normal behavior are unchanged. This does not return
all protected-mode/counter-adapter references or the reset's PM/module leases;
those remain explicit work, not silently cleared flags.

## Actual Implementation Tests

`test_g17_counter_terminal.py` executes extracted actual private declarations,
counter API and owner methods with pthread locks and explicit allocator/backend
boundaries. Twenty candidate cases pass under ASan/UBSan: healthy operation,
foreign/duplicate ownership, empty contexts, invalid gates/counts, acquisition,
late initialization, initialization errors, cached-dump rejection and terminal
atomic reference handling. Five expected-failure controls detect the old retained
disable and unsafe enable, missing publication check, early owner-flag clear
and missing dump gate. Allocator callbacks are spies, not full backend/IRQ tests.

`test_g17_counter_worker.py --counter-terminal` runs the actual reset worker and
quiesce functions in47 cases plus the old-worker negative control. Physical PM,
counter/context/ring boundaries are explicit spies. These tests require the
counter join before return and preserve the reset's module/PM/storage barriers.
Legacy eight counter-owner,43 worker and seven coupled ACK/drain cases also pass.

Full repository tests can include these source-dependent cases explicitly:

```sh
PEN_G17_SOURCE="$NON_ANDROID_KERNEL_SOURCE" npm test
```

Without that variable, generic CI does not imply the external-source cases ran.
The real-object test requires its own explicit candidate/control receipt paths.
Earlier harness type/macro compilation errors remain in the logs and are not
counted as driver behavior or successful negative controls.

## ARM64 Build And Source Binding

Build: `/srv/wpe-build/research/mali-g17/compile-only-xo86frlj`.
Target `g17-counter-terminal`, pinned GCC10.3.1, six build jobs; no unchanged
helper, browser or kernel Image is rebuilt. Aggregate SHA256:
`c460caf4463b42370f6a4d1074d82612808a9fe6c19b259374cba77ac7ec0a96`.
Receipt SHA256:
`6d9c9acbc4425e4c56b1184b55376d2983052af29c205729bd0638ee54c7d014`.
Source/controller/patch/compiler postchecks pass. Undefined imports are identical
to the previous ACK aggregate; no missing built-in OPP export is introduced.

`verify_g17_mmio_object.py --counter-terminal` checks actual calls and ordering
from physical/IRQ/MMU drain through join to terminal return. Seven ELF controls
reject an old target, removed return/API/lock calls, return-before-join and hash
mismatch. Mutation copies stay private and are never loadable/promoted inputs.
This is machine-code edge/order evidence, not executed hardware/control-flow
proof or a full absence-of-MMIO theorem.

`counter-terminal-source-object-binding-20261028.json` under
`/srv/wpe-build/chromium-pen/logs/` compares tested actual method/declaration bytes
with the real compilation tree and binds source, worker and object reports.
SHA256 `3e0159b23067ea6b4db18501d7a55ff20963e547cc7facf2539e33686d6d6051`.
The other logs use the same `counter-terminal-*20261028` prefix.

`PEN_G17_SOURCE` is explicitly set for the final full `npm test`; it exits0
with `check_repo: all checks passed` in `counter-terminal-final-npm-20261028.log`.
`npm run check` exits0 with the existing cnpm advisory. The final audit additionally
rehashes all386 original driver inputs and current patch/overlay inputs, and
confirms no KO exists in the candidate module tree. Audit SHA256:
`fcb83a71e97fd0f0d19a6d19ae67a4b304b89ae94998fb51d2cdaaacceed6e14`;
file `counter-terminal-final-audit-20261028.json` in the same log directory.
Read-only device observations retain Y02 MiniApp218/boot/taint4096 with no owned
process/module, and Y07 MiniApp273/boot/taint0 with its original suspended Mali.
Orange is offline. No new driver/browser device acceptance is claimed.

## Remaining Work And Delivery Boundary

The actual reset PM active lease, module pin, failed storage waiters, closing
contexts, counter adapters/protected-mode references and complete DMA/fence/job
drain must be coordinated before terminal device/module return. Physical-off or
returning this one reference does not prove those conditions. Source and build
receipts deliberately keep loading/hardware/global-recovery approval false.

No candidate KO is linked, installed or loaded here. No device system, WPE,
MiniApp data or runtime byte is changed. The previous matching-source archive
still matches its original verified modules; it does not cover this new source
candidate. Preserve it and publish a newly matched kit only after a later binary
is validated. Patch0028 and overlays retain GPL notices and are source changes,
not public-release approval. Continue full GPU/browser/media adaptation rather
than repeating this unchanged counter-only compile as complete recovery.
