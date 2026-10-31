# Matching Stock GPU Source Delivery

2026-10-28. A new source-only kit now matches the actual stock-target Mali and
v4 helper modules, unlike the older managed-kernel companion. An isolated
archive-based rebuild reproduces all three KO hashes on this host. This is
source/rebuild evidence, not fault recovery, new device acceptance, universal
stock ABI, public distribution or security approval.

## Exact Payload

Final local delivery:
`/srv/wpe-build/research/mali-g17/stock-source-kit-20261028-d/stock-gpu-source.tar.gz`.
Size253,333,588 bytes; SHA256:
`0cf99167ffafdddf3196b51d842f5cd371fb44e5373674c23e1e632ebee2bc77`.
Source manifest SHA256:
`f5cfe902f32db81f361e2b50e147e83e459cbab1c8a9a73a8e3239f86002e4d7`.

`chromium/scripts/export_g17_stock_source.py` checks the actual native, helper,
link and packaged-runtime receipts before exporting. It reconstructs the driver
from clean pinned source and26 patches, compares398 preferred driver source
files with the actual compilation tree, checks the helper sources and original
notices, and binds the wrapper/linker/controller to their original link inputs.
Changed files, paths escaping through symlinks, unfinished/managed candidates,
rewritten metadata and wrong runtime modules are rejected.

The kit contains a standalone single-commit Git object closure of the supplied
non-Android kernel:81,331 tracked entries, no gitlinks, remote, hooks, alternates
or lazy object dependency. Commit/tree are
`acdf68dc443a7c9a68be769abc6cf4d85617f283` /
`b43acf827e54177453b8097668356a9ae4fa2c03`.
It includes exact patches/overlays/helper/build sources, original and generated
configs, reference export lists and original license texts. It adds no runtime
KO/Image, firmware dump, device/user log, credential or compiler binary.
Upstream materials retain their per-file notices; the project MIT license does
not replace ARM/Rockchip/GPL grants or extend syscall exceptions.

Instructions are in
[the source-kit guide](../chromium/source-delivery/G17_STOCK_SOURCE.md).
The source archive is currently local, not asserted publicly delivered.
Mali userspace notices, other dependencies and release/security obligations
remain separate; source export does not flip their approval flags.

## Independent-Directory Reproduction

Root:
`/srv/wpe-build/research/mali-g17/stock-source-rebuild-20261028-a`.
Only extracted archive sources and the separately pinned GCC10.3.1 toolchain
are used for compilation. No existing object is imported and no source in the
original browser checkout is used by make. This is the same build host/compiler,
not independent third-party or cross-host verification.

| Rebuilt artifact | SHA256; matched original build/runtime |
| --- | --- |
| Mali aggregate | `e1f3dd7f9e30dcd6537fa1a311b7aba8c1f252e2bf23520ea545d2b98a1701b9` |
| `bifrost_kbase.ko` | `ea8470d911f7f0e9dd8fd589e6174b13fa9a810b020d236b9669b854eaa1eade` |
| `pen_gpu_power.ko` | `32958bd3db730eb886df3eaeca2dd3ef1cb7840df84d0e821fb1a7f063f456af` |
| `pen_gpu_platform.ko` | `f0b1d53bb1fffc14ba80dc3e8c860f8a84ead7ee2bbc5a2c94d39387e0d7562a` |

The final linker verifies1428 native functions/direct relocations, natural stock
metadata and unchanged generated config. It still requires the existing local
stock Image, kallsyms/export proof and scaffold for admission; those firmware
files are not added to the source kit. The reference symvers remains explicitly
non-stock. Nothing patches CRC/vermagic or loads a rebuilt KO.

Actual build inputs are archive C, SHA256
`55a12fce567a1cbf430f3d86e3fcca65edbb1124d8615e1110ea9e45ba5e8fea`.
Final archive D adds only the exporter's wrapper-source binding check. The
separate reproduction receipt verifies that every compile/link input, fixed
base tree and preferred source is identical. Do not relabel the build log as
having started from D or edit the original export manifest to imply approval.

`reproduction-receipt.json` SHA256:
`26c9d936c1d5d69f764ed15d3a9025f7bd87e1c6e20f179b790879469104a8d2`.
Outputs under `build/` are `compile-only-bvo6__aq`, `helper-module-eyl07fh2` and
`stock-mali-module-n63lcj5p`. Source, inputs, compiler and configuration checks
remain intact. Original and cloned reference source trees stay tracked-clean.

## Tests And Preserved Failures

Logs are under `/srv/wpe-build/chromium-pen/logs/stock-source-*20261028*`.

- Unit cases cover header admission, changed/missing inputs, traversal/parent
  symlinks, notice retention, payload mutation and false promotion.
- Explicit archive tests extract into a new directory, execute only copied
  verification scripts from an unrelated cwd, then reject modified config and
  forged binary approval. All six tests pass on D. A generic `npm test` skips
  this one external-archive case; the explicit run is separate evidence.
- First offline extraction fails because Python data filtering ignores directory
  permissions and the host umask creates0775 instead of0755. The difference is
  measured before fixing the test extraction; the guide now specifies validated
  0644/0755 restoration / GNU tar `--same-permissions`. No hash check is bypassed.
- First helper rebuild stops before compilation because the deliberately narrow
  test PATH omits `/usr/sbin/modinfo`. The corrected PATH succeeds; the failure
  log remains. Missing reference `Module.symvers` produces the existing helper
  warning with MODVERSIONS disabled; no stock CRC or complete ABI is invented.
- Archive/manifest verification is source-only. Generated approval flags remain
  false; successful source and KO reproduction is recorded separately above.

Final `npm test` exits0 with all repository checks passed in
`stock-source-final-npm-20261028-b.log`; `npm run check` exits0 with its existing
cnpm advisory in `stock-source-final-check-20261028.log`. The explicit D archive
run is `stock-source-offline-final-20261028-d.log` (six tests, no skips).
Existing native sanitizer fixtures are not whole-kernel/engine ASan evidence.
`stock-source-final-binding-20261028.json` binds66 current source files, the final
test logs and reproduction receipt; SHA256
`c45fe3cf126ae48726f11e2d3dee06ffec4c22f18e01d5e64adedc5122cd7456`.

Only this batch's A/B/C duplicate expanded kits are pruned after every file is
matched to its retained archive. All compressed kits, manifests, logs, the final
D expanded kit and the independent reproduction tree remain. The cleanup
receipt `stock-source-expanded-cleanup-20261028.json` records767,705,766 logical
bytes removed, not a claimed measurement of physical disk blocks. Original
source, SDK, user files and WPE rollbacks are untouched.

No device app is started or replaced, no module is loaded/unloaded, and WPE,
MiniApp data and GPU runtime bytes are unchanged in this batch. Continue the
actual fatal-reset/global-owner return, bound-driver suspend/endurance,
per-SKU browser/media/input and complete public-delivery gates. Do not repeat
this unchanged source rebuild instead of those remaining tasks.
