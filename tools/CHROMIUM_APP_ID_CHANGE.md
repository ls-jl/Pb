# Chromium Application Identity Change

## Current Identity

On 2026-11-22 the user reported a collision and requested a randomly selected
replacement throughout the source project:

- Current Chromium app ID: `8001237796221269`.
- Retired Chromium app ID: `8001779591038450`.
- Unrelated WPE app ID: `8001779591038449`, unchanged and never an install target.

The new ID is a 16-digit decimal integer within the framework's exact JavaScript
numeric range. It was absent from other local MiniApp project metadata and from
Orange's registry/package path during the read-only check. Y02 was offline.
This does not reserve the ID globally or prove global uniqueness.

## Source Boundary

Package metadata, JSAPI permission/foreground/update gates, native update archive
and installer identity, package/source admission, diagnostic process paths,
trial controllers and synthetic test packages use the new ID. Cleanup and
archive-verifier defaults derive the current ID/version instead of using a
retired application or a fixed 1.0.0 filename. A source consistency regression
checks the declarations and rejects the retired ID in active code and diagnostic
controllers, allowing only the three exact rejection-fixture statements.
Real archive/cleanup regression fixtures explicitly reject the retired ID.

Historical AMRs, hashes, manifests, reports and provenance retain their original
identity. References to the retired ID in dated evidence are not current install
instructions. No archived AMR or build receipt is rewritten or resealed. The
previous 1.0.8 invited preview remains an old-ID artifact, not a new-ID delivery.

## Data And Installation

The framework treats the replacement as a different app, with its own package
and data root under `.../mini_app/pkg/8001237796221269/`. Existing old-ID data is
not moved, read as a fallback, imported or deleted. The retired namespace may
now belong to another developer and is never implicitly considered ours.

An old client cannot cross this identity boundary through an ordinary update:
the new validator rejects old-app AMRs, and the old validator rejects new-app
AMRs. Users must install a qualified new-ID package explicitly. Do not publish
different bytes over the old 1.0.8 package or bypass application-ID checks.

This source batch keeps application version 1.0.8. No engine, bridge, runtime or
AMR is rebuilt or installed, no device data is migrated, and no server upload,
main merge or push is performed. The affected native engine/JSAPI/helpers must
be rebuilt and all source/ABI/manifest/launch checks rerun before a future new-ID
installation. Changing only ZIP metadata or an old launch marker is forbidden.

License texts, GPU/KO profile pins and historical hardware results are unchanged.
Source checks are not new binary or hardware acceptance.

## Focused Verification

Seventeen focused command groups passed, including identity consistency,
frontend ownership, package/source admission, real native archive validation,
retired-app rejection, staging cleanup, process paths and installed-app actors.
The real native installation coordinator passed 47 host tests under ASan/UBSan;
its transport/platform boundaries are fixtures, not a device install. Fourteen
diagnostic-fault source tests passed with the one explicitly unconfigured
sealed-archive class skipped, with no retired-path fallback. Standalone policy
scanned 2478 files with zero errors and no syscall trace supplied.

The retained old-ID preview was rejected by current launch admission before
device access; its original SHA256 remained unchanged. Evidence is private under
`/srv/chromium-build/chromium-pen/acceptance/app-id-20261122/`. No full release
suite or hardware regression was performed for this source identity change.
