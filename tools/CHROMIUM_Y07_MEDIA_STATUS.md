# Y07 Native Media Evidence, 2026-10-17

Latest native-only system-volume/control-center follow-up uses a newer JSAPI;
see [Y07 System Volume](CHROMIUM_Y07_VOLUME_STATUS.md). The four-direction
receipts below retain their original `c442...` JSAPI and collector identities.

## Current UI Candidate Retest

Fresh receipts `y07-{cpu,gpu}-current-four-media-20261017-b` independently test
the renderer-aware menu candidate, not the older binary below. Engine SHA256:
`9996b05a161cd693f3f9b41d50336834f0f258d4f12326991c7fef89e7dda0d1`.
JSAPI remains `c442a3b238c3...`; sealed AMR identities are:

- CPU `miniapp-51gnq3x1`:
  `415c51ba7e8abe3859c7e3670c921e09dfb44a28bf87b593245f50d5f93ab645`.
- Mali `miniapp-i0krjcqr`:
  `0083024f57da5b9c7b2e5369fc00c80f1e125139a78d908d4c376bc89f418fa5`.

All sixteen workloads pass: local H.264 and receive-only RTC H.264/Opus/
DataChannel in native/90/180/270 on each path. Checks include physical trusted
initiation, actual direct MPP/library/node ownership, unchanged decoder identity,
connected peers, eight messages each way, decoded audio RMS and active PCM,
retained color/letterboxing, and scoped Mali/WebGL or CPU-without-Mali mappings.
CPU uses cached SHM; Mali uses DMA-BUF. CPU's four timestamp-selected original
46,080-byte NV12 headers match independent FFmpeg decode with maximum error zero.
GPU texture readback is still not raw NV12-byte evidence.

| Current Sampled Observation | CPU/VPU | Mali/VPU |
| --- | --- | --- |
| Local first/final callbacks | 34-36 / 582-593 | 33-35 / 561-563 |
| Local new dropped frames | 7-18 | 12-17 |
| RTC first/final callbacks | 15-16 / 286-290 | 13-15 / 289-292 |
| RTC new dropped frames | 0 | 0 |
| Maximum sampled owned PSS+SwapPss | 256,296 KiB | 312,226 KiB |
| Minimum sampled system MemAvailable | 381,292 KiB | 348,776 KiB |

These are bounded functional samples, not peak-memory, acoustic, zero-drop,
physical scanout-FPS, matched-performance or sustained-media acceptance. The
served fixture/helper hashes in each receipt match the tested sources. The
H.264 source is unchanged from the baseline below. Receipt SHA256 values:
CPU `f1f346d758bc86f9a9db874e7312fc887b17fe36a13f5f1d88d15c6bd713dee5`;
Mali `6ae8f25f9e3c1b0edc8ab3145857a1600316325381a1746edb27425be03ce86b`.
An additional CPU diagnostic matrix also completes with restored cleanup; it is
not substituted for these normal receipts or a matched performance comparison.

All three runs remove their test app, forward and owned processes and preserve
MiniApp 3037/birth 2040343, taint zero and the preexisting crash counter one.
No volume values were changed: Master remains `134,134`, amplifier control zero.
Read-only system-UI exploration opens/closes the real control center on Home
without framework capture or a restart, but does not accept browser input
arbitration or dynamic volume. A self-FD pidfd capability probe succeeds; external
PCM observers still produce no validated sample. The legacy ADB rejects an
`exec-out` attempt; its observer is stopped after the owned session ends. A
separate shell/base64 observer also remains unaccepted and is stopped rather
than repeating the browser matrix indefinitely. These are diagnostic transport/
observation limits, not browser audio failures or output-volume passes. No
microphone/PCM capture or raw audio is saved.

The rotation actor's failure handler now requests only its session-owned retained
capture lease, recording unavailability if the session has exited. It no longer
calls `miniapp_cli capture` or falls back into the framework renderer. Host tests
execute this handler for success, ended-session failure and bounded errors while
preserving the original failure. Existing receipts retain their original actor
hash; this diagnostic safety change does not rebuild/accept a new browser or
claim to fix the earlier firmware crash.

Explicit `--media-actions --media-native-only` now supports a bounded native-only
diagnostic without three unnecessary rotation restarts. Its receipt says
`media_scope=native-only` and `verified-native-media-cpu|gpu`, never four-direction
acceptance. `y07-cpu-native-pcm-20261017-{a,b}` both complete their two browser
workloads and cleanup; the name does not imply the external PCM probe succeeded.
Default media runs still require all four distinct sessions. Host preflight and
failure-capture tests pass, and the full `npm test` (including native module
ASan/UBSan) passes. No engine, frontend or AMR rebuild is required for this
collector-only change.

`y07-current-media-cleanup-20261017.json` records final cleanup of all five
actors and the separate owned audio-probe directory, unchanged volume, no
browser processes/forward/modules and disabled plane 75. The first cleanup
assertion incorrectly pinned MiniApp's framebuffer ID to 127; the firmware
naturally rotates its own buffers (125 was then observed). The corrected check
requires the same MiniApp owner, primary plane, geometry and active CRTC, not a
frozen firmware buffer. This rejected diagnostic assertion is retained in the
private report. `npm run check` exits zero with the existing optional cnpm/Node
warnings. WPE and user data remain untouched.

Dynamic system volume, adaptive/long media on this SKU, current IME, the prior
framework Skia fault and broader performance remain separate gates. Missing
native selection/composition SDK support is recorded in
[Native IME Constraints](CHROMIUM_IME_CONSTRAINTS_STATUS.md).

## Earlier 657 Candidate And Scope

These are new second-SKU receipts, not inherited first-SKU acceptance. Y07 is
AArch64 with panel/DRM 568x1210, framework/touch direction 180 and zero offsets.
The engine remains `657bcadc5c12...`, JSAPI `c442a3b238c3...`; full identities
and the unchanged CPU/GPU package hashes are in
[Y07 Adaptation Evidence](CHROMIUM_Y07_ADAPTATION_STATUS.md).

The test actor now explicitly permits its parameterized media checks for
`--device-profile y07`. First-SKU keyboard, settings, performance and other
ancillary coordinate paths remain rejected. Host tests cover Y07 horizontal
and vertical letterboxing, wrong pixels/dimensions and preflight refusal.
No engine, driver, media protocol, memory policy or system configuration changes
were needed for this batch. The private packages contain the official-API direct
MPP candidate, not the disputed `libv4l-rkmpp` plugin.

The allowlisted local fixture is H.264 High, 1280x720, 30fps, 900 frames with
two B-frames, SHA256
`a8620091ae70b20f09b5bec01fe33059814e616625ff0ef0973ff879647b2a88`.
RTC generates its own canvas video and quiet oscillator audio, never camera or
microphone capture. No live website, Douyin or cloud-game time is used.

## Mali/VPU

`y07-gpu-four-media-20261017-a` passes eight workloads: local H.264 and local
receive-only H.264/Opus/DataChannel in each of native/90/180/270, entered through
the actual menu and exit-72 restart chain. Every workload verifies:

- Actual `PenMppVideoDecoder` library, `/dev/mpp_service`, decoded-frame reports
  and uninterrupted decoder-process identity during its sample window.
- DMA-BUF output, no cached-SHM substitution; RTC retains low-delay mode.
- Trusted physical playback initiation, sustained video callbacks and correct
  decoded color plus letterboxing in a retained 568x1210 scanout.
- For RTC: both peers connected, eight messages each way, continuing H.264/Opus
  packets, running audio context, nonzero decoded audio RMS and active PCM.
- Mali/WebGL progression and actual GPU/Weston-only Mali mappings in every mode.

Local callbacks progress from 32-36 at the first sample to 560-564 at the last;
RTC progresses from 12-15 to 287-293. These are callback counts, not a hardware
presentation-FPS benchmark. All sampled interior RGB values are `[33,150,243]`
and letterbox RGB is `[32,33,36]`. GPU texture readback is not described as
original NV12-byte evidence.

## CPU/VPU

`y07-cpu-four-media-20261017-a` independently passes the same eight workloads
using CPU composition and actual direct-MPP cached SHM output, not software
video decoding. No Mali mappings are permitted by its live process checks.
In all four local cases, the timestamp-selected 46,080-byte NV12 header matches
an independent FFmpeg decode exactly, with maximum error zero. Retained video
RGB is `[33,150,242]`, within one unit of the GPU result; letterboxes also pass.
RTC again has continuing H.264/Opus, nonzero decoded audio and eight messages
each way, with low-delay MPP and unchanged decoder identity during each window.

| Sampled Observation | CPU/VPU | Mali/VPU |
| --- | --- | --- |
| Local first/final callbacks | 33-35 / 584-591 | 32-36 / 560-564 |
| Local new dropped frames | 7-18 | 12-17 |
| RTC first/final callbacks | 15-16 / 287-290 | 12-15 / 287-293 |
| RTC new dropped frames | 0 | 0 |
| Maximum sampled owned PSS+SwapPss | 254,189 KiB | 311,244 KiB |

Drops are final minus first sampled counters, not cumulative startup totals.
Memory includes owned processes, not shared-library sizes multiplied by process
count. The lowest sampled system MemAvailable is 295,956 KiB across both paths.
These single functional runs are not three-repeat matched performance or
memory-efficiency acceptance, true instantaneous peak memory or zero-drop video.

The CPU actor additionally records exact helper and fixture hashes. The GPU
receipt predates this metadata-only addition; it is not relabeled as a rerun of
the final actor hash. Both use the same sealed media source, native engine and
their existing hash-checked AMRs; no new engine/media build was needed.

## Audio Boundary

An additional live `owned-audio-route.txt` snapshot, with matching PID/birth
before and after, finds bundled ALSA and an actual playback PCM FD in the owned
AudioService. Y07 does not load the first SKU's `rockaa` plugin. Read-only firmware
inspection shows `default -> speaker -> spk_softvol -> resample_spk -> hw:0,0`,
using `Master Playback Volume`. Do not require the first SKU's plugin name or
reuse its volume-slider coordinates to make this device pass.

No volume setting was written; the original `134,134` control values remain
unchanged after both suites. Decoded audio/PCM ownership and static route
inspection are not acoustic measurements or dynamic system-volume acceptance.
The latter remains a separate gate.

## Limits And Cleanup

Both receipts restore MiniApp PID 3037/birth 2040343, remove the owned test
app, processes and forwarding, and leave no browser-owned modules. Kernel taint
remains zero and the prior crash counter stays at one. The old WPE package and
user data are untouched; retained SDK mappings are not claimed unloaded.

`y07-media-npm-20261017.log` passes the full host suite, including native
ASan/UBSan; the final 13 geometry/preflight and five rotated-media geometry
tests also pass. `npm run check` exits zero with the existing optional cnpm/Node
warnings. The exact 26 engine patches and production embedder overlay verify
against the built source tree; ABI/closure and sealed package identities remain
those already verified for these unchanged artifacts.

This is bounded functional evidence, not zero-drop playback, all-scanline
stability, adaptive MSE/seek/long-playback, current comparative performance,
rotated IME, resolved MiniApp Skia fault or public-release acceptance. Full
adaptation remains active.

## Independent Host-Sent 720p RTC (2026-10-18)

This closes a distinct receive-path gap: the previous RTC fixture creates both
Peers inside the pen's page and sends320x180 canvas video. The new explicit
`--remote-media-host` actor owns a separate computer Chrome process/profile.
It sends a1280x720 file capture track at a30fps source rate, generated440Hz
audio and eight DataChannel messages. The pen creates only a recvonly video/
audio Peer plus the DataChannel; neither side acquires a camera/microphone.
This is not a cloud-service or live camera compatibility claim.

The first host check exposes an incorrectly associated answerer transceiver;
the next exposes actual480x270 adaptive encoding. Both are corrected in the
fixture before device acceptance. The final sender associates the offered
transceivers and explicitly maintains resolution, then checks real outbound
stats and the receiver's decoded size rather than assuming source size equals
encoded size. The host's observed Chrome is151.0.7922.137, ELF SHA256
`e1029a026f724e75741ea433ee5269e9fbef9bce82adcfeff1f2359e85afdcdf`.
The host-only final receipt is `host-remote-rtc-20261018-d/receipt.json`, SHA256
`8dace7f429c4ee0f4de73d4ced4bfe8b9b7f9394a42b4a40d46bda0cb90241e8`.

An initial Y07 attempt waits for all ICE gathering and hits its8-second fixture
deadline without video. Its failed/restored receipt and logs remain. Standard
Trickle ICE replaces that fixture-only signaling assumption: SDP is immutable,
each candidate list is append-only and capped at64, individual HTTP JSON is
capped at96KiB, and a new nonce invalidates all older messages. This is not a
browser engine/network patch or a weakened media acceptance threshold.

### Fixed Device Artifacts

Only Y07 serial `7G12000010905426` is installed/touched. Landscape MEB receives
identity/health reads only; ARMv7 receives no deployment. The existing unchanged
default-sync runtime/AMR is reused, not the legacy-sync-file opt-in candidate:

- Engine unstripped SHA256:
  `9b0fccdf873146fe60f66d264f7b9b925e1baa8b882c94fd1921930684a413bb`.
- Runtime `pen-m150-9b0fccdf8731-bb23b99d`, manifest
  `777a5604b5041dd7568b4b0d58f98a2a2cb8c4319b2498d365aa27befe2f46a4`.
- Package `miniapp-0gq4jlga/8001779591038450.1_0_0.amr`, SHA256
  `7ab7c3553e3d6a299c72afb3296ad039b40e9f384e1c94c87569db7856ebd6f1`.
- Remote fixture SHA256:
  `d727c6909c611c38b7c4312d2bec378983f7f364daaefed98b8d674cd10cf2ac`.
- Source MP4 SHA256 remains
  `a8620091ae70b20f09b5bec01fe33059814e616625ff0ef0973ff879647b2a88`.

### Four-Direction Results

`y07-host-remote-rtc-four-gpu-20261018-b/receipt.json`, SHA256
`c14402d76d36f8e17e2afd577804ea57b7aa76ed4c36c22e83f9503af5b16fdb`,
binds the current collector/fixture hashes, host identity, real trusted playback
start and four distinct native sessions. Every direction reaches connected on
both ends, decodes1280x720 H.264 plus Opus, exchanges8 messages each way and
retains nonzero decoded audio/active native PCM. Both peers exchange actual
network candidates; they are not local page peers on the pen.

| Direction | First/Final Video Callbacks | Final Decoded Frames | New Dropped Frames | Host Encoded Frames |
| --- | --- | --- | --- | --- |
| native | 19 / 593 | 582 | 0 | 625 |
| rotate90 | 23 / 598 | 598 | 0 | 625 |
| rotate180 | 24 / 615 | 609 | 0 | 670 |
| rotate270 | 0 / 575 | 598 | 9 | 625 |

All four use the official direct-MPP adapter with actual MPP library/node and
continuing native decoded-frame reports, low-delay mode and DMA-BUF output.
The disputed plugin is absent. Live maps restrict Mali to GPU/Weston; browser,
renderer, zygote and other services do not load it. Retained scanout checks
confirm correct letterboxing and RGB `[33,150,243]`. These point-in-time captures
do not prove every physical scanline or absence of intermittent flicker.

Maximum sampled owned PSS+SwapPss is307884KiB; lowest sampled MemAvailable is
200908KiB. Later windows contain reclaim/swap, not evidence of a memory-saving
optimization. This is one functional run with resource-sampling overhead, not
three-repeat matched CPU/GPU performance, instantaneous peak or zero-drop
acceptance. Current remote CPU/VPU and landscape-device coverage remain open;
the earlier same-page CPU RTC result does not substitute for them.

The frozen full host suite passes in
`remote-rtc-trickle-frozen-npm-20261018.log`, SHA256
`05f6ccf55ac6da6316aaaefc0f2f3651b3103f6d3e54d3bc76285ffc9b12c287`.
It includes native ASan/UBSan and the real HTTP candidate/session fixtures.
`npm run check` returns0 with the existing optional cnpm/Node warnings. No
engine, JSAPI, driver or AMR is rebuilt or relabeled for this collector-only
change; the existing verified artifacts retain their original provenance.

Cleanup closes the owned host Chrome/profile/server, removes forwarding and all
three test-app roots, detaches plane75 and closes playback PCMs. MiniApp remains
3037/birth2040343, crash1 and taint0; no owned module remains. Stock WPE/data are
untouched. No paid cloud game or Douyin test is performed. Whole-browser,
long-duration, acoustic, IME-selection/composition and public-release gates
remain separate and unaccepted.

### Independent Remote CPU/VPU Follow-Up

The same9b0f engine, a0e JSAPI, source MP4, remote fixture and collector now
also pass four directions without Mali. New runtime
`pen-cpu-m150-9b0fccdf8731-90a49e17` is assembled from verified current inputs,
using the same official MPP candidate and explicit cached SHM output. Its
manifest SHA256 is
`2a5209db7c9fb8598a5b3b07e62a1d20470cbec03fb53fe69308263e256cf2a2`.
Assembly first rejects an obsolete MPP candidate and then the stale default
platform stage, before creating a runtime. The successful command explicitly
selects the source-matching `platform-system-edges`; no old manifest is edited,
no shared stage is overwritten and no Chromium recompilation is needed.
Runtime/ABI/dependency and package-content checks pass; CPU includes no Mali/KO
or disputed decoder plugin.

Diagnostic package `miniapp-dqxbbmey/8001779591038450.1_0_0.amr` has SHA256
`0653f548e9e2daeb8c08366297e032ee712046319a236aa1d66b2857b3d2cc0a`.
Receipt `y07-host-remote-rtc-four-cpu-20261018-a/receipt.json` has SHA256
`11e48c1a147eadee26b48799874c8a5a72b4df39336952ead0265a76e25dcc87`.
It independently records the real1280x720 host encoder and pen decoder,
H.264/Opus, eight DataChannel messages each way, real MPP nodes/frame progress,
cached SHM output and no Mali mappings. Retained scanout RGB is `[33,150,242]`
with correct letterboxes; no raw NV12-byte/header claim is made for this remote
fixture.

| Direction | First/Final Video Callbacks | Final Decoded Frames | New Dropped Frames |
| --- | --- | --- | --- |
| native | 24 / 618 | 612 | 0 |
| rotate90 | 22 / 637 | 642 | 24 |
| rotate180 | 24 / 612 | 613 | 0 |
| rotate270 | 25 / 629 | 639 | 0 |

Maximum sampled owned PSS+SwapPss is259690KiB; lowest sampled MemAvailable is
323756KiB. The single unpaired CPU/GPU runs are functional evidence, not a
matched memory-efficiency or performance comparison. The24-frame drop window
is retained, not relabeled zero-drop. Four fresh sessions clean up the test
app, host sender, forwarding and plane, with MiniApp3037/birth2040343,
crash1/taint0 unchanged and no owned modules. Landscape remote media, longer
playback, hardware presentation timing and the other remaining gates stay open.
