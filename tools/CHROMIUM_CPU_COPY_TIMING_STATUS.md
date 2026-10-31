# CPU/VPU Copy Cost Baseline

First-SKU observation `cpu-vpu-timing-20261015-a`, native output and local
controlled H.264 only, keeps CPU/VPU opt-in and all refresh settings unchanged.

## Measured Production Path

The actual CopyCpuFrame body now records rolling 120-successful-frame windows,
reset on decoder initialization. No per-frame file logging is added. Seven
windows/840 pictures report:

- Mean measured body: 20.157ms; visible copy including destination zero-fill:
  17.281ms; paired source CPU synchronization: 0.268ms; other work: 2.608ms.
- The maximum observed body is 405.004ms. These are wall times, not CPU time:
  scheduling and blocking can contribute. "Other" includes allocation/mapping
  and wrapping, but the data does not identify a particular allocator call.
- The loop's video callbacks advance 29 to 655 over media time 1.105..24.769s;
  drops rise 6 to 104. This is diagnostic evidence, not performance acceptance.

The previous generic ThreadPool name is no longer the sole evidence for a copy
bottleneck. The source allocator does not request MPP_BUFFER_FLAGS_CACHABLE;
testing the pinned SDK's explicit cacheable policy is a next experiment, not an
already accepted driver-memory change.

## Temporal Integrity

The fixture now snapshots the full 1280x24 NV12 header from the same immutable
VideoFrame as its timestamp and center sample. Independent FFmpeg selects the
corresponding source frame, rather than comparing only a static center pixel.
Frame 785 at 26166667us matches all 46080 header bytes exactly. Source header
checksums at frames 0/300/600 differ. This can reject a stale cached image; it
does not certify every frame or physical panel tearing.

The parser rejects missing/inconsistent timing windows, truncated geometry and
mismatched header pixels. Actual copy/CPU-access ASan/UBSan and focused fixture
tests pass. Full acceptance remains tied to browser hardware evidence, not these
test-only reference calculations.

## Shared-Memory Storage Finding

Current supervisor passes --disable-dev-shm-usage and sets TMPDIR to the app's
ext4 data directory. The pinned Chromium implementation routes shared regions
through GetShmemTempDir/GetTempDir and AllocateFileRegion. Thus the configured
temporary backing is flash, not memfd or /dev/shm. Device mounts confirm that
/dev/shm, /run and /tmp are tmpfs with about 508144KiB capacity, while /userdisk
is ext4. This establishes a placement problem; it does not prove how many bytes
were actually written to flash or that every 405ms spike came from IO.

Correct tmpfs placement and cacheable MPP reads must be measured separately.
The subsequent placement repair and its limits are recorded in
[CHROMIUM_SHARED_MEMORY_STATUS.md](CHROMIUM_SHARED_MEMORY_STATUS.md).
Do not change swappiness, drop caches, lower frame rate, assume cacheability
from a library name or promote a mode from one favorable run. WPE and user data
remain unchanged. The complete browser-adaptation goal remains active.
