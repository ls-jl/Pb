# Bounded Client Source And Scene Inspection

2026-10-23, follow-up to `0555a02`. This adds a prerequisite diagnostic for
reducing duplicate Weston composition, not a direct-scanout implementation or
performance fix. The rejected NONBLOCK/event/finish-clock experiments stay off.

## Implementation And Tests

The native shell/backend plugin API becomes `pen_frame_trace_v2`; both modules
are rebuilt and manifest-bound together. The existing capture wire remains v1.
After root-view mapping/transform, the shell passes the live surface/view to
the backend. Inspection is gated by an explicitly active frame trace and the
matching full-output size. At most three source commits and three repaint scene
summaries are logged per window. Ordinary operation does not inspect buffer
resources. Metadata records contain no URL, text, image or FD number.

Source inspection only copies scalar dimensions, viewport/transform state,
SHM classification, format-opacity hint and acquire-fence presence. Scene
inspection counts paint-node output-mask membership and primary-plane
assignments, not per-pixel visibility after occlusion.
Neither path duplicates, maps, polls, retains, releases or modifies a buffer/FD.
Non-SHM is **not** identified as verified DMA-BUF; format/modifier stay unknown.

Actual callback ASan/UBSan tests cover disabled/stopped inspection, missing or
wrong-sized commits, missing resource, SHM/non-SHM, sample caps, invalid output
mask shift and reset. A real open descriptor and buffer reference remain
unchanged. Shell tests execute the v2 callbacks after mapping, including the
existing stale/child/destruction/allocation cases. Full `npm test` and CLI check
pass; the latter retains existing optional cnpm/Node advisories.

## Build And Device Scope

No new engine Ninja, driver, refresh, queue, release, memory or media change.
The49-patch `b4f9490990c7` engine and JSAPI9bf5 remain. Runtime
`pen-m150-b4f9490990c7-eda476d23fc43725` has exactly two changed payloads versus
the preceding standard-direct runtime: `modules/pen-backend.so` and
`modules/pen-shell.so`; the other694 entries are identical. All84 runtime ELFs
and the separate JSAPI pass ABI/closure/provenance checks. Native supervisor,
cooperative hole, default direct visibility and scoped Mali remain in use.

Only measured AArch64 Y07 `7G12000010905426` receives mutations, using fresh8450
and a local fixture. All four direction basics, real Mali/WebGL, aspect/marker
checks and scoped maps pass. The native dense ten-second window records
12 starts/12 ends/0 cancels,18298px realized range and15 stopped-image samples
with error0. Page updates remain17.076fps/P95 101.4ms: **performance fails**.
This single instrumented run is not a matched A/B, ordinary/media regression,
active-memory benchmark or all-frame physical tearing result.

## Observed Source Boundary

The one receipt-bound raw native trace contains exactly three source/scene
pairs, joined to actual client/frame serials1/2/3:

- Surface/buffer/output all568x1210; one visible node, assigned to primary.
- Native output transform2 (180 degrees); buffer transform0, scale1, no source
  crop, no destination override, view at0,0/alpha1/no additional view transform.
- Resource present, non-SHM, `is_opaque=0`, no acquire fence attached.
- DMA-BUF type, pixel format, modifier and full opaque region remain unknown.

Crucially, these first three commits occur451.503/423.862/406.888ms **before the
first fixed swipe injection window**. They establish the initial fixture scene,
not active-scroll-wide eligibility. Copies of the same six lines in later
rotation log snapshots are not additional observations. No fence attached does
not prove the source is incomplete: the unchanged strict pipeline reader
separately validates318 active frame-bound producer fence waits/send/receive
chains from332 captured native frames. No guard or CPU-clock check is relaxed.

Do not enable direct scanout from this partial result. Next establish actual
format/modifier and opaque region, observe graph changes during gestures, and
prove GBM import/reference/fence ownership plus actual plane rotation support.
Test import and lifetime failures before scanout/A/B; do not manually close an
aliased PRIME handle on the shared GBM DRM file or release a scanning source.
Other transforms retain the current composition path until independently safe.

## Evidence And Cleanup

Private root `/srv/wpe-build/chromium-pen`:

- Frozen542 inputs: `diagnostics/source-scene-inputs-20261023-a.json`, SHA256
  `3c70379928701b1a569598036273d0c852c422eec33aa9ca444915311a5f69f7`.
- Full host log: `logs/source-scene-host-tests-20261023-a.log`, SHA256
  `44339ec7dc8345cb222db78b6a1f83f881559a8d7240a89fed178b410948734b`.
- Device receipt: `diagnostics/source-scene-y07-20261023-a/receipt.json`, SHA256
  `7319bad3cfaadcfa95597eb3a6bb8925ae7ebb51591626651f5de0d214f2adb7`.
- Qualified source analysis: `diagnostics/source-scene-analysis-20261023-b.json`,
  SHA256 `c851ebd6e08f75408459031a2aea41a1ca67ec8b167b249561d39da7ac3bdcf3`.
- Strict pipeline and input-phase reports: `source-scene-pipeline-20261023-a.json`
  and `source-scene-input-phases-20261023-a.json` under diagnostics.
- Independent live audit: `diagnostics/source-scene-final-audit-20261023-a.json`,
  SHA256 `84ca83f4933f022216aebf363c84fcc8bbdf882255f2a9d9ba07c86f85fb9060`.

Sealed AMR under
`/home/ls-jl/dictpen/chromium-artifact-archives/source-scene-20261023-a`:
`a2d867696cb5a34d247ab96f73048da84b7893546f54f84aefac318810bb11ed`.
Verified expanded staging cleanup removes602104098 logical bytes, plus129856974
bytes of a tmpfs AMR duplicate after comparing it with its retained sealed copy.
Source, SDK,
canonical runtime, sealed AMR, raw evidence and WPE rollback/data remain.

Final registered Home reports host_stop143/orderly. Independent checks retain
boot/MiniApp273/birth89/taint0, sole MiniApp DRM master, FB0 on planes75/89/103,
GPU suspended/utilisation0 and no owned process, test app/data, temporary
directory, forwarding or fixture listener. Orange remains absent. Full goal,
performance, broad input/media, matched-kernel and public/security gates stay
open; the diagnostic package name imposes no blanket private-only GPU policy.
