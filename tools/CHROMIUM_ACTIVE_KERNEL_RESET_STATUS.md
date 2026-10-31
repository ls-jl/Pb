# Active Browser Normal GPU Reset

2026-10-30, parent `2516b5b`. Orange and Y02 pass the bounded **normal
kernel-reset with retained browser/Weston/WebGL context** case below. This is
not kernel-fatal recovery, system suspend, media, endurance, performance or
public-release acceptance. The active overall GPU goal remains incomplete.

## Implementation And Scope

`tools/diagnostics/pen_gpu_reset_control.c` is a separate control-only actor,
not an EGL client or module owner. It creates one ioctl-only Mali monitor
context using the original pinned JM UAPI, establishes its disjoint baseline
after setup, writes the normal debugfs reset endpoint exactly once and closes
its own context. It never retries a failed/short/interrupted request, unloads a
module, kills a consumer or clears a fault. It links only libc. Its bounded
userspace loop cannot bound a blocking kernel syscall; a timeout is not an ACK.

`native_gpu_reset_control.py` validates the normal source kit, extracts its
unmodified UAPI from the pinned upstream Git revision, builds the actor and
binds source, builder, headers, module pins, ABI inspector and ELF in a manifest.
The actor rechecks current owner/session/boot/module identities and normal
interface before writing. The parent admits only measured Orange/Y02 and the
normal cohort; diagnostic fault interfaces remain a separate admission problem.

`miniapp_rotation_trial.py --gpu-kernel-reset-actions --kernel-reset-tool ...`
uses fresh app8450, local fixtures and native supervision. The new actual
checker requires three synchronous successful requests, same owner/session and
Browser/GPU/Weston PID births, one unchanged WebGL context/program, continued
post-reset RAF draws, fresh GPU readback, fresh retained DRM pixels, trusted
input and usable settings. Each phase needs ten additional frames after its
first post-reset observation, followed by another RAF-bound readback. Reload,
context replacement, CPU fallback and stale observations cannot satisfy it.

Disjoint changes also include context/job events. The checker requires a
monotonic change of at least two, not exactly two, and never treats it alone as
proof of physical retirement. Successful reset, new pixels and eventual normal
owner release are separate evidence. The current test does not qualify fatal
retirement or every possible active-job failure.

One worker implemented and tested the actor; another independently audited the
normal/diagnostic reset boundaries. A worker then repaired the guard, with a
separate read-only review. Only the parent operated either device.

## Real Failure And Guard Repair

The first Orange run reached all three post-reset phases and trusted input but
failed cleanup verification: its snapshot changed from taint0 to4096. The
normal GPL modules have no `intree` metadata, so the pinned kernel sets sticky
bit12 (`TAINT_OOT_MODULE`). Module unloading does not clear that latch. This is
not bit13 (unsigned module) or bit9 (WARN).

The native observer incorrectly required the entire taint value to return
byte-for-byte. It now permits **only newly added bit12**, only after that guard
has verified the actual owned normal cohort. All other new bits, cleared bits,
malformed values, resource differences, stale terminal identities, kernel fault
messages and lost kernel-log continuity still fail. Raw before/after values
and the exact permitted bits remain in the receipt. No taint is cleared.

The runner also used to leave a success-labelled receipt when cleanup raised.
`finalize_trial_receipt()` now persists overall `failed`, retains the component
outcome separately and propagates the exception. Success requires both native
resource verification and complete test-environment restoration.

The original failed receipt is unchanged:
`normal-orange-active-kernel-reset-20261030-a/receipt.json`, SHA256
`27be767549c86fa062a453b0b990f45e869744e1d18a482c79145a50012aa7f3`.
Its separate `late-cleanup.json` verifies owned resource return and removal of
the fresh test app/directory, but explicitly does not recover lost historical
kernel-log proof or promote that original run to a completed pass. Both final
runs below were executed with the repaired observer.

## Actual Device Results

| Evidence | Orange | Y02 |
| --- | --- | --- |
| Serial | `MEB0400008900794` | `MEA2300009007113` |
| Boot | `414fcdfb-9beb-47b1-bbd0-3f6e3d5b3a0c` | `93a6d3fb-aeb5-46c2-bd8b-c1fbf63b8d3a` |
| MiniApp | PID1903/birth1310, unchanged | PID218/birth85, unchanged |
| Native panel/content | 960x266 / 960x222 | 936x280 / 936x236 |
| Browser / GPU / Weston | 1487 / 1557 / 1461, identities retained | 833 / 906 / 793, identities retained |
| Three disjoint observations | 4->6, 7->9, 10->12 | 4->10, 11->13, 14->16 |
| Continued RAF frame count | 259->1605 | 240->1344 |
| WebGL builds/lost/restored | 1 / 0 / 0 | 1 / 0 / 0 |
| Actual renderer | ANGLE ARM Mali-G52 | ANGLE ARM Mali-G52 |
| Scope | Mali only in GPU and Weston | Mali only in GPU and Weston |
| Fresh scanout | Four phase colors, three points each | Four phase colors, three points each |
| Return | Orderly Home; complete/released native owner | Orderly Home; complete/released native owner |

Both return to their original module/node/platform/override/DT/rail state, retain
taint4096, preserve log continuity and add no matching kernel/GPU faults. Y02's
existing DT-created platform device is retained; Orange's temporary one is
removed. These distinct baselines must not be collapsed into a generic SKU.
All owned processes, helpers, forwarding, fresh app8450 and trial directories
are removed. WPE8449 and user data remain unchanged. Y07 is not tested or
modified. Startup-ready3.065s/2.970s are observations, not startup benchmarks.

Private receipt directories under `/srv/wpe-build/chromium-pen/logs/`:

- `normal-orange-active-kernel-reset-20261030-b/receipt.json`: SHA256
  `d0be357859cf21c3ba823fd2be179904b39a7924918ce5fdb2eb959b562ca1c7`.
- `normal-y02-active-kernel-reset-20261030-a/receipt.json`: SHA256
  `85a3dbe8bfadb94183f0c5c38a536a5a5bd8e7ad836b434ae522b211bbb303f9`.

Each binds its actual source/fixture/helper hashes and retained phase/settings
PNGs. Device-private logs and binary diagnostics are not committed or packaged.

## Artifact And Host Checks

No driver, engine, runtime or AMR bytes change. The reused normal AMR SHA256 is
`bd8e505d933440ad58798734d89013cb249fdc3a0d3c0cab20b3fcc2aafab43c`.
Normal source kit SHA256 is
`7d9bd58b01731a3337971e2cbfadca3445779b6769164ba56345101b65c5a4b5`;
upstream revision remains `acdf68dc443a7c9a68be769abc6cf4d85617f283`.
Existing GPLv2 source/patch/config and Mali authorization obligations are
unchanged; this actor's original code is MIT and uses the unchanged UAPI.

The source-bound actor build is
`/srv/wpe-build/chromium-pen/build/kernel-reset-control-20261030-c/`;
ELF SHA256 `9f6bf72d94cc2b75c872d6d25ee46762fc19ba397604f067ab541a6b4a2e96ac`.
It passes AArch64 and GLIBC<=2.36 checks, with libc as its sole DT_NEEDED.
This is not a claim of a new whole-runtime dependency build.

Host coverage executes the actual actor C with explicit syscall boundaries
under ASan/UBSan, the actual injected fixture JS, the actual browser checker,
RPC/build validation and the real native guard/finalizer. Negative cases
include failed/short reset, close error, stale identity/counter/frame/ACK,
software fallback, missing pixels, premature progress, unexpected taint and
failed cleanup. Device IO and GPU calls in these tests are explicit fixtures,
not hardware acceptance. One progress-negative test failed the earlier checker
before the post-phase anchor/fresh-witness fix; the final focused suite has
28 passing tests. After all implementation sources freeze, full `npm test`
exits0, including the applicable ASan/UBSan, native guard/checker, ABI/runtime,
license, manifest and patch/overlay checks. `PEN_MPP_SOURCE` points at the pinned
local non-Android tree; other optional source suites keep their explicit skips.
This does not create whole-engine sanitizer or additional hardware acceptance.
`npm run check` exits0 with the existing cnpm installation advisory.

Final private host logs under `/srv/wpe-build/chromium-pen/logs/`:

- `active-kernel-reset-final-npm-20261030-b.log`: SHA256
  `fa35f659b08d78f0fb30e896cd726881dfd40167476dfb376ee7766088f1a0e6`.
- `active-kernel-reset-final-check-20261030-b.log`: SHA256
  `4a25da61f6b05a55a39c6c45e0cbb65fdf9fc8dc2147a56efb1f350173ac13c5`.
- `active-kernel-reset-guard-final-20261030-b.log`: SHA256
  `f918d73ee128ab1211d4885a887b000d8eab1c7f2cca34ca26022e4ca215b763`.
- `normal-reset-actor-host-20261030-a.log`: SHA256
  `2690eefb4e96283f8ddcced4e41590bdc766b6a11a3ee2f8c72b0da3384a1ce7`.

All parent test/build sessions are reaped and workers closed. Post-test browser
and owned-module censuses are empty on both targets; forwarding is empty and
the original MiniApp PID/boot identities remain. No driver is left loaded for
this test and no normal reboot was needed.

## Next Required Work

The next gate is separately source-bound diagnostic **browser** admission and
controlled fatal recovery, not repeating this passing normal-reset test. Keep
normal and diagnostic manifests/cohorts distinct. Also outstanding are active
browser/context suspend-resume, sustained/matched performance, repeated fault
and ownership return, and final source/licensing/release checks. Do not mark
the Orange/Y02 GPU goal complete from these finite normal-reset results.

The independent next-gate audit identifies the following concrete boundaries;
these changes are **not implemented or hardware-qualified by this batch**:

1. Keep `gpu_owner_inputs.verify_runtime()` normal-only. Add an explicit
   diagnostic verifier using `DIAGNOSTIC_POLICY`, diagnostic module/source pins
   and the separately built owner. Manifest text alone must not opt into it.
2. Thread that explicit selection through `runtime_policy.py`,
   `verify_runtime.py`, `assemble_runtime.py` and `build_miniapp.py`, including
   cache identity, negative tests, finite deadline, fresh8450 and no WPE import.
   Ordinary/public invocations must keep rejecting diagnostics and mixed pins.
3. Reuse the matched diagnostic owner only after current-input validation:
   `owner-4tggzzv7`, ELF SHA256
   `f1b298be65bc1c9ff920985645c01cde6543994274799dcdd4bae0512083f6d5`.
   Preserve its source kit's original diagnostic/unpackaged designation; do not
   relabel an immutable source manifest to make packaging pass.
4. Use a separate fault actor/checker, not a broadened normal-reset tool. First
   qualify fatal shutdown: one consumed injection, expected EIO and the actual
   diagnostic state, then real Browser/Weston closure. Supervisor `stop` versus
   `retain`, matching owner exit/release ACK and baseline return remain required.
5. Only after complete release may a fresh-generation recovery trial start.
   A timed-out close, retained owner, reboot or replacement page is not retained
   browser recovery. Orange GPU-child-loss, active-context PM and endurance also
   retain their own per-device acceptance boundaries.
