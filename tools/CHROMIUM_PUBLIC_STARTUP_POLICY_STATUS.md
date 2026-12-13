# Public Archive Startup Policy, 2026-10-25

> Historical evidence. As of 2026-12-13, sandbox status is a separate
> warning, not project release acceptance. A disclosed no-sandbox build must
> retain its real launch flag and first-run warning. Contradictory acceptance
> claims, missing notices, wrong driver targets, diagnostic options and other
> release failures remain blocking. See scripts/verify_public_archive.py.

## Reproduced Contradiction

The existing public archive checker verifies real runtime/Mali/notice bytes,
but previously did not inspect the compiled MiniApp's root `manifest.json`.
An owned **UNRELEASED metadata-only control** reproduces a policy pass while
its actual launch properties still contain `development_no_sandbox=true`.
Only runtime approval declarations and their root certificate size/MD5 entry
are changed; browser, bridge, driver, resources and original notices remain
the original bytes. The unchanged source AMR has SHA256
`af0570c62331e72037ae3cced869495a8eb4e7b4665332821f58fb9cf5eedc3d`.

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/public-startup-policy-20261025-cq/`.
`baseline-control.log` and a replay using the frozen V3 checker record
`public_policy_passed=true`, no blockers and the actual unsafe property.
This is a contradiction in the limited archive-policy result, **not proof of
legal approval or an actual working public sandbox**. The control is never
installed or published. Its SHA256 is
`1c92c6fbf65feccdeac1e9f5c359d138c862a049fbcc3bf14293f86b32940aca`.

## V4 Check

The compatible Node entry still calls the single Python ZIP checker. For a
Chromium runtime it now reads the actual packaged root manifest, not unused
`src/app.json`, with an 8 MiB bound, unique JSON keys and explicit property types.
Chromium must be selected; these launch properties must have their normal values:

| Property | Required Value |
| --- | --- |
| `development_no_sandbox` | Boolean false |
| `browser_diagnostics` | Boolean false |
| `browser_diagnostic_capture` | Boolean false |
| `browser_test_url` | Empty string |
| `browser_diagnostic_timeout_seconds` | Integer zero, not Boolean false |
| `browser_gpu_startup_override` | Empty string |

Missing/malformed configuration fails closed. Valid but development-only
configuration returns explicit blockers even if runtime approval flags say yes.
The report binds the actual root manifest hash and emits only URL presence,
not the URL or authentication query. `miniapp_startup.safe_configuration` means
these specific values passed; its scope is
`launch-configuration-not-sandbox-approval`.

The same control now exits 1 with exactly
`MiniApp enables development no-sandbox launch`. Its pinned Mali grant, 274
engine components and 282 original notice files still verify. The real unchanged
ordinary GPU AMR also stays blocked by its five actual/declarative gates.
There is no categorical Mali or `gpu-private` name rejection. Non-executable
CPU/licensed-Mali policy fixtures still pass with normal launch properties;
those fixtures do not certify executable browser or sandbox behavior.

## Optimized-Python Follow-Up

The first `python -O` run exposes an older repaint-metadata parsing problem:
internal assertions disappear, causing a nonnumeric define to raise ValueError.
A separate non-executable fixture also reproduces a string `compile_command`
being treated as no repaint experiment and incorrectly passing that policy.
The pre-fix checker, failed optimized run and negative control remain archived.

The public input adapter now explicitly requires a string list and handles
AssertionError/ValueError/IndexError as unaccepted repaint metadata. Malformed
types, split/unknown defines and experimental declarations stay blocked with
and without `-O`. The internal renderer/repaint implementation and its actual
settings are untouched; this does not tune GPU rendering.

All 28 archive cases pass in normal and optimized Python: actual Node CLI exit
behavior, licensed Mali positive controls, malformed/missing/duplicate/oversized
startup JSON, strict booleans/integers, hidden source configuration, secret URL
redaction and optimized-parser rejection. Final full-suite/check results and
source fingerprints are recorded by the batch receipt. Existing cnpm/Node
warnings are not relabeled as a warning-free environment.

Final full `npm test` exits zero with `check_repo: all checks passed`; log SHA256
is `4f2a0cb192010a8f5b33e3eb6b7b336ec33e2fd55b5ccfe13138a5b6d0738193`.
`npm run check` also exits zero. The final actual-control report SHA256 is
`585cd0647a5b107978c7fc1a9b95eafc8ffd99d02b7b2e286c394ee88b5e6a87`.

## Boundaries

This adds a necessary configuration consistency check, not signed review
attestation, native-code auditing, license/patent clearance, corresponding-source
delivery, hardware acceptance or proof of sandbox enforcement. Changing all
declarations/configuration is not independent evidence that an arbitrary binary
is secure. It does not parse or attest emitted JavaScript: `app.js` also embeds
application properties, and code can override configuration. Compiled-JS/root
consistency and actual native launch semantics still need independent review.
The actual native supervisor still uses development no-sandbox;
this batch does not turn sandbox on or create a public promotion path for it.

The explicit development exception remains usable through the existing private
assembly/test commands. GPU-primary work and conditional Mali redistribution
remain the target, while separate release/source/security gates stay in force.
No original AMR, runtime, notice, driver, kernel/module, WPE package, user store
or device is modified. No engine rebuild or hardware test occurs. Owned test/
Mali-audit temporary directories are automatically removed; the clearly labeled
control copy and failed evidence are retained, not uploaded or broadly pruned.
Three verified module-bytecode cache files are removed (104539 bytes); unrelated
cache and all source/SDK/rollback artifacts are preserved.
The full adaptation goal remains active, including Y07's offline recovery and
GPU/performance/media acceptance.
