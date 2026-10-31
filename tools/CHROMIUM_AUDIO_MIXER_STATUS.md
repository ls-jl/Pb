# Native ALSA Single Output

## Root Cause And Implementation

The first SKU firmware routes `default` through speaker hooks, resampling,
RockAA effects, Master Playback Volume softvol and an exclusive hardware PCM.
Chromium's existing output mixer normally uses independent physical streams
when no echo-reference listener is attached. A WebAudio analyser destination
and unmuted remote media element therefore competed for the same PCM. A running
analyser and PCM alone did not prove both output routes were working.

Patch `0240-pen-alsa-single-output.patch` reuses the upstream mixing graph,
resamplers and per-stream volume. The single-output path requires native runtime,
the Audio Service role, ALSA backend, explicit firmware default PCM and requested
`single` mode. It does not create a fake microphone/reference listener. Other
backends and ordinary Chromium retain their previous behavior.

Opening a logical stream defers physical output until playback; all active
tracks share one output, the last track stops/closes it when no actual reference
listener remains, and a physical-open failure reports an error rather than
silently opening independent outputs. The known-compatible 48kHz stereo/960-frame
parameters are retained, rather than changing firmware PCM configuration.

The native supervisor defaults to `--pen-audio-mixer=single` and continues using
`--alsa-output-device=default`. Diagnostic `CHROMIUM_AUDIO_MIXER=upstream`
restores upstream selection; invalid values fail before child launch. This is
not a new user-facing setting or a JSAPI environment-forwarding promise.

## Actual Module Tests

`CHROMIUM_ENGINE=pen_browser CHROMIUM_AUDIO_TESTS=1 JOBS=6 bash
scripts/build_chromium_pen.sh` builds production plus a separate test-only
`services/audio:pen_audio_mixer_tests` target. Production dependency validation
covers 11023 targets and rejects test-support dependencies from Pen Browser.
The AMR builder explicitly rejects the diagnostic test executable.

`audio-mixer-unit-20261015-a` runs all **62** real ARM64 mixer/graph tests on the
pen, including no-capture shared output, listener detach, last-track close,
failed-open/no-independent-retry and real sample summation with separate volumes.
Test binary SHA256 `43765299cfd00c71370a3073ac3856a978a85cb90ecde5f700df95e8dcd4f418`.
Its private directory/libraries are removed, MiniApp identity and kernel taint
are preserved. The 32-state production policy and native supervisor defaults,
rollback/rejection cases run under host ASan/UBSan. This is not full upstream
audio-service ASan coverage or acoustic measurement.

## Integrated First-SKU Evidence

`audio-mixer-rtc-20261015-a` is retained as failed: its audio/volume checks pass,
but the fixture's original 40-second stop expires before the final decoder-scope
check. No receipt is relabeled. Explicit `audio=mix` RTC fixtures now allow a
bounded 90 seconds; ordinary fixtures remain 40 seconds. Early finished streams
are rejected, and the collector requires the actual extended-fixture marker.

`audio-mixer-rtc-20261015-b`, aarch64 X7, native 960x266, MiniApp running:

- Runtime `pen-cpu-m150-1af20c688696-658cdc72`: 77 AArch64 ELFs, ABI/closure and
  no-run.sh launcher gates pass. New AMR SHA256
  `a2a3244d269a5e1eaeb5ac430a6e81430f7292785d481b2675d0b66bc36ddd6b`.
- Actual ALSA service logs single-output selection, 48000/960/stereo parameters
  and two joined streams sharing a PCM. Every sample retains one playback FD
  in the same Audio Service identity, bundled ALSA and firmware RockAA mapping.
  No PcmOpen, mixed-stream-open or Audio Service failure is present.
- Physical system-control-center volume changes `0 -> 30 -> 0`; final controls
  equal the original zero-volume setting. This validates routing/control integration,
  **not a microphone/physical sound-pressure measurement**.
- H.264 received frames advance 15 to 563, MPP reports 120 through 600,
  `low_delay=1 output=shm`; Opus packets 48 to 1852, remote RMS remains active,
  DataChannel passes eight each way, source/decoded RGB error is 1.
- No Mali mappings or GPU payload; minimum MemAvailable 403512KiB. Ready/Home
  1.079s/0.789s. MiniApp 1836/birth1312 survives; app, plane75, forwarding,
  server, children and PCM are released, taint remains zero.

No firmware audio file, WPE store, system swap policy or user data is changed.
No live site, physical capture or cloud-game time is used. New engine source
replays 25 patches; full npm, module, preflight and launcher checks pass.

## Limits

Subsequent exact-build Mali regression is recorded in
`CHROMIUM_GPU_FINAL_REGRESSION_STATUS.md`; CPU MSE evidence is in
`CHROMIUM_CPU_MSE_STATUS.md`. Other SKU, other media orientations and longer
functional/performance matrices remain open. This fixes output contention within
the browser; it is not a system-wide mixer for unrelated applications. The prior
50ms P95 performance gate and release/license/sandbox gates are not promoted.
Chromium remains an independent private test package, not the WPE default.

`audio-mixer-stage-prune-20261015.json` records eight byte/hash-verified generated
asset/library copies removed (1005088788 logical bytes). AMRs, canonical runtime,
unit executable/source, failed evidence and rollback artifacts are retained.
