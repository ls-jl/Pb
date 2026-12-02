# Pb

The installed name is **元素周期表**. The default page is a fullscreen offline Falcon
periodic table with pinch zoom and panning. Tap either Cr or Pb five times consecutively to
open the original browser launcher. The table does not start Chromium.
Application identity, browser data paths and update protocol URLs are preserved.

See [standalone status and limits](tools/CHROMIUM_STANDALONE_STATUS.md).
Device trials require a package with the content-bound `chromium-standalone-v3`
launch contract. Historical packages remain inspectable, not launchable as new
builds. Rebuild matching artifacts after critical source/JSAPI/runtime changes;
never retrofit old manifests or markers.

[简体中文](README.md)

Chromium integration for ARM64 dictionary pens: an independent Content/Views
`pen_browser`, a HaasUI MiniApp fullscreen `<hole>`, cooperative Weston,
native local keyboard integration, rotation, and Mali/MPP support.

Logical tabs have no fixed count cap. Only one page stays active; inactive tabs
retain URLs and navigation stacks. Available resources remain the practical
limit, and the Profile count limit is unchanged.

This repository starts with a fresh source snapshot, without the old WPE Git
history. It uses independent browser data and provides no WPE data import.
See [acceptance gates](tools/CHROMIUM_ADAPTATION_GATES.md) for current evidence
and remaining limitations; historical reports are not universal acceptance.

## Source Layout

- `chromium/embedder/`: authoritative production browser shell sources.
- `chromium/patches/`, `chromium/dependency-patches/`: pinned engine/dependency changes.
- `chromium/platform/`, `runtime/`: output, input and native supervision.
- `chromium/shared/`: shared DMA-BUF helpers; `chromium/gpu/`: Mali ABI wrappers.
- `chromium/input-method/`: standalone PenChat-derived pinyin, dictionaries and original notices.
- `chromium/tests/`: fixtures, native sanitizer tests and explicit device trials.
- `src/`, `jsapi/`: MiniApp lifecycle, keyboard and native bridge.
- `scripts/`, `tools/`: build entry points, device matrix and acceptance records.
- `licenses/`, `chromium/licenses/`: upstream texts, provenance and engine notices.

Production launches only through the native `browser-supervisor`, with no shell
fallback. Content Shell remains an explicit diagnostic target, not a MiniApp engine.

Chromium Views/Skia renders the keyboard and candidates, without LVGL, Falcon
textarea or Falcon touch mapping. Native `TextInputClient` editing targets the
actual focused editor, including cross-origin frames. The MiniApp remains a hole
and lifecycle host. See [local keyboard status](tools/CHROMIUM_LOCAL_KEYBOARD_STATUS.md).

See [extension interfaces](tools/CHROMIUM_EXTENSIONS.md) for the native management
contract and runtime integration boundaries. The source now integrates native
MV3 execution and management of loaded extensions; no installation UI is included.
Engine builds and device acceptance are tracked separately and do not certify
arbitrary Chrome extension compatibility.

Development sources now use a translucent native capsule with left menu and
right refresh/stop controls, flanked by circular history and Tabs buttons.
The compact capsule retains the complete domain. See [capsule migration](tools/CHROMIUM_CAPSULE_TOOLBAR.md)
for interaction rules and validation limits; this change has not been packaged or device-accepted.

Camera/microphone controls are under **Menu → Site permissions**, also available
through **Settings → Privacy & cookies**. A menu status dot summarizes live
activity or failures; its permission panel shows the requesting site, stop/block and reset
controls in its panel. Eligible foreground requests use native confirmation without
an extra short-lived tap token. Decisions are document-scoped and can be blocked
or reset there. Permission, foreground-authority and device errors are distinct;
HTTPS and iframe policy remain enforced. See [permission evidence and limits](tools/CHROMIUM_SITE_PERMISSIONS_STATUS.md).

Updates are under **Menu → Settings → About → Check for updates**. Application
and Chromium engine versions are shown separately. The native updater reads
stable three-part release directories, cumulative plain-text notes and a single
AMR from `https://cdn.ls-jl.cn/chromium/`. Downloads are cancellable, bounded and
validated before handoff. Automatic installation is not enabled in this build;
it requires a qualified firmware installer/library-mapping contract. The verified
archive is retained and the limitation is shown, without overwriting live libraries.
See [update acceptance and limits](tools/CHROMIUM_UPDATE_DIAGNOSTICS_STATUS.md).

## Build And Test

This is a source repository. AMRs, ELFs, kernel modules, SDKs, complete upstream
source trees, caches and device logs are excluded. Dependency pins remain in
`package-lock.json` and `chromium/sources.json`.

```sh
npm ci
npm run build:engine
npm run build:test-host
npm test
npm run test:updates
npm run build:platform
npm run assemble:runtime -- --variant cpu-clean
npm run verify:runtime -- /absolute/path/to/assembled-runtime
npm run build -- --runtime /absolute/path/to/assembled-runtime \
  --jsapi /absolute/path/to/libjsapi_browser.so \
  --package-root /absolute/path/to/package-output --without-log-upload
```

This command explicitly produces an offline package. Upload-enabled builds
require `--log-upload-token-file /absolute/path/to/private-token` (mode 0600,
outside Git). From 1.1.0, device uploads require explicit consent shared by the
launcher and browser settings; `--beta-auto-upload` is retired. The launcher can
submit the latest 2 MiB of sanitized runtime logs once after confirmation without
enabling automatic uploads. Upload-capable packages still require external
credentials. After opting in, startup and serious-failure diagnostics can be
sent automatically; device-free update-server issue reports remain independent.
Before distribution, verify consent and actual server receipt using the final
installed AMR.

Prepare the host tools and ARM64 SDK first; see [build and assembly details](chromium/README.md).
The work root is `/srv/Pb-build`. See the
[work-root migration status](tools/CHROMIUM_DIRECTORY_SEPARATION_STATUS.md)
for this host's prerequisites and outstanding build acceptance.
`CHROMIUM_SDK_ROOT` selects the external SDK
(default `/srv/Pb-build/sdk`); `CHROMIUM_PEN_ROOT` selects outputs (default
`/srv/Pb-build/Pb`). Use six compile jobs and one link job.
Adaptation sources are bound to the scripts' checkout. Run `unset PROJECT_ROOT`
if your shell inherited another project's root; SDK and output paths remain configurable.
Override `CHROMIUM_SOURCE` and `JOBS` as needed. Use an
isolated worktree/output directory rather than overwriting the original build.
Do not rewrite old manifests to represent newly built artifacts.
Host helpers are retained in `chromium/build-support/`. Set `CHROMIUM_BUILD_ROOT`
for tools/caches and `CHROMIUM_DEPS_MANIFEST` for the gclient sync revision
receipt. These SDK/checkout inputs are prepared separately, not committed.
The full regression suite needs the pinned host logic archives on a clean
checkout. `build:test-host` shares the engine lock; never run it alongside the
same output's Ninja. Host test archives are not runtime payloads.

`npm test` runs source regressions, not runtime/hardware acceptance. Runtime
assembly and packaging still enforce binary, ABI, dependency and source-input
validation. GPU assembly requires explicit
`--gpu-stage /absolute/path/to/qualified-gpu-stage`, including the qualified
`libpen-mali-gbm-compat.so` and `pen-gpu-probe` inputs. No old engine tree or
runtime assets are build dependencies. Mali notices come from `licenses/mali/`.
Build helpers into a fresh `GPU_BUILD_SOURCE` with `scripts/build_gpu_helpers.sh`,
then stage into a fresh `GPU_RUNTIME_DESTINATION` with `scripts/stage_gpu_runtime.sh`.
Assembly preserves the outputs and `gpu/mali/helper-build.json`, binding source,
compiler, linker inputs and hashes. Old stages are not retrofitted with receipts.
See [standalone SDK inputs](tools/CHROMIUM_SDK_INPUTS.md) for path and package rules.
Optional certificate assets live in `assets/certs/`. GPU input, licensing and
release gates remain. The source relocation is not a rebuilt-binary or hardware
pass; see [source boundaries](tools/REPOSITORY_SNAPSHOT.md).

## Devices And Licensing

Use explicit `adb -s <serial>` and the [device matrix](tools/ADB_DEVICE_MATRIX.md).
Install only on verified ARM64 pens, never phones or ARMv7 devices. The test
appId is `8001237796221269`; retain WPE appId `8001779591038449` and user data.
The retired Chromium identity is a separate application, not a data fallback.
Existing archives retain their old identity; see the [identity change](tools/CHROMIUM_APP_ID_CHANGE.md).
Clean up owned processes, planes, forwards and modules after testing.

Original project code uses [LICENSE](LICENSE). Upstream Chromium, dependencies,
kernel and driver code retains its own licensing; see
[third-party notices](THIRD_PARTY_LICENSES.md) and `licenses/`.
Private hosting is not public-release approval and does not bypass sandbox
or GPU-package release gates.
