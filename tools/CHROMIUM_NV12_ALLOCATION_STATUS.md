# NV12 Allocation And Canvas Encoding

## Corrected Failure Attribution, 2026-10-24

The55-patch native RTC receiver check contains both an NV12 allocation error
and a software sender fallback. These are not established as one causal error.
The actual pinned `RTCVideoEncoder::InitEncode` invokes upstream
`UseSoftwareForLowResolution` before creating/initializing VEA. With software
fallback available and the feature enabled, H264 below360p intentionally uses
software for quality. The saved log explicitly records this for320x180.
No `PenMppVideoEncoder` initialization failure is demonstrated by that return.
Do not disable that quality policy globally to manufacture a hardware pass.

Canvas capture separately tries a renderable/mappable NV12 pool, then has an
existing asynchronous YUV readback fallback. `StaticBitmapImageToVideoFrameCopier`
does not itself disable this pool after a failed attempt. The allocation and
retry behavior needs independent evidence; receiver progress does not certify
GPU-canvas hardware encoding or prove that the allocation warning is harmless.

## Finite Offscreen Driver Query

The new `pen-gbm-config-probe.c` executes16 public-API queries/allocations on
verified AArch64 Y07, with existing stock Mali and the exact licensed userspace
binary, GBM facade, compatibility shim and runtime libdrm. The latter is byte-
identical to the SDK library whose original copyright notice is included.
Original Mali EULA/copyright/wrapper notices accompany the owned test files.
Actual loader logs bind those private paths, not merely command-line intent.

For each format, both64x64 and640x480 give the same result:

| Format | Plain `gbm_bo_create` Flags | Declared Support | Actual Allocation |
| --- | ---: | ---: | --- |
| ABGR8888 | 1: SCANOUT | 1 | succeeds |
| ABGR8888 | 5: SCANOUT + RENDERING | 1 | succeeds |
| ABGR8888 | 17: SCANOUT + LINEAR | 1 | fails |
| ABGR8888 | 21: SCANOUT + RENDERING + LINEAR | 1 | fails |
| NV12 | 1,5,17,21 | 1 for all | fails for all |

All failed allocations leave errno0. This demonstrates unreliable declared
support on this exact driver/API case, not proof of errno-classified permanent
unsupported hardware. A usage-aware query alone would still return true here.
It also does not establish the result of explicit-modifier allocation, actual
layout, rendering, CPU mapping, import or scanout. Do not relabel MOD_INVALID
as LINEAR, blacklist NV12 imports or infer H264/HEVC capability from this table.
The successful existing MPP NV12 import/receive path keeps its separate scope.

The native probe never initializes EGL, requests DRM master, creates an FB,
changes a plane, reads screen pixels, loads/unloads a module or switches apps.
Only one BO is live at a time; the owned GBM device/FD close afterward. Six
mocked boundary cases execute the actual C probe with ASan/UBSan, including
bad argv, failed open, wrong node, failed device creation, usage differences
and a lying support provider. This is not whole-driver sanitization. ARM64 ABI
validation passes before the real device run.

## Evidence And Limits

Evidence is retained in
`/home/ls-jl/dictpen/chromium-artifact-archives/gbm-usage-20261024-bu/`, with
controller/logs under `/srv/wpe-build/chromium-pen/`. Device receipt SHA256:
`489cf337c17c99b51bec63d45168d6c26736b830da09429f1730f1721fe6c204`.
Source/binary hashes, transport checks, actual loader output and before/after
kernel/DRM/process observations are retained privately; no blob is added to Git.

Full `npm test` passes, SHA256
`1176275fe4fe3c9adbc6fcd81061cb5bedbc8001b21d07fdfe48c9ed4e542c2c`.
`npm run check` exits0 with the existing cnpm advisory, SHA256
`44a1a30fd2372311f6a987d64868b5528ab8a45a00d25caec9bcc26ee0aa6efc`.
The first host compile's missing include is corrected using the repository's
existing SDK-header approach, without installing new system packages.

The Y07 boot, MiniApp273/birth89, taint0, absent crash counter and module set
remain; the GPU is suspended before/after, capture stays closed, no recognized
new kernel fault appears, and the owned remote files/process are removed.
No WPE/data/AMR/engine, firmware, clock or public-release flags change. Orange
and the third connected serial are not operated by this probe.

## Explicit Modifier And Above-Threshold Followup

The separately built v2 probe tests `gbm_bo_create_with_modifiers` with one
explicit LINEAR modifier at1x1,2x2,64x64 and640x480. This old API has no usage
flags argument; the result explicitly records `flags_known=false`. ABGR8888
allocates at all four sizes, reports modifier0 and one plane. NV12 fails at all
four sizes, again leaving errno0. Thus the real result does **not** support
changing Chromium's1x1 verification rule to2x2 as a fix. A successful RGB result
is not NV12 allocation, import, mapping or scanout acceptance. Missing/failed
BO metadata is not interpreted as a real LINEAR buffer.

The actual C probe also runs seven mocked boundary modes under ASan/UBSan. The
mocked aligned-NV12 success case tests result reporting, not the real driver's
capability. ARM64 ABI and full `npm test` pass; the latter log SHA256 is
`14d83bdd996a0e114d14bc7078dea3f448dc8d1dc7ee3cc3899c59135ca923ae`.
Evidence is retained in
`/home/ls-jl/dictpen/chromium-artifact-archives/gbm-modifiers-20261024-bv/`.
The finite native receipt SHA256 is
`6e4a6b0d7499da2a432ad9e023be10fe589032a0ba307050a03c6f6172fd158a`;
owned files/processes are removed and the same Y07 host/kernel/modules restore.

A separate native-browser case uses the unchanged55-patch GPU AMR and a bound
fixture derivative: only canvas dimensions and its two full-surface fills change
from320x180 to640x480. No codec, quality policy, frame rate or engine setting is
changed. The final received video is640x480 with H264, Opus and8 echoed data
messages; local1280x720 H264 also plays. The generic receive/scanout checks pass,
but they do **not** certify a sustained hardware sender:

- The same NV12 allocation warning occurs.
- `PenMppVideoEncoder ready` and `output frames=1` prove actual initialization
  and one encoded output despite that allocation warning.
- The next parameter update fails at `rate-config`, destroys that encoder after
  one frame and enters the software fallback. This is a new, separate encoder
  control failure, not the below360p quality policy or proven failed creation.
- The final RTC sample has306 presented/305 decoded frames and zero cumulative
  drops; the local sample has15 drops. Neither is a sustained/performance or
  physical zero-flicker claim.

The browser receipt SHA256 is
`eb9fcdd08499e11442dd067e2382b7c3dc15276d2263dfde4493525e2a8ce0e4`.
Actual scoped Mali, native decoder/device and retained scanout observations are
saved;8450, forwarding and owned processes are removed afterward. WPE/data,
MiniApp identity, kernel and original modules remain unchanged.

## Orange CPU/VPU Control

With the user's renewed Orange test authorization, an independent finite case
uses measured AArch64 serial `MEB0400008900794`, not either other ADB device.
The boot still has no `/dev/mali0`; no KO is loaded and no kernel/DT is changed.
This case uses the retained53-patch clean-CPU AMR, SHA256
`1a2b69a3b19ba47866c986c3cb7da342c64f90027b29f1e7acd71e84ec5107f2`,
not the55-patch Y07 GPU package. It is a hardware-path control, **not** a matched
engine A/B, current55 CPU promotion or Orange GPU result.

Native960x266 geometry, four trusted corner clicks, two contacts and cancellation
pass. Local1280x720 H264 and640x480 RTC H264/Opus/DataChannel progress for about
20s each;8 data messages echo. Actual MPP libraries/device and native decoder
output are observed with cacheable SHM output. Final local/RTC cumulative drops
are14/1, not zero. This boot does not demonstrate a hardware sender; its retained
software H264 encoding is not relabeled MPP merely because MPP decodes.

Receipt SHA256 is
`ed90b75eaedc38cb43990a5f8a09458a9932429b39a1457e5b59516b7101ba37`,
under the same evidence root's `orange-canvas640-control/`. The case exits,
uninstalls owned8450, removes its fixture/forward and releases owned resources;
MiniApp2000/birth1295 and taint0 are preserved. No WPE metadata, user sites,
camera, microphone, paid game or unidentified third ADB device is used. This
native-only short case is not four-direction/sustained/acoustic/performance
acceptance. Wider Orange work remains active within the no-kernel-change rule.

## Encoder Parameter-Boundary Diagnostic

The next candidate changes only error observability: on rejected updates it
records readiness, an active flush, native-config validity, current config and
requested config. It includes no page/input/authorization text. No rate clamp,
codec/driver/quality policy or reconfiguration behavior changes. The original
single-frame failure is retained, not relabeled successful.

The diagnostic raw engine SHA256 is
`540b040ad2f0d624439016e76ae4d079ca6192702bfe22b64aa2bd1a74015ac5`;
the55-patch replay, overlay and dependency graph bind that actual rebuild.
Source-bound notice discovery finds274 components/282 original files. ARM64
ABI/dependency closure and package verification pass. Its8450 AMR SHA256 is
`d62a2942ab87835d45bef17bf40ffe3dc3a31384c93f4f01413dfa006a9aa1cb`.
The bridge remains the previously bound `fa06c046...` artifact; stale default
bridge provenance is rejected rather than waived. Initial notice runs reject a
missing report parent and the old metadata profile; the exact matching reviewed
profile is then used. All failed logs remain.

Three finite Y07 GPU runs use this same package and an independent test Profile.
Each has about20s of local H264 and20s of same-browser synthetic RTC, not a
sustained/independent-peer or physical-quality acceptance:

| Run | Receipt SHA256 | Final RTC Frames/Decoded/Dropped |
| --- | --- | --- |
| Unchanged640x480 fixture | `872b5825eff2a3a0dac1cbd439d0577310ed72d6d6b78bb6bb10b0a479b97544` | 307/308/2 |
| Explicit public rate control | `7490e9bde70aa24538631f9c7c39f51a6a7fb3b696fcc5756d4c28c9f6ffc2ab` | 306/307/2 |
| Unchanged-fixture repeat | `83ee6e299460e20eb582bc0efd94723dbe9d009ee489f9c6756a58a3f1445b7a` | 306/300/2 |

All end at640x480 with H264/Opus and8 echoed data messages. Native hardware
output counters exceed300 rather than stopping at1, but the logs also contain
real resize/flush cycles and expected320x240 low-resolution software selections.
Therefore this is not proof of an uninterrupted all-hardware encoder session.
Counters from different sampling moments are not subtracted to invent drops.

The public-rate derivative requests `RTCRtpSender.setParameters` maxBitrate1
after2s and500000 after8s; both calls and `getParameters()` values succeed.
Actual updates are retained in page observations. Neither this nor the normal
repeat produces `rejected rate update` or `rate-config`. In particular, a public
maximum is not proof of the native VEA allocation, or proof of which values
caused the earlier failure. The upstream VideoStreamEncoder skips ordinary
zero allocations even though the lower RTC helper retains a zero-to1 workaround.
An experimental floor-normalization test is kept privately as **unpromoted**;
it is not shipped as a fix for an unobserved input.

A fourth, separately bound public-API control keeps resolution via the observed
`maintain-resolution` preference, alternates640x480/960x720 through8 steps and
serially submits96 rate updates between500000/600000bps. All96 calls succeed,
the controller completes, and native logs contain8 real flush/reinitialize
transitions plus hardware output past frame241, without a software-selection
or rejected-rate log in that RTC suffix. The final received640x480 sample has
313 callbacks/316 decoded/3 drops and8 data echoes. This is a short dynamic
hardware-encoding control, not all negotiation/startup timings or a fix for
the original intermittent error. Receipt SHA256 is
`241245d5869c0e1f12b4ab46883fc8c448641759ab3097d93928230c22e0cb24`;
the exact fixture, generators, source hashes and native observations remain in
`y07-resize-rates/` and the associated binding files. No engine quality,
adaptation, driver or memory policy is globally changed for this control.

The committed sanitizer test executes the actual production `RateMode`,
`NativeConfig`, request and asynchronous-result methods. It uses the actual
native rate/config validator, while codec-level utilities, task scheduling and
client/resource ownership are explicit fakes. It checks legal CBR/VBR updates,
illegal rates/fps/modes, not-ready/flush rejection, deferred result failure,
resize admission/in-flight rejection and failed-session no-op. It tests the
present implementation/diagnostic, not that every rejected call is semantically
correct for all callers or that hardware lifetime/concurrency is verified.

Evidence is retained in
`/home/ls-jl/dictpen/chromium-artifact-archives/encoder-rate-diagnostic-20261024-bw/`.
The pre-extension full `npm test` passes (log SHA256
`d2e566d5b48890f3f1b5919f9ae13e3b27fbf9468f9db88b8c3b30b4857e74ab`);
check exits0 with its existing optional cnpm advisory. The newly registered
actual-method test passes separately and in the final full `npm test`, log
SHA256 `61d2b8b42402294d47be92a4393bec062e80697629722f56c82e98b92d591d65`.
Owned8450/processes/fixtures/forwards are removed after each case, MiniApp and
kernel/module identity remain, and capture closes/GPU suspends. Orange and the
unidentified third device are not operated in this diagnostic batch.

Four old generated runtimes are hash-verified into retained home storage before
retiring their root-disk copies; canonical paths remain links to verified copies.
This frees1180700672 root bytes without deleting rollback/SDK/source/evidence.
Original55 raw ELF/build records are separately retained before rebuilding.
Exact sealed-AMR verification permits removing602573650 logical bytes of
duplicate package assets/native-library staging; the archive remains intact.
The696 runtime payloads are rehashed against their manifests; only the engine
and engine-notice manifest differ from the previous55-patch candidate, with
identical platform/MPP inputs. This is not performance promotion.
The20GiB root reserve and original WPE/user data remain intact.

**Next:** capture/reproduce the actual rejected request, specifically separating
invalid rate/level from readiness, flush and overlapping resize. Preserve the
original failed run and these nonreproducing controls; do not change the floor,
disable quality policy or mark the encoder fixed just because a short run passes.
Keep NV12 allocation separate from working MPP import and encoder control.
