# Native GPU Ownership Worker

2026-10-28. A new native worker now independently acquires and returns the
stock-target Mali modules on Orange/Y02. Y07 passes the existing-driver-only
component path. This document records that original component batch. The later
[native supervisor integration](CHROMIUM_NATIVE_GPU_SUPERVISOR_STATUS.md) now
also passes actual Y02 browser/owned startup and cleanup; Orange/Y07 new-package,
suspend/fault/public-release acceptance remain separate and unfinished.

## Implementation And Contract

- `chromium/runtime/pen-gpu-owner.cc` is a single-threaded native owner. It uses
  `finit_module` directly once per attempt and normal `delete_module(O_NONBLOCK)`;
  there is no insmod fallback, modprobe, CRC/vermagic rewrite or forced removal.
- `pen-gpu-stock-profile.h` pins the three previously tested ELF/note hashes and
  the measured Orange/Y02 compatible/boot hashes. Matching uname alone never
  admits a module. An absent `gpu-kernel-policy` marker keeps existing-node-only
  behavior. The explicit `stock-owned-development-v1` marker additionally requires
  the known board, root/module permissions, stock boot, DT/platform shape, private
  nonce and unchanged validated module FDs. Unknown firmware stays unavailable.
- An existing character Mali node is borrowed, never owned or unloaded. The
  worker remains neutral; its separately spawned GLES probe receives the Mali
  environment. No UI library or Chromium engine change is introduced.
- `pen-gpu-owner-state.h` owns admission, loading, probing, retention and reverse
  removal. CPU fallback after a failed probe requires completed owned-resource
  return. Unknown loading/probe state is retained, not labeled CPU/GPU ready.
- A0600 atomic/fsynced GKeyFile journal precedes every mutation. It records boot,
  session/generation, PID/birth, nonce, phase, operation and module identities.
  Truncated, malformed or unfinished same-boot journals cannot be overwritten.
  An exclusive private lock prevents a competing owner from changing that state.
- Ready and release ACKs bind session, generation and the actual worker PID.
  Removal checks note/inode/device, current boot, live state, zero refs and the
  guarded platform identity/override. System/foreign modules are never adopted.
  A retained/ambiguous result requires recovery; this batch does not add automatic
  stale-owner adoption or pretend the kernel operation has terminated.
- The probe is a separately waitable process group. EINTR retries, cancellation
  and actual process/group completion are distinct from observation deadlines.
  A stuck kernel call does not permit releasing modules. While idle, the worker
  polls its private control channel, not sysfs or files at frame frequency.

## Build And Preserved Failures

`chromium/scripts/build_native_gpu_owner.py` builds in an independent directory,
records actual source/tool/compiler inputs and checks AArch64 ABI. No existing
runtime, JSAPI, WPE or rollback binary is overwritten.

Final build: `/srv/wpe-build/chromium-pen/native-gpu-owner/owner-xjpfge3n`.
The97616-byte worker SHA256 is
`169f51b8af4ebb36e308c1bfde9a7dedebf4917a12a2a9f7882dc8e0330a6773`;
manifest SHA256 is
`58aac33b7e1a8ea0591ddc6e1660aaf8bbef30f688ed1fcc1a77e2ef4ebf632b`.
Static ABI check passes `GLIBC<=2.36 / GLIBCXX<=3.4.29`; deployment still uses the
verified runtime GLib/PCRE and firmware standard ABI. This is not an exhaustive
SDK/source redistribution or supervisor integration manifest.

`owner-afw2h404` fails linking because canonicalizing clang++ selects the clang
basename without C++ link mode. Explicit `--driver-mode=g++` fixes it. Its log and
incomplete receipt remain evidence, not a live job or successful build.
`owner-hhrwi9wp` is the earlier successful build before the idle/control refinement;
it is not the final staged worker. No unchanged engine/kernel is rebuilt.

A real process-boundary test initially reproduces `waitid(EINTR)` being treated
as unknown, leaking the intended join path. Retrying EINTR and explicitly setting
SIGCHLD to its waitable default fixes the test. The fake probe contains no GPU or
module IO; it tests the actual production spawn/wait/cancel code, not hardware.

## Device Results

`native_gpu_owner_trial.py` only stages/verifies payloads, observes ACKs/state and
sends stop. All real module operations belong to the native worker. It installs
no MiniApp, uses no browser/paid service, and preserves the existing8450 package.
Evidence directories below are under `/srv/wpe-build/research/mali-g17/`.

| Device | Evidence | Native result |
| --- | --- | --- |
| Orange `MEB0400008900794` | `native-owner-orange-20261028-a` | Existing-only/missing-node control, then owned three-module load, Mali probe and complete return pass. |
| Y02 `MEA2300009007113` | `native-owner-y02-20261028-a` | Same two-generation sequence passes on its borrowed stock platform device. |
| Y07 `7G12000010905426` | `native-owner-y07-20261028-a` | Existing Mali probe and stop pass, `borrowed=1`, zero owned modules; no KO is staged. |

Owned GPU ready journals contain all three actual module identities; terminal
journals clear all ownership and publish the matching release ACK. GPU probes
identify Mali-G52. Boot, MiniApp PID/birth, module inventory, original node/platform
and shared-rail consumer counts match baseline after cleanup. Orange/Y02 retain
only their expected taint4096; Y07 remains0. Nonce directories and native/probe
processes are gone. No reboot, kernel/DT write or stock-module removal is used.
This does not repeat or replace the separate
[actual four-direction Chromium evidence](CHROMIUM_MALI_BROWSER_STATUS.md).

## Tests And Next Gate

The registered native suite runs actual coordinator and parser/journal/checksum
methods under ASan/UBSan. It covers ownership order, system-node preservation,
rejected/unknown loads, failed probe cleanup, busy refs, journal errors, duplicate
state, private ACKs, competing lock, cancellation/EINTR and malformed controls.
Kernel/sysfs boundaries are explicitly mocked in host tests; device receipts
separately establish the normal hardware component path.

`npm test` exits0 with all checks passed; full log is
`/srv/wpe-build/chromium-pen/logs/native-gpu-owner-npm-20261028.log`.
The final focused native suite passes seven test groups, including two later
CLI/control additions. `npm run check` exits0 with the existing cnpm advisory.
`native-gpu-owner-final-audit-20261028.json` in the same log directory binds all
three private receipts and independently checks borrowed/owned counts and ACKs.
The earlier Orange actor version's records are checked by that audit as well;
the stricter actor checks are present in subsequent Y02/Y07 runs. No raw device
log, vendor blob, KO or generated worker binary is committed by this batch.

The subsequent integration is recorded in the linked supervisor report. The
original next gate was to wire the worker into runtime assembly and MiniApp
lifecycle. **Do not replace gpu-session.sh with this worker under the old
cleanup path**: the current supervisor assumes the script never loads modules
and may SIGKILL its group on timeout. A native-owner path must verify the matching
release ACK before CPU retry/new generation and must not kill an in-progress
module call. Test actual Home,72/73/74/75, parent death, probe/init/exit failures,
sleep/resume and repeated sessions before promotion. Complete matching GPL source,
userspace conditions, sandbox/security and public-delivery gates separately.
