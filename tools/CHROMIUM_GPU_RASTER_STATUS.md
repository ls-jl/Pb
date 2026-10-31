# Mali GPU Tile Raster Candidate

## Change And Boundary

The native GPU startup candidate adds Chromium's supported
`--enable-gpu-rasterization`. CPU/off and startup CPU fallback do not receive it.
The existing engine, two raster workers, Mali driver, scoped loader, media
protocol, memory policy, JIT, isolation and blocking KMS backend are unchanged.
Within the paired runtime inventories only `browser-supervisor` differs.
WPE remains the default and all testing uses the fresh independent app8450.

The earlier GPU profile already used Mali for composition/WebGL but reported
`rasterization=disabled_software`. The pinned `gpu/config/gpu_util.cc` has an
explicit enable switch before automatic raster policy selection. This is not
Linux DrDc, a priority boost or a claim that an enabled preference alone proves
actual raster execution. Broad promotion remains subject to the gates below.

## Actual Route Evidence

The explicit `--performance-gpu-raster-trace` option requires Chromium tracing
and GPU actions; invalid combinations fail before ADB access. It adds the gpu
command category to the existing private protobuf trace while retaining the
8MiB device and 32MiB host limits. Ordinary traces and browser startup do not
implicitly enable command tracing. No network response bodies are captured.

`gpu-raster-{off,on}-trace-20261016-a/receipt.json`, beneath the private logs,
uses the same dense fixture and engine. Both complete the four-direction basic
checks, scoped Mali/WebGL observations and stopped image-color checks. Both
protobufs report no loss and import without positive error/drop counters.

Within the native active KMS observation window, TraceProcessor finds:

| Route | Feature Status | Begin/Raster/End Calls In GPU Process |
| --- | --- | ---: |
| Baseline | disabled_software | 0 / 0 / 0 |
| Candidate | enabled_force | 1253 / 1253 / 1253 |

The controlled page prepares/decodes its canvas-generated images before timing;
the small WebGL preflight animation is stopped. These active command counts and
validated output establish the route, not just command-line intent. They do not
prove all-game correctness, shader utilization or physical scanout integrity.
Analysis checks MONOTONIC trace mapping against the native window. Traced FPS
is not substituted for the untraced comparison.

## Untraced Native Screening

`raster-workers2-gpu-20261016-a` is the same-engine baseline;
`gpu-raster-on-performance-20261016-a` is the candidate. Each has three warm
20-second native-layout windows with full PSS/SwapPss/ticks sampling. Source
fixture hashes match. These are sequential observations, not confidence
intervals, cold launches or a thermal-controlled experiment.

| Median / Sampled Peak | Baseline | Candidate |
| --- | ---: | ---: |
| Page updates/s | 28.881 | 29.778 |
| Page-update P95 ms | 51.000 | 35.200 |
| KMS completions/s | 28.634 | 29.781 |
| KMS interval P95 ms | 68.058 | 68.019 |
| Stable same-time PSS+SwapPss MiB | 305.943 | 307.470 |
| Peak same-time PSS+SwapPss MiB | 326.456 | 326.213 |
| CPU, one-core percent | 191.08 | 153.15 |

Observed five-percent non-regression gates pass. Page pacing and CPU improve;
the approximately 68ms KMS tail is **not fixed**. SwapPss stays zero. Minimum
sampled MemAvailable is 222.855MiB versus 281.352MiB, but unrelated system/cache
state is uncontrolled; no equivalent whole-device memory saving is inferred.
PSS also excludes unaccounted driver/kernel GPU allocations.

## Portrait And Media Regression

`gpu-raster-{on,off}-portrait-20261016-a` reverse the native comparison order.
Each measures three warm 20-second rotate90 windows, with a 266x880 content
viewport. Median page updates/s are 29.878 baseline versus 29.728 candidate;
page P95 is 35.0 versus 34.9ms. KMS P95 is 51.147 versus 51.113ms. Stable
PSS+SwapPss is 311.144 versus 313.683MiB; peak is 344.625 versus 347.249MiB.
CPU is 165.56 versus 163.71 one-core percent, with zero SwapPss. Observed
five-percent gates pass, but portrait performance is essentially neutral.
Final retained image checks pass in both runs.

`gpu-raster-on-media-20261016-a/receipt.json` passes local H.264 and receive-only
WebRTC in all four directions. All eight workloads observe actual direct-MPP
DMA-BUF output, moving video and retained scanout colors matching the fixture;
RTC also checks connected transport, Opus and DataChannel. The GPU path does not
request CPU-cacheable output. This is functional regression evidence, not an
audible volume test or a sustained video/game benchmark.

## Artifact And Cleanup

The fixed Chromium revision is `d3091a1912a6669eb7bf4afac17352c9c314b04d`.
This batch rebuilds the native supervisor/runtime, not the engine. The retained
stripped engine SHA256 is
`161e539b58a35fc6018b9c030e0eefac3110d05f49cdca72a0efc0fd11a9c27e`.
The private candidate AMR SHA256 is
`8c535814526372db1e13427b05845a35f0c3cfbfd803fe06d02aa79bc4f7a08d`;
its supervisor SHA256 is
`43da1287c5e190b61b82b5e55c30feaaff26c656561a2e2789b6229e3b47ceef`.
Runtime assembly checks its actual inputs, ABI and manifest; full `npm test`
passes, including native supervisor ASan/UBSan and bounded trace fixtures.
`npm run check` exits zero but retains its existing optional-cnpm recommendation
and Node deprecation warning; this is not a warning-free environment check.

`gpu-raster-recovery-20261016.json` verifies no owned child processes, modules,
plane75 framebuffer, forwarding, IPC namespaces or test app before normal
reboot. Stock MiniApp runs afterward with kernel taint zero. Reboot is not used
to conceal failed cleanup. `gpu-raster-stage-prune-20261016.json` records four
generated asset/library trees removed after matching every file to the retained
AMR: 591347536 logical bytes, zero mismatches. Sources, SDK, canonical runtimes,
packages, rollback artifacts and raw evidence remain.

## Remaining Gates

The flag is retained on the experimental branch after first-SKU route,
native/portrait screening and media checks; this is not broad promotion.
Full native UI/IME under GPU raster, WebGL/game contention, controlled cold
startup, repeated startup/Home cleanup, longer stability and a second ARM64 SKU
remain separate acceptance. Functional ready observations are not controlled
startup regression proof. No Douyin, paid cloud game, WPE cookie or user profile
is used. WPE remains the default; full adaptation and physical scanout integrity
are not declared complete.

## Native Input And Chrome Follow-Up

`gpu-raster-ime-20261016-a` uses the same candidate runtime and real global
system keyboard in all four directions. Each direction confirms `abc` to
`abcq` once with the native four-unit limit, then naturally cancels a second
request. All eight terminals, foreground/input-gate returns, marker/circle
checks and scoped Mali/WebGL observations pass. The stock MiniApp survives and
owned modules release. This does not establish real textarea firmware, arbitrary
composition/caret transfer, OOPIF or cold-start performance under GPU raster.
Its AMR SHA256 is
`446a62d9fb67926cba6856a130ace8380e547d683992947ead690c0d55de6f7a`.

`gpu-raster-ui-20261016-a` remains a failed receipt. Native eight-tab creation,
selection/close and Tabs/overflow replacement reach portrait checks, but a
subsequent retained-scanout capture produces an empty response. That is not
proof of either successful dismissal or a renderer defect. The diagnostic client
now reports connection errors, preserving errno across close, and the collector
checks a remote exit marker before parsing JSON. The b receipt also remains
failed; its diagnostic now identifies `EBUSY` while acquiring a lease, rather
than a JSON error. This is an explicitly rejected capture while a new GPU frame
is pending, not evidence that an already-retained framebuffer changed.

The diagnostic C client now uses a separate exit 75 only for a valid busy reply
before acquiring any lease. Malformed headers with EBUSY remain protocol errors.
The collector permits at most 11 lease attempts with ten 50ms backoffs and
records the busy-attempt count in each successful capture. Connection, DMA-BUF
sync, pixel/geometry and release failures are never retried or accepted. No
timeout or retention guarantee is weakened. Actual C client sanitizer tests and
collector fixtures cover these boundaries. The separately rebuilt backend
remains byte-identical to the blocking baseline; only diagnostic code changes.
The UI test AMR SHA256 is
`14e34b1bd868491ef3d2826b4aec559c8d51fb2024a943a49f53ab66d92cfed9`.

`gpu-raster-ui-20261016-c` passes all four base direction checks and the complete
portrait Chrome collector in both portrait directions: eight logical tabs,
first/middle/last selection, inactive/active close, ninth-tab rejection, one
WebContents, Tabs/overflow replacement, blank-area dismissal without web input,
History/Bookmarks/Profiles/Privacy/Settings panels, dangerous-action Cancel,
dark/light theme and English/Chinese UI with navigator-language returns. Native
captures show readable renderer/theme labels. This is the existing collector's
functional scope, not a test of every setting or eight-tab crash recovery.

Both failed UI receipts remain archived. During tab navigation the candidate
logs non-existent-mailbox Skia errors; their impact is not established by these
passing stopped-frame checks. They remain a separate producer/navigation
investigation, not a warning declared harmless. Game/WebGL contention, physical
latency, sustained integrity, rich/OOPIF input under this candidate and another
SKU remain open. Neither the favorable native screen nor passing menu/IME
regressions constitutes final production promotion.

`gpu-raster-capture-lease-npm-20261016.log` records the final full host pass,
including actual C-client ASan/UBSan. `gpu-raster-followup-recovery-20261016.json`
again proves all owned resources and app8450 removed before normal reboot,
then stock MiniApp and taint zero. The follow-up staging prune verifies eight
duplicate asset/library trees against retained AMRs before removing 1182695072
logical bytes, zero mismatches. Including the preceding prune, this GPU batch
removes 1774042608 logical duplicate bytes; this is not a claim of equal physical
disk allocation or net free-space gain after all builds. WPE/data are untouched.

The subsequent same-retained-engine mixed WebGL/Canvas2D A/B screen is recorded
in `CHROMIUM_WEBGL_RASTER_STATUS.md`. Its observed five-percent gates pass in
native and portrait layouts; actual games, physical scanout and the newer
history-fixed engine retain their separate acceptance boundaries.
