# Real-Capture MPP Encoder GPU Recovery

2026-10-24; repair following `a4697e1` and the reproducible
[negative GPU-loss result](CHROMIUM_CAPTURE_GPU_LOSS_STATUS.md).
The full Chromium adaptation goal remains active. One real GPU-service-loss
case and a separate normal media matrix pass on Y07; this is not universal
driver recovery, sustained throughput or public-release acceptance.

## Bounded Production Repair

Canonical patch `0510-recover-pen-rtc-mpp-encoder-gpu-loss.patch` extends the
existing RTC encoder, not the page or PeerConnection. It applies only to an
already-producing, actual hardware `PenMppVideoEncoder` with I420 shared-memory
input and a Mojo disconnect. Cold initialization, generic codecs, pending
synchronous waiters and unsupported configurations retain upstream fallback.

- Acquire replacement GPU factories on the Renderer main sequence, then verify
  media-sequence identity, native encoder enablement and supported size/profile.
- Bound recovery to five seconds with a 30-second retry cooldown and epoch
  checks. Drop incoming frames instead of growing a recovery queue.
- Separate lifetime callbacks from buffer-pool callbacks. Old input mappings
  stay referenced until their frames retire; old callbacks cannot free or
  requeue buffers into the new pool. Old encoded-output holders are detached.
- Restore current configuration and latest rates. Require fresh hardware encoder
  identity and request a keyframe before resuming. Failure retains ordinary
  software-codec fallback, not a silent CPU rendering-profile switch.

No memory, refresh, Mali, MPP-library, UI, capture-format or supervisor policy
changes accompany this repair. The SDK tree is only the patch authoring/build
tree; the exported patch series is the maintained engine source.

## Source And Artifact Binding

Pinned Chromium revision: `d3091a1912a6669eb7bf4afac17352c9c314b04d`.
The 53-patch production build completes with six compile/one link tasks.
Raw engine SHA256:
`d0872365bfb8d0272693f688bba5ff64d1a7ef5829dd81871a907322533e77a5`.

Runtime: `pen-m150-d0872365bfb8-1505d4600f784c26`.
Compared with the negative baseline, exactly two of 696 payloads change:
`pen_browser` and its engine notice manifest. Platform, JSAPI, licensed Mali,
official MPP libraries and the other 694 payloads are identical.

Y07 diagnostic AMR SHA256:
`0be9e615efb4e4c4c4b698d173653f92a052be28372d17d7ea27f2fd69bc3d83`.
It is isolated app8450, scoped Mali, native spawn/supervisor, system-ask capture,
a loopback fixture, explicit CDP and a 600-second safety deadline. No WPE import,
KO, disputed plugin or runtime `run.sh` is included. WPE8449 remains untouched.
Development diagnostics/no-sandbox are not public security approval.

## Y07 Hardware Results

The positive and negative runs use exactly the same committed collector and
fixture hashes. Only the candidate engine and its bound notice differ.
One owned GPU service is crashed, never a kernel or system service.

| Observation | Before | After |
| --- | --- | --- |
| Browser / supervisor |1485 /1452|unchanged|
| GPU |1537|3655, different birth|
| MiniApp-observed presented GPU epoch |1|2|
| Actual H264 encoder |PenMppVideoEncoder|PenMppVideoEncoder|
| `powerEfficientEncoder` |true|true|
| H264 decoder |PenMppVideoDecoder|PenMppVideoDecoder on new GPU|
| Encoded / RTP-decoded counters |95 /94|167 /163|
| Decoded video callbacks |95|163|
| Decoded audio samples |461824|835584|
| DataChannel sent/received/echoed |8/8/8|9/9/9|

Native recovery begins at `02:33:56.109635`, reports ready at
`02:33:56.742443` and outputs on the new GPU at `02:33:56.757663`.
These log intervals are not an input-latency or frame-continuity benchmark.
The same document, one offer/peer pair, source/remote tracks and connected
transport survive; no page reload or replacement track conceals a failure.
The old baseline instead reported OpenH264 after this identical fault.

The separate no-fault run verifies 24 WebCodecs encoded/decoded frames, encoder
reopen, three color patches per frame with maximum channel error2, VP8/H264
recording and local RTC. Both paused recorders finalize once on native source
end without page `stop()`. H264 RTC retains native encoding/decoding; VP8
correctly uses libvpx. Media is RAM-only, with no saved recording or upload.

Both Home exits are orderly143, observed at 0.967s and 0.915s. Stock camera
G_FMT remains960x720 NV12/stride960; the finite fixture adapts to640x480/10fps.
Physical refresh is unchanged. Capture closes, MIC OFF is restored, and the
Mali device returns to suspended/utilisation0. This does not certify acoustic
quality, camera scene quality, a remote peer, long sessions or HEVC encoding.

## Host Tests And Remaining Gates

The new host fixture executes extracted production recovery methods, event
guards and retained-mapping callback under ASan/UBSan. It covers late callbacks,
timeouts, unavailable factories/profiles, blocked synchronous callers, cooldown,
rate/keyframe restoration, bounded dropped input and owner destruction. Task,
GPU and mapping APIs are modeled; Chromium and the vendor driver are not fully
sanitized by this fixture.

Fresh frozen-source `npm test` passes, including the new test and existing
native sanitizer suites. Its log SHA256 is
`992ece8ce42f51cfd8246261cff8060cadea4a41543bbd213d468a110b83ad46`.
`npm run check` exits0 with the existing optional cnpm advisory. ARM64 ABI,
dependency closure, patch replay, production dependency and notice gates pass.

## Orange CPU Compatibility

Orange `MEB0400008900794` is separately tested with GPU explicitly off, not used
as evidence for this GPU recovery. Its DT GPU node remains disabled; no
known-unsafe legacy KO is retried and no kernel, boot, DT or stock module is
modified. Its foreign PenChat/camera activity is neither stopped nor treated as
quiescent. The previously recorded foreign-plane collision is not reproduced
in this finite run, not declared permanently solved.

Orange AMR SHA256:
`20925b430098ec1e2ae5173209365da5b2a30346b4895b0cd0f8d5bf51eb641d`.
It uses the same runtime/JSAPI, GPU off, a fresh loopback Home and no WPE import.
This is a GPU-capable development runtime selected off, not a CPU-clean release.

| Relative Mode | Panel | Absolute Output/Touch | Toolbar | Ready Observation |
| --- | --- | ---: | ---: | ---: |
|native|960x266|270|44px|1.470s|
|rotate90|266x960|0|80px|1.269s|
|rotate180|960x266|90|44px|1.246s|
|rotate270|266x960|180|80px|1.558s|

All four real menu/restart sessions pass retained DRM marker pixels, an
unstretched circle, exact viewport height, trusted corner clicks and two-contact
cancel checks. Portrait checks cover eight Tabs, first/middle/last positioning,
close/new/ninth refusal, menu replacement and outside-dismiss consumption.
Both layouts pass menu paging interruptions, internal header seams, themes and
en-US/zh-CN; short-landscape Settings are physically scrolled into view. These
checks do not certify every Profile/data operation or natural system IME.

Independent live observation finds actual software composition, `--disable-gpu`,
`cpu-off` and no Mali mappings in owned processes. One non-atomic sample is
202713KiB PSS/zero SwapPss; ready observations above and this sample are not
peak-memory or comparative performance benchmarks.

## Evidence And Final Cleanup

Private evidence is retained under `/srv/wpe-build/chromium-pen/diagnostics/`;
sealed packages remain in `/home/ls-jl/dictpen/chromium-artifact-archives/`.
Independent replay binds every payload and both source series, unchanged
negative/positive collectors, native presentation epochs/process identities,
real encoding/decoding and Orange retained pixels/UI results.

| Receipt | SHA256 |
| --- | --- |
|`rtc-encoder-recovery-y07-20261024-an1/receipt.json`|`be3a7e2360ce75e4413d59a018d074fe1e3c24e7d4f083a0f684ae3f77b8c50e`|
|`rtc-encoder-normal-y07-20261024-an2/receipt.json`|`5a841bd7d369726aff70b33c72ddb5631c3096ba652076ff459ad9bd187150a1`|
|`rtc-encoder-orange-chrome-20261024-an3/receipt.json`|`803468c82666b241ab8578b397d58a99073ec9448289de41ac6e7eb332f48649`|
|`rtc-mpp-encoder-after-20261024-an.json`|`19d1c5c76e018deee44442096c6bd87cb9d1aa3fa924cd05a85660d35e48d2b1`|
|`rtc-encoder-recovery-replay-20261024-an.json`|`b445e48287ab8c846d4ccb9c5e8f966de7c5b945878c469fd057a50d5e339f67`|
|`rtc-encoder-orange-replay-20261024-an.json`|`42dda8da9ce5ed3de91cbe323bf8ebace1ca27502ad83bcee89ec7acae0e37fd`|

Final serial-bound audit finds no owned browser/Weston/supervisor/fixture,
app8450/data or extra forward. Owned planes are detached and MiniApp remains
the sole DRM master; Orange's foreign DRM client stays alive. Both boots,
MiniApp PID/birth, cfg, modules, taint0, crash counters and WPE8449 hashes remain
unchanged, with no new recognized kernel/GPU fault. Y07 stock capture identities,
format, closed PDM/MIC OFF and playback volume are exact. Orange's changing
foreign camera-service identities are recorded, not claimed unchanged.

Byte-verified generated runtime/native stage pruning removes602567350 logical
bytes per package, plus259892453 bytes of duplicate temporary AMRs. Canonical
source, SDK, raw engines, runtimes, sealed packages, rollback and evidence stay.
No framework reset or forced unmap hides previously retained JSAPI mappings;
this is not host dlclose or thermal-recovery acceptance.

Remaining gates include Orange GPU availability, longer independent-peer
recovery, physical/performance validation and the broader SDK-limited IME and
public security/license delivery requirements. This patch does not close them.

## Current53 Sustained Capture Follow-Up

2026-10-24, based on `fd222db`. The same53-patch engine/runtime, qualified r3
platform, JSAPI and licensed Mali/official MPP are reused; no engine rebuild or
rendering, driver, memory, codec or refresh change occurs. Only Y07 receives
the finite workload. Orange stays online for read-only preservation checks.

The fresh diagnostic8450 package uses a1800s session deadline to accommodate a
complete900s source window plus setup/release/Home. Its SHA256 is
`d48a30495e466993ed8b9f13027e3b70f7fc3552d62c3bd33f25fd0b27d615ce`.
The original consent,640MiB group/80MiB headroom guards and the pre-existing
`steady-active-plus-required-release-v2` policy are unchanged. Heap/DOM counters
are read only: no forced GC, allocator trim, heap snapshot or media retention.

Raw receipt `current53-rtc-soak-y07-20261024-ao1/receipt.json` records905.0s and
182 observations. The slight extra interval completes the requested window
rather than accepting a899.99s prefix. Actual camera/PDM feed640x480/10fps H264,
Opus and a fresh acknowledged DataChannel message at every observation.

| Observation | Actual Result |
| --- | ---: |
| Encoded / decoded rate |10.0000 /9.9989fps|
| Encoded / RTP-decoded counters |22 to9072 /22 to9071|
| DataChannel sent/received/echoed |9 to190, matching per observation|
| Group PSS+SwapPss |333003 to367078KiB|
| Maximum SwapPss |0KiB|
| Minimum MemAvailable |391004KiB|
| Post-warm-up peak / sustained memory growth |32009 /30522KiB|
| Raw peak total / named-DMA-BUF FD growth |7 /7|
| Sustained total / named-DMA-BUF FD growth |0 /0|
| Released total / named-DMA-BUF FD growth |0 /0|
| Released memory difference from idle baseline |-8803KiB|
| Released MPP device handles |0 in all three observations|

Every required pipeline PID/birth remains stable. Before/after scope and actual
GPU-feature/WebGL-pixel checks pass, as do normal recording, paused native-stop
finalization and the24-frame encoded color probe. The10fps source constraint is
not a display-refresh reduction or a heavy-page performance result.

The raw FD spike is **not hidden**: independently replaying the exact same
observations with `strict-active-v1` fails its unchanged peak rule. Only the
explicitly selected v2 rule passes, with unchanged sustained/released limits
and mandatory no-new-recognized-export verification. Old strict failures are
not relabelled. Nonzero memory growth near the32MiB bound and the negative
released difference do not prove zero allocations, a universally flat plateau,
unique physical-RAM accounting or an engine memory improvement.

Read-only attribution keeps the same Renderer2636/birth41375146:

| Counter | Warm11.4s | Middle456.3s | Last906.3s | Released |
| --- | ---: | ---: | ---: | ---: |
| Renderer PSS, KiB |98027|115959|129991|99354|
| Renderer anonymous PSS, KiB |24902|41966|55994|26646|
| V8 used heap, bytes |1116896|1278488|1311276|1083392|
| Embedder heap used, bytes |1096088|4533912|8268336|1485960|
| Documents/nodes/listeners |1/26/14|1/26/14|1/26/14|3/56/9|

These overlapping scopes cannot be added or subtracted to identify an allocator
owner. Release includes native Stop and the explicit resource-test page reload;
it is not spontaneous collection on the active page. Growth is chiefly observed
in Renderer anonymous memory, not proof of a Mali export leak or grounds for
blind GPU-cache trimming. Native/cached/collectable ownership needs separate
attribution if extending the window; do not simply raise the32MiB bound.

The saved native log retains its initial unsupported GBM-format attempt, DBus
warnings, stop-time audio socket warnings and user-initiated SCTP close records;
successful native codec output does not make every format path supported.
The ordinary audio-health parser recognizes no PCM recovery/fatal/short-read
warnings in this log; that narrow log result is not gap-free acoustic quality.
No error log is removed to obtain a clean-looking result.

Independent replay hashes every sealed payload/JSAPI, binds all source patches
and unchanged committed collectors/served fixtures, recomputes all182 samples,
and validates the three before/three after released-object snapshots. Live
audits preserve both boot/MiniApp identities, cfg, modules, crash counters,
taint0 and WPE8449 hashes. Home is orderly143 in0.923s; no owned process,8450,
forward or scanout remains. Y07 camera format/stock services/playback volume are
unchanged, PDM is closed/MIC OFF and Mali is suspended/utilisation0.

One separate two-second host sample reads actual `AT_CLKTCK` from each live
AArch64 MiniApp after the firmware's missing `getconf` refuses the first probe.
It observes about0.98% of one core on Y07 and0% on Orange, not thermal recovery,
callback quiescence or a solution for retained SDK DSOs. Foreign Orange services
are still not stopped or claimed unchanged.

Fresh full `npm test` and `npm run check` exit0; optional cnpm/Node advisories
remain. Full host-test log SHA256:
`be7f3ba38e87da2ffb9d7626d52db1f768fba08fc07daf7095331e0359644df8`.
The existing ABI/source/notice-qualified runtime is reused, not described as a
new engine build. Byte-verified staging prune removes602567350 logical bytes
and the129946195-byte duplicate temporary AMR; canonical archives/runtime,
source, SDK, rollback and raw evidence remain, with root reserve above20GiB.

| Private Record Under `diagnostics/` | SHA256 |
| --- | --- |
|`current53-rtc-soak-y07-20261024-ao1/receipt.json`|`6597efa849d211a5939ebf79121a1fb764632748cf9a1b737034a978f8ac0f35`|
|`current53-rtc-soak-before-20261024-ao.json`|`b02f8814fcbd9249a07ef1792c333977494e3c3a549e798aba36b3f3a989c3af`|
|`current53-rtc-soak-after-20261024-ao.json`|`90eb318f1d45cc36e6081b2a003d3081c7ee884c7a26b691eaa6c6af97c80d21`|
|`current53-rtc-soak-replay-20261024-ao.json`|`1dd6793258ea577bb00e1a8a412ad198f5e2e178a1cbd8e464f4d1443295d508`|
|`current53-rtc-soak-strict-control-20261024-ao.json`|`d5e88a2eb58b0a415f7b1a4a688a93874ed48c43edbe076df057b11dea1e6746`|

This closes the current53 **no-fault local** sustained/released window. It does
not certify900s after a GPU crash, independent transport, physical camera/audio
quality, heavy-page pacing, Orange GPU/media, complete IME or public delivery.
The complete adaptation goal remains active; the next new media gate should
use an independent peer or a separately designed post-fault resource window,
not repeat this unchanged local test as broader acceptance.

## Ordinary Independent Four-Direction Follow-Up, 2026-10-25

Based on `2760d3d`; the ordinary AMR `ca20328c7c2f...` and raw438692b5028c
engine are reused unchanged. No new engine/driver, codec policy, refresh or CPU
fallback is substituted. The new external collector extends the same real
camera/PDM sender to one identity-checked GPU `SIGKILL`, not Pen CDP or a local
loopback peer. Only measured Y07 receives the fault; Orange/Y02 stay read-only.

The existing group/executable/session/birth/core-limit guard runs before a
second immediate PID/birth/group check and exactly one signal to that GPU PID.
Browser, Renderer, Zygote, Weston and supervisor must retain their identities.
The next MiniApp-observed presented GPU epoch must be2, control generation1;
new native H264 output must exceed120 on the replacement GPU. A software-encode
fallback, second loss, missing evidence or reconstructed page/transport fails.
This is a bounded test guard, not a pidfd/public privilege-broker acceptance.

The explicit `gpu_loss=1` fixture allows90s instead of the normal30s and keeps
one document UUID, one PeerConnection/offer and actual source/remote track IDs.
After recovery the same host channel sends its one-use ninth echo. No reload,
renegotiation, replacement track or renewed getUserMedia/consent hides a failure.
Receiver RTP/presentation ordering uses the preceding retained-metadata rule.
GPU, microphone/camera utility and native MPP FD ownership are independently
checked; actual hardware-encoder stats are required before and after recovery.

The final frozen-source matrix passes four fresh sessions:

| Mode | GPU PID Before/After | Source Encoded Before/After | Host Decoded Before/After | Host Opus PCM Before/After | Home |
| --- | --- | --- | --- | --- | --- |
| native |1931/1853|411/623|417/734|1375232/2429952|0.657s|
| rotate90 |2566/2515|435/636|440/746|1446912/2481152|0.647s|
| rotate180 |3182/3119|407/597|411/700|1355776/2309120|0.680s|
| rotate270 |3709/3816|408/612|418/720|1379328/2395136|0.679s|

Each PID also has a checked birth; smaller replacement PID numbers are valid.
Every case observes epoch1->2, real native output1/121+ on the new GPU,
H264/Opus and8->9 data echoes with identical original documents/peers/tracks.
Counters are asynchronous observations, not frame conservation or FPS.
Physical native Stop subsequently ends both tracks, releases camera/PDM and
encoder, and normal Home stops the owned session. No PCM recovery/fatal/short
read appears in these short logs; this does not prove gap-free acoustic quality.

The first native/90 functional cases remain separate: their new fault-source
fingerprints were mistakenly nested under the mutually exclusive frame workload.
`rotated-matrix.json` therefore fails at missing metadata, despite restored device
cases. The fixed actual-ledger test covers both flag states; `final-matrix.json`
uses fresh cases whose final collector/helper/fixture hashes match throughout.
No old receipt is rewritten or promoted by manually adding the missing fields.

Source tests execute the actual fault driver with mocked OS/GPU/RTC boundaries,
including owner refusal, a single signal, epoch timeout/repetition, wrong GPU,
changed Renderer/track/peer, software fallback, missing output/MPP and stalled
media. Real C++ setup/URL/data refusal runs under ASan/UBSan. These are not
whole-Chromium/vendor-driver sanitizers. Frozen `npm test`, check/ABI and the
unchanged qualified runtime pass; the check retains its optional cnpm advisory.

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/independent-gpu-recovery-20261025-ch/`.
All owned browser/observer/peer/fixture processes,8450/data and forwards close;
PDM is closed/MIC OFF, native encoder idle and stock Mali suspended. Boot,
MiniApp identity, cfg, taint/crash counter and camera G_FMT remain unchanged.
Foreign applications and WPE/user data are untouched. No runtime/AMR is rebuilt
or expanded cache duplicated; source, SDK, sealed rollback and evidence remain.
This closes the short four-direction independent GPU-loss case, not a long
post-fault resource window, every failure timing, kernel/module failure,
physical media quality, other-SKU GPU/media or public security/license gates.
