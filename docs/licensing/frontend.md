# Falcon frontend provenance (Pb 1.2.1)

This covers the device JavaScript build, not the web preview, native runtime,
or authority to redistribute. Repository location is not evidence of authorship.
Only eligible original Pb contributions use AGPL-3.0-only OR
LicenseRef-Pb-Alternative. See the [PenChat scope](penchat-scope.md) for the
owner's update adaptation in `src/utils/update-install.js`. Retain the
original Apache-2.0 notices and the separate Noto OFL.

## Actual bundle

`chromium/build_miniapp.py` preloads `scripts/audit_frontend.cjs` into the
isolated, silent aiot-cli device build. It observes the same Rollup write,
without changing plugins' transforms, minifying or enabling QuickJS compilation.
`frontend-bundle.json` is a private sidecar in the stage next to the archive,
not an app resource. It records relative module IDs (including query variants),
input and transformed SHA-256, Rollup rendered lengths, chunk SHA-256, imports,
injected helpers and copied images. A zero rendered length is not evidence of
shipped code. Staged package.json (scripts removed) and src/app.json (launch
properties) can legitimately differ from source. No code bodies are recorded.

The offline 1.2.1 fixture produced four entries (app, index, browser, frame)
and four shared/lazy chunks (base-page, browser-entry, update-install,
falcon-legal). Use the report for actual names, not guessed hash suffixes.

| Origin | Evidence and disposition |
| --- | --- |
| aiot-vue-cli 1.0.32 | Build tool **and** code contributor. `src/rollup-plugins/app.js` adds metadata, App registration and one dynamic page loader under `src/app.js`; the original has the `?from=originapp.js` query. The computed `import(pagePath)` is not an npm module or a static Rollup edge. |
| Same tarball | `src/rollup-plugins/falcon-vue.js`, `style-json.js` and `cli-libs/vue/packages/weex-template-compiler/build.js` (falcon-template-compiler 2.6.12-falcon3) generate render functions, bindings and styles for four Vue components. `image.js` emits paths and copies PNGs outside Rollup assets. |
| vue-template-es2015-compiler 1.9.1 | Its Vue Buble fork in `buble.js` injects the literal _vm/_h/_c render prologue four times. No compiler or Vue runtime module is embedded. |
| Rollup 2.80.0 | Host bundler emitting ES syntax and chunk linkage; no rendered Rollup library, CommonJS virtual helper or other npm module in this graph. Build-time plugins and the rest of the dev tree are not a shipped-package list. |
| falcon-ui 2.0.2 / bindingx-parser 0.0.3 | Declared dependency and transitive dependency, not rendered. Package metadata in JS does not imply implementation inclusion. |
| Externals | `$am` (including a dynamic import), `global` and `pm` are firmware imports; `browser` is the separate native Pb bridge. `$falcon` is a host global. Configured exclusions vue and falcon-vue-render are not observed imports. Presence or behavior on hardware is not verified. |

Unreviewed rendered module origins, changed externals, missing helpers and
unexpected JS/images fail the audit. It is not a general detector of copied
code within project files or an integrity audit of every host tool. The
packager checks staged and archived frontend bytes and requires
`licenses/frontend/NOTICE.txt` via the pb_legal catalog at
`assets/pb-legal/texts/<notice_sha256>.txt`. The host-side report is not a
signature; retain the stage, report and archive receipt together.

## Evidence

`licenses/frontend/source-lock.json` binds registry URLs, versions, SRI,
package declarations, selected generator/loader bytes, the notice and local
asset provenance. The installed lock lacks license fields: declarations come
from the corresponding package.json, not a license guess from npm names.
Neither emitting tarball has a top-level LICENSE. aiot-vue-cli supplies no
author in its package.json. Its three nested licenses concern falcon-styler
and web loaders. The MIT permission/warranty paragraphs in NOTICE.txt reproduce
the text starting at “Permission” in the pinned web-loaders/falcon-vue-loader/LICENSE
as standard MIT wording, not its component-specific copyright or a grant
covering unrelated files. Missing helper-specific notices remain a review gap.

Offline checks from the project root after locked dependencies are available:

```sh
python3 -B scripts/audit_frontend.py
python3 -B scripts/test_frontend.py --scratch /absolute/existing/scratch
python3 -B scripts/audit_frontend.py --registry-dir /absolute/tarballs
python3 -B scripts/audit_frontend.py --stage /absolute/lightweight-stage
python3 -B scripts/audit_frontend.py --archive /absolute/stage/app.amr
```

The test copies only frontend inputs and links installed modules. It runs
`aiot-cli --silent build` without packing, plus a frontend-only ZIP fixture.
The registry option requires the five tarballs named by URL basename; it
checks SHA-512 before comparing members without extraction. No download,
user cache lookup, device, token or upload is part of these checks. For a
changed dependency re-review the real graph, generated fragments, declarations
and notices against exact tarballs before updating pins.

## Periodic data

`src/data/periodic-elements.json` records CIAAW 2024, retrieval 2026-12-02:

| Original response | Recorded SHA-256 |
| --- | --- |
| [Standard](https://ciaaw.org/atomic-weights.htm) | `b48282594b1fb01eee3cbc9d469ce5e3483b628157ea1b09ede33e3476895cf2` |
| [Abridged](https://ciaaw.org/abridged-atomic-weights.htm) | `f9e9554471749c55a624aec55151922470a7f4104c62811eb194fed9731b907d` |

The generator takes atomic numbers, symbols, English names and weight fields
from the two tables. Of 118 entries, 14 have standard intervals, 70 other
standard values and 34 no standard weight. Display labels omit abridged
uncertainties; missing values are not invented masses. Chinese names are
local generator inputs; placement, layout, theme and icon geometry are local
presentation choices. No Pb claim is made over scientific facts, names,
source HTML, page styling, publications, fonts or third-party rights.

The pinned provenance manifests in `src/assets/periodic/` and
`src/assets/periodic-chart/` bind the Noto Sans CJK SC revision and font hash,
generators, dataset, layout, theme, 240px icon, 118 light glyph PNGs, two
outlined SVG masters and 190 chart PNGs (118 dark names, two overviews and
35 tiles per theme). The source lock additionally binds both JS image maps,
data generator, requirements, OFL and asset documentation. Only the PNGs
and icon are image payloads, not SVG masters, source pages or a font.
`node scripts/test_periodic_table.mjs` checks the vector labels, glyph
references, placements, icon and image bindings.

Local checks verify pinned bytes, not the original retrieval or a fresh render.
With independently preserved inputs, additionally run:

```sh
python3 -B scripts/audit_frontend.py --ciaaw-dir /absolute/responses --font /absolute/NotoSansCJKsc-Regular.otf
```

Supply both HTML response bodies under their original basenames. This verifies
their digests and replays the unchanged parser offline, comparing all records;
the date is historical. The font option verifies bytes only. Do not ship
the originals or assume these checks grant permission to redistribute them.
