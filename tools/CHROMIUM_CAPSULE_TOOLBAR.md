# Native Capsule Toolbar Migration

Source branch: `dev-capsule-toolbar`, based on `beta/1.0.13-regression@2342259`.
Packaging integration merges `refactor/browser-platform@f7e4b81` so the new UI
does not roll back the current allocator, GPU provider, audio, host-input or
session fixes. The older UI scroll/paint implementation is superseded, while
platform F9/F10/F12 ownership, audio-modal gates and security warnings remain.
The local HTML playground is a design reference, not a runtime input.
Application version, appId, profiles, cookies, GPU/MPP selection and host input
protocols are unchanged. No AMR build, installation or release is part of this change.

## Implementation

- `pen_capsule.h` is the production geometry and gesture state shared by Views
  layout and sanitizer tests. The large capsule is at most 540x40; the small one
  is 26px high, fits the complete domain and rises 4px. Normal compact text is
  12px; exceptionally long domains reduce text size rather than truncate.
- `CapsuleAddressField` remains the actual Textfield/TextInputClient used by the
  existing keyboard bridge. Its unfocused display paints scheme, host and clipped
  path separately. It never changes the editable URL to an elided display string.
  The first compact tap expands; editing uses the expanded field.
- Menu and refresh/stop occupy symmetric left/right slots. The menu icon has
  three left-aligned strokes in 18/15/12 proportions. Protocol and tool buttons
  shrink at equal priority, then the path clips continuously without ellipsis.
  Responsive layouts hide the complete protocol, not half of it.
- Circular history controls are on the left, Tabs on the right. Back remains
  visible when expanded, disabled without history; Forward is absent without a
  forward history entry. Controls fold away with the capsule.
- Glass uses bounded compositor layers and native raster, not webpage readback.
  WebContents occupies a stable full viewport; animation does not resize it.
  There is deliberately no old 44/80px reserved toolbar strip. The shared modal
  dimmer covers the full viewport beneath floating controls, including their gaps.
- The menu starts directly with the grid, anchored left at two-thirds width on
  landscape. Portrait uses full width, 2 columns x 3 rows and a bottom fifth gap.
  Tabs remains on the right in landscape. Existing menu actions are preserved;
  explicit site-permission and shutdown entries replace toolbar-only entry points.
  A fixed New Tab footer in the Tabs panel replaces the old overloaded plus button.
  Permission activity/failure and update notification markers remain independent.

## Gesture And Lifecycle

- Initial direction is latched for a scroll gesture; 96px completes shrink.
  Reversal before release unwinds progress, including at the compact endpoint.
  Release below 30% restores large; otherwise snaps small. A short native quiet
  timer handles missing/late scroll-end delivery without viewport reflow.
- A compact pill expands on tap or on reaching the root page top. Native frame
  metadata is observed only for the current primary widget. Pulling downward
  at the already-known top also expands. Mid-page upward velocity is not a reveal trigger.
- Normal transitions use 300ms cubic-bezier(.22,1,.36,1). Direct manipulation
  bypasses interpolation. System reduced-motion policy removes spatial motion.
- Existing F9/gesture hide/restore and Web Fullscreen API ownership are retained.
  No touch coordinates are rerouted through Falcon and no site script is injected.
- Stop, restart, keyboard takeover and widget destruction cancel pending capsule
  work. A menu exit keeps webpage input blocked until its fade ends; a late exit
  callback cannot hide a newly opened panel.

## Verification

Focused source validation (not a release suite):

```sh
python3 chromium/tests/test_capsule.py
python3 chromium/tests/test_toolbar_lifecycle.py
python3 -m unittest discover -s chromium/tests -p test_permission_toolbar.py
python3 -m unittest discover -s chromium/tests -p test_chrome_control_updates.py
python3 chromium/tests/test_chrome_control_theme.py
python3 chromium/tests/check_capsule_views.py --build-dir /absolute/qualified/gn-output
```

The syntax checker uses the existing ARM64 GN command with a temporary overlay
generated from this checkout. It does not replace the shared worktree, objects,
engine or runtime. Host tests exercise production state/geometry and actual
controller callbacks using bounded API seams under ASan/UBSan.

Physical alpha/blur, native IME, multi-touch and visual smoothness remain pending
a later requested binary/device validation. Passing source or syntax checks is
not evidence that an installed browser already contains this UI.

Completed focused checks: capsule state and six viewport geometries; 24 actual
toolbar callback/lifecycle cases; actual panel stack, input isolation and stale
exit callbacks; four loading/progress mutation tests; address-edit preservation;
permission status, theme, control updates, update UI and session-exit regression;
overlay replay/input coverage; and ARM64 syntax/API checks for all three changed
Views translation units. The temporary-overlay compile emits Chromium's existing
unsafe-buffer plugin path notice; it is not a complete GN build or static-analysis
certification. No engine link, AMR, device install, push or release was performed.
