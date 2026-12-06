# CHERRY: white flashes during static pages and native scrolling

Observed on the physical panel by the user. **Not resolved.** This is not
limited to keyboard transitions, rotation, Home or screen-off. The following
tests distinguish software plane contents from the final light from the panel.

## Frame capture (2026-12-07)

The tested Pb engine is dev `d981bc4`, version 1.1.3. The ordinary archive
SHA256 is `3059fea7e6533f21d3d86edd29591be6dfe93622891ea26067a80adf085819dd`.
Instrumentation used the corresponding bounded local diagnostic build and
an isolated Profile; collection did not pause scanout, hold a browser frame,
pause animation, or submit DRM state. The ordinary archive was not modified.

The probe identified the live plane/CRTC from the session and checked format,
modifier, dimensions and cropping. It sampled Smart0 and the matching crop
of the system Esmart0 at vblank, using DMA-BUF CPU READ synchronization.
The detailed pass produced 200x64 logical thumbnails but took more than one
refresh for each pair; those captures are not proof against alternating-frame
flashes. The fast pass sampled 100x32 logical positions per plane. A pair
counts only if both reads succeeded, both plane FB IDs remained unchanged,
the next sequence is consecutive, and both reads were fully bracketed by
kernel monotonic vblank timestamps. Excluded pairs are unknown, not passes.

On the original light rotation-settings page the host crop was black while
the browser image showed text and controls. Counting nearly white pixels on
that page would misclassify the background as a flash. A separate dark,
banded local page therefore used fixed four-color reference marks visible at
all scroll positions. Native evdev swipes moved the actual web scroll offset
in both directions. Results on that controlled page:

| Backend | Static valid / 240 | First swipe valid / 240 | Second swipe valid / 240 | Missing color reference in valid pairs |
| --- | ---: | ---: | ---: | ---: |
| GPU | 240 | 240 | 236 | 0 |
| Explicit CPU | 239 | 230 | 231 | 0 |

In all 1,416 qualified pairs, neither browser sample set became all-white or
all-black; the sampled host crop remained black. The first GPU swipe covered
every vblank from 482893 through 483132. In its static window the same browser
FB and same host FB stayed attached for all 240 samples; in the swipe window
the browser FB changed 72 times, while host FB changes did not change the
sampled host pixels. A separate no-pixel-readback observation (450 samples)
kept Smart0 above Esmart0 and reported constant backlight brightness.

This is **not a capture of the composited CRTC or the DSI panel**. There is
no optical recording synchronized to these windows. Kernel-reported plane
state and mapped pixels cannot rule out mixer, scanout or panel behavior, or
a different software state outside the observed intervals.

## PenChat comparison

PenChat local dev `c351750`, `native/lvgl-app/src/platform.cpp` and
`native/camera/src/overlay.cpp`, with its CHERRY installed-package receipt:

- Both applications select independent Smart0 (plane 66) above Esmart0
  (plane 51) on CRTC 65. A different hardware window is not the explanation.
- PenChat's LVGL direct renderer keeps a complete CPU image, flushes after
  the last dirty rectangle, and uploads into alternating DRM buffers. Its
  CHERRY receipt records ARGB8888 and atomic page-flip-event completion.
  It checks completion before writing the next buffer.
- Pb on this path submits linear XRGB8888 with a blocking atomic commit.
  CPU composition alternates dumb buffers; the GPU path locks a GBM front
  buffer, checks render fences, and releases the prior BO after KMS completion.
  The different completion signals are a concrete A/B candidate, not proof
  of premature reuse. Do not replace Wayland or read back the whole web frame.

Next discriminating test: correlate an optical flash with the plane sequence
on the same colored scene. For a retirement A/B, vary just blocking commit vs
explicit flip completion, retaining the old FB through the matching event;
keep the same format, renderer, Smart0, geometry, display lease and page.
Neither switching to a white theme nor weakening the lease diagnoses this.
