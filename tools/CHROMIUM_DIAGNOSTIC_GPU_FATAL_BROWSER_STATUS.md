# Diagnostic Browser Fatal Reset And Return

2026-10-30, parent `373ccc6`. The bounded diagnostic browser runner is now
implemented. Orange reached real failed-reset retirement but **native resource
return failed**. Supplementary, non-forced recovery subsequently returned its
owned resources without reboot. The original failed receipt stays unchanged.
Y02 fatal-browser shutdown is not yet tested. The overall GPU goal is active.

Follow-up: `CHROMIUM_GPU_NATIVE_QUIESCENCE_STATUS.md` records the new owner build,
Orange's native complete/released result and the additional power-off error
that still fails its overall trial. Neither record is relabelled as a pass.

## Implementation And Boundaries

- Separate diagnostic flags require the measured Orange/Y02 profile, explicit
  fault tool, GPU use and owned loopback fixture. Ordinary/retained/foreign
  ownership, media and other test scenarios cannot be combined.
- Archive admission verifies the exact diagnostic payload, owner, source,
  JSAPI, inventory and portable source binding. Normal admission remains
  normal-only; a package label is not fault permission.
- The source-bound C actor creates no Mali context. It performs exactly one
  `reset_fault` write, expects `EIO`, records consumed fault/status and closes
  every debugfs control before reporting. It cannot unload, reset again,
  reboot or release storage. Its only shared-library dependencies are GLib and
  libc; SHA256 uses GLib, not a new implementation.
- Actual debugfs attributes reject seek with `ESPIPE`. Only that error permits
  reopening the same device/inode/mode/UID/debugfs object before closing the old
  descriptor, while the peer control remains pinned. The fault write is never
  retried, including short writes and `EINTR`.
- The runner proves fresh WebGL/readback, trusted input, scoped loader maps,
  native renderer status and retained DRM pixels before injection. After known
  GPU retirement it does not query GL/CDP. Shutdown is pending until consumer
  exit and the exact native owner completion/release ACK are proved.
- Unknown actor execution, open controls or unproved retirement preserve the
  installed recovery state. A read-only guard permits only the exact consumed
  synthetic kernel message; unrelated errors, taints and missing release ACKs
  still fail. File cleanup cannot rewrite a failed hardware result as success.

## Actual Orange Attempts

Private evidence is under `/srv/wpe-build/chromium-pen/logs/`.

1. `diagnostic-orange-browser-fatal-20261030-a`: initial control seek returned
   `ESPIPE` before any fault write. Controls closed; ordinary native cleanup
   and baseline return passed. Overall result remains failed, not a fault test.
2. `diagnostic-orange-browser-fatal-20261030-b`: one write returned `-1/EIO`,
   fault `2`, reset status `3` (failed-retired). Nine control opens and nine
   close attempts completed without close error; actor exited0. Kernel reports
   physical GPU off and software drain0. That proves the named retirement
   observation, not consumer/resource release or same-session recovery.

The actual Chromium GPU/Weston session presented correct pixels before the
failure. It did not silently fall back to CPU or start a replacement session.
Native supervision reported result93, `presented=1`, **`released=0`**. The
retained journal had operation=-1 and all three modules still owned; no release
ACK was written. `browser_code=-1` is unknown, not a decoded exit status.

Current evidence narrows the failure to before the first removal: either the
supervisor sent `retain`, or its `stop` reached an immediate failed Verify.
Transient references are plausible, not proved: reset status is published
before final worker `module_put`, and the actor's control descriptors also pin
the driver. Later refcount0 cannot establish the earlier value. Add classified
Verify/control/consumer-exit evidence before claiming a precise root cause.

## Supplementary Recovery, Not Native Acceptance

Before recovery, the original journal, logs, receipt and resource census were
preserved. The boot, module device/inodes and build notes, platform inode,
trial/override, framework PID birth and retired instance were rechecked.
No actor, browser, Weston, supervisor or owner remained. FD/maps, Mali
contexts, DMA-BUF, DRM clients and framebuffer census found no test consumers;
existing MiniApp and another app's legitimate resources were preserved.

An exclusive lock on the original owner's lock file excluded a new owner.
After observation FDs closed, identity/live/refcount0 was checked immediately
before each **ordinary** removal: bifrost, platform, power. No force, ABI
override, repeated reset, new owner, forged ACK or journal edit was used.
The helper references naturally reached zero after Mali exit.

Final Orange evidence:

- Same boot and MiniApp1903/birth1310; taint4096 unchanged.
- All three modules, `/dev/mali0` and temporary platform absent.
- Original DT GPU status remains disabled; rail users returned5 to baseline4.
- Browser plane detached; original MiniApp primary and other app intact.
- Independent test app8450 and its hash-verified remote staging removed;
  no test browser processes or ADB forwards remain. WPE/user data untouched.

`supplementary-recovery.log` records completed kernel removals. Its ADB stdin
shell remained at a prompt after EOF; only that verified host ADB client was
terminated after completion. A separate fresh connection verified return.
This transport close is not a kernel-operation timeout or resource-release ACK.
Later inspection also finds `owned GPU power-off failed=-5` in that supplementary
teardown. Baseline resource return is not a claim of fault-free kernel shutdown.

## Source And Validation

The runtime/AMR and kernel source binding remain those in
`CHROMIUM_DIAGNOSTIC_GPU_RUNTIME_STATUS.md`; no KO, owner or engine binary was
changed for these attempts. The non-Android kernel reference remains
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`
at `acdf68dc443a7c9a68be769abc6cf4d85617f283`.

| Evidence | SHA256 |
| --- | --- |
| Fault actor ELF, build `kernel-fault-control-20261030-c` | `e2b08ed3bba22ea4046c46f48f13d4ab5c6a1c15f28f54a73622a18343853149` |
| Actor build receipt | `d4292239cd3a598f4133c09e635ddf4f899a5819bf9ea83bb3d3a2b5002a3e3b` |
| Original Orange-b failed receipt | `c0071c1a23b7f7e3e68c01ee3ce7fef714107d3292d4886d971aeb2736c78847` |
| Fresh supplementary return evidence | `ac4a5f8a81165acd37480adf02201f2f5d37779332b692d2d557c76e6da35b3d` |
| Final full npm test log, `diagnostic-fatal-browser-final-npm-20261030-c.log` | `0073700ee06d3245ca9e394529a66b15bfe6fb6ad6ea60d09a9db83fa2390579` |

Focused tests:68 pass, including actual C actor main under ASan/UBSan. The12
actor cases cover nonseekable polling,501 samples/1009 paired opens-closes,
replacement identity/filesystem, close failure, short/interrupted writes and
post-fault errors. Runner finally-path tests exercise pending/unknown actors
and monitor failures. Full `npm test` and `npm run check` exited0 before the
next native shutdown changes; existing optional-suite skips and CLI advisories
remain. No whole-engine sanitizer, fatal recovery, endurance or public release
acceptance follows from those host tests.

Next: improve actual native shutdown/status diagnostics and narrowly bounded
known-reference quiescence, independently test the production code, rebuild
and rebind changed owner/supervisor inputs, then qualify fatal cleanup on each
target. Unknown identity or busy timeout must retain ownership. Do not reuse
this failed receipt as acceptance or repeat the same uninstrumented trial.
