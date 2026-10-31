# Orange And Y02 GPU Driver Completion

## Active Target, 2026-10-30

The user has explicitly made Orange/Y02 GPU-driver completion the immediate
goal. Other Chromium, capture and experimental MPP-encoder work is preserved
but deferred. Do not substitute CPU fallback, an EGL probe or source-only tests
for actual GPU browser acceptance. The goal service has a new active objective.
The broader browser backlog remains in `CHROMIUM_GPU_PRIMARY_GOAL.md`.

| Target | Explicit ADB serial | Current read-only identity |
| --- | --- | --- |
| Orange | `MEB0400008900794` | AArch645.10.160 build#5; boot414fcdfb-9beb-47b1-bbd0-3f6e3d5b3a0c; MiniApp1903. |
| Y02 | `MEA2300009007113` | AArch645.10.160 build#13; boot93a6d3fb-aeb5-46c2-bd8b-c1fbf63b8d3a; MiniApp218. |

These are observations, not new module admission. Recheck boot, PID birth,
architecture, ownership and calibration before hardware operations. Orange's
new boot invalidates earlier live ownership. Y07 is not a reset/fault target.

## Recovery Permission And Hard Limits

The user permits reversible hangs, crashes, GPU module operations and fault
injection on these two pens. One crash must not end the work: retain evidence,
repair or change a relevant input, recover where possible and continue. ADB
loss is not proof that the test ended or resources returned. While a device is
unavailable, investigate on the host and use the other available target; report
when physical intervention is actually necessary. Never relabel a reboot as
same-session recovery or repeat an unchanged known panic just to keep running.

No system-kernel/boot/firmware/persistent-DT changes, raw storage writes,
OTP/efuse programming, unsafe electrical/thermal changes or forced ABI loads.
Do not unload another owner's modules, disable thermal protection, overwrite
WPE/user data or suspend MiniApp to fake hole integration. Temporary test
settings must have recorded baselines and be restored. Normal reboot may be
used for verified recovery without flashing, after preserving available data.

## Completion Gates, Per Device

1. **Source and admission.** Fixed non-Android Linux revision, preparation
   configuration versus real-stock ABI boundary, exports/layout/DT and matching
   module cohort are evidenced. Keep normal and diagnostic profiles separate.
2. **Actual GPU startup.** With no persistent Mali node required, native
   supervision loads the owned compatible cohort and creates the device;
   EGL/GLES/GBM/DMA-BUF, real Chromium WebGL/Viz and cooperative Weston/hole
   work. Actual maps restrict Mali to GPU and Weston. CPU fallback is not a
   passing GPU result. Preserve system UI, control center and primary plane.
3. **Geometry and interaction.** Four output directions retain correct aspect,
   viewport, native chrome, trusted touch and multitouch with each SKU's real
   crop/offset. No generic DRM-envelope stretch or borrowed Orange calibration.
4. **Active normal reset.** Reset the kernel GPU with the actual browser and
   Weston alive, not just a separate shader client. Bind normal reset counters,
   completion/retirement and fresh pixels to current boot/owner/session. Verify
   continuing WebGL, input, buffer/fence lifetime and truthful same-session or
   explicitly failed recovery, never reload/CPU fallback disguised as success.
5. **Controlled failure.** Use independently admitted diagnostics and actual
   failure/retirement evidence. Fix task/IRQ/work/fence/clock/power/rail cleanup;
   do not clear latches, forgive EIO or release unretired DMA to obtain a pass.
   Qualify browser/client behavior as well as eventual owned resource return.
6. **PM and endurance.** Include active context/browser suspend/resume, sustained
   local GPU workloads, repeated reset and startup/Home/exit. Preserve firmware
   thermal policy. Compare matched workloads with the existing per-device
   baseline; no new persistent white blocks, tearing or material regressions.
7. **Return and delivery.** Verify process/FD/plane/module/reference/power return
   after every test. Deliver matched GPLv2 sources/patches/config/build steps,
   Mali provenance and unchanged authorization, reproducible module/runtime
   manifests and qualified binaries. GPU is not inherently private-only;
   development no-sandbox remains distinct from public security acceptance.

Finite tests establish their named cases, not freedom from every imaginable
fault. Record uncovered cases and deterministic hardware/stock-kernel limits;
do not silently drop a gate or claim complete GPU adaptation from one success.

## Immediate Execution

- Reuse the repaired normal/diagnostic cohorts documented in
  `CHROMIUM_GPU_THERMAL_CLIENT_FAILURE_STATUS.md`; do not rebuild identical
  artifacts just for progress. Y02's actual GPU-process-loss/browser recovery
  already passes in `CHROMIUM_GPU_BROWSER_PROCESS_LOSS_STATUS.md` and is not
  kernel reset acceptance.
- The active normal-kernel-reset/browser case now passes on both Orange/Y02;
  see `CHROMIUM_ACTIVE_KERNEL_RESET_STATUS.md` for actual retained-context,
  fresh-pixel, input and complete resource-return evidence. It also records
  the initial clean-boot OOT-taint observer failure without relabeling that
  failed receipt as a pass. This does not qualify fatal reset or endurance.
- Separate diagnostic runtime/AMR admission is now implemented and host-built;
  see `CHROMIUM_DIAGNOSTIC_GPU_RUNTIME_STATUS.md`. Normal admission still
  rejects diagnostics, and no browser fault on either target is qualified by
  that host build. The bounded diagnostic runner/actor now exists; actual
  Orange failed-reset retirement passed but native release failed. See
  `CHROMIUM_DIAGNOSTIC_GPU_FATAL_BROWSER_STATUS.md` for unchanged failure
  evidence and subsequent ordinary out-of-band resource return. Native status
  and bounded known-reference quiescence are now implemented/rebound; Orange
  completes native return but its overall trial still fails on a post-retirement
  `owned GPU power-off failed=-5`. See `CHROMIUM_GPU_NATIVE_QUIESCENCE_STATUS.md`.
  The kernel cleanup fix is now built/source-exported, independently rebound
  into a diagnostic owner/actor/runtime/AMR, and passes the named consumed-fault
  shutdown/resource-return case on both pens without the power-off error. See
  `CHROMIUM_RETIRED_GPU_BROWSER_STATUS.md`; original failed receipts stay failed.
  No same-session recovery or overall completion is implied. Next rebuild/export
  the normal sibling and qualify current-cohort four-direction, normal-reset,
  active PM and sustained-load gates. Two verified archived diagnostic caches
  have been retired while preserving AMRs/source/manifests; monitor the20GiB
  reserve before further large source exports. Do not widen error admission or
  relabel a diagnostic binary as normal.
  Reversible crashes are permitted, not a substitute for diagnosis, recovery
  or ownership evidence; do not widen the production allowlist.
- Keep disjoint implementation/review workers and parent-only current-boot
  admission, integration and serial hardware scheduling. No agents share a
  device or edit the same files concurrently.
- Use native supervision, app8450 only when genuinely unoccupied, independent
  data and local fixtures. Preserve WPE8449 and user data. No paid games or
  Douyin tests. Build under `/srv/wpe-build`, compile6/link1 with disk reserve;
  never duplicate a running build.
- Each bounded batch gets actual implementation tests, appropriate sanitizers,
  ABI/source/manifest checks, per-device results and independent commits. Reuse
  still-valid evidence, keep failures and cleanup-pending states truthful, and
  continue until these GPU gates are qualified or a concrete constraint needs
  the user's decision. Do not silently expand back into unrelated MPP work.
