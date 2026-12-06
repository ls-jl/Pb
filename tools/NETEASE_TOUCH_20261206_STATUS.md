# NetEase Game Input Follow-Up

## Scope

The user reports a probable in-game control failure, not an unresponsive home
page. This December 6 investigation does not change input permission, touch
mapping, fullscreen, orientation, IME policy or third-party page contents.
The current 1.1.3 engine includes the independent CHERRY ALSA correction.

## Earlier Compatibility Hooks

The production RendererClient still enables Blink OrientationEvent before Blink
initialization and retains the extensions base hook. The main delegate still
selects Chromium's native automatic touch-event detection. BrowserClient still
scopes `pen-invisible-ime-no-scroll` to the native built-in-keyboard renderer;
patch0650 and the later centering guard remain in the replayed engine.

Current-source replay checks all 98 engine patches, both patched dependencies
and 148 overlay files. Source presence alone is not a real-site acceptance.

## Actual Device Observations

| Device | Native control cases | Document-fullscreen subset | Presented backend |
|---|---:|---:|---|
| CHERRY | 8 | 0 | GPU |
| Ordinary Y02 | 12 | 4 | GPU |
| Y02-1 | 12 | 4 | GPU |
| Orange | 12 | 4 | GPU |
| Y07 | 12 | 4 | GPU |

The existing local resource fixture is used, not a replacement cloud SDK.
Actual evdev strokes traverse Weston, Wayland and Chromium in four native
orientations. Ordinary and CSS-rotated surfaces receive trusted, ordered
touchstart/move/end events without unexpected cancellation. Inverse DOM-matrix
coordinates reach the expected endpoints through a real local WebRTC
DataChannel echo. TouchEvent capability and numeric legacy orientation are
observable in the rebuilt renderer. This is 56 controlled cases, not 56 cloud
game sessions, an optical-latency benchmark or evidence of game-server response.

An initially open system panel covers the launcher on Y02/Y02-1. Those windows
are invalid setup, not failed browser input. The visible system handle is used
to dismiss the panel before redoing the trial; input gates are never bypassed.

The public NetEase entry loads on the fresh Y02-1 observation Profile without
recorded script or resource-load errors. No active remote video/game scene is
available in that window. Ordinary Y02's first immediate entry capture precedes
SPA content and is not counted as a site failure. No login secrets, account
changes or paid game time are used.

## Result And Limit

There is no evidence here that the early touch/orientation hooks were removed
or that the native transformed-input path is generally broken. The reported
in-game failure is **not reproduced or declared fixed**. A remaining valid
window needs an actual affected game/client scene, its DOM and native input
results, orientation/viewport state and observable remote control response.
Homepage navigation or the local RTC echo cannot substitute for that evidence.

All five pens receive the same qualified ordinary audio-corrected AMR after
their isolated tests. Normal data hashes, MiniApp PID and boot remain unchanged;
owned processes, modules and scanout are released. Raw observations and test
screens remain outside Git. No version bump, main merge, push or release occurs.
