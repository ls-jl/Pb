# Y02 HEVC Browser Playback

The subsequent [system joint-AV trial](CHROMIUM_Y02_CAPTURE_STATUS.md) extends
the measured test admission separately; it does not expand this playback
receipt into capture or GPU evidence.

## Scope

2026-10-25, based on `724bbc8`. This is measured Y02 native-direction
CPU-graphics/VPU playback, not Mali, capture, encoding, WebRTC, four-direction
media, performance or public-release acceptance. No engine or driver changes
are made. Development diagnostics and the existing no-sandbox exception apply.

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/y02-hevc-20261025-dg`.
Y02 is AArch64 serial `MEA2300009007113`, stock5.10.160,936x280/direction270,
configured `sitronix_ts_spi` with two slots and ranges0..279/0..935. It exposes
RKVDEC/RKJPEGD through `/dev/mpp_service`, but no usable Mali node or registered
native encoder. Idle camera G_FMT and ALSA topology are observations only;
neither camera nor microphone is opened for streaming by this trial.

## Admission And Artifact

The existing session actor admits Y02 only for one isolated HEVC playback round
with physical taps and orderly stop required. It rejects another serial,
GPU/RTC combinations and other workloads. Before each tap it rechecks session,
supervisor executable/birth/state, configured touch name/ranges/slots and zero
active contacts. Native foreground/input authority remains enforced.

Measured touch offsets are now explicit test-oracle fields, independent of ALSA
card numbering. This is not production model-name detection or blanket Y02
capture admission. Tests exercise actual actor refusal rules and tap guard;
they do not simulate successful browser decoding.

The diagnostic app8450 AMR SHA256 is
`95286dc9b129e64705368b4749d3a8b3bad79876508f5faf3923121f8d44436f`.
Its existing GPU-capable runtime uses engine
`8095af39e369fc7b4ba63930bf3d14d570ec0d5431f7b46e89bf68e04c863d6e`,
explicit GPU off, official direct MPP and SHM output. This does not make the
archive a CPU-clean public distribution. Fixture media stays outside the AMR
and is served only by the owned device-loopback HTTP server.

## Observed Results

- Cold ordinary MP4 runs before any WebCodecs query; all60 synthetic320x240,
  10fps Main8 frames present, zero reported drops or backwards/invalid samples.
- MSE reaches EOS at6seconds, likewise60 frames and zero observed ordering
  errors. Both paths identify `PenMppVideoDecoder`, platform=true, actual
  official MPP libraries and an owned `/dev/mpp_service` FD; output is SHM.
- WebCodecs returns all12 expected frames with exact timestamps/dimensions,
  independently checked luma and three chroma patches. Main10 and HEVC encoding
  remain unsupported. This does not claim every optical scanout is verified.
- Source/fixture hashes are checked again after the trial. Independent host
  replay repeats WebCodecs, final-frame chroma and presentation-order checks.

`y02-browser/receipt.json` SHA256:
`43ec430690fca2a6a2e6e98e808ff78dedda8f47d50b09fc4f8987dc8fad8047`.
The receipt's generic lifecycle outcome is narrower than its separate
`hevc_checks`; retain both rather than interpreting PID readiness as playback.

## Cleanup And Remaining Work

Registered Home exits `host_stop/143/orderly` in0.521seconds. App8450, owned
browser/fixture processes, forwarding and browser plane are removed. MiniApp216
and its birth89, boot ID and kernel taint0 remain unchanged. The explicit short
power-key helper restores the original asleep state and is removed. WPE8449,
foreign applications, modules and real user data are untouched.

Sealed-AMR-identical expanded staging is pruned, retaining the AMR, fixture,
receipts and failure evidence. Current-Mali and second-SKU media scopes remain
separate; no absent GPU is made available by this CPU/VPU result.

The complete `npm test` exits0 with `check_repo: all checks passed`, including
the new real-actor refusal/tap tests and existing native ASan/UBSan checks.
Existing explicitly skipped cases remain skipped; this is not a sanitized
whole-engine run. `npm run check` exits0 with the existing optional `cnpm`
recommendation. `npm-test.log`, `npm-check.log`, `replay.json`, `sleep.json` and
`prune-package.json` retain the respective outcomes. No new engine build is
claimed: this observer-only batch packages the previously verified runtime.
