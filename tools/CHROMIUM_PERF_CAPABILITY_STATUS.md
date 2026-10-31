# Y07 Perf Capability And Build Headroom, 2026-10-22

## Why This Check

GPU pacing remains open. The preceding exact-source diagnostics find foreground
fragment/traversal work, not a dominant paint-cache forward search. Detailed
scopes and ptrace sampling have material overhead; their old67ms KMS tails are
not an untraced speed comparison. See [layer evidence](CHROMIUM_PAINT_LAYER_STATUS.md),
[exact libc attribution](CHROMIUM_LIBC_STACK_STATUS.md) and
[cache-search limits](CHROMIUM_PAINT_CACHE_SEARCH_STATUS.md).

Before building another sampler or changing paint/cull/cache behavior, the new
optional `pen_perf_capability` probes one disabled software CPU-clock event for
itself. It never enables or samples, reads/maps a perf ring, attaches to another
thread, changes sysctls or changes kernel/modules. It closes any acquired FD.
It is diagnostic-only and not added to an AMR or runtime.

The real C source has syscall-boundary ASan/UBSan tests: complete attribute bytes
must specify self-only/disabled/user-only/no-inherit/no-sampling; ENOSYS, EPERM,
open/close and close failure are distinguished. Invalid arguments do not call
the syscall. These are host boundaries, not actual successful device sampling.
The optional Makefile target builds successfully; the ARM64 helper separately
passes the existing GLIBC<=2.36/GLIBCXX<=3.4.29 ABI check.

## Actual Y07 Result

Only confirmed ARM64 Y07 is operated. Receipt under
`/srv/wpe-build/chromium-pen/diagnostics/perf-capability-y07-20261022-a/receipt.json`,
SHA256 `08a61ebd1499f46d05209cd161cef075e0b7c38654ae3af170370a72a3541182`:

```json
{"available":false,"errno":38,"closed":true,"close_errno":0,"enabled":false,"sampled":false}
```

`ENOSYS` establishes that this syscall is unavailable in the tested execution
context; it does not prove an exact kernel configuration. The perf sysctls and
software event-source metadata are absent; no readable `/proc/config.gz` is
available. A shell status read reports NoNewPrivs0, with no Seccomp field. No
missing config value is invented, and no kernel rebuild or security bypass is
attempted under the user's no-system-kernel boundary.

An initial host wrapper mistakenly stripped the checked RPC's final newline;
the strict parser refuses it at the first uname read, before device mutation.
The actual trial uses the unchanged checked RPC with its complete output, not
a relaxed parser or presumed successful ADB exit status. The helper transport
hash matches. Its owned file/directory are removed after execution; original
boot/MiniApp273/birth89/taint0/module population are unchanged. No browser,
compositor, game, camera/mic stream, WPE data or other device is operated.

Full `npm test` passes, including the actual-source fake-syscall sanitizer case.
Log `perf-capability-host-tests-20261022-a.log`, SHA256:
`6d7b33ca9e35675ba2bd38de4df6910ed6c9d67052d90c9f18526559779ff5ec`.
The later Makefile-only wiring is additionally built and focused tests rerun.
This does not fix stutter, accept performance, or establish a working sampler.

## Preserved Backup Relocation

The root build volume had21867196416 free bytes, only about0.37GiB above its
20GiB reserve. Two old read-only temporary Git-pack backups,16176906240 bytes,
were already bound by the2026-10-08 SHA256 inventory. No process used them in
the explicit preflight. They are isolated backups outside the known active
source/SDK/LFS directories, not an LFS-cache purge, and are not discarded.

Both original hashes match before copying to the separate home volume; copied
files are fsynced and rehashed. An atomic exchange preserves the original path
as a link to the verified archive, then both paths/held originals are rehashed
before removing only the duplicate old bytes. Original metadata/ref inventories
remain. The source and destination still expose the same two read-only files.

- Original path: `/srv/wpe-build/data-cleanup-20261008/sumo-orphan-packs`.
- Archive: `/home/ls-jl/dictpen/chromium-artifact-archives/host-data-cleanup-20261008-sumo-orphan-packs`.
- Receipt: `diagnostics/orphan-backup-relocation-20261022-a.json`, SHA256
  `560399b59a1bb0cd8f6cc59a7af127a1ebbfb650a39448b9d24ffe865459c8aa`.
- Root free after:38044110848 bytes, about35.4GiB; home free48203747328 bytes.

This frees build-volume headroom by relocating preserved backups; it does not
claim total-machine storage shrank. No source, SDK, rollback content, user data,
AMR, canonical runtime or Git history is removed. The private migration script
and exact receipt remain with diagnostics rather than becoming another general
repository cleanup tool.

## Next Performance Work

Do not spend time implementing a perf sampler for this unavailable syscall or
repeating rejected external-clock/repaint/cache-cursor experiments. Continue
bounded, source-bound foreground attribution around actual fragment block-child,
inline/text and replaced-image recording paths, with explicit default-off tracing,
strict loss/tail handling and an uninstrumented control. No paint work may be
skipped and no refresh/synchronization or memory gate weakened. This is the next
investigation, not an implemented optimization. Orange, matched performance and
the full adaptation/public-release goal remain open.
