# RTC MPP Recovery After GPU Loss

2026-10-24; implementation follows the independently reproduced
[hardware-recovery regression](CHROMIUM_GPU_RTC_RECOVERY_STATUS.md).
The same native-portrait Y07 H264 case now passes, with an unchanged-peer
old-engine control. This is a bounded decoder repair, not completion of the
entire Chromium adaptation or public-release acceptance.

## Production Change

`0500-recover-pen-rtc-mpp-gpu-loss.patch` changes the RTC adapter/header and
grants that adapter specific access to the restricted renderer-main task runner.
Its SHA256 is `e13c3be466d96e2b99db701f85036ec6519079f6f3d8aa9b68efe5727ddc7619`.
The project patch series remains the sole editable engine source; all52 patches
replay exactly against pinned Chromium `d3091a1912a6669eb7bf4afac17352c9c314b04d`.

- Only `kDisconnected` from an actual Pen MPP decoder that already emitted a
  SharedImage enters recovery. CPU output, unrelated decoders and other errors
  retain normal upstream behavior.
- Decoder callbacks have a separate weak-pointer group. Old decode/output
  callbacks are invalidated, queued input/history is discarded, and no new
  compressed frames are queued while GPU resources are unavailable.
- New factories are obtained asynchronously on the renderer main thread;
  decoder construction and support callbacks stay on the original media
  sequence. A late main-thread context-loss observation can retry after100ms.
- The old immutable factory remains the thread-safe capability cache. Active
  decoder factories and replacement frame-adapter resources are media-sequence
  owned, avoiding a mutable pointer read from the decoding sequence.
- Recovery has a5s deadline,30s cooldown and episode IDs. Unsupported factories,
  wrong sequence/type, task failure and timeout fail explicitly rather than
  repeatedly allocating or restarting the browser. Ordinary upstream fallback
  remains available when recovery cannot succeed.
- Successful MPP initialization requests a keyframe before decoding resumes.
  No page/source/PeerConnection replacement, UI reset or CPU-profile switch is
  involved.
- Init completions retain an Impl-lifetime callback plus decoder generation:
  cancelled synchronous callers still receive failure, rather than losing a
  WaitableEvent signal when old decoder callbacks are invalidated. Late replies
  cannot complete a newer recovery or resurrect a closed adapter.

## Build And Host Tests

Local six-job/one-link build completes and relinks the actual production target.
Raw engine SHA256:
`d419397ba1bbd2a23bc5054207d693aa10c89715fc2e987259c87ab82469c4ee`.
Runtime: `pen-m150-d419397ba1bb-79fb798eea2847e1`; qualified r3 platform and
JSAPI `fa06c046b4c7` remain unchanged. No GPU driver, memory/JIT/WebGL/refresh
configuration or media-library implementation is substituted.

New tests execute the actual patch's recovery methods and init/input guards
under GCC ASan/UBSan, with task queues, clock, factory and codec boundaries
mocked. They cover positive SharedImage selection, CPU/non-MPP/error refusal,
correct main/media sequences, old-factory retry, support waiting, timeout,
cooldown/clock regression, task/sequence/capability/init failure, resource
replacement, late callbacks and destruction. This is not a fully sanitized
Chromium/vendor build or exhaustive real-thread race coverage.

Full `npm test`, source/patch replay, production dependency, ARM64 ABI/closure,
manifest and package checks pass. `npm run check` exits0 with the existing cnpm
advisory. A fresh engine-bound notice audit finds274 components/282 files;
original license texts and Mali remain unchanged, without claiming complete
public licensing/security clearance.

The independent sender shutdown fix is a separate commit, `fc91093`: stop the
producer before closing its peer, retain terminal events, and require exit0
and a stopped reader for successful trials. Both hardware cases below use that
same collector, source, coded packets, platform, MiniApp and native bridge.

## Same-Workload Hardware Comparison

Only AArch64 Y07 `7G12000010905426`,568x1210/native180, receives fresh8450
installs and input. Each case injects exactly one GPU-service crash, never a
kernel/module fault. No camera/microphone capture, live site or paid game is used.

| Engine | Actual outcome |
| --- | --- |
|51 patches / `15240b345f06`|GPU/WebGL recover; the same RTC peer continues audio/data/video through permanent software decoding. New GPU has no MPP progress; strict hardware gate fails.|
|52 patches / `d419397ba1bb`|MPP is reconstructed on the new GPU, with continuous native decode and matched video pixels. All recovery gates pass.|

Runtime payload comparison finds exactly two changes: `pen_browser` and its
engine-bound notice manifest. Other payloads and MiniApp source/JSAPI are
identical; capture comparison uses the actual ELF hash, not differing runtime
manifest identities. Old raw engine/build receipts and sealed packages remain.

Fixed case: GPU1614 ->4080, unchanged Browser1569, Weston1527, supervisor/session,
page token, one offer, one PeerConnection and two remote tracks. Recovery logs
one begin/ready episode about0.417s apart; this is a wall-log observation, not
input/first-video-frame latency or a benchmark.

Both GPU owners initialize `PenMppVideoDecoder` with low-delay DMA-BUF output,
cacheable0 and the existing consumer4/DPB24 limits. Each reaches120 and later240
native decoded frames, with official MPP maps and actual owned device checks.
The fixed log contains no software-decoder fallback. The current old-engine
control still logs that fallback, despite a clean sender exit.

Receiver video advances126->393 frames, presentation126->376, decoded PCM
578560->1507328 samples and ordered DataChannel messages8->16. Timestamps do
not go backwards. Decoded BGRA and retained DRM video centers agree with the
independently decoded source palette within2 levels/channel, before and after
loss. The two-state palette is not a unique optical frame ID or all-frame proof.
WebGL resource rebuild/progression, retained shader pixels, post-fault input
and native settings also pass. Actual MiniApp observations are
`gpu/epoch1 -> busy-lost/epoch2 -> gpu/epoch2`.

Producer stop, reader completion, RTC/MPP device closure and orderly Home exit
all pass; both host senders exit0 with recorded `stopping` events. The two
non-atomic candidate resource samples are307684/308774KiB PSS, zero SwapPss
and >400000KiB MemAvailable. They enforce headroom, not peak/performance or
memory-improvement acceptance.

## Receipts And Cleanup

Private evidence root: `/srv/wpe-build/chromium-pen/diagnostics/`.

| Record | SHA256 |
| --- | --- |
|`rtc-mpp-recovery-y07-20261024-af1/receipt.json`|`077d444158d0aa4b52c6d087632414189711f4314b6aef412fd8b7f623703481`|
|`rtc-mpp-baseline-y07-20261024-af2/receipt.json`|`09242321a448065d30f4f55e43ef0c2e22ec8453b44b03e70388db15f1c04d47`|
|`rtc-mpp-ab-20261024-af.json`|`b6b4f2e3e1ac033ec5a46630996083e792ea8a31353cf70dcfa4ae9d8bd49f37`|
|`rtc-mpp-after-20261024-af.json`|`c45f1b4f237f3573efa425fc4fc44dd58cab461b2023fe8483649779eb54cb5a`|
|`rtc-mpp-final-20261024-af.json`|`3c762c8e1c018f26c146147a11e295b05bae67930067f6c3320595b39984696e`|

Full-test log SHA256:
`b8dce4353123cd231f9da0ef2311a21516154a42808e786afa909dcaa5c7926b`.
Candidate AMR SHA256:
`826c8cba1d937465afb8c7bb2662c54dad37e28a580762f6de4f0dc1077faecb`;
archive/build receipts are under `chromium-artifact-archives/rtc-mpp-recovery-20261024-af/`.
Independent replay verifies every package payload, exact collector/fixture
hashes, renderer records, native codec evidence, continuity and saved pixels.

Owned browsers/helpers,8450/data, transfers and forwards are removed. Y07 GPU
is suspended/utilisation0 and its browser planes are detached. Both devices'
boot, MiniApp PID/birth, cfg, modules, crash counters and taint0 remain unchanged,
with no new recognized kernel/GPU fault. Orange's foreign PenChat plane is not
reclaimed. No system kernel/DT/boot or driver module is changed. Existing host
deleted-JSAPI mappings are recorded, not hidden by forced unmap/framework reset.
WPE/user data, source/SDK, canonical runtimes and rollback remain intact.
Only sealed-AMR-identical expanded runtime/native staging and the duplicate
temporary AMR are removed; root reserve remains above20GiB.

Repeated-fault endurance, loss during initial/config-changing decode, HEVC,
CPU/VPU fault recovery, other directions/SKUs, optical/performance acceptance,
complete IME and full source/license/security release gates remain separate.
Development package labels do not make licensed Mali inherently private-only.
