# Engine44 Y07 GPU Capture Regression

2026-10-21. This follows the [video color repair](CHROMIUM_VIDEO_COLOR_STATUS.md)
with actual camera, PDM, hardware encoding and source-lifecycle checks. Only
host-side collector/test code changes; no browser, engine, JSAPI, driver,
memory policy, refresh rate or acceptance flags change in this batch.

## Frozen Inputs And Device Ownership

- Engine: `f8623550b76deb99d9e7e11f160079a772a9a512dec0d129fc63b3ebd6f4fd61`,
  Chromium150 base `d3091a1912a6669eb7bf4afac17352c9c314b04d`,44 patches.
- Runtime: `pen-m150-f8623550b76d-03fe7092`; manifest SHA256
  `a4d2320254917da72c8a029667146c7a6b2f9e2a84b537d45efde612a2ba8441`.
- JSAPI SHA256:
  `269ee328b6d2984724667656547664e44d08c39d9dfa77657e12cccaa5e5163d`.
- Diagnostic8450 AMR, `packages/miniapp-5u7s_wxb`, SHA256
  `7b95799b98ed39877383e7df56a16c153d00a852d9fdd59fdf841649134cd482`.
  Explicit capture diagnostics,600s lease, system-ask policy and worker-v1
  visibility experiment remain bounded and unpromoted.

Y07 `7G12000010905426` is selected by serial and real configuration, not its
spoofed Android model: AArch64, Linux5.10.160,568x1210, framework/touch180,
zero offsets, configured hyn_ts. MiniApp273/birth89 remains running. No system
module is loaded or unloaded; no source format, system volume or mixer value is
changed by the harness. WPE8449 and user data are preserved.

Orange `MEB0400008900794` is only inspected read-only. Its original kbase/helper
are already loaded and `/dev/mali0` exists on the retained boot; GPU runtime-PM
is suspended with zero module users. PenChat1798 is not interrupted. See
[the explicit KO enablement](CHROMIUM_ORANGE_GPU_ENABLE_STATUS.md) for the known
unsafe legacy unload boundary; this batch does not claim Orange engine44 or
safe module-cycle acceptance.

## Real Source And Encoding Results

The diagnostic package uses fixed `/dev/video30` NV12 at3264x2448 and PDM
card1/device0, without resetting the camera format. Requested encoding tracks
are adapted to640x480 at10fps. Actual browser source/encoder logs and native
device ownership are required; a standalone probe cannot satisfy this trial.

- Native H264 WebCodecs encodes/decodes24 frames and reopens once.
- VP8/H264 recordings replay33/32 video frames and151552/148480 audio frames.
  Paused recorders finalize once on native Stop, without page `recorder.stop()`.
- VP8/H264 same-browser RTC each decode13 video frames, with75776/74752 audio
  frames and eight DataChannel messages each way. H264 requires the actual
  native hardware encoder and power-efficient outbound evidence.
- Before and after the matrix, actual Mali WebGL pixels and composition are
  checked, and PID/birth-bound maps confine Mali to GPU/Weston.
- Fresh real AV sources remain live for normal Home cleanup. PCM closes,
  MIC OFF and original playback volume are restored; camera format is identical.

Media stays in bounded RAM and is discarded, with no raw recording, encoded
file or external upload. Loopback RTC is not independent-host interoperability,
acoustic/image quality, full-resolution performance or cloud-game acceptance.

## Source Lifecycle And Collector Boundary

The separate GPU lifecycle trial checks Deny, individual audio/video track Stop
with the remaining source progressing, native Stop of both, physical control
center revocation, owned VideoCaptureService/AudioService loss and fresh consent,
then Home with live sources. Both GPU samples pass and source cleanup succeeds.

The initial lifecycle attempt fails preflight because the old collector only
admits GPU capture when hardware encoding is also selected. It performs no
device mutation and is not relabeled as a runtime failure. The collector now
explicitly admits the measured Y07 system-AV lifecycle and brackets it with the
same real GPU checks. CPU fallback, unmeasured profile/source, mixed GPU paths
and unsupported frame/encoding combinations remain rejected. Actual dispatch
and admission tests exercise these production collector branches, with IO/mock
boundaries declared; they do not substitute for the hardware results.

## Ordinary Package In Four Directions

The separately sealed ordinary8450 archive, `packages/miniapp-i0xri7vu`, has
SHA256 `812de141046aa0b9ed8f381ad62efc6b93488d284e51ed98521a8fa5cff513e7`.
It contains the same runtime/JSAPI but no diagnostic endpoint, fixture URL,
capture lease, deadline or WPE import. Each direction installs into fresh test
data and creates a distinct presented browser session, leaving WPE data intact.

| Relative mode | Panel | Web viewport | Absolute output | Home cleanup |
| --- | --- | --- | --- | --- |
| native |568x1210|568x1130|180|0.703s|
| rotate90 |1210x568|1210x524|270|0.679s|
| rotate180 |568x1210|568x1130|0|0.667s|
| rotate270 |1210x568|1210x524|90|0.664s|

Every case requires actual scoped Mali and renderer state
`gpu/essential=1/hardware=1/compositing=enabled/mali=1`. Seven explicit native
permission decisions cover parent microphone, cross-origin camera Deny/Allow,
live child removal, recreated-document consent, native Stop of both documents
and pending-source Home. Actual Blink PID/birth/client identity and document
tokens prove the child neither inherits parent permission nor reuses an old
document grant. Source counters progress and native Stop/Home release ownership.

No CDP or browser capture endpoint is used. Read-only **framework primary-plane**
snapshots locate MiniApp launcher controls; no camera preview or raw media is
saved. This is not capture-free testing or proof of all physical scanout pixels.
The source/fixture hashes remain identical across all four cases. MIC OFF,
closed PCM, playback volume, fixed camera format and kernel/host identities
restore each time. These cleanup times are finite checks, not performance A/B.

## Evidence And Remaining Gates

Paths are relative to `/srv/wpe-build/chromium-pen/diagnostics`:

| Receipt | SHA256 |
| --- | --- |
| `color44-y07-real-capture-20261021-a/receipt.json` | `745a1a53cf4365455c83ab08d44af4f0b5e06eecc9d40d8fe9f668cd048ea544` |
| `color44-y07-av-lifecycle-20261021-b/receipt.json` | `d702b410d7c289245d9dc7a3358290c24e501752d7829d05d266328faac9dd31` |
| `color44-y07-ordinary-frame-20261021-a/receipt.json` | `003626566e9b28a5f708ed8f22cabddff534636785f5678a23be0b9ad6e813a1` |
| `color44-y07-av-lifecycle-20261021-b/final-audit.json` | `bfdabc2d9fb1e4ed2c68b3e04316dbfb11cc559f5dda5c7abea4af44c9995f11` |

Both receipts report restored source/route state, orderly owned cleanup,
test-package removal and unchanged kernel health/taint0. This does not close
heavy-page pacing/physical tearing, default-direct visibility, the wider SKU
matrix, arbitrary IME selection/composition, matched safe KO teardown, complete
source/license/patent or public-security gates. No public promotion is inferred.

The independent final read-only audit confirms MiniApp273/birth89 unchanged,
no browser/Weston/supervisor/copy process or owned forwarding, removed8450,
disabled plane75, preserved active primary54/master, GPU suspended/utilisation0,
closed PDM and MIC OFF, no added modules and taint0. Orange remains on the same
boot with its explicitly owned original KO pair/node and untouched PenChat1798;
there is no cross-device cleanup or implied Orange engine44 acceptance.

Full `npm test` exits0, including actual native sanitizer/source checks and all
repository gates. Log: `logs/color44-capture-lifecycle-full-tests-20261021-a.log`,
SHA256 `6b13dd76d9e6131fd21cc9b9a409fbb39614f30fef476f887cc9e04d80382773`.
`npm run check` exits0 with the existing cnpm recommendation and Node deprecation
advisory, not a warning-free environment claim. Its log SHA256 is
`8dcb5b0dbb8eb90789e9009490e110197d9f4e20b1b00aca485f398dccdd2f79`.

Verified staging cleanup removes only byte-identical expanded assets/native
libraries from the two newly sealed packages:1203924420 logical bytes. AMRs,
package receipts, immutable runtime, sources, SDK, prior failures and rollback
are preserved. Receipt: `color44-y07-av-lifecycle-20261021-b/staging-cleanup.json`,
SHA256 `77ea476510c352411df456ddec07adf0d3a1238bdd570c0524d04e101b067a9b`.
