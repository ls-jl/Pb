# Browser-Bound GPU PM Actor

Current hardware result: see
[retained-browser PM qualification](CHROMIUM_BROWSER_RETAINED_PM_STATUS.md).
Both measured pens now pass separate devices-callback and RTC-deep cases.
Pending statements below describe their historical implementation stages;
original failed receipts and build acceptance fields remain unchanged.

2026-10-30, parent `85eb366`. This adds the diagnostic actor needed for the
remaining **active-browser retained-context** PM gate. It does not change or
rebuild a kernel module, Chromium, Weston, production supervisor or AMR.
The initial actor batch did not include supervisor integration. The follow-up
below adds it; live-browser PM is **not yet qualified**.
The [normal cohort report](CHROMIUM_NORMAL_GPU_REQUALIFICATION_STATUS.md) keeps
the separate four-direction/Home/reset/GPU-service results and artifact pins.

## Explicit Actor Interface

```text
pm-device-test --browser-operation
  --runtime-root ROOT --browser-work WORK
  --operation-dir WORK/UNIQUE_NAME
  --session HEX32 --generation UINT32
  --owner-pid PID --owner-birth START_TICKS
  --boot UUID --trial HEX16 --module-inode BIFROST_INODE
  --pm-mode devices|deep
```

Every argument is mandatory. Root/work must be distinct canonical directories;
work is0700 and the operation is an exclusively created direct child. Existing
directories are never overwritten or removed by the actor, preventing replay.
This browser mode refuses shell standalone execution: the actor and GPU owner
must have the same real `ROOT/browser-supervisor` parent. Its PID/birth is fixed
and rechecked. The normal owner journal/ready, session/generation/boot/trial,
actual owner executable/birth, three module pins/dev/inodes, driver binding and
one measured Orange/Y02 compatible must all agree. Borrowed/uncertain/not-ready
or foreign/Y07 ownership is rejected. No new driver allowlist is introduced.

The actor creates a0600 `pm-device-control` FIFO. Exactly one `go\n` command may
start the operation; cancel, malformed input or stale identity cannot execute
PM. Repeated commands never start a second transaction. Private files:

- `pm-device-test-ready`: bound identity and ready/running/not-run/complete phase.
- `pm-device-test-result`: identity plus actual attempted/kernel-returned/
  restored/post-probe-returned booleans.
- `pm-device-deep-result.json`: deep clock/RTC result, only for deep mode.
- Original test/timing/control/state records; deep also records selected sleep
  and disabled RTC alarm metadata. `pm-original-ready` commits this complete
  snapshot before ready/go. Originals/results cannot be overwritten.

The real existing PM/RTC transactions are reused, not replaced with success
markers. Original values are rechecked before execution and after restoration.
The scoped post-resume EGL probe uses real WORK, not package ROOT/work; its
actual child `waitpid` must return before publishing completion. It inherits
the actor's group so a future supervisor can join that entire group. A probe
creates a new context: it cannot prove the browser retained its old context.
The old idle CLI remains available with its existing semantics and controller
admission; it must not be repurposed to exercise an active browser.

## Source Tests And Actual ARM Build

The implementation worker first adds failing controls, then exercises actual
parser/binding/private-file/actor orchestration with explicit read-only hardware
and PM IO boundaries. Applicable ASan/UBSan controls cover stale sessions,
wrong parents/identities/modules, unsafe/changed directories/files, duplicate
or cancelled commands, original-evidence publication, restore failure and real
probe-child reaping/group inheritance. A follow-up executes the complete actor
deep branch with explicit fake clocks/RTC: success restores the original alarm,
reaps the real probe child and reports the simulated suspended interval. A
missing RTC event must still return failure even when the base PM booleans and
post-probe are successful. Deep cancellation performs no RTC writes. These are
orchestration/IO controls, not physical sleep or retained-context acceptance.

Parent combined browser-binding/PM/reset/fault regression:14 tests pass.
Final focused `browser-pm-binding-host-20261030-b.log` SHA256:
`5d82e38c1957d710cde55673b5431112d40f7b65b74d7c129e5d26151a8fbef3`.
Independent read-only review finds no confirmed critical component defect;
it neither runs hardware nor replaces the missing integration acceptance.

The old inline actor builder is extracted to
`native_gpu_owner_trial.build_pm_actor()`: the idle controller and explicit
build-only callers use the same implementation. It does no device IO. Build
input hashes include the new binding and its stock-profile/process-stamp
dependencies, controller and ABI verifier. Compiler path/hash/version and the
actual ARM command are recorded; source/compiler post-checks must pass.

Actual artifact directory:
`/srv/wpe-build/chromium-pen/build/browser-pm-actor-20261030-a`.

| Artifact | SHA256 |
| --- | --- |
| `pm-device-test` | `20ba04957c2578d6fa8197c4859b196b671e295591e1adf1e4f3687c6b7f02cf` |
| Original `pm-device-build.json` | `6fd97ba47b061beb271db31ac942cb803a0829adb92c2df2a08e2eaa12ac3c75` |

Clang18, fixed Buildroot GCC SDK and Debian12 ARM64 sysroot produce an AArch64
PIE. ABI inspection passes `GLIBC<=2.36 / GLIBCXX<=3.4.29`, closure=false.
DT_NEEDED is libstdc++, libm, libgcc_s and libc, not Mali/GBM/EGL. No whole-runtime
dependency or new AMR acceptance follows. Original acceptance fields remain
false; no earlier build receipt is edited to claim new hardware results.

## Awake RTC Hardware Gate Only

The same exact ELF runs its existing `--rtc-preflight BOOT_ID` mode on Orange
and Y02, explicitly selected by serial. Both are AArch64, no browser or owned
GPU module is running, the original alarm is empty and RTC wake is enabled.
Each receives the actual three-second awake alarm event and returns
`RTC_PREFLIGHT fired=1 restored=1`; before/after boot, MiniApp, alarm, wake policy
and module snapshots agree. Only the uploaded hash-verified executable and
its exclusive temporary directory are removed afterward. Y07 receives no RTC,
GPU fault, reset or module operation.

Private log `browser-pm-rtc-preflight-20261030-a.log`, SHA256:
`9282a39eae8909dbd4dad56f7ff756c5c20ce6542e0bf6f6cb8892c88bce83a3`.
This is **not** platform sleep, bound-driver callbacks or retained-browser PM.
Do not reuse it after a boot/config/alarm change without fresh admission.

## Repository Verification

The first combined full run stops at an obsolete JavaScript DOM fixture: its
canvas stub lacks the new `getBoundingClientRect()` used by the independently
qualified two-device GPU-recovery page. The mock interface and short-viewport
checks are updated; no browser/source fallback is added. The original failed
log remains. After that correction, source-enabled full `npm test` exits0,
including actual kernel-source controls and applicable sanitizer/ABI/source/
runtime/package/license checks. The last added deep orchestration controls
also pass the separate14-test run named above. These are not whole-engine or
proprietary-driver sanitization.

Private final `gpu-process-and-browser-pm-final-npm-20261030-b.log` SHA256:
`0228e1b134c325dbca6377286dc5596a38817e75046cb431ed878b3f27459a30`.
`npm run check` exits0 with its existing CLI advisories; log
`orange-gpu-loss-check-20261030-a.log` SHA256:
`aa434b5f87adbf9aee4d5fb97e938bfaf21e572d06c188bf6a22c34fe090881b`.

Final explicit-serial census confirms original MiniApp PID/birth and boots,
no browser/actor/owned modules or Mali node, original platform/DT/rail state,
empty alarms, PM test none, timing0 and selected deep on Orange/Y02.
Both private preflight directories are absent. No test forward remains.
Private census SHA256:
`1c1ab9a4cecb9a4549de60ba94578319452ffd45851dda13458d02ca209379fc`.
No hardware PM operation is pending; the new browser-mode entry has not run
on either pen. The GPU goal stays active.

## Required Supervisor Integration

Before live use, require an explicit diagnostic runtime capability, normal
owned ready generation, positive timeout and one uniquely bound operation.
Spawn the actor directly from native supervision. Before consumer teardown,
GPU-owner stop or generation restart, join the actual actor and probe group.
Waiting-for-go may be cancelled; running PM/probe must never be TERM/KILLed or
declared returned because of a host deadline. Test Home/exit/restart races with
real child/wait behavior and preserve uncertainty on missing status.

The controller must distinguish devices-test from physical RTC-backed deep
sleep; complete awake RTC preflight before deep, including on the live test
boot. Lost USB observation is not another go. Keep the operation identity and
read-only reconnect to actual completion before cleanup. Assert unchanged
Browser/GPU/Weston/session/page/context, new nonce GPU readbacks, genuine
framework foreground/input/presentation recovery and restored PM/RTC settings.
Do not bypass foreground gates or count teardown/recreation as continuity.

Next add the supervisor coordinator, source-bound helper packaging/manifest,
controller failure tests and fresh runtime/AMR; then execute the two distinct
PM gates on each pen. The actor alone, original idle deep results, source tests
and awake RTC IRQs do not complete the GPU goal.

## Native Supervisor Follow-Up (Hardware Pending)

Parent `9fea731`,2026-10-30. An explicit development runtime now contains
`browser-pm-protocol=pm-child-v1` and a source-bound `libexec/pm-device-test`.
Only the normal owned GPU cohort is admitted; CPU, borrowed/system GPU,
fault-cohort and rendering experiments are rejected. Ordinary runtimes neither
compile this capability nor admit an unmarked helper. Launch requires a finite
15..600-second diagnostic budget, without WPE import or startup override.

The native supervisor accepts one strict private `browser-pm.request` per
generation and directly spawns its bound actor. It pins the authenticated
directory and FIFO identity before cancellation. Running PM/probes are never
killed. Actual actor wait and empty group, not a deadline or JSON alone,
authorize teardown/owner return/restart. Completed actors are reaped while
their original browser is still live. A new fail-first test demonstrates why
waiting until Home to reap was insufficient. `/proc` enumeration/read/parse
failures conservatively retain the group rather than assert it is empty.

Deep mode performs a fresh three-second awake RTC IRQ preflight inside the
same bound operation, after originals are committed and Go is accepted. Missing
IRQ/restoration prevents all platform PM writes. Controller admission must
still verify its final physical-sleep result and kernel phases separately.

Actual ASan/UBSan tests execute production supervisor code, `posix_spawn`,
wait/reaping and child groups. Cases cover cancellation, replaced path/FIFO,
running actor, orphan probe, lost wait authority, completed actor reaping,
Home/TERM and profile restart ordering. Only host fixture executables are
substituted; these are not physical PM or GPU tests. Combined earlier focused
23-test run and ordinary supervisor finish regression pass. Final live-reap
test `browser-pm-live-reap-fixed-20261030-a.log` exits0; its fail-first log is
preserved. Independent read-only review reports no concrete P0/P1 blocker.

| Artifact | SHA256 |
| --- | --- |
| Actor C | `2ae96850031db2f18a485ac04390b67e50ed05f857502c0bbb34575ee6c2880f` |
| Original actor C receipt | `a41eb6904127a0b5cf9b23e86b2288dab168d7baabb3127c220d3893f898e493` |
| Diagnostic supervisor | `31359133b10aa00478b0dc7f0e996b4cca346b352e847a6963eaa7362b71bc24` |
| Runtime manifest | `16d02e0a00b31334b062a23a8ac37acfc70780858225b4776cc567eb07750a9b` |
| AMR | `641648d955791c07d2b9c2f4edea276a7393447f0e440acb1feb6ffe8d5ddd16` |
| AMR receipt | `9d7e951000af21a2feacad7c62bd08aefd9d3eaad577d7ab435ee7d603d877c9` |
| Portable source binding | `ade347b293ef9b58494fc90cf846b63b56577cd2a03c1db51f6c153defea6389` |

Runtime `pen-m150-e6fc82ad5800-209902e06970f822`; canonical package directory
`/srv/wpe-build/chromium-pen/packages/miniapp-browser-pm-20261030-a`.
The engine, normal kernel modules, user driver and cooperative backend are
unchanged. ABI/dependency validation and actual AMR payload/source/helper
admission pass; helper build acceptance fields remain false. No new kernel or
engine build is inferred. PM controller and same-session hardware cases still
need qualification before this capability can be called usable.

To retain the20GiB build-disk reserve, the unpacked65ee normal runtime cache is
retired only after its seal, original manifest, every AMR member and preserved
archive/binding are checked. Its canonical normal AMR89e914... and source
delivery remain intact, as do baselineb08 and diagnostic939. Receipt
`browser-pm-archived-cache-apply-20261030-a.json` records the reversible host
cache removal; protected host process use remains explicitly unobserved.

### Reviewed Candidate B

The first integrated candidate A is **not used for device PM**. Independent
review catches three controls before hardware use: a `set -e`/`&&` request
overwrite, Go on observation-only reentry, and missing terminal identity when
the directly spawned actor exits before its first live process stamp.

Request publication now uses atomic no-replace `ln -T`; real generated-shell
tests cover occupied files, symlinks, directories and a publication race.
Only the initial call has request/Go authority; reentry is read-only even if
it never previously sent Go. Native supervision records an immediate failure
with `birth=0`, which can never authorize Go, cancellation or success. Actual
wait/group return still publishes a matching terminal join. Host observation
then reports a returned failure instead of retaining a nonexistent operation.
Real `posix_spawn`/`waitid(WNOWAIT)` failure tests and controller tests cover
this case. All three original failures and corrected logs remain preserved.

The controller's27 tests and retained-browser checker's4 tests pass, including
execution of the runner's actual finally/error blocks: pending PM prohibits
Home, stop, uninstall, fixture removal and DRM capture. Completed-but-failed
transactions remain failures; missing transport/terminal proof remains pending.
The normal artifact fixture accepts explicit `PEN_NORMAL_GPU_RUNTIME`; a bad
explicit path fails instead of silently skipping the artifact controls.

Candidate B runtime: `pen-m150-e6fc82ad5800-179532b7ac4d6ff1`.
Canonical package: `/srv/wpe-build/chromium-pen/packages/miniapp-browser-pm-20261030-b`.
Actor C, engine, backend and all driver bytes are unchanged.

| Candidate B Artifact | SHA256 |
| --- | --- |
| Supervisor | `89314325f9f3ac19cc493478fe079421d9fc57bf0022b6d930e0a41a08907ff1` |
| Runtime manifest | `2a14e9d2cd7c6fa5b4320bfb15f27f9f85168348479b4eda1e9b667759c40d38` |
| AMR | `9012518232a8060574587d2de0bdd9ab4bfe0c0af8334e4a861fda9bdf91d5d8` |
| AMR receipt | `d93d0ce8b0feca577cfad925c48e0496b8b0f04cb80c58a5a5bf843d17843547` |
| Portable source binding | `8dd58177beca162b3ea6644d1c7843c8d608e61e63b6598fe01b67e759794f61` |

Candidate B ABI/closure and every AMR payload/source binding pass. Candidate A
unpacked cache is retired after the same full archive/seal verification; its
canonical archive and original source binding remain as failed-control
evidence. `browser-pm-v1-cache-apply-20261030-a.json` records that host-only
retirement. Both pens remain on their original boots with no browser or owned
modules after read-only preflight. Physical retained-browser PM is still pending.

Final source-enabled full `npm test` exits0 with explicit current normal and
diagnostic artifact fixtures; the complete kernel/MPP source controls run.
`browser-pm-native-integration-npm-20261030-b.log` SHA256:
`29a4ecbcf2c302cb3fe99e9da7836cc5e7f46539615ac8ca0b4fed4e6dae7643`.
The preceding A run exposes an old finally-block test mock missing the new
optional argument; the mock is corrected, without weakening the actual fault
cleanup gate. Its failed log remains. `npm run check` exits0 with its existing
CLI advisories; log SHA256:
`26ee8ba5ef5c7fa9a244d90fb7724661787b460b64cd909826798fb738857aee`.
These full checks and ARM builds do not replace the pending physical cases.

### First Hardware Control Failure (No PM Attempt)

Orange trial `normal-orange-browser-pm-devices-20261030-a` reaches the real
normal GPU browser, fresh WebGL readback and retained DRM capture. Its verbose
Go RPC exceeds the legacy ADB command limit and is rejected before execution.
The controller correctly does not resend Go. It retains the waiting actor and
installed recovery data when observation ends; this original failed receipt
is not rewritten as restored or accepted.

A separately authenticated965-byte cancellation checks the same boot, actor
PID/birth/parent/group/executable, ready-record digest, held directory and FIFO
device/inode before writing only `cancel`. Actual native wait/join returns1;
the actor result states `attempted=0 kernel_returned=0 restored=0 probe_returned=0`.
The supervisor then normally stops consumers and releases its exact modules.
Read-only reentry sees the actual join and clears pending as a returned
failure, not as PM success. Supplementary cleanup verifies original boot,
MiniApp PID/birth, GPU rail/DT/platform/modules, stops only the exact finite
HTTP fixture and removes only the hash-matched fresh8450 package/directory.
The additional kernel window starts at PM admission, not before module load.

| Evidence | SHA256 |
| --- | --- |
| Original failed receipt | `6cace6519422515ebb6fb8e374c3a20203908a866d1372a9cdd33ca0821b5cde` |
| Supplementary cleanup | `2aab8e4afd0159f454201be3e365d47faf7110f0a5c6e56c68975323ede6e628` |

This is transport/cancellation evidence only. The next controller replaces
large inline record bodies with exact SHA256 comparisons and enforces the
actual wrapped RPC byte budget in tests; it must not drop ownership checks,
split check/write transactions or gain reconnect mutation authority.
