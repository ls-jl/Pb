# Stock Mali Bind And Teardown

2026-10-28. The receipt-bound full g17 candidate has now been loaded on the
actual Orange and Y02 stock kernels. Both identify the GPU, bind the nonce-owned
platform object, create `/dev/mali0` and return normally through reverse module
removal. This is the first bind/teardown stage, not browser GPU acceptance or a
complete ABI, fault-recovery, suspend or public-release qualification.

## Exact Inputs

- Source/link baseline: `dacc499`; the driver and helper bytes are unchanged
  from [the full stock-target link](CHROMIUM_MALI_STOCK_MODULE_LINK_STATUS.md).
- Mali module SHA256:
  `ea8470d911f7f0e9dd8fd589e6174b13fa9a810b020d236b9669b854eaa1eade`.
- Power helper SHA256:
  `32958bd3db730eb886df3eaeca2dd3ef1cb7840df84d0e821fb1a7f063f456af`.
- Platform helper SHA256:
  `5d133b3e20412c220dc5016d709132b4157e773693ca571a1f04891614e58d93`.
- Per-device boot/version/layout witnesses and actual export tables are checked
  independently. Matching release strings alone never admit a candidate.

The link receipt's `driver_loading_allowed=false` remains a build-stage fact;
it is not rewritten to manufacture acceptance. A separate explicitly enabled
reversible experiment binds its exact artifacts and per-device evidence. No
CRC/vermagic override or replacement kernel is used.

## Device Evidence

Evidence directories below are under `/srv/wpe-build/research/mali-g17/` and
contain local private receipts, not packaged or committed raw device logs.

| Device | Evidence directory / nonce | Outcome |
| --- | --- | --- |
| Orange `MEB0400008900794` | `stock-mali-orange-trial-20261028-a`, `3077a955a1eefe3c` | Bound and restored; all six init/exit operations finish0. |
| Y02 `MEA2300009007113` | `stock-mali-y02-trial-20261028-a`, `883da745e0764409` | Bound and restored; all six init/exit operations finish0. |
| Y07 `7G12000010905426` | No replacement-driver trial | Existing stock driver untouched. |

Both logs identify `arch 7.4.0 r1p0` and `Probed as mali0`. Orange temporarily
creates a guarded platform device despite the unchanged disabled DT node. Y02
borrows and restores the same enabled/unbound platform device and override.
Both use native allocator fallback because there is no configured external
memory-group-manager. The missing optional `power-off-delay-ms` warning remains
in the evidence; it is not a kernel `WARNING`/Oops.

Boot and MiniApp PID/birth identities remain unchanged. Shared regulator consumer
counts return to baseline; no unexpected taint or new kernel fault is detected.
Only this trial's three modules and nonce temporary files are removed. No browser,
touch stream, plane, user data, persistent DT or system module is changed.
The receipt's cleanup result covers those explicitly sampled fields and owned
resources, not every field in the borrowed kernel device. The repeat-load result
below demonstrates why that distinction matters.

## Userspace Probe And Repeat-Load Failure

`stock-mali-orange-probe-20261028-b`, nonce `b296c79c433743ea`, runs the verified
runtime's existing probe under the actual loaded KO. It reports ARM EGL1.4,
`Mali-G52`, OpenGL ES3.2, successful shader/readback and linear DMA-BUF export,
GBM mapping/import and framebuffer creation. All operations and reverse removals
finish0, and the separate small userspace payload is removed. The probe does not
commit a plane or run Chromium; this is not browser/physical-scanout acceptance.

`stock-mali-y02-probe-20261028-b`, nonce `567fac7cafe96623`, fails before Mali or
the userspace probe: the previously admitted platform helper now returns EINVAL.
The owned power helper is normally removed and no trial module remains. Do not
count this as Y02 userspace acceptance or overwrite the failed receipt.

Actual `kbase_device_misc_init()` widens `dma_mask` and `coherent_dma_mask` to
the GPU PA width. The v3 platform helper did not save/restore those values on
returning a borrowed stock device. A production-helper fixture reproduces the
failure after widening to40 bits: the return assertion fails and the next strict
32-bit admission cannot succeed. `stock-mali-y02-dma-boundary-20261028-c`, nonce
`d7054cf903b1e0ba`, independently observes both live rejected values as
`ffffffffff`. Its failed operation is terminal and its only loaded power helper
is removed. BusyBox insmod emits two initializer rejection lines within this
one completed host submission; these are not successful admissions or concurrent
retries. No force or relaxed mask gate is used.

The v4 repair saves the original pointer and values under the device lock. Only
the nonce-owned, unbound release path restores the masks before giving back its
guard/module pin. A changed backing pointer returns EUCLEAN and retains ownership;
it never writes through an unknown pointer. Both normal release and probe-failure
guard restoration use this rule. It does not relax the initial32-bit admission.
Four ASan/UBSan scenarios cover ten repeated returns, the direct unwind path,
aliased masks and changed-backing refusal. The older artifacts stay frozen.

The v4 helper build is `helper-module-t462h1qn`; platform SHA256 is
`f0b1d53bb1fffc14ba80dc3e8c860f8a84ead7ee2bbc5a2c94d39387e0d7562a` and its
receipt SHA256 is `1bd3a23d3d0619c712532b744b60f2d21b9a2968fc549429d28782713e709765`.
Power-helper bytes and all interface headers remain unchanged. Input-bound
relink `stock-mali-module-ufwa8ixg` retains exactly the same full Mali KO hash;
receipt SHA256 is `a2442fc7f4068955562b54919728e4d89ec6105e7d3cbeb262d3cfec2581da1c`.
No unchanged native aggregate or complete kernel is rebuilt.

Orange `stock-mali-orange-v4-probe-20261028-d`, nonce `0c3a8362f89e30d6`, passes
the same real userspace probe and normal teardown with v4. Y02 is normally
rebooted only after verifying no trial modules or browser processes remain;
that clears the earlier RAM-only mask change without writing boot/kernel/DT.
Its new boot ID is `93a6d3fb-aeb5-46c2-bd8b-c1fbf63b8d3a`, with the same verified
stock boot-image hash. `stock-mali-y02-v4-probe-20261028-d`, nonce
`8a7d945eed5e27da`, then passes the actual Mali-G52/EGL/GLES/GBM probe and owned
cleanup. Without another reboot, `stock-mali-y02-v4-repeat-20261028-e`, nonce
`4d4b3c93cdf80fa3`, passes the full bind/probe/return again on the same platform
object. The strict32-bit readmission demonstrates the DMA masks were restored;
the first post-reboot pass alone would not have proved repeatability.

## Actor And Tests

`chromium/tests/stock_mali_trial.py` is separate from the helper-only actor; the
latter still cannot load Mali. The new actor rejects Y07/unknown serials, verifies
all linked inputs, stock metadata, helper pairing, imports/namespaces and live
boot/layout identity before mutation. It uses normal `insmod`, never modprobe.

Each operation has a detached PID/birth and atomic completion receipt. A timeout
keeps the same task and its dependencies; absent sysfs is not termination. Removal
requires matching module build-note/inode, current boot, live state, zero refs,
terminal jobs and the matching platform nonce. Normal cleanup runs Mali, platform,
then power helper, and compares actual restored state. An unresolved operation or
cleanup failure remains an explicit failure, not a claimed restored device.

Nine actor regression groups cover candidate mutation, helper/scaffold mismatch,
serial/CLI refusal, pending-job removal, nonce changes and actual removal logic.
They also cover changed userspace payloads, manifest ambiguity and path escape.
They are registered in `npm test`. Hardware receipts exercise the real loader and
driver; neither source assertions nor these unit tests substitute for that result.
The current real-driver actor requires platform v4; do not replay the historical
v3 receipts as new trials. The helper-only actor preserves its separate scope.

Final `npm test` finishes exit0 with `check_repo: all checks passed`; log:
`/srv/wpe-build/chromium-pen/logs/stock-mali-bind-dma-npm-20261028.log`.
`npm run check` exits0 with the existing cnpm recommendation. The initial
DMA-return fixture failure and later ASan/UBSan passes remain distinct evidence.
The separate local `stock-mali-v4-final-audit-20261028.json` binds the final three
probe receipts and same-boot Y02 repeat; its timeout filter explicitly excludes
the unrelated WiFi function name, not real GPU/kernel faults. No engine, JSAPI
or AMR is rebuilt/deployed by this driver-only batch, and none is claimed tested.

## Next Gates

Advance actual Chromium composition/WebGL and scoped-library observations using
the v4 helper and its input-bound link receipt. Do not loosen admission to
accept leftovers from a previous trial. Complete PM,
suspend/resume, active-work close, failure unwind and retained-owner recovery.
Do not rebuild unchanged modules or call node creation a working browser. The
full UI/input/media, corresponding-source and public-release goals remain active.
