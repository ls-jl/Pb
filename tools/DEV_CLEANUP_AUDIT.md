# Dev source cleanup, 2026-12-06

Baseline: `dev@3524b7e`. This is a static inventory and a review of the
changed production paths, not a claim of line-by-line certification of the
upstream engine, firmware SDK or every conditional build.

## Branch reconciliation

- `feat/interaction-extensions@5409249` is an ancestor of the baseline
  (35 dev-only commits; zero extension-only commits). The two recorded merges
  are `7b5c5b5` and `570e2c3`. No additional merge is necessary.
- The extension worktree also contains uncommitted JSBrowser touch-discovery
  and test-script ordering edits. The declaration, config access, validation
  sites and test invocations were compared with dev: these fixes are already
  represented. That worktree was left untouched. No remote plugin branch was
  listed at the time of review.

## Scope and decisions

The inventory covered 3,151 tracked paths at baseline. Checked entry points
and references across MiniApp pages, JSAPI registration, embedder/GN,
platform/runtime, patch series, extension manifests and package builders.
Checked all 228 declared overlay destinations for unique source mapping.
Single-occurrence symbols and repeated blocks were candidates for inspection,
not deletion criteria.

| Area | Decision |
| --- | --- |
| Internal UI | Remove the unreachable native settings toggle, history/bookmark, permission detail and diagnostics page implementations. Keep the native confirmation, editor, and page tools. DOM refresh uses its existing token indexes; opening/deleting a history item now identifies the record independently of its label. |
| Session database | Reuse a single prepared navigation query across all tabs and both history directions. Reuse the desired-position map to detect duplicate IDs before saving. No schema or data migration. |
| Toolbar and updates | Skip hidden text-layer measurements, unchanged paint requests and allocating an invisible notice background. Remove unused capsule styling and power-button painter. Avoid a duplicate installer-capability refresh when checking on entry. |
| Keyboard and rotation | Share keyboard reply validation and atomic mailbox publication; retain the different terminal/update semantics. Use the existing calibration phase rather than a second armed flag and remove the write-only quadrant. |
| Extensions | Share deterministic ZIP construction only; retain independent manifests, allowlisted payloads, IDs, timestamps and command-line entry points. Both ZIPs, checksum sidecars and receipts were compared byte-for-byte before and after. |

Not removed: Chromium virtual overrides, conditional GPU/firmware and diagnostic
paths, legacy exit-record decoding, dynamically referenced periodic-table assets,
kernel source/licensing bundles and historical acceptance fixtures. Their absence
from one normal build is not proof that they are obsolete.

## Verification boundary

Focused host tests used real SQLite and production presentation/state-machine
methods (with UI/hardware boundaries mocked). Covered sparse/reordered tab IDs,
empty history directions, independent direction limits, same-title action
reordering/removal, update checks and consent, keyboard edge admission and
calibration. Built the AArch64 JSAPI and Weston modules; compiled changed
embedder translation units with pinned ARM64 flags. No full engine relink,
AMR, device performance measurement, OTA publication or release regression.
Local build and comparison evidence: `/srv/Pb-build/Pb/builds/dev-cleanup-20261206.g8iNse/`.
