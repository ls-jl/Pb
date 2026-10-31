# Native Camera And Microphone Smoke Test

2026-10-19. Actual bounded streaming on the verified landscape MEB ARM64 pen,
following `CHROMIUM_MEDIA_DISCOVERY_STATUS.md`. Android phones are not targets.
This is a firmware-CLI hardware baseline, not Chromium capture acceptance.
No browser/WPE package, kernel module or reference-project source is changed.

## Camera

The previous metadata query identifies video30 as the rkisp-vir1 selfpath.
Read-only client inspection finds no image consumer on video29/30; the firmware
rkaiq service holds its required statistics/parameter/subdevice endpoints. The
unrelated CaptureFrame process uses the other ISP path and is not stopped.

The test leaves the current format unchanged:960x720 NV12, multi-planar queue
API but **one memory plane**, stride960, size1036800. Multi-planar API must not
be confused with physically separate NV12 Y/UV allocations. With a six-second
outer timeout, firmware v4l2-ctl uses four mmap buffers, receives12 frames and
discards pixels directly to `/dev/null`; there is no image file or host readback.
No format/crop/control-setting command or DRM operation is issued.

Observed sequence is0..11 with1036800 bytes per frame. Device monotonic frame
intervals are33.187..33.284ms, about30.0899fps over the11 observed intervals.
The command exits0; before/after G_FMT text is byte-identical. This proves a
bounded native dequeue/requeue path, not long capture stability, pixel quality,
camera orientation, WebRTC sending or browser permission/track lifetime.

## Microphone

The recorder reference selects PDM device `hw:0,1` on this pen. The PCM is first
observed closed, the capture route `MIC OFF` and playback Master0. An explicit
one-second firmware FFmpeg ALSA capture temporarily uses `Main Mic`, produces
S16_LE/48000Hz/stereo into the null output, and retains only astats metadata.
Raw audio is neither saved nor transferred to the host. The five-second outer
timeout is not reached. Exit status is0, with48128 sample frames observed.

Channel RMS is-69.079060/-122.661131dBFS; overall RMS is-72.089341dBFS. The
near-inactive second channel needs explicit native channel/routing negotiation;
do not infer a healthy two-microphone array or blindly increase gain. These
uncontrolled ambient/noise statistics are not speech intelligibility, acoustic
calibration, AEC, or browser/WebRTC audio acceptance.

Cleanup conditionally restores only the capture route set by this operation.
Independent post-run amixer reads, not merely the script's success marker,
confirm `MIC OFF` and unchanged Master0. Both capture PCMs are closed, with no
owned ffmpeg/v4l2-ctl/timeout process. MiniApp2752/birth5863221 remains alive;
crash count and kernel taint stay0. System camera services are not stopped,
no module is loaded/unloaded and no plane/forwarding/app8450 is created.

## Evidence And Next Integration

Private artifacts live under
`/srv/wpe-build/chromium-pen/diagnostics/native-capture-smoke-20261019/`.
The generated receipt binds the actual pen serial, raw metadata hashes and
observations. Receipt SHA256:
`7a5b6c50bb73ec98c95b9f969c702e177de446d12f0f6010b1313201c4aac2cd`.
Firmware-tool fingerprints are observed in the separate post-run state file;
those binaries are used on the pen only, not copied into the browser/public
runtime or assumed licensed for redistribution.

No production source changes in this evidence-only batch; the preceding frozen
full npm/sanitizer result remains tied to its existing source, not a fabricated
new engine build. The expanded goal still needs native origin-specific capture
permission/UI, multi-planar and stepwise-size Chromium support, PCM route/mono
policy, frame/track shutdown and actual encode/decode integration. Current MPP
report still lacks RKVENC; neither hardware encoding nor HEVC capability follows
from this camera/microphone smoke test. Y07 and full performance remain open.
