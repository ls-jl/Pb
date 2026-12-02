# Pb Rename and Falcon Entry

## Identity and Compatibility

- Project and private GitHub repository: `Pb`, <https://github.com/ls-jl/Pb>.
- Installed application name: `元素周期表` (initial rename builds used `元素周期表Pro`).
- Branch: `feat/branding-launch`, based on `efe5cf5`.
- Version remains `1.1.2`; App ID remains `8001237796221269`.
- Browser data, Profile IDs, Cookie storage, JSAPI contracts, `chromium://`,
  `CHROMIUM_*` configuration APIs, and `/chromium/` / `/chromium-test/` OTA
  endpoints remain unchanged. This is not a new or empty browser installation.
- Chromium is still the engine name. Upstream attribution, canonical driver
  licenses and historical source origins retain their original names.

## Entry Pages

The default `index` is an offline native Falcon periodic table. It does not
start Chromium, Weston or a GPU session. The 118-element dataset preserves
CIAAW 2024 full and abridged standard atomic weights, including intervals and
uncertainties. Elements without a standard atomic weight are explicitly marked.

The table fills the page without fixed title, legend or detail bands. It starts
at readable 100% scale for panning; tapping the zoom percentage fits all 118
elements. Zoom and element details use small floating controls. A data-bound
overview and visible detail tiles replace per-move
rebuilding of all element widgets. Drawing and hit testing share
`src/data/periodic-layout.json`; the tile budget is bounded, and paint timers
and gesture controllers are not reactive Vue state.

Pan and two-finger zoom use a bounded viewport model. Tap an element to inspect
its exact standard atomic weight. Tap either Cr or Pb five times, with no intervening pan,
zoom or other element selection, to enter `browser`. This is the original
Falcon browser launcher; `frame` remains the native browser hole page.
An already submitted self-update may resume the existing launcher only when
the native operation, target/current version and reopen status agree.

Chinese element-name images are generated from the pinned official Noto CJK
source. The 240x240 launcher icon shows only `82`, `Pb` and `207.2`, with
56px transparent rounded corners and no Chinese name. See `assets/licenses/pb-icon/README.md` and
`src/assets/periodic/provenance.json`; no installed firmware font is assumed to
contain the newest element names.
The full chart and detail-tile hashes are in
`src/assets/periodic-chart/provenance.json`, including their dataset, geometry,
generator and pinned-font inputs. These source checks do not certify native
frame rate; existing installed packages retain their original identity until
the next explicitly requested build and install.

## Directory Mapping

| Old location | New location |
| --- | --- |
| `miniapp-projects/chromium_ydp` | `miniapp-projects/Pb` |
| `miniapp-projects/chromium_ydp-platform` | `miniapp-projects/Pb-platform` |
| `miniapp-projects/chromium_ydp-bluetooth` | `miniapp-projects/Pb-bluetooth` |
| `miniapp-projects/chromium_ydp-mesa` | `miniapp-projects/Pb-mesa` |
| `/srv/chromium-build` | `/srv/Pb-build` |
| Build root `chromium-build/` | Build root `host/` |
| Build root `chromium-pen/` | Build root `Pb/` |

The filesystem move completed on 2026-12-02, with no active Ninja or compiler.
The build root and its two internal directories were renamed on the same
filesystem, not copied. The old root no longer exists; there is no compatibility
link or automatic old-root fallback.

`host/venv` was recreated at its final path with the existing pins:
Pillow 11.3.0, pyelftools 0.32 and websocket-client 1.8.0. Its obsolete predecessor
was removed after import/version checks. SDK path relocation updated 306 mutable
pkg-config/CMake/libtool metadata files. The Meson cross file and its inputs
record were regenerated with `sdk_config.py`; the default JSAPI CMake directory
was regenerated with `cmake --fresh`. Upstream Git worktree registration was
repaired without changing its patched source content.

Build-environment regression and 17 SDK-input tests passed at the new paths.
Target pkg-config queries resolve to the new SDK. Full build preflight found
all prerequisites but stopped at the unchanged 20 GiB free-space gate. No GN
regeneration, Ninja build or completed-engine receipt was produced in this
follow-up; the normal engine entry regenerates GN before its next build.
Do not edit old receipts to pretend a rebuild occurred.

The machine-local SDK metadata change inventory is stored outside Git at
`/srv/Pb-build/Pb/observations/pb-path-migration-20261202/sdk-metadata.json`.

Historical AMRs, runtime manifests, test records, source snapshots and older
branches can contain old paths. They remain evidence, not active build defaults.
Their hashes and upstream notices must not be rewritten for branding.

## Focused Validation

- `node scripts/test_periodic_table.mjs`: all 118 entries and glyph hashes,
  placement, pan/pinch cancellation, five taps, lifecycle, native template
  compilation and self-update resume conditions.
- `node scripts/test_page_lifecycle.mjs` and
  `node scripts/test_application_launch.mjs`: original launcher and browser
  lifecycle contracts after moving the launcher to `browser`.
- `node scripts/test_build_environment.mjs` and
  `python3 chromium/tests/test_sdk_inputs.py`: new defaults and explicit
  environment overrides without modifying unrelated SDKs or user data.
- Falcon Web preview is a UI check only. It is not evidence of physical
  touchscreen pinch behavior or native GPU/browser acceptance.

The fullscreen-table follow-up passed the production Falcon page compilation,
native asset plugin checks, gesture/lifecycle tests, and the existing launcher
and application-lifecycle regressions. `npm run build:web` also passed. SDK Web
preview checks covered 936x280, 960x266, 280x936, 266x960, 568x1210 and 1210x568:
the table viewport starts at (0,0), defaults to 100% scale, and the zoom controls
and element detail card remain inside the screen. These are source/preview
results, not a measured native frame-rate improvement. Panning tests verify
reuse of tile styles, coalescing of 300 input updates into one pending paint,
and cancellation on release or page hide.

No AMR packaging, device install, code push or release is part of this rename.
