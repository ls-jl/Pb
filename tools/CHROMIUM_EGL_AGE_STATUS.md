# Mali EGL Window Buffer-Age Check

## Scope, 2026-10-24

This is a component prerequisite for a future partial-repaint experiment, not
browser performance, physical scanout or complete adaptation acceptance.
In that component-only batch the production engine, shell, backend, packages
and full-repaint policy remained unchanged from `3c72797`. The subsequent
[native region batch](CHROMIUM_NATIVE_REGION_STATUS.md) has its own artifact,
failure and browser acceptance boundaries. Orange remains eligible for CPU/browser testing; its
current absent GPU node is not permission to retry the unsafe KO or change DT.

## Implementation

`tools/diagnostics/pen_egl_age_probe.c` creates two offscreen GBM window surfaces,
128x96 and 96x144. It uses the runtime's hash-verified licensed Mali facades,
compatibility shim and neutral libdrm, with a process-local environment. It does
not install an app, become DRM master, create KMS framebuffers, submit planes,
pause MiniApp, inject input or load modules. Original Mali notices accompany
the isolated temporary payload.

Each surface produces64 synthetic frames. A full-repaint control and an age-
based run use identical current tile values; the latter accumulates two entries
of original damage, matching the pinned Weston renderer. Age zero, out-of-range
age or insufficient history forces full repaint. A fresh window starts with no
history. KHR partial-update receives the repair region before drawing.

After each swap the test locks the actual front GBM BO, waits for a native fence,
performs paired DMA-BUF READ synchronization and checks every RGB pixel against
the reference. It does not use `glReadPixels`, which could introduce a different
resolve path. Orientation is calibrated only on the first full frame, then
fixed. Exported layout must be single-plane linear/unspecified XRGB8888; padding
and XRGB's unused byte are ignored. Fence failure quarantines buffers until
process exit rather than returning unfinished work to the pool.

`chromium/tests/egl_age_trial.py` builds the actual probe with Clang18/AArch64,
records command/source/compiler/ELF hashes, verifies the existing runtime, checks
explicit serial/DT compatibility and requires an idle browser/GPU. Each helper
has a25s deadline. Cleanup checks MiniApp PID/birth, boot, crash count, taint,
modules, DRM clients/state, new kernel diagnostics and GPU runtime suspension.
The controller removes only its own verified-stopped directory.

## Actual Results

Private evidence is under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Case | Result |
| --- | --- |
| `egl-age-orange-20261024-bc1` | Explicit Orange preflight: no `/dev/mali0`; skipped, no mutation or GPU claim. |
| `egl-age-y07-20261024-bc1` | Retained failure in the diagnostic control: `EGL_BAD_ACCESS`; cleanup passed. |
| `egl-age-y07-20261024-bc2` | Corrected query ordering; control and age pixel checks passed; cleanup passed. |
| `egl-age-y07-20261024-bc3` | Final source adds actual Mali-G52 identity and locked-front reuse rejection; both runs and cleanup passed. |

The first control omitted the buffer-age query before `eglSetDamageRegionKHR`.
The local ANGLE validator documents the same precondition, and the pinned
Weston renderer already performs it. The corrected diagnostic queries every
frame, including the control which deliberately ignores age for rendering.
This was a diagnostic bug, not evidence of a Mali/browser failure.

Final Y07 source-bound result:

| Metric | Full Control | Age-Based |
| --- | ---: | ---: |
| Complete front buffers checked |128|128|
| Full repaints |128|4|
| Partial repairs |0|124|
| Age0 / age2 observations |4 /124|4 /124|
| Pixel mismatches |0|0|
| Direct DMA-BUF mappings checked |128|128|
| KMS commits |0|0|

The final helper SHA256 is
`b1ea24cc58d9a5ce7ebce6228afb3c0d9975f1aa0c5e4cf697e26502d36958f4`;
final Y07 receipt SHA256 is
`849893bcd2c76f53daf8d5623953335c4188c7d245ddf2516344b755dd81fd2e`.
The unchanged runtime is `pen-m150-d0872365bfb8-d5e16af3e2f51e86`.
Both original MiniApp identities/boots remain, no owned process or plane is
left, and Y07 GPU is suspended. Orange's foreign PenChat process is untouched.

## Reproduction And Remaining Work

```sh
python3 chromium/tests/test_egl_age_probe.py
/srv/wpe-build/chromium-build/venv/bin/python3 chromium/tests/egl_age_trial.py \
  --serial 7G12000010905426 \
  --runtime /srv/wpe-build/chromium-pen/runtimes/pen-m150-d0872365bfb8-d5e16af3e2f51e86 \
  --output /srv/wpe-build/chromium-pen/diagnostics/egl-age-NEW-UNUSED-NAME
```

The optional Makefile target `pen_egl_age_probe` also accepts explicit cross
compiler/sysroot/library flags; it is not added to the default host tools.
ASan/UBSan tests exercise the actual damage/pixel helper and reject corruption,
wrong orientation, unknown age/history and malformed/overstated receipts.
Those tests are not a sanitizer build of the proprietary driver or browser.

Full `npm test` exits0, including the registered helper/receipt tests, existing
native sanitizers, runtime/ABI and source/patch gates. Its log is
`/srv/wpe-build/chromium-pen/logs/egl-age-tests-20261024-bc.log`, SHA256
`a7607788bf358394706d8860975278b6da0173db2ad93a1d4d2db932ce38c61a`.
The focused final receipt tests additionally reject negative counters.
`npm run check` exits0 with the existing optional cnpm recommendation and Node
deprecation warnings; its adjacent `egl-age-check-20261024-bc.log` SHA256 is
`c9d34ca7a07dc6abccbff1d17b0e69dbb83e2f022f2ed0e89c8d51dc636ef10d`.

The observed device ages cover0 and2, not every valid age. These small synthetic
clear workloads do not certify full-panel rendering, shaders, Chromium damage,
buffer import, rotation, KMS synchronization, frame pacing or memory savings.
The shell still damages its whole mapped surface and the backend still repaints
the whole output. A future bounded browser experiment must address both, retain
full repaint for uncertain geometry/history, and pass real pixel/lifecycle and
same-device performance gates before changing the default. No such promotion
or new AMR build occurs in this batch.
