# Capture Authority Sampling And Recovery

2026-10-19 follow-up to [browser camera](CHROMIUM_CAMERA_BROWSER_STATUS.md) and
[microphone routing](CHROMIUM_CAPTURE_ROUTE_STATUS.md). This is still private,
bounded capture acceptance on MEB, not completion of the full browser goal or
permission to publish a release. WPE8449, user data and phones are untouched.

## Problem And Evidence

The earlier audio-recovery run granted native consent, then lost host authority
before opening the replacement PCM. Its failed receipt remains at
`/srv/wpe-build/chromium-pen/diagnostics/camera-batch-audio-regression-20261019`.
Two instrumented baseline repetitions subsequently passed; that does not erase
the intermittent failure or retrospectively prove its complete cause.

The source had two definite scheduling dependencies:

- Host-file reads ran behind ALSA route polling/acquisition/release on one
  sequence, despite having a500ms observation deadline.
- A read became usable only after an asynchronous UI reply. A current file
  could coexist with an expired UI-owned copy while that reply was delayed.

An independent native observer now records file authority, monotonic and wall
time, original observation time, raw scene/gate and read duration. It never
grants capture, changes framework state or reads camera/audio payloads. Raw
metadata and permission reads are separate, non-atomic reads; `valid=1` is
not a grant. Default runs do not start it. The explicit test flag is
`--capture-host-diagnostics`, with a120-second native deadline and executable/
PID-birth-checked cleanup.

### Do Not Repeat The Expired-Copy Error

An intermediate implementation preserved revocations but also inferred one
when the **previous cached** observation had aged out, even if the newly read
file was valid. Camera regression caught this: log sequence97/revocations2
had `allowed=1`, observation age308883us and sample age73174us, yet cancelled
the fresh prompt. The independent probe continued observing CLEAR.

Preserve `diagnostics/camera-sampler-epoch-20261019` as a failed intermediate
case. Its engine hash begins94bcfb7bbd44; do not promote that AMR or count its
three passing audio runs as final-version camera acceptance.

## Final Implementation

- `CaptureHostCache` is the production, mutex-protected snapshot, maintained
  only in `chromium/embedder/` and staged by its explicit overlay mapping.
- One background sequence samples per browser window, at most one read in
  flight,100ms after completion. It publishes directly to the snapshot, with
  no UI reply and no file IO on the UI thread. ALSA remains on its own serial
  owner sequence; route polls are independently coalesced.
- The original `observed_us` is retained. Neither receipt nor completion time
  rejuvenates it. Every admission still checks the original500ms deadline,
  current WebContents visibility, document/origin/policy and native activation.
- An **actually denied read** after an allowed one advances a revocation
  counter. BLOCKED followed by CLEAR cannot hide from a delayed UI consumer
  or resurrect old grants. Repeated denied samples do not repeatedly advance
  it. An expired previous copy followed by a current valid read does not
  manufacture a historical BLOCKED event.
- Admission and the UI timer consume that counter before granting or keeping
  capture. Revocation detaches tracks/pending prompts using the existing
  owner. Destruction cancels the cache; a late read cannot publish, call a
  destroyed window or enter another session.
- The obsolete UI-result callback and its sample generation bookkeeping are
  removed. Weak document/stream ownership and session-bound file validation
  remain. Ordinary packages still deny capture pending broader capability
  acceptance; no camera reconfiguration or combined AV mode is introduced.

## Tests And Artifacts

ASan/UBSan runs the actual production cache, private-file admission and stream
ledger: delayed consumers, concurrent reads, no stale timestamp rejuvenation,
BLOCKED/CLEAR history, duplicate denial, cancellation and late completion.
The native probe itself is tested with actual private files and actual expiry,
plus executable/birth/foreign-PID cleanup checks. These are not a whole-Chromium
sanitizer build. Full `npm test`, overlay/32-patch replay and the11026-target
production dependency gate pass;77 runtime ELF files and JSAPI pass ARM64/ABI/
dependency checks. Diagnostic executables are not packaged.

Final engine SHA256:
`6c7c38c0ed1739300852360a9a92e239b18f3ca830673a84179e163edc8f8a06`.
Runtime: `/srv/wpe-build/chromium-pen/runtimes/pen-cpu-m150-6c7c38c0ed17-867f3f68`.
The manifest records actual dirty-build inputs; do not edit it to pretend a
later source commit was the build base.

Private AMRs under `/srv/wpe-build/chromium-pen/packages/`:

- Camera: `miniapp-451nak8i/8001779591038450.1_0_0.amr`, SHA256
  `2df1fca828697064548db304b41611d5f010d6c12d4b12cd4c5eb25b7f8836ff`.
- Audio: `miniapp-buu8r2px/8001779591038450.1_0_0.amr`, SHA256
  `ea9d0cb85cce2636b8b245178ca0fe52369f21e9edfbe9f827054394e383417b`.

The final paired suite uses six fresh8450 installations, alternating three
camera and three audio runs, with the same final engine. Its authoritative
aggregate is `diagnostics/capture-authority-final-6x-20261019.json` under
`/srv/wpe-build/chromium-pen/`; per-case receipts/logs and independent observer
logs are adjacent. Count acceptance only when that aggregate and every case
explicitly report success and restoration.

The final aggregate reports `accepted=true`: all six cases exit0, capture
accepted and restoration verified. Aggregate SHA256 is
`c43e772467b7bcf32887f9a5f2554f9bc2860ab5518298f0509ca873428335c1`.
The runtime manifest SHA256 is
`abffad2cd05ff348fde37794ea98291a1465efb4c80261d6537b150250baa06b`.

Each camera case verifies actual960x720 frames, Deny, no-gesture refusal,
native Stop, control-center revocation, owned capture-service loss, fresh
authorization/reopening and Home. Audio cases verify actual48kHz stereo
callbacks and the corresponding AudioService/PCM/route lifecycle. No image or
audio samples are saved/transmitted. Home cleanup spans0.529--0.743s; UI ready
spans1.133--1.166s. These are bounded trial timings, not a sustained performance
benchmark or proof that every source of intermittent refusal is eliminated.

Independent final audit preserves MiniApp2752, CaptureFrame2729 and rkaiq424;
taint/crash counters remain0, capture PCMs closed, mic route MIC OFF and Master
0,0. No test browser/Weston/supervisor/observer/server or8450 package remains;
only the pre-existing19317 forwarding remains. Final full-suite log is
`logs/capture-authority-final-npm-20261019.log`, SHA256
`c02046b12d012f2a63c257a38eccbb9536c3b1ceb39c581e87809a707fb6deb7`.

## Scope Still Open

Do not infer second-SKU, long stress, whole-browser scheduling-fault or public
security acceptance from these bounded first-SKU tests. General camera
selection/constraints, simultaneous AV, reconfiguration/crash journaling,
OOPIF camera, color/orientation, recording/WebRTC sending, actual H.264/H.265
encode/decode and matched GPU/kernel/licensing/sandbox gates remain separate.
The complete adaptation goal stays active. Failed receipts are not deleted;
only byte-verified duplicate package staging copies are removed to retain
build space, preserving their AMRs, manifests, logs and source/SDK trees.
