# Chromium 1.0.13 invited beta

The ordinary AMR keeps app ID `8001237796221269`, the installed data paths,
and the existing GPU admission policy. It includes the firmware, allocator and
read-only audio evidence from `293ec8b`. No raw boot range is uploaded. The
interested tester can turn off startup diagnostics before launching the browser.

- AMR SHA-256: `6eb54181474cb0dcdc48b24f00bbca973b436fdd936a657e89215306f6c8c954`.
- Replayed 68 Chromium, two ANGLE and two WebRTC patches in an isolated overlay.
  The rebuilt engine matched the 1.0.12 engine byte for byte. The separate
  Bluetooth development source and outputs were not used in this package.
- The source-bound launch contract, runtime contents, notice bundle, AArch64 and
  glibc 2.31 provider closure passed. The assembled runtime presented with a real
  glibc 2.31 AArch64 loader under QEMU/Weston Pixman, not on 2.31 hardware.
- The available `npm test` checks passed across the completed script segments
  after correcting obsolete host fixtures. Supplementary launch-HTTPS and
  update-catalog suites passed. Opt-in checks requiring additional kernel or
  driver source inputs were not counted as passes.

| Device | Actual hardware/runtime evidence | Production HTTPS |
| --- | --- | --- |
| Y02 | Mali-G52/WebGL2 pixels, four orientations and touch, H.264 MPP and running ALSA; CPU-off launch, touch, menus, keyboard open/cancel and site permissions | All four startup segments acknowledged in the launch window |
| Y07 | Same GPU/media and CPU UI checks; covered control-center taps did not reach the page and the first tap after dismissal did | Three startup segments in the launch window; touch summary acknowledged on normal launcher reopen |
| Orange | Offline; not installed or tested | Not tested |

Both instrumented tests used an independent temporary Profile, restored the
ordinary AMR and verified browser, forwarding and module cleanup. The captured
media showed actual decoder selection and continuous frames; ALSA `RUNNING`
does not certify audible output. The ordinary Y02 package also reached ten
tabs, restored the original tab order/navigation/selection and completed a
manual production update check without installing an update. Hardware camera/mic
capture, official keyboard confirmation, live WebRTC, long-battery firmware and
64 KiB GPU are not certified by this run. No server release or public sandbox
approval is implied.
