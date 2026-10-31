# GPU WebRTC Hardware-Recovery Regression

Follow-up: the [52-patch MPP repair](CHROMIUM_RTC_MPP_REPAIR_STATUS.md) now passes
this Y07 H264 case against a same-collector51-patch control. The frozen failing
evidence below remains; it is not rewritten as a successful trial.

2026-10-23; repository baseline `0d54156`, unchanged51-patch engine. This batch
adds and executes independent H264/Opus/DataChannel fault coverage. It **does
not fix or accept production RTC hardware recovery**. The complete adaptation
goal remains active; the next engine change must repair the decoder lifecycle.

## Controlled Source And Guardrails

- Only AArch64 Y07 `7G12000010905426` receives fresh app8450 installations/input.
  Orange is read-only; no phone/ARMv7, WPE8449 or existing user data is touched.
- Same raw engine `15240b345f0676319a735babdd17bcb10703d4e9f2c1f9323b9de2c18f14c8dc`,
  runtime `pen-m150-15240b345f06-b58da8b00c6dfe92`, JSAPI `fa06c046b4c7`
  and qualified7a2c capture tool as the ordinary-MP4 recovery batch.
- Existing-node Mali/scoped/direct-MPP, native supervisor/spawn,600s diagnostic
  deadline. No driver/KO, memory policy, refresh setting, codec implementation,
  production flag or engine ELF is changed; no runtime `run.sh` is introduced.
- The independent host sender uses verified323-file GStreamer1.24.6 tooling,
  coded640x360/15fps H264 and generated Opus. Neither endpoint captures a local
  camera/microphone; the receiver's retained WebAudio graph measures decoded
  samples and outputs silence. This is not acoustic-output acceptance.
-720 finite Annex-B access units are derived using FFmpeg AUD insertion from
  the existing host-generated48s stream. Every packet and independently decoded
  timestamp/color reference is recomputed; no system plugins are mixed in.
- One trusted click creates one PeerConnection and one offer. A second ordered
  DataChannel batch is sent after the fault. There is no page reload, peer
  replacement, renegotiation, software-forcing flag or cloud-game/live site.

The H264 addition preserves the original HEVC sender's pipeline,10fps timing,
300-frame/45s bounds and default eight-message behavior. H264 has explicit15fps
timing and bounded900-frame/70s limits; the extra eight-message probe is one-shot.

## Two Actual Trials

Both runs reuse the same AMR SHA256
`6b0de545e30a78f21b75fa13347fbb8f288f38af7130e534855ac2be58c1257d`,
retained under `chromium-artifact-archives/gpu-rtc-recovery-20261023-ad/`.
Only the controlled receiver/observer is corrected between trials.

| Receipt directory | Actual result |
| --- | --- |
|`gpu-rtc-recovery-y07-20261023-ad1`|Collector latches a transient ICE `failed` state before later candidates; no RTP progress and **zero GPU fault requests**. Not a GPU failure reproduction.|
|`gpu-rtc-recovery-y07-20261023-ae1`|Trickle ICE connects; actual MPP starts. One GPU-service fault restores WebGL, but RTC permanently selects software decoding. Hardware-recovery gate correctly fails.|

The corrected fixture records bounded connection history and uses the existing
finite connection deadline rather than latching an early transient. It retains
the observed `connecting -> failed -> connecting -> connected` history and19
host/one receiver candidates. mDNS, site isolation and browser network policy
are unchanged. Invalid messages, duplicate tracks and stale sessions still fail.

Before injection, GPU3457 has official MPP maps, a live owned MPP device,
`PenMppVideoDecoder frames=120`, and `output=dmabuf cacheable_requested=0`.
It reaches240 before the fault. Decoded packed RGB and retained DRM video
pixels match the host color oracle. The two-state color pattern is not a unique
optical frame ID or proof of all-frame pixel consistency.

One deliberate `Browser.crashGpuProcess` exits that GPU with11. Browser3408,
Weston3388, supervisor/session and page token stay unchanged. GPU2220 restores
Mali WebGL resources; post-restore shader frames advance independently. The
finite native observer records three actual MiniApp observations:
`gpu/epoch1 -> busy-lost/epoch2 -> gpu/epoch2`. Retained shader pixels agree.

The unchanged RTC peer/tracks remain connected: H264 decoded673 frames and
presented649 by the final observation, Opus receives2412 packets with positive
decoded energy, and all16 ordered DataChannel messages are echoed. Audio/video
timestamps and counters progress without a backwards sample. These counts are
functional observations, not frame-rate/performance or post-fault video-pixel
acceptance; the post-fault hardware/pixel phase does not complete.

The decisive regression is the actual log message
`Decoder falling back to software decoding.` after the injected loss. New
GPU2220 has Mali but no private MPP maps, initialization or frame reports.
The browser stays GPU-composited; this is **video-decoder fallback**, not an
automatic restart into the CPU browser profile or a total WebRTC disconnection.

## Engine Root And Next Change

The pinned production `RTCVideoDecoderAdapter::Impl::OnDecodeDone()` treats
non-aborted decode errors as permanent `Status::kError`; `Decode()` then returns
`WEBRTC_VIDEO_CODEC_FALLBACK_SOFTWARE`. The existing ordinary-MP4 recovery in
`WebMediaPlayerImpl` does not apply to this live RTC adapter.

Retrying its old raw GPU factories pointer is insufficient:
`MojoGpuVideoAcceleratorFactories::CreateVideoDecoder()` rejects a lost context,
while `RenderThreadImpl::GetGpuFactories()` renews factories on the renderer
main thread. A follow-up must obtain fresh factories on the correct sequence,
replace decoder/shared frame resources safely, request/resume at a keyframe,
bound recovery attempts, and reject late callbacks after close. Non-MPP errors
and normal upstream fallback behavior must not be globally disabled. That fix
requires a new patch, build and same-workload hardware comparison; none is
claimed here.

## Tests, Evidence And Limitations

Full `npm test` passes for both frozen collector versions, including existing
native ASan/UBSan. New tests execute sender methods, AUD parsing, one trusted
peer, ordered16-message/session rules, retained audio graph, idempotent close,
continuity rejection and pre-ADB refusal. A real host-only preflight creates an
H264/Opus offer and exits0. `npm run check` retains the optional cnpm advisory.
Runtime ABI/dependency/archive/source checks pass; no engine rebuild occurs.

Private root: `/srv/wpe-build/chromium-pen/diagnostics/`.

| Record | SHA256 |
| --- | --- |
|`gpu-rtc-recovery-y07-20261023-ad1/receipt.json`|`b2248824381837c99f70e2ea2a8b55c97e75fe8d54f4af804a65ea815784aa6b`|
|`gpu-rtc-recovery-y07-20261023-ae1/receipt.json`|`8a0f2323ca54c093312559eb9d44f8d6e287b2b77adfcb92e6db064712c21d45`|
|`gpu-rtc-replay-20261023-ae.json`|`74e8fc5c302f32844419508181f94bfa8423dff4975419d17bc3c5e97238b04f`|
|`gpu-rtc-after-20261023-ad.json`|`bef955399de8654ae7bfa3dee656c3d5eccf2baf2ddd2998ed8c5986108b90e9`|
|`gpu-rtc-final-20261023-ae.json`|`2755c6b1325ed317ec6c1c2a3b979332881bb98f4f5cc70cffd4557991775ad6`|

Final-source full-test log SHA256:
`f30449b66250e76d64605f9aae49cd99e1c7cc13f2bfe88332d50a192cbc380f`.
Replay binds every archive payload, actual probe/fixture snapshots, native MPP
evidence, frame/peer continuity, renderer wire records, shader pixels and the
explicit software-fallback failure. Both failed trials and observer drafts stay
preserved; no hardware rerun is used to hide an observer correction.

The first observer wrongly requires exit0 from an intentionally failing trial's
host sender; actual exits are0/1. The terminal asynchronous host event is not
journaled by the old wrapper, so ae1's exact terminal reason is unproven and no
normal-sender-exit claim is made. The second observer wrongly requires Orange's
foreign plane to be empty. The final audit preserves PenChat973/plane75 instead
of closing another app to obtain a green result. Future collector work should
retain terminal host events and make producer/consumer shutdown ordering explicit.

Owned media/processes, app8450, transfer directories and forwards are closed.
Y07 browser planes are detached and GPU is suspended/utilisation0. Both boots,
MiniApp273/89 and2000/1295, cfg, stock modules, crash counters and taint0 remain
unchanged; no new recognized kernel fault is found. Existing MiniApp deleted
JSAPI mappings remain observable, not force-unmapped or hidden by a framework
reset. Source/SDK, sealed artifacts and user data are preserved. Verified
duplicate-only cleanup removes602566610 expanded bytes plus129940105 temporary
AMR bytes, with root reserve above20GiB.

RTC hardware recovery, HEVC/live-stream recovery, sustained media/performance,
Orange GPU enablement, complete IME and public source/license/security gates
remain open. The legacy `gpu-private` label is not a blanket Mali licensing
restriction; this diagnostic/no-sandbox failure batch promotes no public package.
