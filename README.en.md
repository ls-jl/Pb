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
# Pb

Chromium integration for **Linux / AArch64 HaasUI dictionary pens**, installed as
**元素周期表**. The default page is a fullscreen offline Falcon periodic table with
pinch zoom and panning. Tap the same **Cr or Pb five times** to open the browser
launcher, then start the browser. The periodic table does not start Chromium.
Application identity, browser data and update protocol URLs are preserved.

[简体中文](README.md)

## Before installing

**The current browser runs without the Chromium sandbox.** A malicious page
could access local data or affect the device. Use only trusted content in a
controlled environment, not for general browsing, sensitive accounts or payments.
Browser terms appear only before the first browser launch, including direct
launch and automatic reopening after an update. Scroll to the end unless all
terms already fit. Declining returns to the table without changing startup
preferences. The old notice does not count as consent. Acceptance is local,
separate from diagnostics and valid for this session only if saving fails.
Once saved, only a terms revision or material risk change requires renewed consent.
Project publication is separate from
sandbox acceptance and is not a security certification.

**AMRs containing the proprietary driver are only for devices manufactured
under Arm licence with a Mali GPU.** The current target is Rockchip dictionary
pens with Mali-G52. The unmodified g29p1 driver retains its
[vendor licence](licenses/mali/END_USER_LICENCE_AGREEMENT.txt).
Selecting CPU rendering or falling back to it does not remove the driver or
change that scope. Use a build without this driver on other platforms.
This target restriction does not limit use or porting of Pb source under its licences.

The current dev source adds per-Profile HTTP, HTTPS and SOCKS5 proxy settings;
see [configuration and scope](tools/PROXY_SUPPORT.md). This is not part of the
previously published package until a matching build is delivered.

## Device names

| Youdao model | Firmware code |
| --- | --- |
| X7 | Y01 / Orange |
| X7 Pro | Y02 |
| X7 Pro (long battery life edition) | Y02-1 |
| SpaceX | Y07 |
| X3S | CHERRY |

See the [compatibility table in Chinese](README.md#设备兼容性) for tested builds and limitations.

## Historical download: 1.1.3 Public Test

- [Download AMR](https://cdn.ls-jl.cn/chromium-test/1.1.3/8001237796221269.1_1_3.amr)
  · [SHA256](https://cdn.ls-jl.cn/chromium-test/1.1.3/8001237796221269.1_1_3.amr.sha256)
  · [Release notes](https://cdn.ls-jl.cn/chromium-test/1.1.3/release_note.md)
- AArch64 package, appId `8001237796221269`, approximately 137 MB.
- This version fixes selection-menu tap-through, accidental selection dismissal
  and a related brief-stall path. It also improves geometry-based keyboard
  defaults and narrow-portrait key widths, preserving saved user preferences.
- This batch covers X7 Pro (Y02) and SpaceX (Y07): four orientations, CPU/GPU, keyboards,
  repeated copy/paste, media and cleanup. Historical results do not qualify every
  model for this build; see [1.1.3 validation](tools/KEYBOARD_113_STATUS.md).

> This remains a **development no-sandbox test build**, not a security-qualified
> production release. Avoid sensitive accounts and untrusted pages. The test
> update channel is separate from the standard channel and off by default;
> enable it explicitly under **Settings → About → Update**.

## Browser Capabilities

- **Native UI:** Views/Skia capsule address bar, circular navigation controls,
  Tabs, menus, Chinese/English UI and themes.
- **Tabs and data:** no fixed logical-tab cap, one active webpage, Profiles,
  history, bookmarks and isolated site data. Resources remain the practical tab
  limit; the Profile count limit is unchanged.
- **Input:** native multitouch, four-way rotation, 26-key/T9 pinyin, English,
  Unicode emoji, selections and clipboard. Keyboard defaults follow panel
  geometry rather than product-name whitelists.
- **Page tools:** temporary zoom, virtual-canvas ratios and panning, toolbar
  visibility, mute and audio-output selection.
- **Media and permissions:** Mali composition, MPP integration, WebRTC, and
  camera/microphone permission and status controls. Hardware acceleration
  depends on the actual firmware and drivers, not merely an AArch64 CPU.
- **Extensions:** native MV3 execution/management and local installation;
  arbitrary Chrome/Edge extensions and vendor-store integration are not promised.
- **Updates and feedback:** standard/test channels, native installation handoff,
  opt-in diagnostics and manual reports from the launcher.

## Architecture And Boundaries

See [standalone status and limits](tools/CHROMIUM_STANDALONE_STATUS.md).
Device trials require a package with the content-bound `chromium-standalone-v3`
launch contract. Historical packages remain inspectable, not launchable as new
builds. Rebuild matching artifacts after critical source/JSAPI/runtime changes;
never retrofit old manifests or markers.

The independent Content/Views `pen_browser` uses a HaasUI MiniApp fullscreen
`<hole>` and cooperative Weston. Input remains the native
`evdev → Weston → Wayland → Chromium` multitouch pipeline.

This repository starts with a fresh source snapshot, without the old WPE Git
history. It uses independent browser data and provides no WPE data import.
See [acceptance gates](tools/CHROMIUM_ADAPTATION_GATES.md) for current evidence
and remaining limitations; historical reports are not universal acceptance.

## Source Layout

- `chromium/embedder/`: authoritative production browser shell sources.
- `chromium/patches/`, `chromium/dependency-patches/`: pinned engine/dependency changes.
- `chromium/platform/`, `runtime/`: output, input and native supervision.
- `chromium/shared/`: shared DMA-BUF helpers; `chromium/gpu/`: Mali ABI wrappers.
- `chromium/input-method/`: independent Pb decoder, pinned Rime data, learning adapter and notices.
- `chromium/tests/`: fixtures, native sanitizer tests and explicit device trials.
- `src/`, `jsapi/`: MiniApp lifecycle, keyboard and native bridge.
- `scripts/`, `tools/`: build entry points, device matrix and acceptance records.
- `licenses/`, `chromium/licenses/`: upstream texts, provenance and engine notices.

Production launches only through the native `browser-supervisor`, with no shell
fallback. Content Shell remains an explicit diagnostic target, not a MiniApp engine.

Chromium Views/Skia renders the built-in keyboard and candidates without LVGL or
Falcon forwarding webpage touch coordinates. Native `TextInputClient` editing
targets the actual editor, including cross-origin frames. Explicitly switching
to the system IME uses the existing keyboard bridge. The MiniApp supplies the
hole, host lifecycle and native update handoff. See
[local keyboard status](tools/CHROMIUM_LOCAL_KEYBOARD_STATUS.md).

Pb Bilibili and Pb Douyin are separate add-ons. Their own code uses Apache-2.0,
not the Pb dual grant. Their upstream dependencies and icons retain their terms.
No add-on checkout is required to build Pb.

See [extension interfaces](tools/CHROMIUM_EXTENSIONS.md) for the native management
contract and runtime integration boundaries. The source now integrates native
MV3 execution, enable/disable, reload, permissions and removal. Current sources
also provide local-directory and ZIP/CRX selection with permission confirmation.
This is not Chrome Web Store/Edge store integration, account synchronization or
automatic extension updates. See [productionization status](tools/PRODUCTION_SECURITY_EXTENSIONS.md)
for current local-installation and safety boundaries. Source tests do not certify
arbitrary extension compatibility.

Development sources now use a translucent native capsule with left menu and
right refresh/stop controls, flanked by circular history and Tabs buttons.
The compact capsule retains the complete domain. See [capsule migration](tools/CHROMIUM_CAPSULE_TOOLBAR.md)
for interaction rules and historical limits. The capsule UI is now packaged;
use the matching version's evidence for current device acceptance.

Camera/microphone controls are under **Menu → Site permissions**, also available
through **Settings → Privacy & cookies**. A menu status dot summarizes live
activity or failures; its permission panel shows the requesting site, stop/block and reset
controls in its panel. Eligible foreground requests use native confirmation without
an extra short-lived tap token. Decisions are document-scoped and can be blocked
or reset there. Permission, foreground-authority and device errors are distinct;
HTTPS and iframe policy remain enforced. See [permission evidence and limits](tools/CHROMIUM_SITE_PERMISSIONS_STATUS.md).

Updates are under **Menu → Settings → About → Update**. Application
and Chromium engine versions are shown separately. The native updater reads
stable three-part release directories, cumulative plain-text notes and a single
AMR from `https://cdn.ls-jl.cn/chromium/`. Explicitly enabling the test channel
switches checks to `https://cdn.ls-jl.cn/chromium-test/`. Downloads are cancellable,
bounded and validated before handoff. Native installation capability checks the
actual Falcon interface, instance, application context and verifier, not model
names or firmware-hash whitelists. When available, the browser saves data and
exits; after resource cleanup, the launcher submits installation to Falcon and
reads back the installed version/result before reopening. Only this application
can be updated. Missing/rejected interfaces, failed cleanup and unknown results
retain the verified archive and report the actual stage instead of claiming
success. See [native update bridge](tools/CHROMIUM_UPDATE_BRIDGE_STATUS.md)
and [update/diagnostic protocol](tools/CHROMIUM_UPDATE_DIAGNOSTICS_STATUS.md).

## Build And Test

This is a source repository. AMRs, ELFs, kernel modules, cross SDKs, complete upstream
source trees, caches and device logs are excluded. Dependency pins remain in
`package-lock.json` and `chromium/sources.json`.

```sh
npm ci
python3 -B chromium/runtime_assets.py fetch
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
Custom output roots also need the verified, pinned MPP/Weston dependency
checkouts; an output directory alone is not a complete build environment.
The 1.1.3 glibc 2.31 result comes from target-sysroot and actual symbol-provider
checks, not the host's glibc version or acceptance on every 2.31 firmware.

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
Only the explicit fetch step downloads the pinned Noto Sans SC font. Assembly
checks [fonts and CA certificates](licenses/runtime-assets/NOTICES.txt) offline.
See also [frontend provenance](docs/licensing/frontend.md). GPU input, licensing and
release gates remain. The source relocation is not a rebuilt-binary or hardware
pass; see [source boundaries](tools/REPOSITORY_SNAPSHOT.md).

## Devices And Licensing

See the [corresponding-source entry](chromium/source-delivery/README.md) for the
four kernel modules actually shipped in 1.1.3, their source/patch locations,
configuration and build inputs, public GPU source kit and embedded allocator
source. The version index and offline checker bind these materials to the AMR.

Use explicit `adb -s <serial>` and the [device matrix](tools/ADB_DEVICE_MATRIX.md).
Install only on verified ARM64 pens, never phones or ARMv7 devices. The test
appId is `8001237796221269`; retain WPE appId `8001779591038449` and user data.
The retired Chromium identity is a separate application, not a data fallback.
Existing archives retain their old identity; see the [identity change](tools/CHROMIUM_APP_ID_CHANGE.md).
Clean up owned processes, planes, forwards and modules after testing.

Eligible original Pb code is available under **AGPL-3.0-only** or a separate
written grant limited to its express terms. The latter is not automatic and
does not limit the AGPL option. Only Covered Pb Code under the AGPL option
carries the removable [Mali Linking Exception 1.0](LICENSES/Pb-Mali-Linking-Exception-1.0.txt).
It grants no driver rights and does not clear a combined binary or alter third-party terms.
See [LICENSE](LICENSE), [scope](LICENSING.md)
and [contributing](CONTRIBUTING.md). Use the launch screen or `pb://licenses/`
for offline notices. Match [source deliveries](chromium/source-delivery/README.md)
by AMR SHA256, not just version. The repository includes [Falcon SDK inputs](licenses/falcon-sdk/README.md)
whose redistribution rights have not been fully established.
Upstream Chromium, dependencies,
kernel and driver code retains its own licensing; see
[third-party notices](THIRD_PARTY_LICENSES.md) and `licenses/`.
The exact [1.1.3 GPU source/build kit](https://cdn.ls-jl.cn/chromium-source/1.1.3/stock-gpu-source.tar.gz)
is public. The [source index](https://cdn.ls-jl.cn/chromium-test/1.1.3/source-index.json)
binds the AMR, modules and sources by hash. Allocator sources, build receipt and
notices are embedded under `assets/browser-runtime/share/licenses/pen-system-heap/`
in the AMR. These materials do not replace whole-product security, patent,
license-scope or cross-device acceptance, or rewrite existing release gates.

Routine development stays on `dev`; confirmed versions are integrated into
`main`. Source integration and public testing do not automatically create a
formal GitHub Release. Cross toolchains, artifacts and user logs remain outside Git.
