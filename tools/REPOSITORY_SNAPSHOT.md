# Independent Chromium Repository Snapshot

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

## New Repository Entry Points

- Root README and contributor guidance describe Chromium rather than WPE.
- The npm package name remains lowercase `chromium_ydp`; the isolated MiniApp ID is
  `8001779591038450`, and the source app selects the Chromium engine.
- Build/assembly aliases invoke Pen Browser and the cooperative platform.
- The About page's project link points to `ls-jl/Chromium_YDP`; while private,
  GitHub requires an authorized account to view it.
- `npm test` keeps the source regressions; absent legacy WPE runtime checks
  require an explicit `WPE_VALIDATE_LEGACY_RUNTIME=1`.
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

Shared and legacy `wpe-drm/` source remains until its active dependencies can
be separated with regression coverage. No WPE engine is included in this
source snapshot or in the Chromium-only packaging path.

## Rebuild Boundary

This migration is not an engine rebuild or device installation. Existing
runtime manifests and rollback AMRs stay with their original build inputs;
they must not be relabeled as artifacts of this repository. Prepare an
independent pinned upstream worktree, SDK and output directory before building.
Do not reuse an active Ninja output directory from the original project.

The snapshot does not change sandbox, licensing, GPU admission, user data or
hardware acceptance policy. Current acceptance remains indexed in
`CHROMIUM_ADAPTATION_GATES.md`.
