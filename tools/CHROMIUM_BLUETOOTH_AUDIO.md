<!--
Copyright (c) 2026 ls-jl.
SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

本文件是 Pb 项目的一部分。
可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。

This file is part of Pb.
Choose GNU AGPL version 3 only, or separate written authorization
from the applicable rightsholder(s), limited to the rights expressly granted.

第三方材料仍适用其原有许可。
Third-party materials remain under their respective licenses.
-->
# Chromium A2DP output

Development branch: `feat/bluetooth-audio`, based on `dev@00d2bbc`.
Pair and connect headphones from the system UI. The Chromium setting is
**Settings > Audio output**. It is available on the firmware ALSA launch path.

## What changes

- The browser reads BlueALSA 3.x `Manager1.GetPCMs` and BlueZ device state.
  Only connected `A2DP-source` / `sink` PCMs are eligible. Duplicate addresses
  across adapters are ambiguous because the firmware PCM takes an address, not
  an adapter. The browser never writes BlueZ properties or selects codecs.
- The authorized AudioService opens the explicit BlueALSA PCM or the existing
  firmware `default` PCM. Logical streams survive replacement of the physical
  handle. Capture, the single-output mixer, and system audio controls are
  unchanged. The route, mute choice and matching address live only in the open
  browser session.
- A lost Bluetooth route discards queued samples and returns to a muted
  speaker. It cannot write speaker samples until explicitly resumed; an
  AudioService restart initially has no authorized output. A confirmed return
  to the same Bluetooth output removes only the disconnect guard, not a user
  mute. The foreground notice does not cover the system keyboard or an
  existing native permission dialog.

## Validation

`python3 chromium/tests/test_pen_audio_routes.py` exercises the policy and
discovery against an isolated D-Bus fixture and, with the pinned Chromium
checkout, compiles the actual patched ALSA writer and route-switch functions
against recording PCM fakes. The fake checks that two streams write no
speaker samples after disconnect and that the old handles and pending samples
are discarded. It cannot establish firmware playback behavior.

The branch built the AArch64 `pen_browser` with the Debian 11 sysroot:
`9b9de2d0312e617ff6cdad3a7fbf4d2017bc26b946a36eb4826cc4eac1d54c58`.
Patch replay, production dependency checks, and the new ELF's imported-symbol
check against Debian 11 and the existing glibc 2.31 runtime providers passed.
This is an engine result, not a new AMR or device launch receipt.

| Device | Read-only preflight | Active A2DP PCM | Physical acceptance |
| --- | --- | ---: | --- |
| Y01 (Orange) | AArch64, BlueALSA Manager1 responds | 0 | Pending, no headset in this round |
| Y02 | AArch64, BlueALSA Manager1 responds | 0 | Pending, no headset in this round |
| Y07 | AArch64, BlueALSA Manager1 responds | 0 | Pending, no headset in this round |

For a device trial, qualify the current-source runtime first and follow the
ADB matrix. With a headset paired in the system UI, confirm physical audio
from a local tone and WebRTC, and confirm the same microphone still works.
Disconnect during playback: no audio may escape to the speaker until
**Play on speaker** is selected. Repeat with **Stay muted**, dismissal,
the same headset reconnecting and, if available, a second headset. Verify
the original app and system volume are unchanged after stopping the trial.

## System control center: external-session gate (2026-11-25)

**Not enabled.** The installed control-center and system-player packages on
Orange, Y02 and Y07 did not expose a verified way to register an externally
rendered playback session under Chromium's own app ID. This is a finding
about the inspected firmware, not a claim about other firmware versions.

| Device | Control center / player version | Installed player service SHA256 prefix | Result |
| --- | --- | --- | --- |
| Orange | 2.8.10 / 2.8.11 | `e2a8d3a5f2b6` | System-owned playback only on the inspected path |
| Y02 | 2.9.10 / 2.9.11 | `e2a8d3a5f2b6` | System-owned playback only on the inspected path |
| Y07 | 3.14.1 / 3.14.1 | `9497c2c281c1` | System-owned playback only on the inspected path |

- The installed panel connects to `falcon://8001650599023931/mediaPlayerService`.
  It reads playback state and metadata there and sends its play, pause and
  track-change requests to that same service. Its dynamic app navigation opens
  a page; it does not select a different playback service.
- The service dispatches Play and Pause to its native media-player manager.
  In all three installed business libraries the native `doPlay` path calls
  `YSoundPlayerModule::playMedia`, and `doPause` calls
  `YSoundPlayerModule::stop`. Neither action is delegated to a registered
  third-party playback backend on this path.
- The inspected stock media-list provider supplies album/item data to the
  system player and receives notifications. The service's `notifyPlayState`
  command re-emits its native manager's state; it does not accept a replacement
  playing/paused state from Chromium. Provider notifications by themselves
  therefore cannot establish ownership or real synchronization with a
  Chromium `MediaSession`.

Evidence was read from the installed system MiniApp packages and native
libraries using ADB; QuickJS functions were deserialized without evaluation
and the native plays/stops were verified by offline disassembly. No package
was installed, no playback command was sent, and no system state was changed.
The Y02 functional probe was not run because the contract check found no
eligible registration to exercise. A dummy track or playback through the
official player would not pass this gate.

Reopen the gate for firmware with an external playback-session contract:
register and unregister as Chromium, verify that the original card routes
real Play/Pause back without starting `SoundPlayer` for that session, and
confirm that the stock player still works after unregistering. Only then add
the Chromium `MediaSession` bridge and device tests. The A2DP route, microphone
and disconnect mute implementation are unchanged.

### Y02 stock controls, independently of Chromium and Bluetooth (2026-11-25)

Played a synthetic MP3 through the stock `随身听 → 我的 → 本地下载 →
USB上传` flow, with Bluetooth off and no Chromium process running. The card
showed the test title and its Play/Pause actions changed the internal speaker
PCM state. Screen captures and monotonic samples of
`/proc/asound/card0/pcm0p/sub0/status` were taken independently.

| Action | Observed result |
| --- | --- |
| Resume from the stock card | PCM reached `RUNNING` in about 0.30–0.32 s in the timed samples |
| Pause from the stock card | PCM reached `closed` after 3.38, 3.39 and 3.41 s; the card eventually switched back to the Play icon |
| Pause from inside the stock player | PCM reached `closed` after about 3.89 s. Its application pointer continued advancing after the tap, so the delay is not confined to the card's visual state |
| Delete the only test track through the stock UI | The file and list row disappeared, but the card retained the title and enabled Play. Tapping it kept PCM closed and did not clear the stale card |

PCM timing does not establish how much of the delayed output was audible.
Previous/Next was not tested with a multi-track queue. These observations
confirm a stock playback/metadata issue, not a Chromium regression or
qualification of the external-session bridge. There was no Chromium code
change, AMR install, firmware modification or Bluetooth test in this round.

The device returned to its original page (the before/after captures were
byte-identical) and initial sleep state. The test MP3 and device-side tools
were removed; PCM was closed and no touch contact remained. The stock
player's cached title was not forcibly reset. Local evidence:
`/srv/chromium-build/chromium-pen/observations/control-center-y02.oKNvzt`.

### Y02 Chromium web media versus the stock card (2026-11-25)

This was a separate run with real Chromium web playback, not a repeat of the
stock-player test. The installed ordinary 1.0.12 beta matched its source-bound
AMR, including the engine, runtime manifest and the verified installer-only
JSAPI SONAME/RUNPATH rewrite. No package was installed. An isolated profile
loaded a local synthetic track in an HTML `<audio>` element, with declared
`MediaSession` metadata and Play/Pause handlers. The browser used the speaker.
The original profile directory and database hash were restored after Home;
the browser processes stopped, temporary files were removed, and Y02 slept.

| Webpage state before opening the real panel | After tapping the stock card and returning to Chromium |
| --- | --- |
| Playing at 0.99 s, DOM play/pause 1/0 | Still playing at 5.88 s, DOM play/pause 1/0 |
| Paused with the webpage's own button at 6.39 s, DOM play/pause 1/1 | Still paused at 6.39 s, DOM play/pause 1/1 |

The panel stayed on the previous stock test item in both cases. It never
displayed Chromium's title or exposed a Pause button for Chromium. No
`MediaSession` Play or Pause handler ran. The speaker PCM ran during the
positive webpage-play control. A PCM handle could remain open after the
webpage paused; the second case therefore uses the stopped media clock and
DOM event counts, not the PCM handle's state. Physical speaker loudness was
not measured. Evidence:
`/srv/chromium-build/chromium-pen/observations/chromium-media-panel-y02.8hhbVd`.

Additional read-only Orange/Y02 tracing narrowed down three candidate APIs:
`providerReady` enters the stock album/item loading path;
`notifyMediaPlayAction` is an outbound provider notification, not a
replacement for native playback; and the native JSAPI `notifyPlayState`
delegates to the existing manager without accepting a playback state
argument. The inspected native JSAPI exported no external backend or session
registration method. A Falcon service under Chromium's own ID therefore
cannot become the target of this card on the inspected firmware. No firmware
or Bluetooth setting was changed; Orange was inspected only. A supported
external session registration and command callback remain the activation gate.
