# Pinned Third-Party Source

`librga/` contains the 52 Linux build inputs pinned by
[`licenses/rga/source-files.json`](../../licenses/rga/source-files.json).
They are imported byte-for-byte from the verified source archive, including
`im2d_api/im2d.h`, its companion headers, C/C++ implementations, Meson files
and original notices. Three upstream headers intentionally have no final
newline; do not normalize them or add project-license headers.

The SDK commit and component tree are provenance identifiers, not a separately
asserted upstream librga commit. See
[`licenses/rga/source.json`](../../licenses/rga/source.json) and the
[source/license guide](../../licenses/rga/README.md). The component retains
Apache-2.0 and its permissive DRM-header notices, not the root project's MIT.
No library, SDK, firmware, kernel module or Android build tree is imported.
The upstream C++ declarations use `NULL`; callers must include a standard
definition such as `<stddef.h>` before `<im2d.h>`. That upstream prerequisite
is retained rather than changing the locked headers in place.

This is the repository's editable RGA source location. Existing external
candidates/caches are immutable build artifacts, not a second development tree.
Do not fix a build by mixing a different `im2d.h` with a locked library.
An intentional upstream update must update and review the source inventory,
not silently bypass its hashes. RGA remains an optional target; adding source
does not enable it in the normal browser runtime.

From the repository root:

```sh
JOBS=6 python3 scripts/build_chromium_rga.py --source chromium/third_party/librga
```

The normal explicit SDK/toolchain requirements and source checks still apply.
