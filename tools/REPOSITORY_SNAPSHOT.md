# Independent Chromium Repository Snapshot

Current identity note (2026-11-22): the app now uses `8001237796221269`; this
dated export record retains its old identity. See [identity change](CHROMIUM_APP_ID_CHANGE.md).

## Scope

Created on 2026-10-31 for the private `ls-jl/Chromium_YDP` repository, with a
new `main` root commit and no imported Git objects, branches, tags or history.
The source was the current working tree of `web_browser` at base
`f6d34dd`, including the pending ANGLE legacy-Mali barrier, Poki regression
fixtures, touch-response changes, icon notices and associated status records.
The base revision is provenance only; the old repository remains unchanged.

The export retains source, patch series, overlay manifests, dependency pins,
tests and upstream license texts. It excludes `.git`, `.claude`, credentials,
logs, user databases, caches, dependencies, SDKs, runtime ELFs, KO payloads,
AMRs and archives. Existing historical Markdown evidence is retained as
documentation, not as new hardware acceptance.

## Standalone Source Cleanup, 2026-10-31

The initial export temporarily retained shared/legacy engine files. The
standalone layout separates the Chromium inputs: `chromium/shared/` owns the
DMA-BUF helper, `chromium/platform/` the touch-gesture implementation, and
`chromium/gpu/` the Mali facades/shim. Preserve the original MIT/project
attribution and any upstream notices; canonical driver license inputs remain
under `licenses/mali/`. Optional certificate assets use `assets/certs/`.
There is no build dependency on `wpe-drm/` or `assets/wpe-runtime/`.

WPE data discovery/import and WPE-only runbooks are removed from the current
workflow, not archived as supported options. Chromium import-era reports remain
only where they retain versioned storage-safety, UI or device evidence. Their
original paths, hashes, positive/negative results and acceptance limits are
historical, not current command instructions or qualification of moved sources.

Moved-file origins and original hashes are recorded in
[`chromium/shared/source-origins.json`](../chromium/shared/source-origins.json).
This is a source/provenance boundary, not an engine, platform, JSAPI or GPU
rebuild, test result or hardware pass. A new artifact needs fresh source-bound
receipts and its own acceptance; never rewrite an old hash to match this tree.

## Standalone Entry Points

- Root README and contributor guidance describe Chromium rather than WPE.
- The npm package name remains lowercase `chromium_ydp`; the isolated MiniApp ID is
  `8001779591038450`, and the source app selects the Chromium engine.
- Build/assembly aliases invoke Pen Browser and the cooperative platform.
- The About page's project link points to `ls-jl/Chromium_YDP`; while private,
  GitHub requires an authorized account to view it.
- `npm test` covers Chromium/shared source regressions, not a legacy runtime or
  rebuilt-binary/device qualification.
- Chromium runtime verification and packaging retain their full binary and
  source-binding gates. A private repository does not disable those checks.
- Source verification writes receipts below `CHROMIUM_PEN_ROOT`, allowing an
  isolated build without updating the original project's receipt directory.
- Previously external host environment, dependency-audit and disk-guard helpers
  are retained under `chromium/build-support/`, with relocated-path and actual
  process tests. SDK tools and gclient revision receipts remain external inputs.
- Tests that previously loaded fixed project commits use minimal hash-verified
  source fixtures/body digests instead. Failing regression controls remain;
  neither Git objects nor executable runtime payloads are imported.

Production uses native `browser-supervisor` without a shell fallback. Content
Shell is diagnostic-only. GPU assembly requires an explicit `--gpu-stage`;
helper names are `libpen-mali-gbm-compat.so` and `pen-gpu-probe`. The work root
remains `/srv/wpe-build`, the external `CHROMIUM_SDK_ROOT` defaults to
`/srv/wpe-build/sdk`, and `CHROMIUM_PEN_ROOT` outputs default to
`/srv/wpe-build/chromium-pen`. None of these external trees is committed here.

## Rebuild Boundary

This migration is not an engine rebuild or device installation. Existing
runtime manifests and rollback AMRs stay with their original build inputs;
they must not be relabeled as artifacts of this repository. Prepare an
independent pinned upstream worktree, SDK and output directory before building.
Do not reuse an active Ninja output directory from the original project.

The snapshot does not change sandbox, licensing, GPU admission, user data or
hardware acceptance policy. Current acceptance remains indexed in
`CHROMIUM_ADAPTATION_GATES.md`.
