# Mali Source And Binary Reproduction

## Scope

2026-10-18: offline reconstruction of the shipped g17 driver, followed by source
candidate compilation. This does not load a module, build a replacement kernel,
repair the remaining OPP consumer mismatch or accept Chromium on another SKU.
WPE, browser packages, installed drivers and user data are unchanged.

## Fixed Inputs

- Source outside the Android SDK:
  `/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`, clean
  revision `acdf68dc443a7c9a68be769abc6cf4d85617f283`.
- Preparation config SHA256:
  `be1316e388224bbdb7c44005e7fcacbee34949d98909f337a9149b7cde777076`.
- Shipped bifrost_kbase.ko SHA256:
  `a06aeccd04f13038b4473c30dfb3073e4126354a03945a99509954cbe7e5607f`.
- Arm GCC10.3 archive SHA256:
  `1e33d53dea59c8de823bbdfe0798280bdcd138636c7060da9d77a97ded095a84`.
  HTTPS/checksum provenance is in the preceding power-lifecycle report; no
  independent OpenPGP verification is claimed.

The archive is safely extracted with Python's data filter to the private
`/srv/wpe-build/research/mali-g17/gcc103` directory. All6211 entries are verified
against the pinned archive, including file bytes, executable bits and symlinks;
unknown files or paths escaping the root fail closed. No shared SDK is replaced.
Stage receipt `gcc103-stage-20261018.json` SHA256:
`5d3979e1e348f0681d175e10da8e1356669f6e28b3a7bf0437ab15e55b22f0c1`.

## Original Control

`compile_g17_candidate.py --unpatched --historical-config`, with the explicit
GCC root/archive, preserves the original config byte-for-byte, uses the original
warning wrapper and six jobs/one aggregate link. The source and compiler tree
revalidate unchanged after compilation. No old Makefile or cache is rewritten.

Private output `compile-only-qng6mnfx` produces AArch64 REL object SHA256
`f000c45d98c86d750990344a5e066505343d472e6c2d9a3f5c9d1688dafd83ed`;
receipt SHA256:
`ae5dc90bc6cc5c3b65fd5e074dbd46406b037f045cca8d8cc7b8b12064ac64f8`.
The receipt binds the controller, full compiler archive tree, source, config and152
Kbuild command records. The compiler/version string matches the stock GCC10.3.1,
and generated config SHA256 remains exactly the inventoried input above.

Against the shipped KO:

- Main `.text` is byte-identical, SHA256
  `1db9c3428aab36c7c4dbf01a07d700165bec611b0850e3897e9625eac27ff066`.
- All1509 sized function symbols, grouped under1389 names including duplicate
  locals/aliases, match in machine bytes and normalized direct code relocations.
  There are no added, missing or mismatched function-name groups.
- The comparison does not mask relocation instructions. Only the generated
  `__this_module` definition is normalized between aggregate and final-module
  stages; both original definitions remain in the report. Weak or incorrectly
  placed substitutes are rejected.
- All134 allocated-section differences are the explicit aggregate/final-module
  structures: per-symbol export folding, discarded addressability references,
  notes/modinfo, module descriptor and one-byte PLT/ftrace placeholders. The
  pinned `scripts/module.lds.S` and ARM64 module linker script describe these
  transformations. They are reported, not silently accepted as ABI equivalence.

Comparison report SHA256:
`6d7bd3ea8583175bea15a3800e20e6250711e808f6cc9d0204b65c286eca0c6d`.
This strongly identifies the driver source/build assumptions; it does not prove
the stock kernel's private layouts, final module descriptor or all data/export
semantics. The original module's known power faults remain faults.

## Candidates And Compile Regression

The same historical GCC profile, now applying only source patches0001/0002,
produces `compile-only-pp8ucdkx`. Object SHA256:
`d8796830cd8c9adbae92ceb8a2f9458de1da449eebe718d03b0a1b81b03deaf4`;
receipt SHA256:
`01cb001d7255ff0291b2e3f2ff5342560006bf5695516d0536ec0a0b2c8fa3a0`.
The only new undefined symbol is dev_pm_opp_unregister_set_opp_helper. Raw-body
changes are reported separately from moved relocation addresses and compiler
outlining; a changed address alone is not diagnosed as a new behavioral defect.
Candidate comparison report SHA256:
`d1ca766e47848c49a3d72701c4baf8bc33444e356aa0504e508fd5ad4c314b90`.

Default Clang18 is separately recompiled as `compile-only-2e1xiwzx`; object SHA256
`cf1d9bce51d61e4346270c9e9abf040770b667206f01df131bd3b85e1761e1b6`,
receipt SHA256
`5015ad7e8bd7b97bd4727877cbcc9e0b2b01fb91483d015979d56f3ba5994b6f`.
There is no silent compiler fallback or retrospectively relabeled old receipt.
All outputs are relocatable objects only, not KOs; no modpost/stock export
closure, firmware build or device installation is inferred from compilation.

## Read-Only Firmware Check

Only landscape serial MEB0400008900794 is read; the Android phone receives no
operation. Current notes match Build ID
`ced1bf1edd3947804c5a05bb153d5b4b78fce44d` and the earlier pinned boot Image.
The live new-import function exists. Function presence in kallsyms alone is not
an export check: the offline Build-ID-matched Image additionally contains one
PREL32-shaped export entry for the function, with empty namespace and four
consistent neighboring entries. No kernel-memory read, regulator operation or
module-resolution attempt is performed.

Private `opp-export-metadata-20261018.json` SHA256:
`c1204c7046da3e52531c8df6d557a1602076f783eecec2d2d7b2e005dc6a1437`.
Its parser is separate from the immutable FIT inspection and records its own
hash. This supports export availability, not complete kernel ABI acceptance.

## Test Boundaries And Next Work

Eight compile/archive guard tests are in npm test. Six additional tests use real
Clang-built ELF fixtures through the existing pyelftools environment, including
AArch64 cases and explicit x86_64 rejection;
they prove that identical instructions with different imports do not compare
equal, and that module scaffolding normalization cannot become an ABI pass.
No target code is executed by those fixtures. Large kernel/compiler inputs are
explicit external inputs, never downloaded by npm tests.

Full `npm test` passes in `g17-gcc-baseline-npm-20261018.log`, SHA256
`6657d9fc4ef948db3e44b904d0a42e9e9e668e7fde7ca71dd2946967dc3824c0`.
The separate six-test ELF run is `g17-object-fixtures-20261018.log`, SHA256
`fbc53764678b72f0b13e6d61108dbd00908a576535997bcd54dae5ae505aba72`.
Rehashing all three objects/controllers and all463 captured command records
passes; none of those recipes references the old /home/pve or /Users/me hosts.
`npm run check` returns0 with the existing optional cnpm recommendation and
Node http_parser deprecation warnings.

Before a device candidate: repair OPP regulator ownership and delayed-power-work
teardown, regenerate/review module metadata and imports, then run bounded owned
power cycles before browser testing. Keep existing-device-only autoload
containment. No source/compile result here closes those gates or the full
Chromium adaptation goal.
