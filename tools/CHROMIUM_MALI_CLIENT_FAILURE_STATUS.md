# Mali Client Failure Versus Provider Uncertainty

## Scope

2026-10-28, based on `440f72c`. Continue GPU-primary Chromium on the stock
non-Android kernel. No boot, persistent DT, installed engine or user data changes.
The reference remains
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`
at `acdf68dc443a7c9a68be769abc6cf4d85617f283`.

The former reset-failure path called `pen_gpu_domain_abort()`. That API correctly
quarantines an indeterminate provider/PM operation, but a GPU-only failure does
not itself prove that this independent owner's regulator or clock operation
failed. False quarantine retained even physically stopped, otherwise known
resources. Conversely, after separating these cases, a failed fatal-path RPM
suspend must explicitly restore quarantine; returning its error alone is unsafe.

## Implementation

- Add the GPL export `pen_gpu_domain_fail_client()`. It seals normal transitions
  and preserves the first known GPU-client error without touching providers or
  marking their handles unknown. It cannot forgive an existing provider error.
- Reject prepare, activation, frequency and constraint changes on any latched
  error. The Mali status reader also honors a negative error with known state.
- Returning a failed client's active clock references, voltage vote and enable
  still requires the existing physical PMU off/ACK/idle proof. The error remains
  latched after successful off; a failed device never becomes usable again.
- Keep `pen_gpu_domain_abort()` unchanged for provider/external-PM uncertainty.
  Vote/disable/readback errors still quarantine the owner. Fatal RPM suspend
  failure now calls that API before returning. Later physical-off readback is
  not permission to forgive an indeterminate provider operation.
- Explicit target `g17-client-error` inherits all privileged/context/fence/counter
  patches and selects the new reset-abort route. The implementation remains in
  project-owned overlays/helper sources, not another kernel-source mirror.

## Source And Native Evidence

`test_gpu_client_failure.py` runs the actual Mali PM/domain/supply/policy stack
with ASan/UBSan; only kernel RPM/regulator/clock/PMU boundaries are fixtures.
Twelve candidate cases pass, including direct error propagation, physical-on or
unstable refusal, provider failure before/after GPU failure, failed release, and
fatal RPM failure. The original route reproduces false quarantine. Nine source
mutations fail the intended assertions, including ignored RPM failure and
ignored known-state error. The initially missed fatal-RPM case has a separate
failed control log, not a rewritten success.

Pinned GCC10.3 builds, six workers:

```text
Mali aggregate: /srv/wpe-build/research/mali-g17/compile-only-0lu8h7jh
object SHA256  2aac0f83a1612eb6282db7007397230b64fce8266a0e2334002f5ee50ef81b74
receipt SHA256 5bd2771e838a9b37255d72f2aca1b2f312c2b75c397f3c9b086d7eee78c96274

Power helper: /srv/wpe-build/research/mali-g17/helper-module-31umutnm
KO SHA256      ba2f042b7a63ff06381dfb778766d34e1ea7aba81d86e63570bb48de3f2bd5e4
receipt SHA256 9f311c3d38522f116d1db93383c25a51b0b748addc9c6637014eff46df7deefb
```

Both builds finish with source/controller/toolchain checks true. The helper has
no new core imports compared with the previously admitted helper. Its reference
symvers is a build input, not genuine stock CRC metadata or general ABI proof.

`test_g17_client_failure_object.py` checks real ARM64 calls and inherited gates;
seven negative controls reject wrong/missing classification and removed real
PM aborts. `test_gpu_client_failure_helper.py` binds helper exports and its
mutex-only external call body to the exercised source and build receipt. The old
helper and three helper mutations are rejected. Both measured Orange/Y02 export inventories and
the stock module scaffold pass. These checks do not establish whole-driver DMA
or physical fault recovery.

Private evidence is under `/srv/wpe-build/chromium-pen/logs/client-failure-*`.
The stable final-source `PEN_G17_SOURCE=<reference> npm test` run exits0;
`npm run check` exits0 with the existing optional cnpm advisory. The 48 compile
guards, original PM/domain tests and 25 inherited privileged-object negative
controls also pass. Final source/build/test binding report
`client-failure-final-binding-20261028.json` SHA256 is
`a75e53c81a721b1c5965f9a59d7635fb5927a691d7767caf65e120c0c110e805`.
The first aggregate `compile-only-5_o8djvr` predates the fatal-RPM correction and
is not the final candidate. Existing runtime/worker hashes and old source kit
remain paired with their original modules; do not substitute this helper into
that delivery or relabel the old source archive.

## Y02 Loader Check

The helper alone passed normal insertion/removal through the existing bounded
ownership-aware trial. No power probe, platform factory or Mali was loaded.
Receipt: `/srv/wpe-build/research/mali-g17/client-error-helper-y02-20261028-a/receipt.json`.
Both jobs exited0; cleanup is complete, temporary files removed, boot and
MiniApp PID/birth unchanged, regulator state unchanged, taint4096 unchanged.
A separate postcheck confirms no helper or Mali node remains. This proves only
loader/removal compatibility, not use of the new error path on hardware.

Y07 retains its built-in Mali and existing app. Orange is offline. No new Mali
KO or browser package is installed on any device in this batch.

## Remaining Work

The following [sampling producer batch](CHROMIUM_MALI_INSTRUMENTATION_STATUS.md)
adds terminal vinstr/kinstr state and timer/work joins. It still does not return
the global reset references described below.

Finish global reset retirement: counter adaptor timers/work, watchdog, protected
counter ownership, the reset-owned optional PM lease and last module pin. Keep
foreign disable nesting intact. Publish failed-but-retired permission separately
from successful reset, with reset-workqueue/RCU joins protecting return paths.

The final replayed source still has `kbase_reset_gpu_wait()` waiting only for
NOT_PENDING. Do not relabel FAILED as successful reset to unblock it. The hwcnt
terminal API removes only the completed reset disable; normal PM's
`hwcnt_disabled` belongs to `kbase_hwaccess_pm_term()`. Its hwcnt work join and
`kbase_hwaccess_pm_halt()` poweroff wait need explicit fatal-path coverage before
the last reset pin is returned. Watchdog dump-disable already joins its timer
before the underlying JM backend disable; retain that order. Vinstr/kinstr
suspend must cancel timer before work and retain a distinct terminal owner so a
normal resume cannot restart periodic dumping.

Then link/admit the matched cohort, update native ownership and source kits, and
test real GPU failure, browser composition, sleep and unload on each online SKU.
No new whole-GPU fault, endurance or public-distribution approval is claimed.
