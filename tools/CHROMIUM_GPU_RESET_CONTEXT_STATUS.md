# Retained EGL Context Across Normal Mali Resets

2026-10-29, parent `352770d`. This follows the
[idle bound-driver deep-sleep cases](CHROMIUM_GPU_DEEP_SLEEP_STATUS.md).
It exercises the current stock-admitted reset-retired Mali cohort; no driver,
kernel, Chromium, Weston, native owner or AMR is rebuilt/replaced.

## Real Interface And Lifetime Boundary

The matched driver already exposes `/sys/kernel/debug/mali0/reset`. Writing1
uses the real `trigger_reset()` and the patched JM
`kbase_reset_gpu_wait_result()`. The latter reports a terminal error separately
from retirement; an error is not permission to release unknown DMA owners.
The diagnostic requires the actual native owner PID/birth, boot, module inode
and unique platform override. It checks regular-file ownership/mode and the
debugfs filesystem before one synchronous write, without retrying a short/error
write. Y07's system-owned driver is explicitly refused.

The test creates exactly one offscreen EGL context, one linked program and one
vertex buffer. It draws/reads an initial frame, performs three reset requests,
then draws a different known color after each. It never recreates/rebinds the
context or recreates the program/buffer between resets. Public Mali UAPI
`DISJOINT_QUERY` is read through a duplicated FD belonging to this process's
existing Mali context; no foreign FD or guessed kernel structure is accessed.

The two unmodified UAPI headers are extracted from the matching source kit's
fixed upstream Git snapshot, revision
`acdf68dc443a7c9a68be769abc6cf4d85617f283`, with original notices retained.
The JM configuration is explicit (`MALI_USE_CSF=0`); ioctl values are not
hand-written. Source, headers, compile command, diagnostic ELF and ABI result
are recorded per trial. The tool stays outside production packages.

Reset return alone is insufficient: disjoint counters must advance, each new
pixel must match its round, owner identity must remain ready, and system PM may
not overlap. System/debugfs/DRM state is not changed to force success. The tool
does not request KMS commits, change quirks/timeouts or cut clocks/voltage.

On an error no further GL draw/cleanup commands are issued; `_exit` exercises
real kernel file/context closure. A blocked close remains live, not timed out
into success. The detached diagnostic shell waits for actual child exit before
publishing status; only afterward may the native owner attempt its normal
ownership-checked reverse removal. Unknown references still prevent release.

## Actual Device Results

Evidence root: `/srv/wpe-build/chromium-pen/logs/`.

| Explicit serial | Receipt directory | Result |
| --- | --- | --- |
| Orange `MEB0400008900794` | `native-reset-context-orange-20261029-a` | Three synchronous reset returns, same-context pixels and owned removal pass; restored. |
| Y02 `MEA2300009007113` | `native-reset-context-y02-20261029-a` | Independent three-reset/same-context/owned-return case passes; restored. |
| Y07 `7G12000010905426` | No reset invocation | Stock driver and occupied app are preserved. This diagnostic refuses borrowed drivers. |

Final controlled-environment cases are
`native-reset-context-orange-20261029-c` and
`native-reset-context-y02-20261029-b`. Each also passes all three rounds and
owned return. The GPU client explicitly clears inherited environment, with
HOME/TMP inside its private work directory; compiler/linker paths, hashes and
version are bound. The earlier `-a` results remain their original observations,
not retroactively relabeled environment-isolation acceptance. No outside cache
is removed without ownership evidence.

Orange's intermediate `-b` attempt fails at compilation before device IO:
Clang18 rejects an absolute `-fuse-ld` path under `-Werror`. The final controller
uses supported `--ld-path`, without suppressing the warning. Its failed build
log is retained separately. The final ELF is byte-identical to both earlier
successful tools:
`1be072c5e58b9ec25732eb77b5dd52704f515d8b45214bf6b876405073b99b38`.

Final receipt SHA256 values:

- Orange: `fec34c0d2fab27377f640cc6ec55978f02da455fe3b672cd07454ef638bf588e`.
- Y02: `b98e057301ef1d5f888054e46bf7e39523262463cedc34235d240ebe83fcc0c9`.

Both native results record one created context/program, child exit0, and
disjoint transitions `2->4`, `4->6`, `6->8`. Post-reset RGBA values are exactly
`64,96,176,255`, `96,128,160,255` and `128,160,144,255` respectively. Different
frames exclude accepting a single old readback as recovery. The same native
owner stays ready throughout; afterward complete/released ACKs and original
module/node/platform/shared-rail states are required. MiniApp PID/birth and
boot identity remain unchanged, with no recognized new kernel/GPU fault.

The driver starts with quick-reset logging suppressed, so an absent `Reset
complete` line is not used as failure/success. The fixed source/ELF reset path,
synchronous return, disjoint transitions and subsequent real shader output form
the combined evidence. A disjoint counter alone is not a physical-reset proof.

## Source Checks And Reuse

Shared diagnostic `read`, PID-birth, identity guard and atomic publisher move
from the PM tool to `gpu_bound_identity.h`. A frozen-baseline body comparison
against `352770d` proves the four bodies unchanged; the real PM IO tests still
run under ASan/UBSan. This is not a new production supervision abstraction.

The actual reset sequence runs under ASan/UBSan with its hardware IO boundary
replaced. It rejects missing admission, failed reset, unchanged counters and
bad pixels, and issues no later draw following an error. Evidence fixtures
reject recreated contexts/programs, incomplete rounds, stale pixels and forged
status types. The CLI refuses Y07/borrowed reset before payload/device IO.

## Repository Checks And Final Census

The complete `npm test` and `npm run check` both return0. Final logs under the
evidence root are `native-reset-context-npm-20261029-b.log` (SHA256
`353259838c393fba578e5feddf311d01aeaaf140b399e5da58c7fe2a4e9756d4`) and
`native-reset-context-check-20261029-b.log` (SHA256
`aa55862092a4e94cb084947f1a4e26b0f492bc8f8102cffa63ad56eefb1ce1b3`).
Both previously running check sessions have been reaped, not restarted.

A subsequent explicit-serial read-only census finds no named Chromium, Weston,
WPE or reset/owner diagnostic processes and no remaining trial directories on
any of the three pens. Orange/Y02 have no candidate modules or Mali node;
Y07 retains its stock node with runtime status `suspended`. All three boot
identities match the completed trials. This census does not add fault-recovery
or browser acceptance.

## Remaining Scope

These are successful resets with live context/resources but **no intentionally
in-flight workload**: each draw is completed before the reset. They are not
GPU fault injection, failed-reset retirement, DMA cancellation, Chromium/Viz
recovery, decoder/video recovery, endurance or public-release acceptance.
`fatal_recovery_accepted` and `browser_accepted` explicitly stay false.

The existing debugfs endpoint can observe a failed reset result but does not
publish failed-but-retired ownership. Bounded fatal validation still needs a
source-bound diagnostic gate/status, not private-pointer casts, forcing clocks,
global allocator failure or pretending that killing a userspace process is a
kernel-fatal event. Preserve the working production cohort while qualifying
that separate diagnostic/fault path and its matching GPL sources.
