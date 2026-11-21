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

## Rebuilt Preview And Side-By-Side Installation

The later explicit build/install request on 2026-11-22 is a separate batch from
the source-only checkpoint above. Source commit `cb46ce0` rebuilt the affected
production engine objects (13 incremental Ninja targets including the link),
the ARM64 JSAPI, native supervisor and installer. Unchanged platform/media inputs
were reused only after matching current-source fingerprints. Fresh engine
notices cover 280 components/288 files and bind the new build; old manifests
were not edited to impersonate a rebuild. Six sealed historical package stages
lost only AMR-identical expanded payload copies, freeing 3700719616 bytes before
the guarded build; archives, source, notices and test evidence were retained.

- New app/version: `8001237796221269` / `1.0.8`, ordinary invited preview.
- Engine, unstripped: `194553564471cecaa12b80a1b1e54edd04f1fcc0e98b36e365dc676908799801`.
- Engine, packaged: `5b0688bc1e67a4043181fd9f6437b960822c0c5c01339e756fe09659cad9f64c`.
- JSAPI, before the measured framework loader rewrite:
  `17e92b1808404e9ca61846fcf484f6d8ba3c9109da1620189efb53756d0b9d68`.
- AMR: 125790117 bytes; SHA256
  `c3dc96bd7287141e455a7e12e212ce09bba0656ba95d77fb88c4a472b9b31fbb`.

Fresh engine/source, notice, ABI, static dependency, runtime and standalone AMR
launch checks passed before installation. Y02 and Orange were verified AArch64
with the new namespace unregistered and absent in all known install roots.
The official installer created a separate new application on each. Installed
manifest, source contract, index, every runtime file and the measured JSAPI
SONAME/RUNPATH rewrite were verified against the qualified archive. Full file
hash inventories of each retired application including its data matched before
and after. Old apps were not updated/uninstalled, and no data migration ran.

Y02's first post-install verification exceeded its legacy ADB command limit.
The successful install was not repeated: short read-only checksum batches
reconciled the recorded slot and finished verification. The first failed
verification record is retained separately. Both final installation receipts
pass, and only the new actors' temporary AMRs/directories were removed.

No browser launch, touch injection or explicit display wake was performed. No
functional/GPU/media test or full release suite ran, and Y07/phones were not
operated. This remains the approved
development no-sandbox invited preview, not public acceptance. No server upload,
release publication, main merge or push occurred. Private build/install evidence
is under `/srv/chromium-build/chromium-pen/prereleases/1.0.8-new-appid-20261122/`.
