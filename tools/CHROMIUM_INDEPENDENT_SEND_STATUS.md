# Independent H264 WebRTC Sending And X7 Codec Limits

2026-10-20, based on `a895b41`. Private CPU/native-direction X7 milestone.
No engine/driver/runtime replacement, WPE data mutation or public-release
approval. This adds an independent receiving process, not two peers in one
browser. Physical camera/microphone data is not transmitted in this test.

## Hardware Boundary First

Current X7 `MEB0400008900794`, AArch64 Linux5.10.160/#5, identifies
RK3562/RKVENC0x50603313. The official pinned MPP API probe now runs on this
device as well as the previously measured Y07:

| Native test | Actual result |
| --- | --- |
| H264 encode/decode | 12 synthetic packets and12 decoded frames, PTS/pixel markers/EOS pass |
| H265 encode | Init-1, zero packets/frames; unsupported by pinned RK3562 capability table |
| H265 Main8 decode | 12 independently host-encoded frames, PTS/pixel markers/EOS pass |
| Production H264 encoder library | 72 encoded/decoded frames, two CBR/VBR cycles, two rate changes and10 keyframes |

The exact official MPP revision and `vepu540c_no_hevc` source table remain the
ones documented in `CHROMIUM_NATIVE_CODEC_STATUS.md`. Generic build-wide
`mpp_check_support_format` is not SoC support. No HEVC capability mask, HAL or
browser encoder advertisement is forced. These native probes alone are not
browser acceptance, maximum-resolution performance or HEVC encoding support.

## Independent Browser Path

`remote-rtc-seat.html?producer=pen` adds a trusted-click-only synthetic sender:
640x480 canvas at nominal15fps, increasing16-bit grayscale ordinal bands,
fixed blue body, generated Opus tone and bidirectional DataChannel echoes.
Source tracks never call getUserMedia. Local preview is muted; generated audio
feeds the media destination, not a microphone. The independent computer receiver
is also muted while measuring its remote audio through a silent analyser graph.

The existing default host-producer/pen-receiver branch stays available.
`HostRTCReceiver` uses a fresh owned Chrome profile/process and records the
actual executable hash, not only its launcher. Existing bounded nonce/SDP/ICE
signaling is reused. The receiver decodes real video pixels into ordinal values,
requires increasing distinct markers, H264/Opus progress and eight data echoes.
Encoded frames or RTP counters alone cannot satisfy the pixel check.

`--remote-send-actions` is an explicit native-only measured X7 CPU mode. It
cannot mix GPU, another SKU or four-direction claims. The collector requires:

- Actual PenMppVideoEncoder progress beyond120, no native failure/fallback log.
- The same owned GPU **service process** maps bundled encoder/MPP libraries and
  opens `/dev/mpp_service`. GPU service does not mean Mali GPU rendering.
- Independent host H264 decode, dynamic ordinal pixels, nonzero generated audio,
  connected peers and bidirectional data; recent markers match source progress.
- Closed PDM/MIC OFF throughout, no physical capture consent/started logs,
  bounded PSS+SwapPss/headroom guards, and empty encoder sessions after stop.

No disputed V4L2 plugin is used. Native source/library/fixture hashes are bound
in the existing runtime/package and trial receipts; all current collector and
served fixture hashes were independently rechecked after cleanup.

## Observed X7 Result

`independent-send-meb-20261020-a` passes, restored=true. Native encoder logs
output1 and121. One final sender observation reports131 encoded640x480 frames;
the corresponding receiver observation reports132 decoded frames and an ordinal
of144 versus146 source paints. A later independent host verification reports147
decoded frames and149 distinct ordinal observations. These asynchronous counters
are **not** frame-conservation or actual FPS measurements.

Both ends connect, negotiate H264/Opus and complete8 echoes. Host audio RMS is
about0.0138. Native service PID/birth, bundled libraries and active MPP FD are
observed. Eight protective resource snapshots total241679..246543KiB PSS+
SwapPss, with zero SwapPss; minimum MemAvailable is372044KiB. These are sampled
observations, not an absolute peak, engine comparison or sustained-memory gate.

Review found that the parent receipt still described the legacy720p file even
though the sender never reads it. The final collector explicitly records the
generated640x480/15fps source and marks that file unused. Fresh trial b passes
with the same AMR: native reports1/121, one sender/receiver snapshot131/131 and
later host verification146 decoded frames/149 ordinal observations. Its resource
range is242777..247239KiB PSS+SwapPss, still zero SwapPss; minimum available
memory372244KiB. Trial a is not relabeled to the corrected metadata/source hash.

All synthetic streams stop and native encoder sessions return empty. Host Chrome
exits0; a separate process-group check finds no live owned peer. Browser,
Weston/supervisor, forwarding and fresh8450 are removed; stock MiniApp/CaptureFrame/
rkaiq births match the native-probe baseline. PDM is closed/MIC OFF, crash count
stays0 and existing taint4096 is unchanged. No modules, user-profile sites,
firmware settings, Douyin or paid cloud game are involved.

## Evidence

Final full `npm test` exits0 with `check_repo: all checks passed`, including the
real sender/receiver validators, media dispatch, CLI isolation, signaling and
actual ordinal decoder. Private log `logs/independent-send-final-npm-20261020.log`
SHA256 `65a7014320853fc0017ed6b2a4b96357286c8eaee9aaad473a62c1ac67f4f9d1`.
Host-only trial b separately binds its source/fixture inputs and verifies they
remain unchanged. Native probe/library and AMR ABI/dependency/manifest checks
pass; this does not mean the entire vendor MPP library ran under ASan or that
the engine was rebuilt. Existing optional packaging warnings remain.

Private root `/srv/wpe-build/chromium-pen/`:

| Item | SHA256 |
| --- | --- |
| `diagnostics/native-codecs-meb-current-20261020-a/receipt.json` | `be2c73ccb467e6639d3649b38c596c318ab5567fda3b34ec1fecbbeefcf4c025` |
| `diagnostics/independent-send-meb-20261020-a/receipt.json` | `ccfaea54571efa72b19fef6884e9267c62d2750fc33c967b28d48f1f4a32ad1f` |
| Final `diagnostics/independent-send-meb-20261020-b/receipt.json` | `9cf8f7a0b05cdae1564cfe3e5458ee6a2d3fc5ff035c5b9c4c96b8f9852a3948` |
| `diagnostics/synthetic-send-host-20261020-b/receipt.json` | `3f6e92b821b5a32e956b53c12ea000f2ed18d004bb8d844d1c59e403c52bbd06` |
| `diagnostics/legacy-host-receive-regression-20261020-a/receipt.json` | `d0ba2e2279954cc1b1f21435d037cf268966d3c6ee4d75193d00a8adca86905a` |
| `packages/miniapp-qsfm7046/8001779591038450.1_0_0.amr` | `4bed9bbc6151166ebf5c87e640265d3e415bf3837a28d2c70790a7dd7b2414d4` |

Same28bd7bffbc6c engine/3b54c955 CPU runtime/087983f91f0b JSAPI, separate
diagnostic600s AMR. Computer Chrome151.0.7922.137 executable hash is recorded;
its browser binary is a host test tool, not part of the AMR. Source-bound host
fixture trial b and the legacy720p receive fixture both pass; host-only results
never substitute for the actual Pen MPP run above.

```sh
python3 chromium/tests/miniapp_rotation_trial.py \
  --serial MEB0400008900794 \
  --archive /srv/wpe-build/chromium-pen/packages/miniapp-qsfm7046/8001779591038450.1_0_0.amr \
  --output /srv/wpe-build/chromium-pen/diagnostics/<new-owned-trial> \
  --media-actions --media-native-only --remote-send-actions \
  --remote-media-host /usr/bin/google-chrome \
  --fixture-directory /srv/wpe-build/chromium-pen/fixtures-pen-send-20261020
```

The receipt binds this LAN test URL to192.168.100.110:49154; another network
needs a new explicitly built package/server binding, not a hidden fallback.
No TURN/Internet, loss recovery, long duration, real-device-source transmission,
other orientations/SKUs/GPU, HEVC encoding or public sandbox/license/patent
acceptance follows. Full adaptation remains active.
