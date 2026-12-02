# Pb Rename and Falcon Entry

## Identity and Compatibility

- Project and private GitHub repository: `Pb`, <https://github.com/ls-jl/Pb>.
- Installed application name: `元素周期表Pro`.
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

Pan and two-finger zoom use a bounded viewport model. Tap an element to inspect
its exact standard atomic weight. Tap Pb five times, with no intervening pan,
zoom or other element selection, to enter `browser`. This is the original
Falcon browser launcher; `frame` remains the native browser hole page.
An already submitted self-update may resume the existing launcher only when
the native operation, target/current version and reopen status agree.

Chinese element-name images and the 240x240 Pb icon are generated from the
pinned official Noto CJK source. See `assets/licenses/pb-icon/README.md` and
`src/assets/periodic/provenance.json`; no installed firmware font is assumed to
contain the newest element names.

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

The repository defaults now use `/srv/Pb-build`. The actual `/srv` root move
requires an administrator because `/srv` is root-owned. No compatibility link
or automatic old-root fallback is provided. Before moving it, stop builds and
servers using it. After the root move, rename its two internal directories,
recreate `host/venv`, and regenerate SDK cross files and build configurations
from the new defaults. Do not edit old receipts to pretend a rebuild occurred.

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

No AMR packaging, device install, code push or release is part of this rename.
