# Native Microphone Route Ownership

2026-10-19 continuation of [the audio capture prototype](CHROMIUM_CAPTURE_AUDIO_STATUS.md).
Ordinary packages continue to deny local capture pending the remaining device,
permission, security and release gates. The private audio diagnostic now uses a
native route owner rather than the test harness setting an ALSA mixer.

## Implementation

`chromium/shared/pen-capture-route.h` is shared by the browser owner and native
supervisor. It uses the standard Linux ALSA control ioctl ABI; it neither shells
out to firmware `amixer` nor copies vendor implementation code. No volume,
speaker, gain or system-swap control is modified.

The first supported hardware profile is the measured RK817/PDM topology. The
explicit input endpoint must match `/proc/asound/pcm`; mixer metadata must prove
one readable/writable enumerated `Capture MIC Path`, including distinct `MIC OFF`
and `Main Mic` values. Numbers are derived/validated rather than inferred from a
device model. Other sound-card topologies are not silently assigned this route.

### Normal Lifetime

1. The native permission gate reserves a bounded pending stream. After consent,
   a worker acquires an exclusive browser-route file lock, checks all capture
   PCMs on that card are closed and requires the initial route to be MIC OFF.
2. An atomic, fsync-backed mode0600 journal records session/generation, verified
   control/device identity and old/new enum values **before** the hardware write.
   Fresh MiniApp foreground evidence is checked again immediately before write.
3. After IO, the UI thread rechecks the document, grant, foreground and pending
   lease. Only then is the device response delivered to Chromium. A cancelled
   request cannot open a PCM using the late reply.
4. MediaStreamUI owns a route ticket. Its stop/destruction posts release onto
   the same worker sequence. The route is restored only after the last ticket
   and every capture PCM are closed; a bounded foreground sampler also retries
   delayed closure. No synchronous hardware IO is added to the UI thread.
5. A changed external route or active foreign recorder prevents restoration;
   failure retains its journal rather than overwriting external state.

The file lock coordinates browser owners, not arbitrary firmware recorders.
PCM checks and mixer writes cannot form a kernel-atomic transaction with an
uncooperative external application. Do not claim race-free global audio policy
or multi-application routing until the system supplies such an arbiter.

### Process Loss

The journal and lock descriptors are close-on-exec. If the browser dies, closing
its process group releases the lock. Before declaring supervisor cleanup done,
the same native implementation validates the current session/generation,
private file permissions, exact journal size, control node/enum identity and
closed PCM state, then conditionally restores the owned route. Unknown or busy
state is an explicit cleanup failure93, not successful shutdown or GPU fallback.
Old/malformed journals are never adopted as permission to control a new device.

## Verification Boundaries

Production ownership helpers are tested under ASan/UBSan: competing owners,
four-reference bound, PCM still open, revocation during journal publication,
abrupt owner loss, stale generation, changed node identity, external route,
failed restore, symlink, wrong permissions and canonical device parsing.
The selected production adapter is also instantiated by the actual supervisor.

The real-device harness performs only mixer reads. It checks Deny leaves MIC
OFF; consent creates a real AudioService-owned stream; native Stop and control
center end the track, close PCM and restore MIC OFF; owned AudioService failure
does not leak routing; Home cleans a final active stream. It does not save or
transmit raw microphone samples. Test results and artifact hashes are recorded
below only after successful physical execution.

## Actual MEB Results

Both runs passed on the independently identified aarch64 dictionary pen, with
MiniApp2752/birth5863221 preserved. Four native grants in each run yielded real
48000Hz/two-channel AudioService input and nonzero statistics. No fake device,
raw recording, external mixer setter, GPU module or cloud-game session was used.

| Check | Observed result |
| --- | --- |
| Native Deny | Route remained MIC OFF; no capture |
| Native Stop | Track ended, PCM closed, route OFF, journal absent |
| Physical control center | Foreground loss stopped track/PCM and restored OFF |
| Owned AudioService SIGKILL | Birth/executable/type checked; track ended and route restored |
| New capture after service loss | Replacement AudioService produced input again |
| Home with live capture | Orderly exit143; all resources released in0.693s |
| Browser SIGKILL with live PCM | Journal verified mode0600/80bytes before kill |
| Supervisor crash recovery | Exit137; native cleanup cleared journal/route in1.444s |

The second run explicitly does **not** claim orderly Home/storage flushing: its
receipt records crash137 and `browser_loss_cleanup_seconds`. The normal run
separately proves the ordered Home path. Source freshness and consent were not
bypassed for either case. Single-sample ready times1.149/1.127s are not a
performance comparison. These short runs do not establish long-session audio
quality, mono/AEC or second-SKU acceptance.

Independent post-reads confirm both capture PCMs closed, MIC OFF, unchanged
Master0, firmware CaptureFrame2729/rkaiq424 intact and kernel taint0. The test
app/fixture, browser/Weston/supervisor, owned planes and forwarding were removed;
only the pre-existing tcp19317 forward remains. WPE/default data and the Xiaomi6
phone were untouched.

### Private Evidence And Reproduction

All paths below are relative to `/srv/wpe-build/chromium-pen/` unless absolute.
Receipts and device logs stay private; only their fingerprints are committed.

- Runtime: `runtimes/pen-cpu-m150-8ab13fcee088-ade78f67`, manifest SHA256
  `b8305581b2d7b9bd534eb8cfc6332a57f730ffe5dd3ac5bef47f93e8ce914971`.
- Packaged engine SHA256:
  `ee040a06d591fe7f722b84311b6c7f46fccdae208758ec030e264ae7e16dd13a`.
- Supervisor SHA256:
  `c1df668f83519c24def5dcaa6644f53927b811a9e248617abf38ad3b3cbd396a`.
- AMR: `packages/miniapp-4tqdh56j/8001779591038450.1_0_0.amr`, SHA256
  `be617b3641691a9c10213ff00ae037afc0de6370e075442c73907fb95773f67b`.
- Native route source SHA256:
  `abba86ef9663d0a9ffda06f8af9837f83dc74a236d3cc6f56c00a252207b4fe0`.
- Normal receipt: `diagnostics/capture-route-native-20261019/receipt.json`, SHA256
  `ef0f886cfedd73c4bb445e761515990fbbe7b6359ba83849404e870f1772379c`.
- Browser-loss receipt: `diagnostics/capture-route-browser-loss-20261019/receipt.json`,
  SHA256 `41d714a9cb8c665baa49e274cb7a1a16a36280abcc3c54fc40f809b58a1a64fe`.
- Full test log: `logs/capture-route-npm-verified-20261019.log`, SHA256
  `f298026405b46e844045676c07c47284786eed1c4683cc00732393fad50f2d25`.

Use the existing `miniapp_session_trial.py` with the explicit MEB serial,
`--touch-actions --capture-audio-actions`, fixture directory and one round.
The normal path requires `--require-orderly-stop`. The intentional fault path
instead requires `--capture-audio-browser-loss`; combining them is rejected.
The same AMR is used for both; the harness's mixer operations are read-only.

The local six-job ARM64 build,29-patch/overlay replay,11026-target dependency
gate,77-ELF ABI/closure checks, `npm test` and `npm run check` passed. Subsequent
fault-controller tests reject wrong session, process type, PID birth/executable,
closed PCM or invalid journal before sending a signal. Portable numeric parsing
supports the supervisor's older Buildroot standard library without weakening
Chromium's buffer checks. Earlier failed compiler/assembly attempts are retained
as logs/staging; their binaries are not presented as this tested candidate.

CRC/size/SHA-verified duplicate generated AMR asset copies reclaimed2918766204
bytes. Original AMRs, receipts, canonical runtimes, SDK, source and rollback
artifacts were preserved; the cleanup receipt is
`diagnostics/capture-route-staging-cleanup-20261019.json`.

## Remaining Work

The subsequent [combined-capture milestone](CHROMIUM_CAPTURE_AV_STATUS.md)
adds the measured Y07 PDM link identity and actual per-device audio/video lease
closure. It records Y07 native-portrait joint capture and independent-stop
results; the historical MEB-only verification above is preserved unchanged.

Automatic endpoint selection, additional ALSA topologies, constrained mono,
signal quality/AEC, long capture sessions, Y07, camera MPLANE, MediaRecorder,
WebRTC sending, codec/driver/public-release and full browser acceptance remain
open. This change does not enable ordinary capture globally or alter the WPE
rollback package or user data. The current development no-sandbox exception
also remains; separating privileged operations and passing release safety and
licensing checks are still required before public delivery.
