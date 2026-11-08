# Matched Linux Kernel Integration Candidates

Current Chromium builds use `/srv/chromium-build`. Paths in dated evidence below
are historical; consult the [migration index](../../tools/CHROMIUM_DIRECTORY_SEPARATION_STATUS.md)
before replaying an example. Never redirect a sealed receipt to another build.

These patches are source-only and separate from `../driver-patches`. Runtime
builders do not apply them, flash a kernel, produce a KO or restore auto-insmod.
They require a coherent rebuilt kernel/SDK, not only a matching `uname -r`.

## Exclusive OPP Supply Release

`0001-opp-quarantine-failed-exclusive-regulator-release.patch` targets the clean,
non-Android reference:

```text
/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0
revision acdf68dc443a7c9a68be769abc6cf4d85617f283
drivers/opp/core.c SHA256 73acf11ba828a5310eee33b3a19def7406be56471a438d7958a88e1707895554
```

It adds `include/linux/pm_opp_safe.h` and two **new GPL exports**:

- `dev_pm_opp_check_regulator_release(dev)` checks retirement/quarantine before
  acquiring GPU resources, including reconstructed devices at the same identity.
- `dev_pm_opp_put_regulators_safe(dev, table, &consumed)` attempts checked supply
  returns after the exclusive caller has drained IO, removed OPPs and unregistered
  its helper. Already-unreturned custom-helper enables are a separate ledger.

| Result | Reference owner |
| --- | --- |
| `0`, `consumed=true` | Fully released; caller must forget the table pointer |
| Negative provider error, `consumed=true` | Built-in OPP owns the failed group until reboot |
| Negative precondition error, `consumed=false` | Caller still owns it; ordinary teardown must not continue |

Successful disable/put clears that array slot; failed members are never put.
The existing table stores retention metadata before IO, without a fallible
failure-time allocation or late module pin. Held device identity plus a bounded
copied OF path survives old driver/DT-node destruction. The path limit is256 bytes
including NUL; excess is rejected before IO, never silently truncated. Without
OF identity, matching uses bus/name. This is not arbitrary physical-alias
detection. Shared and declared-shared tables are rejected without consumption.

New rate/bandwidth/registration/add operations are refused while retiring or
quarantined. `_opp_add` returns `-ESHUTDOWN`, not the duplicate/success `-EBUSY`.
The old void release remains unsafe for ordinary tables; its extra guard only
rejects mixing it with already-transferred safe references. **G17 still calls
that old API.** Driver integration, including a correct `consumed=false` path,
is pending and must not silently fall back to the void API on old kernels.

## Reproduce Without Changing The Reference

### Managed Registration Candidate

Apply `0002-opp-manage-registration-ownership-before-io.patch` after0001 for
an additional, **not yet G17-integrated** interface. API revision2 registers
supplies and their helper together, before any enable/rate IO:

- `dev_pm_opp_manage_regulators(dev, names, count, helper, &cookie)` accepts
  only a fresh exclusive table. The returned table is borrowed; the built-in
  core owns both registration references. Preexisting tables, including an
  empty clock-only table, are refused without adopting foreign references or
  changing callbacks. Partial acquisition unwinds before any enable operation.
- `dev_pm_opp_finish_managed_regulators(cookie, unreturned, count)` drains core
  rate/bandwidth calls, freezes the group and unregisters its owned helper.
  The exact outstanding first-transition enable ledger is required. Provider
  failure or malformed ledger retains resources in the built-in core without
  retaining a GPU callback. Successful close drops each owned reference once.

Cookies never wrap or reuse a table address. Incomplete registrations are not
visible to ordinary lookups or close calls. Supplier lookup is outside the
table mutex; a reentrant lookup is rejected rather than deadlocked. A device
pin survives until the actual table destructor, including late borrowed refs.
Managed zero-rate transitions are unsupported: the old zero-rate path assumes
one supply and ignores disable failures. Explicit managed finish is required.
This does not fix that old path for ordinary legacy users.

The optional kernel-source-dependent test compiles actual patched functions and
structs under ASan/UBSan. Kernel providers/DT boundaries remain instrumented:

```sh
python3 chromium/tests/test_opp_managed_release.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

`--target opp` now applies0001 and0002. Default G17 remains driver patches0001
through0010; it does **not** use the managed interface or acquire new exports.
See [managed ownership evidence](../../tools/CHROMIUM_KERNEL_OPP_MANAGED_STATUS.md)
for the test/build receipts, admission restrictions and remaining hardware gates.

### Compile Checks

```sh
python3 chromium/tests/test_opp_safe_release.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17

python3 chromium/scripts/compile_g17_candidate.py --target opp \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --config /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-dictpen-5.10.160/.config \
  --build-root /srv/wpe-build/research/mali-g17 --jobs 6
```

The compiler's old default remains `--target g17`; OPP selects a separate copy,
private real include directory and `core.o` target. The new header cannot be
written through a symlink into the reference. `--unpatched` gives the control;
explicit pinned GCC arguments/`--historical-config` work as documented for g17.
No object is renamed KO; no modpost/full-kernel/device acceptance is inferred.

Rollback is a fresh source replay without this patch, not restoring a live
module or overwriting the original tree. WPE and delivered browser assets stay
untouched. See `tools/CHROMIUM_KERNEL_OPP_SAFE_RELEASE_STATUS.md` for receipts,
failure boundaries, remaining integration and hardware gates.

## Rockchip Initialization Resource Candidate

`0003-rockchip-release-opp-initialization-references.patch` follows0001/0002
in a separate explicit `--target rockchip-opp` build. Default G17 and OPP target
patch selection stays unchanged; runtime builders do not select this candidate.

It balances the property-name setup reference without freeing a suffix still
needed by parsed OPPs, frees any table-owned suffix at the actual final table
destructor, and puts auxiliary clocks through device-managed actions that never
reference `kbdev` or its `opp_info`. It also returns the MBIST adjustment lookup
reference and rejects an error-pointer lookup before locking the table.

```sh
python3 chromium/tests/test_rockchip_opp_resources.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17

python3 chromium/scripts/compile_g17_candidate.py --target rockchip-opp \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --config /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-dictpen-5.10.160/.config \
  --build-root /srv/wpe-build/research/mali-g17 --jobs 6
```

This target copies both OPP and Rockchip source roots and compiles both objects;
supporting clk/devfreq headers are read-only references. It does not execute
physical calibration, certify all SOC helpers or fix G17's old void teardown.
See [resource evidence and remaining gates](../../tools/CHROMIUM_ROCKCHIP_OPP_RESOURCES_STATUS.md).

`0004-rockchip-bound-calibration-snapshots-and-error-lookups.patch` extends that
explicit target to kernel0001-0004. Calibration snapshots are counted/copied
under one table lock, device-owned and replaced without accumulation; one held
table reference covers capture through writeback. Writeback matches frequency,
not current list index. Error-pointer lookup handling and all length-helper DT
node returns are checked. No new public API or ordinary G17 target change is made.
See [calibration evidence](../../tools/CHROMIUM_ROCKCHIP_CALIBRATION_STATUS.md).

```sh
python3 chromium/tests/test_rockchip_opp_calibration.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --work-dir /srv/wpe-build/research/mali-g17
```

## Matched G17 Consumer

Driver candidate0011 now uses the managed API via the explicit compile target
`--target g17-managed`, requiring all four kernel candidates. Default/runtime
selection remains unchanged. See
[G17 managed ownership integration](../../tools/CHROMIUM_G17_MANAGED_OPP_STATUS.md).

## Coherent Private Kernel Build

`build_g17_kernel_candidate.py` is a separate, explicit full-link controller.
It archives the clean pinned revision into a new private tree, applies kernel
0001-0004 and driver0001-0011, then builds `Image modules` with the verified
historical GCC archive. The ordinary compile-only entry above is unchanged.

```sh
python3 chromium/scripts/build_g17_kernel_candidate.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --config /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-dictpen-5.10.160/.config \
  --gcc-root /srv/wpe-build/research/mali-g17/gcc103/gcc-arm-10.3-2021.07-x86_64-aarch64-none-linux-gnu \
  --gcc-archive /srv/wpe-build/downloads/gcc-arm-10.3-2021.07-x86_64-aarch64-none-linux-gnu.tar.xz \
  --jobs 6
```

It requires8GiB free, assigns the distinct `5.10.160-pen-managed` release,
selects Mali as a module, verifies managed GPL exports and the actual module's
strong imports against the resulting Module.symvers, and hashes the linked
artifacts/config/Kbuild commands. It never runs modules_install, flashes,
loads, copies to a runtime or changes a device. A linked matching candidate is
not a stock-compatible KO, DT/hardware acceptance or public-release bundle.
There is no fallback to unresolved imports or the stock release string.
Failed output/log/receipt remains private for diagnosis; original sources and
the inventoried config are checked unchanged. Run
`python3 chromium/tests/test_g17_kernel_build.py` for source-independent gates.

## License And Corresponding Source

OPP core modifications/new header are GPL-2.0-only; original Texas Instruments
notices remain. Rockchip source retains its original GPL-2.0+ notice. The
unchanged [GPL-2.0 text](../driver-patches/LICENSES/GPL-2.0)
is already supplied. Tooling/tests have their own project notices. A kernel or
module distribution still needs its complete matching corresponding source,
configuration/build inputs and provenance; this patch alone is not that bundle.
This does not clear Mali blobs, codec patents, sandbox or browser public release.

## Private Matching Source Delivery

`package_g17_source_bundle.py` packages an existing successful coherent build,
not a KO chosen by its filename or kernel version. It verifies the original
artifact/config/command hashes and clean reference, creates an independent
one-commit shallow Git snapshot, replays all15 patches and compares the complete
source tree with the actual linked build. It preserves original notices and
includes the exact original build controller/policy, patches, both configurations,
build receipt and a per-file source inventory. No compiler install or build ELF
is separately copied into this source package. Complete-source provenance and
licensing still need review; a private source archive is not release clearance.

```sh
python3 chromium/scripts/package_g17_source_bundle.py \
  --source-root /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0 \
  --config /home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-dictpen-5.10.160/.config \
  --build-output /srv/wpe-build/research/mali-g17/<coherent-kernel-output> \
  --output /srv/wpe-build/research/mali-g17/<new-source-delivery>
```

The new output must be outside the original source, project and existing build;
its existing parent needs8GiB free. The archive and receipt remain private0600.
Payload modes are normalized to0644/0755 before manifest generation so safe data
extraction preserves them. Source byte contents and original trees are untouched;
kernel notices are not rewritten. Temporary replay/snapshot copies are removed
after verification, not retained as another permanent source cache.

`REPRODUCE.md` in the archive restores a clean local checkout without fetching
the million-commit history and calls the same bundled build controller with the
verified GCC archive/tree. Rebuild outputs go into a separate private directory.
There is no runtime/ADB, modules_install, flashing, public-upload option or
automatic hardware/stock-ABI acceptance. Tests:
`python3 chromium/tests/test_g17_source_bundle.py`.

## Public Source Companion

The later text-only source companion is published at
https://github.com/ls-jl/WPE4YDPv2/tree/source/g17-managed-20261020
(immutable commit `cb94ee44dd47026919139ad6aaea7c5e88c197e4`). It includes all
kernel0001-0004/driver0001-0011, exact configs, original scripts and notices;
the pinned base is public Rockchip commit `acdf68dc...`. No binary or device log
is published. `chromium/scripts/export_g17_source_companion.py` creates/verifies
this allowlisted text snapshot from an independently verified coherent build.

The independent public-base cold rebuild reproduces all seven artifacts; see
[publication, roundtrip and build evidence](../../tools/CHROMIUM_G17_PUBLIC_SOURCE_STATUS.md).
This does not admit the managed KO on stock X7 or claim that a patch link alone
meets a future binary distributor's complete-source obligations. Keep the older
complete snapshot and hardware/recovery gates separate. Source-independent tests:
`python3 chromium/tests/test_g17_source_companion.py`; actual payload tests add
`--companion /path/to/generated/source-companion`.
