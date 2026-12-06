# CHERRY parent-compositor experiment

This is a bounded diagnostic backend, not an accepted ordinary output default.
It preserves the existing rendering provider and private Wayland input path.
The system Weston remains the only KMS submitter; the browser owns a child
surface below Falcon's existing surface. It never selects, commits or disables
a physical plane in this mode.

## Evidence and boundary

- CHERRY has a running system Weston and Falcon uses `WLNativeWindow`.
- The native child-surface prototype rendered approximately 950 frames in 45
  seconds. A system-compositor screenshot included the complete pattern.
  Only the system Esmart0 plane remained active; host and boot were unchanged.
- This establishes the compositor connection, not a Chromium flicker fix.
- The trial currently validates an observed native-window layout. Unknown
  layouts are rejected. It is not a new production firmware/model whitelist.
  A portable surface discovery interface is required before general promotion.
- No physical flicker acceptance is inferred from DMA-BUF or DRM screenshots.

## Presentation and ownership

The private Weston waits its existing rendering fences, then a single worker
copies/rotates the finished linear buffer into one of three size-sealed memfds.
This adds a bounded final-frame CPU copy and must be measured. The host imports
these as `wl_shm`, not GPU DMA-BUFs, so it cannot retain a Mali allocation past
the producer lifetime. The empty input region leaves native input unchanged.

`wp_presentation.presented` advances the private compositor frame. A separate
`wl_buffer.release` permits slot reuse. The protocol validates session,
generation, geometry epoch and monotonically increasing frame serials. It fails
after two seconds without completion, not by reusing a live buffer. Existing
display leases still withdraw the child surface on system takeover.

The build requires `CHROMIUM_PARENT_SURFACE_TRIAL=1`; manifest and marker bind
the backend, and ordinary packages reject it. GPU, format, kernel, boot, device
tree and system libraries are unchanged. CPU and GPU still use the same parent
presentation protocol; no runtime CPU fallback is introduced.

## Current checks

- ARM64 backend compile with `-Wall -Wextra -Werror`: passed.
- ARM64 JSAPI syntax check: passed.
- Protocol/rotation tests with ASan/UBSan: passed (non-PIE host runner).
- Real Chromium integration and physical static/scroll flicker: pending.
