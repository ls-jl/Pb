# RTC DMA-BUF Identity And Released-Phase Checks, 2026-10-22

## Scope

This diagnostic batch distinguishes descriptor churn from retained recognized
exports. It does **not** complete the 15-minute capture gate or establish that
all GPU allocations are leak-free. No engine, driver, native backend, media
protocol, memory limit or package changes occur. The reused app8450 candidate
is `27b2c2c53f3b6940971140026e184f02fe3f6adb6b81a000c1d8abee4ee06990`;
the previous host-refresh failures remain recorded separately in
[the RTC soak report](CHROMIUM_CAPTURE_RTC_SOAK_STATUS.md).

## Read-Only Object Evidence

The existing PID/birth/executable-bound FD probe retains its default v1 output.
Opt-in `--dma-objects` adds v2 dev/inode/export-length metadata, with two matching
scans and per-descriptor stat/readlink/stat consistency checks. Missing, changed
or inaccessible descriptors fail or retry within the existing bounded deadline.
It never reopens, imports, maps, reads pixels from or issues ioctls on these
buffers. Real syscall-boundary fixtures cover aliases, disappearance, metadata
changes, permission failures and cleanup under ASan/UBSan.

The supplied non-Android kernel's `drivers/dma-buf/dma-buf.c` sets each export's
inode size from `dmabuf->size`; no kernel code is copied or changed. Aliased FDs
are grouped by device/inode. Export length is logical storage, not unique
physical RAM, allocator ownership or a census of every GEM handle. Matching
passes remain non-atomic observations.

## Explicit Acceptance Versions

Default `strict-active-v1` keeps its original raw active-phase maxima and all
historical failures. `--capture-rtc-object-checks` adds three idle-source samples
before and after H264 RTC, including failure cleanup. It alone changes no gate.

Separate `--capture-rtc-release-checks` explicitly selects
`steady-active-plus-required-release-v2`. The same +8 total GPU FD, +4 named
DMA-BUF FD and +32MiB PSS+SwapPss limits apply to sustained active floors over
three observations after the fixed ten-second warm-up. All raw peaks are still
retained. Completion also requires three source-idle released-phase samples:
stable pipeline identities, the same limits relative to the idle baseline, no
new recognized export identity, and no additional MPP device handle. A completed
time window without this released-phase verification cannot pass. Existing
640MiB group, 80MiB system-headroom and media-progress checks remain unchanged.

This distinguishes bounded transient activity from sustained retention; it is
not a regrading of old tests or permission to raise resource limits. Tests reject
a persistent three-sample excess, new released export, retained MPP handle,
process replacement, incomplete census and missing physical-source release.

## Actual Y07 Results

Private raw receipts are under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Directory | Result | receipt.json SHA256 |
| --- | --- | --- |
| current46-y07-rtc-objects60-20261022-a | v1 fails at 35s | 301f9a7238fa0c385abc53e7691b5e3c345e7e881aa52cfe69654ef7dc8b6ec5 |
| current46-y07-rtc-release60-20261022-b | v2 passes 60.023s | 09c34cb9653d809d63541919e5e497b97ee248367bd1f08922fdbe22311394bf |
| current46-y07-rtc-release900-20261022-b | v2 fails at 136.159s | cba695b1e1a6f58c1d1f434cb151772b47bd6f51bd2fbd61576a2057f8d37733 |

The first run observes 26 named descriptors in v1, immediately followed by 19
in the separate matching-pass object snapshot. After stop/reload it returns to
the original four named FDs/two export identities. This is not simultaneous
sampling and does not prove why that particular transient occurred.

The 60s v2 run has 13 samples, encode/decode 9.996/9.979fps, and adaptive video
sizes 480x360 and 640x480. Sustained PSS+SwapPss growth is 19759KiB; released
growth is 2417KiB with zero FD growth, no new recognized export and no retained
MPP handle. Raw-summary and release checks are independently recomputed.

The 900s attempt remains **failed** after 28 samples. At its last raw sample,
the active three-sample floor grows 33052KiB, above the unchanged 32768KiB cap.
The stored summary covers the preceding 27 observations, not a passed window.
GPU FD/object counts remain at their initial sustained floor. From the first
warm sample to the last, Renderer PSS rises 35856KiB and anonymous memory rises
35540KiB; GPU PSS falls 213KiB. After stop/reload the original two export
identities/four FDs return, MPP handles are zero, and group memory remains
21083KiB above idle baseline. These observations localize growth but do not
distinguish live JS, collectable heap, native caches and allocator retention.
Next attribute Renderer memory; do not weaken the cap or call it a GPU leak.

## Verification And Cleanup

Frozen-source `npm test` passes, including actual native probe ASan/UBSan and
runtime/patch validation. Log `rtc-object-tests-20261022-b.log` SHA256:
`51aa0ae3c186ee759afc0183307fa7d75492506df11d161de7da0ab63ba2fb7a`.
`npm run check` exits zero but retains its optional cnpm advisory.

All three actors report restored state. Independent final reads confirm Y07
MiniApp273/birth89, unchanged boot/taint0, suspended Mali/utilisation0, closed
camera/PCM/MIC OFF, unchanged query-only 960x720 NV12 sensor format, disabled
owned plane75 and no owned browser or ADB forward. No kernel/module operation
or WPE/user-data change occurs. The diagnostic loopback and synthetic color
probe are not independent transport, physical image or acoustic quality
acceptance. Orange parity, long-run memory, broader IME and public-release gates
remain open; the full adaptation goal remains active.
