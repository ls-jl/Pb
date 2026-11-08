# Native ALSA Single Output

## 2026-11-09 Orange RockAA Compatibility Correction

The explicitly authorized installed-old-version reproduction confirms silent
WebAudio and HTML WAV output, despite nonzero webpage source RMS, the real
AudioService owning the physical PCM, advancing hardware pointers, and successful
ALSA writes. The user confirms the webpage test tone is inaudible. Negotiation,
an active analyser, and successful silence-only probes do **not** certify sound.

A bounded synthetic native comparison keeps the same default PCM, stereo S16LE,
48kHz, 1920/480 buffer/period, route hooks and firmware Master control. It reads
only its own synthetic hardware mapping, retaining peak/RMS/nonzero statistics,
not audio. Firmware ALSA 1.2.4 produces nonzero samples on both channels; bundled
ALSA 1.2.8 produces all-zero hardware samples in repeated windows. One comparison
segment is physically audible according to the user. A diagnostic removing only
the rate converter stays silent; removing only RockAA restores nonzero samples.
The effective chains are checked with `snd_pcm_dump`, not inferred from config
filenames. This isolates the incompatible bundled-ALSA/firmware-RockAA combination;
it does not identify the exact vendor ABI or claim every upstream 1.2.8 build is
defective. Cross-process DMA memory reads are rejected by the kernel and are not
reported as zero samples.

Patch0660 and the native supervisor select `--pen-audio-library=firmware` only for
the native default-ALSA AudioService. Its fresh exec preloads the fixed platform
path `/usr/lib/libasound.so.2`, matching the firmware PCM plugin implementation.
Browser, Renderer, GPU, network, storage and Weston library environments remain
unchanged. The AudioService verifies the actual `snd_pcm_open` provider; missing,
mixed/bundled or unidentified binding fails explicitly instead of silently
continuing. The child sandbox type is not relaxed; a preloaded zygote cannot
supply this process. No system library/configuration is copied into the package,
modified or redistributed. This is an explicit platform-audio dependency, not
an external renderer/runtime fallback.

Actual patched utility launcher methods pass 64 environment/zygote cases under
ASan/UBSan. The real patched factory accepts the matching provider and rejects
bundled/missing/null providers. Existing factory coverage retains 8,640 cases;
the focused real supervisor startup test checks the propagated library choice.
Audio route collectors require the selected provider and reject mixed mappings;
legacy bundled-mode fixtures remain explicitly separate. No full release test
matrix is claimed by these source tests.

The first integrated attempt is rejected: the launcher delegate snapshots its
command line **before** BrowserChildProcessHost appends embedder switches. Its
loader gate did not see the policy, and the child correctly failed the actual
provider check. The corrected gate reads immutable platform policy from the
Browser, while retaining the child type/subtype checks. The regression exercises
this real ordering with no policy switches present in the child snapshot. The
failed first AMR is retired, never relabeled as a working audio artifact.

The corrected ARM64 rebuild succeeds with engine SHA256
`90e8a18214cc9b4ace957512c795380cf25c8da2e103d529e61dcd705117eb0d`.
Patch replay, production dependencies, runtime ABI/closure, licensing and
content-bound ordinary development-package checks pass. Orange browser/acoustic
verification is recorded separately after installation; Y02/Y07 are not tested
as part of this correction.

The corrected ordinary AMR SHA256 is
`84426e15d2b2b2fd1dd7b7bd83b5cd602ad36a8d8fffb7b9529b5aef56ed0e40`.
It installs on Orange without changing prelaunch app-data hashes. Physical
launcher/toolbar touch, presentation and Home cleanup pass. WebAudio and HTML WAV
retain the same real AudioService and advancing playback PCM. Its maps contain
firmware ALSA/RockAA/Speex; non-audio Chromium processes retain bundled ALSA.
No provider-binding/open error remains in either bounded audio window.

A read-only `pidfd_getfd` duplicate of the owned playback file allows inspecting
the actual browser's synthetic DMA mapping without changing ALSA state. Both
channels are nonzero: two snapshots report peak2797..2821 and RMS1974..1997 over
1920 samples/channel. The descriptor and mapping are immediately released;
only statistics are retained. This is actual browser output data, not the native
component probe or a microphone/acoustic measurement. Final user audibility
confirmation remains pending.

Only the synthetic test tab is closed; all11 original logical tabs, ordering,
titles and active selection match the initial snapshot. Home leaves no owned
browser/Weston/supervisor, the PCM closes, its hook restores OFF, and the owned
overlay plane has no CRTC/framebuffer. No test writes system volume. Temporary
tools/server are removed/stopped. The old-version GPU reproduction sets the
out-of-tree-module taint bit4096; it is not misreported as unchanged from0.
The corrected package's trials retain their starting taint and module set.

Separate unresolved device gate: this dev g29 package rejects Orange with
`heap-unmeasured-board`, so these corrected-package audio windows use CPU.
Do not count this as Orange GPU acceptance or bypass the board/source gate.

## 2026-11-02 Orange Silent Web Audio

The user reports normal sound outside Chromium. A targeted Orange inspection
finds nonzero Master values `79/79`, an idle/closed playback PCM and no running
browser. An idle `Playback Path=OFF` is not itself a defect: the firmware default
PCM's hooks enable and restore the route around each output session.

Both firmware ALSA `1.2.4` and bundled ALSA `1.2.8` pass public-API
`snd_pcm_set_params` negotiation at stereo/48kHz/40ms. The finite synthetic
playback probe also writes and drains 48,000 stereo frames with each library:
buffer1920, period480, zero recovery/errors. Master stays `79/79`, PCM closes,
route returns to OFF, and the owned temporary device tools/logs are removed.
An additional silence-only route comparison reads Playback Path3 during
prepared/playback and0 after close with **both** libraries; it does not show a
library-dependent hardware output-port mismatch.
No microphone, system file, audio service, driver or other pen is changed.
Physical audibility and webpage acceptance are separate, still pending.

Two actual-source defects are reproduced independently:

- The Linux audio factory tries an existing Pulse server before honoring the
  embedder's explicit firmware ALSA output. Patch0570 limits an ALSA selection
  override to the production Linux/ALSA target, native runtime, AudioService
  subtype and `--alsa-output-device=default`. Disabled-audio precedence, other
  embedders/backends and the single/upstream mixer A/B choice remain intact.
  Pulse uses `PA_CONTEXT_NOAUTOSPAWN`; do not claim Chromium spawned a daemon.
- A first physical-open failure can change the resampler to `AUDIO_FAKE` and
  report successful playback. Later streams retain fake output even after the
  exclusive device is available. Patch0580 rejects that fallback for the same
  explicit native ALSA backend/profile and preserves the physical configuration for a later
  client Open. This alone is not an automatic retry of an existing webpage
  stream; patch0590 supplies the separately tested mixer recovery below.

Patch0590 keeps one cancellable retry task in the single-output mixer. It
allows four delayed attempts at50/150/450/900ms (five physical attempts total,
nominal exhaustion1.55s plus device-opening time). Joining sources never add
timers or independent PCM streams. Successful opening resets the retry budget;
stopping the final source, device change, close and destruction revoke pending
work. Exhaustion reports a terminal error instead of silently playing fake
audio. The code does not stop system players or seize an occupied PCM.
Release-mode synchronous error callbacks are protected by weak track identity
and source generation; existing debug reentrancy assertions remain intact.

`test_audio_backend_factory.py` runs the pinned real factory with instrumented
external initialization/constructors: 8,640 control/patched ASan/UBSan cases.
`test_audio_output_physical.py` executes actual OpenStream/Reinitialize bodies:
50 control and 50 patched cases, covering failed-open recovery, existing live
proxies, explicit fake inputs and non-native fallback. The actual mixer-method
fixture adds21 checked cases, two expected debug assertion deaths and24 release
callback cases under ASan/UBSan. All three modified production translation
units compile for ARM64 with the pinned GN configuration. These tests do not prove
Orange's observed webpage failure was either path. Do not replace firmware
libraries, force unmute, change volume or mark device acceptance on that basis.

The historical integrated mixer validator intentionally retains its original
zero-volume start and no-transient-failure requirements. It must not be reused
or weakened to certify an Orange recovery trial starting at79/79. A fresh
phase-aware recovery/acoustic acceptance remains pending the new version.

The complete engine rebuild subsequently succeeds with61 replay-verified
production patches and the production dependency gate. This is a host build,
not an installed AMR or Orange webpage/acoustic pass. The three-device rollout
remains held until the new version is otherwise ready, as requested.

## 2026-11-01 Startup Failure Review

Patch `0540-report-alsa-output-start-failures.patch` fixes a separate silent
failure in the actual ALSA output stream: `Start()` did not notify its client
when `PcmDrop` or `PcmPrepare` failed, or when the stream was already terminal.
The callback was also registered after silent pre-roll, losing a pre-roll
write error. Registering before PCM access and reporting startup failures
prevents an apparently started stream from silently waiting forever. Failed
pre-roll no longer starts the data callback chain. Stop preserves a terminal
error state, including synchronous OnError-to-Stop reentry. This is error propagation,
not an automatic retry of inaccessible hardware or a system-wide audio mixer.

`test_alsa_output_start.py` extracts the pinned real Start/Stop/WritePacket/error
methods, reproduces the old missing callback, and runs twelve patched cases under ASan/UBSan:
drop/prepare errors, terminal restart, pre-roll, reentrant Stop and successful
pause/resume, including recovered EPIPE and tolerated EAGAIN. PCM and scheduling boundaries are
instrumented; this does not prove acoustic output. Existing single-output policy,
WebRTC decoder-clock/context ownership and native supervisor tests also pass.

The diagnostic-only shell launcher now requests firmware `default`, 960 frames
and (Pen Browser only) the single-output mixer, matching native supervision.
`test_run_audio_launch.py` executes the real shell argument construction for
both engines, buffer overrides, rejection and controlled restart. Production
still launches through the native supervisor, never this shell script.

Rebuilt AArch64 engine SHA256:
`8d7bad0fc3853a6f5da8ad352c8140a3f6d881ffdd695271642af49209d84e28`.
All 56 engine patches and pinned dependency patches replay; ABI is within
GLIBC 2.36 / GLIBCXX 3.4.29. Y02 and Y07 inspection found no running browser,
no inherited ALSA config-path override, and unchanged nonzero firmware volume
values (79/79 and 100/100). No device installation, PCM playback, volume/mute
write or acoustic acceptance was performed during this review.

The final bounded development AMR is
`/srv/wpe-build/chromium-pen/packages/audio-final-20261101/miniapp-v0_yilks/8001779591038450.1_0_0.amr`,
SHA256 `9ebd3e2a0109f9b65e98276bba48f557122900a141bf5f00999e165e6ef284df`.
Its current-source launch contract, archive payloads and 88 runtime ELFs pass
verification; it has not been installed. Intermediate review AMRs are not the
final candidate. Existing sandbox, hardware and public-release gates remain.
The complete `npm test` run finishes with `check_repo: all checks passed`;
environment-dependent skipped cases remain skipped, not hardware acceptance.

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
