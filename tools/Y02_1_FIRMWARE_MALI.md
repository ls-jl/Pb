# Y02-1 firmware Mali GPU route

The measured X7 Pro long-life firmware (4.33.0) has a bound system Mali
device but no system DMA heap. Its original g13p0 Wayland/GBM stack
successfully allocates linear buffers, exports and reimports DMA-BUFs, and
renders with Mali-G52. The packaged g29p1 path falls back to CPU on this
firmware. For EGL, explicit platform selection works; an implicit display
query is not a substitute.

The native owner checks the exact firmware library identities and 4 KiB page
size only in the borrowed-device path without the system DMA heap, then runs
the existing rendering, mapping and framebuffer probe. A successful receipt
bound to the current session, generation and owner PID selects those providers
for Weston and the Chromium GPU child. Browser and other children keep the
neutral runtime. No firmware library is redistributed. This route does not
grant permission to load or unload kernel modules or change the packaged g29p1
path for unmatched devices.

## Focused device acceptance

- Original package on the measured device: CPU fallback.
- Existing-device-only candidate: GL renderer Mali-G52 in Weston, cooperative
  280 x 936 GPU scanout, Chromium hardware compositing confirmed after actual
  first presentation. Firmware libraries were mapped by Weston and one
  Chromium child, not by the main browser.
- Host tests cover policy rejection and binding of the firmware receipt,
  malformed/stale receipts, unchanged packaged startup and CPU fallback.
- Home stopped the owned runtime, and the original package was restored.
  No system library, kernel module or display setting was replaced.
- Other firmware library sets, extended WebGL/video playback and additional
  SKUs were not qualified by this trial.

## Independent g29 Allocator Follow-Up

The separate [2026-11-28 independent-heap trial](Y02_1_G29_SYSTEM_HEAP.md)
tests the unchanged g29 userspace with the same borrowed stock Mali driver.
Adding a temporary, independently owned allocator resolves the native GBM
failure on the measured firmware. This does not replace or remove the
firmware-g13 route described above, and does not expand normal KO admission.
