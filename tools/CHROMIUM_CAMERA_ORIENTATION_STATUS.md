# Camera Orientation Investigation

## Scope

Initial audit, 2026-11-04 (before the 1.0.7 candidate below). Reported on Orange and Y02: a webpage camera preview is horizontally
mirrored. The website is unspecified; still capture has not been checked. No
production pixel transform, sensor control, camera facing mode or capture policy
was changed during that audit. There was no corrected release package at that point.

The Linux delegate publishes validated V4L2 pixels through the ordinary client or
GPU helper. The custom payload packer does not reverse rows or columns. The
delegate also feeds `TakePhoto` from the same payload via `RotateAndBlobify`.
Changing source pixels to fix a preview would therefore also affect stills,
Canvas, WebRTC and website barcode/OCR consumers. The embedder contains no
independent scanner/OCR implementation. A preview-only CSS mirror has not been
established or excluded for the user's website.

## Controlled Comparison

`chromium/tests/fixtures/camera-orientation.html` compares an untransformed video,
a Canvas copy of its paused frame and an explicitly mirrored Canvas control.
Camera access requires a trusted click; duplicate requests are bounded. Page
hide, Stop and a 45-second guard release tracks. Late permission resolution cannot
restart capture. Only dimensions, FPS and facing mode enter its metadata; device
and group identifiers are excluded. The fixture is diagnostic only, not packaged.

Its Node test executes the actual script with mocked DOM/media boundaries. It
checks trust, single ownership, direct versus mirrored drawing, Stop, page hide
and a late grant. It does not prove actual pixels or optical orientation.

## Y02 Evidence

The source-bound 1.0.6 diagnostic package passed runtime/ABI and archive gates.
The first index trial could not identify a visible launch button; no blind touch
was injected. The second trial used the normal MiniApp `frame` entry through CLI,
not index-button acceptance. It reached native presentation, physically clicked
Start and native Allow, received real camera frames, froze the comparison and
obtained a released retained DRM scanout from plane75. No CSS transform was set
on the video. A loopback fixture and private CDP were used, not a public site.

All three 192x144 image rectangles in the retained result are RGB zero. This is
**inconclusive**, not a successful mirror comparison. A separate single-frame
V4L2 sample reports 691,200 luma samples, min0, max46, mean4.47726/255. There is no
usable visible left/right reference. That raw temporary frame was removed.
An illuminated asymmetric/printed target is required for optical verification.

Private evidence under `/srv/wpe-build/chromium-pen/`:

- `diagnostics/camera-orientation-y02-20261104-frame/receipt.json`
- `diagnostics/camera-orientation-y02-20261104-frame/orientation.png`
- `diagnostics/camera-orientation-y02-20261104-frame/orientation-logical.png`
- `logs/camera-orientation-y02-20261104-frame.log`
- Collector: `diagnostics/camera_orientation_20261104.py`

The fixture hash in the receipt binds the exact tested revision. The subsequent
metadata minimization change does not alter drawing; it has only host-script
coverage so far. Source payload regression `test_v4l2_capture_payload.py` passes.

Y02 ordinary 1.0.6, all pre-existing data-file hashes and its initial sleeping
state were restored. Browser/Weston/supervisor exited, the loopback server and
owned forward were removed, and camera G_FMT matches its initial value. The
separate raw-frame check preserves firmware process identities and G_FMT.
Orange is offline and has not been operated on for this investigation; Y07 has
not been operated on. No package has been published.

## Remaining Gates

- Capture an informative Y02 target, compare untransformed preview with the same
  frame and mirrored control, and establish actual optical handedness.
- Obtain the affected webpage or inspect its preview transformation. Do not
  change every camera frame to compensate for one site's selfie styling.
- Check stills and website scan consumers separately before any source-level
  correction, then repeat on Orange when available. Do not infer Y07 behavior.
- Only after a demonstrated repair: bump the application version, rebuild bound
  artifacts, verify the ordinary package and deliver its exact size/SHA256 and
  release notes to the authorized publishing workflow. Existing 1.0.6 is the
  baseline, not a camera-fix release.

## Offline Follow-Up: User Away

The user is not at the devices. Do not request repeated target placement or keep
sampling a dark scene. No additional camera/device session was run in this
follow-up. Checked historical camera screenshots show the lifecycle fixture and
source-use indicator, not a displayed optical target; their frame counters and
checksums cannot recover physical left/right orientation.

`test_camera_orientation_payload.py` extracts the actual `BufferTracker::Prepare`
method's postimage from production patch0290 and applies its real payload headers.
Under ASan/UBSan, asymmetric Y values and UV pairs retain their exact order across
single-plane, one/two-allocation MPLANE, tight/padded stride and nonzero offsets.
Executable horizontal and vertical reflection mutations both fail the comparison.
Chromium span/storage boundaries are explicit host mocks, not a copied packing
algorithm. This rules out reflection in that tested packer, not sensor optics,
GPU presentation or the user's website. The fixture lifecycle test also passes;
both new tests are registered in `scripts/check_repo.sh`. A full new `npm test`
or whole-engine sanitizer build has not been run for these test-only additions.
The tested method is byte-identical to the patched current Chromium build-tree
method, SHA256 `52b18fbe3f666dbc6400c9b865115dbeb60b74531ad39078c9c6e941fb3617ef`.

The inspected GPU NV12 fast path delegates to `libyuv::NV12Copy` with positive
width/height and pitch; the ordinary client receives rotation0/flip_y=false.
Those are source observations, not a new GPU pixel-rendering test. The measured
Y02 source is the rkisp-vir1 selfpath linked to the gc08a8 back sensor. Discovery
currently exposes no facing mode, but that alone does not prove a mirror or
justify guessing a sensor transform. We do not reinterpret this as a front
camera or alter its controls.

**Disposition:** hypotheses remain sensor/optical orientation or site-specific
preview handling. Neither is established. No production repair, new release
version or camera-fix AMR is claimed; publication is stopped pending informative
optical or affected-site evidence. Existing ordinary1.0.6 remains installed and
usable. Work can resume when useful evidence becomes available, without
repeating the already-inconclusive black-frame trial.

## User-Requested Compatibility Candidate: 1.0.7

This supersedes the publication pause above: the user explicitly requested a code
change and update for personal testing while away. Optical calibration is no
longer treated as a precondition for producing that candidate. It remains
unverified, not a newly established root cause or general release approval.

The embedder reads bounded framework JSON using Chromium's JSON reader when
starting only the video-capture utility. Original screen/touch profiles must
exactly match measured Orange or Y02; missing/mismatched fields, Y07 and unknown
profiles keep the original behavior. Browser rotation/viewport are not used as
sensor calibration. Only the discovered fixed-format camera source receives
`pen-camera-stream-mirror-x`; renderer/GPU/network/other utility processes do not.

Production patch0640 additionally requires exact rkisp_v8/selfpath/vir1 identity,
MPLANE, NV12 and the same selected source. It uses libyuv's optimized NV12Mirror
with a separate reusable video buffer before either CPU or GPU client delivery.
The camera mapping is never written. TakePhoto/RotateAndBlobify retain the
original payload; stopping capture returns mirror-buffer capacity. Invalid frames
are dropped, not published with partial or silently uncorrected pixels.

This is intentionally a **stream-level compensation hypothesis**, not a CSS-only
fix. Canvas snapshots, recording, WebRTC and website scan/OCR consumers of that
stream also see the compensation; their real-world results are not validated.
Independent ImageCapture stills are not proactively changed. A website that
already flips its preview can behave differently. Do not describe this as having
no effect on every capture consumer or as a confirmed physical calibration.

Host ASan/UBSan tests cover the actual profile predicate, source/format admission,
actual child-switch routing, pixel order with pinned upstream libyuv, original
buffer immutability, capacity reuse, bounds and conversion failure. Native
delegate regressions add asymmetric mirrored delivery with unchanged raw mapping
and the unscoped-switch negative case. Build/complete-test and package results
will be recorded separately; merely adding these cases is not hardware evidence.

## Built Candidate And Evidence

- Application1.0.7; raw engine SHA256
  `4a2a5b55ce7fde9a6ed303ba52c00145289d8c68b64a4ad2baeb74dfdf8d5ca6`.
- Packaged engine SHA256
  `29be59ca36d1cfb16960d9fe7d4430ecd2e39bd873971ca4ccfcf0debad3f272`.
- Candidate: `/srv/wpe-build/chromium-pen/releases/1.0.7/8001779591038450.1_0_7.amr`.
  Size130667808 bytes; SHA256
  `4135b736cf412dac748e0f6847112dbdb0e8d79d263113156bc345dab1ed566d`.
- `release_note.md` beside it is UTF-8,1221 bytes. Both server size limits pass.
- Frozen engine/source/overlay/GN/dependency/package receipts:
  `/srv/wpe-build/chromium-pen/deliveries/camera-stream-orientation-1.0.7/`.
- Runtime: `/srv/wpe-build/chromium-pen/runtimes/pen-m150-4a2a5b55ce7f-a201d45b2fb06f91`.

The final local2-job/one-link build,66-patch replay plus dependency patches,
12255-node production dependency gate,280-component/288-file source-bound notice
audit, ARM64 ABI/closure/runtime checks and v3 standalone archive gate pass. Two
initial compile failures (unsafe raw access and test memcpy) were fixed with
bounded span access; no warning or gate was disabled. Runtime comparison finds
no removed payload: only the engine and engine notice manifest change, with the
new source-bound license metadata profile added. Drivers, codecs and platform
binaries remain byte-identical to1.0.6.

Y02 executes10 actual ARM64 `CameraStream.*` delegate regressions successfully,
including the new mirror and raw-buffer-preservation cases. V4L2 syscalls are
injected fakes; the test does not open a physical camera, create a browser/plane,
install an app or qualify optical direction/GPU preview. Firmware processes,
boot, modules and taint match before/after; its temporary program/resources are
removed. Receipt:
`/srv/wpe-build/chromium-pen/diagnostics/camera-stream-mirror-1.0.7-y02/receipt.json`.
Orange is offline; no Y07 operations or new real-camera sampling are performed.
Existing ordinary1.0.6 and user data remain untouched by this native-unit batch.

**Publication is blocked by existing release policy, not missing field direction
acceptance.** The public verifier rejects the packaged kernel module for lacking
an accepted corresponding-source release path; development no-sandbox is still
enabled and sandbox acceptance is not declared. The publishing workflow separately
confirms its current public dual-node route cannot admit this package. No marker,
kernel, sandbox or server policy is changed and nothing is uploaded. Keep the
local development candidate for the user's own testing; do not relabel it a
publicly approved release. Detailed blocker:
`deliveries/camera-stream-orientation-1.0.7/public-policy-result.json` under the
same private work root.

### Final Regression Status

The first full npm attempt used system Python and stopped because Pillow was
missing. The existing complete build venv resolved that environment issue. The
next full attempt passed preceding groups but stopped at a historical license
profile test still binding the old updates profile to the current GN file. Its
replacement preserves the historical profile comparison and adds a strict
current camera-profile comparison; all15 profile tests pass. Every remaining,
unchanged command after that group was then run directly from `check_repo.sh`
and exits0, including shell, shared-native sanitizer and standalone checks
(2346 files,0 errors). The new camera tests also pass in that full attempt.

This is cumulative full-suite coverage with a repaired group and a successful
tail, **not** a fresh uninterrupted `npm test` exit0. The failed full-run log is
retained. No runtime gate was relaxed to address the stale test assertion.
Evidence uses `logs/camera-stream-orientation-1.0.7-` under the private work root:
`npm-20261104-venv.log`, `license-profile-tests-fixed-20261104.log` and
`suite-tail-20261104.log`; `deliveries/camera-stream-orientation-1.0.7/suite-tail.json`
binds the exact script, resume boundary and result. `delivery.json` in that same
delivery directory summarizes artifacts, build/source hashes and limitations.
