# Native GPU Quiescence And Shutdown Evidence

2026-10-30, parent `a4ddadc`. Native consumer status and removal checks are
implemented, built and tested. A new real Orange fatal trial completes native
resource return, but the **overall trial fails** on a kernel power-off error.
This is not completed GPU adaptation, fault-free fatal shutdown or same-session
recovery. Y02's corresponding fatal trial is still pending.

Follow-up: `CHROMIUM_GPU_RETIRED_POWER_OFF_STATUS.md` contains the bounded PM
source fix, focused tests and newly linked diagnostic/source candidate. That
new cohort is not yet bound into an owner/runtime or loaded on a device.

## Native Changes

- Supervisor records actual leader wait status before descendant reaping;
  `ECHILD` remains unknown, never fabricated code127. Consumer cleanup logs
  include role, PID, gone/code/raw status/errno and the exact stop/retain choice.
  Unknown cleanup still retains GPU ownership. No forced owner kill is added.
- Removal checks distinguish unreadable/mismatched identity, platform/binding,
  state and refcount failures from a known positive reference count.
- Only a parsed explicit supervisor `stop` permits a bounded known-reference
  wait. Every sample revalidates identity/binding/state; any unknown result
  rejects immediately. Retain, malformed control, EOF and signal cancellation
  do not gain positive-reference waiting or permission to unload.
- Deadline sampling includes the final fully validated observation. The2s
  budget is per Verify call, not an overall shutdown deadline: Stop verifies
  before journaling removal and Remove verifies again. Kernel IO/module exit
  can still block; timeout never grants forced removal or a release ACK.
- The standalone diagnostic runner now resolves its own Chromium modules
  without depending on an inherited `PYTHONPATH`. A real subprocess test
  verifies rejection before device IO with missing package inputs.

No KO, GPU userspace, Chromium engine, Weston or platform-backend source is
changed in this batch. The next kernel fix must be a separately rebuilt and
bound cohort, not an observer exception.

## New Qualification, Preserved History

The former diagnostic owner/runtime/AMR remain byte-exact rollback/evidence
artifacts. They are not relabelled as a rebuild. A new owner build captures
current C++/headers, toolchain, command and source binding; the explicit sealed
descriptor and actor pins are updated to that build. Ordinary admission still
rejects diagnostic payloads. Old diagnostic owner bytes are no longer accepted
by the current sealed-owner selector.

| Artifact | Path Or SHA256 |
| --- | --- |
| Owner build | `/srv/wpe-build/chromium-pen/native-gpu-owner/owner-9u9qjacb` |
| Owner ELF | `2327e956499dcc474b65bedef44e7167b11eac4f0ec3269a5995c2e3cb49ae84` |
| Original new owner build receipt | `442674b01abd2dc82f2f9a50c3f7354915a7911994e2b16d0a0ae21bdd148768` |
| Supervisor ELF | `b12fab3bc80d6ab1354f7c046f8c03794d6dc9add6f6c591dd8a9e20f8d5fe74` |
| Runtime | `/srv/wpe-build/chromium-pen/runtimes/pen-m150-e6fc82ad5800-ea7462d6f858d207` |
| Runtime manifest | `787cf109b29d3e5cc1c9d12103012b342522a77121f32851e019edbfcfa6c46c` |
| Fault actor, `kernel-fault-control-20261030-d` | `ed305f44dfd1be92a617ca297fd6caea6551dfda91d739aa231771e715aa2e4c` |
| AMR, `packages/miniapp-gpu-quiescence-20261030-a` | `419c0cb139262bfa3402a9337035d21e8b897c3a79bbc45db32a1c4656e03800` |

Runtime payload comparison finds exactly three changed files: supervisor,
owner, original owner receipt. Other payloads and the kernel source manifest
are unchanged. Assembly reuses the verified engine without starting Ninja;
actual AArch64 ABI/dependency/source/inventory verification and archived
diagnostic-capsule verification pass. Diagnostic/security/public-release
limitations remain; no broader GPU license exception is introduced.

An old AMR's identical expanded staging/native copies were verified against its
sealed archive and removed, recovering595571204 logical bytes while preserving
the AMR/receipts. New packaging uses tmpfs, retains byte-exact archive/receipt/
portable-source export, and removes verified staging copies. Existing user
data and rollback packages remain; build disk stays above20GiB reserve.

## Actual Orange Result

Private evidence:
`/srv/wpe-build/chromium-pen/logs/diagnostic-orange-browser-fatal-20261030-d`.
The preceding `...-c.log` is a pre-ADB standalone-import failure, not another
injection. The earlier `...-b` failure/recovery remains documented separately.

- Fresh app8450, same boot and MiniApp1903/birth1310; WPE/user data preserved.
- Real Mali-G52 WebGL/readback, trusted input, scoped mappings, renderer packet
  and retained DRM pixels pass before the one injected fault.
- Actor returns EIO/fault2/status3, all9 controls closed, no close error, exit0.
- Browser cleanup: gone1, code143, raw status15; Weston: gone1, code134,
  raw status6. Supervisor sends native `stop` with consumers_gone1.
- Native owner sees refcount0 on each removal check, removes the three owned
  modules normally, writes complete/released ACK. Generation1 alone reports
  `presented=1 released=1`, result93/crash/not_requested; no CPU retry/reload.
- All GPU modules/node/temporary platform disappear, rail4 baseline restored,
  taint4096 unchanged, framework PID/birth and DRM primary preserved. Browser
  plane is detached; test processes, staging, app8450 and forward are removed.

**No positive-ref wait occurred on this device trial.** It therefore cannot
prove the previous retained-owner cause was a transient reference. That cause
remains bounded by the older evidence; deterministic host tests exercise the
new wait and rejection paths.

The strict final guard catches an additional kernel line:
`owned GPU power-off failed=-5`. It follows physical-off/software-drain0 and
precedes native module return. The receipt remains `outcome=failed`, even though
`restored=true` and the native terminal/release proof exists. Do not allowlist
this error or promote the receipt as complete fatal acceptance.

Source inspection finds `pen_mali_pm_power_off_locked()` returns the latched
client error before checking an already unpowered context; the generic Rockchip
callback then logs an off failure. Domain/provider ownership and full fatal
retirement must be proved before changing that path. A new kernel cohort is
needed if its teardown semantics change; do not clear the original FAILED/error
latches or treat arbitrary EIO/provider failure as successful cleanup.

## Tests And Next Gate

- Actual production LinuxOperations IO/control tests:54 cases across both
  profiles under ASan/UBSan, including stop/retain, invalid counts, identity and
  binding changes, busy deadline, final-sleep release and one nonforced syscall.
- Actual supervisor translation-unit tests exercise real groups, descendants,
  TERM/KILL, EINTR/ECHILD/EIO, decoded status and strict release ACKs.
- Native coordinator10 tests, actor12 tests, sealed admission19 tests and final
  fault-runner16 tests pass. The added standalone-import case is rerun after
  the full suite's earlier fault-suite stage.
- Full `npm test` exits0 with the build venv, explicit new owner/AMR and pinned
  `PEN_MPP_SOURCE`; optional source suites retain declared skips. `npm run check`
  exits0 with existing CLI advisories. This is not whole-engine sanitization.

Preserved failures: the first full run used system Python without pyelftools;
the second exposed a host timing assertion comparing floor(milliseconds) with
floor(time difference), which may differ1ms. Its assertion was corrected without
changing production timing. The third full run passes. The initial focused
archive test correctly rejected an obsolete default owner seal; the fixture now
selects the newly qualified archive, without widening admission.

Evidence SHA256: Orange receipt
`283cad928532662ec4a37bdb9c4d7ecd0e780adfb83fbf38b4f5514cc1813fec`;
terminal log `d7a5a74098715ca4aa9db88fd70e5e0fb23dbcecbdc1fd92d33c1c0caff3f6d0`;
final kernel `95c3e27cc95de639f2b7f14a4ef41bcbaccd48f8cc57f11548fe7d099481d1aa`;
full test log `1abbf6d1e7ebd02b6192b96e3d010d3e8a388807812105372d0662c7a0efcbd0`.

Next qualify genuine post-retirement power-off cleanup and its failure cases,
rebuild/export the matching GPLv2 source and module cohort, then test both
targets. Do not run unchanged fault trials merely to obtain a quieter log.
Normal reset, active-browser suspend/endurance and full GPU completion remain
separate gates; no Orange result substitutes for Y02.
