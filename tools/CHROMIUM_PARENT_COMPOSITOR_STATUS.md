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

The first version copied/rotated finished buffers into three sealed memfds and
was tested with real Chromium: native scrolling and keyboard were visible,
511 feedback completions and releases were received, and Home preserved data,
host and boot. It is superseded rather than promoted: a full-frame CPU transfer
adds unnecessary overhead.

Protocol v2 instead imports the fenced linear XRGB DMA-BUF through the system
compositor's advertised linux-dmabuf v3 interface. Import uses asynchronous
`create`, not fatal `create_immed`; failure remains local to the experiment.
The surface buffer transform replaces CPU rotation. Three explicit producer
leases retain GBM buffers until both presentation/discard and buffer release.
There is no CPU frame readback or added pixel copy in this version. The empty
input region leaves native input unchanged.

`wp_presentation.presented` advances the private compositor frame. A separate
`wl_buffer.release` permits slot reuse. The protocol validates session,
generation, geometry epoch and monotonically increasing frame serials. It fails
after two seconds without completion, not by reusing a live buffer. Teardown
detaches and drains the host surface before acknowledging resource release.
A failed drain retains producer buffers and withholds the release proof.
Existing display leases still withdraw the child surface on system takeover.

The build requires `CHROMIUM_PARENT_SURFACE_TRIAL=1`; manifest and marker bind
the backend, and ordinary packages reject it. GPU, format, kernel, boot, device
tree and system libraries are unchanged. CPU and GPU still use the same parent
presentation protocol; no runtime CPU fallback is introduced.

## Current checks

- ARM64 backend compile with `-Wall -Wextra -Werror`: passed.
- ARM64 JSAPI syntax check: passed.
- Protocol/rotation tests with ASan/UBSan: passed (non-PIE host runner).
- Real Chromium integration (v1 SHM): passed; physical flicker not confirmed.
- v2 implicit-layout DMA-BUF integration: real Chromium, native scrolling and
  keyboard passed with 1,843 presented/released frames, no discarded feedback.
  System compositor is the sole active plane owner. Original data, host and
  boot remained unchanged after restoring the ordinary package.
- Final-plane sampling: 240/240 static and 231/240 scrolling samples qualified;
  all 471 retained the known color references, with no all-white/all-black
  samples. Nine unknown samples remain unknown. No optical acceptance follows.
- This first DMA-BUF candidate had a 180-degree buffer-transform mismatch;
  the source correction declares the native orientation instead of reversing
  it twice. Its 26.7/28.8 fps (static/scroll) also trails the matched direct
  baseline 45.7/37.3 fps. Nested rendering now reserves the parent repaint
  budget without changing the refresh mode; corrected-path results pending.
- Corrected transform/repaint candidate: static 36.5 fps and scroll 31.9 fps,
  P95 33.1/49.5 ms in one matched window. Four-direction Mali-G52 WebGL2 kept
  its document and context through 1,135 frames without GL errors. Native
  keyboard and screenshots are correct. Final-plane sampling retained all
  reference colors in 473 qualified frames (7 unknown); no white/black frame.
- Physical static/scroll flicker: still pending observation.

## Buffer-cache follow-up

Protocol v3 preserves slots for recurring producer buffers and verifies host
buffer identity with PRIME handles in one owned file on the already selected
DRM device. The live imported handle prevents numeric handle reuse (ABA).
Only released buffers with the same identity and layout reuse a Wayland
buffer; unsupported PRIME identity falls back to uncached imports, not a fake
cache hit. The bounded cache is destroyed and synchronized before drain ACK.
This does not select a plane or alter KMS state. CHERRY lacks `kcmp` (ENOSYS),
so process-file comparison cannot provide this identity.

CPU composition reserves three buffers in this trial and never draws into one
still leased to the parent. A drain ACK is bound to its hide sequence; a late
ACK cannot cancel a resumed frame or authorize a later teardown. The final
Wayland destruction requests are explicitly flushed. Runtime results pending.

## Verified v3 run (2026-12-07)

Tested source `98663bf`, ordinary engine/driver inputs unchanged (13 checked
rendering payload members). ARM64, actual CHERRY firmware ABI/provider, license,
dependency and archive/source binding gates passed. Focused parent/KMS/repaint
tests passed, including ASan/UBSan on wire, transform and acknowledgement code.
No full release regression was run.

- GPU: 4,061 submitted, presented and released frames; zero discarded feedback;
  4,059 verified cache hits, two imports, GEM error 0. Real Mali-G52 WebGL2
  survived all four directions without document/context replacement or GL
  error. Its moving shader produced 92 distinct qualified final-plane images,
  ruling out a frozen cached buffer in that window.
- Three final-plane capture windows: 701 qualified of 720 samples, zero missing
  color references, all-white or all-black frames. Nineteen excluded samples
  remain unknown. Captures are software scanout samples, not optical evidence.
- Explicit CPU: real `cpu-off` owner, 1,117 submitted/presented/released frames;
  1,115 cache hits, two imports, no discard or GEM error. Native scrolling and
  screenshot are correct with the three-buffer ownership guard.
- One matched page-rAF window (not physical FPS): original GPU 45.7/37.3 fps
  static/scroll, parent GPU 38.4/32.5, parent CPU 51.2/44.0. CPU has no matched
  direct-path baseline here. GPU still regresses; this is not performance
  acceptance. Display refresh, resolution and provider were not reduced.
- Home restored the qualified ordinary archive `5c70787527af...`, original
  power timeout and user data. All owned processes stopped; host PID and boot
  remained unchanged. No owned Smart plane remained. Temporary tools, forward
  and local test servers were removed. No other device was installed.
- Hardware CRC files exist but source activation returned ENODEV; no CRC was
  enabled. The bounded helper was removed. This does not close the optical gap.

The path remains explicitly diagnostic, not an ordinary default or a public
release. Physical white/black flashes still require observation on this exact
candidate. The restored ordinary package still uses the original display path;
looking at it does not test the parent-compositor implementation.

Private candidate archive:

`/srv/Pb-build/Pb/builds/cherry-parent-cache-20261207.YAA39b/packages/miniapp-9we1qb2t/8001237796221269.1_1_3.amr`

SHA256: `83f637d158fcf1c85e185739645c180ecc7412cb06bb1a922796b746677b54c8`.
This is the bounded isolated-Profile comparison, not an OTA/ordinary package.
Intermediate experiments were retired with indices in the owned build folders;
source commits, test records, ordinary package and ordinary rollback remain.
