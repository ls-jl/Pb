# Source-Built Linux RGA

This catalog identifies a Linux userspace RGA component, not a kernel driver.
It does not change Mali authorization or satisfy the separate GPL obligations
for kernel modules. No kernel, boot, DTB or installed browser file is modified.

## Source And Notices

`source.json` identifies the supplied SDK commit and component tree. These are
SDK identifiers, not an asserted upstream `librga` commit. `source-files.json`
locks the 52 files needed by the original Linux/Meson build. The API reports
`1.9.3_[2]`; Meson's library version is `2.1.0`, with SONAME `librga.so.2`.
They are different version fields, not a claim that the old WPE binary matches.

All 52 locked files are now included at
[`chromium/third_party/librga/`](../../chromium/third_party/librga/), including
`im2d_api/im2d.h` and its full companion-header set. They retain the original
bytes, notices and line endings; this is not a header-only ABI approximation.
The current 1.1.3 normal package does not carry the optional RGA userspace
library. Its inclusion in this source tree does not change that runtime choice.

The original source declares Apache-2.0. Its complete `COPYING` and the three
permissive DRM header notices are copied verbatim into each candidate. Original
copyright headers, including the Google synchronization code, remain in the
source archive. Android build files, unused GPL-licensed Debian packaging,
samples and documentation images are excluded; shared source files bearing
Android-related names still compile under the original `LINUX=1` guards.

The old `assets/wpe-runtime/lib/librga.so.2` is neither replaced nor retroactively
authorized by this catalog. The candidate is built from locked source, not
copied from that binary. Recorded declarations/materials are not blanket legal,
patent, security or complete browser-release approval.

## Build And Reproduce

With the project's local ARM64 SDK and Meson/Clang18 installed:

```sh
JOBS=6 python3 scripts/build_chromium_rga.py --source chromium/third_party/librga
```

The source may be the supplied component or the verified extracted source kit;
routine builds do not need the whole SDK Git repository. Inputs must match the
committed lock. The one-time `rga_source.py --import-from-sdk` path only accepts
the exact reviewed SDK tree and refuses to overwrite an existing lock.

With the default work root, candidates live under
`/srv/Pb-build/Pb/build/rga-source-<hash>/candidate`.
They contain the library, matching developer headers, original notices and
`share/sources/librga-source.tar.gz`. The manifest binds actual C++ dependencies,
compiler-resolved link candidates, compiler/linker tools, generated options,
build commands, recipe hashes and payloads. SDK headers are checked before and
after compilation. Linux/AArch64/O2/no-LTO/no-PGO, six compile jobs and one link
are verified against actual generated settings, not merely requested flags.

Verify the source archive with `rga_source.verify_source_archive()` before
extracting it. Rebuilding that kit must reach the same fingerprint and ELF
hash; a mismatch preserves the new workspace and fails rather than overwriting
the accepted candidate. Matching rebuilds retain their transcript and remove
only the newly created duplicate workspace.

## Hardware Boundary

`build_chromium_gbm_layout_probe.py --rga-source <candidate>` builds an explicit
offscreen test against that candidate's actual headers. The device collector
requires `--source-rga`, exact source/ELF/header bindings, a known AArch64 pen,
an existing GPU node and idle resources. It never loads modules or commits KMS.
The source-built profile runs two fixed 18-case segments, each retaining the
original 60-second process alarm and outer deadline. Both native completion
records and all cases are required; partial or reordered segments fail.
RGBA and BGRA destinations are checked in all four directions. Separate copy/
pixel-verification timings are diagnostic observations, not browser FPS.
The collector saves before/after evidence and attempts owned-file cleanup even
when an audit fails; failure is not converted into acceptance. The older
binary/header probe profile remains distinct.

Offscreen copy/rotation success does not prove browser acquire-fence handling,
buffer retention, RGA output scanout, UI performance or public delivery. Those
gates must pass before any browser runtime adopts this library.
