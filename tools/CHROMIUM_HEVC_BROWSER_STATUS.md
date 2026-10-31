# Chromium HEVC Main8 Browser Integration

2026-10-19: bounded Y07 native-portrait CPU/VPU and Mali results. This advances
the [native codec gate](CHROMIUM_NATIVE_CODEC_STATUS.md); native HEVC init alone
was never browser acceptance. The full browser/capture/driver goal remains active.

## Implementation And Admission

- The original C ABI1 config and `pen_mpp_create()` keep H264 behavior.
  Additive `pen_mpp_create_codec(config, codec)` selects HEVC explicitly; unknown
  codec or failed native initialization returns null. The existing linear NV12,
  geometry, allocation, cache-sync and lease lifetime checks remain shared.
- Runtime assembly requires `--direct-mpp <sealed-candidate> --mpp-hevc` and
  verifies the new native symbol. Manifest, `main8` marker and runtime features
  must agree. Missing/malformed capability or the legacy plugin cannot supply it.
- Supervisor forwards the capability only when direct MPP is enabled. Browser
  forwards its backend flag only to the GPU service; Browser/Renderer do not
  load the MPP library or Mali. CPU and GPU settings remain independent.
- Chromium advertises HEVC Main only after the explicit capability and native
  context probe succeed. It does not advertise Main10, HEVC encoding, AFBC,
  encrypted decoding or a new codec merely because a library filename exists.
- The decoder uses upstream H265 NAL parsing for picture-progress accounting,
  existing timestamp/FrameResource conversion, bounded consumer leases and the
  separate DPB. No four-frame DPB truncation or delayed guessed release is added.

## Container Failure And Actual Fix

Trials a/b decoded12 WebCodecs frames with exact timestamps/pixels, then ordinary
MP4 failed with `DEMUXER_ERROR_NO_SUPPORTED_STREAMS`. Code inspection identified
`RenderMediaClient::SetGpuFeatureInfoInternal()` clearing the queried optional
codec profiles whenever graphics video acceleration was disabled. CPU/VPU's
actual HEVC profile was lost when a GPU channel was established.

`0350-preserve-queried-cpu-vpu-decoder-profiles.patch` preserves the **queried**
profiles only for the existing explicit shared-memory VPU path and valid GPU
feature information. It does not synthesize a profile or force a GPU feature on.
Unknown/lost GPU information and ordinary non-VPU behavior still clear caches.
GPU-loss/recovery re-query stress remains a separate gate, not proved by playback.

The final tests deliberately play container video before any WebCodecs query
warms optional-codec state. Trial c then decoded all60 frames but rejected the
empty-moov fMP4's5.9s file-mode duration estimate. Independent FFprobe reported6s.
The final fixture separates standard faststart MP4 from MSE fragmented MP4;
both retain an exact6s assertion. The prior fMP4 `src=` estimate difference is
recorded, not silently fixed or relabeled as a decoder failure. Seek/duration
coverage for that subtype remains pending.

## Verified Y07 Scope

Measured AArch64 Y07, Linux5.10.160,568x1210/direction180; stock MiniApp stays
running under the cooperative hole. Host FFmpeg/libx265 generated synthetic
Main8/Level2.1,320x240/10fps input, not a user camera or hardware encoder.
Host tools, diagnostic HTML and media do not enter the runtime or Git payload.

| Path | CPU/VPU | Mali |
| --- | --- | --- |
| Cold ordinary MP4 | 60 total frames,6s, native MPP | 60 total frames,6s, native MPP |
| MSE fragmented MP4 | 60 total frames,6s, explicit EOS | 60 total frames,6s, explicit EOS |
| WebCodecs | 12 exact timestamp/dimension/luma markers, NV12 | 12 exact timestamp/dimension/RGB markers, BGRX |
| Main10 config query | unsupported | unsupported |
| HEVC encoder query | unsupported | unsupported |
| Actual decoded output | cached shared-memory NV12 | DMA-BUF, no CPU-output substitution |
| Home cleanup | 0.611s | 0.792s |

Player properties report `PenMppVideoDecoder` and platform decoding. During
playback the same owned GPU-service PID maps the official MPP/adapter libraries
and holds `/dev/mpp_service`. All WebCodecs frames and the final container frame
have correct pixels. Before GPU playback Mali compositing/WebGL readback and
actual scoped mappings pass. No disputed plugin or CPU graphics fallback is used.

Presented callbacks are58/58 on CPU and58/59 on GPU; quality dropped counters
are separately sampled and must not be summed with callback counts as frame
conservation. These short10fps cases are functional, not a throughput, zero-drop
or full-HD acceptance. The supported-config ceiling is not a tested resolution.

WebRTC receiver capabilities now contain `video/H265`. This is **not** an actual
RTP receiver result: an independent HEVC sender, negotiation, depacketization and
decoded media still need verification. Y07's pinned VEPU540C path rejects HEVC
encoding; no mask/HAL/kernel workaround claims to enable nonexistent capability.

## H264 And Ownership Regression

The same new CPU engine/runtime, including the HEVC capability, passed the
physical camera/PDM hardware-encoding suite again. VP8 recording replayed36
frames; H264 native recording replayed33 with real audio. H264 RTC reports
`PenMppVideoEncoder` and `ExternalDecoder (PenMppVideoDecoder)`. Both recordings
finalize automatically with one stop event; WebCodecs24-frame, close/reopen and
same-browser DataChannel checks pass. Home cleanup0.641s.

The matching Mali regression also passes: VP8 recording35 frames, H264 native
recording36 frames with161792 decoded audio frames; native H264 RTC and all
WebCodecs/automatic-stop checks pass. Home cleanup0.801s. This confirms the
H264 contract in both graphics modes, not just the standalone ABI fault tests.

All owned apps/processes/plane/forwards are removed, encoder sessions empty,
MIC OFF and unchanged camera format/stock actor births restored; kernel taint0.
No modules were loaded/unloaded, WPE/user data changed, phone operated or paid
cloud game used. No captured recording was saved or uploaded.

## Artifacts And Reproduction

Private paths are relative to `/srv/wpe-build/chromium-pen/`:

- Direct adapter: `build/direct-mpp-ad42cc0d197291a3/candidate`.
- Rebuilt compatible H264 encoder: `build/mpp-encoder-53f4117da10ddaeb/candidate`.
- Engine unstripped SHA256:
  `e3c0353d678064ca8a5c632b73839eb5e711b18dab8bcb50ebc442bf1f231122`.
- CPU runtime `runtimes/pen-cpu-m150-e3c0353d6780-c12fe2d2`, manifest SHA256
  `0f2fdcf673b9a945ffac76ae2b04d6de27c785c7723273334ff9878fb0210d0d`.
- GPU runtime `runtimes/pen-m150-e3c0353d6780-3f7856be`, manifest SHA256
  `da447600bb52d5a8a9fbcadc1a995a1ab2d67edffd3c13dc78af33250e23b120`.
- CPU AMR `packages/miniapp-7r9oe6bq/8001779591038450.1_0_0.amr`, SHA256
  `22863f81e34963b8442c2fcdac90cae7707b7fcd412853f591ff93f30fa2f9d2`.
- GPU AMR `packages/miniapp-my9_zcey/8001779591038450.1_0_0.amr`, SHA256
  `0cfa84109e30f79a50cd0c8e08db3ae767cfe7c96eea972ed946c269bc168aa5`.
- CPU receipt `diagnostics/hevc-browser-y07-20261019-d/receipt.json`, SHA256
  `e6bb7c19493b168fe9aebeba3d68d260e755d2270613640c10f544d39a5c1710`.
- GPU receipt `diagnostics/hevc-browser-y07-20261019-e/receipt.json`, SHA256
  `e2905fca2148ebe078bd6fffff08ca7b66086b575d6251c8bc9f143c7f077f70`.
- H264 receipt `diagnostics/hevc-h264-regression-y07-20261019-a/receipt.json`, SHA256
  `eaa20caff9fb74b97aa9d79faa641c58c8d254f6ae91bb4782b20d8090d01c19`.
- GPU H264 receipt `diagnostics/hevc-h264-regression-y07-20261019-b/receipt.json`, SHA256
  `99436618670b9f1cd409d6cf85902fbffab6969012433ac902f9f43a072b80ab`.
- CPU capture-regression AMR `packages/miniapp-b3wj8s4x/8001779591038450.1_0_0.amr`, SHA256
  `c258631b6f3d79b2ddefff8b415f2973fdb661b5e5c21bb86a6483f0fd9da2eb`.
- GPU capture-regression AMR `packages/miniapp-9zxbq5zc/8001779591038450.1_0_0.amr`, SHA256
  `260c3fdfb1562687d0cdc77af7d1031095bd7c588f3082f7aed9fb1b4f57a923`.
- Full tests `logs/hevc-browser-npm-20261019-c.log`, SHA256
  `f0349fe42e2e83ea9e4bf28149e8342f93403a1db5d819727738963876e8f6a1`.

Generate an exclusive new fixture directory with
`python3 chromium/tests/generate_hevc_browser_fixture.py --output <new-dir>`.
Build an8450 diagnostic package pointing at `http://127.0.0.1:49153/hevc-seat.html`.
Use `miniapp_session_trial.py` with explicit serial/archive/new output,
`--rounds 1 --touch-actions --hevc-actions --device-profile y07
--require-orderly-stop --media-fixture-directory <fixture-dir>`; add
`--gpu-actions` for the GPU package. The allowlisted loopback server is bounded,
does not serve arbitrary files, and verifies transport hashes.

37 engine patches replay;11027-target production dependency gate has no Shell
or test-support dependency.78 CPU/84 GPU ELF ABI/closure and full `npm test` pass,
including real adapter/supervisor/fixture-server ASan/UBSan fault checks. This
does not claim whole Chromium or vendor-library sanitizer coverage.

## Remaining Gates And Archive Note

At this checkpoint HEVC RTC, B-frame/reorder, adaptive resolution/seek, long
sessions, four directions and second-SKU capability/performance remained pending.
The later [independent RTC record](CHROMIUM_HEVC_RTC_STATUS.md) verifies normal
H265/Opus/DataChannel reception on Y07 CPU/Mali and preserves a WebAudio-only
failure; it does not close the other gates. Other capture, driver,
sandbox, license/corresponding-source and codec-patent/public-release gates remain.
No new package is approved for public delivery and WPE remains the default.

[HEVC display-order/adaptive follow-up](CHROMIUM_HEVC_POC_STATUS.md) subsequently
preserves SPS/POC order despite latency hints, handles legitimate reorder tails
and validates B-picture adaptive playback,12s pause/resume and independent RTC
on the landscape X7 CPU/VPU path. It records failed/control runs and does not
transfer that acceptance to Mali or the offline Y07 repaired-artifact matrix.

To retain the20GiB build reserve, four older c293c07c53a1/42bd274bbe1e CPU/GPU
runtime directories were removed only after every file matched the retained
AMRs listed in the encoder/finalization records. Those AMRs, package receipts,
all evidence, SDK/source and WPE rollbacks remain. Restore their exact
`assets/browser-runtime/` subtree from the matching AMR when needed; do not
regenerate historical manifests from current sources. Failed trials a/b/c and
the earlier fixture generation failures remain failed private evidence.

The superseded d7b267e40008 runtime and eight expanded copies in the final
HEVC/capture package directories were subsequently verified against every AMR
member before pruning another2364792495 duplicate bytes. Their AMRs and receipts
remain; the current e3c0353d6780 CPU/GPU canonical runtimes remain expanded.
