# Ordinary Real Camera And PDM WebRTC Sending

2026-10-20, based on `9c63d07`. This adds actual ordinary X7 camera/PDM to
independent-computer H264/Opus/DataChannel, not another synthetic source or
page-local peer. It does **not** accept gap-free audio: two recovered XRUNs and
one EAGAIN recovery warning remain a production-input follow-up.

The [current53 Y07 GPU follow-up](#y07-ordinary-gpu-follow-up-2026-10-24)
adds a separately bound ordinary-package independent sender. It does not
retroactively accept this older CPU artifact or its audio-health warnings.

## Trustworthy Origin And Transport

Old device ADB reports `error: closed` for reverse. No reverse, HTTPS exception,
certificate relaxation or insecure-origin flag is used instead. The existing
device loopback fixture server gains an explicit `--rtc-session <32-hex>` mode:

- Only five nonce-scoped signaling slots exist, in memory. Request bodies are
  bounded98304 bytes; offer/answer cannot be replaced by different contents.
- JSON POST framing, single Content-Length/Content-Type, no Transfer-Encoding,
  loopback Host and matching Origin are checked. Foreign nonce/path/origin,
  duplicate length, oversized/NUL body and preflight are refused. No CORS grant.
- This is bounded opaque signaling transport, not a JSON/SDP parser. Peer JS and
  evidence readers retain their own typed/protocol validation. No URL proxy,
  arbitrary file endpoint or raw media transport is added.
- One owned host-to-device ADB forward lets host Chrome access the same fixture
  and slots. The Pen page stays `http://127.0.0.1:49153`, a trustworthy origin;
  RTP runs between the independent peers. All forwarding is removed afterward.

Default fixture behavior stays opt-out/404 for signaling. This helper is outside
the runtime/AMR and has no production network-service role. Its explicit mode
retains the600s server deadline; real source capture separately has a30s guard.
The guard is an error, never successful native Stop.

## Real-Source And Observation Boundary

`remote-rtc-seat.html` adds explicit `producer=pen&source=capture`. Only a trusted
physical Start can call getUserMedia. Native consent still authorizes camera and
microphone; no fake device, synthetic canvas source, generated tone or JS-only
grant is used. The original source tracks feed the RTP senders. Browser track
adaptation yields640x480/15fps while the shared camera remains native960x720;
PDM remains48kHz/stereo. No physical camera-format change occurs.

The Pen uses a sealed ordinary CPU package, no diagnostics, CDP, DRM capture
lease, startup test URL or browser deadline. Bounded ordinary tab-title metadata
is observed through production BrowserStore. Structural/source readiness and
native Stop publish immediately; sampled metadata is limited to once per second.
The host uses its own fresh headless Chrome/private CDP only. The receipt
explicitly distinguishes host CDP from absent Pen CDP.

Receiver validation requires H264 decoded frames, advancing presentation times,
decoded pixel checksums, decoded Opus PCM callbacks and8 bidirectional echoes.
Only bounded checksums/counters/RMS are retained, no image/audio media file or
waveform. Video and analyser output are muted/silent. Ambient silence is valid;
sample/RTP progress is not an acoustic-quality or continuity certification.

## Observed Native X7 Result

Serial `MEB0400008900794`, AArch64 Linux5.10.160/#5,960x266/270 degrees.
Xiaomi6 remains untouched. Passing trial b reports:

- Actual native source consent mask3, source camera/PDM utility executable,
  process group, PID births, active PCM and camera video30 FD.
- PenMppVideoEncoder ready/output1,121,241; actual owned GPU **service** maps
  bundled encoder/official MPP and holds `/dev/mpp_service`. This is CPU/VPU,
  not Mali graphics; no Mali or disputed V4L2 plugin is mapped.
- One sender snapshot146 encoded frames and receiver153 decoded frames;
  later receiver verification174 decoded/178 presentations,586752 decoded audio
  PCM frames, H264/Opus and8 echoes. Asynchronous counters are not frame balance
  or FPS. Native Stop ends both tracks at about16.95s, with243 source encodes.
- Four protective samples total254766..257072KiB PSS+SwapPss, zero SwapPss and
  minimum available323580KiB. These are sampled guards, not peak/performance
  comparison or a sustained-memory result.
- Native Stop closes physical sources and encoder; orderly Home143 in0.353s.
  Host Chrome exits0, server/forward/fresh8450 removed. Independent final reads
  confirm closed PCM/MIC OFF, unchanged camera format and stock MiniApp/
  CaptureFrame/rkaiq births, no owned peer/browser/module, encoder idle,
  unchanged taint4096 and crash0. WPE8449 and user stores stay intact.

First invocation a fails **before ADB**: its observer checked the wrong metadata
field. Package receipt has `mpp_encoder=true`; runtime provenance lives under
`mpp_encoder_inputs.inputs.kind`. The corrected gate requires both and has an
explicit schema regression. This is not an engine or device failure.

## Audio Stability Is Still Open

The saved b log records two `Broken pipe. Successfully recovered` reads and one
`Resource temporarily unavailable. Unsuccessfully recovered` read. Data resumes,
the final PCM remains running, and received RMS is nonzero, but the receipt is
only path acceptance, not gap-free recording/communication acceptance.

Read-only inspection of pinned M150
`media/audio/alsa/alsa_input.cc` (SHA256
`d7bee28a91bd8763f47a44ea113e561ad88adb76037ee36e3f3317d5e4d8ad14`)
shows `ReadAudio()` continuing its old `num_buffers` batch after Recover resets
the PCM. Its next immediate read can hit EAGAIN, which is then incorrectly sent
to recovery. This source/log alignment identifies a repair target, not a tested
fix. Next engine work must discard stale batches, handle transient reads without
blind reset/spin, test real ReadAudio failure paths and revalidate sustained PCM.

After b, only the observer adds saved-log health classification. The independent
audit records that one collector hash difference; all other fixture/collector
inputs still match. It does not overwrite or reassign b's source fingerprints.
New `audio_input_health` keeps stability=false when these warnings occur; passing
RTP/MPP counters cannot clear them. No engine patch/build is claimed in this batch.

## Regression Boundaries

Actual C loopback-server tests run under ASan/UBSan, including memory-slot
replacement, framing/size/origin/nonce refusal, no signal files and owned clean
shutdown. Actual JS tests cover no implicit/untrusted capture, insecure-origin
refusal and stopping both tracks if a late getUserMedia completion arrives
after cancellation. Readers, native encoder/receiver evidence and CLI workload/
serial isolation have negative tests; the real C++ seed/store helper is also
tested under ASan/UBSan. These do not sanitize the entire browser or MPP library.

Fresh host-only regressions use the current fixture, not the old served copy:

- Legacy720p host-producer/receiver passes; receipt
  `diagnostics/real-send-host-receive-regression-20261020-a/receipt.json` SHA256
  `96ffdf53c1928f49f666298e8937a4c72cc03536939753918e9db7c1a83b4306`.
- Synthetic Pen-style source/receiver first fails at asynchronous snapshots:
  receiver decoded120 while sender's last500ms report still said119. Both peers
  are connected and advance; the old collector broke on receiver alone.
  Failed/restored=true receipt a SHA256:
  `8bd077f301751c628846b7f625848064a4ed7f429f0e679f3f40a115cf4ab03c`.
- The repaired real collector waits for **both** original120-frame floors and
  connected synthetic scope. No threshold is lowered or count inferred from
  the other peer. Fresh `real-send-synthetic-host-regression-20261020-b` passes;
  receipt SHA256 `73cf0e0df4f7a194ded43fc6eae8b34a66ea67af0a0603fa7fdaeea39d30fb94`.

These host-only checks verify fixture compatibility, not Pen hardware acceptance.
Their separate final cleanup scan finds no live owned Chrome peer; record
`real-send-synthetic-host-regression-20261020-b/independent-cleanup.json` SHA256
`7937dd3b3f47d47d172e4b7a6dd60736da8a0de810a004c897a21e1b2ca9d974`.

Final frozen-source `npm test` exits0 with `check_repo: all checks passed`.
Private log `logs/real-source-send-frozen-npm-20261020.log` SHA256:
`85b4b74556498842568d6fb05acd2b19160805fd1c6fd2473408d66b85c8d462`.
`npm run check` exits0 with the existing optional cnpm recommendation and Node
HTTP-parser deprecation, not a warning-free environment. Its log
`logs/real-source-send-check-20261020.log` SHA256 is
`e3084bc828c6da0714ae007285c5bd2f66fa78e82247a50884d0c3fe157346e2`.

## Identity

Private root `/srv/wpe-build/chromium-pen/`:

| Evidence | SHA256 |
| --- | --- |
| `diagnostics/real-source-send-meb-20261020-b/receipt.json` | `ddf582a39193e282353d0e173489d66edb7f315c1284194e4e95f88b1e19b6d7` |
| Same trial `independent-audit.json` | `32a919f8b9fcdb0687f27f7c29f44be0f7d1ee3bde75b7449dee720b907c9edd` |
| `packages/miniapp-l3a0ru_x/8001779591038450.1_0_0.amr` | `bd415e7ec178e90e5452e103f1a62a99f678d9f86ab4336ef2bcb9e0ccc984e7` |

Engine28bd7bffbc6c/runtime3b54c955/JSAPI087983f91f0b are unchanged. Host Chrome
151.0.7922.137 actual executable hash and all helpers are bound in the receipt.
Earlier synthetic-send/capture receipts are not relabeled. No firmware, driver,
volume setting, external site, Douyin, paid game or public upload is involved.

```sh
/srv/wpe-build/chromium-build/venv/bin/python chromium/tests/ordinary_package_trial.py \
  --serial MEB0400008900794 \
  --archive /srv/wpe-build/chromium-pen/packages/miniapp-l3a0ru_x/8001779591038450.1_0_0.amr \
  --output /srv/wpe-build/chromium-pen/diagnostics/<new-owned-trial> \
  --capture-actions --capture-send-actions --remote-media-host /usr/bin/google-chrome \
  --fixture-directory chromium/tests/fixtures
```

This is measured native-X7 CPU scope, not rotated/GPU/other-SKU, HEVC encode,
Internet/TURN/loss/long-duration, capture scene/audio quality, full IME or public
license/patent/sandbox acceptance. The complete browser goal remains active.

## Y07 Ordinary GPU Follow-Up, 2026-10-24

Based on `1ce1b33`. Only measured AArch64 Y07 `7G12000010905426` receives an
installation and trusted input. Orange stays online/read-only, with its GPU
still unavailable; no legacy KO, kernel, DT, stock module or firmware setting
is changed. WPE8449 and user stores remain intact.

### Shared Collector, Not A Second Sender

`ordinary_y07_ui_trial.py --capture-send-actions` adds an explicitly isolated
native-direction GPU workload and owned host receiver. It rejects mixed UI/IME,
compositor-fault, cross-origin capture and rotation workloads, wrong serials,
missing native encoder/system-ask/source geometry or a missing host executable
before device mutation. Existing ordinary CPU/X7 sending remains available.

The shared real sender now takes the measured capture profile instead of using
X7's hardcoded viewport and card0/PCM1. Y07 requires568x1210/native180,80px toolbar,
card1/PCM0, configured video30 and independently queried current960x720 NV12.
No native camera format is set. The existing trustworthy loopback signaling,
bounded nonce/SDP/ICE, one-use host session and30s capture guard are unchanged.

GPU acceptance joins the actual session/supervisor-bound PNRS record and MiniApp
observation with real maps, the same GPU PID/birth, official encoder/MPP mappings,
MPP FD and native output. Mali outside GPU/Weston, foreign/disputed encoder
libraries, hidden process replacement or software-only output cannot pass.
Before/after PNRS is the same last GPU-manager/presented report, not invented
fresh telemetry or continuous GPU-health/WebGL/pixel proof.

Receiver/forward cleanup is attempted independently and failure prevents
`restored=true` without skipping the remaining device cleanup. UTF-8 transport
preserves legacy anonymous-mapping bytes rather than treating malformed text
as absent libraries. Eight new host tests execute profile/library/cleanup/GPU
observer boundaries and the actual full sender in both GPU/Y07 and legacy
CPU/X7 modes. The real C++ store/geometry helper accepts only the new explicit
`capture-send-y07` setup and passes its existing ASan/UBSan refusal checks.

### Bound Ordinary Artifact

Current53 raw engine:
`d0872365bfb8d0272693f688bba5ff64d1a7ef5829dd81871a907322533e77a5`.
The qualified r3 platform, JSAPI, licensed Mali and official MPP payloads are
unchanged. No engine rebuild, new memory policy, decoder protocol, refresh
change or driver replacement occurs in this diagnostic/acceptance batch.

AMR SHA256:
`a710ad448299a222a8113cbd81c180edb977b8eca5937f36eccb0605ca647a89`.
It is ordinary fresh8450: no Pen CDP/browser-capture endpoint, test startup URL,
forced lifetime or WPE import. It still uses the authorized development
no-sandbox exception, not public security approval. Fixture/native observers
are deployed separately, not inserted into the runtime/AMR.

The exact archive passes Mali conditional-grant/original-notice verification,
274-component/282-file source/build-bound engine notices and full payload/CRC
checks. The public policy correctly rejects four still-unaccepted declarations:
scoped loading, platform/input, full release/source/license and sandbox. No
immutable flags are filled from this one hardware receipt; the historical
`gpu-private` interface name is not a blanket Mali redistribution prohibition.

### Observed Independent Sending

Native consent grants camera/PDM together; actual utility PID/group and camera
FD/active PCM ownership pass. Original camera tracks feed WebRTC, adapted to
640x480/15fps with48kHz/stereo audio. The receiver is a separate owned computer
Chrome151.0.7922.137 process, not another peer in Pen Browser. Only the host has
private CDP; no target browser script/value mutation or fake source supplies
the native capture. Neither host capture devices nor external media services
are used. Media remains in RAM and the receiver is muted/silent.

- GPU1121/birth41623362 maps bundled Mali, encoder and official MPP, holds the
  MPP device and logs native H264 output1/121/241; retirement reports290 frames.
  Browser/Renderer/zygote/services have no Mali mapping. No pipeline restart
  occurs, and the presented GPU observation remains generation1/epoch1.
- The two protective sender/receiver snapshots show77/77 then137/137 frames.
  A later independent verification has189 decoded frames,195 advancing video
  callbacks,643072 decoded Opus PCM samples and8/8 received/echoed messages.
  These asynchronous observations are not frame conservation or measured FPS.
- All16 saved video **checksums** are identical for this scene. The decoder is
  consuming frames and timestamps, but this is not a changing-camera-image,
  optical or image-quality result. The receiver explicitly keeps camera/audio
  quality acceptance false. No camera image/audio recording is saved/uploaded.
- The two non-atomic protective group samples are316119..317379KiB PSS, zero
  SwapPss, with at least476208KiB available. These are not peak, steady memory,
  a CPU/GPU comparison or sustained performance acceptance.
- The native Stop badge ends both source tracks at about20.15s, with
  `stopReason=native-ended`, not timeout. Physical sources and encoder retire;
  normal Home is143/orderly in0.662s. The audio log-health parser finds no PCM
  read/recovery/fatal/short-read warnings; this is not gap-free acoustic proof.

### Verification And Cleanup

Independent replay binds every sealed payload/JSAPI, actual source/fixture/
compiled-helper hashes, raw PNRS wire and host observations, process identities,
native logs, GPU/MPP mappings, independent receiver validation and current
actual host Chrome ELF hash. The original pre-feature host/fixture failures
remain: new flags/functions were absent and the old C++ setup returned2.
One intermediate boundary fixture lacked its CPU consent rectangle and was
corrected; it was not a device run or browser failure.

Fresh frozen `npm test` exits0, including the new tests and actual native-module
sanitizers. Host-test log SHA256:
`a9946caf771e6a5de90e36b8481ba944b828d6db491df6ff8000808b2b9d3638`.
`npm run check` exits0 with the existing optional cnpm advisory. These are not
whole-Chromium/vendor sanitizer or public-release acceptance.

Private evidence root: `/srv/wpe-build/chromium-pen/diagnostics/`.

| Record | SHA256 |
| --- | --- |
|`ordinary-y07-send-20261024-ap1/receipt.json`|`1649493a4d1423c496dfccc03838fb6097271ad1d35c17018228b3ef64db7524`|
|`ordinary-y07-send-before-20261024-ap.json`|`65b14aa6226c35d130fa5146d1690a918f3dcc32f97f16145bdbddcd74d49580`|
|`ordinary-y07-send-after-20261024-ap.json`|`aad18b835f17de47b85cf56c2133d7f9df9817e25faec4e1dd11e4f9a3a8c2b8`|
|`ordinary-y07-send-replay-20261024-ap.json`|`e3892d342ea7107362e39f09a20c4b1c86a014cfa772211854691361111c9b45`|
|`ordinary-y07-send-public-policy-20261024-ap.json`|`8175f2476ee74bc89cb542a05d58d8f1f0b8a37b49e071731393df491edddb08`|

Both original boots/MiniApp identities, cfg, modules, taint0, crash counters and
WPE8449 hashes remain. Y07 stock camera services/format/playback volume are
unchanged, PDM is closed/MIC OFF and GPU suspended/utilisation0. No owned Pen or
host peer/fixture process,8450/data, directory or extra forward remains. Changing
foreign Orange services are recorded, not stopped or claimed quiescent.

The sealed AMR/sidecars remain in
`chromium-artifact-archives/current53-ordinary-send-20261024-ap/`.
Only verified identical expanded staging (602567350 logical bytes) and the
129946124-byte temporary ZIP duplicate are removed. Source, SDK, canonical
runtime, rollback and raw evidence remain; root stays above20GiB reserve.

This closes one **native Y07 ordinary GPU independent-send path**, not an
independent post-GPU-loss or long-call test, other output directions, Orange
GPU/media, Internet/TURN/loss handling, physical scene/acoustic quality,
full IME/performance or public security/source delivery. The complete goal
remains active.

## Four-Direction GPU Follow-Up, 2026-10-25

Based on `45f0d71`, this reuses raw engine `438692b5028c...`, the input-gap
platform and audited Y02 bridge `5abc793e...`. Engine, licensed Mali, official
MPP, driver policy and media implementation are unchanged. Only external test
helpers/observers change. Ordinary8450 AMR SHA256:
`ca20328c7c2f05749b619c6213d880f037f7e19adbc65d29345feef10d0d1ed1`.
There is no Pen CDP, browser capture endpoint, test startup URL, forced browser
lifetime or WPE import. Launcher observation still uses MiniApp primary
snapshots; only the independent computer receiver uses private CDP.

The shared sender now admits all four measured Y07 layouts, not arbitrary
dimensions or another device's source configuration. Its real C++ fresh-store
helper uses the production consent geometry for both568x1210/80px and
1210x568/44px. Native startup logs must confirm panel, absolute rotation and
crop before any capture. Each case cold-starts an independent Profile/session;
this is not live rotation while tracks are running.

### Preserved Failures And Measurement Repairs

The original case fails on a receiver `mediaTime` regression. The timestamp
diagnostic repeat reaches native sending/Stop but then fails on a disappearing
capture utility's executable lookup. The v2 case records the actual distinction:
`mediaTime`0.400->0.391, RTP3321440913->3321449913, presentation3719.8->3720.6ms,
presented-frame counter4->6. Pinned M150 `MediaStreamRemoteVideoSource` derives
elapsed media time from WebRTC's suggested render time, not a packet ordinal.
This supports correcting the observer; it is not an encoder/driver fix.

The receiver's `rtp-presentation-v1` policy requires finite timestamps, valid
32-bit RTP order including wrap, advancing presented-frame counters and
nondecreasing actual presentation/callback time. Repeated RTP is not progress;
render-target time regressions remain counted. Sixteen callback records are
retained, and the independent Python reader validates their order again.
Actual recorded callbacks and negative/reordered/wrapped/nonfinite cases execute
the real JS fixture in host tests. Missing evidence cannot pass.

The mapping census skips a failed executable lookup only when a second checked
RPC proves that the PID has vanished before identification. Live/permission/
transport/mapping failures and missing required GPU roles still fail. The v3
matrix separately passes native/90 but fails180 at legacy text FD listing;
its unrecorded syscall detail is not retroactively called a driver defect.
The final sender uses the existing source-built, identity-bound native FD probe
instead, requires a complete census and actual MPP FD, and records typed failures.
All failed receipts remain failed/restored, not overwritten by the final run.

### Actual Final Matrix

`matrix-v4.json` binds four fresh ordinary Y07 GPU cases and one immutable AMR:

| Mode | Panel / Absolute Rotation | Host Decoded H264 | Decoded Opus PCM Frames | Echoes |
| --- | --- | ---: | ---: | ---: |
| native |568x1210 /180|203|686080|8|
| rotate90 |1210x568 /270|155|548864|8|
| rotate180 |568x1210 /0|194|649216|8|
| rotate270 |1210x568 /90|199|689152|8|

All four observe native MPP output through121+, scoped Mali/actual presented
GPU reports, real camera/PDM ownership, trusted per-origin consent and native
Stop. The received stream is640x480 H264 plus Opus; counters are asynchronous,
not conservation/FPS. Every final retained16-frame window has15 RTP advances;
no PCM recovery/read/fatal/short-read warning appears in these short logs.
Home cleanup is0.654..0.677s; original format960x720 NV12, host identity, kernel
state and microphone route restore. Owned sources/encoder/peers/forwarding and
app8450 are removed; stock GPU suspends. Orange/Y02 receive only read-only
configuration/node checks in this media batch, not new codec/GPU acceptance.

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/gpu-real-send-rotation-20261025-cf/`.
Source/fixture/helper/ABI bindings and module sanitizers remain scoped to their
actual implementations. Verified identical expanded AMR assets/native-library
staging (602694652 logical bytes) are retired; sealed AMR, source, SDK, rollback,
raw failures and final evidence remain. This closes the bounded four-direction
ordinary GPU independent-send case, not acoustic/optical quality, long or
faulted transport, continuous all-process mapping coverage, heavy-page pacing,
the historical one-frame-rate attribution, other-SKU media or public release.

## Current Orange Decoder-Only Control, 2026-10-25

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/current-cpu-independent-send-20261025-cj/`.
This uses the same438 engine and5abc bridge, with the CPU-clean runtime. GPU
remains the main development target; this is an independent second-SKU CPU/VPU
control, not a substitute for the interrupted Y07 GPU soak or GPU acceptance.
No engine, driver, memory policy, refresh setting or user store is changed.

### Registered Drivers Are Not SoC Marketing Capabilities

The initial `orange-native` ordinary attempt is failed/restored=true before
capture: `/proc/mpp_service/rkvenc0/sessions-info` is absent. The checked command
failure remains a failure, not an empty/idle encoder. Current supports-device
contains exactly RKVDEC9/0x72bb0f01 and RKJPEGD13/0xdb1f0005, no registered
encoder. This establishes the current driver set, not physical encoder absence
or why a vendor omitted it. The production VEA already tries creating a native
context before advertising profiles; no bypass or forced KO is added.

The new external `encoder=software` fixture is explicit and admitted only for
the measured native Orange CPU case. Unknown/partial catalogues, another SKU,
GPU/fault modes and native-encoder evidence are rejected. Default/native tests
still require120+ real MPP outputs and strict encoder-state reads. Software
results cannot satisfy those gates. The CPU collector also uses the existing
identity-bound native complete-FD probe instead of racing text listings.

### Actual Ordinary Software Send

`orange-software-h264/receipt.json` SHA256
`e112d693a633f423bb325b01f772c7a6b34decd86004c96ee486660ef2d0dc34`
passes on ordinary AMR
`2db5e97d4013d7a6cb7dab8cf87838afe95608fc21be728ad20c95932cf8cfde`.
There is no Pen CDP/capture endpoint, test startup URL, forced lifetime or WPE
import. The independent computer receiver alone has private CDP and is muted.
Real960x720 NV12 camera/PDM sources require native per-origin consent; no raw
media is saved. WebRTC sends640x480 H264/Opus and eight fresh DataChannel echoes.

Actual encoder is OpenH264, powerEfficientEncoder=false. Three complete native
FD samples show zero MPP FDs, encoded63/101/146 and host decoded78/115/153;
final verification observes183 decoded video frames and617472 decoded Opus
frames. Owned PSS+SwapPss is253026..254527KiB at those snapshots. These are
asynchronous functional counters, not an FPS/performance comparison. No native
encoder ready/output line or PCM recovery/short-read warning occurs. Registered
drivers remain unchanged. Native Stop ends both tracks and releases camera/PDM;
Home orderly cleanup is0.426s. Microphone route, playback volume and camera
format restore; app8450, peer, forward and owned processes are removed.

### Actual Main8 Decoder Check

An initial HEVC invocation rejects the UI package's unrelated startup URL before
device access; that preflight log is preserved. A dedicated timed diagnostic
AMR `5167c29801727bfff6190a36bf25f06e562fb75069b952af791dc5974e9fc7bc`
then targets only the owned local HEVC fixture. Its `orange-hevc-decode-v2`
receipt SHA256 is
`1290592feee2fa9b37c5abcca013ac2a62b767ccbc48291843490ab694659724`.
WebCodecs decodes all12 exact NV12 markers/timestamps/chroma patches with zero
marker/chroma error. Local MP4 and MSE each decode60 frames through actual
PenMppVideoDecoder/MPP FD/library evidence;58 display callbacks and2 reported
drops, zero backwards/invalid presentation observations. Main10 and HEVC
encoding remain unsupported. This is native-direction320x240 Main8, not HEVC
RTC, four-direction, high-resolution or optical/performance acceptance.
Home cleanup is0.645s, taint0/kernel health and MiniApp identity remain;
owned processes/modules/forwards/test installation are removed.

Full `npm test`, component ASan/UBSan, helper/runtime/AMR/ABI checks and
`npm run check` pass (existing optional cnpm recommendation). Sealed AMRs,
source/SDK, canonical runtimes, failures and raw evidence remain. Only verified
identical expanded runtime/native staging is retired:1030574512 logical bytes.
The first overlapping HEVC prune correctly fails its busy lock with zero
candidates; after the first prune ends, the separate serial v2 receipt passes.
This batch does not change or certify the unavailable Y07's cleanup, GPU,
long-call, IME, physical quality or public-release gates.
