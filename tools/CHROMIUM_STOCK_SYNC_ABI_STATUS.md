# Stock Synchronization, QoS And Stack-Guard ABI Evidence

2026-10-28. Additional actual-image evidence for Orange/Y02's stock non-Android
5.10.160 kernels. Fifteen selected offsets agree with the current ARM64 build.
This narrows uncertainty; **it is not whole-kernel ABI acceptance, a working
Mali bind, physical DMA quiescence or permission to load the compile-only driver**.

## Inputs And Scope

Both live boot-b SHA256 values still match the cached images used by the
existing export/platform analysis:

| Device | Boot partition SHA256 | Uncompressed Image SHA256 |
| --- | --- | --- |
| Orange | `7a18773f0b319a9d67a5768ec04607b5d52976c27f6ad3b102a6fde8989c63c9` | `ec6bb49633f8041467bebd949231ccd1f7c50d3682b862a1437e2fea94841459` |
| Y02 | `a168ae4d4ae635b45f35bf86bba747d8056c24bc1d964620daa10a19fcae3cf0` | `c3901a36375d603a2cfac9cda840a33cbe9904580b7d4e6242bc63b9da0a9e1b` |

All three authorized pens remain online with unchanged boot IDs/taints. Y07
retains its stock `/dev/mali0`; Orange/Y02 still lack it. No module, process,
browser, boot/kernel or system configuration is changed by this batch.
The identity receipt is local `mali-sync-live-identity-20261028.json`, SHA256
`5c88b465454696f5e4e2eda6ea076c69a5b1407cf75a0d325ed6376aa64697b1`.

`inspect_stock_sync_abi.py` accepts only the two reviewed Image hashes, anchors
function offsets to independently extracted exports/live kallsyms, checks actual
instruction opcodes/registers and internal branch targets, then compares against
compiled constants. Unexpected dataflow fails instead of guessing a layout.

| Observed field | Byte offset, both images |
| --- | --- |
| mutex owner / wait_lock / osq / list next / list prev | `0 / 8 / 12 / 16 / 24` |
| timer entry.pprev / callback / flags | `8 / 24 / 32` |
| device-PM QoS request type / data / device | `0 / 8 / 64` |
| device power.qos | `512` |
| frequency-QoS request type / constraints pointer | `0 / 48` |
| task stack canary | `960` |

Mutex/timer initializers and QoS add-request code provide those accesses, not
inferred whole structure sizes. Two independent protected conversion functions
read the task canary via SP_EL0, save/check the same stack slot and branch to
the real `__stack_chk_fail`. Their observed offset agrees with the actual Mali
compiler flag `-mstack-protector-guard-offset=960`.

## Build And Tests

`g17_sync_layout.c` is constants only, never a loadable module. Its compiler
reuses the real receipt-bound Mali command/config/compiler, strips original
output/dependency destinations and writes a new small object. It checks pinned
clean vendor source and hashes included dependencies before/after compilation.
Inspection binds the object and unchanged inputs to its compilation receipt.

Current witness directory: `/srv/wpe-build/research/mali-g17/sync-layout-1w28xjxc`.
Object SHA256: `fe287a34219ca6200d441b72e75c7611c533aa6085b2d91ae2da63ca56913cab`.
Receipt SHA256: `b561f732270ad153b53b06be096dae33b8e0de3cd5250925441a0f37a6f8118e`.
Earlier exploratory receipts remain historical, not the current witness.

Compiled sizes are mutex32, timer40, device-QoS request72, frequency-QoS request56.
These are **compiler facts only**; the decoder does not establish stock tail
sizes or every optional field. MM, file, fence, work/IRQ and other full-driver
boundaries still require review alongside fatal-path recovery.

Six production-decoder/command-shape test groups pass, covering fifteen bad
opcode/register/branch/dataflow controls, unknown/truncated/unaligned input,
negative branch displacement, original-output stripping and four missing/
duplicate/wrong guard-flag controls. Existing platform
decoder tests also pass. `npm run check` exits0 with the existing cnpm advisory.
The added test is part of `npm test`; managed full-regression status is recorded
separately, never inferred from a still-running unit.

Full `pen-sync-repo-test-20261028.service`, invocation
`9459b0e3419c452cb3732707af8b2e1d`, reaches terminal exit0 at2026-10-28 01:25:14
CST (`mali-sync-npm-20261028.log`). The final explicit guard-flag test/inspector
checks were added during that run and all six current targeted groups were
rerun successfully afterward; do not imply that the earlier full run executed
those last additions. No whole engine/runtime/AMR is rebuilt or installed.

Current image reports under `/srv/wpe-build/chromium-pen/logs/`:

- `mali-sync-stack-abi-orange-qualified-20261028.json`:
  `0a866919e9afe98421848ed4c8b6de6d11675a8be05bbb29cee3684363a9a805`
- `mali-sync-stack-abi-y02-qualified-20261028.json`:
  `0f33c0c8ecb1edce3f7e6bb3104e598afd4a36a292cca0f2edbdbdf3eee1f300`

Here "qualified" names only the fifteen selected-field comparisons; both
reports explicitly retain `full_kernel_abi_accepted=false` and loading refusal.

Reproduce the small witness using the existing validated Mali receipt:

```sh
python3 chromium/scripts/compile_g17_sync_layout.py \
  --receipt /srv/wpe-build/research/mali-g17/compile-only-d2xbnmye/receipt.json \
  --build-root /srv/wpe-build/research/mali-g17
python3 chromium/tests/test_stock_sync_abi.py
```

Use the inspector's `--image`, `--kallsyms`, `--kernel-exports`, `--layout-object`,
`--layout-receipt` and exclusive `--output` arguments for each reviewed device.
No firmware images enter the runtime/repository. Further corresponding-source
delivery must include these tools if they are used to qualify the released KO.
