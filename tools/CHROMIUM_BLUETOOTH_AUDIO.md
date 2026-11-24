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
