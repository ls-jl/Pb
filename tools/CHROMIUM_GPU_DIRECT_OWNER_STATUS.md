# Stock GPU Direct Supply Ownership

2026-10-26, follows `82823ff` and the
[failed virtual-provider admission](CHROMIUM_GPU_MODULE_ADMISSION_STATUS.md).
The independent backing owner now has a real native read/close result without
creating a regulator provider. This is **not** a loaded Mali driver, GPU power
transition, shader/browser test or completed GPU adaptation.

## Implementation And Safe Defaults

`pen_gpu_probe` version `readonly-2` adds an owner-only path using
`pen_gpu_supply_get/get_voltage/get_status/put`. It validates positive voltage
and an error-free IDLE owner, then releases the backing consumer, helper guard
and platform-device reference. It makes no GPU MMIO, clock, enable/disable or
voltage-setting call. No alias, virtual provider or global OPP table is created.

Both the module and `gpu_module_trial.py --probe` default to owner-only. The
actor also sends `owner_only=1` explicitly and requires the matching nonce-tagged
native ready marker. The old provider route requires `--provider-experiment`
and explicit `owner_only=0`; **do not repeat it on the measured stock kernel**.
The ELF inspector rejects `readonly-1`, unknown imports, missing peer APIs and
mutating supply calls. This prevents an older probe silently taking the wrong
backend. Version checking/import inspection is not full kernel ABI proof.

Owner `identity=1` means valid owner readiness, not proxy-alias identity or a
Mali hardware identity. Unused provider voltage-count/step fields are omitted
from the owner's receipt, not presented as zero supported selectors.

```sh
# Use the paired modules, selected pen's real stock export receipt and scaffold.
python3 -B chromium/tests/gpu_module_trial.py --serial MEA2300009007113 \
  --helper "$BUILD/pen_gpu_power.ko" --probe "$BUILD/pen_gpu_probe.ko" \
  --stock-module "$STOCK/fake_keys.ko" --kernel-exports "$STOCK/exports.json" \
  --output "$NEW_PRIVATE_RECEIPT_DIRECTORY"
```

## Exact ARM64 Build

Final isolated output:
`/srv/wpe-build/research/mali-g17/helper-module-f47ruf4z`.
It uses the existing pinned GCC10.3.1/source/preparation config and explicit
reference export dump described by the previous admission report. There is no
vermagic/CRC editing, new built-in OPP API or replacement kernel. All recorded
source/config/controller/toolchain post-build checks pass. The module remains
diagnostic-only and is not staged into any browser runtime or AMR.

| File | SHA256 |
| --- | --- |
| `pen_gpu_power.ko` | `00015fa2969d5e799694c925e8279fcd77f0712d3a62eac7817dfe4b0cc9f299` |
| `pen_gpu_probe.ko` | `3291280b835bda470336057c9074321c441725f97f6c4d0e3c2878d51eb29306` |
| Build receipt | `7d830941868ede27cf57c1fe619a394f7c9a42c0fae054a58e0ef265eda619c1` |

The final ELF's actual `owner_only` object initializer is byte01. The helper
is byte-identical to the previous diagnostic build; only the new probe changes.
Earlier intermediate outputs `helper-module-e4e17gmq` and `helper-module-p0rm0ksa`
are not the final defaulted candidate. Their evidence is retained, not silently
replaced with the final hashes.

## Native Results And Cleanup

Private evidence root:
`/srv/wpe-build/research/mali-g17/owner-direct-20261026-f`.

| Trial | Actual scope / result |
| --- | --- |
| Y02 `y02-owner-a`, `y02-owner-b` | Two intermediate owner-only native reads and normal probe/helper unloads pass, no provider or shared-rail user delta. |
| Y02 `y02-owner-final` | Final paired modules pass: owner ready,825000uV, both normal rmmod completions0, no remaining modules or virtual providers. |
| Orange `orange-owner-admission-final` | Expected preflight refusal `gpu_platform_absent`; no module/command job is submitted. Not a GPU capability rejection or native owner pass. |
| Y07 | Offline; no result substituted. |

Final Y02 receipt SHA256:
`60dca6ed9b8e8005b7f9681029732bec429f158aa9e16779a3fa5e699715c07f`.
Orange refusal receipt SHA256:
`dfe2fbae89689b5007362d7f98253829b758b8df1f69274ff94f8a023a2e67d6`.
Both retain their boot and MiniApp PID/birth: Y02
`e9442af7-daa0-4c9b-84af-805f71b499a8`/221/birth85 and Orange
`c3f74a6d-5921-4c9f-b8ca-3d2d715ed04e`/2103/birth1295. Shared rail users remain4;
out-of-tree taint4096 is recorded, not cleared. No reboot is needed in this batch.
No WPE/browser/Weston process, app/data, firmware, kernel or persistent DTB is
installed or replaced.

## Calibration And Clock Evidence

Read-only targeted GPU/OPP DT and calibration-cell receipts are separate from
the module trial. Do not commit raw firmware, OTP or device logs.

- Both online devices use one `mali-supply`, no `mem-supply`, and four named
  clocks: `clk_mali`, `clk_gpu`, `clk_gpu_brg`, `aclk_gpu`.
- Both expose300/400/500/600/700MHz OPPs. PVTM selects different named voltage
  variants: Y02 L2, Orange L1. Do not replace these with a common fixed voltage.
- The OTP byte containing MBIST data is **not** the cell value. Its phandle
  and `bits=<0 2>` select effective index1, hence the825000uV floor. Use the
  kernel NVMEM cell API or the full bitfield mapping, never raw-byte index17.
- Low-temperature DT protection is10C,5C hysteresis and925000uV minimum.
  Existing calibration/thermal behavior must remain in the new stock path.
- The `*-calibration-v2.json` receipts bind cell phandles, ranges and bitfields.
  Earlier `*-calibration.json` records describe raw bytes only. Neither receipt
  authorizes writing OTP or changing voltage/frequency.

## Next Integration, Not Completed Here

1. Wire the independent owner into Mali's real power callbacks and module-local
   DVFS sequencing; stop/drain callers before releasing their owners. Test
   mutation failures without retries or putting unknown-state handles. Preserve
   all four clock references and the existing delayed-work/PM cleanup fixes.
2. Keep the built-in OPP registry usable for devfreq cooling/metadata, but do not
   let its unchecked regulator teardown own the physical leases. A direct
   module-local transition must use current calibrated OPP voltage, proper
   voltage/frequency order and no higher-clock rollback after an unknown voltage.
3. Audit and adapt the Rockchip monitor too. Its initialization allocates
   `set_opp_data` only when the core regulator array exists; leaving a custom
   monitor callback while removing that array can dereference NULL. Neither an
   uninitialized custom helper nor a zero-count regulator trick is a solution.
   Preserve temperature limits and standard thermal cooling, not disabled DVFS.
4. Orange needs an owned platform-device creation path. Stock exports include
   `platform_device_register_full`, `platform_device_add_resources`,
   `of_device_alloc`, `of_address_to_resource` and `of_irq_to_resource_table`;
   `of_device_add` and `of_platform_device_create_pdata` are **not** exports.
   Evaluate the public registration path without changing DT status, with
   explicit DMA/PM, name/resource lifetime, no foreign binding, source/structure
   checks and removal of owned devices only. It has not been implemented or
   hardware-accepted; do not load the old unsafe DT/Mali pair instead.
5. Only then admit complete Mali load, node, EGL/GLES/GBM, Chromium rendering,
   suspend and repeated normal unload, followed by full input/media/performance
   and source/license release gates. Owner read/close is not GPU acceleration.

## Tests

`test_gpu_owner_probe.py` first reproduces the missing path and unsafe native
default, then executes the exact production owner probe/release plus owner/
provider implementation under ASan/UBSan: normal, read/lookup/allocation failure,
module-going, zero voltage and ten repeated close rounds. OF lookup, module
loading and real IO remain boundaries; native receipts above cover actual IO.

Full `npm test` log SHA256:
`5a31ead911bb6011622d574707ab65ab7d1e1ed2fadb3ef900e5dd2ea9eebb8f`.
Final CLI/default/metadata refinements are subsequently rerun with8 actor tests,
5 real ARM64 ELF fixtures and the production owner probe sanitizer test.
`npm run check` exits0 with its existing optional cnpm advisory/deprecation
warning. No fresh launcher, Chromium or AMR build/acceptance is claimed because
their source and packaged bytes are unchanged. The full adaptation goal remains
active.
