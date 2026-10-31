# Reset-Retired Mali Cohort And Matching Sources

## Scope

The subsequent [native ownership follow-up](CHROMIUM_MALI_RESET_OWNER_STATUS.md)
binds these matching sources into admission and records new device evidence.
The original link/export/rebuild scope below remains unchanged.

2026-10-28, parent `c538769`. This batch links the complete patch0038 candidate
and delivers a source-only kit that independently reproduces all three KOs.
It does not install/admit the cohort, replace a runtime, or accept hardware,
fault/endurance, browser performance, sandbox or public distribution.

The base remains the supplied non-Android Linux tree:
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`,
commit `acdf68dc443a7c9a68be769abc6cf4d85617f283`. No boot, system kernel or
persistent DT change is made.

## Production Build Boundary

- Promote the existing native proof functions/tables into
  `chromium/scripts/verify_g17_retirement.py`. Twelve definitions preserve their
  normalized ASTs after declared symbol renames. The four real positive results
  match unmodified `c538769` code executed separately;495 existing instruction/
  relocation negative controls still pass. No production import needs tests.
- Keep the old return-zero helper role strict. New `helper-devfreq` explicitly
  requires the three devfreq APIs and real initializer, exit, RCU/tail-transfer
  and retirement-workqueue machine-code proof. It is not a generic permission
  for arbitrary module initialization.
- Link only reviewed `g17-counter-ack` or complete `g17-reset-refs` profiles.
  Make variables, full flag sets, helper interface, actual stock exports and
  namespaces, resident scaffold, natural vermagic and pinned GCC remain checked.
  The new path additionally requires the PM/devfreq/reset native proof.
- Bind the canonical inspector/verifier sources into the link receipt, not just
  booleans supplied by a manifest. Final function bodies and direct relocations
  must match the actual compiled aggregate. CRC/vermagic is never rewritten.

The first attempt correctly rejects the devfreq-only helper artifact because
it does not include the platform configuration. A new composite build uses
`--platform-helper --thermal-helper --devfreq-helper`, not edited receipt flags.
Its power and platform KOs are byte-identical to the preceding respective
artifacts. No Chromium or WPE engine is rebuilt.

## Artifacts

```text
Native aggregate: /srv/wpe-build/research/mali-g17/compile-only-acodwcl6
Paired helpers:   /srv/wpe-build/research/mali-g17/helper-module-s6xfdtis
Final Mali link:  /srv/wpe-build/research/mali-g17/stock-mali-module-u1s7zglo

bifrost_kbase.ko
9085dfd6ad7e1f50cf4ac3ada7ef9917cf721ca085295287ebce973dc9cae26c
pen_gpu_power.ko
35af35ffc45f1c5e4554c84f07ea990c5073541a4b243df0c7770f89fbcc0554
pen_gpu_platform.ko
f0b1d53bb1fffc14ba80dc3e8c860f8a84ead7ee2bbc5a2c94d39387e0d7562a
```

All original/link/controller/toolchain postchecks pass. The names, namespace
and scaffold checks are fixed-stock evidence, not proof of every private ABI
or universal5.10.160 compatibility. Loading remains disallowed at this stage.

## Source Delivery And Independent Rebuild

Kit: `/srv/wpe-build/research/mali-g17/stock-reset-source-kit-20261028-a`.
The253,385,655-byte `stock-gpu-source.tar.gz` has SHA256:

```text
f47d097f35a36525c34571bbce5a76484edd1192e77765beb9327e385369d18f
SOURCE-MANIFEST.json
5f9da63eb35fbd6f627c1b408ca705c9dccf0e0aca555c7349415572bae3e83d
```

Version2 includes the fixed complete upstream Git snapshot, exact patches,
overlays/helper preferred sources, original/generated configurations, build and
inspection controllers, export inputs, and original license/exception notices.
No firmware Image/dump, user data, driver binary, compiler or Mali userspace blob
is inserted. New code does not extend an upstream syscall exception or replace
ARM/Rockchip notices with the browser license.

Explicit `--unpackaged-modules` binds the built kernel cohort before browser
assembly. It does not pretend that an AMR/runtime was verified. With `--runtime`,
the exporter also requires exact packaged copies. Both modes preserve false
hardware/binary/public gates. Generated rebuild arguments are target-specific;
the new kit requires devfreq, and its offline verifier checks that pairing.

Independent rebuild root:
`/srv/wpe-build/research/mali-g17/stock-reset-source-rebuild-20261028-a`.
Only the archive supplies preferred source/controllers; a new isolated kernel
checkout and build roots reproduce **all three exact KO hashes above**. Actual
stock Image/kallsyms/scaffold and the compiler remain separately supplied,
hash-checked prerequisites as documented. The source kit verifies again after
the build, with no generated files added to it.

The initial harness used Python`-I`, which removes sibling script imports, and
stopped before compilation. Its failed receipt is retained. The final harness
uses documented`-B` and sanitized`-E -s`; system Python independently verifies
the archive without adding test paths. The standalone archive fixture also
rejects config mutation and attempted binary-approval promotion. Rebuild proof
is a separate receipt; the original source archive is not edited to promote it.

Private evidence:
`/srv/wpe-build/chromium-pen/logs/stock-reset-*` and
`retirement-production-*`. Guard failures from the unmodified old linker,
the missing-constant refactor attempt and invalid Python environment remain
separate from final passing controls.

## Verification And Disk Reserve

`npm test` passes the default repository suite. The actual archive fixture
passes standalone verification, byte/mode mutation refusal and no-promotion
checks. `npm run check` exits0 with the existing optional cnpm recommendation.
Independent source reconstruction, actual three-KO identity and all retained
failed controls are recorded separately rather than inferred from these tests.

The full remote-verified LFS prune preview confirms that old cache objects lack
remote backups, so no ordinary prune is applied. Instead29 cache-only objects
absent from all Git references are losslessly archived on the other local
filesystem. Each source/member SHA256 is verified before removing its redundant
cache copy; all41 all-ref objects remain in place. Git refs/index and current
HEAD LFS fsck are checked before/after. No repository history, current file,
source, SDK, system file or rollback AMR is deleted.

This reclaims8,846,016,512 bytes and restores approximately23GiB free on the
build filesystem without lowering its20GiB reserve. The archive path and object
restore index are in private `stock-reset-lossless-lfs-cache-archive-20261028.json`.
Archive SHA256:

```text
499c02b9e77399d5b9d3dfdc85873ad1ca5e5089eb2b14f0e58ab2f2565dc122
```

To restore, first verify that hash, then extract the archive's regular
`objects/<prefix>/<prefix>/<oid>` files under
`/srv/wpe-build/git-lfs/web_browser`, keeping existing files. No data is uploaded
and no LFS storage configuration, cache symlink or object naming is changed.

## Final Binding

The final audit reopens the actual modules, repeats source/native pairing and
KO-function comparison, verifies all current recorded link inputs and exported
preferred-source bytes, checks the independent rebuild receipts, and binds the
tests, failed controls, read-only census and lossless-cache receipt. The profile
proposal records actual module/build-note identities but grants no admission.

```text
stock-reset-cohort-final-binding-20261028.json SHA256
a4ba04d8e175cb6f88ccbb4d5d0c93ba863793884bd8e27da649e9f5699b46f9
independent-source-rebuild receipt SHA256
270055b6c0c3a79f5c2efd842198f7665162f767273a049b68c30b23dc5fa579
```

## Next Required Work

The native owner/profile and packaging still pin the older cohort. Update them
only with this link/source binding, then rebuild native supervision and its
dependency/ABI manifests. Revalidate the live boot and actual stock interfaces
before any module operation; archived Image evidence alone is not fresh boot
admission. Exercise owned-reference return without forcing module removal or
mistaking an observation timeout for completed kernel work.

Then test real GPU/EGL/browser rendering, Home, sleep/re-entry, fault handling
and resource return on Orange/Y02. Y07 keeps its stock driver and separate
borrowed-node tests. All three remain online in this batch's read-only census,
with preceding boot/taint values and no named browser process. No new KO, app,
touch injection or user-data change occurs here. The complete GPU-primary
Chromium/input/capture/MPP/WebRTC/public-delivery goal remains active.
