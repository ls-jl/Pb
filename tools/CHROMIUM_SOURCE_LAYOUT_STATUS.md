# Client Layout And Gesture-Train Samples

Standalone source location, 2026-10-31: the MIT GBM shim now lives at
`chromium/gpu/mali-gbm-compat.c`. The old path and all hashes/results below
refer to the original frozen inputs, not qualification of a relocated build.
See [source boundaries](REPOSITORY_SNAPSHOT.md).

2026-10-23, follow-up to `8a5e384`. This closes the previous diagnostic's missing
layout/opaque-region and pre-swipe-only observation gaps. It does not enable
direct scanout, RGA output or a new GPU policy; the complete goal remains active.

## Production Diagnostic And Build Inputs

The existing explicit frame trace now samples at most once in each elapsed
bucket: before5s,5-8s and after8s. It reuses client/repaint timestamps; there is
no extra clock read, catch-up burst or ordinary buffer inspection. Source and
scene samples have independent IDs and need not describe the same commit.

`linux_dmabuf_buffer_get()` uses the real pinned Weston10.0.1 private header,
not a handwritten structure. The missing generated protocol header is built
from the existing SDK XML with its host wayland-scanner. New
`platform/protocol_inputs.py` binds the scanner, XML, command and output hashes;
platform recording and assembly both revalidate it. The generated header is a
build input, not another runtime asset. The unchanged libweston ABI hash remains
mandatory. No driver blob, kernel, refresh, fence/ACK, queue or media change.

The diagnostic reports a bounded plane count, actual format/flags and plane0
stride/offset/modifier, plus whether the client's opaque region covers its full
surface. It does not map, duplicate, retain or release source FDs/buffers.
Actual callback ASan/UBSan covers phase boundaries/caps/reset, same-phase
suppression, SHM/DMA-BUF, invalid plane counts, full opaque region and stopped
callbacks. Generator tests exercise the real tool, changed XML/tool/header/
command and output-symlink refusal. Full `npm test` and CLI check pass; existing
cnpm/Node advisories remain, not a warning-free claim.

The same49-patch `b4f9490990c7` engine and JSAPI9bf5 are retained; no engine
Ninja runs. Runtime `pen-m150-b4f9490990c7-0816e4ee43711da5` changes only
`modules/pen-backend.so` versus the preceding source/scene runtime;695 other
payloads are identical. All84 runtime ELFs/JSAPI, source, dependency and ZIP
checks pass. Native supervisor, cooperative hole and scoped Mali remain.

## Actual Y07 Source

Only AArch64 Y07 `7G12000010905426` receives mutations in fresh8450. The native
dense fixture yields three ID-bound source samples:

| Phase | Client / presented frame | Relative to first swipe window | Gesture train |
| --- | --- | ---: | --- |
|0|1 / 1|-442.417ms|before|
|1|61 / 61|1483.965ms|inside|
|2|159 / 159|4464.626ms|inside|

Inside the train is not necessarily while a finger is down; inertial intervals
are included. The phase1 scene is frame60/client60, not source61. The reader
joins each observation independently and rejects an invented same-phase pairing.
Repeated snapshots of the raw log do not become extra observations.

All three sources report568x1210, one DMA-BUF plane, `AB24`/ABGR8888
(875708993), flags0, stride2304, offset0 and
`modifier=72057594037927935` (`DRM_FORMAT_MOD_INVALID`, **not LINEAR**).
Source/buffer dimensions match; buffer transform0/scale1/no crop or destination
override, view0,0/alpha1/no extra transform. Each sampled scene has one
output-member node assigned to primary; native output transform is180 degrees.
Format-opacity hint is0 but the actual opaque region covers the full surface.
Do not equate an alpha-capable format with transparent content or change Widget
opacity without another reason. This is one fixture/layout, not every frame,
page, video surface or device.

Separate read-only `modetest -a -p` binds the actual free overlay75. It exposes
XR24/AR24/XB24/AB24 and LINEAR support, `IN_FENCE_FD`, and only rotate-0 plus
reflect-y. No90/180 rotation is advertised. The earlier non-atomic listing
hides atomic-only properties and must not be used to infer a missing fence
property. No master/modeset/property commit is performed by these queries.

## Regression And Interpretation

Four-direction basic geometry/markers/aspect, real Mali/WebGL/scoped maps pass.
Twelve strokes produce12 starts/12 ends/0 cancels; the settled image samples
pass. Realized scroll range16483px differs from the previous run. Page updates
remain16.678fps/P95 101.5ms: no pacing acceptance or comparative improvement.
The unchanged strict readers validate320 active ID/process-bound fence-wait/
send/receive chains from335 captured native frames. One inconsistent fence
thread-CPU sample is counted unknown and excluded, not clamped or accepted as
valid CPU time. No shader/internal-GPU cause follows this trace.

`INVALID` is an unspecified layout, not proof of a non-linear buffer or the
cause of current stutter. Do not relabel it0, import it as LINEAR into KMS/RGA,
or infer completion from its dimensions. Current GL composition stays intact.
Y07's advertised plane rotations also cannot simply replace its180-degree GL
output transform.

## Next Allocation Boundary

Inspect the real allocation owner's request/return before changing policy:
`ui/ozone/platform/wayland/gpu/gbm_pixmap_wayland.cc::InitializeBuffer` selects
explicit modifiers from compositor feedback or an allowed implicit fallback;
`ui/gfx/linux/gbm_wrapper.cc::CreateBufferWithModifiers` performs a1x1 import
validation before final-size allocation and queries the returned modifier.
Consumer metadata alone cannot identify which allocation branch ran.

The then-current MIT `wpe-drm/mali-gbm-compat.c` translated modifiers2 to the vendor's
older modifier API and drops its flags. The startup probe's small ARGB explicit
LINEAR/map result is not this ABGR window's allocation proof. First bind the
actual request and verify explicit-LINEAR create/import/export and color on the
relevant formats/sizes; do not globally rewrite `gbm_bo_get_modifier()` results.
Then establish source/fence/GBM reference ownership and a bounded rotated-output
candidate, preserving current composition when eligibility is unproven.

## Evidence And Final State

Private `/srv/wpe-build/chromium-pen/diagnostics/`:

- Frozen549 sources `source-layout-inputs-20261023-a.json`, SHA256
  `a5f611725edf76e64f31fcda092e45f5ceafd49bbf7442ac3870fbdd614d91dd`.
- Device `source-layout-y07-20261023-a/receipt.json`, SHA256
  `2af4c41d0aee42ff75697c6977f67c375043d084a580754a4fb41a800910cc9a`.
- `source-layout-analysis-20261023-a.json`, SHA256
  `77329691fd8f50c7a148738319e60ef51aff87ef8f1f7e920c086beb5357dddd`.
- Atomic property dump `source-layout-y07-atomic-properties-20261023-a.txt`,
  SHA256 `d175f7ccebab8d8777c0c72c9d943731dd1aa373abc17549b2eff740d9c6075c`.
- Independent `source-layout-final-audit-20261023-a.json`, SHA256
  `f2cbe07522163fdd6557aaa871aed7a27497920a8bc31829ff9b17784fd5fc95`.

Full host log `logs/source-layout-host-tests-20261023-a.log` SHA256
`e3df8ab99711fb07b7e957be66ecbc874b46cc3ea6d5b669294e013fa5d0fd9d`.
Sealed AMR under
`/home/ls-jl/dictpen/chromium-artifact-archives/source-layout-20261023-a`, SHA256
`27637d878ef514b212822b844256e538455bdef08fdfe94e7dd7ecba017d76ba`.
Verified expanded staging cleanup removes602108404 logical bytes, plus129857865
bytes of a tmpfs archive duplicate checked against its retained sealed copy. Canonical
runtime, source/SDK, sealed archive, raw evidence and WPE/data remain.

Registered Home is host_stop143/orderly. Independent reads confirm original
boot/MiniApp273/birth89/taint0, sole MiniApp DRM master, FB0 on planes75/89/103,
GPU suspended/utilisation0 and no owned process,8450/data, temporary directory,
forward or fixture listener. Root reserve exceeds20GiB. Orange remains absent;
full adaptation, performance, wider media/IME, kernel and public/security gates
remain open. This diagnostic variant is not a blanket private-only GPU policy.
