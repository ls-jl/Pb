# Chromium_YDP

[简体中文](README.md)

Chromium integration for ARM64 dictionary pens: an independent Content/Views
`pen_browser`, a HaasUI MiniApp fullscreen `<hole>`, cooperative Weston,
system keyboard integration, rotation, and Mali/MPP support.

This repository starts with a fresh source snapshot, without the old WPE Git
history. It does not replace the existing WPE package or import its cookies.
See [acceptance gates](tools/CHROMIUM_ADAPTATION_GATES.md) for current evidence
and remaining limitations; historical reports are not universal acceptance.

## Source Layout

- `chromium/embedder/`: authoritative production browser shell sources.
- `chromium/patches/`, `dependency-patches/`: pinned engine/dependency changes.
- `chromium/platform/`, `runtime/`: output, input and native supervision.
- `chromium/tests/`: fixtures, native sanitizer tests and explicit device trials.
- `src/`, `jsapi/`: MiniApp lifecycle, keyboard and native bridge.
- `scripts/`, `tools/`: build entry points, device matrix and acceptance records.
- `wpe-drm/`: retained shared and legacy source. Some Chromium input, GPU
  assembly and regression checks still depend on it; no WPE engine is shipped.

## Build And Test

This is a source repository. AMRs, ELFs, kernel modules, SDKs, complete upstream
source trees, caches and device logs are excluded. Dependency pins remain in
`package-lock.json` and `chromium/sources.json`.

```sh
npm ci
npm test
npm run build:engine
npm run build:platform
npm run assemble:runtime -- --variant cpu-clean
npm run verify:runtime -- /absolute/path/to/assembled-runtime
npm run build -- --runtime /absolute/path/to/assembled-runtime \
  --jsapi /absolute/path/to/libjsapi_browser.so \
  --package-root /absolute/path/to/package-output
```

Prepare the host tools and ARM64 SDK first; see [build and assembly details](chromium/README.md).
The default root is `/srv/wpe-build`, with six compile jobs and one link job.
Override `CHROMIUM_SOURCE`, `CHROMIUM_PEN_ROOT` and `JOBS` as needed. Use an
isolated worktree/output directory rather than overwriting the original build.
Do not rewrite old manifests to represent newly built artifacts.
Host helpers are retained in `chromium/build-support/`. Set `CHROMIUM_BUILD_ROOT`
for tools/caches and `CHROMIUM_DEPS_MANIFEST` for the gclient sync revision
receipt. These SDK/checkout inputs are prepared separately, not committed.

`npm test` runs source regressions, not runtime/hardware acceptance. Runtime
assembly and packaging still enforce binary, ABI, dependency and source-input
validation. Legacy WPE artifact checks are opt-in through
`WPE_VALIDATE_LEGACY_RUNTIME=1`; WPE binaries are not included in this checkout.
GPU builds retain their explicit input, licensing and release gates.

## Devices And Licensing

Use explicit `adb -s <serial>` and the [device matrix](tools/ADB_DEVICE_MATRIX.md).
Install only on verified ARM64 pens, never phones or ARMv7 devices. The test
appId is `8001779591038450`; retain WPE appId `8001779591038449` and user data.
Clean up owned processes, planes, forwards and modules after testing.

Original project code uses [LICENSE](LICENSE). Upstream Chromium, WebKit,
kernel and driver code retains its own licensing; see
[third-party notices](THIRD_PARTY_LICENSES.md) and `licenses/`.
Private hosting is not public-release approval and does not bypass sandbox
or GPU-package release gates.
