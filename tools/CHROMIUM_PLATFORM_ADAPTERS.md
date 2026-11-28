# Audio, media and host platform migration

All work is on `refactor/browser-platform`, starting at the three-device
GPU/output acceptance `fb13ac8`. The app ID, 1.0.13 version, public JSAPI,
browser data directory and exit codes are unchanged. This is private
development acceptance, not a release.

## Runtime boundaries

- Audio discovery and endpoint guard live under `chromium/platform/audio`.
  The GN platform target owns GIO; the Views controller retains the
  existing sequenced poll and Mojo control. PCM still flows through
  AudioService and firmware ALSA. The same-headset reconnect clears the
  disconnect guard without discarding an explicit mute.
- Platform media owns native source discovery, launch capabilities and
  MPP library loading/probes. Chromium retains document consent, stream
  state, scheduling, frame layout and existing leases. An invalid encoder
  ABI cannot leave a usable handle in the worker. GPU composition and
  decoder output mode are separate. CPU SHM remains a separately built
  candidate; it never implicitly authorizes the hardware encoder.
- The JS host adapter owns the 100 ms heartbeat and window subscriptions.
  The native host adapter samples Falcon/power, publishes the private
  300 ms touch lease and fences callbacks from an older visibility/page
  epoch. Publication failure clears the grant timestamp before retry.
  Weston alone handles coordinates, contacts, edge admission and cancel.
  Capture keeps its independent host-scene and document-consent checks.
- The overlay has one source for each migrated implementation. The Views
  boundary test rejects direct firmware, D-Bus/ALSA and V4L2 device access.
  The sessionless legacy DRM diagnostic and strict capture observer retain
  their independent consumers. Nothing introduces a new daemon or a
  per-frame request through the supervisor.

## Host Verification

A2DP/ALSA (including actual patched writer), audio factory, firmware provider
scope, real MPP loader and capability/initialization methods, capture discovery
and permissions, native supervisor/teardown, touch publication and host lifecycle
fixtures passed. Sanitizers cover the native fixtures, not the full browser.
The AArch64 engine rebuilt with 69 Chromium, two ANGLE and two WebRTC patches.
The dependency gate checked 12,256 targets, including the new platform audio
target. The GPU and CPU/VPU runtime dependencies and JSAPI passed the Debian
11 AArch64 glibc 2.31 symbol-provider check. The notice audit checked the new
GN dependency receipt and shipping pack. No legacy engine or new firmware
driver was added.

## Device Evidence

| Device | Ordinary GPU first frame | Isolated GPU media and input |
| --- | ---: | --- |
| Orange | 2.687 s, owned Mali | 51 H.264 frames, Mesa-free Mali presentation, multitouch and all four orientations; inner restore hit the disk guard, exact original package restored separately |
| Y02 | 2.338 s, owned Mali | 51 H.264 frames, multitouch and all four orientations passed |
| Y07 | 1.684 s, borrowed system Mali | 53 H.264 frames, multitouch and all four orientations passed; panel blocked new page events and the first uncovered tap arrived |

All three isolated playback runs reported `PenMppVideoDecoder` and firmware
ALSA. They exercised the native menus, local keyboard and Home, not physical
sound perception. The Y02 CPU/VPU-only candidate reported `cpu-off` and
`PenMppVideoDecoder`, continuously presenting 52 frames (1280 pixels wide)
with a running ALSA playback PCM. This is explicit CPU-mode evidence, not
device qualification of the GPU-failure retry. The real supervisor's injected
pre-presentation GPU failure passed the SHM decoder retry test on the host.
No ordinary CPU hardware-decoding default was promoted.

The production discovery probe found one camera and one PDM mic on each
device, without opening capture streams. No active A2DP output was present
on any device. Physical A2DP, volume changes, official IME and the triple-tap
gesture were not verified on hardware in this round; the existing gesture and
IME host suites passed. Active camera/PDM and WebRTC encoder tests also remain
pending: existing dedicated device harnesses require an unoccupied app ID,
and all three devices retain installed user profiles. Metadata queries and
local playback are not active capture, resolution-change or RTC evidence.

Orange was restored to 1.0.12, Y02 and Y07 to 1.0.13. The three installed
manifest, entry script and runtime fingerprints matched their starting
packages. No trial processes, diagnostic Profiles, overlay framebuffer or
ADB forward remained. Orange was not rebooted; its prior kernel taint was
not removed. To admit the Orange test, only byte-identical HTTP cache
duplicates from a previous trial backup were removed, leaving the live
Profile and a verified duplicate intact.

## System Media Card

Read-only checks of the installed player JSAPI/business libraries on Orange
(2.8.11), Y02 (2.9.11) and Y07 (3.14.1) corroborated the stock-only finding
in [Bluetooth audio](CHROMIUM_BLUETOOTH_AUDIO.md). The native business layer
imports stock `YSoundPlayerModule::playMedia` and `stop`; the exposed
`notifyPlayState` routes to the native manager. No verifiable external session
registration/callback contract for Chromium's own ID was found. No playback
command, firmware mutation, replacement identity or dummy-track bridge was
used. Keep this phase blocked until a firmware exposes such a contract.

Private records: `/srv/chromium-build/glibc231/platform-adapters.KW66FOPT`.
