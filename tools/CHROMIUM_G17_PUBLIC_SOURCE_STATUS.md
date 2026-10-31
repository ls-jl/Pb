# G17 Public Source Companion And Cold Rebuild

2026-10-20, following GPU-default work at `ccd3ad0`. This batch publishes source
inputs, not a GPU binary, kernel installation or whole-browser release.

## Public Delivery

The generated source companion is publicly available at:

https://github.com/ls-jl/WPE4YDPv2/tree/source/g17-managed-20261020

Immutable commit: `cb94ee44dd47026919139ad6aaea7c5e88c197e4`.
Its30 text files total481036 bytes, including all four kernel patches and eleven
driver patches, exact original/built configs, original build scripts, per-file
notice review, GPL/exception/MIT notices and reproduction instructions. No KO,
Image, Mali userspace/firmware/compiler payload, device log, private key or token
is uploaded. The source branch is a separate **root commit**, not a push of local
browser history or its old binary/LFS objects. Remote `dev/main` remain unchanged.

GitHub tree `b7e79563797665194adcfb3b52a5a61b5893a8cf` is anonymously readable.
All30 remote blob IDs/modes match the locally reviewed source export. A fresh
single-branch public Git clone also passes the standalone verifier and every
SHA256SUMS entry, with no browser checkout needed. It has exactly one root commit
and no working-tree changes. HTML fetch through the web helper was restricted;
anonymous API readback and actual Git clone, not that failed fetch, establish
public availability.

## Exact Public Baseline And Scope

The provided non-Android baseline is itself available in Rockchip's public repo:
https://github.com/rockchip-linux/kernel/commit/acdf68dc443a7c9a68be769abc6cf4d85617f283

Official commit/tree IDs match the reference and fresh public fetch:
`acdf68dc443a7c9a68be769abc6cf4d85617f283` /
`b43acf827e54177453b8097668356a9ae4fa2c03`. Upstream reports unsigned; no signed
commit or OpenPGP verification is invented. Export replays all15 source patches
and compares all86551 entries with the actual linked build, including content,
types, permissions and links. Notice prefixes for all ten modified files remain
intact; the new OPP header explicitly declares GPL-2.0-only.

`mali_kbase_devfreq.c` retains its two differing SPDX lines. Publication relies
on GPLv2 without asserting a new syscall exception for that file. No exception
is extended to other files. Tooling is separately MIT, not a relicensing of the
GPL kernel changes. This is a reviewed text-only source companion, **not** a
whole-kernel firmware/license audit or public approval of a kernel/browser binary.
Future binary distributors must offer the complete matching corresponding source
through an appropriate distribution method; this patch pointer alone and assumed
permanent third-party hosting are not declared sufficient. The older complete
source snapshot remains preserved, not retroactively labeled publicly uploaded.

## Actual Public-Input Cold Rebuild

A fresh anonymous upstream fetch supplies the unmodified baseline; the source
companion's **copied original scripts** run `Image modules -j6` in a new output.
No previous object/output cache is reused. Rebuild output:

`/srv/wpe-build/research/mali-g17/public-reproduction-20261020-a/build/coherent-kernel-urzkchmo`.

All seven artifact bytes equal the original build and companion manifest:
config, vmlinux, System.map, Module.symvers, modules.order, Image and Mali KO.
The config is `e0116b5fe136002fe30a57de2c31894f3778b77cc54846dea9c62b61af1bf1f5`;
Image is `ace6738af537e4f0c97a38135e7d6eae386274c1942e5ed5f11105e24efb7ae9`;
KO is `bc945a2d0f6e714ec9f6e050b78c10b914191189b826abdb700d3c3b418e79f0`.

All322 import resolutions,2789 Kbuild command files and34 controller commands
match after replacing only exact output/reference/project directory prefixes.
The first comparison's JSON escaping prevented replacement of the Chinese
reference path; comparison of the same Unicode strings fixes that diagnostic,
without dropping flags or changing artifact checks. Full preferred-source
inventory remains `d40de1e8e946603c24f0351c8f8486e0436eb749c07ac97f7029153609f8a917`.
The vendor MPP Makefile still prints its known fatal-looking missing-VCS message
and succeeds; this is not advertised as a warning-free build.

This proves same-machine/different-directory reproduction of those exact inputs,
not all hosts/compilers, stock-X7 ABI, electrical/DT safety or device acceptance.
The managed module still needs three OPP APIs absent from stock X7/#5. No insmod,
module removal, device/flash operation, browser change or cloud-game occurs.

## Evidence

Under `/srv/wpe-build/` unless stated otherwise:

| Evidence | SHA256 |
| --- | --- |
| `research/mali-g17/source-companion-20261020-a/SOURCE-MANIFEST.json` | `69271ca3a2e8b1deeb0d4ca4f12d54bbae2f8f763749b046a7980b80d6d71a6c` |
| Fresh build `receipt.json` | `a37eb080344e01f0771518e9af00b5fd09dbc108b07c321fb1855d36c2e3368e` |
| `research/mali-g17/public-reproduction-20261020-a/comparison-receipt.json` | `0b6a2c3ba734586e065289be15d1a98b7a365aa61c804fb8f7ba100d7b6c4642` |
| `chromium-pen/diagnostics/g17-source-publication-20261020-a/receipt.json` | `861d856fba88a665b2790a7871f67d1a516519cfc577ad515ffe08b0aaa98b6e` |
| `chromium-pen/diagnostics/g17-source-publication-roundtrip-20261020-a.json` | `8d6b5e55a1cda6bc7cc8776225c1f91eba45d019732f7d121faaec2cc1962040` |

Six source-independent unit cases run in npm; three explicit-input cases also run
against the actual generated companion (all nine pass). They test real text,
credential/binary/link rejection, notice retention and standalone verification;
they do not pretend to run kernel hardware. Full `npm test` exits0, including
existing native sanitizer suites. Log `g17-source-companion-npm-20261020-a.log`
SHA256 `48ca6799d11ec1baa3e1b522c37a99814037c6bca77f6bd90e847829a11b3f3e`.
`npm run check` exits0 with the existing optional cnpm/Node-parser warnings; log
SHA256 `c11a162b265834bd47864982c41a532566390f2f6a3b9c0583b9b15841401266`.
Logs stay under `chromium-pen/logs/`; private paths/logs are not published.

## Cache And Remaining Work

Exporter temporary full-source replay copies are removed automatically. After
all artifacts and command hashes are revalidated,2219 newly generated `.o/.a`
cache files (52511988 bytes) are removed from this fresh output only. Seven final
artifacts, configs/commands/receipts, source trees, public Git clones, SDK and
original build remain. The pruned output is historical cold-build evidence,
not an incremental-build directory. Cleanup receipt
`chromium-pen/diagnostics/g17-public-source-object-prune-20261020-a.json` SHA256
`de284a5c090259e0d6ad203ff9c1d07ab6b7bf0ba3f00fcb8555c5c24b10f5b2`.

Public GPU userspace authorization and source availability no longer imply a
categorical private-GPU policy, but matched kernel/DT/recovery, actual GPU/media/
input performance and public-security gates remain open. No universal KO or
permanent WPE replacement is claimed; the full adaptation goal stays active.
