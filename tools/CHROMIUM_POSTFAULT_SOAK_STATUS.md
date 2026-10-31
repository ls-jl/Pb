# Independent Post-GPU-Fault Capture Soak

## Scope And Current Result, 2026-10-25

**Not accepted. Device-side cleanup is pending.** The first Y07 attempt loses
ADB before the 900-second window begins. Neither sustained stability nor a
kernel crash is established. Do not rerun fault injection until this case is
recovered and the disconnect is understood as far as available evidence allows.

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/independent-postfault-soak-20261025-ci/`.
The original `y07-native900/receipt.json` stays failed/restored=false, SHA256
`bda4bfb67cf0ffed6f2d767ebb3bbfb9a35b13f3a6ba983d82bb3eb074de2e2c`.
The archived source-at-failure actor matches its recorded collector hash
`7d7393e2a1d9996b9c8c462908dd9cf0b095883bb5b93f8c6e2f1a345d6a75aa`.

## Intended Acceptance Window

- Reuse ordinary8450 AMR `ca20328c7c2f05749b619c6213d880f037f7e19adbc65d29345feef10d0d1ed1`
  and engine `438692b5028c...`; no engine, driver, production lifetime or memory
  policy changes. The computer alone has a private receiver CDP connection.
- Explicit native Y07 real-camera/PDM sender, per-origin consent, one owned
  GPU child SIGKILL, same original document/PeerConnection/source/remote tracks.
- After recovery, observe at least900 seconds at roughly5-second intervals;
  require fresh numbered DataChannel round trips and advancing H264/Opus.
  At most10 seconds between observations; encoded/decoded throughput >=14.25fps
  for the15fps source. A partial window cannot pass.
- Use the replacement GPU's warm active baseline, never the dead GPU's idle
  baseline. Fixed10-second warm-up; retain raw peaks and bound three-sample
  sustained floors by8 FDs,4 named DMA-BUF FDs and32MiB PSS+SwapPss.
  Total owned PSS+SwapPss <=640MiB and MemAvailable >=80MiB remain protective
  stops, not production memory settings.
- Native Stop must release camera/PDM/MPP, then take three same-GPU idle
  snapshots with no new recognized exports versus the warm active union.
  Named descriptors are not all physical allocations or proof of zero cached
  storage. Home must separately release the complete owned session.

Only the explicit external `soak=900` fixture receives an1800-second guard and
expanded bounded heartbeat/title sequences. Existing ordinary/fault fixtures
keep their30/90-second capture guards. The production AMR has no forced lifetime.
No raw camera/microphone media is saved; the independent receiver is muted.

## Observed Interruption

Y07 `7G12000010905426` begins with MiniApp273/birth89, taint0, closed PDM,
idle encoder and659316KiB MemAvailable. Camera format is query-only960x720 NV12.
One exact owned GPU1267/birth50358482 is replaced by1236/birth50362414.
The retained states show encoded407->604, host decoded412->610, the ninth
echo and native replacement-GPU output1/121. However `gpu_loss.verified` is
false and no soak sample exists: post-recovery ownership/resources did not
finish before transport loss. These counters do not certify the recovery case.

ADB reports `closed` then device-not-found; host USB path1-8 is also absent.
Host kernel journals are inaccessible, and no post-loss device boot/crash/log
observation is available. Do not label this USB removal, OOM, panic or GPU fault
without new evidence. Orange and Y02 remain connected with their previous boot
IDs; no media/input tests are run on them in this batch.

The host receiver exits0, its temporary Profile is removed and the host forward
table is empty. Y07 source shutdown, MIC OFF, GPU suspend, plane/process cleanup,
test-app removal and MiniApp restoration remain **unverified**, not successful.

## Resume Safely

First compare Y07 boot/config and inspect existing8450 before installing or
testing anything. Preserve WPE8449 and all user data. The pending directory is
`/userdisk/pen-ordinary-y07-1792871118105946578`; supervisor1152/birth50358415,
session `32d786bec7e8759d1918ede901a43383`. Never signal that numeric PID without
fresh executable/birth/session checks. If the session survived, stop through its
owned normal lifecycle; collect logs before uninstalling only this test app.
Confirm camera/PDM/MPP release, original microphone route/format, MiniApp,
owned plane/module/process cleanup and stock GPU idle. If boot changed, preserve
available crash evidence before declaring a cause. Do not overwrite the failed
receipt with a successful follow-up.

The actor now records the first failure location separately from cleanup errors
and retains exact owned cleanup metadata. Cleanup failures cannot replace the
primary traceback or report restored=true. Tests execute the real finalizer,
soak loop/validators, native HTTP fixture and explicit fresh-store C++ helper;
mocked boundaries remain unit evidence, not hardware acceptance.

## Local Validation

Final `npm test` passes, including the new soak, bounded title/heartbeat,
admission, native HTTP/fresh-store and actual-finalizer cases. `npm run check`
exits0 with the existing optional cnpm recommendation. The native helper
sanitizers and AArch64 ABI checks are component checks, not a whole-browser
sanitizer build. `input-replay.json` verifies all27 recorded collector hashes,
the frozen HTML and reused AMR; the failed actor is archived at its original
hash before the later diagnostic repair. No production source/binary or driver
is changed, and no new engine/AMR build is claimed.
