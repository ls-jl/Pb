# Stock GPU Supply Owner Prototype

2026-10-26, initial `7f98596` batch follows `9114543` and
[the stock-kernel boundary audit](CHROMIUM_STOCK_GPU_KO_STATUS.md). That batch
implements the backing-resource owner, **not** the provider/alias or Mali probe
integration. No driver is installed, no GPU power operation is performed and no kernel/DT is
modified. The full GPU-first Chromium objective remains open.

Current follow-up: [the provider/alias bridge](CHROMIUM_GPU_SUPPLY_PROXY_STATUS.md)
is implemented and object-compiled. Real registration, Mali integration and
loadable-module/device admission are still pending. The hashes below retain
their original backing-owner-only scope.

## Implementation

`chromium/kernel-compat/pen_gpu_supply.c` and `.h` provide an independent GPLv2
helper module source. Its API uses public device, module, regulator and mutex
interfaces; it does not access private OPP/regulator fields or require the three
managed-kernel APIs. The full GPLv2 text is already supplied at
`chromium/driver-patches/LICENSES/GPL-2.0`; per-file SPDX declarations apply rather
than the repository's default MIT license.

The helper must remain **separate from Mali**. A Mali module statically linked
to its own provider/consumer ownership guard would prevent ordinary removal.
The intended later ordering is Mali consumer teardown, then helper removal.
Callers use normal module dependencies, or hold an equivalent module reference
across every API call. The retained owner guard is not a substitute for keeping
the caller's function-pointer/module reference valid through the return path.

- Acquire helper-module and device references before backing-resource IO.
- Reserve `(OF full path, mali|mem)` before lookup, including while lookup is
  still in progress. Recreated devices cannot bypass an existing reservation.
  At most eight owners exist; closed successful owners leave no registry entry.
- Serialize actual enable/disable/voltage IO per owner. An enable is one owned
  logical hold, not a reading of whether another consumer powers the rail.
- Treat mutation failures as **unknown**. The previous actual-kernel witness
  proves a negative return can mean either consumed or unconsumed references.
  Do not retry, put, change voltage or attempt another enable after quarantine.
- On normal close, return this owner's enable, release its regulator/device/
  helper refs and free its state. On error, transfer the caller's handle into
  the bounded registry; independent heap state and pre-acquired references stay
  alive until reboot. An unknown rail is not reported physically off or cleaned.
- Read-only voltage errors do not themselves imply a mutated enable state.
  Quarantine preserves the first mutation error and emits one device diagnostic.

Callers must stop new calls and drain all borrowed references/provider callbacks
**before** `pen_gpu_supply_put()`. Internal serialization is not protection for
an already-freed pointer or arbitrary concurrent double-close. No asynchronous
retry worker or late module pin is introduced.

## Tests

`test_gpu_supply_owner.py` compiles the unmodified production helper with
instrumented Linux boundaries under ASan/UBSan. Nineteen scenarios cover normal
IO, idempotent enable/close, zero-enable disable refusal, mutation failures before
and after consumption, voltage/read errors, module-going/OOM/get failure,
duplicate and recreated devices, reservation during blocked lookup, eight-owner
capacity, a blocked operation holding its real mutex, two independent rails,
close-initiated failure and100 complete normal acquire/enable/close cycles.
This test is included in `npm test`.

`test_gpu_supply_real_regulator.py` additionally includes seven **unchanged**
functions from the pinned non-Android Linux regulator source. Ten ASan/UBSan
scenarios execute the actual helper and actual enable/disable control flow:
normal and shared-rail cleanup, provider/notifier/load/coupling/upstream errors,
plus enable failure and failed upstream rollback. The post-consumption shared
case keeps the other user's reference and does no subsequent provider IO.

Provider hardware, notifier responses, locks and resources remain fixtures;
voltage-framework internals and actual module unloading are not covered by the
joint test. Intentional quarantine is containment, not power recovery. These
results do not certify a GPU driver or hardware.

```sh
python3 -B chromium/tests/test_gpu_supply_owner.py
python3 -B chromium/tests/test_gpu_supply_real_regulator.py \
  --source-root "$G17_SOURCE" --work-dir /srv/wpe-build/research/mali-g17
```

## ARM64 Source Build

The existing `compile_g17_candidate.py` gains explicit `--target supply-owner`.
It copies only this project's helper, prepares isolated headers/config, applies
**no** kernel or Mali patches, and produces an aggregate object, never a KO.
Existing g17/managed/OPP targets keep their original patch scopes. New staging
and import tests reject unreviewed hardware APIs, force-disable and managed OPP
imports;19 controller tests pass.

With the pinned GCC10.3.1 archive/tree, original inventoried config and six jobs,
the final build is `/srv/wpe-build/research/mali-g17/compile-only-eyqo9tpk`.
Config SHA256 stays
`be1316e388224bbdb7c44005e7fcacbee34949d98909f337a9149b7cde777076`.
The AArch64 object SHA256 is
`84604c59d3325bb8f7edb1edc100cc6262f987b1c00d52f8fb8e6e6934fbcf54`.
Source/config/controller/toolchain post-build integrity checks all pass. Its20
external kernel APIs occur in the previously verified Y02 stock export records;
`__this_module` is the separate final metadata dependency, not a kernel API.
No modpost, stock layout/config closure, versioned-CRC or load/unload result is
claimed. The earlier `compile-only-4sqyle73` has identical object bytes but
predates the new explicit import allowlist, and is not the final controller run.

```sh
python3 -B chromium/scripts/compile_g17_candidate.py --target supply-owner \
  --source-root "$G17_SOURCE" --config "$G17_PREPARED_CONFIG" \
  --build-root /srv/wpe-build/research/mali-g17 \
  --gcc-root "$PINNED_GCC_ROOT" --gcc-archive "$PINNED_GCC_ARCHIVE" \
  --historical-config --jobs 6
```

## Next Integration Gates

1. Add the regulator provider/alias layer, obtaining physical sources before
   alias publication. Preserve native voltage enumeration, constraints,
   calibration and thermal behavior. Never equate physical rail-on with this
   virtual owner's enable reference.
2. Explicitly separate virtual-consumer release from an unknown retained
   physical return. Surface the real error; do not claim successful hardware
   power-off or use a false-success callback to hide unresolved ownership.
3. Verify provider/client/device/module lifetimes through actual regulator-core
   registration, lookup, OPP helper/table teardown and alias removal. Retained
   physical resources must have no references into freed Mali state.
4. Connect only an explicit stock-module driver variant. Replace legacy retry
   assumptions rather than layering this helper underneath unsafe old retries.
   Keep calibration, thermal control, monitor/IRQ/work drains and scoped device
   admission. Do not silently select the managed-kernel variant.
5. Build complete modules, verify actual per-SKU kernel/layout/DT/namespace/ABI
   closure, then run bounded load/probe/Mali/Chromium/idle/close/unload tests.

Y02 and Orange are online for this batch's read-only preflight. Both remain
stock AArch645.10.160 with no Mali/helper node/module. Y02 retains boot
`747cbac4-ff6c-4504-9f7d-892324d9a37c`/MiniApp216; Orange is newly rebooted at
`c3f74a6d-5921-4c9f-b8ca-3d2d715ed04e`/MiniApp2103. Both taint0, no test browser
or Weston. Y07 is offline. WPE/user data and unrelated worktree changes remain
untouched. No new runtime/AMR or module has been deployed.

## Orange And Final Validation

Orange's active B-slot32MiB copy is verified against the device SHA256
`7a18773f0b319a9d67a5768ec04607b5d52976c27f6ad3b102a6fde8989c63c9`.
The extracted Image matches its FIT SHA256
`ec6bb49633f8041467bebd949231ccd1f7c50d3682b862a1437e2fea94841459`.
The host-only inspector uses libfdt built from the pinned reference sources;
no parser/tool is installed on the pen. FIT hash verification is not RSA
signature verification. Private evidence root is
`/srv/wpe-build/research/mali-g17/stock-orange-20261026-b`.

The actual reader finds8521 export records with7699 live-function anchors.
All20 helper kernel API imports are present; only aggregate `__this_module`
metadata remains unresolved, just as on Y02. The two kernels' different export
counts independently rule out inferring identical builds from `uname -r`.
Neither Image yields a config through the reference `extract-ikconfig` script.
The observed export tables immediately precede their name strings, leaving no
room for the expected per-export CRC arrays under the reference linker layout;
this is consistent with MODVERSIONS being off, not recovery of the full config
or a substitute for actual module/structure compatibility checks.

Final source/receipt evidence:

| Evidence | SHA256 |
| --- | --- |
| `compile-only-eyqo9tpk/receipt.json` | `85285668c52daffb91f51c3520a8503e560876ae6f191ea1865c0ee4f0a1660c` |
| `compile-only-eyqo9tpk/compile.log` | `54e3a9b4d6341de8034f4c94d4310c4dedaf0d0b9ac320df6786c5cca44f473f` |
| `mali-g17/supply-owner-20261026-c.json` joint fixture | `3cf79603663c2d2b4c5d59d90fd98a64353edf4c54fc09dcdfd5dc0a0b81437c` |
| Orange `acquisition.json` | `f5d383e361c86d50e41236958be174e93e820d4f5c12aeb09477abb78a9ad6b1` |
| Orange `exports-supply-owner.json` | `5de8ef965f59b29077c5fffd8e6622699ae79fe1fc1b5d70680cc436f28d9298` |

`npm test` exits0 with all repository checks passing (three existing skips).
Log `/srv/wpe-build/chromium-pen/logs/stock-gpu-owner-npm-20261026.log`, SHA256
`6cd5c978ddcd7c12b5d2405b9aef39076352fce729463f790fd4296606e2475a`.
`npm run check` exits0 with the existing optional cnpm recommendation; log
`stock-gpu-owner-check-20261026.log` in that directory, SHA256
`3216266c083169bcf4cc567579a5ebbf543f432270df038a42f612abb6d514d3`.
Both online devices retain the recorded boot/MiniApp identities and taint0,
with no helper/Mali/DT-enabler modules or WPE/Chromium/Weston processes introduced.
