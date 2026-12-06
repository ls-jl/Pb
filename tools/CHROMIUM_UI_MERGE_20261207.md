# UI branch integration, 2026-12-07

## Source And Build

- Fetched `origin/feat/ui-enhancements@6c3ff7b` and merged it into `dev` in
  `5d53b9c`. The three incoming commits redesign the native overflow menu,
  internal pages, downloads and extension-store presentation.
- Retained the existing keyboard performance, clipboard, capsule, platform and
  GPU changes. The patch-series conflict was resolved by keeping 0980 followed
  by 0990, 0991 and 0992. No main merge, push, version bump or publication.
- ARM64 compilation exposed two real integration errors: removed Blink
  `String::ToInt()` and concatenation of a URL `string_view` with a literal.
  Fixes are `66039a5` and `dfe1898`. The store-row fixture now returns views,
  like the actual URL API, rather than hiding this error with owning strings.
- `8145ffb` adds an explicit license-audit profile for the updated Mojo and
  Blink internal-row interfaces. Older profiles and original notices remain
  unchanged. The delivered source snapshot is `8145ffb`.
- Fourteen focused host tests plus the production UI-geometry test passed,
  including applicable ASan/UBSan fixtures. Patch replay (103 engine patches,
  two ANGLE and two WebRTC patches), 12,267-target dependency check, ARM64
  compilation/link, 88-ELF runtime closure and firmware-provider ABI checks
  passed. These are not a release/security acceptance.

## Device Scope

Tests use isolated diagnostic Profiles and the same engine/runtime as the
ordinary package. Native touch opens the menu and its destinations. Settings
subpages, downloads, extensions/store, history and bookmarks are exercised;
same-page download refresh must retain its document, and internal actions must
not reload the underlying site. Clipboard selection must paste exactly once.
The ordinary package is installed after each trial, with user-data hashes,
MiniApp host identity and boot identity checked.

| Device | Focused UI result | Notes |
| --- | --- | --- |
| Y02 | Passed in separate route and clipboard windows | 200 controlled history records; loaded-window end reached 59 without reloading the document. |
| Y07 | Passed | Portrait and landscape settings/navigation/clipboard; original direction restored. |
| CHERRY | Passed | No optical flicker acceptance; ordinary blocking-atomic output remains unchanged. |
| Orange / Y01 | Passed | Native menu, internal routes, in-place refresh and clipboard. |
| Y02-1 | Passed | Native menu, internal routes, in-place refresh and clipboard. |

The test harness originally inferred a visible Forward button from an allocated
hidden internal target, which is incorrect. Its hit testing was corrected
against the production geometry and DRM images. Y07's system panel retains its
native orientation after browser rotation; an old edge-swipe test opened that
panel. UI navigation is checked with the native Back control instead. No touch
permission or system-edge rule was relaxed, and this is not an edge-gesture
acceptance result.

All five devices finished with the same ordinary AMR installed. User-data
hashes, MiniApp host identity and boot identity stayed unchanged. Owned
processes, selected DRM planes, session IPC, application swap and test forwards
were released; there were no added modules after cleanup. The isolated test
Profiles and named temporary helper directories were removed afterwards.

## Ordinary Package

- App ID: `8001237796221269`; version: `1.1.3`.
- SHA256: `5c70787527afdbc4f360e70f6b1bf8566a4c795d58e9eef1cb08b5b4b39d69b4`.
- Build directory: `/srv/Pb-build/Pb/builds/ui-merge-20261207.96Dz9X`.
- Ordinary AMR: `packages/miniapp-_fdunt7r/8001237796221269.1_1_3.amr`.
- Private bounded diagnostic AMR is separate and is not the deliverable.
- `kms_flip_completion_trial` is false. Diagnostic ports and timed exits are
  not enabled in the ordinary package.
- Machine evidence: `/srv/Pb-build/Pb/observations/ui-merge-20261207`.
  Generated logs, screenshots, credentials and binaries are not committed.

This batch does not certify optical CHERRY flicker, gameplay performance,
audio, OTA, public licensing or the browser sandbox. Existing failure evidence
and protected rollback AMRs remain available.
