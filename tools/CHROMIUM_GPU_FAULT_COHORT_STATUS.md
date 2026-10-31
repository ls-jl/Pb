# Diagnostic Mali Cohort And Corresponding Sources

2026-10-29, parent `a6fd210`. This follows the
[one-shot fault source tests](CHROMIUM_GPU_RESET_FAULT_STATUS.md). It links the
diagnostic candidate, exports matching GPL sources and independently reproduces
all three KOs. No module is loaded, native owner rebuilt, AMR replaced or
hardware/browser recovery approved by this batch.

## Explicit Diagnostic Boundary

- Normal linker profiles remain `g17-counter-ack` and `g17-reset-refs`.
  `g17-reset-fault` requires `--diagnostic-fault`; the opt-in is refused for a
  normal profile. The completed native/PM/reference receipts, complete helper,
  exact make variables/macros and natural stock metadata remain mandatory.
- MMIO/PM and client/helper verification accept this target only through
  explicit diagnostic arguments. The default production target set and old
  worker templates are not broadened or weakened to accommodate it.
- New native checks cover the actual worker's quiesce/retirement error gates,
  its final `THIS_MODULE` argument and both paired mutex bodies. Together with
  prior diagnostic windows,141 negative controls pass:137 instruction changes,
  two foreign-module relocations and the parent/unsafe candidates.
- Kbuild links the actual shipped aggregate. All native function bodies and
  direct relocations match the final KO. Stock Image exports/namespaces,
  reference rows, resident scaffold, GCC tree, config and postchecks pass;
  no CRC or vermagic is rewritten. This is not universal private-ABI evidence.
- Exported source kind is `stock-gpu-diagnostic-source-kit-v3`, explicitly
  `diagnostic_only=true`. It binds unpackaged modules only; exporting this
  cohort as a browser runtime or relabeling it as production is rejected.

The first helper invocation stops before compilation because the reference
export path was wrong. The final invocation uses the actual bound
`coherent-kernel-3j8ubnp4/kernel-out/Module.symvers`, not an invented stock dump.
A new helper receipt binds the current controller; both helper KOs are
byte-identical to the preceding production helper. No helper behavior is
claimed fixed merely by rebuilding it.

## Linked Artifacts

```text
Native: /srv/wpe-build/research/mali-g17/compile-only-3jnnmvks
Helper: /srv/wpe-build/research/mali-g17/helper-module-6tiyrv2w
Link:   /srv/wpe-build/research/mali-g17/stock-mali-module-qqtzz1fx

bifrost_kbase.ko
a1608a6c258fe545b4e72d21575b146efe7426724e2e06c6d23ece53b01dde3b
pen_gpu_power.ko
35af35ffc45f1c5e4554c84f07ea990c5073541a4b243df0c7770f89fbcc0554
pen_gpu_platform.ko
f0b1d53bb1fffc14ba80dc3e8c860f8a84ead7ee2bbc5a2c94d39387e0d7562a
```

Link receipt SHA256:
`81ce5047221e139a9f12d9130f31aee34a904b2253aa5d3222968cffa075aa3e`.
Helper receipt SHA256:
`9c16d842600a9bbfc2bf4f00b8de318db2f718eec4c60284ad97d803c7c0b2d4`.
Native proof report `fault-cohort-native-20261029-a.json` SHA256:
`29a3729a2f320fad8ef05666f84b1f55eb6796caee3cf26c2fca70d5feeb46ae`.

## Matching Source Delivery

Kit: `/srv/wpe-build/research/mali-g17/stock-fault-source-kit-20261029-a`.
The253,391,503-byte `stock-gpu-source.tar.gz` has SHA256:

```text
771464fe9bd5733e6cafebc2a2b2417dd3c43b45551a0d5c6834a50eef4a6314
SOURCE-MANIFEST.json
5d7212ba70d9586dbf592230b081d244807ae739a41d48f1f0aee11a6758039a
```

The kit includes the complete fixed single-commit non-Android kernel Git
snapshot, all40 driver patches, actual overlays/helpers, build/inspection
controllers including the diagnostic verifier, original/generated configs,
reference-link inputs and unchanged notices. Replayed preferred sources match
the compiled driver. The generated README includes diagnostic linking opt-in
only for that profile. No firmware dump, KO, compiler, Mali userspace binary,
device log or user data is redistributed in the source archive.

Standalone archive tests verify the kit outside the repository, then reject
changed config bytes, production/runtime relabeling and approval promotion.
The previous38-patch source kit still verifies with the new checker. Existing
kits are not edited. All static binary/hardware/public gates stay false; source
reproducibility is recorded separately, not by changing the hash-bound archive.

## Independent Rebuild And Disk Discipline

Final rebuild root:
`/srv/wpe-build/research/mali-g17/stock-fault-source-rebuild-20261029-c`.
Receipt SHA256:
`5d3e00dacfc42a1b786f29a30ce85174c3da5b153bb12e7f62e9c64a2345193a`.

Only archive-derived preferred sources/controllers are used. External inputs
are the separately hash-checked compiler and authorized stock Image/export/
scaffold prerequisites described in the kit. Compile concurrency is6, link1.
Fresh native/helper/link build directories reproduce every KO hash above, and
both generated configurations match the kit's original accepted configs.
Offline source verification passes before and after rebuilding.

To avoid copying another2GiB kernel worktree, the new rebuild harness retains
the full archive Git objects but sparsely checks out all Kconfig/Makefiles,
needed headers/scripts, architecture, driver and preparation sources. It does
not prune the delivered source archive or reuse compiled production objects.
Two initial sparse attempts fail during `modules_prepare`, before a module is
produced: missing `tools/include`, then `lib/vdso` and a syscall table. These
files existed in the archive; the checkout rule was incomplete. Their failed
receipts/logs are preserved, not promoted to passes.

The final attempt reuses only the archive's byte/mode/inventory-verified source
cache and its separately cloned, clean fixed-commit kernel checkout. It checks
Git object closure and refuses external object alternates. New sparse rules
bring in the missing fixed-source files; generated outputs stay in a new root.
The harness rejects archive traversal, special/link entries, changed cache
bytes/modes/inventory and low disk headroom. It never invokes ADB or installs a
module. Approximately20.4GiB build-filesystem reserve remains; no original
source, old build, rollback package or user data is deleted.

## Final Checks

The final frozen-code `npm test` passes and its process is reaped. Log
`fault-cohort-npm-20261029-b.log` SHA256:
`009d02ca500fa8fb31faefac22876435a88af44f36d17ca2d60b68bea62c4293`.
`npm run check` exits0 with the existing cnpm recommendation and Node
deprecation advisories, not a warning-free environment report. Its log SHA256:
`6873d745d12ae92523502f5dca3d2d7f28a0a662baf941f2f0c1eecd35f367eb`.
The standalone archive test and source-cache mutation tests also pass.

Final binding reopens original/rebuilt KOs, checks natural vermagic and GPL
metadata, rehashes all bound link inputs and94 current preferred-source files,
checks independent-rebuild external inputs and compares both generated configs.
`fault-cohort-final-binding-20261029-a.json` SHA256:
`96e997ae11837fde17f601060be84ba21719cfa7731820b9fce15815b4d525d0`.
All measured identities match; hardware/loading/public approval stays false.
No device command, module operation, browser launch or user-data access is
performed during this build/source-delivery batch.

## Next Required Gate

The existing production owner/runtime still admit the38-patch cohort, not
these diagnostic hashes. Build a separately pinned diagnostic owner against
this exact module/source binding; do not add a generic unreviewed-profile
override or relabel the production package. Recheck live boot, stock ABI and
ownership before Orange/Y02 loading; Orange's preceding reboot invalidates old
live-owner identities. Preserve Y07's stock driver and occupied app data.

Then perform actual client/fault/retirement/owned-return and physical-power
tests, followed by browser/Viz/media recovery and active-workload endurance.
No unchanged normal probe can substitute for them. The full GPU-primary
browser/UI/input/capture/MPP/WebRTC and lawful public delivery goal remains
active; corresponding sources alone are not public binary-release approval.
