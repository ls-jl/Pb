# Recorder Native Source-End Finalization

2026-10-19, private Y07 native-portrait acceptance. Continues
[native H264 encoding](CHROMIUM_NATIVE_VEA_STATUS.md), not the complete
camera/driver, codec or public-release matrix.

Later [HEVC integration and archive note](CHROMIUM_HEVC_BROWSER_STATUS.md)
records codec progress and preserves these exact runtimes in their retained AMRs
after verified duplicate-directory cleanup.

## Reproduced Failure

The unchanged previous CPU AMR was run with
`--capture-auto-finalize-actions`. After native Stop, both real camera/PDM
tracks ended, but the recorder stayed `recording`, with zero stop events and
no replay. This is a failed trial, not a timeout reclassified as success:
`diagnostics/recorder-auto-y07-20261019-a/receipt.json`, SHA256
`86970a2a6e957733e9d1cc97b47efa7142acd6ab0ad65f7d9daee87ef30ce526`.

The earlier page handler explicitly called `recorder.stop()` after source-end.
That remains an explicit compatibility test mode; it cannot prove automatic
browser finalization. The new automatic mode never makes that call on end.
Host tests execute the actual fixture and verify this distinction, including
video-ending-before-audio and obsolete page callbacks after teardown.

## Production Fix

`0340-finalize-recording-on-stream-inactive.patch` changes only Chromium's
MediaRecorder handler, preserving upstream BSD headers and existing muxers.

- The existing `WebMediaStreamObserver` now handles `ActiveStateChanged(false)`.
  Sink-only callbacks can leave the final check before the last DOM track ends;
  the descriptor already publishes the definitive inactive transition.
- The observer posts the existing end-state check on the renderer main runner,
  after DOM track state propagation, rather than stopping reentrantly inside
  descriptor notification.
- The task holds this recording's `weak_factory_` cell. Stop invalidates that
  cell; a queued old check cannot target the next recording.
- The check requires a live stream observer and muxer. It must not require
  `recording_ == true`: a paused recorder still needs automatic finalization.
- No polling, arbitrary stop timer, synthetic ended event, permission bypass,
  page workaround, new codec or capture-device reconfiguration was introduced.

## Actual Device Evidence

Y07, AArch64 Linux5.10.160,568x1210/direction180.
Fresh8450 packages use the cooperative MiniApp hole without pausing MiniApp.
Real video30 stays3264x2448 NV12 and is adapted to640x480/10fps; real PDM input
is48kHz/stereo. Each acquisition requires native consent. Recording stays in
bounded RAM, is replayed and discarded; no user media is saved or uploaded.

| Trial | Composition / record state | VP8 replay | H264 replay | Home cleanup |
| --- | --- | --- | --- | --- |
| b | CPU / recording | 53571 bytes,35 video frames,157696 audio frames | 74194 bytes,35 video frames,157696 audio frames | 0.630s |
| c | Mali / paused | 49073 bytes,33 video frames,151552 audio frames | 72262 bytes,33 video frames,148480 audio frames | 0.805s |
| d | CPU / paused | 53657 bytes,34 video frames,156672 audio frames | 72570 bytes,32 video frames,148480 audio frames | 0.645s |
| e | Mali / recording | 52261 bytes,35 video frames,157696 audio frames | 72581 bytes,34 video frames,155648 audio frames | 0.738s |

Both codecs emit exactly one stop event, without an explicit page stop reason.
Paused cases require a real `pause` event and paused state before native Stop.
H264 native encoder output and destruction, plus replay, are required; software
fallback cannot satisfy that case. WebCodecs24-frame pixel/timestamp and close
checks, VP8/H264 same-browser RTC and DataChannel also pass in these trials.
These are bounded lifecycle cases, not sustained throughput or Internet sending.

Trials d/e also exercise one recorder over generated Canvas tracks: end/stop the
first recording, replace its track, immediately restart before queued callbacks
run, then verify the second stays recording and produces output. It finishes
with two stop events and438 bytes in each run. This tests actual recorder lifetime, not
physical camera or hardware codec acceptance; those have separate real sources.

All four runs restore MIC OFF and the unchanged camera format, preserve stock
MiniApp/CaptureFrame/rkaiq actors, and remove their test package, processes,
owned plane and forwarding. Encoder sessions are empty and kernel taint is0.
No module was loaded/unloaded, phone operated or WPE/user data altered.

## Build And Reproduction

Private paths below are relative to `/srv/wpe-build/chromium-pen/`:

- Engine unstripped SHA256:
  `42bd274bbe1eaca8cee4bf81de2c264e30852e5ca92a59161b2dc156ea0c8f90`.
- CPU runtime `runtimes/pen-cpu-m150-42bd274bbe1e-2c9cfc16`, manifest SHA256
  `08a88985c45f8845b16b59a269d3b415a38db80ea129895275b5782b40dea8f7`.
- GPU runtime `runtimes/pen-m150-42bd274bbe1e-f83c80e2`, manifest SHA256
  `89b702be518cf68f0346add0e0b67e2e1ef05a931af3a4f38dc5a1323693b9d0`.
- CPU AMR `packages/miniapp-mq5dznnw/8001779591038450.1_0_0.amr`, SHA256
  `13e040688802daef56eb81f7143617dc5fd8becd3e049658c1f757457c71883b`.
- GPU AMR `packages/miniapp-jnk0k1ad/8001779591038450.1_0_0.amr`, SHA256
  `c964aab4b54aa1b208dc30c8b484dd099046ac7e10268f7884568c4f5e596027`.
- Build log `logs/recorder-auto-build-20261019-a.log`, SHA256
  `cb8079bd2c5ebd6e26d83b60dd11b8db2a2ffb40f03bd8fa09d297b5431b1c64`.
- Full tests `logs/recorder-auto-npm-20261019-a.log`, SHA256
  `7f29705ff0a2a1703dc87def4d0b9269ae4a0cf2997a1f650393fdbfea03db32`.
- Latest CPU receipt `diagnostics/recorder-auto-y07-20261019-d/receipt.json`, SHA256
  `705b2622f8d6220a3d6dd513f303a4b84b96ea2614afa23a5aeab85945ad7460`.
- Latest GPU receipt `diagnostics/recorder-auto-y07-20261019-e/receipt.json`, SHA256
  `787ad0a9160df6fc764dfe57cd748b08aec32e7a04fe6ba186bccfd3e95bcc20`.

Run the explicit hardware capture trial from the encoder document, adding
`--capture-auto-finalize-actions`; add `--capture-paused-finalize-actions` for
paused recording and `--capture-gpu-actions` for a GPU package. Do not use the
unrelated generic GPU fixture flag. Each output directory must be new.

36 patches replay exactly; the11027-target production dependency gate remains
free of Shell/web_test/test_support. CPU78/GPU84 ELF ABI and closure checks pass.
`npm test` includes native-module ASan/UBSan; the whole Blink/Chromium binary is
not a sanitizer build. No unexecuted Blink unit target is claimed as tested.

## Remaining Scope

Four-direction capture, another SKU, audio-only/video-only automatic-stop,
navigation/OOPIF and sustained fault/recovery coverage remain to be established.
The prior ALSA overrun/EAGAIN observation is not waived by short successful
recordings. Native owned mode negotiation, browser HEVC, independent-host sending,
driver variants, sandbox, licensing and patent gates remain unchanged.
