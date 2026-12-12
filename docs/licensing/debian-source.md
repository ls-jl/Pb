# Debian source recovery for Pb 1.2.1

This is a private, historical collection for the normal ARM64 AMR, not a new
build or a release decision. It covers the Debian-derived shared libraries in
`assets/browser-runtime/lib/`. It does not classify every file as LGPL. Keeping
all matching Debian packages avoids guessing a license from a SONAME or the
SDK's much larger notice tree.

## Result

- AMR SHA-256: `87d057a5e485bab97bf9451a7979d40b1c5803c4c3d6c9c77ce7f700961ccc25`.
- Source revision: `07dbb437d54f304f1d8e59c30565064835eb4411`.
- 63 runtime library files checked against the AMR. 50 match regular file
  members of 42 locked Debian Bullseye arm64 binary packages byte for byte,
  from 38 distinct source packages. Five more come from two locally rebuilt
  source packages. All 40 source packages are complete against the signed index.
- The eight deliberately excluded files are three Weston, three MPP and two
  V4L libraries. No inference about Chromium, static dependencies, JSAPI,
  modules, GPU-specific directories or libraries on the target system.
- The private directory has 131 Debian files: 40 descriptors, 41 original
  archives (including SQLite's additional archive), 32 Debian tarballs,
  eight Debian diffs and ten upstream signatures. Seven metadata/recipe files
  bring the total to 138 files, 270,515,714 bytes.
- `manifest.json` SHA-256:
  `43547498bca98dabe82c368da99ee76933f6370dd5c38642e66ad4c53fd44647`.
  Look up a basename under `libraries`; its `origin.source` pair selects a
  `packages` entry with directory URL, filenames, sizes and SHA-256 values.

Selected mappings (full inventory in the private manifest):

| Runtime libraries | Debian source | Source version |
| --- | --- | --- |
| libasound | alsa-lib | 1.2.4-1.1 |
| libglib, libgio, libgmodule, libgobject | glib2.0 | 2.66.8-1+deb11u4 |
| libatk-1.0 | atk1.0 | 2.36.0-2 |
| libatk-bridge-2.0 | at-spi2-atk | 2.38.0-1 |
| libatspi | at-spi2-core | 2.38.0-4+deb11u1 |
| libblkid, libmount | util-linux | 2.36.1-8+deb11u2 |
| libgcrypt | libgcrypt20 | 1.8.7-6 |
| libgpg-error | libgpg-error | 1.38-2 |
| libgudev | libgudev | 234-1 |
| libsystemd, libudev | systemd | 247.3-7+deb11u5 |
| libnspr4, libplc4, libplds4 | nspr | 2:4.29-1 |

## Reproduce

Use the project root with the historical Git object available. Requires
Python 3.11+ with `python3-apt`, Git, `dpkg-deb`, `gpgv` and Debian archive
keyrings. The local system keyring lacks one of the three signatures, hence
the additional archive key below. Supply trusted keyrings only.

```sh
build=/srv/Pb-build/Pb/builds/license-1213
out=/home/ls-jl/dictpen/Pb-Licensing-1213/debian
python3 -B chromium/scripts/collect_debian_sources.py \
  --amr "$build/packages/normal/8001237796221269.1_2_1.amr" \
  --sha256 87d057a5e485bab97bf9451a7979d40b1c5803c4c3d6c9c77ce7f700961ccc25 \
  --runtime "$build/pen/runtimes/pen-m150-44c401e41024-ec0dcee1424c1769" \
  --revision 07dbb437d54f304f1d8e59c30565064835eb4411 \
  --sdk /srv/Pb-build/glibc231 \
  --keyring /srv/Pb-build/sdk/keyrings/archive-key-12.gpg \
  --output "$out" --offline
python3 -B -m unittest chromium/tests/test_debian_sources.py
```

The offline run reuses the collected files and requires the original SDK
`apt/lists`, `apt/archives` and lock; it does not fetch missing artifacts.
For initial collection use a **new** private output path, omit `--offline`
and optionally pass `--cache /srv/Pb-build/Pb/builds/cherry-compat-20261204.emwBRq/sources`
for the six cached NSPR/systemd files. Only missing index and source files
are requested from [Debian's archive](https://deb.debian.org/debian/).
Existing files must match. A failed download is reported by filename; rerun
for missing files, or use a fresh directory for conflicting bytes. No
extraction to disk, package installation or device access is needed.
The collector limits output to 450 MiB and checks for more than 1 GiB plus
8 MiB of headroom before each write. Other writers can change free space.

## Evidence and limits

1. The runtime manifest matches the embedded manifest after omitting the
   local-only `content_identity`. Check actual ZIP bytes and staged bytes
   against the manifest for each library and the compatibility notices.
   The SDK lock SHA-256 is
   `54884f63155d211d0a20c16a8170f6d326be923134e2bec4a2e1900233c9f42a`
   in both build receipts.
2. Verify the cached Bullseye `InRelease` with `gpgv`, including the Bullseye
   archive signing key. Use its SHA-256 and length for the uncompressed
   arm64 `Packages` and [Sources.xz](https://deb.debian.org/debian/dists/bullseye/main/source/Sources.xz).
   Match each stock library to a member of a locked, index-verified
   `.deb`, not merely a similarly named file in the sysroot. Preserve
   epochs and explicit source versions. See Debian's
   [archive trust model](https://manpages.debian.org/bullseye/apt/apt-secure.8.en.html)
   and [Source field](https://www.debian.org/doc/debian-policy/ch-controlfields.html#source).
3. `glibc229_libraries` is a compatibility stage, not a shipped glibc
   package. Its receipt SHA-256 is
   `983f38e74da09e2f5a11701bab5de23104be0e1beb322af4bab6f8b454432c75`.
   Match its five output hashes and four source pins; the first-stage
   inputs are the Debian originals **and** Debian packaging. The historical
   `chromium/glibc229_libraries.py` applies Debian's patch series and then
   Pb's systemd gettid patch. The collector preserves that recipe,
   `glibc229_sources.json` and `systemd-247-glibc229-gettid.patch` from the
   named revision as flat evidence files, not a self-contained build tree.
4. Require all files in the signed Sources record, including the `.dsc`,
   and compare the exact non-descriptor set to its `Checksums-Sha256`.
   This verifies archive provenance, not individual uploader or upstream
   signing keys. See [Debian Policy on source packages](https://www.debian.org/doc/debian-policy/ch-source.html).
   This is a historical snapshot, not a claim about current updates.

Where LGPL 2.1 applies, review distribution of the library itself separately
from the work linked to it ([GNU LGPL 2.1, sections 4 and 6](https://www.gnu.org/licenses/old-licenses/lgpl-2.1.en.html)).
This collection does not establish relinkability, reproduce the builds,
deliver source to recipients, change any license or grant a platform exception.
