# Repository Guidelines

## Project Structure

This source-only repository adapts Chromium to ARM64 HaasUI dictionary pens.
`chromium/embedder/` is the authoritative Content/Views shell; `patches/` and
`dependency-patches/` hold pinned upstream changes. `chromium/platform/` and
`runtime/` implement cooperative output, input and native supervision.
`src/` hosts the MiniApp fullscreen `<hole>` and keyboard lifecycle; `jsapi/`
contains the native bridge. `tools/` records architecture and acceptance.

`wpe-drm/` retains shared modules and legacy source needed by Chromium assembly
and regressions. Do not remove it based on its name alone. Do not restore WPE
binaries or import the old repository history.

## Development Commands

- `npm ci`: install the pinned Falcon dependencies.
- `npm test`: source fixtures, native logic/sanitizer tests and patch checks.
- `npm run build:engine`: build the independent `pen_browser` target.
- `npm run build:platform`: build the cooperative platform components.
- `npm run assemble:runtime -- --variant cpu-clean`: assemble a qualified runtime.
- `npm run verify:runtime -- /absolute/runtime`: validate assembled binaries.
- `npm run build -- --runtime /absolute/runtime --jsapi /absolute/libjsapi_browser.so --package-root /absolute/output`: package the independent test app.

Prepare the SDK and fixed upstream worktree separately. Default build root is
`/srv/wpe-build`; use six compile jobs and one linker unless explicitly changed.
Never start a second Ninja against an active build directory.

## Style And Tests

Use two-space Vue/JS indentation and existing C/C++ conventions. Make manual
edits with focused patches. Keep embedder/platform overlays authoritative;
engine changes belong in patch series, not duplicate source mirrors.

JavaScript fixtures live in `scripts/test_*.mjs`; Chromium tests and web fixtures
live in `chromium/tests/`. Test actual state machines and resource ownership.
Source tests do not certify rebuilt binaries or hardware behavior. Do not weaken
runtime, licensing or manifest validation to make source-only tests pass.

## Devices And Delivery

Use `tools/ADB_DEVICE_MATRIX.md` and explicit `adb -s`; verify AArch64 before
installing. Test appId `8001779591038450` must not overwrite WPE `8001779591038449`.
Preserve user data and unrelated changes. Stop owned processes and release owned
planes/modules after testing; report offline cases as pending.

Keep commits imperative and scoped. Include test results, device evidence and
remaining limitations in PRs. Never commit credentials, device logs, AMRs, ELF/KO
payloads, caches or SDKs. Preserve upstream notices byte-for-byte. Private hosting
does not waive public licensing or sandbox release requirements.
