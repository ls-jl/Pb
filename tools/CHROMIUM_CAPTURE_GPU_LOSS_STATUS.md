# Real-Capture GPU Loss: H264 Encoder Fallback

2026-10-24. This batch adds and executes a failure regression, not an encoder
repair. The current52-patch browser recovers Mali presentation and MPP decoding
after one GPU-service loss, but its real-camera RTC **sender permanently falls
back to OpenH264 in the observed window**. The complete adaptation goal remains
active; receiving-only recovery does not certify sending-side recovery.

Follow-up: the [bounded encoder recovery repair](CHROMIUM_RTC_ENCODER_RECOVERY_STATUS.md)
passes the same frozen fault case on Y07. This document preserves the original
negative baseline and its evidence; it is not relabelled as a passing build.

## Explicit Diagnostic

`miniapp_session_trial.py --capture-rtc-gpu-loss-actions` requires measured Y07,
system-source capture, scoped GPU, native H264 encoding, fresh8450 and orderly
cleanup. It refuses other devices/backends, overlapping soak, native diagnostic
programs and host-authority instrumentation before device mutation.

The existing finite capture matrix is retained. Its final H264 RTC case enables
a separate60s emergency source guard; ordinary20s and soak deadlines stay intact.
Only this explicit case records the document/peer/offer/track identities and
permits one additional bounded DataChannel heartbeat. Media stays in RAM;
no captured audio/video file, external upload or cloud-game time is used.

The real fault controller verifies supervisor identity, Browser parent/session,
separate Browser process group, GPU child/birth/executable, scoped mappings and
disabled core dumps. It calls `Browser.crashGpuProcess` once, never a kernel,
module or system process operation. Proc/loader checks take time, so the media
baseline is refreshed immediately before that request. Its return is **not** a
recovery event: a new PNRS presentation epoch observed by MiniApp and an actually
different owned GPU must precede post-fault progress/heartbeat evaluation.

Tests execute the actual collector/owner/continuity functions with mocked
CDP/proc/clock boundaries. They cover newline-preserving RPC, PID/birth/group
mismatch, unobserved/delayed presentation, cached pre-fault counters, transport
rebuild, stalls, software fallback and explicit finite fixture configuration.
These are host boundary tests, not a fully sanitized Chromium or GPU driver.

## Unchanged Artifact And Actual Failure

Reused diagnostic AMR SHA256:
`1d4b565c3cb31d29c497a564d8716db90852ee177e67fcbabf458f91a6c681ef`.
Raw engine:
`d419397ba1bbd2a23bc5054207d693aa10c89715fc2e987259c87ab82469c4ee`.
The qualified r3 platform, JSAPI, licensed Mali, official MPP libraries,
normal memory/JIT/isolation/refresh policies and native supervisor are unchanged.
The updated test fixture is hash-verified over loopback, not packaged as UI.

Only AArch64 Y07 receives installs/input/faults. Orange is observed read-only;
its foreign camera/PenChat state is neither killed nor considered quiescent.

| Observation | Before | After |
| --- | --- | --- |
| Browser / supervisor |1860 /1825|unchanged|
| GPU |1911|4027, different birth|
| Actual MiniApp renderer record |GPU, epoch1|GPU, epoch2, sequence3|
| H264 encoder |PenMppVideoEncoder|OpenH264|
| `powerEfficientEncoder` |true|false|
| H264 decoder |PenMppVideoDecoder|PenMppVideoDecoder on new GPU|
| Encoded / RTP-decoded counters |99 /99|169 /165|
| Decoded video callbacks |99|166|
| Decoded audio samples |479232|832512|
| DataChannel sent/received/echoed |8/8/8|9/9/9|

Both capture tracks remain live, the connection remains connected and the
document, one peer pair/offer and source/remote track IDs remain unchanged.
Counters are sequential samples, not synchronized conservation or FPS. No page
reload or replacement PeerConnection is used to hide the failure.

Native logs identify `kEncoderMojoConnectionError` (code9, Mojo disconnected).
The current `RTCVideoEncoder::Impl::NotifyErrorStatus()` resets VEA and invokes
software fallback unconditionally. New GPU4027 initializes MPP decoding and
the existing decoder repair logs ready; it never logs MPP encoder initialization.
Thus this is not total WebRTC loss, a GPU-profile CPU switch, or proof of a
broken physical camera. It is a real unresolved hardware-encoder recovery gap.

## Preserved Development Failures

Private diagnostic prefixes `capture-rtc-gpu-loss-y07-20261024-*` are distinct:

- `aj1`: refused before injecting a fault because the new observer compared a
  newline-preserving RPC response literally; `crash_requests=0`.
- `ak1`: refused before injection because the initial test model incorrectly
  equated Browser and supervisor groups. Production `spawn()` gives top-level
  children separate groups; the corrected guard binds Browser to supervisor and
  GPU to Browser. `crash_requests=0`.
- `al1`: one actual fault, but its first post-request read was cached pre-fault
  data and preceded the heartbeat echo. This is an observer failure, not hardware
  recovery acceptance. The controller now waits for new presentation/identity
  and compares against fresh counters.
- `am1`: actual final-source negative result above. Recovery must not pass by
  accepting OpenH264, stale counters or a new page/track.

Original observer files are retained with hashes matching the first three
receipts. No unchanged failure is repeatedly installed or relabelled success.

## Evidence, Cleanup And Next Repair

Private root: `/srv/wpe-build/chromium-pen/diagnostics/`.

| Receipt | SHA256 |
| --- | --- |
|`capture-rtc-gpu-loss-y07-20261024-am1/receipt.json`|`38d60ac1df963adeb6b43be0f283d878704d8847f343faad02e7ff19f0edc60e`|
|`capture-rtc-gpu-loss-after-20261024-am.json`|`917e4a40fb0a275dc44ea777bf1e8442c80c195dae94142a2aa99d5dae67fa85`|
|`capture-rtc-gpu-loss-replay-20261024-am.json`|`df521085f3e1e4fd99cade879ce42ffa946bae24a1c64edec840f226a5aeaefa`|

Independent replay verifies all sealed runtime payloads, collector/fixture
hashes, both native renderer packets, real process changes, unchanged transport,
software encoding/native decoding and live cleanup. Fresh final-source full
`npm test` passes, including the new five host test methods and existing native
ASan/UBSan. Its log SHA256 is
`3d46797f404703686177595b669633abad8aa3ba7392d34aeebffd1e6a3cd8ff`.
Earlier full-suite runs span observer edits and are not substituted for this
frozen run. `npm run check` exits0 with the existing optional cnpm advisory.

Owned processes/fixtures/8450/data/forwards are absent, PDM closed/MIC OFF,
source format and playback volume exact, GPU suspended/utilisation0. Both boots,
MiniApp identities, cfg, modules, taint0 and WPE8449 hashes remain; no new
recognized kernel/GPU fault. Existing deleted bridge mappings are not forcibly
unmapped. No new runtime/expanded AMR stage or engine build is created; sealed
archives, source/SDK/rollback and failed evidence remain intact.

Next repair must be bounded to an already-active actual Pen MPP H264 encoder
and Mojo disconnect. Obtain fresh GPU factories on their required sequence,
isolate old input/output callbacks and mappings, preserve synchronous waiters,
drop rather than accumulate input during recovery, restore current config/rates
and resume with a keyframe. Timeout/unsupported/repeated failure must retain
ordinary upstream fallback. Keep generic codecs and GPU rendering policy intact.
The same frozen fault fixture must then show native encoding on the new GPU,
with unchanged peers/tracks; normal record/WebCodecs/RTC and Home need regression.
