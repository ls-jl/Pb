# Pen Runtime RTC Color Conversion Fix

## Evidence And Causes

First aarch64 SKU only, native `960x266`, controlled canvas/H264/Opus loopback.
The center stays sRGB `(33,150,243)` while an edge marker keeps encoding active.
Read-only diagnostics sample source pixels, decoded VideoFrame data/color space
and the backend's retained scanout. No DOM input setter, camera permission,
pixel compensation, RGB swap or tolerance increase is used.

Private evidence under `/srv/wpe-build/chromium-pen/logs`:

- `native-rtc-color-cpu-20261015-a`: source `(33,150,243)`, decoded
  `(21,144,242)`. Actual I420 center bytes are Y=124/U=186/V=70, consistent with
  limited BT.601, while metadata says BT.709. This is not a DRM buffer-lifetime
  inference or merely a screenshot.
- `native-rtc-color-gpu-20261015-a`: decoded `(23,156,255)`. Source inspection
  finds RasterDecoder's async YUV readback uses JPEG full while Blink labels
  its I420 output REC601 limited.
- Interim engine `366890e32cb6` enables accurate RTC color signaling and fixes
  the readback range. CPU `-b` passes, but GPU `-b` remains **failed**: decoded
  pixels match source yet scanout red becomes 56. Its legacy SDTV transfer/
  primaries tag does not describe the captured sRGB pixels. Failed data and
  artifacts remain preserved; they are not promoted as the final candidate.

## Implementation

The production engine changes live only in
`chromium/patches/0170-pen-rtc-yuv-readback-color.patch` (three files):

- Pen-gated GPU YUV readback uses Skia's BT.601 limited conversion instead of
  JPEG full; both Ganesh and Graphite branches use the same selector. Ordinary
  Chromium outside `--pen-runtime` keeps its existing JPEG-full behavior.
- Blink's sRGB async bitmap readback preserves sRGB transfer/BT709 primaries
  while changing only matrix/range to SMPTE170M/limited.
- Pen RGB RTC inputs explicitly tagged sRGB preserve that transfer/primaries
  when libyuv converts their matrix/range. Other RGB sources and incoming
  remote-frame metadata are not globally overridden.
- Native supervision enables upstream `WebRTCColorAccuracy` on CPU/GPU. GPU
  `AcceleratedVideoDecoder` remains in the same single enable-features argument,
  avoiding last-switch-wins loss. No refresh/JIT/memory/driver/media-ownership
  configuration is changed.

## Actual Final Results

| Final receipt | Decoded RGB | Retained scanout RGB | Max Error |
| --- | --- | --- | --- |
| `native-rtc-color-cpu-20261015-c` | 33,150,242 | 33,150,242 | 1 |
| `native-rtc-color-gpu-20261015-c` | 33,150,243 | 33,150,243 | 0 |

Both VideoFrames now carry BT709 primaries, IEC61966-2-1 transfer, SMPTE170M
matrix and limited range. The acceptance threshold remains 8. CPU's decoded
I420 bytes remain 124/186/70; metadata consistency, not numeric compensation,
removes the error. GPU retains MPP mapping/device evidence and real frame
reports 120/240/360. Opus packets, audio output and eight DataChannel messages
in each direction remain active; no capture permission exposes hardware stats.

The test enforces source/decoded and source/scanout checks separately. Readbacks
are explicit diagnostics, performed once, outside runtime packaging; they are
not added to ordinary rendering or counted as performance benchmarks.

## Build, Artifacts And Cleanup

Final runtime: `pen-m150-231546dbaf86-d7f2115b`; stripped engine SHA256
`fd46b00a1d79f8731fcb580f8508efc2e15d68c19ffd65bb89b1ae882c0c8aaf`.
ARM64 build uses six jobs/one linker; 18-patch replay, overlay/dependency gate,
85-ELF ABI/closure, archive manifests and full `npm test` pass. The delivered
selector itself and native flag/restart behavior have ASan/UBSan host tests;
those tests do not replace the recorded GPU pixels.

- CPU archive: `miniapp-thulf9k3/8001779591038450.1_0_0.amr`, SHA256
  `6e2fabc9d78ebc86ba99aa60d7f55119d9dcfed427b51cc6c3bf2d6f111a9f9e`.
- GPU archive: `miniapp-je0o3d3c/8001779591038450.1_0_0.amr`, SHA256
  `db5ce5131aae856919a143fc479414d3fb6cf6800e17f9bb10370874c70f5ffc`.

Use the matching package with `miniapp_session_trial.py --touch-actions
--media-actions webrtc --media-color-actions --media-fixture-directory <dir>
--rounds 1`; GPU adds `--gpu-actions --mpp-actions`. Fixture URL includes
`?mode=webrtc&color=1`. All fixtures remain outside the AMR.

Test children, owned plane, install, forwards, HTTP listener and loaded modules
are released. Normal reboot after unsigned GPU-module unload clears taint;
`recovery.json` records stock MiniApp recovery. Final CPU trial leaves MiniApp
1831/birth 1316 running, taint zero and PCM closed. WPE/user data are unchanged.
Original runtime `pen-m150-9d4c0a0fa447-8ad772cc` remains the rollback artifact.

## Remaining Scope

This is one controlled sRGB color case, not complete HDR/wide-gamut/video-quality
or every-site acceptance. Other colors, same externally encoded stream A/B,
other directions/SKU, system-volume changes, prolonged/performance tests and
the remaining UI/data/IME migration gates still require work. Development
no-sandbox and disputed private media licensing still block public delivery.
