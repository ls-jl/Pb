# Repository Cleanup Audit

## Scope And Method

This pass inventories maintained MiniApp, JSAPI, embedder, platform, runtime,
shared/GPU helpers and script sources, and checks their build/overlay entry
points. The inventory of these eight directories contains 415 code files and
53,549 lines; this is not a claim of exhaustive line-by-line proof.
Top-level Chromium Python builders and packaging policies, input-method/media
entry points and the test runner are also inspected. Upstream Chromium, SDKs,
generated binaries and licensed third-party sources are not cleanup targets.

Reference counts are candidate discovery only. GN/overlay inputs, CMake source
collection, registered callbacks, virtual overrides, dynamic symbols, CLI entry
points and regression actors must be checked before calling code dead. Existing
unrelated worktree changes are retained. No Git commit or push is performed.

## Changes

- Remove the no-op App destruction override and stale viewport/constructor
  template comments. Framework destruction is inherited; application launch and
  page lifecycle forwarding remain intact and are exercised by the JS fixture.
- Remove unreachable binary-only branches from the copy-worker and GBM-layout
  builders: both already require `--rga-source`. Validate that source first and
  always bind its receipt, headers, library and notices. Historical receipt
  validators remain available; historical manifests are not rewritten.
- Remove unused imports from three build/probe modules and unused imports of
  legacy RGA constants in the two source-only builders.
- Remove the never-emitted `kIncompleteRelease` issue kind. A directory with no
  AMR still means an incomplete publication, not an automatic server error.
- Avoid repeating ToolButton shape and normal/disabled image-model updates
  when values have not changed. Chromium's ImageButton otherwise recalculates
  preferred size and requests paint unconditionally. Hover/pressed updates still
  reach the base implementation, preserving animation/state side effects.
- PermissionStatusButton only requests paint when visual state changes. Detail,
  accessible-name and tooltip updates are still delivered even when no repaint
  is necessary. Delete the redundant menu tooltip assignment immediately before
  `RefreshUpdateNotice()`, which remains its single owner.

These changes reduce redundant control work; no website FPS, memory saving or
physical latency improvement is inferred from host counter tests.

## Deliberately Retained

- Native supervisor, production Pen Browser, CPU/GPU paths, Mali/MPP ownership,
  fence/cache synchronization, four-direction display and touch calibration.
- Both official keyboard backends, local keyboard editing, event formats,
  request/session invalidation and Home/control-center admission checks.
- Profile/Cookie storage and recovery, extensions, permission controls and the
  update download/verification safety gates.
- Bounded Content Shell/shell-launch diagnostics and experimental policy
  readers that are still consumed by test actors or historical inspection.
  Production launch does not use those shell scripts.
- GPU source-delivery inputs and original notices: incidental source changes
  must not invalidate a reviewed driver/source cohort merely to remove an import.

## Separate Implementation Gap

`Window::BeginUpdateInstall()` currently reports `update_install_unavailable`
after successful download/verification. The native installer code and its tests
are not therefore obsolete: production UI-to-installer handoff remains separate
unfinished work, not something this cleanup removes or silently enables.

## Verification

The new control fixture executes the production setters under ASan/UBSan with
Views/image boundaries. Repeated identical updates must not repaint; changed
count/color/shape/image must repaint, and hover/pressed base calls are preserved.
Permission fixtures also check detail-only accessibility updates. Builder tests
exercise real CLI admission and fail closed on missing source; structural checks
verify the removed branches do not return. These are not ARM64/hardware proof.

ARM64 build and delivery results:

- All 67 Chromium patches replay; ANGLE/WebRTC dependency patches match. The
  production dependency gate checks 12,255 targets, followed by a fresh engine
  link. No Content Shell or test-support dependency is admitted.
- Fresh notices, runtime ABI/dependency validation, packaging and the
  content-bound current-source standalone launch contract pass.
- The ordinary 1.0.7 AMR SHA256 is
  `c4de5cf09962dcb9c2d4b40212da3e1f38c1ee67f583090608d83880e044fb40`.
  It is installed on Y07 and Y02 with unchanged installation-time data hashes.
  No application version bump, release, Git commit or push is performed.
- Y07 passes physical launcher, actual GPU presentation, native address keyboard
  open/cancel, permission-panel entry and orderly Home return. First presentation
  is 1.966 seconds in this single smoke, not a startup-performance comparison.
  No permission grant is changed. Framework/boot/taint remain unchanged; owned
  processes exit, plane 75 is disabled and the initial asleep state is restored.
- Y02 is install-only: no launch, wake, touch injection or functional test.
  Orange is offline, so neither its installation nor regression is claimed.

Full `npm test` completes with exit code 0 and `check_repo: all checks passed`,
including shell syntax, shared synchronization/gesture ASan/UBSan and the
standalone policy scan of 2,372 files. It uses the project Python environment
and the reviewed `PEN_GPU_NORMAL_SOURCE_KIT`; optional separately configured
kernel-source checks retain their explicit skip conditions. The source-policy
scan is not a system-call trace or an independent hardware result.

No WPE data or user site data is cleared or migrated. This short smoke is not
full orientation, media, cloud-game, performance or endurance acceptance.
