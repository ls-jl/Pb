# GPU Public Archive Policy

The [2026-10-25 V4 follow-up](CHROMIUM_PUBLIC_STARTUP_POLICY_STATUS.md) also checks
the packaged MiniApp startup properties and rejects contradictory development
options despite runtime approval flags. It preserves the conditional Mali path
and adds optimized-Python malformed-repaint rejection. Observations below retain
their historical artifact/version scope, not current release approval.

The [2026-10-21 engine-notice follow-up](CHROMIUM_ENGINE_NOTICE_STATUS.md) adds
V3's source/build-bound third-party notice gate. The V2 scope and four-blocker
observations below are historical. The current real AMR has an additional
engine-notice blocker; the Mali grant remains conditional, not categorically
private. No existing artifact's flags are changed.

2026-10-20, following input binding at `c47d730`. GPU-primary development no
longer encounters a categorical Mali-path rejection in the public archive hook.
This batch changes host policy/tests only, not the browser engine, source bundle,
driver, installed device or any immutable AMR/acceptance flags.

## Actual Policy

`scripts/verify_public_archive.mjs` remains the compatible build-hook entry.
`verify_public_archive.py` uses standard ZIP parsing and the existing production
Mali checker through `chromium/mali_inputs.py`; there is no second driver hash
allowlist. The checker reads bounded input and verifies the complete Chromium
runtime inventory/size/SHA256, then checks actual Mali bytes, original notices,
provenance, facades and equality with `mali_redistribution`. The legacy
`gpu-private` capability name is not grounds for rejection.
All remaining archive members are also read to check payload CRCs, not merely
central-directory validity; the final SHA256 binds the entire opened archive.

Only selected regular Mali verification inputs are temporarily materialized,
without ZIP modes or arbitrary extraction. Both successful and failed checks
remove that owned temporary directory. Duplicate/aliased/control-character
paths, symlinks/special files, file/directory conflicts, duplicate JSON keys,
encrypted/oversized inputs and changes/replacement during checking are refused.
Removing a Chromium manifest cannot bypass the release checks.

Kernel/compressed-KO payloads still require a separately verified matching-source
release path, not the userspace EULA. That kernel-binary promotion path is not
enabled here; bundled KOs remain blocked pending it. Unreviewed GPU payloads outside the canonical
native runtime and the disputed libv4l-rkmpp plugin remain rejected. Legacy WPE
GPU archives are not cleared by the new Chromium manifest path; WPE rollback and
its existing CPU release behavior are unchanged.

The report's scope is deliberately
`archive-integrity-and-declared-release-gates`. It checks declared native
launcher/capabilities, scoped-GPU, cooperative hardware/input, full release and
public sandbox gates; it does not independently certify those claims, supply
source to recipients, determine codec patents or authorize a device/module.
No flags are changed automatically. Real source/license/security/hardware review
must precede the separate production release promotion.

## Real GPU Package Inspection

The unmodified `miniapp-0he0iogg/8001779591038450.1_0_0.amr` from the preceding
batch is checked directly, not reconstructed from an unpacked development tree.
Its SHA256 remains
`ece7a70452f146fb69d1f9660f9cdc5e5290481b4abdd24f7b23750eb524c655`.
All runtime hashes and the pinned Mali grant/notices pass. The process correctly
returns1, with `public_policy_passed=false` and four remaining blockers:

- Scoped GPU loading not accepted in this artifact's immutable manifest.
- Cooperative platform/input acceptance incomplete.
- Source/license and full release acceptance incomplete.
- Public sandbox acceptance incomplete.

These are not retroactively filled from older hardware receipts. The independent
inspection receipt binds the actual CLI return/report, original archive and all
policy/checker source hashes:
`/srv/wpe-build/chromium-pen/diagnostics/public-gpu-policy-20261020-b.json`, SHA256
`90222bea2e7b853234927359c158826aa5fd0534440ae4c435b79a8eaa64bba5`.
The preceding `-a` receipt retains its pre-CRC-check scope and is not relabeled.
It records `hardware_tested=false`; no target package, user data, browser process,
plane, module or system setting is modified. Xiaomi6 is not operated.

## Regression Scope

Thirteen Python cases execute the production archive policy, real ZIP/CLI and,
when the optional licensed driver is staged, the real Mali verifier. Positive
policy fixtures deliberately use non-executable mock engine payloads and declared
acceptance metadata; they prove the absence of a blanket GPU ban, **not a real
public runtime, ABI, sandbox or hardware acceptance**. Negative controls cover
rehashed unauthorized bytes, forged grants, missing manifests, retained blockers,
unsafe/duplicate entries, compressed KOs, plugin rejection and archive replacement
or mutation during actual license verification. The first mutation trial failed
only its diagnostic-label assertion; ordered identity checks now distinguish
replacement from same-file mutation without dropping either check.

An additional corruption regression first reproduces accepted bad CRC outside
the runtime, then passes after the remaining-member read is added. Negative
control `diagnostics/public-gpu-policy-crc-negative-20261020-a.json` binds actual
failed output and original checker/fixture text, SHA256
`aba404c27e346ccde2b0a24cabb708d7192bb6778e2b649705ffe4d13a16a492`.
All13 tests also pass under `python3 -O`; policy checks do not rely on assertions.

The existing Node entry fixtures also pass. Final frozen-code `npm test` exits0
with `check_repo: all checks passed`, including the existing native sanitizer
suites. `npm run check` exits0 with the existing optional cnpm recommendation
and Node HTTP-parser deprecation, not a warning-free environment.

| Log under `/srv/wpe-build/chromium-pen/logs/` | SHA256 |
| --- | --- |
| `public-gpu-policy-npm-20261020-b.log` | `05efd79441f80dc6dbd0c3536583361b05569d24deee42b0f874091b63e6783b` |
| `public-gpu-policy-optimized-20261020-b.log` | `1cdd0d8ea08f38d5d111543f6b87ea2af47d64b62231789f2aaa22bc6c8af81f` |
| `public-gpu-policy-check-20261020-b.log` | `6abea1c70a558da671e4c78dd0f376fa9e51a18fb7b2f033d2e637581fc2b522` |

The earlier full `-a` suite passed its pre-CRC guard scope; it is not substituted
for the final `-b` run. No new engine build, AMR copies or SDK/source cache is
created. The two generated host-policy bytecode files (36232 bytes) are removed;
no owned Mali-audit temporary directory remains. Keep sealed packages, source-
delivery evidence and the failed-control receipt; no broad cache sweep is used.
