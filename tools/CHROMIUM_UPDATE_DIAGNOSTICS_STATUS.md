# Native Update And Diagnostics Work

## Scope

Application updates use `https://cdn.ls-jl.cn/chromium/`. Device diagnostics
and device-free server reports use a separate POST construction path at
`https://cdn.ls-jl.cn/api/logs`. Upload credentials never belong on release GETs.
The application version comes from `package.json`, not Chromium's version.

This is a work-in-progress integration record, not a binary/device acceptance
receipt. No release has been uploaded as part of this work.

## Download Source Selection

Current source (2026-12-01) uses at most eight asynchronous HTTP tasks per server
and twelve total, retaining the one-task ramp and validated secondary-node
activation. Diagnostic `--update-connections 8|12` is a total-task limit. Cancel
and Home drain writers and retain durable resume chunks. The native Falcon
installation backend and Chromium-specific device evidence are documented in
[the current bridge status](CHROMIUM_UPDATE_BRIDGE_STATUS.md).

The bullets below describe the earlier implementation and its original checks.
The [2026-11-04 resume/cap follow-up](CHROMIUM_UPDATE_RESUME_STATUS.md)
supersedes the historical eight-total-request and cancel-deletes-cache behavior
below. Keep earlier test results scoped to their original builds.

- Resolve the release hostname through the isolated native NetworkContext.
  Consider at most two distinct public addresses; never use hard-coded nodes.
- Before downloading the AMR, request `Range: bytes=0-0` from each candidate.
  Measure HTTPS response-header latency, select the successful lower-latency
  candidate, and discard probe bytes. Each probe has a five-second deadline.
  With fewer than two eligible addresses, skip comparison and secondary probes
  entirely and proceed with the ordinary single-server download path.
- Keep the original HTTPS URL, HTTP authority, SNI and certificate validation.
  Patch `0560` adds an optional **context-local** release-host address mapping;
  it does not modify browser/page DNS or bypass system proxies. When a system
  proxy is active or DNS yields no eligible candidates, use the ordinary native
  network path without claiming multi-server selection.
- Start the actual transfer at one request, increasing to at most eight total
  requests across both nodes. There are never eight requests per node.
- Only add the second node after two consecutive three-second primary-transfer
  windows are below **2,000,000 bits/s (250,000 bytes/s)**. Probe traffic and
  duplicate retry offsets do not increase this measurement.
- A secondary must return the same exact URL with valid identity-encoded 206,
  one-byte Content-Range, total length and strong ETag matching the primary.
  A missing file, differing representation, weak ETag, failed probe or single
  resolved address simply disables dual-source operation; it does not prevent
  downloading from a working primary.
- Every secondary chunk is validated before accepting its body. An invalid or
  failed secondary is disabled and that part is retried against the primary;
  an unchanged healthy primary is not failed just because the other node fails.
- Servers ignoring Range use single-connection download. Cancellation closes
  probes and streams, drains the sequenced writer, then deletes only the file
  created by this operation. Old DNS callbacks cannot restore released routes.

## Validation Commands

```sh
python3 chromium/tests/test_update_model.py
python3 chromium/tests/test_update_sources.py
python3 chromium/tests/test_update_archive.py
python3 chromium/tests/check_application_chromium_syntax.py \
  --only pen_service_network.cc --only pen_update_download.cc \
  --only pen_update_sources.cc
```

Model/sources tests exercise production implementations under ASan/UBSan.
Header checks use the pinned ARM64 Chromium GN flags; they are not linked
runtime, HTTPS-service or device tests. No production test releases should be
created to work around an empty release directory.

2026-11-02 source validation: model and source-selection sanitizer tests passed;
all 69 real-ZIP verification fixtures passed. The three new network/download/
source-policy translation units passed pinned Chromium ARM64 syntax checks.
The patched `NetworkContext` translation unit was compiled for ARM64 with Ninja.
`git diff --check` passed. These results do not qualify a newly linked engine,
AMR or physical-device update.

## Native Maintenance Integration, 2026-11-02

The controller and Views update surface are now connected in source. The route
is **Menu -> Settings -> About -> Check for updates**. About separates the
application version read from the bound `browser-app.json` from the Chromium
engine version. Daily checking starts only after actual native presentation;
manual checking bypasses the daily throttle. Later is nonblocking and suppresses
the notice for this session. Cumulative notes render as multiline native text,
never remote HTML. No notes means no empty notes section.

Catalog parsing uses the existing bounded utility-process HTML parser, not a
WebContents or regular expressions. Only `release_note.md` is accepted. The
controller caps a check at64 newer releases and a two-minute deadline. Cancel,
shutdown, old parser replies, disk replies and upload replies are operation-
scoped. Controller state and queue ownership are separate from webpage/Profile
storage. Queue destruction occurs on its owning IO sequence.

The downloader is followed by streamed ZIP/identity/inventory verification. A
real ordinary GPU AMR exposed an ET_REL mismatch in the verifier: canonical
ARM64 `gpu/modules/<kernel>/*.ko` is now validated as relocatable ELF, while
user executables/libraries retain ET_EXEC/ET_DYN checks. This does not approve
the module's kernel ABI or authorize loading it. The retained real package
`8343bd44...` passes all735 regular entries with the corrected verifier;76 ZIP
fixtures include misplaced, wrong-architecture and mislabeled module failures.

Server anomalies use only `BuildServerIssueReport`, with an independent minimal
schema. The release service never receives the report bearer. Missing external
token configuration leaves reports queued; it does not prevent checks/download.
No production report or fake release was published in this batch. A read-only
HTTPS GET observed the production directory empty.

## Installation Boundary

The native one-shot installer remains fail-closed without a qualified firmware
contract. A verified download alone does not qualify A/B overwrite, mapped
library safety, synchronous CLI completion or data preservation. The UI reports
unsupported installation and retains the verified archive instead of claiming
success, restarting a live runtime or calling a shell installer. Source and
host tests do not certify a self-update. See the native
[handoff contract](../chromium/runtime/pen-update-install.md).
The subsequent [read-only binary audit](CHROMIUM_UPDATE_BINARY_INSTALL_AUDIT.md)
locates real unpack/slot/ELF-rewrite paths, including copy fallback and weak
error propagation. Matching SDK source is not the only possible evidence, but
the current implementation closure and completion/retirement experiments are
not sufficient to qualify either installer cohort.

## Built Ordinary 1.0.1 And Device Checks

The independent ARM64 engine was rebuilt with six compile jobs/one link job;
completed receipt and current overlays agree. Engine SHA256:
`edfc335185b98645e8e973a4299e2810bd8443ba0a1de3a2923721e49d23af0f`.
The new ordinary GPU AMR is `8001779591038450.1_0_1.amr`, SHA256
`e8fe19f4e88ad4bc0b40af52d0971958bfd663746edeb62715971c0af5abfaf7`.
It has normal touch enabled, no diagnostic capture/CDP/deadline, and the v3
current-source launch contract. It was not uploaded to the release server.

GN production-dependency checks pass 12,255 targets. Runtime validation passes
ARM64 ABI/closure and the single-engine policy; current notice discovery is
complete with 280 components/288 original notice files. The unchanged engine
resources and notice bytes are retained in a new reviewed update GN profile,
not edited into the historical extension profile. The actual AMR also passes
the production archive policy for all 736 regular entries.

| Device | Preserving framework update | Native update UI / HTTPS root | Exit |
| --- | --- | --- | --- |
| Y02 | Installed1.0.1; existing data hashes unchanged | Physical menu/settings/about/check clicks; known app version; checking to no-available-update | Orderly Home; owned processes/plane/modules returned |
| Y07 | Installed1.0.1; existing data hashes unchanged | Same physical flow in portrait; checking to no-available-update | Orderly Home; owned resources returned; prior display power restored |
| Orange | Offline | Pending | Not touched |

Both retain actual GPU renderer evidence and native address-editor open/cancel.
Receipts are external under `logs/update-install-y02-1.0.1-20261102-a/` and
`logs/update-install-y07-1.0.1-20261102-a/`, each `result.json`. No user Profile,
Cookie or tabs were cleared. This proves the normal delivered UI and real
service/parser path for an empty directory; it does not certify UI screenshots,
an available-release download, multi-node network performance or self-update.
There was no fake release publication, paid game or social-video workload.

Controller 77/77 cases pass against final source including bounded-span reads;
archive 76 fixtures, parser 15 cases (three rounds), downloader/sources sanitizer
groups, actual UI-method sanitizer fixture, eight host device-actor cases and
47 installer sanitizer cases also pass. A package-version regression exposed a
fixture hardcoded to `1_0_0.amr`; it now derives the archive name from the actual
package version. The final `npm test` exits0 (`check_repo: all checks passed`),
including source policy for2,315 files and native ASan/UBSan regressions. Log:
`logs/update-integration-npm-test-final.log`. These full-repository source checks
remain separate from the bounded hardware receipts and do not approve automatic
self-installation or a public release.

The previous 1.0.0 ordinary extension package is retained as a rollback, not
retrofit with a new marker. Neither automatic installer cohort is accepted.
This delivery is **check/download/verify**, not completed automatic installation.

Prepared-host regression entry point: `npm run test:updates`. This also requires
the pinned Chromium host archives for real controller/utility-parser tests;
missing inputs fail explicitly and never start Ninja or download dependencies.

Once a release is qualified, provide its version, AMR path, SHA256 and
`release_note.md` to the authorized server-publishing chat
`01a19684-c4c4-7800-8471-07beb0eadd1c`; do not upload unqualified test packages.
