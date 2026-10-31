# Ordinary Cross-Origin Capture Ownership

2026-10-20, follow-up to `795a7d8`. This tests the retained ordinary CPU X7
package without CDP, a browser/DRM capture lease, startup test URL or browser
lifetime deadline. No production engine, driver, JSAPI or runtime changes.

## Method And Scope

The external `capture-frame.html` keeps its original diagnostic behavior. An
explicit ordinary mode publishes bounded synthetic metadata through normal tab
title persistence. Structural changes publish immediately; unchanged structure
with advancing counters publishes at most once per second. No injected script,
debug transport, camera image, microphone waveform or audio output is involved.

Parent `127.0.0.1` and child `localhost` use loopback port49153 and distinct
origins/sites. Frame source/origin/token checks reject foreign and removed
children; resize republishes actual control geometry. The reader rejects stale
sequence, invalid nonce/version, nonfinite/out-of-bounds controls, bad source
states, oversized metadata and guard timeout. All requests and native consent
actions use real evdev taps. The test helper only seeds normal homepage/UI
preferences in a fresh owned8450 database; existing data is refused.

This directly proves **cross-origin document ownership**, not an ordinary OOPIF
process-identity gate. Two renderer processes are observed but not assigned to
specific documents. The earlier diagnostic OOPIF receipt remains independent;
it is not relabeled or combined into stronger ordinary acceptance.

## Hardware Results

X7 `MEB0400008900794`, AArch64 Linux5.10.160/#5, native960x266/270 degrees,
actual page viewport960x222. MI6 is inventory-only.

| Operation | Observation |
| --- | --- |
| Parent mic allowed; child mic denied | Independent child prompt; parent advances to141312 PDM samples |
| Remove live camera child | Seven real960x720 frames; camera FD closes, parent advances to529408 samples |
| Recreate child, deny camera | Fresh token and fresh native consent; camera stays closed, parent advances to691200 samples |
| Native Stop | Both document tracks end; native `removed=2 stops=2`, PDM closed/MIC OFF and camera FD closed |
| Fresh consent then Home |47104 PDM samples/30 camera frames, orderly host_stop143, cleanup0.396s |

AudioService/VideoCaptureService executable, browser process group, PID birth,
actual PDM owner and camera FD are checked through shared ordinary-source
helpers. Counts establish real callbacks, not FPS, acoustic quality or latency.
The page's30s privacy guard is an error path, never evidence of successful Stop.

Independent final reads verify source hashes match the passing receipt, no
browser/supervisor/Weston/forward/module remains, PCM is closed, MIC OFF, encoder
idle, unchanged camera format and stock MiniApp/CaptureFrame/rkaiq births.
Existing taint4096 and crash counter0 remain unchanged. Fresh8450 is removed;
WPE8449/user data and the phone remain untouched. No driver load/unload,
firmware/mixer/power-setting change, paid game or external-site test occurred.

## Preserved Failure

The first host invocation used a nonexistent virtualenv and never reached ADB.
Use `/srv/wpe-build/chromium-build/venv/bin/python`, not a pen-runtime venv.
The following `ordinary-frame-meb-20261020-b` is failed/restored=true: the setup
helper's old exact URL allowlist refused the new frame URL before browser launch.
It is retained, not reported as a browser failure or overwritten.

The repair adds an explicit `capture-frame` setup enum with an exact loopback
URL,32-hex nonce and ordinary suffix. Host ASan/UBSan verifies the real helper
accepts this one route, refuses wrong host/port/path/nonce/query/newline before
creating data, and still refuses existing databases. No allowlist relaxation to
arbitrary sites or permission bypass was added.

## Artifact Identity

Private root `/srv/wpe-build/chromium-pen/`:

| Evidence | SHA256 |
| --- | --- |
| `diagnostics/ordinary-frame-meb-20261020-c/receipt.json` | `a7e16ac927aa4bd99c90dd4e1aac6210dbd31268f4875d263a1894444b2227e8` |
| Failed `diagnostics/ordinary-frame-meb-20261020-b/receipt.json` | `d0ff74db09f5a698bfd3cf602d10f9e23a3affd5a75b35f3a9328b387fc9540b` |
| `packages/miniapp-l3a0ru_x/8001779591038450.1_0_0.amr` | `bd415e7ec178e90e5452e103f1a62a99f678d9f86ab4336ef2bcb9e0ccc984e7` |

Engine28bd7bffbc6c, CPU runtime3b54c955 and JSAPI087983f91f0b are unchanged.
Earlier ordinary four-direction receipts bind the preceding collector revision;
this new native-only result does not overwrite their input identities.

## Local Validation

The actual page-script tests cover ordinary title publication/throttling,
foreign and stale child messages, frame recreation and resize, plus existing
real-callback boundary cases. Reader/CLI tests reject invalid metadata and
mixed GPU/rotation/workload invocations before device access. The real setup
helper and BrowserStore pass ASan/UBSan, including the new exact-route and
existing-data refusal cases. Device-side helper ELFs pass AArch64/ABI checks.

Final frozen-source `npm test` exits0 with `check_repo: all checks passed`.
Log `logs/ordinary-frame-final-npm-20261020.log` SHA256:
`5988a49a9e69da33bff4b52e4bf39aa9b1467b0a4ff4d6b2ea74b7d2cda4663a`.
`npm run check` exits0 with the existing optional cnpm recommendation and Node
HTTP-parser deprecation; it is not a warning-free environment result. Its log
`logs/ordinary-frame-check-20261020.log` SHA256:
`b36e9f2bf933d199be1d38f2448b336542b49af856e9d9f95012299e4f9a6147`.
No new engine/AMR build or public-release promotion is claimed.

```sh
/srv/wpe-build/chromium-build/venv/bin/python chromium/tests/ordinary_package_trial.py \
  --serial MEB0400008900794 \
  --archive /srv/wpe-build/chromium-pen/packages/miniapp-l3a0ru_x/8001779591038450.1_0_0.amr \
  --output /srv/wpe-build/chromium-pen/diagnostics/<new-owned-trial> \
  --capture-actions --capture-frame-actions \
  --fixture-directory chromium/tests/fixtures
```

Requires fresh8450, measured native X7 geometry, idle sources and no concurrent
manual touch. GPU/other-SKU/rotated cross-origin capture, ordinary OOPIF identity
and input, real-source independent transmission, full IME selection/composition,
matched-kernel hardware, performance and public-release gates remain open.

The subsequent `CHROMIUM_ORDINARY_ROTATED_FRAME_CAPTURE_STATUS.md` separately
records a newer ordinary package's four-direction request-process binding and
capture lifecycle. The native-only, unassigned-process scope of this historical
receipt is unchanged; its artifact is not relabeled as that later matrix.

## 2026-10-21 Ordinary Y07 GPU Follow-Up

This is a new ordinary, default-direct-visibility package, not a promotion of
the worker-v1 diagnostic visibility path. Engine `a50f90d9b4c1` and its45-patch
input remain unchanged. Only the source-bound cooperative platform is rebuilt;
there is no new engine Ninja, refresh-rate change, memory policy or CPU switch.
Native supervisor, scoped Mali and packaged direct MPP remain in use, not run.sh.

The preceding `default45-y07-ordinary-frame-20261021-c` attempt failed after
presentation returned `EBUSY`; Weston then asserted that its head list was not
empty. The old retained-scanout path skipped both core output release and head
cleanup. The new production callback test first reproduces this failure, then
passes ASan/UBSan after the fix: core output/head metadata is always released,
while uncertain BO/FB/GBM storage and its backend allocation remain quarantined
until process exit. Core release does not call backend disable. Callback sources
are removed; no unknown plane is reacquired or overwritten to force a pass.

KMS failure records now distinguish plane read/properties/ownership, CRTC
read/mode, request construction, atomic TEST_ONLY, presentation and disable.
They report expected/observed FB and CRTC, readback validity and errno. Actual
production KMS tests inject malformed/read-failed/changed-owner, TEST_ONLY and
commit failures and verify that ownership/storage do not advance. This fixes
the secondary teardown defect, **not the unproven cause of the original EBUSY**.

### Ordinary Hardware Matrix

Only Y07 `7G12000010905426`, AArch64 Linux5.10.160/#9, receives installs/input.
Fresh8450 and independent sessions are used for all four startup choices:

| Relative mode | Panel | Page viewport | Absolute output | Home cleanup |
| --- | --- | --- | ---: | ---: |
| native |568x1210|568x1130|180|0.715s|
| rotate90 |1210x568|1210x524|270|0.686s|
| rotate180 |568x1210|568x1130|0|0.693s|
| rotate270 |1210x568|1210x524|90|0.677s|

All four exercise the real parent mic/child camera consent sequence, denial,
live-child removal, recreated-document consent, native Stop and pending Home.
The actual requester identity binds each document to an isolated renderer.
Each case verifies real PDM/camera callbacks, scoped Mali maps, viewport and
orderly exit, without CDP, a browser framebuffer capture lease, external media
transmission or saved raw media. Static snapshots inspect only the MiniApp UI;
they are not proof of physical browser pixels or absence of tearing.

Camera G_FMT is independently read as960x720 NV12/one plane/stride960 and remains
unchanged after every case; the collector does not set an old3264x2448 format.
The explicit optional wake setup is a no-op in these awake cases. MiniApp273/
birth89, DRM master and taint0 remain unchanged. After testing, no browser,
Weston, supervisor or copy process remains; planes75/89/103 are unbound, PDM is
closed, MIC OFF, GPU suspended, and only MiniApp is a Y07 DRM client. Test8450
and owned temporary media/fixture files are removed; WPE8449/data are untouched.

Orange receives no browser install in this batch. Its previously owner-loaded
legacy KO pair remains loaded, zero users and GPU suspended; its known unsafe
unload path is not exercised. Its DRM table also retains two nonmaster entries
whose original opener2110 has exited. A bounded FD inventory finds three card0
FDs in MiniApp3045 and no live browser. The kernel reports an opener PID, not
current ownership; exact provenance is unproven. No framework FD is closed, and
this is **not** a claim that Orange's DRM/module lifecycle is fully accepted.

### Bound Artifacts And Remaining Gates

Private root `/srv/wpe-build/chromium-pen/`:

- AMR `packages/miniapp-8xh2x4yt/8001779591038450.1_0_0.amr`, SHA256
  `7dfb85b9517d33c8c3313f526e110e331bf4b8b027a2e75e526a27c5c94352bf`.
- Platform `platform-kms-shutdown-20261021-a`, backend SHA256
  `022c19da5b3979db6efb1b5953cb8feb10b194f16a42a2ad9f382e25337e218d`.
- Runtime `runtimes/pen-m150-a50f90d9b4c1-aaef1e3c`, manifest SHA256
  `c7626daead7ed8dbb0cd7297da201118ae15faf3bbd270d3d3d9a47b7191679d`.
- Matrix `diagnostics/kms-shutdown-y07-ordinary-matrix-20261021-a/receipt.json`,
  SHA256 `3e1a3599a012413e034f317bf2a194a560b22d63498cda33f868db6db506a01e`.
- Independent source/artifact/cleanup audit
  `diagnostics/kms-shutdown-final-audit-20261021-a.json`, SHA256
  `197268117acb49f569d7f1f0f5509f2b7175b8e3c39d8b3793f0fa028bf8b74d`.

Frozen production-source `npm test` exits0, `check_repo: all checks passed`;
`logs/kms-shutdown-host-tests-20261021-a.log` SHA256
`6b36f8d84e88dab638e27a91301d63121489d37c31b4c8fb470f9698aef8c05c`.
`npm run check` exits0 with the existing optional cnpm recommendation and Node
deprecation. Both platform ELFs pass AArch64/GLIBC<=2.36/GLIBCXX<=3.4.29 checks;
assembly verifies dependency closure,45-patch replay and embedder inputs. Only
archive-identical expanded staging is pruned:601502630 logical bytes. The AMR,
canonical runtime, source, SDK, rollback packages and receipts remain.

No KMS failure/assertion/layer warning recurs in the four passing logs, but no
real-device forced disable failure is inferred from this success. Original EBUSY
attribution, failure-time shell view/layer cleanup, Orange ordinary GPU coverage,
menu72 rotation, physical tearing/performance, full native IME selection and
composition, matched-kernel lifecycle and public security/license delivery gates
remain separate open work. No whole-goal completion or permanent WPE replacement
is claimed. The diagnostic variant name does not impose private-only licensing
on all GPU packages; public delivery still requires each actual release gate.
