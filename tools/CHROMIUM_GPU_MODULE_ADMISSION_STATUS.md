# Stock GPU Helper Module Admission

2026-10-26, follows the [provider/alias implementation](CHROMIUM_GPU_SUPPLY_PROXY_STATUS.md).
This batch tests a **separate supply helper**, not a Mali driver. Loading the
helper does not enable a GPU, prove the whole kernel ABI or accept Chromium GPU
rendering. It does not install a MiniApp or alter WPE/user data.

## Reproducible Inputs

The non-Android G17 source remains at revision
`acdf68dc443a7c9a68be769abc6cf4d85617f283`. The inventoried preparation config
SHA256 remains `be1316e388224bbdb7c44005e7fcacbee34949d98909f337a9149b7cde777076`.
The pinned Arm GCC10.3.1 archive and all extracted toolchain files are checked
before and after building; no source kernel config/cache is edited.

`compile_g17_candidate.py` retains object-only behavior by default. Complete
helper linking requires all of:

```sh
python3 -B chromium/scripts/compile_g17_candidate.py \
  --source-root "$G17_SOURCE" --config "$PREPARED_CONFIG" \
  --gcc-root "$PINNED_GCC_ROOT" --gcc-archive "$PINNED_GCC_ARCHIVE" \
  --target supply-bridge --historical-config --jobs 6 \
  --link-helper --reference-symvers "$COHERENT_REFERENCE_SYMVERS" \
  --readonly-probe
```

The export dump is the existing coherent **reference build's** Module.symvers,
SHA256 `cd77b7755c0d118e8e7e0d8ddebc27e49e7037d15abbb05bfe830e12da0c453d`.
It is not original stock metadata and must never be labeled as such. Kbuild
warns that the preparation output lacks its own Module.symvers; the explicitly
pinned extra dump resolves imports/dependencies. Stock exports are separately
checked against actual firmware Images. There is no CRC/vermagic rewriting,
force-load or new built-in OPP API.

Initial isolated output: `/srv/wpe-build/research/mali-g17/helper-module-a9duaeut`.

| File | SHA256 |
| --- | --- |
| `pen_gpu_power.ko` | `e966efcd7ab657b727ab3c1b47bc3c83bc16bfd5841f66504f470a9957c9513b` |
| `pen_gpu_probe.ko` | `711417d99fa59c4918475425b09789e42d56d0c67024077d143e04d4f8b259ae` |

The diagnostic follow-up `helper-module-trerbp18` adds registration/teardown
reference logging only. Its helper SHA256 is
`00015fa2969d5e799694c925e8279fcd77f0712d3a62eac7817dfe4b0cc9f299`;
the probe is byte-identical. Both receipts retain source/config/controller/
toolchain checks; their SHA256 values are `bb4a6f4a07ab3c31ac515087de876119368932da87e0328991c7beb0b49dca41`
and `56f94c8a59127d2003c1f5a1f3f02a300ec2383eeefbe114b349bf63c9755c8f`.

Both use naturally generated `5.10.160 SMP mod_unload aarch64` and GPLv2.
The helper's initializer is exactly `mov w0, 0; ret`; loading it alone performs
no registration, regulator operation, device creation or hardware access.
The opt-in probe is excluded from ordinary builds and packaged runtimes.

## Resident Scaffold And Read-Only Probe

Both online pens supply `/system/lib/modules/fake_keys.ko`, SHA256
`8abc96fb83c27bfe5c76324d8d779c406d00d5ef64276df2c79650b5877ef023`.
Its build-ID note also matches the **loaded** module on each pen. The ELF
inspector compares the whole640-byte module descriptor with only the embedded
name neutralized, and checks init/exit relocations at344/600. Its checks do not
establish all `device`, regulator, locking or Mali ABI boundaries.

`pen_gpu_probe` refuses default loading. Explicit `readonly_probe=1` and a
16-hex trial token are required, as are an enabled, existing, unbound
`ff320000.gpu` platform device. It exercises real provider registration, supply
alias lookup, voltage enumeration/readback and teardown through public APIs.
It checks that the returned consumer's driver data is the exact proxy, and
that neither logical nor physical owner has an enabled lease. There is no
enable/disable, voltage-setting, DT mutation, clock or MMIO call in the probe.

Orange's GPU DT node is disabled and has no platform device, so its first scope
is empty-helper admission only. Y02 has an enabled/unbound platform device and
can additionally exercise the explicit read-only probe. Neither case warrants
blindly loading the older unsafe Mali/DT helper pair.

## Trial Ownership And Checks

`chromium/tests/gpu_module_trial.py` only accepts the three authorized serials.
It verifies transferred hashes, architecture, exact release, resident scaffold,
pre-existing module absence, boot and MiniApp PID/birth. Admission/removal jobs
publish their completion atomically. An observation timeout is not termination:
the actor rechecks the same job and never launches rmmod concurrently with it.

Normal removal requires the expected build note, sysfs inode, live state and
zero references. Probe removal precedes helper removal. Provider nodes, shared
rail users, new kernel warnings and the probe's nonce-tagged exit status are
checked; rmmod returning0 is not by itself sufficient. Unresolved jobs/modules
retain their evidence and cannot be reported as cleaned. No force removal,
kernel-log clearing, taint clearing, MiniApp suspension or persistent file is
used. Out-of-tree/unsigned taint can persist until reboot even after normal
module removal; unexpected newly added taint is a failure.

Private evidence root:
`/srv/wpe-build/research/mali-g17/module-admission-20261026-e`.
Real ARM64 ELF inspection fixtures, compiler opt-in guards and actor completion
checks run separately from hardware trials. Owner/provider fault tests execute
the production C implementation under ASan/UBSan. Full Mali power mutations,
native nested locks/notifiers, GPU/Chromium rendering, suspend and repeated
driver unload remain separate required gates.

## Device Results

| Device / trial | Measured result |
| --- | --- |
| Orange `orange-empty-a` | Failed launch transport: background shell disappeared without completion; no module or taint change. Original failed receipt preserved; later authoritative checks remove its owned temporary files. |
| Orange `orange-empty-b` | Initial helper really loads/live/refcnt0 and normally unloads; no provider/rail-user/MiniApp change. Expected taint0→4096 remains. |
| Y02 `y02-empty-a` | Same empty-helper load/unload pass, including transferred ELF/build-note/inode and job completion checks. |
| Y02 `y02-readonly-a` | Real alias identity1, 90 voltage selectors,825000uV; **teardown fails** with retained provider/helper. No power lease or voltage change. |
| Y02 `y02-readonly-b` | Diagnostic helper independently reproduces failure: registered refs4, closing refs5, still5 after one second; logical enabled0. Readback1000000uV after normal recovery reboot. |

The detached-launch repair uses nohup/setsid plus an installed-HUP-handler
handshake before the ADB shell exits. Its host subprocess regression executes
the actual command builder after its launching shell returns and checks the
real exit code and0600 completion. A missing job is never relabeled an insmod
failure, and neither failed native provider receipt is rewritten as passed.

### Actual Stock Debug-Consumer Cycle

The native provider has `open_count=1`, `use_count=0` after our probe's consumer
is released. Its debugfs consumer has the provider's own name; no external
client or enabled lease accounts for it. Merely increasing the reference
threshold or the timeout is not a fix.

The matching stock Image's actual call sites establish:

- `rdev_init_debugfs()` calls `regulator_get()` and retains that consumer.
- `regulator_unregister()` calls `device_unregister()` but does not first
  release that debug consumer.
- `regulator_dev_release()` contains the debugfs removal/`regulator_put()`
  logic, which cannot run while the debug consumer itself retains the device.
- The class and parent-child klists also acquire ordinary device references.
  The original host registration fixture modeled neither klist ownership nor
  the debug consumer; its refcount2 assumption is not a native admission proof.

Witness `regulator-debug-lifetime.json` SHA256:
`af933e2fa76a2283ff9d10b8e200c52c97b7d22d6303a9c829a91d6983447557`.
It binds the actual stock Image, per-function code hashes/call targets and the
read-only native debug snapshot. We **did not** call unregister past the failed
guard to manufacture a kernel warning, manually put an opaque reference,
force-unload a module, write debugfs controls or modify the running kernel.

A new `native-registration-refs` fault case makes the production provider
retain the observed registration-owned references without power IO or guessed
puts. It runs with both the alias boundary and unchanged native alias functions,
under ASan/UBSan (14 scenarios each). This is a negative guard regression, not
a replacement for the actual native lifecycle failure recorded above.

Two normal Y02 reboots recover the deliberately retained helper between/after
the two distinct probes. Both recovery receipts preserve the original failures.
Final Y02 boot is `e9442af7-daa0-4c9b-84af-805f71b499a8`, MiniApp221,taint0;
Orange retains boot `c3f74a6d-5921-4c9f-b8ca-3d2d715ed04e`, MiniApp2103,
taint4096. Both have no trial directories, helper/Mali modules, virtual
providers or browser/Weston processes. Shared rail users remain4. Y07 is offline.

### Next Stock-Only Route

Do not repeat the same provider experiment or declare all KO approaches
impossible. This provider route is not deployment-ready on the measured stock
kernel. Keep its source/negative evidence as diagnostic material, not runtime.

The next implementation must evaluate independent backing-supply ownership and
module-local OPP/voltage/clock sequencing without registering a new provider or
requiring new built-in APIs. Preserve Rockchip calibration, read margins,
thermal handling and multi-supply validation. In particular, registering an OPP
custom callback without the core's regulator data is not safe: the stock
`_set_opp_custom()` dereferences `set_opp_data`, allocated by regulator setup.
Do not replace one ownership bug with that null-data path. A source-only vendor
debugfs fix can be published separately, but is not a requirement to flash or
replace the user's stock kernel.

## Repository Checks And Delivery Boundary

Full `npm test` completes all repository checks. Log
`/srv/wpe-build/chromium-pen/logs/stock-gpu-modules-final-npm-20261026.log`,
SHA256 `c2546eec2d099e5191d55ce6df221453aefe0e3bebc9110328af4ba0f57a11f0`.
The subsequently added14th registration-reference negative case is separately
rerun with production owner/provider code and unchanged native alias functions
under ASan/UBSan. Its joint log SHA256 is
`1c37f39f2401d4f92b011335357110be684e1fad7f7b445791ca6eb673dae26a`.
Current ELF inspection fixtures (4), actor tests (6) and compiler guards (22)
also pass. `npm run check` exits0 with the pre-existing optional cnpm advisory
and Node deprecation warning, not a newly clean CLI diagnostic.

No engine/runtime/AMR is replaced. Kernel KOs are diagnostic build outputs,
not published/staged browser components. The tested ELF hashes bind the
specific builds above; the later explanatory source comment does not represent
a fresh binary or current whole-browser GPU acceptance. WPE rollback, user data
and unrelated worktree changes remain untouched. The complete adaptation goal
is still active.
