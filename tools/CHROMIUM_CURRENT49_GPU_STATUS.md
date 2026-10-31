# Current49 GPU UI, IME And Backpressure

2026-10-23. This batch verifies additional real requirements of the full
Chromium adaptation goal; it does not replace that goal with a performance
diagnostic or claim the remaining stutter is fixed.

## Bound Build And Method

The existing49-patch engine remains
`b4f9490990c7409ce8e1fbbb0d04fe1bdfbf0e2b80205fe7494d8c1c87823217`,
JSAPI9bf5 and runtime `pen-m150-b4f9490990c7-9b0f84830d0b83c5`.
No new Ninja run, production source, driver, refresh, memory, fence, queue or
media-policy change occurs. Matching earlier full host tests/CLI check are
revalidated against unchanged inputs, not reported as a new npm test execution.
Both new packages repeat85-ELF ARM64 ABI/closure and JSAPI provenance checks.

Only AArch64 Y07 `7G12000010905426` runs, with measured568x1210/framework180 and
built-in Mali. Orange is authorized but absent. The explicit gpu-v1 visibility
reader remains an experiment; both packages use real scoped Mali page composition
and native supervisor/cooperative hole, not CPU fallback or run.sh. App8450,
fresh independent data,600s diagnostic lease and local loopback fixtures leave
WPE8449, user data and kernel/modules unchanged. Diagnostic/capture/CDP packages
are not ordinary/public-release acceptance.

## Four-Direction Native UI

Fresh physical actions pass in native/90/180/270 relative modes. Portrait panels
are568x1210 with80px toolbar; landscape panels1210x568 with44px toolbar. Actual
Mali/WebGL progress, process maps, scene gates and retained marker/aspect checks
pass in every session. Inspected screenshots include upright native controls
and the real eight-tab menu, not only a geometry model.

- Both portrait directions create eight logical tabs, refuse a ninth, select
  first/middle/last, close active/inactive entries and retain correct selection.
- Tabs/menu remain mutually exclusive; outside dismiss consumes the touch.
- Portrait2x3 and landscape3x2 grids open the actual native panels; settings
  children scroll, privacy cancellation preserves state, themes switch both ways.
- English/Chinese controls and navigator language change in all four directions.
  This is not a new HTTP Accept-Language or every-setting behavior test.
- Interrupted horizontal menu swipes leave page input unchanged; all stopped
  comparison images report pixel error0. No optical/every-frame tearing or
  menu-FPS claim follows these functional checks.

The UI collector deliberately calls owned stop after Home, recording
`cleanup_stop_observations=[signalled]`. This run is **not** another Home-only
lifecycle pass. The separate input run below provides normal Home evidence.

## Four-Direction Real System Input

All12 actual textarea sessions pass: eight owned confirmations and four owned
cancellations. Each direction requires an actual cross-site iframe target,
physical focus, request/session identity, maxlength32 and collapsed UTF-16 caret.

1. Public pinyin/candidate keys insert trusted `abc中` into the focused child.
2. Physical backspace deletes to empty; owned Done does not restore old text.
3. Reopening and committing `q`, then owned Cancel, retains the applied preview
   according to the existing incremental-edit contract.

The parent field remains unchanged, exactly three requests open per direction,
no global backend competes, and request/input ownership returns after each
terminal. The measured public keyboard reference is byte-verified; each language
toggle restores the original system layout. No DOM value setter/private IM_PANEL
method is used. Final registered Home reports `host_stop/143/shutdown=orderly`.

Natural firmware Confirm, noncollapsed selection and composition metadata remain
unaccepted. These runs use MiniApp-owned Done/Cancel and cannot demonstrate those
other capabilities, arbitrary rich editors or phone/SMS field compatibility.

## Current Trace Backpressure

The previous ten-second input trace is replayed, without starting another page.
Unlike the older direct-control capture's preserved CPU-clock rejection, this
capture passes the unchanged strict full pipeline reader: all349 native frames,
frame-bound fence handoffs and349 fence-worker CPU/wall samples validate.
Neither missing shader timing nor invalid CPU samples elsewhere become zero.

Existing predecessor-release/ACK and swap readers are reused with only an
explicit analysis-path argument; their queries and safety rules are unchanged.
Current data records:

| Stage | P95 | Maximum |
| --- | ---: | ---: |
|Playback to previous source-buffer release|16.717ms|19.316ms|
|Release to Browser ACK|0.077ms|0.139ms|
|Browser ACK to GPU OnSubmission|6.348ms|73.675ms|
|GPU OnSubmission to finish|0.047ms|0.771ms|
|GPU finish to Viz ACK|1.203ms|5.387ms|
|Received compositor frame to draw|31.870ms|98.777ms|

For native frame43/backend771, the73.675ms ACK dispatch span overlaps73.534ms
of one93.223ms GPU Scheduler RunNextTask plus0.105ms of a Mojo task;0.036ms is
unaccounted. The whole long task's valid thread CPU is37.121ms, not CPU apportioned
to that overlap. This trace lacks GPU-command/shader categories: the task's
internal command or cold-compilation cause is **unproven**. Historical shader
ancestry is not silently assigned to this new task. An auxiliary GPU-origin
inventory records347 invalid short-task CPU readings as unknown; successful
fence-worker validation does not certify every GPU thread clock.

Of349 frames,309 overlap pending swaps and286 have an explicit throttle check
on the actual Viz thread. Frame44 records pending limit1,98.777ms receive-to-draw
and98.565ms pending-swap overlap. These are source-bound dependency/queue leads,
not permission to fabricate ACKs, release scanout early or increase queue depth.
The rare long GPU task does not explain all steady latency: all original
distributions and failed performance gates remain. Next investigate avoidable
composition/preparation work and presentation pacing with correct ownership;
do not repeat rejected fixed-window/NONBLOCK/finish-clock trials unchanged.

## Evidence And Final State

Under `/srv/wpe-build/chromium-pen/diagnostics/`:

- `current49-functional-source-inputs-20261023-a.json`:532 frozen collector/
  fixture inputs, SHA256 `437492abb89b308ca411b84133f5bcb9f3611aa219cd6c9619a7a222f6d93b61`.
- `current49-gpu-chrome-y07-20261023-a/receipt.json`, SHA256
  `57a542f5bc044ed77cde693d0dc13b84fb9a285a68ae7386e7ac7ba5193dbce4`.
- `current49-gpu-ime-y07-20261023-a/receipt.json`, SHA256
  `3899172f10935163c1d7b05b130956af8841b895eb0a523f180bc972e3098c9d`.
- `input-queue-full-pipeline-20261023-a.json`,
  `current49-release-ack-20261023-a.json` and
  `current49-swap-backpressure-20261023-a.json` retain exact source/trace IDs.
- Independent archive/source/result/live cleanup audit:
  `current49-functional-final-audit-20261023-a.json`, SHA256
  `f311bb30ffb6adbcd3cb365cbf07277e023e52ae157207cf71c461a4d3bce8eb`.

Both sealed AMRs, receipts and source bindings remain under
`/home/ls-jl/dictpen/chromium-artifact-archives/current49-functional-20261023-a`:
chrome SHA256 `257f6164607c0e4216b7df8d04e9b56b71ae3cf3c469c0e996eb503322386a38`;
IME SHA256 `bee1c4faa9c13c7e005d4e61bf85b9fe9fac2d09bbee1d7fc4c41b1d444855d3`.
All696 manifest payload entries/package match, with the runtime manifest bound
separately. Verified staging cleanup removes1,204,284,864 logical bytes.

Independent reads confirm unchanged boot/MiniApp273/birth89/taint0, sole MiniApp
DRM client/master, plane75 FB0/no CRTC, no owned8450 process/package/forward and
GPU suspended/utilisation0. Sources, SDK, canonical runtimes, rollback and evidence
remain; root reserve is30GiB. Performance, natural/range/composition IME, current
media/ordinary-package, Orange, sustained, optical and public/security gates stay
open. Chromium is not permanently substituted for WPE; the full goal is active.
