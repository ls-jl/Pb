# Fragment Paint Attribution, 2026-10-22

This batch narrows the outstanding heavy-page investigation. It does **not**
repair paint/culling, change refresh or synchronization, or pass performance,
physical tearing, Orange parity or the full adaptation goal.

## Source And Artifact

Patch `0450-opt-in-fragment-paint-stage-trace.patch` adds four numeric-phase
scopes to the existing disabled-by-default `blink.debug.layout` category:
block children, line boxes, text and replaced content. They are off unless the
explicit fragment diagnostic is requested. No page text, URL or object address
is recorded. Existing default trace categories remain unchanged.

The three complete painter files, with only the diagnostic include/scopes
removed, match their pinned originals at Chromium
`d3091a1912a6669eb7bf4afac17352c9c314b04d`. Independent patch replay matches the
managed source. The actual `PaintBlockChildren` method and PaintPhase enum run
12,288 sanitizer cases with mocked fragment/storage/delegate/trace boundaries.
The original candidate fails the required-scope oracle; the instrumented method
passes with unchanged call order, offsets, phases and exception behavior. The
other two complete files have byte-equivalence and real ARM64 compilation,
not independently executed whole-method or whole-engine ASan coverage.

The completed native build binds 47 root patches plus the WebRTC dependency
patch and passes source replay, no-test dependency, ARM64 ABI/closure and runtime
checks. Its engine SHA256 is
`4814908354f36eed32e4695d8718da52a73dec39ae35a380d592b272b7bfcaef`, BuildID
`b3f0eae1c0ca1801`. The license audit records 274 components and 282 original
notices; it is not approval of the remaining public security/source gates.

Both successful trials use AMR
`4a38fee0febdff7e6b59dfb09c6b9016ff40ba2600126e4024663600cfbe2cef` and the
same frozen collector, native injector and fixture. The sealed package, receipt
and runtime-source binding are retained in
`/home/ls-jl/dictpen/chromium-artifact-archives/fragment-paint-performance-20261022-a`.
The canonical runtime is `pen-m150-4814908354f3-3dbcb868c89caa2b`.

## Measurement And Input Repair

The diagnostic runs the unchanged ten-second native physical-scroll fixture:
480 cards, 96 unique generated images, 480 decoded images, 2,400 child nodes and
30Hz decorative transforms. It is not an uninstrumented GitHub benchmark.
Only the first two seconds request detailed layer tracing; continuous trace
shutdown must be observed within the existing 2,000–3,000ms window. Buffer,
loss, native cadence and final-image guards are not relaxed.

The original multi-ADB input prechecks exceed the fixed gesture budget under
load. The failed control records only five of twelve gestures and remains
failed. The diagnostic injector now performs session/input-gate validation,
read-only MT inspection and swipe dispatch in one guarded native RPC. It
rechecks admission before DOWN and each MOVE and attempts UP on signal,
revocation or partial write. It does not grab the device or open permission.
Actual-source ASan/UBSan tests cover these failure boundaries.

The host still requires twelve gestures, 600ms start cadence, requested
12-step/180ms swipes and its existing 150ms lateness rejection. Actual native
DOWN-to-UP takes about 201–240ms; requested duration is not measured duration.
This is a diagnostic transport fix, not a production touch-path optimization.

## Actual Y07 Pair

Only Y07 `7G12000010905426`, stock AArch64 5.10.160, is operated. Each trial
checks four directions, actual Mali/WebGL and scoped maps, trusted touch,
settled retained-buffer image samples, orderly Home and cleanup. Performance
tracing is native portrait only, with toolbar auto-hide disabled and fixed
568x1130 content geometry. The second SKU is not online.

Private evidence roots under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Record | Fragment category | Native gestures | Trace bytes | KMS interval P95 |
| --- | --- | --- | --- | --- |
| `fragment-y07-control-20261022-c` | off | 12/12 | 4,723,045 | 67.571ms |
| `fragment-y07-detail-20261022-a` | on | 12/12 | 5,017,536 | 67.521ms |

Both traces are lossless. Observed stop requests are 2245.7ms and 2161.3ms.
The control contains zero `Pen.Fragment*` slices. The detailed analysis joins
6,550 complete fragment scopes to 30 of 39 selected main frames; 663 events
outside selected frames are counted separately, not silently attributed.

Per-observed-frame exclusive instrumented wall medians are 1.434ms for block
children, 0.180ms for line boxes, 0.086ms for text and 8.938ms for replaced
content. Their respective P95 values are 8.290/12.544/5.345/27.726ms. Quantiles
must **not** be added. Nested wall accounting conserves the fragment union;
all fragment-level CPU totals remain unknown because subtree counters do not
satisfy the complete-clock checks. Unknown CPU is not zero CPU.

Crucially, replaced content includes embedded documents. The fixture creates
an iframe, and the longest replaced scope contains 487 PaintLayer scopes and
415 text scopes. Source inspection confirms `LayoutEmbeddedContent` derives
from `LayoutReplaced` and forwards to `EmbeddedContentPainter`. Thus the
64.741ms inclusive replaced span is **not** evidence of one slow image decode.
Even exclusive fragment time still includes uninstrumented embedded paint/layer
work; it must not be relabeled as isolated image cost or GPU shader time.

The control's foreground wall P50/P95 is 11.029/43.737ms; detailed tracing gives
10.682/55.178ms. Tracing overhead and run variability remain. KMS completion is
not camera/photodiode evidence. Edge memory samples are neither peak nor stable
PSS. These two bounded diagnostics do not satisfy the three-run untraced
performance gate, and no timing, cache or culling change is promoted from them.

## Failures, Cleanup And Regression

The wrong-workload package is refused before ADB access. The old multi-RPC
control remains `fragment-y07-control-20261022-b`, failed/restored, with original
collector snapshots. An interrupted full host run exits143 with no proven
termination attribution; it is not a passing run. One staging-prune attempt
refuses a held shared lock and changes nothing; its later completed attempt
is separate. No failed receipt is rewritten into a success.

The final frozen full regression service exits0 with `check_repo: all checks
passed`; `fragment-paint-host-tests-20261022-c.log` SHA256 is
`73c301260b3f647b98ddfd9dba3d65259052f20b69c76223180e771b423522d6`.
`npm run check` exits0 with existing optional tool/Node advisories. Build and
host-test service handles are terminal, not left running.

The independent `fragment-paint-final-audit-20261022-a.json` revalidates both
successful trials against current collector/fixture/native-source hashes and
the same AMR. SHA256:
`607cfc19c605c1a99317251ac9fa9111f55203cc86406936874141891185d6d4`.
Live checks retain the same boot, MiniApp273/birth89, taint0 and absent crash
counter; no browser/test processes or forwarding remain, owned plane75 is
disabled, MiniApp is the sole DRM master, GPU is suspended/utilisation0,
all PCM streams are closed and the microphone route is MIC OFF. No module,
kernel, firmware, WPE8449 or user data is changed by these trials.

Two expanded package trees are pruned only after sealed archives and evidence
are preserved and their owners stop, about 1.204GB logical staging bytes in
total. SDK, source, runtime, symbols, rollback and raw evidence are retained.
Root remains above the 20GiB reserve.

## Next Work

Attribute the embedded-document/layer self work using existing nested trace
boundaries before changing caches, repaint policy or GPU lifetime. Compare any
real optimization with uninstrumented, repeated same-device runs; retain the
fixed cadence, pixel completeness and cleanup gates. Orange needs fresh online
identity/headroom/module admission; its old exhausted-swap media result is not
superseded by Y07. Natural IME range/composition, remaining media/SKU,
physical scanout, performance and public-release gates remain open.

## Combined Layer/Fragment Tree Follow-Up

The explicit offline `--paint-tree` option uses the same captured bytes and
source-bound reader, but makes all nine layer/fragment kinds one ancestry
forest. It excludes direct child scopes across family boundaries before
attributing self wall time. Wrong categories, invalid phase metadata,
cross-frame/thread ancestry, incomplete scopes and overlapping siblings are
still rejected. Default fragment-only analysis preserves its prior numeric
results; it does not silently redefine old reports.

On the detailed Y07 trace this selects 42,063 scopes across the same 30 observed
main frames, with 15,674 outside-selected scopes reported separately. The
fragment/layer union is conserved per frame. Replaced-content exclusive P50/P95
is now 0.175/5.022ms, compared with 8.938/27.726ms when nested layer work was
still assigned to that family. PaintLayer self is 4.107/9.405ms, child traversal
2.037/5.767ms, cull 1.688/3.118ms and subsequence handling 0.599/0.765ms.
These quantiles are not additive, and self wall still includes uninstrumented
work, trace overhead and descheduling. Fragment CPU remains unknown.

`fragment-y07-detail-20261022-a/paint-tree-analysis.json` SHA256 is
`c56234dc0ef805ccbc189257b537beec4ec2b8467c62914beda3444929dcabd3`.
The five focused analyzer tests include replaced -> embedded layer -> phase ->
text nesting, sibling layers, category/phase refusal and union conservation.
The separate default reanalysis retains the old measured fragment values.
No engine, runtime, AMR or hardware changes are needed for this analysis.

This excludes the apparent replaced/image hotspot as an isolated median cost;
it does not establish a safe cache/cull optimization. Separately the direct
input-visibility check in the control trace is 15.149ms P50/18.440ms P95.
The earlier [cached-GEM automatic-scroll comparison](CHROMIUM_CACHED_GEM_STATUS.md#y07-matched-dense-result-not-promoted)
already fails the landscape pacing gate, and remains rejected. The proposed
current-artifact physical-input comparison instead attributes admission costs
under twelve fixed trusted gestures, with detailed paint tracing off. It is
not a retry of that automatic-scroll promotion screen or grounds to override
its failure. Neither a manual SIMD rewrite (the real ARM64 scan already uses
vector reductions) nor default worker promotion is justified by these data.

The frozen follow-up full `npm test` service completes with exit0 and
`check_repo: all checks passed`; `logs/paint-tree-host-tests-20261022-a.log`
SHA256 is `95408e195f9ea305e3d81a6b3759dc263c16c15e24aa6da3832ed5b02b92bf71`.
`npm run check` also exits0 with the existing advisories. This renews host
regression for the offline reader change, not engine or hardware performance.
