# Chromium Engine Notice Coverage

## Immutable Runtime Integration, 2026-10-21

`assemble_runtime.py --engine-notices <bundle>` now admits the reviewed bundle
before staging, binds it into the versioned runtime identity, copies original
bytes, and rechecks it before publishing. `engine_notice_bundle.py` adapts regular
filesystem inputs to the **same** public archive notice checker; it does not
introduce another metadata parser or license list. Runtime/package validation
rejects missing or modified notices, stale source/engine/pack identities,
unlisted files, symlinks and special files. Old notice-free private diagnostics
remain readable; the public gate still rejects their missing engine notices.

New immutable runtime:
`/srv/wpe-build/chromium-pen/runtimes/pen-m150-62fae33e14e0-96ab6a87`.
Compared with the retained `0f8cc4ef` runtime, **every existing payload is
byte-identical**. The285 additions are the284-file engine notice bundle and its
review profile under the general license directory. All86 AArch64 ELFs, engine
receipt, direct MPP/capture/visibility-worker options and rendering inputs remain
unchanged. Static ABI/CPU+GPU dependency checks pass; this is not new device,
performance or media acceptance. No Ninja or engine rebuild was needed.

Independent8450 AMR, not installed:
`/srv/wpe-build/chromium-pen/packages/miniapp-19dwhfvl/8001779591038450.1_0_0.amr`.
It uses the verified269ee328 JSAPI, ordinary touch-enabled launch, no CDP or
diagnostic timeout, no WPE import and no fixture URL. WPE8449/data and all older
sealed runtimes/AMRs remain unchanged. Exact sealed-archive staging duplicates
are pruned after verification, not the new archive or immutable runtime.

The actual full AMR passes engine notice and conditional Mali material checks.
The public gate still returns1 with four independent blockers: scoped-GPU
acceptance, cooperative platform/input, complete source/license/release and
public sandbox. Neither GPU rights nor the new notice bundle is blanket public
release approval. No acceptance flags are changed.

Six filesystem admission tests, thirty distribution regressions and eighteen
archive policy cases (including optimized mode) pass. Fixtures are expressly
not real browser or legal acceptance. Full `npm test` rerun-b exits0, including
native ASan/UBSan and the complete repository gates; optional fixture skips are
not device acceptance. `npm run check` exits0 with existing cnpm/Node advisories.
The ordinary AMR is not device-accepted; a separate diagnostic
AMR with the same runtime passes [bounded Y07 GPU/four-direction checks](CHROMIUM_PAINT_CACHE_DEVICE_STATUS.md).
It does not promote media, IME, performance or public-release acceptance.

The first full regression (`engine-notices-runtime-full-tests-20261021-a.log`)
fails an existing no-op engine-build fixture, not notice admission. An actual
tiny-host-ELF reproduction catches GN's just-written mtime310750ns behind the
fixture's start clock on attempt48. A separate100-write probe does not reproduce
it and is retained as such. Commit `5a801b6` gives only temporary fixture receipts
an explicit owned timeline; the production `engine_build.py` and stale-stage
guard are unchanged. A forced timestamp-lag test reproduces the original helper
failure and passes the fixed helper, while explicitly stale receipts still fail.
The failed full run and first incomplete fixture edit remain failed evidence;
the corrected six-case fixture suite passes. The full rerun has a distinct `-b`
log and exits0; the original `-a` run remains failed.

| Artifact | SHA256 |
| --- | --- |
| Runtime manifest | `80457a364ecfaeb38da2a96ac97539083fcb43d7a6dbe2c4bd3dd0ba897069af` |
| ELF verification | `5a96942fd0a3576475dab4e8489906dc69284719511de73fe488cbda8772a723` |
| AMR | `a962a9f501f7d6998ab461af531879f26b16def45cb6519a6ae1f47468d1c259` |
| Package receipt | `00bfb6b6056609b9c0dbeb8da5f9e309c5e6a3991e353f1984e49e5742b9656c` |
| Full AMR public-policy report | `e930bf88590d4765d3cdd6071bbabcf6fa1bb56749a3c3f4cd6b51cacb0f13da` |
| Payload comparison / delivery receipt | `c512405aa2f0744361bfec82f9343cd51c97daf692b1e37a5d430a13ce130205` |

| Log under `/srv/wpe-build/chromium-pen/logs` | SHA256 |
| --- | --- |
| `engine-notices-runtime-full-tests-20261021-a.log` (failed) | `117a21fc0206eab0960241fe3717746991202f04ab94180adbab51f315402d4e` |
| `engine-notices-runtime-full-tests-20261021-b.log` | `8f9a0d19ad6ddaf5c6fc85ce3735e29c597ec04b61cafe6d468f65d1789f9cc3` |
| `engine-notices-runtime-check-20261021-a.log` | `dbdce6fce1f5f24aa39f1f778de02db38f6cbd6b10d36e673a3f7512e0bfbe2a` |
| `engine-notices-runtime-policy-optimized-20261021-a.log` | `8baf86e70f22dc3ae36c58d1c1ed35c46197a4153585156b9ff28318a374b3f4` |

Private follow-up evidence:
`/srv/wpe-build/chromium-pen/diagnostics/engine-notices-runtime-20261021-a`.

## Reviewed Metadata Resolution, 2026-10-21

The explicit `chromium/licenses/engine-metadata-d309.json` profile now resolves
the seven metadata/routing gaps below against the actual completed62fa build.
The strict audit returns0 with **274 component records /282 original files**,
no discovery errors, and publishes `notices-c`. Original notice bytes are
preserved; no engine source, feature, immutable runtime or AMR was changed.

The profile is not a general suppression list. It binds the Chromium revision,
Catapult/Perfetto revisions, reviewed source/license hashes, actual GN routes
and resource pack hashes. Changed inputs require another review:

- Crashpad selects external lss and zlib. Their actual original licenses are
  included, even where GN reports only the nested routing directory. The real
  versioned temporal_capi crate must remain represented separately.
- The three Perfetto proto groups retain their distinct Apache2/BSD3 licenses
  plus every original protocol file, preserving its copyright header. New or
  omitted proto files reject the profile rather than inherit a blanket license.
- Catapult generates Trace Viewer assets as build dependencies. The actual
  shipped `pen_browser.pak` contains neither tracing IDs41430/41431 nor their
  payloads under another ID. The upstream GRIT parser checks the exact packs;
  this proves a build-only bucket, not permission to omit shipped trace assets.
- The unversioned Rust bucket is a source-free GN routing group; its actual
  versioned crate's notice remains mandatory.

Use fresh destinations:

```sh
python3 chromium/engine_license_audit.py \
  --metadata-profile chromium/licenses/engine-metadata-d309.json \
  --output /srv/wpe-build/chromium-pen/diagnostics/<new>/notices \
  --report /srv/wpe-build/chromium-pen/diagnostics/<new>/audit.json
```

The public archive checker independently binds supplemental resource claims to
the exact packaged `.pak` inventory and hashes. A real material check of the
generated notices and current shipping pack passes; mutations of that actual
pack and addition of another pack are rejected. This check is **not a full
runtime or AMR acceptance**. At this review stage existing sealed packages still
lacked the bundle; the later integration above preserves them unchanged. Other runtime dependency,
corresponding-source, patent, security and hardware gates remain independent.

Nine profile tests exercise real file/coverage/controller checks with explicit
instrumented Git/GN/GRIT boundaries; ten existing auditor tests and seventeen
archive policy cases pass. The optimized archive-policy run also passes.
Full `npm test` exits0 (`check_repo: all checks passed`); optional unavailable
fixture paths remain explicitly skipped, not hardware-validated. `npm run
check` exits0 with the existing cnpm recommendation and Node deprecation warning.
Two failed strict attempts are retained: an incorrect Python path type and an
over-strict requirement for a standalone lss GN directory. Neither published a
partial bundle. The latter now requires the actual lss notice bytes, not an
invented target. The earlier trace-resource draft's nested-component count was
incorrect; it is not used to exclude assets. The final pack proof is decisive.

Private evidence directory:
`/srv/wpe-build/chromium-pen/diagnostics/engine-license-resolution-20261021-a`.

| Receipt | SHA256 |
| --- | --- |
| `resolved-audit-c.json` / bundle manifest | `996a5a1e080fb26de081a965b9a8f595f48ac4f140ea48735d78ba1799fef34c` |
| `actual-notices-material-check.json` | `6db13c13c6821ed0b42aa9c7b552b24f6c46412276a3ea543ef6b99aff4b1d80` |
| `actual-notices-mutation-check.json` | `65ee8ceee84c023d34bd03cf2461ad97560a32c22b8c89032e23228e2555dfbe` |
| `gn-routing.json` | `7f304ea62577bae09915dd1f747f47bc5f355af55fea1d4a24e2ba717a4f52d4` |
| `trace-pak-exclusion.json` | `e0df3a5fe16e8dff6fc9430c427b337a4eb4c74b50658a6dbb9042d2bed92658` |

Logs under `/srv/wpe-build/chromium-pen/logs`:

| Log | SHA256 |
| --- | --- |
| `engine-notices-resolved-full-tests-20261021-a.log` | `115bb62b7e3600c649415455ed035d5e328c13fdae38d0a0233845a15a3501aa` |
| `engine-notices-resolved-check-20261021-a.log` | `eab3f3cc4e1497457ca33ce52aca7902d466bd8dad5c37d0721b96b37b73a062` |
| `engine-notices-resolved-policy-optimized-20261021-a.log` | `c52ddbc82044425269a04967f33b8540898758257922e678df6b679b0bd1369f` |
| `engine-notices-profile-optimized-20261021-a.log` | `8411946213dc2a1118c87db5d3be2cdb981e124a9750eb02d3b60bc09fe65daa` |

## Initial Audit (Historical)

2026-10-21, host-only follow-up to the62fa engine/Orange GPU trial. This closes
a release-checking gap, not the full license review or browser adaptation.
No engine, driver, immutable runtime/AMR, device or user data is changed.

## Actual Gap

The current runtime retains Chromium's top-level BSD license but no complete
GN-target third-party notice bundle. Top-level license presence is not an
inventory of all incorporated dependencies.

Running the pinned upstream `tools/licenses/licenses.py license_file` against
`//pen_browser` returns **exit0** and writes1.8MiB of partial notices despite
reporting missing metadata/license files. Its generation command intentionally
does not propagate `_DiscoverMetadatas()`'s `had_errors` result. Treating that
exit status as full coverage would silently omit unresolved entries.

## Strict Source-Bound Audit

`chromium/engine_license_audit.py` reuses upstream metadata parsing and notice
generation rather than maintaining another license parser. It requires:

- Completed actual Pen Browser provenance, the pinned Chromium revision and
  successful43-patch working-source replay with unchanged built source inputs.
- The **same GN executable** from the completed build receipt. The upstream
  tool's temporary-output discovery remains; no new Ninja or source edit occurs.
- Shipped-only metadata, warnings enabled, exact notice bytes/UTF-8, bounded
  sizes, in-tree resolution, and before/after engine/GN/input identity checks.
- No upstream discovery error before publishing any bundle. Complete output
  would include generated text, byte-preserved original notices and a manifest;
  an incomplete scan writes only the requested audit report and returns1.

Example, using fresh output/report paths:

```sh
python3 chromium/engine_license_audit.py \
  --source /srv/wpe-build/research/chromium/chromium-150 \
  --root /srv/wpe-build/chromium-pen \
  --output /srv/wpe-build/chromium-pen/diagnostics/<new>/notices \
  --report /srv/wpe-build/chromium-pen/diagnostics/<new>/audit.json
```

The real source-bound run examines278 dependency directories and resolves269
shipped component records /270 license files. Discovery remains incomplete:

1. `third_party/catapult`: no root metadata entry.
2. Crashpad's nested `third_party/lss`: embedded license path absent.
3. Crashpad's nested `third_party/zlib`: embedded license path absent.
4. `third_party/perfetto/protos/third_party/android`: no metadata entry.
5. The corresponding Perfetto `chromium` directory: no metadata entry.
6. The corresponding Perfetto `pprof` directory: no metadata entry.
7. `third_party/rust`: no metadata entry for the unversioned build-file bucket.

These are **metadata/routing gaps**, not a declaration that those upstream
projects have no redistribution rights. Crashpad GN selects external Chromium
lss/zlib; the unversioned temporal_capi wrapper forwards to a versioned crate.
The Perfetto proto headers have distinct original notices. Resolve each against
actual GN/source identity before adding source-bound supplemental metadata;
do not fetch unrelated standalone revisions, assign one blanket license, skip
all errors or confuse shipped=no entries with missing records.

The three attempted strict destinations remain absent. The earlier upstream
partial text is retained only as private negative-control evidence. No partial
bundle has been copied into a runtime. Complete runtime dependency notices,
corresponding source, patent review and public security acceptance remain open.

## Public Archive Policy V3

The real public-AMR checker now requires
`share/licenses/chromium-engine/notice-manifest.json` inside Chromium's runtime.
It checks complete/error-free discovery, target and shipped scope, exact source
revision and completed-engine binding, component/file coverage, original notice
sizes/SHA256 and the full bundle inventory/bytes. Removing notices while merely
setting release flags is refused. CPU and GPU are treated identically here;
legacy WPE CPU policy and private development assembly are unchanged.

This is still `archive-integrity-and-declared-release-gates`, not an independent
legal opinion or certification of declared metadata/hardware/security claims.
The complete generator output must first exist, then be integrated into new
immutable runtimes; existing sealed archives are not edited or promoted.

A real execution of policy code from35a4c64 accepts a deliberately non-executable
declared-release fixture with no engine notices. V3 rejects the same fixture.
That negative control does not mean an actual prior browser was publicly
approved: the real development AMRs already failed separate acceptance gates.

The unmodified rotation AMR
`d5806a715a0d4794d49890951b655ef5a5ea6441f6b29dc92899a7796b545709`
still passes actual Mali authorization/notice checks, while V3 reports five
remaining blockers: scoped-GPU acceptance, engine notices, cooperative/input,
source/full release and public sandbox. GPU is not categorically prohibited.

## Validation And Evidence

Ten tests execute actual auditor file/coverage/controller/error paths through
instrumented GN/parser/build boundaries. Positive fixtures are not real engine
license approval. Sixteen archive/CLI cases pass normally and under `python3 -O`,
including real staged Mali checks, missing/rehashed/unlisted notices and stale
source/build metadata. Full `npm test` exits0; `npm run check` exits0 with existing
cnpm/Node advisories. These do not substitute for the blocked real source audit.

Private diagnostics: `/srv/wpe-build/chromium-pen/diagnostics/engine-license-probe-20261021-a`.

| Receipt | SHA256 |
| --- | --- |
| `source-bound-audit.json` | `7afcf569f97f69983ad77702dac95a0d5f8ccd2da34ffd4b5a55d5d6c8acf766` |
| `source-bound-amr-policy-v3.json` | `af06ef649836515a8de0e4d8adfeede6e567453858a10456fb2e103c576e4fac` |
| `missing-notices-negative-control.json` | `7fada103ef41f5e5d9e3de985b01efc9083dc38727a36ee7f059f97c899bf8c5` |
| `frozen-code.json` | `78d47d65d3542f51e3508e44d468f796dd306e60a4284a831b511c31bc2f294f` |

Logs under `/srv/wpe-build/chromium-pen/logs`:

| Log | SHA256 |
| --- | --- |
| `engine-notices-full-tests-20261021-a.log` | `76c8e75e7d030da297d822d93e1498b29434158cb24e67cdb216a6c965b19fea` |
| `engine-notices-policy-optimized-20261021-a.log` | `82a67e0ab08d3bebbb7edf5f3fb9c7e952f9a961f061f88430f58f28c92d2272` |
| `engine-notices-check-20261021-a.log` | `40cab0179abf5fbce31d432f4578d41b16dc9428ee31240a4b3500aa191b33ac` |

Original sources/notices, SDKs, rollback packages and failed/passing evidence
remain. Device performance/media/IME, safe Orange module teardown, second SKU,
full runtime/source/license and public-security acceptance remain unfinished.
