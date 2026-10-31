# Verified Chromium Build Storage Recovery

2026-10-20, project base `3925ff5`. No device data, installed libraries,
source, SDK or sealed AMR is removed. This is build-host storage maintenance,
not a browser memory optimization or new-engine acceptance.

## Expanded Package Copies

`chromium/prune_package_staging.py` gains explicit `--native-libs` support.
The default still handles only expanded runtime copies. With the flag, both
`libs/` and `.falcon_/libs/` must match every sealed AMR native member and its
receipt's JSAPI digest. All requested trees in a package are checked before
deletion; links, foreign app IDs, changed contents, incomplete metadata and a
busy build lock are refused. The canonical JSAPI output is never a candidate.

Seven actual-tool tests pass, covering opt-in, dry-run, idempotence, recovery
from the unchanged AMR, mismatched/extra/linked native files, missing metadata,
concurrent modification and build-lock refusal. The frozen full `npm test`
also passes. This does not make arbitrary unrecognized staging safe to delete.

The verified selection removes 2,736,808,120 logical bytes from 155 owned
package stages. Archives, receipts and unrelated files remain. Unknown layouts
are skipped, not force-deleted. The unstripped `8577019d` control engine has a
separate Zstd backup with a verified decompression hash and original build
receipts at `rollback/engine-8577019d-pre-cache-scan-20261020-a`.

## Preserved Retired Runtimes

To retain rollback while recovering the build partition, 61 retired immutable
runtime trees are copied to the other local filesystem:

```text
$HOME/.local/share/dictpen-build-artifacts/retired-runtimes-20261020/
```

Every file's contents, mode, ownership and modification time is checked before
each original `/srv/wpe-build/chromium-pen/runtimes/` entry becomes a symlink
and its verified old copy is removed. The build lock excludes concurrent
assembly. Migration receipts retain per-file inventories and partial progress.
The destination files and directories are explicitly fsynced afterward; this
is not a simulated power-loss test.

16,687,658,963 logical bytes move without discarding binaries. All current and
control `8577019d` runtimes, initial dependency runtimes, build output, SDK and
source remain on `/srv`. Sealed AMRs remain ordinary files. Original paths
resolve; tools requiring physical directories can use `realpath`. Reverse the
move with a verified copy, not by deleting the preserved destinations.

The first engine build stopped at the unchanged 20GiB free-space guard after
1661 of 41466 selected Ninja steps. Its failed receipts/logs are preserved in
`diagnostics/paint-path-space-stop-20261020-a/`; an older executable does not
prove its missing intermediate objects remain. Space recovery permits a new
single owned build invocation, not a second concurrent Ninja. Six compile
jobs, one linker and the 20GiB reserve remain unchanged.

## Evidence

Private receipts below `/srv/wpe-build/chromium-pen/diagnostics/`:

| Receipt | SHA256 |
| --- | --- |
| `paint-path-native-cache-prune-20261020-a.json` | `90bba91ce163347a63a464c3d4e7251c0377ca1a41ca630283a093fc5be8bbb2` |
| `paint-path-retired-runtime-migration-20261020-a.json` | `1f83f3a48d3c53653ac90baca84cff35c8780df88609d47fcd6652ee27636111` |
| `paint-path-retired-runtime-flush-20261020-a.json` | `e33ef4489cd4eea7cadd537c57f5e8af87d209b4d4084ac32bfff9cf109bcf91` |

Do not sweep the build root, LFS store, rollback directories or preserved
runtime destinations. New build provenance, ABI checks and device acceptance
remain separate gates; see [the paint-cache repair](CHROMIUM_PAINT_CACHE_SEARCH_STATUS.md).
