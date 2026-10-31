# Private G17 Matching Source Delivery

2026-10-20, based on browser repository `c454630`. This advances corresponding-
source preparation for the coherent candidate from
`CHROMIUM_G17_COHERENT_KERNEL_STATUS.md`, not stock ABI, hardware, DT/boot or
public-release acceptance. No browser runtime, AMR, driver or device is changed.

## Delivery Contents And Binding

`chromium/scripts/package_g17_source_bundle.py` requires the clean non-Android
`acdf68dc443a7c9a68be769abc6cf4d85617f283` source, inventoried original config
and successful existing coherent-build receipt. It independently rechecks all
recorded artifacts, configuration, build log and2789 Kbuild command hashes.
Original controller/policy and all15 patch hashes must still match that build.

The package contains:

- An independent, complete one-commit shallow Git object closure, no inherited
  remote configuration, hooks, external object alternates or full history.
- Kernel0001-0004 and driver0001-0011, original build controller/policy and the
  source packager, original/built configuration, original build receipt.
- A complete per-entry inventory of the patched source, unchanged kernel GPL/
  syscall notices, original project tooling license and offline reproduction
  instructions. Full kernel license material remains in the source snapshot.

The snapshot's Git archive SHA256 equals the original actual build input
`f406b0050f50572a0f326f433a387f83ada2727c43a8543ec46bbf172502be90`.
All86551 replayed source entries, including modes and symlink targets, match
the linked build tree exactly. SHA256 manifests bind every delivered file;
streamed archive verification checks content, modes, ownership, duplicate/unsafe
paths and unsupported entry types. The wrapper normalizes uid/gid/time and gzip
headers; it does not claim repeated Git packing always produces identical bytes.

The output/archive stay private0700/0600. Source byte contents are not rewritten.
Temporary source/snapshot copies are removed after verification. Original
reference, old build, SDK and rollback materials remain unchanged.

## Safe-Extraction Failure And Repair

Delivery `source-delivery-20261020-a` passed archive transport verification,
but its first offline-restore attempt failed strict mode comparison before clone
or build. Host umask created0664 files; safe data extraction tightens these to
0644 and adds owner write to0444 Git pack files. All contents and executable
bits matched;28 mode entries differed.

The repair normalizes only the new staged payload to0644/0755 **before** manifest
generation. Privileged modes/links/special files are refused, not silently
normalized. The real safe-extraction regression now requires exact full-mode
equality. The failed archive is retained; only its proven-identical owned
extraction copy is pruned. Failure record under
`source-rebuild-20261020-a/offline-restore-failure.json` SHA256:
`a720cd7309e199590ac4f700795bad5407b6e886645ba0c35135479cb24b2a8e`.

## Verified Delivery Identity

Private root `/srv/wpe-build/research/mali-g17/`:

| Evidence | SHA256 |
| --- | --- |
| `source-delivery-20261020-b/private-source-bundle.tar.gz` | `e2713f7d1e56da3d83f45253c67b4d0f6a7099c0eaaa89fd25747cf4fcdcfdd3` |
| Delivery `receipt.json` | `d4d553b7a058f1a05d4ce9f6b754acbcfcec0964b48822f952c456d6b7047fce` |
| Archive `manifest.json` | `18894914367c95218445761361c9475475317f398ddb8fdbe1f293fe2cd31238` |
| `source-rebuild-20261020-b/restore-receipt.json` | `f24e7fd1412c0526cfca53fe93bb00bd6d3c516e529ce69292b0a9a18755e7d9` |
| Archive patched-source inventory | `d40de1e8e946603c24f0351c8f8486e0436eb749c07ac97f7029153609f8a917` |

The archive is258026322 bytes (about246MiB),34 payload files. It does not copy
the reference's1079884-commit history or the GCC installation. Actual safe
extraction verifies every file's bytes/mode, and an offline local clone restores
the exact clean one-commit source. Both bundled build scripts remain byte-for-byte
identical to those used for the original coherent build.

## Actual Offline Full Rebuild

The delivered archive is verified/extracted, cloned over local file transport,
and its **bundled** original controller executes `Image modules -j6` in a new
empty output. No original object/cache/output directory is reused. Result:
`source-rebuild-20261020-b/build/coherent-kernel-381sivm6`, successful full link
and normal modpost/import checks. Original/new inputs remain unchanged.

All seven final artifact bytes equal the original build: `.config`, `vmlinux`,
`System.map`, `Module.symvers`, `modules.order`, ARM64 `Image` and
`bifrost_kbase.ko`. In particular:

- Image `ace6738af537e4f0c97a38135e7d6eae386274c1942e5ed5f11105e24efb7ae9`.
- Module `bc945a2d0f6e714ec9f6e050b78c10b914191189b826abdb700d3c3b418e79f0`.
- Config `e0116b5fe136002fe30a57de2c31894f3778b77cc54846dea9c62b61af1bf1f5`.

The new patched source inventory again matches all86551 entries, and all322
managed import resolutions match. Controller commands and2789 Kbuild command
files compare equal after replacing **only** the known output/reference/project
directory prefixes; no compiler flags, times or features are discarded. This is
same-machine/different-directory bit-identical reproduction, not a claim about
all compilers/hosts. The existing vendor MPP Git-version fallback still prints
a fatal-looking missing-repository message; make succeeds and authoritative
revision comes from the receipts. It is not a warning-free build.

| Additional private evidence | SHA256 |
| --- | --- |
| Rebuilt `coherent-kernel-381sivm6/receipt.json` | `3d9c24eb6759c19d4e1f1ea28727dc1d573a8ee85ea04362ab837ea49afb3c0a` |
| `source-rebuild-20261020-b/comparison-receipt.json` | `416735749f35a3e6bd723af041be770b3700c620e3db8feda520c521255d63ff` |
| `source-delivery-20261020-b/rebuild-proof.json` | `f0c1c83d5e26d64108f3541563b99990538f1af3b65f72f42822d19583af49a1` |

The detached rebuild proof binds archive, delivery, restore, original build,
new build and independent comparison receipts. The archive/instructions were
created before the rebuild and conservatively make no reproduction claim;
they are not hand-edited afterward. This later proof supplies the actual result.

## Tests And Remaining Gates

Nine source-independent tests exercise real Git fetch/fsck/offline clone,
isolated environment and preserved original repository; deterministic archive
transport, hostile paths/links/ownership/modes, safe extraction; source inventory
and changed-artifact/config/receipt/command-path refusal. These are packaging
tests, not ASan or physical execution of kernel code. Earlier real-function
sanitizer evidence retains its independent scope.

Final frozen-source `npm test` exits0 with `check_repo: all checks passed`.
Log `/srv/wpe-build/chromium-pen/logs/g17-source-delivery-final-npm-20261020.log`
SHA256 `314cfcad6dd12bdbcb8a2a1af7b8ae7022084f93b0faebbf3755dece9aeaf510`.
`npm run check` exits0 with existing optional cnpm recommendation/Node HTTP-
parser deprecation, not a warning-free environment. Log
`g17-source-delivery-check-20261020.log` SHA256:
`d6afd196cb1a423645f7bab67e2dcfeb45b89205437bcea08f1f64ae29b649a5`.

The bundle contains preferred source and a working replay path, not a completed
whole-tree distribution-license audit or source offer/legal approval. Embedded
source/firmware provenance, Mali userspace redistribution, codec patents,
sandbox and browser publication remain separate gates. No compiler payload is
added separately, but that is not a blanket claim that upstream source contains
no binary resources. Nothing is publicly uploaded or copied into an AMR.

The resulting managed-interface module must not load on stock X7: its required
three new OPP APIs are absent there. No same-version universal KO, new DTB/boot
image, recovery/flash authorization, power/monitor lifecycle on hardware or
second-SKU acceptance is inferred from source packaging or host compilation.
