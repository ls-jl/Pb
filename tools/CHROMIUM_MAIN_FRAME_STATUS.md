# Renderer Main-Frame Diagnosis

## Scope

2026-10-20, following `345cf05`. That batch repairs the optional Wayland
source's duplicate clock slot, not its page-throughput regression. The
feature-off default remains unchanged. This follow-up adds explicit bounded
renderer diagnostics; it does not alter refresh, JIT, memory, isolation,
Mali/MPP, fence/release rules or default feature enablement.

`miniapp_rotation_trial.py --performance-main-frame-trace` adds only the
upstream `benchmark` category to an already explicit Chromium/native trace.
The buffer is16MiB for this option; ordinary traces remain8MiB, the exported
stream limit remains32MiB, stack sampling/systrace are off, and loss remains
fatal. It captures actual upstream main/impl-frame and Blink lifecycle events,
not all `cc`/`blink` categories or private webpage inputs. Fourteen stream tests
and39 geometry/preflight tests cover opt-in, limits, loss and inactive paths.

## A Real Trace-Identity Defect

The first unmodified-engine clock trace completes, but the corresponding
default trace cannot be fully joined: its typed `SendBeginMainFrame` source
ID is4294967296 while `Scheduler::BeginImplFrame` records0. The pinned
`BeginFrameArgs::AsValueInto()` passes a64-bit identity to
`TracedValue::SetInteger(const char*, int)`, losing the high32 bits. Do not
associate these records by sequence alone, time proximity or inferred high bits.
The failed join is evidence for a diagnostic fix, not a failed browser workload
or permission to waive exact-ID checks.

Patch0400 keeps legacy fields and adds decimal-string `source_id64` and
`sequence_number64`. No frame semantics or transport protocol changes.
The actual pinned serializer method is compiled under host ASan/UBSan against
mocked value/time boundaries. Original code reproduces4294967296→0 and fails
the new expectation. Patched code preserves exact IDs through UINT64_MAX in
five cases, while retaining legacy fields. This is not whole-engine sanitizer
or device acceptance.

Patch SHA256:
`ab2d6ef28730b41e323ed3b2c64fae05fc4b8ebf247e9574eb9e519e8aab04ef`.
Private actual-source receipt
`/srv/wpe-build/chromium-pen/diagnostics/begin-frame-u64-source-test-20261020-a/receipt.json`
SHA256 `ed39d6c769040c3ef1b2bd146f4d3e35395ad60c964ee2f21c7f3b27581c232e`.

## Correlation Rules

`analyze_main_frame_trace.py` uses the pinned host processor, verifies trace
SHA256/loss/clock alignment, and only selects complete main scopes inside the
actual active native snapshot interval. Exact joins include Renderer process,
main-frame ID, source ID and sequence. Required64-bit strings must exist;
old truncated traces are rejected, not silently repaired. Typed uint64 SQL
values are normalized by their known64-bit representation, not by timing.

Main wall and thread-CPU time are reported separately; missing/inconsistent CPU
does not become zero. Drawn, aborted and unknown-terminal cohorts remain
separate: differing numbers of cheap aborted frames must not be mistaken for
a change in work per painted frame. Lifecycle descendants use their exact
main parent and union nested same-phase intervals; phase quantiles are not
additive. A draw is not a KMS/physical presentation event. Ten pure analyzer
tests execute these production checks, including OOPIF identity, duplicates,
missing parents, expired deadlines, invalid CPU and unobserved boundaries.

The pre-fix native traces are retained as exploratory evidence only:
`diagnostics/y07-main-frame-{clock,control}-20261020-a/receipt.json`.
They are not relabeled as42-patch or exact64-bit paired observations.

## Rebuild

Owned service `dictpen-chromium-frame-ids-build-20261020.service` completes
with exit0 and42 matching patches, six compile jobs and the unchanged20GiB
reserve. New unstripped ARM64 engine SHA256:
`8577019d4709ccd1f97480bfcfb387249b8af3bf947f9f0a86788d4c15bfbc55`.
Actual completed engine/overlay/config/dependency receipt SHA256:
`69db4e6d55f10f0da15138499c97c96e7bde6068f25d5b0ee2e9930aeaa407fc`.
Existing engines, AMRs and WPE data remain preserved.

Next evidence must compare the same rebuilt engine with the feature disabled
and the repaired diagnostic explicitly enabled. No performance admission can
come from a traced single window; source changes, bounded functional results,
renderer diagnosis and untraced content-rate/latency gates remain separate.

## Rebuilt Y07 Observations

Both new42-patch packages pass84-ELF ABI/closure checks and bounded Y07
four-direction geometry, corner/multitouch/cancel, before/after-capture WebGL
and orderly Home cleanup. All420 AMR members are hashed: only the supervisor,
runtime/ELF reports and their MiniApp checksum rows differ. Actual MiniApp JS,
JSAPI, Chromium, fonts, driver and media payloads match. The new default trace
retains legacy source0 alongside exact string4294967296 in1187 impl-frame
events, directly validating the serializer repair on ARM64.

The native active-window ID joins now cover872 complete main frames in the
default and613 with the optional repaired clock. There are no unmatched
selected main/send/impl identities or unknown terminals. Default has551 drawn
and321 aborted frames; the clock trial has474 drawn and139 aborted. Each has
two inconsistent thread-CPU samples, explicitly omitted from CPU distributions
without dropping their wall-time observations. No missing CPU is treated as0.

| Observation | Default | Clock Trial |
| --- | ---: | ---: |
| Exact source ID |4294967296|1|
| Send-to-main queue P95 |0.589ms|0.445ms|
| Deadline remaining at main entry, median |12.809ms|0.909ms|
| Already expired at main entry |34/872 (3.90%)|183/613 (29.85%)|
| Drawn main wall P50 / P95 |19.993 /45.186ms|19.622 /44.881ms|
| Drawn main CPU P50 / P95 |19.309 /43.491ms|18.935 /43.225ms|
| Drawn Paint phase P50 / P95 |11.388 /35.381ms|10.975 /35.027ms|
| Main entry to first draw P50 / P95 |25.232 /54.334ms|34.494 /64.100ms|

The cohorts show why the first aggregate averages were misleading: the default
runs more cheap aborted main frames, not cheaper painting of each drawn frame.
Painting and main-thread CPU are substantial in both configurations, while the
external source delivers much less deadline headroom and later first draws.
This narrows the next investigation to paint/commit work and scheduling; it
does not establish one shader, PM or DRM defect as the cause of all jank.
Source quantiles and lifecycle phases are not summed into a false latency.
First draw is not physical scanout. These single traced windows are not new
untraced performance acceptance and do not reverse the previous failed gate.

The8,204,586-byte default and7,093,643-byte clock traces have no stream loss;
the pinned processor independently validates loss/error stats and monotonic
clock identity. No sampling, stacks, memory dump or Network bodies are enabled.

Private artifacts under `/srv/wpe-build/chromium-pen/`:

| Artifact | SHA256 |
| --- | --- |
|`packages/miniapp-ws75oa0q/8001779591038450.1_0_0.amr` (default)|`d15050cd3e766fe4719c0f0d9945d41e7ec7d342c49b5df1621092a6890d8e0f`|
|`packages/miniapp-rhyj1217/8001779591038450.1_0_0.amr` (clock)|`25df2a92ad74e0736c4429781833f9c9395f25cf00a003bc0d44d763c38f3f60`|
|`diagnostics/y07-main-frame-u64-control-20261020-a/receipt.json`|`d0a8d7a730a76d651c4616890f99a27ddd08df3a14ae84ba82cd909e02e1baa6`|
|`diagnostics/y07-main-frame-u64-clock-20261020-a/receipt.json`|`02254325ec743ae72d72c0cf915276736af26c1436bca7b8f450be32da4edfa0`|
|`diagnostics/y07-main-frame-u64-control-analysis-20261020-a.json`|`c1b2bd5a438b54a437f6b17a43e5f7e9850a07061924017664473a965232b62b`|
|`diagnostics/y07-main-frame-u64-clock-analysis-20261020-a.json`|`fe52543fd09a8707c20fab1f096068274c23b8f97f68b913c8bdabcf882cc661`|
|`diagnostics/main-frame-u64-payload-comparison-20261020-a.json`|`ff6b4bfaea533d9f59cc78834fddd3bd51475d0e2b778f6e4b5a071182e095cc`|

## Host And Cleanup

Frozen `npm test` exits0 in297.12s. The complete905-file input set and hashes
remain unchanged. Receipt `diagnostics/main-frame-host-tests-20261020-a.json`
SHA256 `979c871e049795a608aa0e2a6dcc939ebed275da1b5720ed94a765829915a1f3`;
log `6036276619cd4f1ccbfb7f9212f73d912e2b5f6ba0a567097f6909626dd88a23`.
This includes native method/logic sanitizers, not a sanitized whole engine.
`npm run check` exits0 with the existing cnpm/Node warnings.

Final audit-b derives each owned transfer path from its actual actor log and
checks all four actors, including both pre-fix exploratory cases. Audit-a had
one incorrect path literal and is superseded, not used as final authority.
Audit-b SHA256:
`c8952ff4a6f0d64f81c072d6ed38b6beefa8c411b68b7b78f7cb7a2f74144129`
(`diagnostics/main-frame-final-audit-20261020-b.json`). It confirms MiniApp273/
birth89 live, sole framework DRM master, primary54 live,75/89/103 disabled,
no owned process/app/data/transfer/forward, stock Mali preserved, no browser
module, taint0 and unchanged absent crash counter. Capture is closed, MIC OFF,
MPP sessions empty, volume134/134, retained kernel error-pattern matches0.

Verified staging cleanup removes1648 duplicate expanded files and1,148,219,894
logical bytes, preserving both AMRs, canonical runtimes, source and SDK.
Cleanup receipt SHA256:
`5d83e1e4d4bd8b376eb32c76759c452352c3c72899ee4e4d001511b488efafd5`
(`diagnostics/main-frame-staging-cleanup-20261020-a.json`). No phone or ARMv7
installation, cloud-game time, WPE replacement, user-data cleanup or clock/
governor writes occur. A post-test read finds CPU `performance`/1416000kHz
max and GPU `simple_ondemand`,300–700MHz; the idle300MHz observation is not
evidence of frequency during rendering or a reason to force a governor.

Subsequent [Paint substeps](CHROMIUM_PAINT_COST_STATUS.md) and
[platform metadata](CHROMIUM_PRESENTATION_CLOCK_STATUS.md) now have bounded
receipts; neither claims a throughput repair. The next investigation must
attribute remaining PaintTree work without dropping cull/paint coverage.
The original next-work boundary was to profile Paint substeps and verify vblank
phase/interval metadata against the existing read-only sequence probe, before
changing synchronization or compiler/cache policy. Preserve the feature-off
default and all content-rate/latency gates. Second-SKU, sustained, real input/
physical presentation and complete adaptation/public-release gates remain open.
