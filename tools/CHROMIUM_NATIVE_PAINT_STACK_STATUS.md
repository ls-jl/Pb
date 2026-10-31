# Native Renderer Stack Attribution

The later [exact stock-libc follow-up](CHROMIUM_LIBC_STACK_STATUS.md) adds an
explicit version2 current-PC option and actual46-patch Y07 evidence. Version1
and the historical engine45 receipts below keep their original boundaries.
The earlier proposed11ms repaint experiment below has since been rejected;
it is not a current recommendation.

## Real Y07 Result, 2026-10-21

The corrected retry `diagnostics/pen-cache45-y07-native-stacks-20261021-b`
completes the actual ARM64 sampler and four-direction functional actor. It uses
the same sealed engine45 AMR as the preceding off/on pair; no engine/runtime,
GPU, refresh, memory or media implementation changes. The sampler is a separate
owned diagnostic executable, SHA256
`361e5946d9d5405d9f57df4177b2b2f404b7d535a23a46974a9205c16a5f0481`.
The exact unstripped engine is
`6a26b0902a968c6831ccd83d542e217bb4f24ae76f097e7206180257aa212ba3`.
Commit `a47e66d` fixes the canonical-title/role boundary described below.

160 complete observations span7.954s.105 have pre-state `R`,55 `S`;72 current
PCs are foreign/JIT/frameless and remain unknown.136 frame walks reach their
end;24 reach the explicit48-frame depth limit. These are interrupted stack
observations, **not CPU percentages**. R-state inclusive observations include:

| Native ancestor | Observations containing it |
| --- | ---: |
| `cc::ProxyMain::BeginMainFrame` |82|
| `LocalFrameView::UpdateAllLifecyclePhases` |57|
| `LocalFrameView::RunPaintLifecyclePhase` |37|
| `LocalFrameView::PaintTree` |25|
| `PaintLayerPainter::Paint` |21|
| `LocalFrameView::PushPaintArtifactToCompositor` |12|

The recovered Paint stacks traverse embedded-frame foreground/block children;
other samples include layerization, cull updates, hit testing and DOM selection.
No resolved individual current-PC function appears more than3 times. This
does not establish one dominant method or justify skipping painting/cache
validation. Optimized-inline, foreign and truncated frames stay unassigned.

The receipt's `stopped_ns` field is the **post-wait observed hold**, totaling
44.570ms; it is not the full thread-stop time. Summed request-to-resume upper
bound is569.510ms, maximum13.406ms for one observation. The actual interrupt
occurs between request and observed stop. Do not call this negligible overhead
or compare the interrupted workload as an untraced performance improvement.

The native/headroom census below provides a separate testable next action.
Both prior un-interrupted-window engine45 traces use7ms output repaint windows.
With a conservative0.5ms translated-target uncertainty,127/356 and131/355 atomic
begins occur after nominal target+window; only1/0 were already late at repaint
entry. Target-to-atomic-begin P95 is12.730/10.669ms; repaint-to-fence-ready P95
is11.253/8.518ms. Source/log binding:
`diagnostics/pen-cache45-repaint-headroom-census-20261021-a.json`, SHA256
`510b2e4bb3e5cb16b338c1b0c30dbf05f0263f2b28e2a6abffe3a9c29660fca7`.
This is a nominal scheduling model, not the hardware latch deadline or proof of
every missed scanout. Weston logs a3.333ms presentation-clock resolution;
`/proc/config.gz` is unavailable, so no specific kernel timer CONFIG is claimed.

Next candidate: an explicit GPU-only11ms repaint-window A/B against7ms, holding
engine, synchronization, buffer ownership, refresh and worker count fixed.
Keep it diagnostic/default-off until repeated latency, throughput, pixels and
resource cleanup pass. Earlier frame sampling can increase content age; better
FPS alone is insufficient. Do not repeat rejected finish-idle/NONBLOCK/external-
clock changes, or promote the candidate merely because it is configurable.

The actor and independent final audit verify Home/storage completion, no stopped
or surviving sampler/browser/helper,8450/data absent, MiniApp273/birth89 still
running/master, browser plane75 off, owned forwarding gone, GPU suspended/load0,
PCM closed/MIC OFF, taint0 and no added GPU modules. WPE/user data are preserved.
This is a bounded Y07 diagnostic, not second-SKU, physical tearing, performance,
public security/source-delivery or full-goal acceptance.

| File under private build-root `diagnostics/` | SHA256 |
| --- | --- |
| `native-thread-stacks-host-tests-20261021-b.json` | `ae29394251e230a3b1907b8559535d2877d105c444994613fd4300b74c6b5af6` |
| `pen-cache45-y07-native-stacks-20261021-a/receipt.json` (failed) | `8009070a10b51dd41727d17cc99cca4a98dc44b06679b6e4e1f234cba8362ff6` |
| `pen-cache45-y07-native-stacks-20261021-b/receipt.json` | `9e1fac922d5b457e05ba41a5b570842b919a4bf3b39d3c3e10018a9245f48983` |
| `pen-cache45-y07-native-stacks-20261021-b/performance-native/native-stacks-0.json` | `e45867450fd4731af1f082ed578894a781c241363fe358d49000e1f42aa54d6a` |
| `pen-cache45-y07-native-stacks-20261021-b/native-stack-analysis.json` | `e8c0498311062764244562c5efdb736b377093142dc01cfebd84f389c6b6308a` |
| `pen-cache45-y07-native-stacks-20261021-b/final-audit.json` | `aed61e6128b3b3a4b5de95acbf72663275295be4a0d70da9cb9e2f2d3861b489` |

## Scope

2026-10-21. Engine45's real cache-search trace does not explain the remaining
Paint cost. This follow-up uses its existing Linux ARM64 frame pointers and
unstripped function symbols, rather than add another always-on engine policy
or rebuild the static category registry. The inspected real Blink compile rule
contains `-fno-omit-frame-pointer`; the matching engine's `_start` resolves
through the real LLVM18 symbolizer without DWARF. This does not promise complete
JIT, foreign-library, leaf-frame or optimized-inline attribution.

The previous exact-ID input trace also contains useful upstream EventLatency
phases. The source-bound census of386 matched input events/4747 phase scopes is
`diagnostics/pen-cache45-y07-search-20261021-a/input-phase-census.json`, SHA256
`b2a62b2df5c08a45b438f2d5d960c991636d468984f48634096b0ce299df3890`.
For12 first-scroll updates, inclusive stage P95 is94.289ms after compositor
submission,33.534ms receive-to-draw,32.504ms swap and31.569ms swap-end-to-
presentation. These scopes nest/overlap and are not an additive CPU budget.
EventLatency presentation ends0.034-0.817ms before the matched native ioctl
completion. This does not prove physical scanout timing or one root cause.
Both native Paint work and downstream queueing remain relevant.

## Bounded Diagnostic Contract

- `tools/diagnostics/pen_thread_stacks.c` samples only an explicitly identified
  Renderer in the independent8450 bundle. CLI rejects other executable paths,
  non-Renderer argv, invalid birth, original stopped/dead state and unbounded
  count/period. It never writes target memory or samples MiniApp/GPU/Weston.
- The Browser's `SystemInfo.getProcessInfo` identifies exactly one live Renderer;
  zero or multiple candidates fail, rather than guess an OOPIF. Its PID is then
  bound to the executable/birth and native mapping checks. The native command
  additionally checks the canonical Renderer title. Linux `setproctitle`
  collapses argv into a display string, so title tokenization is not the role
  authority.
- The opt-in actor verifies the unstripped engine against the sealed AMR's
  completed producer hash **before ADB access**. Native `map_files` censuses
  establish its load bias/text bounds before/after sampling; unknown or changed
  layouts fail, not an approximate symbol match.
-160 samples use50ms nominal spacing with bounded deterministic jitter, beginning
  only after the owned fixture reports active. A sample seizes/interrupts only
  the owned Renderer main thread, reads registers and at most48 bounded frame
  records, then detaches. No SIGSTOP, injected instructions, copied stack text,
  memory-pressure policy or rendering/fence changes.
- Only addresses in the validated engine text segment are retained. Foreign,
  JIT, unavailable and nonincreasing walks remain explicit; a parent frame is
  never reported as the interrupted current PC. Return-address adjustment is
  ARM64-specific and occurs only in host symbolization.
- Polling/stack walks have bounded work, signals request cleanup, and the finite
  remote command additionally has a20s kill deadline. Host failure joins that
  command before resource removal. The actual-source tests check explicit
  detach and automatic kernel detach when the tracer is killed. Blocked kernel
  memory reads are not promised a hard userspace microsecond deadline.
- Raw code-address data are private0600 host artifacts, not in the AMR or Git.
  The native helper is separately uploaded/hash-verified and removed with its
  owned trial directory. No default debugging port or sampler enters shipping.

This is an **intrusive attribution experiment**, not unbiased CPU time, an
untraced FPS/latency comparison, or permission to accept a slow configuration.
The normal actor remains unchanged without `--performance-stack-engine`.
No new Chromium build, runtime, driver, refresh, JIT, memory, capture or media
setting is introduced.

## Tests And Current Boundary

Host actual-source ASan/UBSan tests exercise frame walks, identity mismatch,
register/read failure, refusal of an existing group stop, and tracer SIGKILL
without leaving the owned child stopped. Python tests cover ELF/bundle binding,
sample chronology/completeness, unknown walks, recursion, actual symbolization,
asynchronous failure cleanup and real performance-runner orchestration.
An early test incorrectly assumed every PC must lie in the test executable;
libc leaf frames disproved that assumption. Tests now retain foreign/current-PC
unknowns rather than reclassify a recovered parent as the leaf. Hardware and
performance acceptance are not inferred from these host checks.

Commit `e7b3bdd` introduces the explicit diagnostic only. Frozen-input full
host regression-a passes in329.10s with all ten enumerated inputs unchanged;
receipt `diagnostics/native-thread-stacks-host-tests-20261021-a.json`, SHA256
`f657fd8f0b7c1aa14476e40f639ea9ccbe956c67cfcb6c69748737f5decdcaa2`.
The first device attempt `diagnostics/pen-cache45-y07-native-stacks-20261021-a`
nevertheless remains **failed** and restored: its old parser expects separate
NUL-delimited argv entries, so it rejects the Renderer before any attach. The
preceding scope observations identify one Renderer. Actual pinned
`base/process/set_process_title.cc` explicitly joins argv with spaces; ordinary
`tr` behavior is independently checked and is not the cause. The corrected
Browser-role path adds no PID guessing or relaxed uniqueness/identity guard.
Both merged-title and argv-form checks now exercise the actual C code. A fresh
source-frozen host regression-b passes in342.68s with all ten enumerated inputs
unchanged, log SHA256
`d68a4a71837ebce3899f0ee09f4c95fcf715d6ac4f86905caefbf714a2439130`.
`npm run check` exits0 with existing cnpm/Node advisories. The successful bounded
Y07 retry is recorded above, not substituted into the failed receipt.

The GPU supervisor already passes `--double-buffer-compositing`, and the pinned
GPU host forwards it to the GPU process. Do not propose adding that same switch
again as a new optimization. Actual output-device/scheduler behavior still needs
evidence; no buffer count or synchronization setting is changed here.

Orange is not operated. Keep WPE8449, existing profiles, Cookie and rollback
artifacts unchanged; remove only this trial's resources and restore MiniApp.
