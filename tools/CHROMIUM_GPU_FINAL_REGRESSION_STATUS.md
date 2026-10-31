# Exact-Build Mali Regression

## Candidate And Checks

2026-10-15, first aarch64 X7, independent MiniApp 8450. WPE and its user
stores remain unchanged. The native supervisor/spawn chain is used, not run.sh.
No engine implementation changes or rebuild are claimed in this batch.

Runtime `pen-m150-1af20c688696-6fa33fe4` reuses the audio-mixer engine and
official-API direct MPP backend. Its 85 AArch64 ELFs pass ABI/closure checks;
Mali licensing/provenance, launcher rejection tests and full npm tests pass.
The CPU-output/cacheable capabilities are packaged explicitly, but a new
collector check requires every actual GPU H.264 initialization to select
`output=dmabuf cacheable_requested=0`. Missing or mixed initialization evidence
fails. The disputed experimental plugin is absent.

## Actual Device Results

All three bounded trials pass with MiniApp continuously running:

| Trial | Evidence | Ready / Home |
| --- | --- | --- |
| `gpu-final-rtc-20261015-a` | H.264, Opus, DataChannel, mixer, firmware volume and owned scanout | 1.931s / 1.008s |
| `gpu-final-ui-20261015-a` | WebGL, input arbitration, gestures, GPU off/on restart, global IME | 2.033s / 0.782s |
| `gpu-final-rotation-20261015-a` | Four native menu rotations, pixels, touch, WebGL and global IME | 1.770–2.767s / orderly cleanup |

RTC decodes 10 through 587 frames; native MPP reports 120 through 600 frames
and two DMA-BUF initializations. Opus packets advance 24 through 1928 and
DataChannel passes eight messages each way. Decoded/source RGB and the retained
owned scanout sample both match exactly. Actual composition is enabled, with
Mali mapped only by GPU and Weston, not browser/renderer/zygote/services.
The same Audio Service keeps one playback FD for mixed tracks, uses the firmware
default route, and restores the original system volume. This is routing/control
evidence, not acoustic measurement or all-frame video capture.

The UI trial verifies immediate physical-tap admission, scroll/multitouch,
control-center input blocking/resumption and a successful toolbar gesture with
zero leaked page clicks. GPU off/on controlled restarts retain the supervisor
and session, including the late initial-deadline case. Native IME still works
after the restart.

Four-direction results use the real rotation menu and independent sessions:

| Mode | Panel | Output rotation | Toolbar |
| --- | --- | --- | --- |
| native | 960x266 | 270 | 44px |
| rotate90 | 266x960 | 0 | 80px |
| rotate180 | 960x266 | 90 | 44px |
| rotate270 | 266x960 | 180 | 80px |

Every direction passes retained-scanout corner colors, a 100px circle with
98–100px spans, four physical target hits, two-touch input, progressing Mali
WebGL shader/readback and natural system-keyboard confirm/cancel. Framework
keyboard key coordinates remain independent of webpage rotation. These are
global-backend tests, not textarea-firmware acceptance or four-direction media.

## Sealed Artifacts And Cleanup

AMR SHA256, in the same trial order:

```text
6213b26748e1435f610d1b8583a8eea6625ab29ebca2c40ab061b27a14bb75cb
cde164ea9aa911f91f70df262ecfa247baf5e490d8f926429f76bb56b7c6fe3c
611ab55a3d3e9b1a5bd18daf9db25f74e72ea25d86e6222fab5c442029b3433a
```

Receipts and captures remain in the correspondingly named directories beneath
`/srv/wpe-build/chromium-pen/logs`. No live site or cloud-game time was used.
Each trial removes its app, fixture server, forwarding, children and owned
modules, and disables plane75. `gpu-final-recovery-20261015.json` verifies those
conditions before a normal reboot and stock MiniApp afterward, with kernel
taint returning to zero. No forced unload or firmware modification is used.

`gpu-final-stage-prune-20261015.json` records 12 generated asset/library trees
removed only after byte/hash comparison against sealed AMRs: 1773979398 logical
bytes. AMRs, receipts, canonical runtimes, source and rollback outputs remain.

## Remaining Gates

Subsequent first-SKU CPU/GPU four-direction local/RTC media evidence is recorded
in `CHROMIUM_ROTATED_MEDIA_STATUS.md`; these original UI tests are not substituted
for it. Second SKU/textarea firmware, longer repeated performance
and all-frame/physical scanout acceptance remain open. The prior absolute 50ms
P95 target is not promoted by these functional tests. Guest controlled-restart
lifetime also requires a separate audit. Public license/security/sandbox and
full migration acceptance remain separate gates; WPE stays the default.
