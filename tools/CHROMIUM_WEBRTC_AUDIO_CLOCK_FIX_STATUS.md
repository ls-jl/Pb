# Native WebRTC WebAudio Decoder Clock

2026-10-20, follow-up to `CHROMIUM_WEBRTC_AUDIO_CLOCK_STATUS.md`, based on
`bf41c48`. This batch repairs the reproduced receive path, not complete browser
adaptation or public release. Context-level resource lifetime remains a gate.

The later `CHROMIUM_WEBRTC_CONTEXT_OWNERSHIP_STATUS.md` binds the clock to native
context state and verifies retained close/suspend/resume on X7 CPU. It preserves
these0370 results as historical and does not promote broader GPU/context-quality
or other-SKU lifetime acceptance.

## Implementation

`0370-webrtc-webaudio-decoder-clock.patch` changes only Chromium's
WebAudioMediaStreamAudioSink implementation/header. A live native WebRTC remote
audio track obtains a shared MediaStreamAudioRenderer proxy through the existing
production factory. The proxy is started, but **never played**. This preserves
the normal pull-driven NetEq/remote-track callback chain while the upstream
paused renderer outputs silence. The webpage's WebAudio graph remains responsible
for processing/output; there is no hidden HTML element or site-specific script.

The existing factory selects the track creation frame's audio device and shares
its renderer with ordinary element playback. The sink owns one proxy reference,
releases it on track-ended notification or destruction, and ignores duplicate
starts/ends. Local capture tracks, ended tracks and missing creation frames do
not acquire it. Factory failure does not leave a start reference. No Play,
SetVolume, capture permission, source constraint or physical mixer change is
added. No driver, MPP/media wire protocol, GPU or MiniApp geometry changes.

## Tests And Remaining Lifetime Boundary

The source-bound sanitizer test replays the patch against the exact pinned
Chromium revision, verifies three upstream file SHA256 values, extracts actual
sink constructor/destructor/clock/ready-state methods and the unchanged upstream
SharedAudioRenderer class, then runs eight ASan/UBSan cases. Factory/device/GC
boundaries are substitutes, not a whole Blink/proprietary-library sanitizer run.
The old production sink fails the new start-reference assertion; the fixed
methods cover duplicate termination, destruction, two consumers, playing-element
handoff, local/ended/no-frame cases and failed factory ownership. Actual proxy
methods never issue an audible Play on behalf of the clock.

An initial harness lacked the real Persistent wrapper's pointer conversion;
its compile failure is retained, not counted as a product defect. The corrected
source-test receipt is `diagnostics/webaudio-clock-source-20261020-b/receipt.json`,
SHA256 `3fb268c66a12c3e9844943091b6b4a10b2673b26878273cf0556a299ab4c3859`.

**Do not call the full AudioContext lifecycle fixed.** Source inspection shows
AudioContext.close stops its destination but a still-reachable source node can
retain its provider. Constructor-time clock ownership also needs validation for
an unused/suspended context. The next batch must test retained nodes, suspend/
resume, explicit context close and shared-element handoff in the real browser,
then bind cleanup to the context owner rather than relying on garbage collection.
Track-ended/destructor/Home checks below do not prove those cases. No native
clock or provider may be stopped while another consumer still owns it.

## Rebuilt Candidate

The local six-job/one-link build finishes in56.1s. All39 patches replay, the
11027-target production dependency gate has no Shell/test-support dependency,
and runtime ARM64 ABI/closure checks pass. The first assembly correctly refuses
the stale default platform stage; the second explicitly selects the byte/source-
verified `platform-capture-owner-20261019` used by the control runtime. No stale
manifest is edited to make it pass.

| Artifact | SHA256 |
| --- | --- |
| Unstripped engine | `038c449c40c005881345bc2e940f5ddeb59fb8533109698d93e0fb0b44912805` |
| Packaged engine | `04fb67029c9b7c3c2dbd9344d7ccea6cfe38f0b4fb0e5c6fd84eb935e35a2d53` |
| Runtime manifest | `cf55da3a65e31d9beaec83760cb5d9f6991d72d1468aa465c35e592a6e07ae8e` |
| Diagnostic8450 AMR | `e8f3565aa89ba7965c64027b2b948dc916515c9062929fab569dd58536a78c3c` |

Private runtime: `/srv/wpe-build/chromium-pen/runtimes/pen-cpu-m150-038c449c40c0-3b54c955`.
AMR: `packages/miniapp-4dq7zbgw/8001779591038450.1_0_0.amr` under the same private root.
JSAPI remains d143 and the frontend, settings, Weston, MPP and all other ELF/
resource payloads match the preceding diagnostic control. Exact AMR comparison
allows only pen_browser, regenerated runtime/ELF reports and their verified
manifest size/MD5 certificates to differ. Receipt
`diagnostics/webaudio-clock-package-comparison-20261020-a.json` SHA256:
`00bf780c8a96c4675b40c6fb720b0e1751ce20009939e289fdf6892071d89682`.

## X7 Hardware Acceptance

Measured ARM64 X7 only, CPU/native960x266, fresh8450 data. The sealed synthetic
HEVC/Opus source and independent native sender are unchanged from the failed
control. Physical touch starts playback; no local camera/microphone is used.

The fixed WebAudio-only trial passes MP4/MSE/WebCodecs before independent RTC.
Its2second trace records209 Renderer/RenderData/NetEq/remote-source/sink callbacks
where the failed control had zero, while WebAudio still pulls788 times. Opus
samples advance to593280 and observer energy is nonzero. Video pixels/MPP and
eight DataChannel echoes also pass. The normal-element regression records210
native callbacks in the matching window and passes the same media checks.
These are functional samples, not acoustic, latency, throughput or CPU/memory
nonregression acceptance. The fixture's callback count alone is not decoded PCM.

| Private receipt under diagnostics/ | SHA256 |
| --- | --- |
| `webaudio-clock-fixed-meb-20261020-a/receipt.json` | `a39d08f4ff874ed71e3df3c921de9c1ab883ec6111df760c90a7ab28da9cf7c5` |
| `webaudio-clock-element-meb-20261020-a/receipt.json` | `433cd0e77fd6f3d8127ff093a5a3089cea616af0c4185aaa0a86f0b1ce8f21f5` |
| Untraced repeat `webaudio-clock-fixed-meb-20261020-b/receipt.json` | `a098da328f037ad6ebead8b44543d62b3c4185f0250177f05ad86d91cf11e4c5` |

`npm test` passes with the new actual-method sanitizer checks and existing
trace/export, native media, keyboard, supervisor and packaging checks. Startup
remains the native ELF chain, not run.sh. The package is diagnostic/private,
not ordinary-package or public-release acceptance. WPE8449 remains the default.

The untraced repeat again receives real Opus samples (582720) and nonzero energy,
HEVC pixels/MPP progress and eight data echoes. Independent final audit verifies
all three restored trials, empty encoder sessions, closed PCM/camera/MIC OFF,
absent8450/owned servers/forwarding/browser/Weston/supervisor and disabled plane75.
Stock MiniApp/CaptureFrame/rkaiq identities, crash count0 and baseline taint4096
are unchanged; no Mali node/module is present. Audit
`diagnostics/webaudio-clock-final-cleanup-20261020-a.json` SHA256:
`e1cac569ce78161b7d7a1e22e4d18ed65505c4dc5159845ed63268669cbb7a14`.

Only byte-verified duplicate expanded runtime stages were pruned to preserve
the build reserve. Their sealed AMRs, canonical runtimes, source, SDK, logs and
rollback files remain. WPE/user stores and MI6 were not modified. No offline
Y07, GPU, rotated-IME/media, sustained performance, context-
close lifecycle, acoustic quality, kernel ABI, license/patent or sandbox gate is
closed by these native-X7 CPU samples.
