# Stock GPU Regulator Provider Bridge

2026-10-26, follows `7f98596`. This adds a GPU-local provider/alias layer to the
independent backing-supply owner. It is source/object and host-test evidence,
**not** a loaded Mali driver or GPU/browser hardware acceptance. No runtime,
AMR, system kernel, persistent DTB or user data is changed.

## Provider And Ownership

`chromium/kernel-compat/pen_gpu_proxy.c` exposes attach/status/detach. Normal GPU
regulator lookups are redirected only after the helper has acquired the original
backing source and registered its own named provider. Publication failure never
removes someone else's alias. Our alias writers are serialized; the stock API
does not itself protect against arbitrary foreign concurrent alias writers.

The module is now composed as `pen_gpu_power` from `pen_gpu_supply.o` and
`pen_gpu_proxy.o`. It must remain separate from Mali to avoid self-reference
cycles. Read-only voltage-count/list/linear-step operations were added to the
owner; these preserve the source's discrete enumeration and step. Unsupported
or malformed enumeration fails before alias publication, rather than guessing
voltages. Registration does not request boot-on, always-on or initial voltage.

Two lifetimes are explicitly different:

- The virtual provider aggregates the GPU clients' logical enable leases.
- The backing owner holds one real regulator consumer reference. On a mutation
  failure, that independent owner retains an unknown physical return until
  reboot, never retrying or putting it as if it were known disabled.

A virtual disable can relinquish its lease after the physical return fails;
this is **not successful physical power-off**. Provider status becomes ERROR,
`pen_gpu_proxy_get_status()` exposes the original failure, and detach returns
that error. Mali/supervisor integration must check these results, not equate the
regulator framework's logical release with successful power cleanup.
Voltage writes additionally validate native readback/selector mapping. A
post-write verification failure quarantines the backing owner without trying
an unverified voltage rollback.

## Teardown And Delayed References

Detach consumes the caller's handle, blocks new backing IO and removes only
its own alias. Callers must first stop lookups and drain their consumer handles;
this is not a general hot-unplug protocol for arbitrary foreign clients.

A public `rdev_get_dev()` reference keeps the device alive. With no users, its
registration plus our temporary sentinel account for two kobject references.
The helper only **reads** this public lifetime count; it does not alter opaque
regulator enable/use counters or OPP fields.

The pinned Linux `device_link_release_fn()` releases supplier references on
`system_long_wq`, after SRCU synchronization. Consequently, even correct
`regulator_put()` can leave temporary references. An initial immediate check
incorrectly retained seven otherwise complete test cases. The new test first
reproduced those failures, then verified the fix:

- Wait only for this provider's references, with a monotonic one-second deadline
  and2-4ms sleeps. Do not flush an unrelated system workqueue.
- Close promptly once deferred references retire; do not always sleep a second.
- If references or logical leases remain, retain provider/root/owner state
  independently of Mali, remove its alias and report failure. Never unregister
  an active provider or claim that retained resources are cleaned.
- Normal cleanup uses the built-in regulator/root-device release functions;
  there is no helper release callback that could outlive its module text.

The retained path is containment, not automatic recovery. It can require reboot
and must prevent a new GPU initialization at the same supply identity. Actual
device-link timing, firmware-specific reference behavior and total stop latency
still need hardware measurement.

## Validation Scope

`test_gpu_supply_proxy.py` executes the production owner/provider code under
ASan/UBSan in13 scenarios: registration/root/alias failure, foreign alias
preservation, two-client enable aggregation, physical mutation errors before/
after consumption, readback failure, held/idle consumers, delayed link retirement,
bounded timeout and ten repeated healthy attach/close rounds. Regulator-class
registration, locks, device references and hardware are boundary fixtures.

`test_gpu_supply_real_alias.py` reuses the same13 cases with four **unchanged**
stock Linux alias functions and the actual alias structure/list. This proves
publication/lookup/removal behavior against the pinned source, **not execution
of real `regulator_register()` or real kernel probe/removal**. The joint real
enable/disable owner suite also retains its separate ten-case coverage.

```sh
python3 -B chromium/tests/test_gpu_supply_proxy.py
python3 -B chromium/tests/test_gpu_supply_real_alias.py \
  --source-root "$G17_SOURCE" --work-dir /srv/wpe-build/research/mali-g17
python3 -B chromium/scripts/compile_g17_candidate.py --target supply-bridge \
  --source-root "$G17_SOURCE" --config "$G17_PREPARED_CONFIG" \
  --gcc-root "$PINNED_GCC_ROOT" --gcc-archive "$PINNED_GCC_ARCHIVE" \
  --historical-config --jobs 6
```

## ARM64 Evidence

Final isolated output:
`/srv/wpe-build/research/mali-g17/compile-only-7dphfvk7`.
GCC10.3.1, original inventoried config, six jobs, no kernel/Mali patches.
Config SHA remains `be1316e388224bbdb7c44005e7fcacbee34949d98909f337a9149b7cde777076`.
Object SHA256:
`f17d5b5f7bd6a7890afbc8e07d636369f40434f5409056b10875a227a8c2a1ab`.
Receipt SHA256:
`309dfb02c1b33b3de12b017764d5ec9ba8f966ad1a956da68e00910207f83cbb`.
Source/config/controller/toolchain post-build checks pass. There are34 external
kernel API imports, all present in the independently extracted Y02 and Orange
stock export records, plus final-module metadata `__this_module`. There is no
new built-in OPP API, DT update, force-disable or global-workqueue-flush import.
This remains an aggregate object, not a modpost/CRC/ABI-accepted loadable KO.

Private joint receipts under `/srv/wpe-build/research/mali-g17`:

| Receipt | SHA256 |
| --- | --- |
| `supply-proxy-alias-20261026-d.json` | `928e32d32edd4e5b419c0b346880a46d63fb7fe2c0610a758bb21eb58080610f` |
| `supply-proxy-owner-20261026-d.json` | `581748af46d5c953ad16b1f6b78765620014adbfcbc48a97c288b70914e340d1` |

Read-only live inspection also finds `vdd_cpu_npu_gpu` on **both** pens, already
enabled with four users while no Mali module/node exists. Samples are825000uV
on Y02 and1000000uV on Orange. These are shared CPU/NPU/GPU rails, not exclusive
GPU switches. Neither physical enabled state nor total users can establish
which references belong to this driver; never force-disable them.

## Remaining Integration

- Exercise real regulator registration, nested dependency locks, coupling and
  notifier paths, not just alias functions or our registration fixture. Direct
  forwarding is outside the automatic upstream supply graph; this lock graph
  needs explicit validation before device admission.
- Wire only a stock-specific Mali variant. Ordinary patches0001-0010 are not
  made safe merely by loading this helper; their logical OPP enable ownership,
  init-error handling and all borrowers must be tested together.
- Repair Rockchip setup/property/static-table references at module scope;
  do not require modified built-in OPP APIs or hide native reference leaks.
  Preserve calibration/thermal behavior and do not restore a higher clock after
  a voltage state becomes unknown.
- Complete module metadata/stock ABI/DT admission, actual load/probe, shader/
  DMA-BUF/Chromium rendering, idle and repeated normal unload on each online SKU.

No modules have been loaded by this batch; WPE, user data and foreign processes
remain untouched. The whole Chromium adaptation goal remains active.

## Repository And Device Checks

`npm test` exits0 with all repository checks passing (three pre-existing skips).
Log `/srv/wpe-build/chromium-pen/logs/stock-gpu-proxy-npm-20261026.log`, SHA256
`f7d6956f9fe43ede0d46937132300733901f16730cb69fe3930e76cd4952f77d`.
`npm run check` exits0 with the existing optional cnpm recommendation; log
`stock-gpu-proxy-check-20261026.log` in that directory, SHA256
`39a8d5f6ec7fb653d2e9ef4493b1b4572222f0c9d70d2b235dcb0679dadbff03`.
Twenty-one compiler/staging tests pass; the earlier ownership and stock export
tests remain included. No new AMR is needed or claimed for source-only work.

Final read-only checks retain Y02 boot
`747cbac4-ff6c-4504-9f7d-892324d9a37c`/MiniApp216 and Orange boot
`c3f74a6d-5921-4c9f-b8ca-3d2d715ed04e`/MiniApp2103, both taint0. Neither has
`pen_gpu_power`, old helper/Mali modules, nor browser/Weston processes introduced
by this work. Y07 remains offline; no result is substituted for it.
