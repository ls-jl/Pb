# Chromium 1.0.8 Invited Preview

Historical delivery: this sealed preview uses the retired Chromium app ID.
It is not a new-ID package; see [identity change](CHROMIUM_APP_ID_CHANGE.md).
Its bytes, checksum and original test claims below are unchanged.

## Scope

Prepared on 2026-11-21 from development baseline `b6f2824`. The user selected
an invited-test package with an explicit no-sandbox warning and no automatic
update publication. This is not a public-release promotion or approval to merge
`main`, push, upload, or install on devices.

The application version is `1.0.8`; the external channel label is `preview`.
The existing application/update contract requires three canonical integers,
so a `-beta` suffix is not inserted into package metadata. Application ID
`8001779591038450`, display name, data location and database schema are unchanged.
This preview consumes application version `1.0.8`; a later stable/update delivery
must use a greater version, rather than replacing different bytes under1.0.8.

## Artifact

Private local delivery root:
`/srv/chromium-build/chromium-pen/prereleases/1.0.8-preview-20261121/`.

- Archive: `Chromium-1.0.8-preview.amr`, 125790404 bytes.
- SHA256: `1c46d81c3503c6e39b2e05f4556a8bc696ec8e2727136d1e95e0fc2a9fc3a792`.
- Engine: unchanged `90e8a18214cc9b4ace957512c795380cf25c8da2e103d529e61dcd705117eb0d`.
- Runtime: `pen-m150-90e8a18214cc-371683ffa80aec42`, current-source validation.
- GPU: current g29p1, exact stock board/boot and owned-allocator checks retained.
- Ordinary touch enabled; no CDP, DRM capture, fixture URL or session deadline.
- No log-upload token injected. No credentials, ELF/KO or AMR added to Git.

The engine, platform and bridge were reused only after their source-bound build
receipts passed. There is no new engine link or changed rendering/media policy.
The archive contains its matching runtime inventory, engine notices, GPU source
delivery and pinned Mali authorization material. Host scripts independently
check the complete packaged Mali helper inventory, including its build receipt
and probe, not the old public verifier's vendor-only extraction subset.

## Validation Boundary

Runtime ABI/dependency checks, ZIP CRC and complete inventory hashes,
current-source standalone launch admission, application/version consistency,
engine notices and current Mali/helper validation passed. The restarted complete
original `npm test` completed with exit0 and the `check_repo: all checks passed`
footer. Standalone policy scanned2476 files with0 errors; no syscall trace was
supplied. Native/shared ASan/UBSan checks passed. Existing optional checks retain
their explicit skips when extra source roots are not configured. Detailed host
results remain in the delivery receipt and test log, not hardware certification.

An initial full source run stopped when a source-builder negative fixture hit
the real 20GiB build-space reserve before its missing-source branch. Duplicate
package expansions were verified against retained AMRs and retired, releasing
1182523392 bytes at that point. The complete original script was then restarted;
no disk guard or source-test assertion was changed.

No device mutation or new hardware matrix is performed for this version-only
batch. Prior Orange GPU/audio and Y02 device results retain their original
versions and scope. User-reported normal operation is not a new automated
acceptance receipt, nor proof of unknown-model compatibility.

Public checks remain blocked: packaged KO delivery is not promoted through the
public verifier, development no-sandbox remains enabled, and full public
security/license/hardware acceptance is not declared. The ordinary development
package is not relabelled as publicly accepted. Existing acceptance flags and
release checks are unchanged. Tester instructions disclose this boundary and
advise against sensitive use. No release server directory is created.
