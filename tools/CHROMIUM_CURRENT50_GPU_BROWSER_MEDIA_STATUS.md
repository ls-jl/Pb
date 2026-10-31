# Current50 GPU Main8 Browser Media

2026-10-23, based on `e726016`. This fills the current-engine native-portrait
MP4/WebCodecs/independent-RTP evidence gap, not the whole Chromium adaptation.
The engine, runtime, driver, memory policy, display and decoder implementation
are unchanged. No Ninja build, kernel/module operation, WPE replacement or
user-data migration occurs.

## Stronger Actual-Path Checks

The controlled HEVC page now counts timestamp regression/invalid timestamps
for every observed local presentation callback and every processed RTC frame,
not just its final image or every eleventh pixel sample. Native collectors use
the existing strict presentation-counter validator on each observation.

`validate_webcodecs()` independently checks the complete twelve-frame identity
set, exact timestamps/dimensions, source grayscale values and all three host-
decoded RGB/YUV patches. Duplicate/missing IDs, stale timestamps, malformed
values and false capability/completion claims fail. Pixel-copy promises may
resolve out of order; callback indices must still form the exact expected set.
Main10 and HEVC encoding remain unsupported, not silently advertised.

Host tests execute that real validator and the page's actual pixel/order
functions. Negative cases include RGB/UV swaps, bad padding/layout, wrong or
duplicate identity, booleans/nonfinite values, missing outputs and backward
timestamps. These fixtures are not themselves hardware-decoding proof.

Before installation the runner saves19 collector/support source snapshots and
hashes all four served files plus the unserved fixture manifest. Successful
completion rechecks both sets; the independent audit replays them again.

## Fixed Inputs

- Engine current50 raw SHA256:
  `4070eafb34be5e6978e647232b375e8785d6b399dccf711e4750faf4ca5b5dbd`.
- Runtime: `pen-m150-4070eafb34be-19a8ad64882cf6bb`, unchanged from the
  [admission-only repair](CHROMIUM_INPUT_HEALTH_SCHEDULING_STATUS.md).
- Diagnostic AMR SHA256:
  `d093b6ee756c912b3b87d5b62a4d53a853ce25391f49845ed8321fafc5efd3d7`.
- Host sender tools: verified `host-rtc-20261019-b`,323 bound files. The older
  unsuffixed tools fail the current generator fingerprint and are not executed.

Only AArch64 Y07 `7G12000010905426`, stock5.10.160,568x1210/native180 is used.
MiniApp273/birth89 remains running. Scoped Mali and official-API MPP are
required; no CPU graphics/copy substitution or disputed plugin is accepted.
The synthetic source is Main8/Level2.1,320x240/10fps, host-generated with x265.
It contains I/P pictures, not the higher-resolution B-frame workload already
covered by [the separate current50 MSE matrix](CHROMIUM_CURRENT50_GPU_HEVC_STATUS.md).
Host encoding does not imply device HEVC encoding support.

## Hardware Results

| Path | Actual Result |
| --- | --- |
| Cold faststart MP4, before WebCodecs queries |60 total frames,6s;57 observed presentation callbacks, zero observed timestamp regressions/invalids |
| Fragmented MP4 through MSE |60 total frames,6s, explicit EOS;57 valid ordered callbacks |
| WebCodecs |12 exact identities/timestamps, BGRX; max grayscale error0.548, max RGB patch error2 |
| Independent native RTP |H265 decoded125, track processor122 ordered samples; no observed regression/invalid timestamp |
| Remote audio |Opus,571392 processed audio frames, positive decoded energy |
| SCTP DataChannel |8 exact session-bound messages echoed both ways |

Both local playback quality counters report3 drops; callback, decoded and
quality counters are distinct observations, not a zero-drop/frame-conservation
claim. Browser hardware-stat strings for RTC are privacy-redacted. Hardware
evidence instead includes actual official MPP library/device ownership, native
`PenMppVideoDecoder` progress, `output=dmabuf cacheable_requested=0`, low-delay1
for RTP, pixels and scoped maps. Local/MSE/RTP scope observations and WebCodecs
native log prefixes bind to the same GPU PID/birth; no GPU restart is hidden.

The final retained RTC screenshot also passes three **fixed interior** RGB
sample groups (max error2) and the source patches' rotated center geometry.
This is one static-color/geometry snapshot, not a dynamic frame-ID match or
optical scanout/tearing test. The first offline replay incorrectly assumed the
entire encoded32px patch was uniform; the generator only guarantees its inner
16px reference. That rejected harness assumption is preserved separately.
The corrected replay keeps RGB tolerance8 and does not change decoder or
timestamp thresholds. It does not relabel a production failure as success.

## Reproduction And Cleanup

Use `generate_hevc_browser_fixture.py --output <fresh>` and build an isolated
GPU8450 diagnostic package with loopback URL
`http://127.0.0.1:49153/hevc-seat.html`, touch/capture/CDP enabled and600s limit.
After host tests/check/build, run `miniapp_session_trial.py` with explicit serial,
`--capture-device-profile y07 --touch-actions --gpu-actions --hevc-actions`,
`--rounds 1 --require-orderly-stop --media-fixture-directory <fresh>` and
`--hevc-rtc-host-tools <verified-host-tools>`.

Evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

- `hevc-current50-browser-y07-20261023-u/receipt.json`, SHA256
  `567e83d88632b1bfbd20ea7c415703822b3ff07472fa9e63fcec16e6894fc8d8`.
- `hevc-current50-browser-final-audit-20261023-v.json`, SHA256
  `96b9823152d63141c8997591e9d043d2f2c144a544d843a8acd165ece2a06ab9`.
  Its source script is retained, alongside the narrower u audit and rejected
  image-harness report; no earlier evidence is overwritten.

Home exits `host_stop/143/shutdown=orderly` in0.759s; the host sender exits0.
Independent live checks find unchanged boot/MiniApp/taint0, sole MiniApp DRM
master, owned planes detached, GPU suspended/utilisation0, RGA buffers/requests0,
PDM closed/MIC OFF, no owned process/directory/forward and no8450 package/data.

Full `npm test` passes; log SHA256
`57a5f9253edbedc0ebb03c26f461965f6d56868a52e111461169afd05593a009`.
`npm run check` exits0 with the existing cnpm advisory. ARM64 ABI, dependency
closure and packaging checks pass. AMR-identical expanded staging is pruned
(602235168 logical bytes), then its129877965-byte temporary AMR duplicate is
removed only after matching the retained home archive. Root free space remains
about25GiB; source, SDK, rollback, archived AMR and private evidence remain.

Orange is still absent. Current higher-resolution WebCodecs/RTP, four-direction
RTP, longer resource/performance/interoperability, full IME and public/security
gates remain open. No source/license/sandbox/performance acceptance flag changes.
The private diagnostic artifact is not a blanket restriction on licensed GPU
redistribution. No phone, live Douyin or paid cloud-game session is used.
