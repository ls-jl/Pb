# Stock-Target Mali Module Link

2026-10-28. This batch produces the complete ARM64 `bifrost_kbase.ko` from the
patch0027 aggregate. It does not build, install or substitute a new kernel.
Module metadata/export admission is not full stock ABI or GPU/browser acceptance;
the module has not been loaded on a pen by this link batch. The subsequent
[real bind/teardown batch](CHROMIUM_MALI_STOCK_BIND_STATUS.md) separately records
successful Orange/Y02 trials with these exact bytes; it does not retroactively
turn the build receipt into whole-ABI or GPU/browser acceptance.

## Build Path

`chromium/scripts/link_g17_stock_module.py` consumes the completed native ACK
receipt and matched power/thermal helper receipt. It verifies the pinned source,
compiler tree, patches, overlays, configuration and all helper interface headers.
An independent kernel-output copy and new module directory preserve the original
build; the entire old kernel-output snapshot is compared again after linking.

`chromium/driver-module/Kbuild` uses the real, receipt-bound native aggregate as a
shipped object. Kbuild generates `.mod.c`, the640-byte module descriptor, natural
vermagic, dependencies and final module. The explicit `if_changed,copy` rule
retains a command record required by this vendor's modpost/srcversion reader.
No module structure, CRC, release string or vermagic is hand-edited.

The pinned coherent-reference `Module.symvers` is **not stock metadata**. Only
its zero-CRC rows for actual required stock exports are selected; names and
namespaces are reproduced from the independently extracted stock Image and live
symbol mapping. The aggregate must be GPL and explicitly import its namespaces.
This entry rejects MODVERSIONS/CSF configurations rather than inventing CRCs.
Reference export license classes are not misreported as measured stock classes.
Paired helper exports are checked against both its actual ELF and export dump.

Kbuild's missing local `Module.symvers` warning is retained: the reviewed extra
dump supplies the required names/dependencies, not a fabricated stock dump.
The wrapper's srcversion is not a whole-Mali source identity. The explicit
receipt hashes bind the real source/patch/overlay aggregate and linker instead.

## Artifact And Results

| Artifact | SHA256 / location |
| --- | --- |
| Final build | `/srv/wpe-build/research/mali-g17/stock-mali-module-busrtj15` |
| `module/bifrost_kbase.ko` | `ea8470d911f7f0e9dd8fd589e6174b13fa9a810b020d236b9669b854eaa1eade` |
| Link receipt | `8062a2456b6cb35552a0c44b2d13c0811257eb3640e90d4b88f1a714c0b90ad0` |

The module is688888 bytes, GPL, UK11.37/g17p0, naturally
`5.10.160 SMP mod_unload aarch64`, with dependency `pen_gpu_power`.
Its complete name-neutral module descriptor and init/exit relocation layout
match the inventoried resident reference. All1428 native function-name groups
match original machine bytes and direct code relocations; no function is added,
removed or changed by the metadata wrapper. This includes normalization of the
generated `__this_module` definition, not ignoring arbitrary code differences.

`pen-stock-mali-link-v3-20261028.service`, invocation
`e976307128914b38b0e99513ac417803`, finishes exit0 at2026-10-28 04:47:03 CST.
Original inputs, complete old kernel output, vendor source and compiler tree all
remain unchanged. The power helper is the existing matched `32958bd3...` module;
it is inspected, not rebuilt or loaded here.

`mali-stock-link-sku-20261028.json` under
`/srv/wpe-build/chromium-pen/logs/` records316 strong imports:295 kernel and21
paired-helper imports. Orange and Y02 both have no missing imports, colliding
Mali exports or unimported namespaces; `DMA_BUF` is explicitly imported. This
proves only the stated metadata/export checks, not all called interfaces/layouts.

Two earlier failures remain separate evidence:

- `stock-mali-module-v39dttbs` stops before Kbuild: logged `/usr/bin/cc` is the
  canonical host compiler's symlink alias. The repaired checker verifies its
  resolved identity and executes the already-hashed canonical path.
- `stock-mali-module-0a5swoo6` reaches modpost but lacks the default shipped-copy
  command record. The explicit Kbuild copy rule fixes that requirement without
  disabling source-version processing or changing config. No failed receipt is
  overwritten or reported as successful.

The supplemental `mali-stock-link-sections-20261028.json` explains differences
against the actual generated `module.lds`:125 individual export records become
the sorted `__ksymtab`, addressability-only records are discarded, and ARM64
reserves three single-zero-byte trampoline sections. Outside that explicit
packaging/metadata, allocated program/data bytes do not differ. This still does
not claim every data relocation or kernel layout was verified.

## Checks And Reproduction

Five linker test groups cover config/CRC refusal, actual/reference/helper export
ownership, GPL/namespace requirements, immutable snapshots, compiler aliases and
host-command injection/extra-variable refusal. Native final linking and full
function/descriptor inspection are actual ARM64 artifact checks, not toy stubs.
The tests are registered in `npm test`; SDK Python with pyelftools is required
for this module/ELF tool, as for its comparison/inspection dependencies.

Full repository test `pen-stock-mali-link-repo-test-20261028.service`, invocation
`7c1515fdd63c4667aeb532e77856cf90`, finishes exit0 at2026-10-28 04:59:03 CST with
`check_repo: all checks passed`. `npm run check` exits0 with the existing cnpm
advisory. Hardware-dependent skips remain pending; no module is admitted by
these tests.

Use the existing SDK Python, not a new toolchain or full-kernel target:

```sh
PYTHON=/srv/wpe-build/chromium-build/venv/bin/python
ROOT=/srv/wpe-build/research/mali-g17
$PYTHON chromium/scripts/link_g17_stock_module.py \
  --mali-receipt "$ROOT/compile-only-zuorza6z/receipt.json" \
  --helper-receipt "$ROOT/helper-module-tl9no7vw/receipt.json" \
  --kernel-exports "$ROOT/stock-orange-20261026-b/exports-supply-bridge-final.json" \
  --kernel-image "$ROOT/stock-orange-20261026-b/Image" \
  --kernel-kallsyms "$ROOT/stock-orange-20261026-b/kallsyms.txt" \
  --reference-symvers "$ROOT/coherent-kernel-3j8ubnp4/kernel-out/Module.symvers" \
  --stock-module "$ROOT/module-admission-20261026-e/stock-fake_keys.ko" \
  --gcc-archive /srv/wpe-build/downloads/gcc-arm-10.3-2021.07-x86_64-aarch64-none-linux-gnu.tar.xz \
  --build-root "$ROOT" --jobs 6
```

This always creates a new output and never loads anything. A changed target,
source, export, interface or ABI boundary must be investigated, not forced.

## Remaining Gates

Proceed to per-SKU stock layout/admission and bounded owned load/bind, then real
EGL/GLES/GBM and Chromium/WebGL. Complete context/fence/watchdog/global PM/module
and failed-power-owner return, whole-device/probe-unwind lifetime and normal
sleep/unload. A linked KO alone cannot complete these requirements.

Fresh read-only identity checks find the same ARM64 Linux5.10.160 boots on all
three authorized serials. Orange/Y02's resident reference file hashes match;
neither has a Mali node. Y07 has its stock node, lacks that reference module and
is not a replacement-driver target. No module, browser, touch, plane or forward
is started; MiniApp and WPE/user data stay untouched.

Read-only `mali-stock-link-mgm-preflight-20261028.json` also binds the next
dependency check: Orange's node is disabled, Y02's is enabled, and neither has a
`physical-memory-group-manager` property. Actual `kbase_mem.c` therefore selects
its compiled native allocator; the optional soft dependency does not establish
that a foreign memory-group-manager must be installed or replaced.

Keep the exact source/patch/overlay/config/link inputs in corresponding GPL
delivery and finish the full UI/input/media/performance/public-release goals.
This candidate is not yet admitted for loading or public release.

The later [matching stock-source batch](CHROMIUM_STOCK_GPU_SOURCE_STATUS.md)
exports the exact stock-target driver/v4 helper sources and complete fixed base
objects. Its isolated archive-based rebuild reproduces all three runtime KO
hashes. That source kit remains local; it does not inherit the older managed
companion's scope or bypass hardware/fault/public-release gates.
