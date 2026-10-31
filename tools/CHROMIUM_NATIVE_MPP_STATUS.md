# Native Mali/MPP Integrated Receive Evidence

## Scope

First ARM64 X7 only, serial `MEB0400008900794`, native `960x266` orientation.
The independent 8450 MiniApp stays running, with cooperative hole output,
native supervisor and scoped Mali. WPE outputs/data are untouched. Hardware
decode and resource cleanup pass in this scope; full video-quality, performance,
other directions/SKU and public-release acceptance do not.

## Local H264

Private receipt: `native-mpp-local-20261015-a` under
`/srv/wpe-build/chromium-pen/logs`.

- Continuous 30-second 1280x720 H264 baseline sample, 900 frames, not a short
  looping clip. SHA256 `991afc4e6716db341eda2674363082573126b43e6eda3be895afba13288b4613`.
- Actual `V4L2VideoDecoder`, platform=true. Owned GPU PID 3281 maps the packaged
  MPP/plugin and opens `/dev/mpp_service`; decoded-frame logs reach
  120/240/360/480/600. Steady MPP reports approximately 29–31fps.
- Video-frame callbacks 27→577, playback quality 35→596, dropped frames 3→14.
  The fixture's original 20-second stop was reached; no loop/seek occurs.
- Mali composition enabled; maps appear only in GPU and Weston, not browser,
  renderer, zygotes or utility service. Owned-plane capture shows the actual
  test bars, content letterboxing and Views toolbar.
- MemAvailable minimum 311988KiB. Sampling includes substantial per-process ADB
  inspection and is not a performance matrix or physical scanout FPS proof.

## WebRTC H264, Opus And DataChannel

Private receipt: `native-mpp-webrtc-20261015-a`. Canvas/oscillator loopback only;
no capture device, live site or cloud-game time. The fixture stop is now 40s so
inspection cannot invalidate a still-active audio test.

- Both peers connected; eight DataChannel messages in each direction.
- H264 decoded frames reach 344, displayed callbacks 13→350, no dropped frames.
  Owned GPU PID 481 maps the packaged MPP/plugin with its device FD throughout;
  MPP reports real decoded frames 120/240/360. Audio packets 22→1147, Opus,
  nonzero RMS and running audio context/PCM continue through final samples.
- M150's `rtc_stats_report.cc::ExposeHardwareCapabilityStats` deliberately
  hides decoder implementation/efficiency unless real device capture is active.
  Here they are empty/null. No microphone/camera permission is granted to expose
  them. Hardware proof uses the one-active-page controlled fixture plus native
  MPP mapping/device/decoded-frame evidence, not missing JS fields.
- The collector rejects software/nonplatform local decoder labels, foreign
  libraries, missing device FDs, initialization-only logs, disappearing final
  evidence and GPU identity changes. Post-trial audits of both retained receipts
  pass the strengthened final-sample checks. These collector host fixtures are
  not substitutes for the recorded actual browser tests.
- MemAvailable minimum 292792KiB. Mali remains scoped to GPU/Weston.

## Color Check Is Not Accepted

A separate retained-scanout center-pixel check against the requested source
colors did not meet the 8-level threshold: GPU blue `(23,156,255)` differs from
`(33,150,243)`; prior CPU green `(69,161,81)` differs from `(76,175,80)`.
Both failures are retained as `pixel-check.json`, not changed into passes.

This does not yet locate the error: CPU/GPU trials have different canvas capture
and encoding paths, so they are not a same-compressed-stream decoder A/B. Next
triage must inspect actual source pixels, encoded/decoded range and color-space
metadata, and a common controlled bitstream. Do not blindly force REC709/limited
range, change RGB order or raise the threshold. Hardware decode progression
does not certify color accuracy or eliminate physical tearing.

## Artifacts And Cleanup

Runtime unchanged: `pen-m150-9d4c0a0fa447-8ad772cc`; no new engine compilation.
Assembly/package checks verify 85 ARM64 ELFs, ABI/closure, 17-patch/overlay input
matching and one native Chromium engine. `npm test`, native ASan/UBSan and Python
syntax pass; additional collector checks pass against actual retained data.

- Local AMR `miniapp-7y_3ptup/8001779591038450.1_0_0.amr`, SHA256
  `fa840ecf44c1377f51687866cc21e96cad49aa535cb5d7cd33e8c85fbf35e8bc`.
- RTC AMR `miniapp-eiklvjs9/8001779591038450.1_0_0.amr`, SHA256
  `fb53603dcf16eff025de158759b7cd680ed2727014cd14ffd39b3a28bcdc458a`.

Reproduce with matching package/fixture URL, `miniapp_session_trial.py
--touch-actions --gpu-actions --media-actions local|webrtc --mpp-actions
--media-fixture-directory <curated-directory> --rounds 1`, fresh private output.
No fixture/video enters the AMR; servers serve only two approved file paths.

Children, owned plane, app install, forwards, transfer directory, decoder marker
and browser-loaded modules are released before reboot. Unsigned modules leave
taint 4096 even after unload; normal reboot resets it without masking a module
leak. Separate `recovery.json` receipts prove clean stock MiniApp recovery.
Final MiniApp PID/birth 1834/1310, taint zero, no owned browser/module/forward,
PCM closed and fixture port not listening. No guard or system config is edited.

## Still Open

Color accuracy, system-volume changes, CPU VPU, secure-context capture denial,
external-network WebRTC, portrait/other directions, prolonged/performance runs
and second SKU remain unaccepted. Disputed plugin and development no-sandbox
still block public delivery; full adaptation remains active.

The later `CHROMIUM_RTC_COLOR_STATUS.md` isolates and fixes the controlled
sRGB canvas matrix/range/transfer mismatch, with separate decoded and retained
scanout checks on the final CPU/GPU engine. Earlier pixel failures above remain
historical evidence; broad color/HDR, other streams/SKU and performance are not
accepted by that one-case result.
