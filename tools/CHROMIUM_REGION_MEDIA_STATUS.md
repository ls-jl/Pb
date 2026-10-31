# Bounded-Region Media Regression

## Scope, 2026-10-24

Baseline `0cd4721`, unchanged53-patch Chromium raw SHA256
`d0872365bfb8d0272693f688bba5ff64d1a7ef5829dd81871a907322533e77a5`,
bounded backend `ebe39b65e48b49f7cc7cd1adf33e99ec998f3c6d4c2bca44b068537f1896f274`
and r3 JSAPI. This batch repairs diagnostic transport/observation and verifies
the existing actual browser codecs; it does not change engine, driver, refresh,
memory policy, kernel/boot/DT or user data. WPE8449 remains usable and unchanged.

Y07 uses stock Mali with scoped GPU/Weston loading. Orange has no Mali node,
uses actual CPU composition plus VPU decoding and never receives an unsafe KO.
The complete adaptation and public-delivery gates remain open.

## Test Infrastructure Repairs

- Media using a device127.0.0.1 URL now starts its server on that device, not
  accidentally on the host. A single explicit49153 ADB forward permits the
  host observer to fetch the same served HTML. No certificate/insecure-origin
  override or extra capture grant is used.
- The server streams only allowlisted MP4 names with a16KiB buffer and16MiB
  maximum, rather than trying to fit videos in the64KiB HTML buffer. One range
  implementation handles existing GPU-recovery clips and new media/MSE clips.
  GET/HEAD, clamped/open-ended single ranges, bad/duplicate ranges, empty and
  oversized files, symlinks/FIFOs and owned shutdown have actual ASan/UBSan tests.
- Forward creation uses no-rebind and checks the full serial/local/remote tuple.
  Lost creation responses are cleanup-covered; changed foreign mappings are not
  removed. Native fixture cleanup is still attempted if forward cleanup fails.
- CPU HEVC checks require the actual CPU-clean package, SHM/cacheable output
  flags and disabled software-compositing feature state; GPU requires its own
  package/query and scoped maps. The dispatcher now passes the selected renderer
  instead of a hardcoded GPU boolean. No browser setting is faked to pass this.

The FD observer repair is separately committed as `5cd47c5`. Its three attempts,
250ms complete-census budget and ownership checks remain unchanged; the final
retry is spread16ms after the preceding attempt. Failed scans still fail, never
return partial counts. Bounded path-free error metadata records phase/errno and
whether both owner checks passed. The final-backoff path is fault-injection
tested. The corrected Orange H264 case has94 zero-retry and two one-retry
censuses; it does **not** prove the16ms backoff caused the old failure to vanish.

## Actual Device Matrix

Each successful case runs native/90/180/270 via actual native-menu restarts,
verifies retained geometry/touch and then the indicated workload:

| Device / Output | H264 File And RTC | HEVC Main8 MSE |
| --- | --- | --- |
| Y07 Mali GPU | Actual PenMppVideoDecoder, linear DMA-BUF output, local RTC/Opus/DataChannel and retained RGB/letterbox checks pass. |720p/360p switch, pause/resume, seek, EOS/restart, replacement progress, timestamp/barcode order and two representation scanouts/direction pass. |
| Orange CPU + VPU | Actual PenMppVideoDecoder, cacheable SHM/NV12 output, independently decoded raw header, RTC/Opus/DataChannel and retained RGB/letterbox checks pass. | Same four-direction adaptive workload; original NV12 headers are checked against FFmpeg, actual SHM output/disabled software composition and retained DRM barcode checks pass. |

Media receive-only hardware fields may be privacy-redacted; actual owned MPP
device/library/decoded-frame evidence is required instead of granting camera
access to unmask fields. Same-browser RTC is synthetic media, not a physical
camera/microphone or independent-peer result. No HEVC encoder/Main10/other codec
hardware support is inferred, and this is not video FPS or acoustic acceptance.

## Failures Are Retained

Private evidence is under `/srv/wpe-build/chromium-pen/diagnostics/` and logs:

| Case Suffix | Result |
| --- | --- |
|`region-media-orange-20261024-bf2`| Preflight rejects GPU-capable/off package where CPU-clean is required; no device launch. |
|`region-hevc-y07-20261024-bf3`| Preflight rejects unrelated performance query; isolated GPU package is built, not a weakened check. |
|`region-media-orange-20261024-bf5`| Native H264/RTC pass;90-degree FD scan exits75/ENOENT. Failed/restored receipt remains. The old probe lacks phase detail, so FD churn versus owner disappearance is not retrospectively certified; logs do not prove a browser crash. |
|`region-hevc-orange-20261024-bf7`| Diagnostic still dispatches hardcoded GPU=true, then rejects the actual software feature status. Failed/restored, not decoder or GPU success. A real call-expression regression covers the repair. |

An intermediate full-suite run also exposes a test that still assumes HEVC is
GPU-only. Updated tests preserve isolation and package preflight for both
renderers. Initial replay wrongly includes prior local/non-low-delay decoder
logs in RTC validation; corrected replay proves the prior observed prefix and
checks only its subsequent native window, without weakening low-delay checks.

| Successful Receipt | SHA256 |
| --- | --- |
|`region-media-y07-20261024-bf1/receipt.json`|`edf47c7a760012d5bb9cc593a7d6afbb4389eee02526b77b599efba08e7b704d`|
|`region-hevc-y07-20261024-bf4/receipt.json`|`1b9c7876c2f861fab94447031b266d2d9ef053fdb67f11fb400d201b5bb94f46`|
|`region-media-orange-20261024-bf6/receipt.json`|`db4324b7cd93faf6d08293946e55b7746b016cd8e497f4acac507c652d927e4f`|
|`region-hevc-orange-20261024-bf8/receipt.json`|`fc8d107103745be0b918bd3efc70c6eb32bacefaa7d462b3c658122c24215d8b`|

`replay_region_media_20261024_bf.py` rechecks every sealed payload,32 retained
scanouts,88 decoder headers and192 complete H264 FD censuses. Its corrected
report is `region-media-replay-v2-20261024-bf.json`, SHA256
`174ec9d0ea2a4b686aa854e836ab28b151f6fa006593b18f7ce07b208613fd81`.
Replay adds no new physical or sustained evidence. It does not relabel failures.

## Artifacts And Validation

GPU runtime is `pen-m150-d0872365bfb8-85930a1f2d97d011` (84 ELFs). An isolated
GPU-query-only AMR is in
`/home/ls-jl/dictpen/chromium-artifact-archives/region-hevc-gpu-20261024-bf/`,
SHA256 `5db8d6ee7a701e8c9a0c846897094ab6fc6100928d8d87dda62a594a24aa271b`.
H264 Y07 instead uses the previous bounded-performance AMR; its precise receipt
binds that artifact, not the later isolated package.

CPU runtime is `pen-cpu-m150-d0872365bfb8-e3c5563c2e8057c8` (78 ELFs), with
Mali/KO/disputed decoder excluded and actual VPU/SHM support retained. Its AMR is
in `chromium-artifact-archives/region-media-cpu-20261024-bf/`, SHA256
`1a2b69a3b19ba47866c986c3cb7da342c64f90027b29f1e7acd71e84ec5107f2`.
CPU-clean describes inputs, not sandbox/license/patent/public release approval.
Both variants retain one production engine, ABI/closure/source/notice validation
and independent module sanitizers. Licensed Mali remains conditionally
redistributable, not categorically private; no GPU public gate is bypassed.

Final `npm test` exits0 with all checks, SHA256
`040cae3844ca3b64884dd4172c71ab0fdf063fadc725e7caf3bd5f789e6880f0`
(`logs/region-media-complete-tests-20261024-bf.log`). `npm run check` exits0 with
the existing optional cnpm/Node advisories; log SHA256
`62c7c8d3d37b5cb7f72aa1640c4a5758ea535cad14baea9a2b702dcf482b2806`.
No Chromium engine rebuild was needed.

## Cleanup And Open Boundaries

Fresh final snapshots retain both original boots, MiniApp273/birth89 and
2000/birth1295, foreign PenChat3897, taint0 and crash absent/1. No owned browser,
supervisor, Weston, HTTP server, forward or non-primary plane remains; Y07 GPU
is suspended and inspected playback/capture PCMs are closed. Snapshot SHA256s:
`17be5c7a31fd8dbc251d40b58d1b6cbeb55e13acb0adec701f860c2901504dd6`
and `4849ccc4978941562bff38f5d9adac632861d6e0dd09445f5d71838311a54566`.
No stock process/module, camera format, system kernel or WPE/user data is changed.

Two sealed-identical expanded stages (about1.12GB logical) and their duplicate
tmpfs AMRs are pruned; canonical archives, source/SDK and rollback remain.
Root reserve remains above20GiB. No Douyin or paid cloud-game session is used.

Remaining work includes ordinary/physical and sustained/faulted transport,
real-source/capture and natural IME boundaries, wider data/settings behavior,
heavy-page pacing, Orange GPU availability and public/security acceptance.
CPU-neutral GBM startup logs also show failed default system-DRI searches;
current CPU scope finds no accepted Mali driver. Its dynamic search boundary
needs a separate source investigation, not a claim that this boot used GPU.
The full adaptation goal stays active.
