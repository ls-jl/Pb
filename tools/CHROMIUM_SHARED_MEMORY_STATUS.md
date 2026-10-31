# Native Chromium Shared-Memory Placement Repair

## Repair

The native supervisor no longer passes --disable-dev-shm-usage. The pinned
Chromium POSIX implementation therefore uses /dev/shm for non-executable shared
regions instead of the app's ext4 TMPDIR. Startup verifies tmpfs, writable/search
access and at least 32MiB available capacity; unavailable storage fails explicitly,
without silently returning video frames to flash. No system mount, permission,
swappiness or cache setting is changed. Profile/cache persistence stays on disk.

The production capacity policy has ASan/UBSan tests for wrong filesystem, access,
zero capacity, threshold rounding and overflow. The actual supervisor lifecycle
test confirms the removed flag. Runtime/package receipts declare the backend,
but hardware acceptance additionally requires real mapped shared regions.

## First-SKU Evidence

`cpu-vpu-tmpfs-20261015-b` uses the same 51e309c070e1 engine and direct adapter
as the disk-backed timing baseline; only native supervisor/storage selection
changes. Both snapshots find tmpfs Chromium regions across Renderer, decode/GPU
and Weston, with zero matching regions on another backing path. The counts are
VMA regions, not unique allocations or bytes.

- Seven completed 120-frame windows report mean body 16.598ms: copy 14.743ms,
  synchronization 0.275ms and other work 1.581ms. Maximum observed body is 25.379ms.
- The earlier single disk-backed run reports 20.157ms/405.004ms mean/maximum.
  This is not a randomized three-repeat comparison, and scheduling/frequency
  differences can affect both numbers. No reduction in actual flash writes or
  elimination of all latency spikes is inferred.
- Video callbacks advance 35 to 723 over media time 1.123..24.551s; drops rise
  2 to 16. No frame-rate limit, resolution reduction or native-copy shortcut is used.
- The immutable frame at timestamp 26633333us (source index 799) matches all
  46080 header bytes against independent FFmpeg decode. Center NV12/RGB and
  leased scanout checks also pass; actual MPP/scoped-no-Mali evidence is retained.

Attempt a remains failed: reading a kernel VMA name with strict UTF-8 aborts the
collector, not the browser. Its finally cleanup restores MiniApp. The common
trial ADB reader now preserves invalid bytes with surrogateescape, matching the
existing GPU-scope reader. A regression covers non-UTF8 shared-region names;
unrecognized or missing mappings cannot count as RAM-backed evidence.

## Artifacts And Scope

- Runtime: `pen-m150-51e309c070e1-4d0fac10`.
- Unstripped engine: `51e309c070e158ff29efe78bb31f217fe6b76fd70f0e61685f3bebced21fb691`.
- CPU AMR: `93fe21561ad96f4272218345ca48663a72b8bd61c43aea73aa2bbd43a88360bd`.
- GPU RTC AMR: `e69a34d1163df4ed9d925bd95d171057722f6404497d1bfee89b9cb1fe1df520`.

Full npm test, focused preflight/UTF-8 regressions, existing native sanitizers,
23-patch/overlay consistency, ARM64 dependency/ABI and native-launcher gates pass.
The production supervisor remains an ELF, not run.sh. No WPE or user-data changes.
`tmpfs-gpu-rtc-20261015-a` passes the same-engine Mali receive-only H264/Opus,
DataChannel, color, scoped mapping and orderly cleanup regression. Final recovery
and subsequent cache-policy experiments remain tracked in private receipts.

Readback still dominates at roughly 15ms. The next experiment must separately
evaluate the official MPP cacheable-output policy with unchanged DPB/lease limits,
strict synchronization and timestamped pixel checks. CPU/VPU remains an opt-in
private candidate; other SKUs, full performance and release/security are pending.

The subsequent separate allocator experiment is documented in
[CHROMIUM_CPU_CACHEABLE_STATUS.md](CHROMIUM_CPU_CACHEABLE_STATUS.md).
