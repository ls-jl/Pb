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

## Requested Package And Installation (2026-11-29)

The subsequent explicit packaging request approved merging the current platform
baseline (`refactor/browser-platform@f7e4b81`) beneath this UI. The merge preserves
the bounded allocator, GPU ownership and Bluetooth/audio behavior; experimental
GPU upload reclamation remains disabled in the ordinary package.

The actual ARM64 build exposed two issues not certified by the earlier syntax
check: raw capsule-slot indexing and an incomplete address-field type in popup
adoption. These are fixed with `std::array` and the owning control header, without
relaxing compiler safety checks. The capsule build has a distinct license-audit
profile; the sole GN input change is adding `pen_capsule.h`. Upstream notice
bytes and the previous audit profiles are unchanged.

Completed checks: actual engine compile/link; 71 engine patches and dependency
replay; production dependency graph; fresh platform and GPU helper builds;
complete upstream notice discovery; runtime/source binding; AArch64 dependency
closure; glibc 2.31 provider check; and the standalone AMR launch contract.
Capsule, toolbar lifecycle, progress/layout, permission indicator, control-update
and theme tests pass, including their focused ASan/UBSan cases. This is not a
release regression or physical UI/media acceptance.

Ordinary offline test package (no log-upload credentials or diagnostic port):

```text
8001237796221269.1_0_13.amr
SHA256 ee1668da88e03417e7461289d683215c2929fd5fd46602d0d28b2b6eb0481ae5
Installed engine SHA256 2746775eecffdcca978111627f966a47f29109ff9a79041041f00c7b3eb27102
```

Orange, Y02, Y02-1 and Y07 all acknowledge installation and match the admitted
manifest, engine, launch contract and JSAPI code/data/symbols. The existing
installer-transform verifier checks firmware SONAME/RUNPATH rewriting rather
than treating a renamed/rewritten JSAPI as byte-identical. Existing data-file
digests are unchanged. Y02-1 had no data directory before installation; the
installer created an empty directory, independently checked as genuinely empty.
Temporary uploaded AMRs are removed, boot identities are unchanged, and no
browser process was started for this install-only batch.

Private build and installation evidence is retained under
`/home/ls-jl/.cache/chromium-ydp-trials/capsule-ui.EF9W6gPY` outside Git. Failed
verification attempts remain there alongside successful read-only rechecks;
they are not overwritten or counted as hardware failures. No version bump,
main merge, push, publication, firmware change or device gameplay was performed.
Physical alpha/blur, animation, native IME and input acceptance remain pending.
