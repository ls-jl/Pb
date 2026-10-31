# Multi-SKU Capture And Codec Regression

## Current53 Orange Camera/PDM And Software Encoding, 2026-10-24

Baseline `9dfa45c`; unchanged53-patch engine SHA256
`d0872365bfb8d0272693f688bba5ff64d1a7ef5829dd81871a907322533e77a5`,
default-direct runtime `pen-m150-d0872365bfb8-1608f3f1eef55e95` and r3 JSAPI.
Only measured AArch64 Orange `MEB0400008900794` receives installations/input;
Y07 remains available, not used as substitute evidence for Orange.

### Actual Hardware And Fixture Repair

Read-only `supports-device` lists RKVDEC/RKJPEGD, **not an RKVENC encoder**;
`rkvenc0/sessions-info` is absent. The current camera G_FMT is2592x1944 NV12,
one plane, stride2592,7558272 bytes. PDM is `plughw:0,1`. GPU DT stays disabled
with no Mali node. No encoder/GPU module, kernel/DT/boot or camera format is
changed; another kernel's encoder capability cannot be borrowed for this boot.

The `az1` attempt fails before real capture because the diagnostic JS accepts
only960x720/3264x2448, although the independent native G_FMT oracle already
accepts this valid format. Its failed/restored receipt remains. A new actual
JS regression first fails, then passes after adding the independently measured
2592x1944 format to the AV/encoding fixtures. Tests check the exact requested
dimensions, physical activation, bounded cleanup, old formats and continued
refusal of unmeasured formats. No production/browser/driver code is changed;
the already working native discovery and G_FMT-only guards are not weakened.

### Separate Native CPU Results

The same fresh app8450 diagnostic AMR (GPU off, system-ask, owned capture/CDP,
600s deadline, no WPE import) runs two different workloads:

- `az2`: real camera/PDM recording and same-browser WebRTC. Source remains
  2592x1944; Chromium track adaptation supplies640x480/10fps,48kHz/stereo.
  Both VP8/WebM and H264/MP4 recordings decode34 frames with155648/153600
  audio samples. Native Stop while paused produces exactly one final stop
  event. Media remains in RAM and is discarded, not saved or uploaded.
- Its VP8 RTC reports libvpx16/15 encoded/decoded frames; H264 reports
  **OpenH264 software encode**, power-efficient=false, and
  `ExternalDecoder (PenMppVideoDecoder)`13/13 frames. Opus packet/sample
  counters and8/8/8 DataChannel exchanges advance. Native logs separately
  confirm H264 SHM/low-delay MPP decode. No native encoder or Mali success is
  claimed; stream progress is not FPS, physical quality or independent-peer proof.
- `az3`: manual audio/video stop preserves the other live device, native Stop
  closes both, and the physical control center revokes capture. Two explicit
  identity/group/executable-checked **owned** camera/audio utility failures
  preserve the surviving track; fresh capture and pending-source Home work.
  Stock camera, audio, MiniApp and PenChat processes are not directly killed.

Home is143/orderly in0.943s/0.881s. Replay checks four codec cases, seven
lifecycle steps, actual encoder/decoder names, source dimensions, unchanged
served fixture hashes and cleanup. Audio log classification in `az2` finds no
read/recovery/fatal/short-read warnings; this is not acoustic/gap-free acceptance.

### Evidence, Cleanup And Limits

Private root: `/srv/wpe-build/chromium-pen/diagnostics/`.

| Receipt | SHA256 |
| --- | --- |
|`current53-orange-av-20261024-az1/receipt.json` (failed)|`6d33257d4685f2017ed31a5c7a782dea34aac54c8ba1e3cc24f84dc530972683`|
|`current53-orange-av-20261024-az2/receipt.json`|`a3cbc9dcae424473b19b75b7b52c2bc0c6f288c2de674425f5b0b7aeee425ee6`|
|`current53-orange-av-20261024-az3/receipt.json`|`831a41b596d61a583cf1cd4386df92215a4544aadb357f8a34ee7a81ba0feced`|
|`current53-orange-av-final-20261024-az.log`|`d9b35b2c3149b6f8005cd99668406ec8d58ae185fa8548794be307b1c9517721`|

Sealed AMR is retained in
`/srv/wpe-build/chromium-pen/packages/current53-orange-av-20261024-az/miniapp-_y0w9jg0/`,
SHA256 `8bb28804815051c8cf9ab00b5395271dafe5a73bc8df2ee7d17f5cfd8b535f50`.
Runtime84-ELF/ABI/dependency/JSAPI/payload validation passes; focused JS and13
encoding-reader tests pass. Full `npm test` exits0 with
`check_repo: all checks passed`, including independent native-module sanitizers;
optional unavailable fixtures remain explicitly skipped, not device acceptance.
`logs/current53-orange-av-tests-20261024-az.log` SHA256 is
`c50e20994d33e202425ba2f47ae3a44c013fc045572fa3979054930e0261e853`.
`npm run check` exits0 with the existing optional cnpm/Node advisories, not a
warning-free setup. Its log SHA256 is
`8b261d770533d17a0a19dda93de1eaf91dece025a171a47593ee432fac51b6f7`.

Final checks retain the same boot, MiniApp2000/birth1295, crash1, taint0 and
stock modules. Camera G_FMT and playback volume match, PDM is closed/MIC OFF,
owned processes/install/server/forwards are gone and owned planes detached.
MiniApp stays DRM master; foreign PenChat3897 remains. WPE8449 and user data
are untouched. Sealed-identical staging pruning removes602567246 logical bytes,
preserving archive, sources, SDK, rollback and22GiB root reserve.

This closes native-layout, bounded Orange CPU real-source/fallback and owned
capture lifecycle scope. It does not accept Orange GPU/native encoding,
HEVC encoding, rotated capture, independent/long transport, physical scene/audio
quality, performance or public release. The full adaptation goal stays active.

## Current52 Regression (Historical)

2026-10-24; current engine remains the52-patch
[RTC MPP repair](CHROMIUM_RTC_MPP_REPAIR_STATUS.md), raw SHA256
`d419397ba1bbd2a23bc5054207d693aa10c89715fc2e987259c87ab82469c4ee`.
This batch changes a stale diagnostic observer, not Chromium, driver, memory,
refresh, capture format or codec implementation. The complete adaptation goal
remains active. Orange is explicitly available but has a failed partial result.

## Bound Inputs And Observer Repair

Runtime: `pen-m150-d419397ba1bb-79fb798eea2847e1`, qualified r3 platform,
JSAPI `fa06c046b4c750d18bd448604b3da5fe5f066417c9ccf2b5105efc0ec74734a4`.
All payloads,52 source patches, ARM64 ABI/closure and package hashes verify.
No KO, WPE engine, disputed decoder or runtime `run.sh` is packaged.
The historical `gpu-private` variant label is not a blanket restriction on
licensed Mali; these development tests are not public license/security approval.

The first Y07 ordinary trial fails because its collector still expects the
removed `Pen renderer status` log. Mali actually starts; that failed receipt is
retained, not relabelled. Commit `0ffa31f` uses the existing96-byte PNRS record:

- Verify permission/owner/size, wire schema, current session, Browser and
  supervisor PID/birth, actual process scope and presented renderer flags.
- Require the matching MiniApp `getBrowserStatus()` observation, including
  generation, epoch and sequence; busy or not-yet-observed state is not success.
- Save raw wire bytes/hash and validated observation. Historical receipt
  columns are derived from flags, not reconstructed success logs.
- Tests reject wrong sessions, reused identities, stale sequence boundaries,
  missing host observations, malformed bytes and unsafe file metadata.

The actual observer/preflight/matrix tests pass. Fresh full `npm test`, including
native-module ASan/UBSan, exits0 after this fix. Log SHA256:
`d3967c1b1861a1259a22c080b04bc4c40bf87ab664580e9f21b33c29fc22b0a3`.
`npm run check` exits0 with its existing optional cnpm advisory. This is not a
fully sanitized Chromium/vendor build.

## Y07 Ordinary GPU Capture

Fresh8450 installs use the unchanged ordinary GPU AMR, SHA256
`b3a235bbe43628a16ff0b9ce24b1b5e306ab994b1a788a2320361ef516bc3c10`.
There is no CDP, browser capture endpoint, fixture startup URL or lifetime
deadline. A bounded loopback fixture and trusted native controls drive tests.

| Relative Mode | Panel | Web Viewport | Output/Touch | Home Cleanup |
| --- | --- | --- | ---: | ---: |
| native |568x1210|568x1130|180|0.733s|
| rotate90 |1210x568|1210x524|270|0.760s|
| rotate180 |568x1210|568x1130|0|0.775s|
| rotate270 |1210x568|1210x524|90|0.775s|

Each distinct session passes nine document-bound permission decisions: parent
PDM audio, denied child audio, child camera consent/rejection/recreation, native
Stop, control-center revocation, fresh consent and pending-request Home cleanup.
Requesting Renderer PID/birth/client and document tokens are checked; removing
the child releases its camera without stopping parent audio. No automatic
capture resumes after the system panel closes. Both origins require consent.

Mali remains scoped to GPU/Weston. Primary screenshots inspect framework
controls, not browser pixels or optical tearing. Sequential cleanup observations
are not performance benchmarks. Camera G_FMT independently reads960x720 NV12,
one plane/stride960; source settings/frames match and format is unchanged.

## Y07 Real Capture And Encoding

Separate diagnostic AMR SHA256:
`1d4b565c3cb31d29c497a564d8716db90852ee177e67fcbabf458f91a6c681ef`.
It explicitly binds capture helper `7a2c25fa756edc73140806671af13b7a3b6afca7cd22d17aa6ef1d87fde2dc0d`.
WebGL readback, actual GPU feature state and scoped mappings pass before/after.

- WebCodecs H264 encodes/decodes24 frames and reopens. Every frame has three
  independently checked color patches; maximum channel error is2.
- Real camera/PDM recordings replay33 video frames with151552 VP8 or148480
  H264 decoded audio samples. Both recorders are paused before native Stop;
  exactly one stop event finalizes their RAM blobs without page `stop()`.
- Local RTC VP8 uses libvpx; H264 reports `PenMppVideoEncoder`, power-efficient
  true and `ExternalDecoder (PenMppVideoDecoder)`, with real native encoder/
  decoder output. H264 outbound/inbound counters reach14/13, decoded callbacks14,
  audio73728 samples/76 Opus packets and DataChannel8/8/8.
- Native logs independently show H264 NV12 encoder output/flush/destruction and
  low-delay DMA-BUF decoding. Generic GPU-info codec lists are not substituted
  for this actual codec evidence or used to advertise other hardware codecs.

Sources are adapted to640x480/10fps for this bounded recording fixture; display
refresh is unchanged. Media stays in RAM and is discarded; no microphone or
camera recording is saved/uploaded. RTC is same-browser loopback, not independent
network, acoustic/scene quality, sustained throughput or HEVC encoding acceptance.
Normal Home exits orderly143 in0.886s with live sources pending.

## Orange Partial CPU Result

Orange remains stock5.10.160, native960x266/270, touch crop113..378/0..960,
with no Mali node. GPU is explicitly off; no unsafe legacy KO pair is loaded.
AMR SHA256: `a7eaa9c685b72408d06cc8acaad59f379ab6724f4d4364909107856b93dbb93b`.

All four layouts produce correct retained markers, an unstretched circle,
trusted corner clicks and two-contact/cancel events. Native,90 and180 complete
the UI checks: short-screen list scrolling, portrait eight Tabs, menu replacement,
themes and en-US/zh-CN. **The270 UI case does not complete.**

An existing `penchat-lvgl` client owned FB129 on plane75 before testing. During
the last case it restores FB129 over expected browser FB131. Present and disable
both fail the fresh ownership check; the browser retains buffers until orderly
shutdown rather than overwriting/disabling that foreign FB. Cleanup passes,
but the full four-direction result remains failed. An independent maps census
finds no Mali mappings in owned processes; it is not GPU acceptance.

One initial incompatible flag combination fails before device mutation and is
retained separately. No unchanged hardware retry follows the plane conflict.
Orange AV packages are staged but **not installed/tested** while that foreign
client remains active. GPU, remaining UI, IME/media and quiescent performance
need separate acceptance; no foreign application is killed to obtain it.

## Evidence And Cleanup

Private evidence root: `/srv/wpe-build/chromium-pen/diagnostics/`.

| Receipt | SHA256 |
| --- | --- |
|`current52-y07-ordinary-capture-20261024-ai/receipt.json`|`fa471be15f2e4d7eb857f4cb9373defa11cf2e51e0dbe130ded46e128faae594`|
|`current52-y07-codec-20261024-ai/receipt.json`|`9008c04fc3ba93c946efdf502095ff0af84e8762fb0c584515c6d2c1286db9bd`|
|`current52-orange-chrome-20261024-ah2/receipt.json`|`61d29f6b833bb9391233e816461012c876f107c9c50dce6f941a45757b2ae0f5`|
|`current52-media-after-final-20261024-ai.json`|`ac3737f4d9e7ee91aaf321294546cbce0731d18a35cc5515ab06c15015047946`|
|`current52-media-replay-20261024-ai.json`|`9c19c42bfdd22d6f77fd3e195f5ab466a8782b0b59700feee06131125e99545c`|

Replay rechecks every package payload, actual collector/fixture hashes, PNRS
records, four capture receipts, codec/color evidence and Orange's partial pixels
and ownership failure. Source changes/failures are retained, not hidden by reruns.

Both MiniApps keep their boot/PID/birth, crash counts, cfg, modules, taint0 and
WPE8449 hashes. Owned8450/data, helpers and forwards are absent; no new recognized
kernel/GPU faults. Y07 stock capture services retain identity, camera format and
playback volume are exact, PDM is closed/MIC OFF, GPU suspended/utilisation0.
Orange's unrelated camera/PenChat services change identity during this interval:
the audit explicitly does **not** certify their continuity or a quiescent system.
No direct stock-process kill/reset, foreign-plane disable or system-kernel change
is performed.
Existing deleted-JSAPI mappings are recorded, not removed with a framework reset.

Only sealed-content-identical expanded staging/native copies and duplicate
temporary AMRs are removed. Canonical runtime, SDK/source, archives, rollback
and evidence remain. Sustained/performance/optical, SDK-limited IME, other media
orientations and complete source/license/security release gates remain open.
