# Four-Direction Native IME Acceptance

## Frozen 7a24 Candidate, 2026-10-16

`frozen-ime-cpu-20261016-a` and `frozen-ime-gpu-20261016-a` repeat this actual
collector on the unchanged current `7a24f793936d...` engine. Both pass native,
90, 180 and 270 through the menu/72/frame restart path, with 44px landscape
and 80px portrait chrome, corner/circle pixels, physical corner taps and
multitouch replay. These are new version-specific receipts, not inherited
acceptance from the earlier engine below.

Each path completes four natural global confirms and four natural cancels,
exactly two opens per direction, trusted native text changes and authoritative
foreground return. Mali composition, shader/readback/progress and scoped maps
pass in each orientation. The framework/system-keyboard direction stays fixed
while browser display/touch rotates. No permission file, JS value setter or
fabricated terminal peer is used.

The existing scope limits still apply: Cancel attempts an extra Q at an already
full four-unit field. This does not establish discard-versus-keep semantics
after incremental edits. Neither this plain ASCII field nor these natural
global terminals accept arbitrary caret/range/composition or textarea firmware.

CPU AMR: `75ed3c365682d630892ce762277513f5f88177e2e537a21e3df42d64e50f3a24`.
Mali AMR: `0c9eefd649c8f4527793bc97e9e17864defb6ecc27ee00c54dc30d8f65855ddd`.
Both archives contain the exact same stripped engine:
`38d210d633dbd109b5b2d99f5eb2b4e84fbef2b9b21243477cc6375b6465350e`.
The current rotation/WebGL fixture hashes are respectively
`a8fb08a5ad73c796d78fd633e2a85d7d225616eec7d5a6086feb0f1ec08fbc40` and
`b8a688f53b46ae3a05a404bd95ae0c7b02e077f18c9619b2d7aa48a023ce721c`.
Source/overlay, packaging/ABI/closure and full host tests remain checked. This
does not constitute a current-build performance comparison, another SKU, a full
OOPIF/rich-input rotation matrix or public-release acceptance. WPE stays default.

## Earlier Constraint Engine

## Purpose And Implementation

The previous same-engine native/iframe tests did not establish system-keyboard
interaction in portrait. This batch extends the existing rotation collector,
not the display resolver, engine or native input implementation. All navigation
uses the real overflow Rotation page, exit 72, MiniApp frame and native ELF
supervisor. The test then returns to native before Home cleanup.

`rotation-seat.html?ime=1` explicitly adds a bounded synthetic text input. A
normal rotation fixture remains unchanged and has no autofocus. The collector:

- Locates only this diagnostic field through read-only fixture observations.
  Physical webpage taps use current output rotation/crop. Physical system IME
  Q/confirm/cancel use the observed, unchanged framework evdev coordinates.
  Chromium's native focus/TextInputClient remains the production input route.
- Confirms `abc` to `abcq` with actual HTML/native maximum four, exactly one
  trusted native input, then opens a new request and naturally cancels it.
  Each direction has exactly two requests, terminal completion and authoritative
  primary-visibility/input-gate return; permission files are never forced.
- Verifies native 44px single-row and portrait 80px two-row toolbar content
  dimensions, four physical corner clicks, failed-pair multitouch replay and
  captured marker colors/circle dimensions in every direction.
- Refuses occupied test installation/data before mutation. A real collector
  preflight regression checks that existing data is not installed over or
  cleaned. The collector owns and stops its restricted two-file HTTP server.

## Actual First-SKU Results

Both trials use the same engine as the constraints/Mali reports, 20 production
patches, CPU-clean or private GPU runtime and the global system keyboard.

| Mode | Panel | Web viewport | Absolute output | CPU ready | Mali ready |
| --- | --- | --- | --- | --- | --- |
| native | 960x266 | 960x222 | 270 | 1.225s | 2.043s |
| rotate90 | 266x960 | 266x880 | 0 | 1.081s | 2.816s |
| rotate180 | 960x266 | 960x222 | 90 | 0.839s | 1.897s |
| rotate270 | 266x960 | 266x880 | 180 | 1.767s | 2.607s |

- `native-rotation-ime-cpu-20261015-a`: four natural confirms/four cancels,
  no duplicate open, all marker/circle and touch checks pass. Taint remains zero.
- `native-rotation-ime-gpu-20261015-a`: the same eight natural terminals pass.
  Every direction reports GPU composition enabled, valid WebGL shader/readback
  and frame-counter progress. Mali maps only in GPU/Weston, not Browser,
  Renderer, Zygote or utility processes. No startup CPU fallback is accepted.
- Captured circles measure 100x98 in landscape and 98x100 in portrait, within
  the explicit two-pixel raster tolerance; color markers match in all corners.
  These are completed owned-buffer pixel checks, not exhaustive physical-panel
  tearing or scanout-latency measurements.
- Ready values are functional observations, not controlled startup/performance
  comparisons. The GPU observation precedes each IME pair; it is not a second
  full post-IME GPU benchmark.

The cancel case attempts Q at an already-full four-unit field. It proves natural
cancel routing/unchanged page state, not cancellation of a mutated external
editor buffer. Earlier unrestricted control tests retain their separate scope.

## Identity And Validation

- CPU AMR SHA256:
  `108db8350323dea1392059f6923128c59a1e9dc09d478e23299ba8e912981c1d`.
- GPU AMR SHA256:
  `6880f5b1e3f733feba9306269bd52e7cee37d0678ae970297240d8dc6da67cd7`.
- Rotation fixture SHA256:
  `7658f7a75c7988de266eab1193cee82f0ac680283f21dee00628ebd1f5c6eb46`.
- WebGL fixture SHA256:
  `8471179dd0d0839d45ff9f60f651ded684e8ecb130c4aba194a13bfbb6dd1341`.

No engine rebuild or new performance/GPU policy is introduced. The immutable
CPU/GPU runtimes retain the verified engine/ABI/closure identities in
`CHROMIUM_IME_CONSTRAINTS_STATUS.md` and `CHROMIUM_GPU_IME_STATUS.md`. Both AMRs
are assembled with the archived-runtime hash gate and contain one Chromium
engine; startup never uses run.sh.

Full npm test, native module ASan/UBSan, fixture event/geometry checks and actual
read-only preflight tests pass. The first full host run failed because the
rotation preflight imported screenshot-only Pillow too early; the import now
follows data protection checks. The failed log remains retained, not relabelled.
This is not a full Chromium ASan build.

## Cleanup And Remaining Scope

Both receipts restore stock MiniApp 1826/1316. Browser children, owned plane 75,
forwards, fixture server, 8450 installation and browser-loaded modules release.
Unsigned GPU-module taint 4096 is expected and never manually cleared. After
ownership cleanup, a normal reboot restores stock MiniApp 1833/1320 and taint
zero; the GPU trial's recovery.json records the transition. WPE/data are intact.

Artifacts and raw receipts stay private under `/srv/wpe-build/chromium-pen`.
First-SKU/global four-direction plain-input confirmation is now accepted. A
second SKU, real textarea firmware, arbitrary caret/composition, portrait OOPIF
or rich-editor matrix, broad performance, official CPU/VPU and public release
remain separate requirements. The complete adaptation goal stays active.
