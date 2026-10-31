# Capture, Track Scaling And Encoding

Later evidence: [native recorder finalization](CHROMIUM_RECORDER_FINALIZATION_STATUS.md)
fixes Y07 automatic source-end recording completion. This historical milestone
used explicit page stop; its narrower evidence remains unchanged.

2026-10-19 private Y07 native-portrait CPU milestone. Continues
[combined capture](CHROMIUM_CAPTURE_AV_STATUS.md); it does not establish GPU,
independent-host WebRTC, hardware encoding, HEVC or public-release acceptance.

## Production Fixes

`0310-honor-fixed-camera-source-formats.patch` makes the current-format camera
diagnostic publish only the actual admitted source mode. Previously the factory
also advertised other stepwise resolutions although the delegate forbade ISP
reconfiguration. `applyConstraints()` could consequently select an impossible
device restart and fail. The patch does not write camera controls or change the
ordinary, non-fixed-format enumeration path. Unavailable/invalid current format
does not become permission to invent a replacement mode.

`0320-materialize-recorder-track-scaling.patch` fixes another independently
observed mismatch: `getSettings()` reported640x480, but the recorded file was
still3264x2448. Chromium's track adapter can express scaling in
`VideoFrame::natural_size` without resizing the backing pixels; this recorder
initialized its encoder from the unscaled visible rectangle. It now initializes
for the logical output and materializes the required crop/scale on the existing
encoder sequence using VideoFrameConverter and the existing frame pool.
Same-size frames remain zero-copy. Timestamp, color metadata and bounded encoder
backpressure are retained. No webpage framebuffer readback, synthetic camera,
Canvas substitute, new encoding thread pool or lowered engine capability was
introduced.

The source ISP format remains3264x2448 NV12. Its raw capture pool has **not**
become640x480: reducing that memory still requires owned, crash-recoverable
native mode negotiation. This change corrects the actual encoder output, not
the sensor configuration or the entire browser's memory/performance budget.

## Actual Y07 Results

Device `7G12000010905426`, AArch64 Linux5.10.160,568x1210/direction180,
video30 and PDM `plughw:1,0`. Per-origin native consent preceded each capture.
Video was adapted to640x480/10fps; microphone input was48kHz/stereo. Every case
required actual decoded video frames and decoded audio callbacks, not just
`isTypeSupported()`, live-track labels, an initialization segment or settings.

| Path | Actual result |
| --- | --- |
| MediaRecorder VP8/Opus WebM | 53595 bytes;34 replay frames at640x480;157696 decoded audio frames |
| MediaRecorder H264/Opus MP4 | 34679 bytes;35 replay frames at640x480;156672 decoded audio frames |
| Local RTC VP8/Opus | libvpx encode/decode;11 encoded/decoded RTP frames, actual640x480 |
| Local RTC H264/Opus | OpenH264 software encoder;13 encoded frames;12 decoded RTP frames, actual640x480 |
| H264 RTC receiver | `ExternalDecoder (PenMppVideoDecoder)` plus native MPP initialization evidence |
| DataChannel | Eight messages and eight echoes for each RTC case |
| Home with a final live source | Orderly exit143; cleanup0.604s |

The MP4 replay also initialized PenMppVideoDecoder and flushed34 frames. This
demonstrates H264 MPP **decoding**, not MPP encoding. RTC explicitly reported
`powerEfficientEncoder=false` for both codecs. No HEVC support is inferred.
The two RTP peers run in the same browser with no ICE servers. This is real
encoding/RTP/decoding from physical capture, but not LAN/Internet delivery or an
independent receiver. Declared10fps is not a long-run throughput measurement.

Recording blobs were bounded to8MiB/128 chunks, retained only in browser RAM for
short replay, then released with their object URLs. No raw or encoded recording
was written or uploaded. Audio processing wrote zero output, never microphone
monitoring. The20s emergency capture and8s replay guards did not fire in the
successful run. These are finite guards, not total Chromium memory bounds.

Native Stop ended both physical tracks; this diagnostic explicitly calls
`MediaRecorder.stop()` after the source-ended events to flush recording. The
earlier source-end-without-explicit-stop trial did not complete automatically;
automatic finalization remains a separate unresolved lifecycle check. Do not
describe this page-level cleanup as a browser-wide automatic-flush fix.

Original camera format, MIC OFF, closed capture PCM, Master134/134, MiniApp
PID/birth and kernel taint0 were preserved. Owned package/processes/plane and
forwarding were removed. No module was loaded, no phone was operated, and WPE
or user Profile/Cookie data was not changed.

After the encoding changes, the original seven-case joint-capture suite also
passed again: partial audio/video stop, native Stop, control center, loss of
each owned utility and Home with both sources live. That regression's Home
cleanup was0.677s. It does not replace the outstanding long-session matrix.

## Tests And Artifacts

The actual ARM64 factory/delegate test executables passed on Y07. The separate
`pen_recorder_frame_tests` links the production frame-adapter implementation:
same-size identity, actual cropped/resized luma pixels, metadata/timestamps and
invalid target rejection passed. These native tests are not packaged or linked
into the production target. The read-only real-device factory query returned
only3264x2448 NV12; its reported frame-rate0 means unspecified, not measured30fps.

`npm test`, shared native ASan/UBSan tests, `npm run check`,34-patch replay,
11026-target production-dependency gate and77-ELF ARM64 ABI/closure checks passed.
The new frame-adapter executable is a release ARM64 native test, not a claim that
the whole Chromium/Skia/libyuv binary was built with sanitizers.

Private paths below are relative to `/srv/wpe-build/chromium-pen/`.

- Runtime: `runtimes/pen-cpu-m150-6c3a8064026e-17fb92e9`.
- Runtime manifest SHA256:
  `2702749c5c78f6954f3576db155a080dfb797cfc450e22651eec4cc9760ae793`.
- Unstripped engine SHA256:
  `6c3a8064026e26d6ba3e4538a68650c4adf9cdf2ef7bc0ba8a4ae07fc474d8fe`.
- Packaged engine SHA256:
  `3f4b1545d424e7610bec81303b75ba578025b9b371aa9e9424dd14db0df8fdd8`.
- AMR: `packages/miniapp-xvgc58f0/8001779591038450.1_0_0.amr`, SHA256
  `80c56366e9a7fc12bcf8445a2187d582d75b020fd45e8da98f9c934b3c882dcd`.
- Successful encoding receipt: `diagnostics/capture-encoding-y07-20261019-f/receipt.json`,
  SHA256 `5070f012578a51b8b1538bc1bc7c2a7fb5f96401ed9d034e58532b0f0e609230`.
- Joint-capture regression: `diagnostics/recorder-scale-av-regression-y07-20261019-g/receipt.json`,
  SHA256 `1190f2358864667d0c875f9e7a9ee0a73b1cdd26a3bfbdd242f7d05c805c679e`.
- Native regression records: `diagnostics/capture-encoding-y07-20261019-e/`,
  including `RecorderFrameAdapter.all.log`. That trial's overall status is
  **failed** because the old test wrongly required multiple pre-stop MP4 chunks;
  only its completed native test subset is cited as passing.
- Full tests: `logs/recorder-frame-scale-npm-20261019.log`, SHA256
  `b79b1daa2cee0731a0d5d6d5e9d6f79495524414133b17e4870b7eab4d129532`.

Failed trials a/b retain the original constraints failure, c the unresolved
automatic recording stop, and d the genuine full-resolution encoding mismatch.
They were cleaned up but not relabeled as successful. Source-format and scaling
patches remain distinct, reproducible inputs; no manifest was hand-edited.

Reproduce the finite encoding trial using `miniapp_session_trial.py` with the
explicit Y07 serial/archive, fresh output directory, `--rounds 1 --touch-actions
--capture-av-actions --capture-encode-actions --capture-device-profile y07
--require-orderly-stop --media-fixture-directory chromium/tests/fixtures`.
Add `--capture-native-tests-dir` pointing to the matching ARM64 build directory
to run the separate native executable/query checks before launching the UI.

## Next Gates

The subsequent [native MPP capability gate](CHROMIUM_NATIVE_CODEC_STATUS.md)
now verifies H264 hardware encode/decode and independent HEVC Main8 decode on
Y07. HEVC encode is rejected by the actual API and the pinned RK3562 capability
table. This does not upgrade the browser's encoder or advertised decoder caps;
the browser results above and the remaining integration gates still apply.

Read-only post-test inventory confirms this Y07 kernel already exposes
`/proc/mpp_service/rkvenc0` and reports RKVENC HW_ID`0x50603313`, alongside
RKVDEC`0x72bb0f01` and RKJPEGD`0xdb1f0005`. This differs from the earlier MEB
inventory. It is a reason to test the official MPP encoder API on Y07 first,
not proof of any particular encoder format/profile or browser integration.
No KO replacement is required merely to perform that next capability probe.

Independent-host WebRTC sending, automatic recorder source-end finalization,
owned native mode negotiation, capture loss/navigation/OOPIF, long sessions,
four directions and CPU/GPU/second-SKU repeats remain open. Official MPP encoding,
H265 paths, kernel variants and matching ABI/DT, privacy UI for normal capture,
licensing/patents, sandbox and public-release gates remain part of the unchanged
full goal. Software H264 success does not satisfy hardware H264/H265 encoding.
