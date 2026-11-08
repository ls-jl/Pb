# Build Cache Hygiene

The early WPE/LFS cleanup below is historical context, not a standalone runtime
inventory or a cleanup command for another checkout. Keep the Chromium scratch,
content-reuse and sealed-artifact rules below; never transfer old artifact hashes
to the standalone source relocation. See [source boundaries](REPOSITORY_SNAPSHOT.md).

## Cleanup on 2026-10-07

- Removed 30 obsolete experimental WebKit binaries/compressed copies
  (3,002,761,493 bytes), old Falcon output and the unused runtime-stage copy.
- Removed 24 completed or superseded native staging directories
  (8,312,077,643 bytes). Their manifests/input receipts remain under
  `/srv/wpe-build/build/cleanup-receipts`.
- Preserved source, SDK, active incremental build, patch replays, rollback
  packages, current public/private AMRs and the current tile-COW build.
- Git LFS remote verification could not confirm 467 historical objects.
  No LFS objects were pruned. The approximately 55GiB store moved to
  `/srv/wpe-build/git-lfs/web_browser`, with `.git/lfs` linking there.
  `git lfs fsck --objects HEAD` passed after relocation.
- Rollback packages and two recent native rollback directories also retain
  their original paths through links into `/srv/wpe-build/rollback`.
- Home free space increased from about 2GiB to 60GiB. The build partition
  retains about 143GiB free. Relocation frees home capacity; it is not deletion.
- Later touch/GPU debugging removed six completed CPU/GPU package stages
  (about 6.4GB). Per-stage hashes and manifests are in `cleanup-receipts`.
  Three additional native rollback directories were moved to `/srv/wpe-build`
  after full file/hash/mode/link comparisons, preserving original-path links.
  Other applications' disk usage is not part of this cleanup.

## Rules for Subsequent Builds

- Keep Chromium downloads, builds and large staging outputs under `/srv/chromium-build`.
- After verified promotion, discard redundant completed bundles; keep the
  current validated baseline and the next unpublished candidate.
- Keep build manifests and logs instead of retaining every complete runtime.
- Do not delete active source snapshots, SDK inputs, user data or rollback
  packages during ordinary cache cleanup.
- Never prune LFS history without remote verification. A successful Git push
  or small pointer file does not prove the binary exists remotely.
- Inspect `df -h` before copying runtime trees or producing packages.
- Cache deletion is not browser validation. The tile-COW candidate was installed,
  but pure GPU tiles still reproduced white regions. The CPU-tile/Mali-compositor
  compatibility profile and touch-completion fix require separate acceptance.

## Explicit Chromium Package Scratch

`chromium/build_miniapp.py --package-root /absolute/scratch/packages` changes only
the Falcon staging/output location; the default remains
`/srv/chromium-build/chromium-pen/packages`. Relative paths fail before validation.
Use an owned tmpfs directory only after checking both available RAM and capacity;
keep the build partition's20GiB reserve. The normal runtime, JSAPI, ABI and
per-file AMR checks still run; this option is not a validation bypass.

Copy the finished AMR and its `package-receipt.json` to persistent storage and
verify their bytes before discarding scratch. Use `prune_package_staging.py`
with the explicit scratch `--root` to verify expanded assets/native libraries
against that archive before removal. Do not remove a running build or its
only sealed copy. The2026-10-22 painter A/B pack uses this path and verifies
1,203,940,980 logical staging bytes before pruning; sources, SDK, canonical
runtimes, persistent archives and rollback artifacts remain.

## Verified Runtime Content Reuse

Chromium assembly now verifies fresh staging before content reuse. A metadata-
only build event no longer creates another persistent runtime. Canonical trees,
their `runtime-seals` and the separate `assembly-events` must not be hand-edited
to force a hit. Every hit still checks source/payload/ABI/notices and the original
manifest seal. Use explicit assembly scratch and package scratch when build-disk
space is tight; temporary verification IO still exists. See
[the actual no-op/portable-package checks](CHROMIUM_RUNTIME_CONTENT_CACHE_STATUS.md).

The2026-10-22 cache batch retires only its prior rejected O3 expansion after a
full comparison with the retained sealed AMR. The failed intermediate and final
development AMRs are retained on the spare home filesystem; a directory link
keeps the intermediate's old package path usable. Relocation is not deletion or
net capacity reduction. Source, SDK, WPE rollback and user data remain untouched.

## Cached GEM Integration Storage

The subsequent source-bound runtime/UI batch moves three completed baseline
package trees intact to the spare home archive filesystem, retaining original
paths through directory links. Full file/hash/mode/link comparisons precede
removal of the old copies;380,392,066 logical bytes are relocated, not lost.
Five new sealed AMRs and both manifest bindings are retained there as well.

After archive checks,3,008,710,396 logical bytes of expanded Falcon assets and
native libraries are pruned from explicit tmpfs scratch. Another632,142,656
bytes of temporary AMR duplicates are compared with persistent archives before
removal. Small build/source receipts remain; active source/SDK, canonical
runtimes, LFS, rollback packages and user data are preserved. Build-disk free
space remains above20GiB. Retain negative performance and memory-protection
results; cleanup must not turn failed trials into accepted baselines.
