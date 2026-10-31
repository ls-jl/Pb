# Chromium Privacy And Profile Acceptance

## Actual First-SKU Trial, 2026-10-15

`native-privacy-profiles-20261015-a` used the native Views controls, physical
evdev taps and the system global keyboard, in a fresh suite-owned 8450 app.
CDP navigated only the controlled local fixture and observed its state; it did
not change browser preferences, inject Cookies or invoke the native menu code.

- Created the Chinese Profile name `你好`; DEFAULT and the new Profile had
  independent persistent Cookie, LocalStorage and IndexedDB values.
- Selected Cookie policy ACCEPT NEVER in Privacy. The existing Cookie became
  unreadable, and a trusted fixture click could not replace it. LocalStorage and
  IndexedDB continued to work. ACCEPT ALL restored the original Cookie, not the
  rejected replacement.
- Added a bookmark through the overflow menu. Confirmed Clear Site Data removed
  the current Profile Cookie, LocalStorage and IndexedDB after reload, while
  keeping browser history and the bookmark. The other Profile retained all three
  site values when switched back to it.
- Re-created the DEFAULT fixture data, verified Guest starts empty on each
  entry, deleted only the newly created Profile, then exited from Guest. Home
  re-entry selected DEFAULT and retained its Cookie, LocalStorage and IndexedDB.
- Profile switches preserved the native supervisor identity and host session.
  Both final Home receipts report `shutdown=orderly`; cleanup took 1.135s and
  1.098s. The second round verifies persistence without rewriting the marker.
- Offline read-only audit found no Guest files/browser rows or deleted Profile
  directory. Browser DB, Cookie key and Cookie DB permissions were 0600; the
  synthetic persistent Cookie had an empty plaintext field and 67 encrypted bytes.

Private receipt/captures/logs: `/srv/wpe-build/chromium-pen/logs/native-privacy-profiles-20261015-a`.
AMR SHA256: `2e9882a5de6143b2d7f08a6bf4154825b17343461d99658364f022fc09d12385`.
Runtime: `pen-m150-b6d8fc3b0946-31a99fd6`, native `browser-spawn` and
`browser-supervisor` ELF launch, no `run.sh`. This test changed no engine policy.

The trial removed its app, HTTP server and forwarding. Follow-up ADB inspection
found stock MiniApp PID 1831/birth 1311 still running, no Chromium/Weston/native
supervisor, no browser-owned Mali modules and kernel taint 0. Original WPE and
user data were not modified. Full `npm test` passed, including sanitizer-backed
native protocol/store/supervisor tests and the existing-data preflight guard.

## Remaining Scope

This is not proof of cross-site third-party Cookie network policy, Service
Worker/cache deletion, acoustic audio behavior, all settings, other orientations,
another keyboard backend or a second SKU. The receipt explicitly marks
`third_party_network_policy_accepted=false`. It is a functional CPU trial, not a
performance benchmark. No Douyin or cloud game was opened. The private
no-sandbox runtime remains subject to public licensing/security gates.
