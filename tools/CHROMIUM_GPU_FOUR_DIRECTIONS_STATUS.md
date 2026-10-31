# Native Chromium GPU Four-Direction Acceptance

## Scope

This extends first-SKU CPU rotation acceptance to the actual cooperative Mali
path in the isolated appId 8001779591038450 package. The WPE package, runtime,
cookies and user data are unchanged. This is not complete browser, media,
performance, second-SKU or public-release acceptance.

## Evidence

Device: ARM64 RK3562 dictionary pen, kernel 5.10.160, system panel 960x266,
direction 270, transport mode 480x960. The real overflow menu's second page and
Rotation list are operated through physical evdev. Four new native sessions
reuse the shared MiniApp display resolver; no direct rotation file mutation,
hot geometry change, MiniApp pause or DRM stretch is used.

Receipts under `/srv/wpe-build/chromium-pen/logs/`:

- `native-gpu-rotation-20261015-b`: all four directions on the session-binding
  build, without the native Home protocol peer.
- `native-gpu-rotation-20261015-d`: latest URL-keyboard preference build, plus
  real system keyboard Q and confirm in the native Home editor before rotation.
- `native-gpu-rotation-20261015-e`: repeats the latest package, additionally
  asserts the native terminal text length and checks the exact saved Home value
  in SQLite after process exit. Logs are retained per mode before exit 72 can
  truncate the next generation's current log.

| Mode | Logical Panel | Content | Toolbar | Absolute Rotation | UI-ready d |
| --- | --- | --- | --- | --- | --- |
| native | 960x266 | 960x222 | 44px | 270 | 2.316s |
| rotate90 | 266x960 | 266x880 | 80px | 0 | 2.051s |
| rotate180 | 960x266 | 960x222 | 44px | 90 | 2.546s |
| rotate270 | 266x960 | 266x880 | 80px | 180 | 2.300s |

For every mode:

- CDP confirms actual `gpu_compositing=enabled`, not just requested flags.
- Local GLSL compile/draw/readback verifies Mali-G52 WebGL. RAF advances by
  58-61 frames across the roughly one-second d samples; this is a lightweight
  test counter, not a game benchmark or physical scanout FPS claim.
- Real maps show Mali only in GPU and Weston, absent from Browser, renderer,
  zygotes and utility processes. No startup CPU fallback is accepted as GPU.
- Four colored corner targets receive trusted clicks. A failed single
  two-finger candidate replays both contacts.
- Retained owned-plane captures have physical 266x960 buffers; marker pixels
  match rotated positions/colors and the circle spans 98x100/100x98 without
  elongation. Capture leases are released. This is framebuffer/DRM evidence,
  not an external camera measurement.
- The fixture URL remains active after exit 72. GPU modules and old process
  groups are released before each new native session starts.

Latest tested private runtime: `pen-m150-9d4c0a0fa447-516d22f4`.
AMR: `/srv/wpe-build/chromium-pen/packages/miniapp-5co77zo8/8001779591038450.1_0_0.amr`.
AMR SHA256: `7f10f9ac6b3ff6de3499732bb0962f639127bb193567b21d8c9a7ad708d5499d`.

## Keyboard Findings

URL and email TextInputClients now request `EnUSPreferred`, as the address field
already did. Numeric fields still request `Number`; ordinary text remains
`ZhCNPreferred`. The request log now prints the actual editor kind instead of
mislabeling all non-address editors as web input.

The d trial physically types Q and presses Confirm on the framework keyboard.
Native surrounding-text verification and the Home preference update complete,
then the host returns and `input-enabled=1`. This verifies natural global-backend
URL confirmation on GPU; it does not verify all Chinese/textarea/OOPIF editing.
The e receipt verifies 21 UTF-16 units and an exact post-exit database match for
the physical Q edit, rather than accepting a confirmation of unchanged text.

The a/c protocol-peer trials are **failed**: a test-written native terminal
reply is applied and acknowledged, MiniApp calls `closeTextEdit(uuid)`, but the
input app does not restore the browser foreground within the test deadline.
Input permission correctly remains zero. A changed input language and a longer
presentation wait do not fix that. Normal physical confirmation succeeds, so
do not classify this as failed GPU rendering or bypass foreground arbitration.
Externally completed/cancelled/superseded/expired sessions need a dedicated
closure investigation and actual dismissal evidence. GPU two-tab/restore-off
acceptance is not inferred from CPU's successful session trial.

## Cleanup And Remaining Gates

`npm test`, shell/fixture syntax, production ASan/UBSan modules, pinned source
and overlay replay, no-test dependency gate, ARM64 ABI/closure, single engine
and archive manifest checks pass. Engine build uses jobs 6/link 1.

Each trial closes owned processes/plane/decoder descriptor, removes forwarding,
fixture server and test app, and unloads only browser-loaded modules. MiniApp
remains running and unpaused during trials. Unsigned modules leave taint 4096
after unload; a normal reboot restores a clean kernel/plugin host. No launcher
guard is patched. No Douyin or cloud game is opened.

Still required: second SKU, extended/performance tests, complete system IME and
external-session closure, Profile/Guest/site-data and import matrix, integrated
MPP/H.264/WebRTC/audio/system-volume tests, reliable low-overhead foreground
arbitration, public CPU/private GPU/license/sandbox release gates. The full
adaptation goal remains active.
