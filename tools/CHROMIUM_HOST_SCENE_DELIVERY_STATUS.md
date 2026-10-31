# Host Scene Completion Delivery

2026-10-20, follow-up to `CHROMIUM_ALSA_CAPTURE_RECOVERY_STATUS.md`, based on
`d513d72`. This batch changes the MiniApp JSAPI's scene publication, not the
Chromium engine, capture permissions, ALSA, codecs, GPU, geometry or JS timers.
The full adaptation objective remains active.

## Reproduced Handoff Delay

The previous actual-source send control lost capture authority at
observed_age_us500629, while native file IO itself took93us. A completed UI
observation was cached but not published until the next200ms JS heartbeat;
the100ms Chromium reader could then encounter the unchanged500ms expiry edge.
Old clear evidence cannot safely be rejuvenated or treated as a new observation.

The actual production Observer test reproduces this legacy API sequence: UI
reads advance from1010 to1210, but the published timestamp remains1010 until a
later heartbeat. At1511 the old publication is expired although the newer
observation is available. This is a controlled scheduling reproduction, not
proof that every device scheduling interruption has the same cause.

## Production Change

- Observer optionally delivers completed reads through a caller-supplied reply
  dispatcher. Legacy keyboard polling remains unchanged.
- Native UI/framework reads still run on the main UI Looper. Publication posts
  back to the original JS caller's exported `Looper::myLooper()`; it does not
  capture JSContext, page/native browser objects or create another thread.
- A scene observer has at most one UI read or undelivered reply outstanding.
  Repeated requests cannot build an unbounded reply queue or overwrite an
  undelivered blocked observation with another UI read.
- Delivery selects the latest visibility/config listener, preserves the original
  observation timestamp and recalculates freshness. Cancellation/replacement,
  failed posts/reads and delayed replies remain fail-closed.
- Every write checks current session and stop request. Immediate visibility loss
  still publishes BLOCKED. Replies cancelled/replaced before delivery are
  dropped, and consumers independently reject a foreign session header. No
  stale native browser object is used; this is not a new cross-process atomic
  session/publication transaction.
- Unchanged scene bytes are not rewritten. Normal200ms heartbeat requests the
  next observation; its completed result publishes without another heartbeat.
  No fsync, faster timer, worker thread or freshness-threshold increase is added.

The SDK context-specific `getJSLooper` helper was not verified in the inspected
firmware libraries. That preliminary variant was built but never installed.
The selected public Looper export is verified in the actual X7's mapped
`/usr/lib/libJQuickBase.so` and exercised by the real package. Private symbol
receipt `diagnostics/scene-delivery-symbols-meb-20261020-a/receipt.json` SHA256:
`3c279bad80c0c4d79d4ea3eb51c92b29292154bb89d3215b3dd8dc74b1824fbf`.
Firmware libraries remain private inspection inputs, not repository payloads.

## Isolated Build

| Artifact | SHA256 |
| --- | --- |
| New JSAPI | `d143554fbc8e27b1d90f190be0f6af8e166c4dee20971b4906ca4b1e56523be2` |
| JSAPI build manifest | `956cfc1de275af1deaf9e839edf5f67a590b62ff39485bd668b76226e46336ba` |
| Ordinary CPU AMR `packages/miniapp-2yadanl9` | `36216b8f1d52aa76d3b29bc49ed3e7990bdd38f2d40b8608da833c0030bb94f0` |
| Control AMR `packages/miniapp-n6ekwl49` | `4fbadc2ea5ef5c2277cb0ce7659c9164736760c8857b6c468550041a1ea2eeca` |

Both packages use the same c31b engine/runtime, frontend and settings. Comparing
every AMR payload permits only the native JSAPI and its manifest certificate
size/MD5 to differ; those fields are verified against actual bytes, not ignored
as arbitrary manifest changes. Comparison receipt
`diagnostics/scene-delivery-package-comparison-20261020-a.json` SHA256:
`4f0dd3bba4a5b62c0a8a0203d1258cb2e5644ffbf78f2b0c788fb6e469115099`.

Build uses the local ARM64 SDK, six compile jobs, a new stage path and automatic
JSAPI source/toolchain manifest; ABI check passes. Runtime ELF/closure and no
Shell/test-support identity are inherited unchanged, not relabeled as a new
engine build. Private CPU8450 remains separate from WPE8449 and user data.

## Tests And Measurement Boundaries

Actual production Observer ASan/UBSan tests cover the legacy lag, delivery before
the next heartbeat, original timestamps, latest listener/visibility, bounded
pending queues, cancel/replacement, read/post/publication failures and clock
regression. Existing scene geometry/private-file and keyboard-observer tests
also pass. This is not an ASan execution of proprietary firmware or its Looper.

The optional ordinary-package observer is a120-second native read-only process,
with explicit serial/PID/birth/executable ownership and cleanup. It neither
grants capture nor changes canonical state. New authority_observed metadata
distinguishes the independently read authority and raw scene; only matching,
valid, clear, fresh values enter age summaries. Complete READY/STOPPED logs are
required. Missing/stale/incoherent data cannot become zero-latency success.

Reported ages are the first coherent observation of each publication at20ms
polling, not continuous freshness, exactly atomic snapshots, input-to-photon,
audio quality or performance acceptance. The preliminary control-a predates the
collector's summary method and is retained separately; matched trials use the
same frozen collector and probe inputs.

## Native X7 Matched Cohort

Three control runs (b/c/d) and three candidate runs (a/b/c), all ordinary CPU
app8450 on `MEB0400008900794`, pass actual camera/PDM -> native MPP H264/Opus ->
independent host receive/decode. Complete collector input hashes match across
all six and remain unchanged on disk. Both packages use the same engine and
source settings; no Pen CDP or browser framebuffer capture endpoint is used.

| Run | First-seen P50, ms | P95, ms | Maximum, ms | Unique publications |
| --- | ---: | ---: | ---: | ---: |
| Control b | 178.713 | 195.488 | 368.194 | 129 |
| Control c | 177.647 | 197.020 | 218.502 | 129 |
| Control d | 178.069 | 197.342 | 207.291 | 127 |
| Candidate a | 13.763 | 24.371 | 31.094 | 129 |
| Candidate b | 13.673 | 25.352 | 208.390 | 130 |
| Candidate c | 14.018 | 23.583 | 31.413 | 129 |

No run records a sampled expired-clear scene, observation regression, native
authority loss before the first explicit Stop, or ALSA read/recovery/short-read
warning. Each verifies more than120 native encoded/host decoded frames, decoded
PCM progress and eight echoed DataChannel messages. Sampled owned PSS+SwapPss
is256186--256773KiB in controls and255549--257181KiB in candidates: these are
protective sparse media observations, not evidence of a memory optimization or
full performance nonregression. Candidate b's208ms maximum remains visible;
completion delivery does not make either Looper immune to scheduling delays.

All six finish with native Stop/Home and verified cleanup. This does not replace
long-session acoustic, synchronization, game/scroll performance or physical
scanout tests. The old failed ALSA control remains failed; successful short
controls here do not disprove its earlier failure or certify every500ms window.

Private cohort `diagnostics/scene-delivery-matched-cohort-20261020-a.json` binds
individual receipts, sealed AMRs, frozen inputs and metrics. SHA256:
`539d2594ec1f2436bb362d7c7c0cddabf15d5a43b1f33d9c5cf91f0458fe8ca3`.

## Privacy, Keyboard And Exit

A separate current-package ordinary capture trial passes Deny/ungestured retry,
Allow with actual PCM/camera owners, native Stop, control-center revocation and
Home during active capture. The independent observer sees fresh BLOCKED scenes
while the input gate is still1, with observation ages about1.6--22.1ms; these
denials are not500ms-expired clear publications. It records no sampled expired
clear scene or timestamp regression. This is the known X7 physical gesture, not
arbitrary future firmware/window support.

Two other current-package physical launcher/menu/global-IME/power rounds pass:
natural system Confirm then Cancel with the unchanged owned address. Ready is
1.274/1.244s; power cleanup0.755/0.745s, exit74. This does not certify Chinese,
OOPIF or selection/composition on this native binary.

| Private receipt | SHA256 |
| --- | --- |
| `scene-delivery-privacy-meb-20261020-a/receipt.json` | `7611988507ee40a4720f5f8173aef48db933139a5fe70d90ff7d0282b216887c` |
| `scene-delivery-ui-meb-20261020-a/receipt.json` | `f179d584b389b5425cc9d241e5c4f1f1daac4fb30ce5ee9b51b57e247d329cb9` |

The independent final audit checks all nine preliminary/matched/privacy/UI
trials' restoration, old fixture/observer PID births, no surviving owned host
receiver/forward, closed camera/PDM/MIC OFF and encoder sessions, absent8450,
no browser/Weston/supervisor and disabled owned plane75. MiniApp/CaptureFrame/
rkaiq identities stay unchanged; MiniApp retains its plane. Crash count0 and
kernel taint4096 remain unchanged; no Mali node or browser-owned GPU module is
present. WPE8449 and user data are not replaced.
`diagnostics/scene-delivery-final-cleanup-20261020-a.json` SHA256:
`0141c2551a28647063c49676c4c8acd8bb0e690b4b05aa1ebe179ecae0b1141e`.

`npm test` passes, including the actual Observer, native probe and summary
negative cases. Frozen full-test log SHA256:
`191a8f1d395fe8b3cb6c914aae61dfea458af041fdb50d34e3413ea2a11e34ed`.
`npm run check` exits0 with existing cnpm recommendation and
http_parser deprecation warnings. AMR build retains existing theme/native-module
warnings. No system npm installation or firmware library replacement is used.

All private receipts/logs are under `/srv/wpe-build/chromium-pen`. Other-SKU/GPU,
long-running capture, composition/range IME, full performance, kernel hardware,
license and sandbox/public-release gates remain separate. No paid game or Douyin
is used; missing `/dev/mali0` does not permit an incompatible KO load.
