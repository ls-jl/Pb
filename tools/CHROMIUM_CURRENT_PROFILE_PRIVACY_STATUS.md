# Current Profile And Privacy Revalidation

## Device And Artifact Identity

This 2026-10-17 receipt belongs **only** to landscape ARM64 device
`MEB0400008900794` (hostname `YoudaoDictionaryPen-794`): panel `960x266`,
framework/touch direction `270`, configured touch offset `113,0` and
`/dev/input/by-path/hyn_ts`. Its DRM envelope remains `480x960`.
Y07 `7G12000010905426` is simultaneously connected but was not the target.
Do not assign this result to its `568x1210`, direction-180 configuration.

Engine SHA256 is
`9996b05a161cd693f3f9b41d50336834f0f258d4f12326991c7fef89e7dda0d1`;
JSAPI is
`a0e243d31a82775bc27dcf72843face8cb2296b6dd33f8a6151291a6aa54dcd4`.
Diagnostic CPU package `miniapp-vtnxp6qv` has AMR SHA256
`9327e7109df5f9744757ab77464e178f9eb054c964744bcb550b00353d10cd5d`.
It explicitly selects global keyboard, configured touch, capture/CDP and a
600-second bound. It is not the ordinary package, an auto-backend discovery
test, a Mali test or public/no-sandbox security acceptance. No engine rebuild
or production rendering/input change is included in this batch.

## Physical Native UI And Storage Checks

`miniapp_session_trial.py` ran two rounds with profile, privacy and extended
privacy actions, requiring orderly shutdown. Only a fresh independent app8450
and bounded device-loopback HTTP fixture were installed. WPE data was untouched.
Actions used native Views hit targets and the configured evdev device. CDP
observed state and navigated fixtures; it did not inject successful keyboard
text, cookies or settings or call native UI functions.

- The real global keyboard created the exact Chinese Profile name `你好`.
  A read-only SQLite check now asserts the name, in addition to retained-plane
  glyph inspection. This does not prove textarea/IME composition support.
- DEFAULT and the created Profile independently retained Cookie, LocalStorage,
  IndexedDB, Service Worker and CacheStorage markers across profile switches.
- Reject-third-party blocked both DOM access and actual request cookies.
  A physical write attempt could not overwrite the previous cookie; restoring
  accept-all recovered the original marker. Accept-never also blocked reads
  and writes without deleting the earlier cookie.
- Confirmed clear-site-data removed the active Profile's five site-data types,
  while retaining its browser history/bookmark and the other Profile's data.
- Guest began empty, accepted temporary data and was empty after reentry.
  Only the newly created Profile was deleted through native confirmation.
  Home from Guest and a fresh browser launch restored DEFAULT's original data
  without rewriting those markers in the second round.

Nine explicit Profile/Guest switch checks preserved the supervisor identity and
host session. Offline audits after both orderly Home exits found one persistent
Profile, active ID 1, no deleted Profile or Guest persistent files/browser rows,
and `0600` database/key/Cookie files with encrypted cookie storage.

## Receipts And Cleanup

Private evidence directory:
`/srv/wpe-build/chromium-pen/logs/current-profile-privacy-meb-cpu-20261017-a`.
Its unchanged raw receipt SHA256 is
`3d3dc638e5b6596804fab906c80977def9df51b6d3a8acad2759c810240258c1`.
The two session IDs are `aa583040b2307e08b29104a1a8f5fd2b` and
`e577deded61b2e3605052958ab186166`. Ready times were 1.226/1.131 seconds;
orderly Home cleanup was 1.023/1.137 seconds. These functional timings are not
a matched performance comparison.

Cleanup removed the owned fixture, forwarding, processes and fresh test app.
A separate serial-qualified read-only check found original MiniApp PID/birth
`1804/1289`, crash counter still 1, taint 0, MiniApp sole DRM master,
primary54 on CRTC68 and overlay75 disabled (`fb=0`, no CRTC). Both app8450 roots
were absent. Y07 stayed at MiniApp `3037/2040343`, counter 1 and taint 0, with
no browser processes; it received no install, injected touch or cleanup command.

The original raw collector did not embed a serial field. Keep it unchanged;
the explicit command's `--serial`, preflight configuration, MiniApp identity
and separate postcheck establish this run's identity. Subsequent receipts now
include serial, architecture, hostname and screen/touch configuration. The
actual collector's mocked-ADB tests assert explicit serial selection and reject
the Y07 geometry before installation; no hardware test is implied by that unit
test. The actor/helper sources stayed frozen during the real trial, but this
later metadata addition was not rerun on hardware.

## Test-Actor Reliability And Remaining Gates

The collector now owns cleanup before invoking installation, extends its reply
timeout to 180 seconds and uninstalls the fresh owned app even when that reply
times out. An unconfirmed installation cannot be labeled restored merely
because the package later disappears. A regression executes the real collector
with a timed-out ADB boundary and checks cleanup and refusal behavior.

The final frozen-source `npm test`, including the serial metadata and
wrong-SKU refusal follow-up, passed (exit 0); see
`current-profile-privacy-final-npm-20261017.log`. `npm run check` also returned
0, but its legacy environment checker still recommends installing global
`cnpm`; that advisory is not presented as a fully clean environment check.
These are tests of the production helpers/native modules, not a fully sanitized
Chromium engine. The current receipt does not accept Y07/portrait data UI,
Mali data operations, WPE migration, Guest retention across rotation, arbitrary
provider login, sustained resources, performance or full ordinary-package
parity. Those remain independent adaptation gates.
