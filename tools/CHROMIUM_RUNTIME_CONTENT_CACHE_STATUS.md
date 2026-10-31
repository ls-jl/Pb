# Verified Chromium Runtime Content Reuse

## Change And Boundaries

2026-10-22, after `1df4132`. The original/restored d7ec builds have identical
source, input and output fields but different event hashes. Assembly previously
used that whole event hash in its directory name, creating another full runtime
for a metadata-only rebuild. This fixes persistent content reuse, not device
RSS, GPU pacing, input latency or the full adaptation goal.

Every invocation still builds a fresh staging tree and validates source/owned
engine provenance, helper inputs, actual payload, AArch64 ABI/dependency closure
and license notices. There is no pre-validation cache shortcut. The new
`verified-runtime-content-v1` key preserves source/config/toolchain/capability
inputs, actual bytes and host entry modes. It normalizes only identified build
event fields, matching GN event bindings in the notice record, and the recorded
temporary helper-output/library prefix. Unknown fields remain conservative
inputs. Original license text bytes are never normalized.

Canonical directories use the engine prefix plus16 content-key hex digits.
Reusing one revalidates both staging and the original tree, checks the full key
and projection, and requires its independent0600 manifest seal. Missing,
linked, corrupt or changed provenance is refused, not resealed implicitly.
Files are copied, not hard-linked. Existing manifests remain byte-for-byte
unchanged; fresh provenance goes into separate `assembly-events` receipts.
Publication uses Linux `renameat2(RENAME_NOREPLACE)`, with copy/verification when
scratch is on another filesystem. Source staging survives failed verification
or copying. A failed event can recover by validating a previously sealed target.
These are tested transactions, not a hardware power-loss certification.

`--staging-root /absolute/scratch` keeps temporary duplication off the build
partition. Publication protects its20GiB reserve; default same-filesystem scratch
also requires a conservative512MiB allowance. This does not remove the need for
scratch RAM/capacity or reduce per-invocation verification IO. Legacy runtimes
are not rewritten or automatically adopted into the new store.

## Portable Packages

An actual initial AMR exposes a portability defect: the archive has no runtime
root-directory entry, so extraction does not reproduce host cache permissions.
The cache-tagged intermediate fails `Runtime content identity differs` despite
valid runtime bytes. This failure remains recorded, not relabeled a pass.

The packager now removes **only** the host `content_identity` hint from its
copied manifest. Source inode/bytes are protected; engine, resource and license
bindings remain unchanged. `runtime-package-source.json` beside the completed
AMR retains the original manifest text/hash and packaged hash, outside the ZIP.
`package-receipt.json.runtime_manifest_sha256` names the actual packaged
manifest. Legacy manifests retain their exact serialization. Do not strip a
field from an immutable cache by hand or confuse its host key with deployment
or release acceptance. The recorded `assembly_stage` is build provenance, not
a runtime path to execute.

`verify_runtime.py --read-only` avoids changing even a legacy verification
report. Cache-aware validation remains strict for host cache directories; a
portable package deliberately contains no host cache hint. The final actual
AMR extracts and passes all86 ELF/ABI/closure/notice checks without relaxing
those validators.

## Actual Evidence

The real d7ec engine remains SHA256
`d7ec285a10cc02bf0b46f1a287317983bf2345688fbf3ea735dd5865dc559abf`.
Both fresh source-bound audits discover274 components/282 original notices.
One owned six-job/one-link Ninja invocation completes as a genuine no-op:
same inputs/outputs, changed event, `primary_relinked=false`. Subsequent full
assembly reports `reused=1` and returns the original canonical directory:

`/srv/wpe-build/chromium-pen/runtimes/pen-m150-d7ec285a10cc-3e2fa060906d103c`

Its full key is
`3e2fa060906d103c6ffe2371c8de07378206cf071dd8254dee7bbb8ceb9460ca`;
retained manifest SHA256 is
`eab5d31879ed19e2d18be798333486c116f80fa0bd4d2b1a066826ed237a0922`.
All1096 entry identities, modes, sizes and mtimes remain unchanged after reuse
and packaging. All86 actual ELF payloads match the retained d7ec worker AMR;
this is byte equality, not new device acceptance. Worker-v1 stays explicit and
unpromoted, and the ordinary default direct route is unchanged.

Private evidence is under
`/srv/wpe-build/chromium-pen/diagnostics/runtime-content-cache-20261022-a`:

| Evidence | SHA256 |
| --- | --- |
| Real no-op/reuse proof | `c483dcba81091d6a49bfcde1e783bd6125ea1cca558d20a20556984716cbf475` |
| Portable package proof | `337492a07468bd925ac9e1006dbe47cfd3b5fea0d5e3f33d10586eb4eba5449d` |
| Extracted portable verification log | `d4d6c0d71fb209bb65c44af2ef6e85c9adefe96ffa8a429d7c492317ee9b0276` |

Final ordinary development AMR SHA256 is
`3be199c4a9a650f11a4244d9f2f37869925030adbc7ba740b293c119369a9e5e`,
archived at
`/home/ls-jl/dictpen/chromium-artifact-archives/runtime-cache-portable-20261022-b/8001779591038450.1_0_0.amr`.
Completed archives use the spare home filesystem; source, SDK, incremental build,
canonical store and metadata remain under their existing build paths. This is
not a runtime fallback. No device install or permanent WPE replacement occurs.

## Tests, Cleanup And Open Gates

Seventeen production cache tests exercise real filesystem/hash/seal/rename
operations, a tiny compiled **host** ELF and actual cross-filesystem copies;
engine/toolchain/ABI admission is an explicit fixture boundary. Four additional
actual-function export cases cover portability, unchanged legacy serialization,
mismatched copies and same-inode refusal. Eight prior packaging preflights stay.
Frozen final `npm test` passes on1050 unchanged inputs, including existing
native ASan/UBSan checks. Optional skips do not become hardware acceptance.

Final full-test log SHA256:
`9d4e5aa1a5d59921d61ebe937e8eb9abaf825ffbcfa75eb55d67e93a85644f21`.
Final input inventory SHA256:
`4e63da073e6cc4254f6a7d1f4dcbb0e6315dc46be3dbfa616719ec3e4c2ddd16`.
The a-run covers pre-export code only. `npm run check` exits0 with the existing
cnpm/Node advisories. The actual final archive still fails public-release gates
for scoped/platform/input/full-release/security acceptance; cache reuse does
not promote a development package or imply legal/security approval.

Both package staging trees are pruned only after archive-byte checks. The
rejected O3 canonical expansion is separately compared file-for-file with its
retained54a332 AMR before retiring291,910,998 logical bytes; its sealed AMR,
source/verification material and earlier evidence remain. The failed604ba6
intermediate AMR/receipt move intact to the private home archive after byte/mode
comparison, with their original package path retained by a directory link.
No archive, source, SDK, Git/LFS history, rollback or user data is discarded.
Build-disk free space stays above20GiB; this is not a claim that all historic
package growth is solved. No driver/module/kernel operation, Douyin, paid-game,
phone/ARMv7 deployment, capture or touch action occurs in this host-only batch;
ADB only lists the connected devices.
GPU/input pacing and remaining full-browser/multi-SKU/public gates stay open.
