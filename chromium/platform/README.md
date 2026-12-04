# Chromium Platform Preflight

The preflight probes assess kernel and DRM feasibility before production
integration. They do not launch Chromium, pause MiniApp, install an AMR, load
GPU modules or change persistent device configuration.

## Build and Test

```sh
bash chromium/platform/build_probes.sh
python3 chromium/tests/test_platform_gates.py
```

The build uses `scripts/build-env.sh`, Clang 18 and the isolated ARM64 SDK.
Outputs default to `/srv/Pb-build/Pb/platform-preflight`. Override
`CHROMIUM_PEN_ROOT` to relocate them. The host test runs the actual seccomp
filter under ASan/UBSan; leak detection is disabled for the restricted process.
It does not certify the full Chromium sandbox.

## Device Collection

Use an already assembled diagnostic runtime for its libdrm, and the pinned
Python dependencies in `chromium/requirements.txt`:

```sh
/srv/Pb-build/host/venv/bin/python \
  chromium/platform/collect_preflight.py \
  --serial "$ADB_SERIAL" \
  --runtime /userdisk/chromium-pen-m150-a4eb94769368 \
  --output /srv/Pb-build/Pb/platform-preflight/gate-report.json
```

The collector requires an ARM64 dictionary pen with a live, unpaused MiniApp
and no existing browser/compositor. It verifies ELF architecture and remote
SHA256 before executing the helpers. Helpers are cached in a versioned device
diagnostic directory; they leave no running service. Full reports and DRM
snapshots are private (`0600`), and must not be committed as device logs.

## Interpretation

- `sandbox-probe` tests user namespaces, privileged PID/network namespaces and
  an enforced non-root seccomp filter. Each subprocess has a bounded timeout.
  These are prerequisite checks, not installation of a setuid sandbox.
- `drm-overlay-probe` creates a temporary dumb framebuffer and submits only
  `DRM_MODE_ATOMIC_TEST_ONLY`. It never calls `drmSetMaster`, requests modeset,
  or performs a real commit. Reported master status must still be inspected.
- MiniApp identity and complete DRM state are compared before/after. A mismatch
  blocks that run, even if unrelated UI activity might explain it; inspect the
  saved `.drm-before.txt`/`.drm-after.txt` files before repeating.
- Return code `3` means blocked/error. Some firmware does not propagate remote
  shell exit codes through ADB, so the collector validates JSON instead.
- `preflight_passed` never means `cutover_ready`: actual non-root Chromium
  sandbox, physical hole output, cooperative Weston and both SKUs still need
  acceptance. A kernel API failure cannot be waived for production release.

For the user-approved development exception, append
`--development-no-sandbox` to the collector command. This permits further
development on firmware without sandbox primitives, reports
`development_preflight_passed` and leaves `cutover_ready=false`. It does not
launch a browser, waive the DRM/MiniApp checks, or change the strict default.
Actual standalone trials still need the runtime's explicit no-sandbox and
MiniApp-pause acknowledgements and retain their time limit.

Current firmware evidence and resumption conditions are recorded in
[`../PRODUCTION_ROLLOUT.md`](../PRODUCTION_ROLLOUT.md).

## Configured Touch Bring-Up

The cooperative backend also has an opt-in type-B evdev seat. It does not
enumerate devices, grab input, or open an event fallback. The launcher must
supply the system-configured device, panel size, absolute touch rotation and
raw crop bounds. Build with `bash scripts/build_chromium_platform.sh`; production
decoder and seat cancellation tests run under ASan/UBSan via
`bash chromium/tests/test_evdev_seat.sh`.

For bounded **diagnostic** input trials only, set `CHROMIUM_INPUT_BRINGUP=1`
along with the existing platform bring-up acknowledgement. The seat requires
`$CHROMIUM_VAR_DIR/input-enabled`, a regular same-owner file of exactly one byte
and mode `0600`. `1` enables forwarding; missing, invalid or `0` blocks it. A
transition to blocked sends actual Wayland cancellation, clears only this
seat's contact/idle state and suppresses held fingers until every contact lifts.
`SYN_DROPPED` resynchronizes kernel slots; disconnect never guesses a new device.

The file is the diagnostic page's lifecycle permission, **not** a complete
system control-center or IME visibility provider. The seat now also checks the
upper MiniApp DRM plane's alpha across the complete browser rectangle. Only
linear ARGB8888, unscaled/untranslated primary scanout is supported. Covering
planes, changed snapshots, unsupported layouts and sync errors block input;
clear visibility must persist for 50ms before resuming. This is still diagnostic
input arbitration, not cross-SKU production acceptance.

The guard pairs DMA-BUF read sync, closes GETFB2 GEM handles and unmaps/closes
each read. It never caches framebuffer pixels or assumes a reused FB ID denotes
the same storage. Only immutable property-name mappings are cached, with IDs
revalidated each time. Full alpha reads currently cost several milliseconds on
this SKU; a background/notification-driven provider remains a performance gate.

The collector's `--touch-bringup --fixture chromium/tests/fixtures/input-seat.html`
requires the CDP-enabled Python environment and performs local click, drag,
multitouch, blocked-input and cancellation/recovery checks. It keeps input
acceptance false until framework visibility integration is independently tested.

Add `--visibility-bringup --control-center-swipe` for a bounded real native-panel
occlusion check, and `--focus-bringup` for the web IME focus target. These tests
have SKU-specific gesture coordinates; they never toggle system settings.
`--keyboard-host-bringup --keyboard-host-only --duration 150` exercises the
MiniApp backend with a mock file consumer and early exit on confirmation. It
does **not** certify Chromium text writeback. Build the probe with optional
`CHROMIUM_PROBE_KEYBOARD_BACKEND=global|textarea|auto`; auto remains the default.

## Native Frame Timing Trace

An explicit private capture socket also supports `pen-drm-capture <socket>
--trace-start`, `--trace-stop` and `--trace`. Normal operation allocates no trace
ring. Start allocates a bounded, sub-90KiB ring; stop freezes it, and read exports
64-record chunks without a framebuffer lease, pixel readback, damage or repaint.
Repeated start and reads of a still-active trace fail rather than resetting it.

The shell reports root-sized desktop commits through a private Weston API.
Each repaint freezes the latest observed commit, then records renderer return,
buffer/fence setup, fence callback, atomic begin/end and finish callback. All
stage times use CLOCK_MONOTONIC. Repaint targets are translated from Weston's
presentation clock (normally MONOTONIC_RAW) with a <=1ms sampling-span check;
the actual presentation clock is never changed by tracing.

`miniapp_session_trial.py --performance-actions --performance-sampling edges
--performance-trace` requires the manual local benchmark. It exports after the
measurement and rejects overflow, clock errors, incomplete active history and
disagreement with the measured KMS count. Client receipt is not Blink/Viz submit
time; fence callbacks include event-loop wakeup, and KMS completion is not
physical pixel proof. See `tools/CHROMIUM_NATIVE_PERFORMANCE_STATUS.md`.
### Production GPU/display route

The host selects a connected, enabled internal connector (DSI, eDP, LVDS or
DPI) independent of its card number. A single active external display is a
fallback when no internal candidate is present. A connected render-only or
writeback device is not a display. Equal-priority candidates are ambiguous;
do not break ties by directory order or the first card. The mode comes from
the selected connector's bound CRTC, or a unique advertised geometry when its
active mode is unreadable. Requested launch geometry must still agree.

The host passes `CHROMIUM_DRM_DEVICE` and `CHROMIUM_DRM_CONNECTOR` to the
native session. Weston rechecks the live connector/encoder on that card
before it selects a CRTC and an unused independent scanout plane. The Mali GBM probe, browser
render-node override and Rockchip GEM fallback use the same primary device.
This targets the existing Mali-on-display-GBM pipeline, not a generic
cross-GPU buffer importer. Standalone diagnostic actors may select their
known test card explicitly.

RK356x Cluster windows require AFBC; RK3566's second window set mirrors the
first and cannot fetch independent buffers. Some older drivers advertise
linear formats and accept test-only commits for these unsupported paths.
The platform corrects those capabilities using the Rockchip DRM driver,
device-tree SoC compatible, and exported window names, not product names or
firmware fingerprints. Normal overlay candidates remain first choice. On
RK3566, an unbound independent Smart0/Esmart0 marked PRIMARY may be used when
no suitable overlay remains, provided its CRTC mask and test-only submission
pass. The currently bound system primary, occupied planes and cursors are
never candidates. Resume and withdrawal retain the same ownership checks;
this does not grant permission to modeset or acquire DRM master.

An existing Mali driver stays system-owned. In the normal g29 profile a
missing `/dev/dma_heap/system` is not evidence that a borrowed driver's
allocator is unusable: try the bounded graphics/scanout probe without loading
the heap module. Non-character heap entries and permission errors do not get
this exception. Loading bundled modules still requires the exact qualified
board, boot and module identity. A DRM route is not authorization to load a KO.
