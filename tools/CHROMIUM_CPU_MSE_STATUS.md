# CPU/VPU Adaptive MediaSource

## Scope

2026-10-15, first aarch64 X7, native 960x266, MiniApp continuously running.
The explicit CPU-clean/direct-MPP/shared-memory candidate is unchanged from
the audio-mixer batch: `pen-cpu-m150-1af20c688696-658cdc72`. No engine, GPU,
memory policy, firmware or WPE user-store change is made here. Native supervisor,
not run.sh, owns each reserved 8450 test session.

The collector now supports CPU MSE without pretending GPU composition is enabled.
Actual decoder names, device FDs, source chunks, representation switches, seek,
EOS, replacement MediaSource and complete frame progress are required. Six live
decoded NV12 headers are independently checked at initial high, low, high, back,
EOS and restart. Diagnostic HTML remains outside the AMR.

## Reference Clock Correction

The generated single-track fMP4 assets have signed negative composition offsets.
Chromium's MP4 `TrackRunIterator` uses container decode time plus signed CTS;
FFmpeg's MOV demuxer applies a `dts_shift` when returning packet/frame PTS.
For these exact files the difference is 3000 ticks at 90000Hz, not a browser
frame-copy error.

`mse_timeline.py` is a bounded test-asset reader, not a production demuxer. It
parses tfhd/tfdt/trun, checks mdat bounds and the 360-frame grid, hashes every
compressed packet and matches all FFprobe packet hashes and PTS differences.
Only then does it map the actual browser timestamp to a reference decoded
frame. It never searches nearby pictures to choose a favorable match; the
existing maximum two-value pixel tolerance is unchanged. Modified files fail
hash validation even when a prior timeline is cached.

Failed evidence is retained:

- `cpu-vpu-mse-20261015-a/-b` fail the original, incorrectly normalized clock
  comparison. The second receipt preserves the failed picture. Offline analysis
  finds an exact match at the independently verified ISO presentation time.
- `-c` passes all six pixel checks but fails an invented low-delay=0 assertion.
  Upstream MP4StreamParser classifies empty-moov/unknown-duration fragments as
  live, so VideoRenderer requests low_delay=1. The validator now records the
  real upstream boolean request instead of forcing file-playback semantics;
  CPU SHM, real MPP, pixel and output-progress requirements remain strict.

## Single-Cycle Acceptance

`cpu-vpu-mse-20261015-d` passes incremental high/low/high appends, seek back,
EOS and replacement source. All six 1280/640-wide, 24-row NV12 headers match
the independently decoded source exactly (maximum error 0). Native output is
SHM, actual MPP/device evidence remains live, no Mali is mapped, and the
replacement decoder reports 480/600 frames. Ready/Home 1.126s/0.764s.

AMR SHA256 `e9f9b0eb6a9f3063ef57bca8d559d0fbeb946d4b965b42838fb0d63a2ca88979`.

## Ten-Cycle Resource Acceptance

`cpu-vpu-mse-cycles-20261015-a` performs ten actual restart/720p/360p/720p/release
cycles without retries, forced GC or system-cache manipulation. Every released
DOM state is paused with no active MediaSource. Actual live samples still
require MPP libraries/device/frames; a separately tagged `cpu-vpu-released`
mapping check permits unloaded decoder libraries after release, but never Mali,
the disputed plugin, foreign MPP paths or MPP in other processes. Idle mappings
are not presented as evidence of active decoding.

- Playing named DMA-BUF FDs: 22–27; released: 0 in all ten cycles.
- After the fixed first-two-cycle warm-up, released GPU-process FDs: 70–70.
  Released PSS+SwapPss: 206947–216023KiB. Growth from the predetermined third
  released snapshot is zero; this is not continuous peak accounting or proof
  against every kernel/allocator leak.
- Playing PSS+SwapPss snapshots: 238482–245170KiB; minimum sampled MemAvailable
  328240KiB. No protective memory stop, decoder restart or software fallback.
- Browser, renderer, Weston, supervisor and decoder identities remain stable.
  Six pixel checks again have maximum error 0. Ready/Home 1.130s/0.604s.
- AMR SHA256 `b7422b3640931aa29c3877f0f89ae30e391671a794e93a1499e5d2ec4ca421db`.

Both passing trials restore MiniApp 1836/birth1312, remove the test app,
forwarding, fixture server and owned children, release plane75/PCM, and retain
taint zero with no owned GPU modules. No cloud-game time or live site is used.

## Build And Limits

Full npm tests, negative preflight/clock/pixel/mapping fixtures and unchanged
25-patch source replay pass. The reused runtime has 77 validated AArch64 ELFs
and the existing ABI/closure/manifest checks. This batch does not claim a new
engine build or change the CPU software default.

Mapping collection also rejects empty/error output instead of treating unreadable
maps as proof that no GPU libraries are loaded; actual device map syntax and
negative fixtures are checked. `cpu-vpu-mse-stage-prune-20261015.json` records
eight byte/hash-verified generated copies removed (1005088788 logical bytes),
with sealed AMRs, runtime, failed evidence, source and rollback outputs retained.

Subsequent exact-build Mali regression is recorded separately in
`CHROMIUM_GPU_FINAL_REGRESSION_STATUS.md`. Other SKU, four-direction media,
longer sessions, all-frame/physical scanout validation and the 50ms P95 target remain
open. These sampled header checks are not a full-picture/camera test. Licensing,
sandbox and full migration acceptance are not promoted; WPE remains the default.
