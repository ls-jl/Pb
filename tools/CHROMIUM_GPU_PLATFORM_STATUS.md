# Stock GPU Platform Admission

2026-10-26. Follows the [direct supply owner](CHROMIUM_GPU_DIRECT_OWNER_STATUS.md).
This batch creates and removes a guarded platform device over Orange's disabled
stock GPU node, without changing DT status. It is **not a Mali bind, powered
GPU, `/dev/mali0`, shader, Chromium GPU or complete adaptation result**.

## Production Source And Admission

`chromium/kernel-compat/pen_gpu_platform.c` defaults to refusal. Explicit
admission requires an RK3562 board, the exact compatible `/gpu@ff320000` node,
disabled status, no existing platform device, a 16-hex trial token, the measured
0xff320000/0x4000 MEM resource, three named IRQs and 32-bit DMA masks.

The kernel allocates the device and its release callback. A heap driver override
and suppressed device uevents prevent ordinary driver/autoload attachment.
Registration mirrors public `of_device_add()` semantics using exported
`device_add()`; it does not rename the aliased device name or mutate DT flags.
The exported nonce-bound getter returns a device reference only while unbound
and guarded. Borrowers put the device before releasing their symbol/module pin.
Normal removal only unregisters the helper-owned device. Unknown binding or
ownership changes are retained and reported, not forcibly unbound.

`pen_gpu_probe` version `readonly-3` can borrow this device on Orange. It still
only reads the independent supply owner and closes it; no regulator lease,
voltage, clock, IRQ handler or GPU register is programmed. The enabled-node Y02
path does not create a device. The failed virtual provider remains opt-in and
must not be repeated as a default probe.

`inspect_stock_platform_abi.py` decodes selected real stock ARM64 instructions
and compares their field accesses with the candidate ELF's layout array. Both
audited stock Images agree on all 16 selected fields, including device size744,
platform size824, override808, mutex128 and kobject size64. The witness binds the
analyzer, Image, boot image and export receipt; the actor checks the current
active boot hash and banner. This is a selected-field admission check, **not
proof of the entire kernel ABI or compatibility with every 5.10.160 build**.

## Failure Preserved And Fixed

The first Orange control rejected before allocation because it compared
`of_node_full_name()` with an absolute path. This kernel stores the unit name
there. The host boundary was corrected to reproduce the real kernel behavior;
11 scenarios then failed against the original code. Production now resolves
the exact absolute path and separately checks compatible. Do not replace that
with a loose unit-name match or enable the persistent DT node.

## Exact Build And Results

Final isolated output:
`/srv/wpe-build/research/mali-g17/helper-module-svwxw26n`.
Pinned GCC10.3.1, historical preparation config and explicit reference symvers
are retained. The reference is not an original stock Module.symvers. There is
no CRC/vermagic editing, forced load, engine rebuild or AMR replacement.

| Input | SHA256 |
| --- | --- |
| `pen_gpu_platform.ko` | `b27f8a002e79925c9a8cb10e1c87918126c158e8326cb5fdf9cc613a86d12a4f` |
| `pen_gpu_probe.ko` | `a3ac21c21dbe08f0262aea280b8ec5337857927a3e91f725995a96ff483f9cd5` |
| `pen_gpu_power.ko` | `00015fa2969d5e799694c925e8279fcd77f0712d3a62eac7817dfe4b0cc9f299` |
| Build receipt | `726c7188e6c814bd576f0929796be43efbfa67c6aaeb895fea18fc1cd2a6330c` |

Private evidence root:
`/srv/wpe-build/research/mali-g17/platform-20261026-g`.

- `orange-register-a`: preserved failed initial path guard, full cleanup.
- `orange-register-b`: actual guarded registration and normal removal pass.
- `orange-owner-a`, `orange-owner-b`: complete owner read and reverse cleanup
  pass, including repeated registration cycles.
- `orange-borrow-pin`: native factory reference count is1 while borrowed;
  probe, factory and power then unload normally. Receipt SHA256
  `0591015f9d35f499a681dd7bc6825f9260f33549de61c34b7538bf6eaa8dc2a9`.
- `y02-owner-v3`: enabled stock-device read and normal close pass.
- `y02-factory-refusal`: existing Y02 device rejected before any load job.
- Y07 offline: no substituted result.

Fresh final checks retain both boot IDs and MiniApp PIDs2103/221, shared rail
users4 and existing out-of-tree taint4096. No helper module remains. Orange's
created device is absent; Y02's original platform device remains. DT status and
user data are unchanged; no reboot, MiniApp pause or kernel/boot write occurred.

Production helper ASan/UBSan covers18 scenarios, owner probe8. Four decoder,
six actual ELF inspection and nine actor tests pass. Full `npm test` passes
after the path correction; the final read-only borrow-ref actor assertion was
then added and its nine tests rerun. `npm run check` passes with existing tool
advisories. No packaging or physical GPU performance claim follows these tests.

## Next: Real Driver, Not More Unchanged Probes

Integrate explicit nonce-bound driver handoff while holding the factory/device
pin through Mali remove, then restore the guard before factory teardown.
Preserve system-owned Y02 device ownership. Validate calibrated one-rail power,
all four clocks, SCMI transition ordering, OPP/thermal and partial-init unwind
before loading a real driver. The platform helper must not become an arbitrary
sysfs override/unbind interface. Never replay the unsafe legacy KO pair or
solve lifetime errors with guessed reference-count adjustments.
