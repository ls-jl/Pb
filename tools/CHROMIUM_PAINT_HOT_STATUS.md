# PaintLayer Core-Hot Experiment

**Rejected:** the limited screen does not show a useful gain and fails the
landscape page-frame P95 gate. Active sources/build are restored to the46-patch
d7ec baseline. Do not add this experiment back without new evidence.

## Scope And Baseline

2026-10-22, after `3ab794f`. The previous bounded trace attributes material
Renderer CPU to distributed PaintLayer/foreground traversal, not one proved
image/text function. This experiment moves only `paint_layer_painter.cc` into
Chromium's existing `core_hot` target. Patch0450 changes two GN files, no C++
body, cull/damage policy, refresh rate, JIT, memory limit, fence or framebuffer
lifetime. It is an experimental branch candidate, not whole-goal promotion.

The d7ec unstripped baseline is preserved as a checked compressed copy in
`diagnostics/paint-hot-20261022-a/baseline-pen_browser.xz`; decompression yields
`d7ec285a10cc02bf0b46f1a287317983bf2345688fbf3ea735dd5865dc559abf`.
Existing baseline AMRs/canonical runtimes remain untouched. Paths below are
relative to `/srv/wpe-build/chromium-pen` unless specified.

## Actual Build And Checks

One owned `dictpen-chromium-paint-hot-20261022-a.service` completes with six
compile jobs, one linker and20GiB build-disk reserve. All47 trial patches replay from
pinned `d3091a1912a6669eb7bf4afac17352c9c314b04d`. Ninja builds one new hot
painter object, both thin archives and the engine. GN's production dependency
gate still covers11,027 targets without prohibited Shell/web_test/test-support targets.

| Artifact | SHA256 |
| --- | --- |
| Patch0450 | `a20be38553ee01933c6027dc667f1e798a7db3c0681ae2ec8dbee34002af99d6` |
| Unstripped candidate | `4d8f5cf8cd2ca2cd5bf4d6985ca323771565822dba6cffe0df4412a4e1b951c9` |
| Completed engine receipt | `f611b58550024fd05c100abc3c2bf9a2c0aa0506199ed0707b2a060f2812cc8f` |
| Source/GN/commands/archives proof | `a277c156705eb42fd9e49ae9276acf19e26949c62ade8041556104f1dd7aa120` |
| Candidate runtime manifest | `9aad8fca0a2180c40ba0a22a81560607c06a994e68ccb8e7846dc3415dce30a5` |

The original source fails the new source-move check; patched source passes.
Actual GN queries and archive members prove the painter is compiled exactly
once in `core_hot`, not also retained in normal core. The last actual compiler
optimization flag changes from `-O2` to `-O3`.

The initial strict command comparison **fails** and is not relabeled a pass.
Review finds existing target wiring also adds the vectorized-HTML define,
removes V8's external-startup-data define, relocates two defines/two include
directories and repeats three idempotent section flags. The verifier admits
only those exact changes, still rejects unrelated flags/include order/hardening
changes, and requires real Clang textual preprocessing with modules disabled.
Both outputs are22,133,130 bytes/SHA256
`41d9b06156451969fb23a66370a368290936bcc4b35ea7b980473d6dc9111827`.
This is not a proof of module codegen equivalence, whole-engine sanitization
or performance. The build proof records this limitation rather than claiming
all non-optimization arguments are identical.

The existing actual painter-method ASan/UBSan fixture preserves128 phase/cache/
fragment cases, disabled scopes and exception cleanup with controlled recording
boundaries. Six command-review cases cover wrong effective optimization,
unexpected fast-math/hardening/include/source changes and malformed arguments.

Final frozen `npm test` passes on1051 code/config/test inputs, including the
new source/command checks and existing native sanitizers. Log
`logs/paint-hot-host-tests-20261022-b.log` SHA256
`b71b0528b235b962184a18609609703f1017b82289ccbf5bc307d5b99c6fe0e4`;
input inventory SHA256
`c6358ad9de9383059b55f675255fae7c17b10b14a814ab9b9adb7f4f2e6bc289`.
The earlier a-run covers the previous verifier, not the final review logic.
Optional skips are not hardware acceptance. `npm run check` exits0 with existing
cnpm/Node advisories. Fresh notices discover274 components/282 original files;
runtime ABI/dependency verification passes86 ELFs.

## Matched Packages And Storage

Both600s test AMRs use source-bound68444f0 backend5c55ba, JSAPI269ee3, scoped
Mali, direct official-API MPP/encoder and the same explicit worker-v1 route.
Only the engine ELF and source-bound notice manifest differ in runtime payload;
UI/keyboard/platform/media code, helper flags, fixtures and launch settings are
matched. Worker-v1 remains explicit and is not promoted for Orange or ordinary
delivery. These are independent8450 development packages, not WPE replacements.

| Package directory | AMR SHA256 |
| --- | --- |
| `packages/miniapp-paint-hot-baseline-20261022-a` | `02f8094ead435000f889be75e562092e124d2ea9877042fbedc7ddd481dbc0a9` |
| `packages/miniapp-paint-hot-candidate-20261022-a` | `54a332b29bf81aed1ce615d37d7bea297eeb5fc5ad744cb98b136286a120b9d7` |

Runtime candidate is `runtimes/pen-m150-4d8f5cf8cd2c-bbd78980`; baseline is
`pen-m150-d7ec285a10cc-372f2a8f`. Falcon staging uses explicit tmpfs scratch;
persistent archive/receipt copies are checked before deleting scratch. The
archive-bound pruning receipt verifies1,203,940,980 logical duplicate bytes.
Build partition free space remains above20GiB. Source, SDK, canonical runtimes,
sealed AMRs and rollback remain; logical deletion is not net physical savings.

## Device Acceptance

Only Y07 `7G12000010905426` is operated. Host tests/builds finish before active
performance windows. Both artifacts complete three untraced20s dense-page
programmatic-scroll rounds in each of native/rotate90 plus the existing four-
direction geometry, trusted corner/multitouch, progressing Mali WebGL, scoped
maps and stopped-pixel checks. The fixture has480 cards/96 image patterns and
480 decoded images. These are sequential A/B installations, not randomized
order, A-B-A repetition, cold startup or physical touch-latency measurements.

The private `analyze_pair.py` first binds sealed archive/receipt hashes, same
MiniApp/fixture/probe inputs, identical non-engine runtime payload and exactly
the added0450 patch. It then calls the existing tested dense receipt/metric
readers. It is an experiment reader, not a new production promotion policy.
Later source restoration requires the archived trial sources to replay that
reader's original source-binding check; do not point it at a different patch.

| Warm-layout median | Baseline | Candidate |
| --- | ---: | ---: |
| Native portrait page updates/s |28.48|28.73|
| Native portrait page interval P95 |50.8ms|50.8ms|
| Native portrait KMS interval P95 |67.549ms|67.552ms|
| Native portrait stable PSS+SwapPss |310.36MiB|311.68MiB|
| Rotated landscape page updates/s |29.48|29.38|
| Rotated landscape page interval P95 |34.8ms|50.1ms|
| Rotated landscape KMS interval P95 |67.515ms|67.461ms|
| Rotated landscape stable PSS+SwapPss |304.00MiB|304.53MiB|

The candidate's native update gain is under1%; landscape page P95 worsens
43.97%, failing the five-percent gate. KMS P95 remains near67.5ms, so neither
physical tearing nor pacing is fixed. This small ordered screen is sufficient
to refuse promotion, **not** proof that O3 invariably causes that regression.
No broader performance improvement is claimed. Sampled peaks remain below334MiB;
this is not a continuous/cold-load peak or accounting of all kernel memory.

| Evidence under `diagnostics/` | SHA256 |
| --- | --- |
| `paint-hot-y07-baseline-20261022-a/receipt.json` | `ec1ebb469820ac19aa1fcdc836cc6c07494feae3d23f21c996f7a77ebad8a528` |
| `paint-hot-y07-candidate-20261022-a/receipt.json` | `06ad5e38d225bceb9eb3725ff024e790a827301b92538b73fbf3cdbf983de7f6` |
| `paint-hot-20261022-a/pair-analysis.json` | `16c7dfe17b577eb39573a8d2477b107dadb97f62783c7b5b2e86e6b678596ee8` |

Both receipts restore orderly Home and remove8450, its data, fixture and
forwards. Independent final reads retain MiniApp273/birth89 and boot
`a352f245-567b-49d6-a2a1-75a1a86c3b7d`, taint0, no live browser/Weston/
supervisor/worker/fixture and no added modules. MiniApp alone is DRM master,
primary54 remains active, planes75/89/103 are disabled and Mali is suspended
with utilisation0. No Orange, WPE8449, user-data, kernel/DTB/module, Douyin or
paid-game operation occurs in this batch. Natural IME, sustained media, actual
sites, physical scanout, second SKU and public security/license gates remain
separate; the full adaptation goal is not complete.

## Rollback And Retention

The two GN changes are reversed without resetting unrelated source edits.
Patch0450 is removed from the active series. Experiment-only source/command
checks are removed from the normal suite rather than leaving inactive code;
their exact patch and verifier bytes, candidate engine receipt and logs remain
in `diagnostics/paint-hot-20261022-a/rejected-sources`. Canonical runtimes and
sealed test AMRs remain diagnostic artifacts, not approved runtime defaults.

`dictpen-chromium-paint-hot-restore-20261022-a.service` completes with46-patch
replay and rebuilds the original d7ec ELF **byte-for-byte**, matching the
decompressed baseline above. Only the independently tested scratch-packaging
improvement remains in production code (`d19c7bd`). No ineffective graphics
flag, cache/damage change, new default or legacy fallback is left behind.
The restored-source full suite has its own run, not the candidate b-run above:
`dictpen-paint-hot-restored-tests-20261022-a.service` exits0 on1048 unchanged
production code/config/test entries. Final log SHA256 is
`44a19224fa0626d1ea8c05a307fb6669cb7f62fdfcbfdfea128c1b499fb54df5`;
restored input inventory SHA256 is
`0b6c7260d049519a929a67c5c5d7ad8686dab1cfa6eee000df548c135dd8b370`.
Restored engine receipt SHA256 is
`b33755bdc88f6b46ba4a0bed33f443d5e3aead5829931b816d6a20ec5f782a35`.
Independent cleanup audit SHA256 is
`f3e17f377cc5e866a9d93934fda5c75a4c4e0f55f6ea5a8a8245c4f3665518ef`.

The rollback also supplies a separate cache finding: original/restored engine
receipts have identical source, input and output fields, but different event
times, predecessor and stage-status hashes. Assembly includes the entire receipt
hash in `launcher_inputs`, hence otherwise-identical rebuild events receive
different runtime identities. This is a source-level identity finding, not a
fresh duplicate runtime assembled to fill disk. Observation SHA256 is
`47ecc52c4ce914734c5686b5cc1384145af6bf0bafb7ad5cb14cb42b176d7917`.
Future content reuse must preserve immutable provenance and all source/notice/
ABI gates; do not edit old manifests or delete a canonical runtime based on
the engine filename alone.

The subsequent [verified content-cache batch](CHROMIUM_RUNTIME_CONTENT_CACHE_STATUS.md)
retires the rejected4d8 canonical expansion only after every file matches its
retained54a332 AMR. File hashes/modes and the retirement receipt remain under
`diagnostics/runtime-content-cache-20261022-a`. The AMR, trial patch/verifiers,
baseline and original evidence are preserved; the retired canonical directory
is no longer a retained/live runtime path.
