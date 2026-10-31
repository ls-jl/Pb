# GPU Alpha Reduction Component

2026-10-22, base `f44c47a`. Component validation only; the production visibility
reader, runtime, browser engine and input authority are **unchanged**. The full
Chromium adaptation goal remains active. Orange is authorized but absent; this
batch operates only measured built-in-GPU Y07 `7G12000010905426`.

## Evidence And Approach

Replaying the preceding source-bound GPU pipeline trace joins324 native frames.
Receive-to-draw P95 is49.617ms and record-to-KMS P95 is76.280ms; these wall spans
do not isolate GPU execution and their percentiles are not additive. The actual
input guard spends15.024ms median/17.867ms P95 reading visibility. The shipped
ARM64 scan already uses vector reductions, so another manual SIMD rewrite is
not justified. Earlier failed RGA/alpha-worker/NONBLOCK experiments remain
rejected; this is not an unchanged retry or permission to cache CLEAR.

The new MIT `pen-alpha-gpu.[ch]` uses a dedicated current GLES3.1 context. A
compute shader fetches every non-reserved pixel of a validated single-plane
ARGB request, reduces each8x8 group, and returns one coverage flag. RGB values
are not treated as alpha; there is no sampling, mipmap approximation, CPU source
mapping or implicit fallback. The caller must prove linear layout, completed
source storage and current authority; this component cannot do so on its own.

One job retains an imported image and duplicated source FD until a GPU fence
signals. Completion checks context and sequence, uses a zero-timeout fence query
and reads the4-byte result only after completion. Pending work cannot be
overwritten/destroyed. A failed wait or absent fence retains unknown resources
for process teardown, rather than granting CLEAR or freeing an in-flight source.
The dedicated context mutates GL state; it is not yet connected to Weston.

## Tests And Actual Device Result

Actual owner code runs under ASan/UBSan with mocked GL/EGL boundaries: stale
sequence, busy submit, pending/failed fence, unknown completion, invalid layout,
wrong context, failed import/shader/map/unmap/destroy and result validation. These tests
do not emulate the shader. Full frozen `npm test` passes; CLI check exits0 with
existing optional cnpm/Node advisories. Initial build-environment/configuration
errors precede the final frozen run and are not device results.

Review adds a real failure regression before final delivery: the initial
component ignored failed `eglDestroyImageKHR` and could report READY while
losing the old image reference. Its preserved pre-fix source hash matches the
earlier snapshot; the new actual-owner test first aborts on that false READY.
Final code instead retains image/FD, marks the owner unknown and refuses reuse
or normal destruction. This is host boundary fault injection, not an injected
Mali failure on hardware. Source, stderr and report remain under
`diagnostics/gpu-alpha-destroy-red-20261022-a`. The final frozen full host run,
ARM64 rebuild and292-case device run all occur after this repair.

The native probe performs no framebuffer creation, DRM master request, plane
commit, host-pixel read, browser install or module operation. On Y07's actual
Mali-G52 it passes292 own-dumb-buffer cases:256 separate single-pixel minimum-
alpha positions at16x16, plus12 cases each at960x266,266x960 and568x1210.
Large cases include bottom corners, row padding, exclusion and cropped bounds,
all-transparent pixels with nonzero RGB, and varied alpha. Every GPU result
matches the CPU reference/declared expectation; complete post-job source checks
find no modification. The large bottom-corner coverage was added before this
device run; the earlier unrun prototype is not relabeled as final validation.

For the three transparent observations per large shape:

| Owned source | CPU scan median | GPU submit median | GPU total median |
| --- | ---: | ---: | ---: |
|960x266|3.006ms|0.346ms|2.758ms|
|266x960|3.168ms|0.363ms|2.843ms|
|568x1210|8.046ms|0.488ms|6.012ms|

These are warm, fixed-order component observations: CPU reference runs first;
GPU total includes import and100us polling sleeps. CPU exits early on covered
rows while GPU checks every non-reserved pixel. Do not combine those cases into
a general speedup, compare to the live-host scan as equal work, or claim browser
FPS, input latency, physical scanout or another SKU is accepted.

## Build And Provenance

```sh
/srv/wpe-build/chromium-build/venv/bin/python3 scripts/build_chromium_gpu_alpha.py --runtime <verified-scoped-GPU-runtime>
python3 chromium/tests/gpu_alpha_trial.py --serial <Y07-serial> --bundle <new-bundle> --output <new-evidence-directory>
```

The builder checks the runtime,20GiB root reserve, ABI, unchanged inputs and
immutable output directory. It copies the existing conditionally redistributable
Mali files and raw notices, not KO/RGA or another driver. This is a development
probe, not blanket private-only GPU policy or public-release approval. Compiler,
headers, linker and named link libraries are bound, not all transitive SDK CRT
inputs. No new engine/AMR build is claimed.

Private evidence is under `/srv/wpe-build/chromium-pen`:

- Snapshot `diagnostics/gpu-alpha-source-inputs-20261022-c.json`, SHA256
  `9c9575e0a10d88d514a967bacbfe33a84e2fe8eb507a578a32cf47a4a9c659b2`.
- Bundle `build/gpu-alpha-0246b2a9ccdf6f2d`; probe SHA256
  `641aa68f9306c740c5e1d06f45e1f3e74b4ccf5a356245d8a56bfe68904ff718`.
- Host log `logs/gpu-alpha-host-tests-20261022-c.log`, SHA256
  `55a54f0e8d6df0e3f3137fc5f07c4b67e99399cc6d332237a9f7345fac198df4`.
- Device `diagnostics/gpu-alpha-y07-20261022-b/receipt.json`, SHA256
  `8d564fad06a34613b2d981f464a452d5abf4a10fe686430c63e0551b1fb0ea05`.
- Independent final source/build/raw-log/result/cleanup audit
  `diagnostics/gpu-alpha-final-audit-20261022-b.json`, SHA256
  `9ba22c4a8ac0aa8b3ef7516da4e4883be18c22911411a4f64e834f1732133fbd`.

The earlier passing292-case component receipt/audit is preserved under suffix
`a`; it does not validate the final disposal-failure repair or constitute
repeated browser-performance acceptance.

## Cleanup And Next Gate

The owned remote bundle is removed. Independent reads retain MiniApp273/birth89,
the same boot/taint0, sole MiniApp DRM master, disabled browser plane and no owned
process or forward; GPU is suspended/utilisation0. WPE8449, user data, stock
modules, kernel, refresh, swap and system settings are unchanged. Byte-verified
duplicate files from both superseded prototypes are pruned87,627,582 logical
bytes; their ELFs/manifests/logs, raw evidence, final tested bundle, source,
SDK and rollback remain.

Next add GPU-only compositor-context/native-fence readiness, without adding
Mali dependencies to the CPU backend, and integrate the existing
pending-read ownership/permission/scene/object checks. Preserve freshness,
resource-only expiry, cancellation, bounded queue and full-coverage rules;
completion must not supply stale input authority. Then rebuild and test actual
GPU browser scrolling/control-center/IME/rotation, compare repeated equivalent
loads and test Orange when online. Default promotion, sustained performance,
media/UI regressions, other-SKU and public/security gates remain open.

## Actual Input Integration, 2026-10-23

The next batch integrates the component into the actual configured evdev seat,
not only another standalone probe. It remains an explicit `--visibility-gpu`
assembly capability (`visibility-gpu=gpu-v1`), mutually exclusive with the old
copy/CPU-reader experiments. Ordinary runtime remains direct. GPU is not
categorically private-only; this unpromoted experiment still has independent
release/security gates regardless of declared acceptance flags.

`pen-alpha-context.c` owns a dedicated GLES context on Weston's existing EGL
display, preserving its original context and separate draw/read surfaces on
each entry. Preparation occurs after GPU output creation, before first present,
not during the first touch. Source jobs export an ordered Android native fence;
the existing Wayland FD/deadline reactor resumes them. No GL/Mali dependency is
linked into `pen-backend.so`; only GPU-mode Weston loads the pinned module.
CPU fallback gets no module environment. Supervisor and real-loader tests refuse
unmarked, writable, symlinked, mismatched or mixed-owner capabilities.

The existing plane snapshot/object identity, parent READ lease, source pin,
permissions, atomic permission-inode change, scene, geometry and freshness checks
remain. GPU reads omit unnecessary CPU source maps, not alpha pixels. First-job
freshness/resource budget stays200ms; subsequent freshness/resource budgets are
30/100ms. A completed late result only disposes resources and may request the
existing bounded fresh recheck; it never supplies CLEAR. Unknown clock, native
fence or disposal state quarantines resources for process exit96. Shutdown alone
may wait within the remaining bounded resource deadline (maximum200ms) to drain
already submitted work, with no input grant. Other synchronous DRM/import/cache
operations remain; this is not a universally nonblocking input claim.

Actual-source ASan/UBSan tests add context restoration/preparation, native fence
FD ownership/CLOEXEC, stale polls, failed export/restoration/disposal and safe
shutdown. The real visibility reader covers12 GPU pending/identity/sync/expiry/
clock/unknown-state/disposal cases; source FD and READ lease must still be held
at forced failure. Real dlopen/ABI/mode/symlink tests, supervisor GPU-only
environment/CPU retry tests and archive hidden-capability refusal pass. Full
frozen `npm test` and CLI check pass, retaining existing skips/advisories.

The actual ARM64 backend/module/runtime are rebuilt, but Chromium engine
`576b28f4bb12...` and JSAPI9bf5 remain unchanged. Sources, shader, ABI headers,
compiler command and preprocessor dependencies are bound; no driver, KO, media,
JIT, memory or refresh change occurs. The named module is0644; an earlier group-
writable build is rejected before deployment. Preliminary path-type/header build
errors and rejected staging remain evidence, not accepted artifacts.

### Bound Artifacts

Under `/srv/wpe-build/chromium-pen`:

- Frozen29 inputs: `diagnostics/gpu-reader-integration-source-inputs-20261023-b.json`,
  SHA256 `6c631fb40d15bcce35d804d2c09656c4870dce688dc42fb9a5703e313a2eb1f8`.
- Full host log: `logs/gpu-reader-integration-host-tests-20261023-b.log`, SHA256
  `312dac393e603771e35d87ccc2a71d581e858e1694fd038154bb1ea47bb8c67b`.
- Backend `platform-gpu-reader-20261023-f/pen-backend.so`, SHA256
  `e779a758e2329b20db0cb55f6050e4fad17e7ba79442198d693593baebf945b8`.
- GPU module SHA256:
  `c215871bd0559d3a4ba264d7a1417ab09d8ba7b0db212090b26f1525886a8405`.
- Runtime: `runtimes/pen-m150-576b28f4bb12-c54bd71a3992223f`, manifest SHA256
  `746f8153a3e9576ea7d97e531992636c9a1cdea0bce6941446e3600f1e6ab0d2`.
- Independent final source/SDK/runtime/archive/raw-log/timing/cleanup audit:
  `diagnostics/gpu-reader-integration-final-audit-20261023-a.json`, SHA256
  `0897cd61fafe6c54dd0bccd2518a20cf6152ab90790aeeab8cfafba181bf7f6e`.

Sealed AMRs and both package/source receipts are preserved under
`/home/ls-jl/dictpen/chromium-artifact-archives/gpu-reader-integration-20261023-a`:
functional SHA256 `60357be33c48b9bab23e168f05e87bc6538e80cee15648ba1a02cb95078d6b28`;
physical SHA256 `dd53381aae5d7ef1831842f42407ad134a0da05be98786138ee7b06a0be6e871`.

### Actual Y07 Boundary

Only Y07 runs. An initial system-Python/PIL refusal occurs before device access.
The next attempt stops before browser startup because the old platform-stage
injector lacks `info`; cleanup succeeds and that failure is not relabeled.
Rebuilding `tools/diagnostics/evdev_touch_injector.c` produces the same current
injector SHA2564ab36443 previously accepted, with ABI checks. Do not select an
injector by its convenient filename: the old path remains obsolete.

The successful hole/control-center receipt is
`diagnostics/gpu-reader-hostscene-y07-20261023-b/receipt.json`, SHA256
`c28226f2296045a4e9943b915ba65793f7974924a0d0465cd0d5cee8c6ee2e8f`.
It verifies actual Mali/WebGL/scoped mappings, retained pixels, multitouch,
toolbar gesture and leading-edge/control-center suppression and recovery.
`Pen GPU visibility` module/preparation/terminal records are in **chromium.log**
(stderr), not Weston's `--log` file; renderer identification remains in weston.log.

The physical receipt is
`diagnostics/gpu-reader-physical-y07-20261023-a/receipt.json`, SHA256
`14120bcc4153f52ce39ebab44c0492a3f9b77461ada7553a05533db918ee16df`.
Four basic directions pass, with prepared-module and successful terminal evidence
in each session. The native window records12 starts/12 ends/0 cancels. Independent
hash/parser replay matches24 protocol/DOM endpoints: duration error0ms and epoch-
offset spread0ms. Every MOVE, optical timing and physical scanline integrity are
not inferred. Native Home reports `host_stop/143`, `shutdown=orderly`.

| Single instrumented native window | Observation |
| --- | ---: |
|Gate-call P95 / visibility-call P95|4.539 /4.426ms|
|KMS frames / interval P95|341 /33.892ms|
|Page update FPS / interval P95|17.874 /101.3ms|
|Realized scroll range|17076px|
|First-scroll generated-to-KMS P95|151.032ms|
|Regular / inertial generated-to-KMS P95|146.023 /135.849ms|

Only12/12 first,82/132 regular and353/369 inertial updates have explicit display
links; missing links are reported, not assigned timings. Pipeline receive-to-draw
P95 is33.863ms, record-to-KMS51.557ms and generated-frame-to-KMS95.796ms. These
quantiles are not additive or GPU CPU-time attribution. The earlier direct
sample scrolls10478px and is not an equal-work A/B. No generic speedup, active
memory/CPU or performance acceptance is claimed; page and input targets fail.

Both successful trials restore MiniApp273/birth89 and boot/taint0. Independent
reads find no owned process/forward, sole MiniApp DRM master, released browser
plane and suspended/zero GPU. No WPE/user data, kernel/module/system change,
phone, live site or cloud game is involved. Verified package expansion pruning
removes1,806,426,324 logical bytes; the rejected stage additionally removes
290,678,007 byte-identical bytes while preserving custom ELFs/manifest/error log.
AMRs, final runtime, source, SDK and rollback remain; root reserve stays over20GiB.

Next perform a same-backend, marker-only direct/GPU comparison and attribute
remaining producer/main-frame/input delay. Preserve the failed absolute pacing
and151ms input result; do not repeat unchanged trials until one passes. Repeated
equivalent-work/active-resource, ordinary IME/media, sustained, Orange and
public/security acceptance remain open. The full adaptation goal stays active.

## Same-Backend Control and Input Phases, 2026-10-23

This completes the marker-only control requested above, not performance promotion.
Both trials use Mali page composition, backendF, engine576b and JSAPI9bf5. The
direct control removes only `visibility-gpu` and `libexec/pen-gpu-reader.so`.
All694 common payload entries are byte-identical; the runtime manifest itself
is separately bound, not counted as its own payload entry. No native/engine,
driver, memory, media or refresh change occurs in this batch.

`chromium/tests/analyze_input_phases.py` first runs the existing strict input/
display/KMS join and clock/data-loss checks, then queries actual descendant
IDs, parents and depths. It rejects missing/foreign/cyclic/noncontiguous
ancestry and inconsistent boundaries. Repeated names are unioned per event
before percentiles; overlapping phases and their percentiles are not added.
Coalesced inputs remain separate from presented-frame counts. Signed feedback-
to-KMS tails are preserved, not clamped. This reader does not inspect GPU/shader
stalls or certify CPU timing. Legacy shader-stall numerical results replay
identically; eight focused fixtures and frozen full `npm test`/CLI checks pass.

The GPU report contains447 explicitly joined inputs. First-scroll queueing P95
is15.758ms while compositor processing P95 is1.053ms; regular processing P95 is
0.227ms. First-scroll submit-to-presentation P95 is94.965ms. These are logical
wall spans, not CPU cost, exclusive phases or proof of a GPU stall. One ordinary
event queues82.775ms on the renderer compositor. Its exact owning thread has
11.146ms union of observed toplevel scopes, maximum5.481ms; the unobserved span
is not proven idle or scheduler delay. The pinned upstream late-MISSED-frame
deferral TODO is a candidate only: acquire actual deferral/hit-test/frame-
alignment reasons before choosing a scheduling change. Do not bypass those
guards or repeat rejected NONBLOCK/finish-clock/RGA trials unchanged.

| One instrumented native window | GPU reader | Direct reader control |
| --- | ---: | ---: |
|Page update FPS|17.874|17.277|
|Page interval P95|101.3ms|101.3ms|
|Gate-call P95|4.539ms|18.831ms|
|KMS interval P95|33.892ms|67.526ms|
|First-scroll generated-to-KMS P95|151.032ms|246.345ms|
|Regular / inertial generated-to-KMS P95|146.023 /135.849ms|228.679 /186.330ms|
|Realized scroll range|17076px|19008px|

Both preserve12 starts/12 ends/0 cancels and four-direction basic functionals.
Explicit links cover12 first/82 regular/353 inertial GPU inputs and12/56/312
control inputs. This is one chronological retrospective comparison with unequal
work, not randomized/repeated equal-work A/B. No general speedup, active CPU/PSS,
optical latency or performance/default acceptance is claimed.

**Full control pipeline analysis is rejected:** one actual GPU `Present` worker
slice reports73924ns wall versus195000ns CPU. The existing `Invalid worker CPU
timing` guard remains unchanged; no full pipeline JSON is produced. The exact
bad row/query/error is retained. The input-only report cannot replace that
rejected analysis or certify unavailable worker timing.

Evidence under `/srv/wpe-build/chromium-pen`:

- Frozen3 analysis inputs: `diagnostics/input-phase-source-inputs-20261023-a.json`,
  SHA256 `c57e042ca78b0a98ef9e4621f82a2543c6e4fc28174618cc1207ee1729d193f2`;
  the previous29 native/package inputs remain unchanged.
- Final phase reports: `diagnostics/gpu-reader-input-phases-20261023-c.json` and
  `diagnostics/direct-control-input-phases-20261023-a.json`; intermediate a/b
  GPU reports are not relabeled as the final implementation.
- Control receipt: `diagnostics/gpu-reader-direct-control-y07-20261023-a/receipt.json`;
  rejected analysis: `diagnostics/direct-control-pipeline-rejection-20261023-a.json`.
- Host tests: `logs/input-phase-host-tests-20261023-a.log`, SHA256
  `647b7efa203d62e9472e3f209d22ace838bf97aaaa53b5b866334f26a8d3bd54`.
- Independent source/archive/raw-gate replay and live cleanup audit:
  `diagnostics/input-phase-control-final-audit-20261023-a.json`, SHA256
  `64967f647d485e8aabfb2c2b7ca4f35ad8bdaf1bef358716796c0f0fb0835331`.

Control AMR SHA256 `3a9b96f461e456ca7d867d820c37dc576868720391e53e151859b681493e2fdf`
and source/package receipts remain in
`/home/ls-jl/dictpen/chromium-artifact-archives/gpu-reader-control-20261023-a`.
Verified staging prune removes602,099,234 logical bytes, not sources/SDK/rollback.
Independent Y07 reads retain boot, MiniApp273/birth89 and taint0; no owned8450
executable/forward, sole MiniApp DRM client, released plane75 and suspended/zero
GPU. Root reserve remains30GiB. Orange is authorized but absent, not tested;
never unload its retained legacy kbase/helper. Wider IME/media, sustained,
dual-SKU and public/security gates remain open; the full goal remains active.

The [subsequent actual queue-decision evidence](CHROMIUM_INPUT_QUEUE_STATUS.md)
does not reproduce the suspected late-MISSED-frame loop in its71.644ms outlier.
It preserves the earlier observations and moves the next investigation to actual
BeginFrame supply/frame-ACK backpressure; no scheduling guard is disabled.

## Current53 Repeated Marker-Only Follow-Up, 2026-10-24

Base `5991643` retains the normal completion timer. No rejected eager-finish,
NONBLOCK or repaint experiment is restored. Engine `d0872365bfb8...` (53 patches),
qualified admission backend `8ab34a3167b4...`, JSAPI `fa06c046b4c7...`, Mali,
media, memory and refresh settings are unchanged. The explicit GPU-alpha runtime
adds only `visibility-gpu` and `libexec/pen-gpu-reader.so`; all696 common payload
entries are byte-identical to the direct-reader control. This is still an
opt-in candidate, not a default or public-release promotion.

### Admission-Aware Measurement

The new `chromium/tests/analyze_contact_trace.py` retains the existing strict
input/display/KMS reference and adds decoded-native-DOWN timing. Its real
`native_contact_timing.py` implementation binds injector CLOCK_MONOTONIC windows,
native source/delivery endpoints, unique DOM contact IDs and disjoint protocol
intervals to explicitly linked first-scroll display events. It never selects
the nearest frame, invents original MOVE timestamps or subtracts endpoint
shifts. Missing/ambiguous contacts, bad clocks and unsupported cancelled-contact
samples are rejected; unmatched first events remain unknown, not zero latency.
This reader currently covers complete contacts, not general cancellation replay.

Eight host tests include a20ms admission shift that makes generated latency
appear35ms ->15ms while native-DOWN-to-KMS stays40ms. They also test real bounded
raw-gate parsing, source hashes, session/clock/path checks and unknown results.
Frozen full `npm test` passes, including existing native sanitizer checks; this
is not a whole-engine/vendor sanitizer build. `npm run check` exits0 with its
existing optional cnpm/Node advisories. No production code changes are made.

### Actual Repeated Diagnostic

Y07 runs direct/GPU/GPU/direct/direct/GPU, each with fresh test data, the same
10s native-portrait480-card/96-image/2400-node workload,12 physical injected
swipes and identical trace flags. All72 complete contacts link uniquely to
first-scroll KMS completions; all144 endpoints retain their original evidence.
GPU protocol DOWN shifts have per-run P95 values20.488/22.653/23.764ms; control
shifts are0. Reporting only Chromium-generated timing would hide that cost.
All24 basic direction cases retain geometry, scoped Mali, WebGL progress,
trusted touch and final diagnostic pixels (maximum reported pixel error0).

| Median of three per-run metrics | Direct reader | GPU alpha |
| --- | ---: | ---: |
|Page update FPS|16.378|16.878|
|Page interval P95|117.8ms|101.3ms|
|Native DOWN to first-scroll KMS P95|257.768ms|185.570ms|
|Native DOWN to Weston notify P95|30.609ms|22.715ms|
|Gate-call P95|18.574ms|5.888ms|
|KMS interval P95|67.458ms|33.922ms|

These are chronological, instrumented samples, not randomized equal-pixel work,
pooled quantiles or statistical significance. Realized scroll ranges remain
9661..18712px direct versus16471..17030px GPU. Each first-scroll tail contains
only12 observations. Notify is sampled before Weston dispatch; decoded DOWN is
not a hardware interrupt, and KMS completion is not optical scanout. Page FPS
still misses the broader27fps target and native first-response exceeds100ms.
No ordinary heavy-page, steady-memory, zero-tearing or game-performance claim
is made; edge-only memory samples are not a peak/steady-state measurement.

The post-run validator initially looked for GPU-reader stderr in `weston.log`
instead of `chromium.log` and stopped after two completed cases. Original plan,
validator and both receipts are preserved. Only that host validation path is
corrected; those cases are revalidated, not rerun, and the remaining four keep
their original order. Actual module/prepare/scan evidence exists in each GPU
direction's supervisor output. A separate offline replay reproduces every
analysis and the summary byte-for-byte.

### Ordinary Dual-SKU Boundary

The same candidate runtime has a separate ordinary AMR: no CDP, capture lease,
fixture URL or session timeout. Orange completes ten actual auto/no-node ->
CPU-unavailable native CLI/Home sessions with actual renderer/JSAPI evidence,
eight retained tabs and navigation stacks. GPU alpha never loads there; no KO,
kernel or DT change is attempted. Post-warm-up MiniApp FD and PSS+SwapPss growth
are both0 by this trial's bounded rule. This is not Orange GPU acceptance.
Y07 also completes ten actual GPU native CLI/Home sessions with the module
prepared/scanning, scoped Mali and source-bound renderer/JSAPI evidence. The
same seeded data survives; post-warm-up host FD growth is0 and PSS+SwapPss growth
is20KiB. These are same-installation, short blank-page lifecycle observations,
not untraced heavy-page, full UI/foreground, IME or media acceptance. Existing
framework bridge mappings are reported, not called reclaimed or leak-free.
Offline replay validates all20 native wire packets, data/actor identities,
driver scopes, storage shutdown and host-summary calculations.

The final read-only audit retains both original boots, MiniApp identities,
taint0, crash counters, configuration and WPE manifest. No owned browser/helper,
test package or forward remains. Y07 camera format, PDM closed/MIC OFF, stock
capture services and playback volume are unchanged; GPU is suspended with
utilisation0. Orange still has no Mali node. This does not certify optical
output or otherwise unavailable Orange GPU support.

### Bound Evidence

Under `/srv/wpe-build/chromium-pen/diagnostics`:

- `current53-gpu-alpha-summary-20261024-au.json` and its independent `-replay`
  file have SHA256 `18bef3163db4c2cd74555af85bba49ccee1f54f91728b294f8c6b38ce31ec03b`.
- `current53-gpu-alpha-plan-20261024-au.json` retains fixed order, archive
  bindings, log-validator repair and all six raw receipt hashes.
- `current53-gpu-alpha-tests-20261024-au.log` has SHA256
  `4a4ac2b5ffde42718065595542b88a70e67988928b36fef91b2df14fd71a42cc`.
- `current53-gpu-alpha-ordinary-plan-20261024-au.json` binds the separate
  ordinary two-SKU sessions, not the traced performance comparison.
- `current53-gpu-alpha-ordinary-replay-20261024-au.json` has SHA256
  `d02dc740d908a806f5cc6ccba3f5f7b68517c64f7216de93a956fb73aad8a2f2`.
- `current53-gpu-alpha-after-20261024-au.json` has SHA256
  `31b28fc0c9650482668c2e87a60a20de13e80437b4e5fbc78040e55303609b2a`.

Sealed candidate performance/ordinary AMRs are respectively under
`/home/ls-jl/dictpen/chromium-artifact-archives/current53-gpu-alpha-performance-20261024-au`
and `current53-gpu-alpha-ordinary-20261024-au`, SHA256
`69bd7dc68072618b2188939ca4586a80257bbd34ba84502049ea43c40c108844` and
`c33a9908cd7a650e7a6199f93185703797d163e82001e35caff5c78b540959b2`.
Verified staging cleanup removes602,610,480 logical bytes per new package,
preserving sources, SDK, raw evidence, sealed archives and rollback. A further
259,910,278 logical bytes of temporary AMRs are removed only after both archive
and sidecar equality checks; the sealed copies remain. Root reserve stays22GiB.

Next gates remain actual ordinary foreground/control-center/IME and media
regressions, sustained active PSS+SwapPss/CPU, untraced heavy-page pacing and
physical output. No test changes the system kernel, GPU driver or refresh rate,
nor promotes Orange GPU, security/public delivery or the complete adaptation.

## Current53 Ordinary Foreground And IME Regression, 2026-10-24

Base `d840781` reuses the exact ordinary candidate AMR `c33a9908cd7a...` above,
not a newly built engine/runtime. There is no CDP client, browser capture lease,
remote-media host or session deadline. The existing GPU-alpha capability is
actually loaded, prepared and scanning in every case; renderer/JSAPI evidence
and scoped process mappings identify real Mali rather than just a preference.
No default, GPU driver, kernel/module, compositor timer, memory or refresh
change occurs. WPE8449 and user data are never installed over or migrated.

### Actual Source And Foreground Cases

Four fresh Y07 installations cover native,90,180,270 degrees with the expected
568x1210/1210x568 panels and80/44px toolbar content reduction. Each completes
nine parent/cross-origin-child permission requests (36 total), proving separate
requester processes, no inherited consent, child removal/recreation revocation,
native Stop, physical control-center open/close and pending-request Home cleanup.
Actual PDM audio and camera frames advance; camera960x720 NV12 stride960 remains
the stock G_FMT, not a requested S_FMT. The harness does not write mixer state.

Opening the actual system control center revokes both live documents and closes
their physical sources. Closing it does not restart capture or open consent;
subsequent explicit page actions require consent again. Static, positively
identified MiniApp primary snapshots show the control center, not browser pixels.
Its scene remains framework-native568x1210 even when browser layout is landscape.
Home cleanup observations are0.737..0.812s; these are short functional timings,
not a cold-start or performance A/B. No raw source media is saved or transmitted.

### Actual UI And Keyboard Cases

Two ordinary physical-launcher rounds check menus/About, real textarea address
Done/Dismiss and remembered backend state. Input is disabled while the keyboard
owns the scene and restored afterward. Power exits with code74, storage callbacks
finish, and the real launcher label is no longer busy. Power observations are
0.984/0.756s; ready observations4.125/1.993s are retained, not called a startup
speedup. This is not a new all-settings, all-panel or Profile/data UI matrix.

A separate ordinary native long-field round uses measured public system keys,
not response-file injection or JavaScript value setters:

| Action | Before | Before terminal | After terminal |
| --- | ---: | ---: | ---: |
|Unchanged, owned Done|5000|5000|5000|
|Literal q, owned Done|5000|5001|5001|
|Backspace, owned Dismiss|5001|5000|5000|

The real webpage's bounded saved-title metadata verifies trusted incremental
edits before terminal actions, maxlength8192 and the end-collapsed UTF-16 caret.
One request/terminal per click, no global-backend overlap or spontaneous reopen,
and fresh input authority return pass. Dismiss retains the live deletion; it is
not transactional rollback. Natural firmware Confirm, noncollapsed selections,
composition, rotated/Chinese/OOPIF long input and another firmware are **not**
certified by this ASCII/native owned-Done/Dismiss case.

### Replay, Cleanup And Limits

The offline replay checks all four actual collector receipts,36 raw Blink
preflight PID/outcome records, seven native renderer wire packets and JSAPI
observations, source/helper/reference hashes, system-panel images and the
long-field before/preview/after states. Final replay b also recomputes every
compiled helper's file hash instead of only retaining collector metadata; the
earlier, narrower replay is preserved. All final checks pass. Full `npm test` includes
the actual-module sanitizer/fault tests, not a full Chromium/vendor sanitizer
build. CLI check exits0 with its existing optional cnpm/Node advisories.

Read-only final comparison preserves both boots, MiniApp identities, taint0,
crash counters, configuration, WPE manifest and stock services. Y07's camera
format, PDM closed/MIC OFF and playback volume return unchanged; GPU is suspended
with utilisation0. No owned process, package8450, fixture, media endpoint or
forward remains. Orange is read-only this batch and still has no Mali node;
no legacy KO or system-kernel modification is attempted. No new runtime/AMR
staging cache is created; approximately2.7MiB of raw evidence is retained.
Six suite-declared, same-user host test executables are removed only after
regular-file/identity and unused-file checks (1,453,328 logical bytes); case
helpers, sources, SDK, archives and rollback remain. Root reserve stays22GiB.

Private evidence under `/srv/wpe-build/chromium-pen/diagnostics`:

- `gpu-alpha-ordinary-capture-matrix-20261024-av/receipt.json`, SHA256
  `22e323b989a97a77957a03e4258c29d443c6db8bca05031cb517ed79c30d04f0`.
- `gpu-alpha-ordinary-ui-20261024-av/receipt.json`, SHA256
  `c873caadf64841297a5124ecfd18a69ea4849c5165ad6c1f85073695d26bd535`.
- `gpu-alpha-ordinary-long-20261024-av/receipt.json`, SHA256
  `faf53c2f17e71a360731db81f01169561dd856c7850494dea15aaa3e32a94a2d`.
- `gpu-alpha-regression-replay-20261024-av-b.json`, SHA256
  `cfa126122d82d0a149f62a25cc6a79d84ba7c47e8014728ae967db38dbae3d43`.
- `gpu-alpha-regression-after-20261024-av.json`, SHA256
  `ff47f61312fa9cfac59f3083fc2e33c24ca2ed3623cd097a5d6bfbef2548793f`.
- `gpu-alpha-regression-tests-20261024-av.log`, SHA256
  `0d4e18a766f0a6d09253d459b42136b1bffdda283b2cc86d41b886b5d07264ae`.
- `gpu-alpha-regression-host-prune-20261024-av.json`, SHA256
  `22c390742e2af1f687ea19d337f3a90c45ecddfb93033976912772ee5853da81`.

This closes this candidate's short ordinary source-revocation/address/long-edit
regression, not all page-input arbitration, natural IME, physical media quality,
long transport, heavy-page CPU/PSS+SwapPss or optical stability. Next isolate
untraced physical-scroll performance/resource measurements rather than repeating
these same short passes. Keep default/public/whole-goal acceptance separate.

## Current53 Untraced Physical Resource Comparison, 2026-10-24

Base `6841494` adds `--physical-scroll-untraced` to the actual rotation collector.
It retains the same bounded10s native/480-card/96-image fixture, fixed12 guarded
physical swipes, toolbar setup, viewport, source fingerprints and stopped-image
oracle. It requires full active resource sampling and refuses all native frame/
gate, Chromium/stack traces or mixed traced/untraced flags. The original
`--physical-scroll-trace` keeps its edges-only pipeline. No runtime, engine,
shader, event timing, driver, refresh, memory-policy or default changes occur.

The actual runner's new tests verify active sampling without trace callbacks,
old trace/stack behavior, invalid combinations before client/device access,
correct native points and cleanup.85 focused repository tests pass. Five tests
exercise the exact offline actor reader: same-observation totals, PID reuse,
counter rollback, gaps and invalid clocks. Invalid CPU stays unknown; per-actor
peaks are never summed into group peaks. The complete frozen `npm test` also
passes, including existing actual-module sanitizer/fault tests; it is not a
whole Chromium/vendor sanitizer build. CLI check exits0 with its existing
optional cnpm/Node advisories.

Example invocation, from the repository with its image-capable Python runtime
and a sealed matching native/GPU/physical10s archive:

```sh
python3 chromium/tests/miniapp_rotation_trial.py \
  --serial <verified-Y07-serial> --archive <sealed-amr> --output <new-directory> \
  --device-profile y07 --gpu-actions --fixture-directory chromium/tests/fixtures \
  --capture-tool <matching-platform-capture-tool> \
  --performance-actions --performance-heavy --performance-layout native \
  --performance-rounds 1 --performance-duration 10 --performance-sampling full \
  --physical-scroll-untraced
```

### Repeated Device Result

The same sealed direct/GPU candidates run direct/GPU/GPU/direct/direct/GPU with
fresh test installations. All696 common runtime payloads stay byte-identical;
the candidate only adds the GPU module/marker. Both use Mali page composition;
"direct" names the CPU upper-plane visibility reader, not CPU page rendering.
All24 direction functionals,
72 complete contacts, scoped Mali, unchanged12-gesture cadence and final pixel
checks pass (reported maximum pixel error0). Each run contributes10..11 active
samples,65 total; their observed SwapPss is0. No Perfetto file or native frame/
gate trace metadata is produced. Native metric counters and CDP polling remain.

| Median of three per-run observations | Direct | GPU alpha |
| --- | ---: | ---: |
|Page decorative update FPS|18.177|18.076|
|Page update interval P95|101.1ms|101.2ms|
|KMS completed-commit FPS|33.505|36.082|
|KMS interval P95|66.411ms|33.887ms|
|Sampled active peak PSS+SwapPss|311.075MiB|318.003MiB|
|Sampled active median PSS+SwapPss|303.990MiB|310.952MiB|
|Browser-prefix CPU, one core=100%|178.91%|175.68%|

Weston per-actor CPU medians fall28.28% ->15.11%, while renderer medians rise
81.75% ->86.54%; per-actor attribution is not an isolated causal experiment.
Weston's individual observed PSS+SwapPss peak rises about34.36 ->40.32MiB.
These actor peaks cannot be added to reconstruct a group peak. All actor sets
remain stable in the measured windows; the new reader agrees with the existing
CPU calculation without relying on its negative-counter clamping.

The candidate improves software commit pacing, not measured page update FPS
or memory. Its observed active group peak grows2.23%, total CPU falls1.81%,
and page update FPS changes-0.56%; these small differences are not significance
or broad performance acceptance. Each memory observation takes450..488ms;
only10..11 snapshots cover a10s window, not continuous peaks. This observer can
perturb scheduling and is not ordinary browsing. Realized scroll ranges differ
(16816..19106px direct,17780..18171px GPU). This is not randomized, identical-
pixel work or a cold-start/whole-system resource comparison.

DOM timestamps can be rebased by admission, so this no-trace case deliberately
does **not** infer original physical input-to-KMS latency. KMS completion is not
optical refresh/tearing proof. The older traced source-DOWN measurement keeps
its own scope. No default/public promotion is made from this comparison.

### Reproducible Evidence And Next Action

Offline replay rereads actual samples, identities, ticks, fixture/collector
hashes, native counters, gesture streams and image checks. Its summary replays
byte-for-byte. Both original MiniApp/boot identities, taint0, crash counters,
configuration, camera format, PDM idle state, playback volume and WPE manifest
are preserved. No owned process/test app/forward remains; Y07 GPU suspends at
utilisation0. Orange is read-only/no-node, not a new GPU acceptance or KO trial.
The existing archives are reused without creating AMR/runtime staging copies.
Six suite-declared unused same-user host test executables are identity/usage
checked before pruning1,453,328 logical bytes; actual case helpers, raw evidence,
sources, SDK and rollback remain. Root reserve stays22GiB.

Evidence under `/srv/wpe-build/chromium-pen/diagnostics`:

- `gpu-alpha-untraced-plan-20261024-aw.json` binds six commands/source inputs.
- `gpu-alpha-untraced-summary-20261024-aw.json` and `-replay.json`, SHA256
  `f55a03e68ec4f4b68660efc0d7a1bbc604325dc4b4517e7bbd9ec12c0d934577`.
- `gpu-alpha-untraced-after-20261024-aw.json`, SHA256
  `81399f2073aab95d49c4047f3012e92608b7793d7aa62566724544fbbe787f0b`.
- `untraced-actor-metrics-20261024-aw.py` and its five-case test retain actual
  per-identity CPU, sampled memory and unknown-accounting rules.
- `gpu-alpha-untraced-tests-20261024-aw.log`, SHA256
  `4b54ba8c46548afe24c85d5ab48a14ba2a1dd29dd570df45989607a9736e443c`.
- `gpu-alpha-untraced-final-audit-20261024-aw.json`, SHA256
  `e3c5ad63f590d6be691d4d8237ccce2c01af70a5f79b2e69c4e90e54e2671de5`.
- `gpu-alpha-untraced-host-prune-20261024-aw.json`, SHA256
  `5f74ff911cf284e3206ad9d3fa864a22cc1edef73e4664c140fc1810b80f622e`.

Next reduce and independently quantify observer overhead before repeating a
promotion A/B; use the observed renderer cost to choose targeted profiling.
Do not repeat this expensive sampler unchanged as an ordinary-performance or
memory-saving proof, lower refresh, cache CLEAR or revive rejected finish-clock
experiments. The complete adaptation/public-security gates remain active.

## Bounded Native Resource Observer, 2026-10-24

Base `f09dd01` adds an explicit `--native-process-sampler` for the existing
untraced physical benchmark, not a production browser dependency or rendering
change. `pen_proc_resource_snapshot.c` replaces per-PID shell subprocesses with
one native proc read. The adapter keeps the legacy reader as default, verifies
bounded typed JSON/clock/core roles and never silently falls back after failure.
Before timing, native/legacy/native observations must match PID/birth/role sets,
ordered CPU ticks and prepared-page PSS+SwapPss within5%. These calibration
snapshots are not included in active resource results.

The C reader pins proc directories and verified runtime images, compares birth,
ticks, role and executable identity around its reads, and retains required/
optional memory counters without filling missing fields with zero. JSON excludes
raw command lines/URLs. It neither stops peers nor opens device nodes; reads
still take kernel locks and affect timing. A2s internal budget and3s external
observer-only deadline bound failures. `complete` means the **caller PID list**,
not an atomic/continuous whole-group census or proof that no new process appears.

### Actual Compatibility Failure And Repair

The first real Y07 run is rejected before timing/gestures because the new reader
cannot find a required renderer role. It cleans up normally; that failed receipt,
original source, binary and tests remain preserved. Pinned Chromium revision
`d3091a1912a6669eb7bf4afac17352c9c314b04d`,
`base/process/set_process_title.cc`, explicitly flattens arguments into one Linux
process-title string. The initial native parser only recognizes separated argv.

The actual C implementation first fails a flattened-title regression, then is
repaired to handle that format only after its verified executable-path prefix.
Normal argv remains supported. Duplicate type fields and mixed flattened/argv
formats still fail; the required browser/renderer/Weston test is not weakened.
The old source fails again when replayed with the final real-source regression.
No private argv dump or title mutation of a device peer is required for this
diagnosis. Real host processes and actual-source ASan/UBSan tests cover both
formats, identity/state changes, counter rollback, symlinks, clocks and FD cleanup.

### Corrected Actual Device Cases

After the repair, a fresh complete host suite passes and a new ARM64 probe is
built/ABI-checked. Two new Y07 cases use the unchanged current53 direct-reader
and GPU-alpha archives, respectively. Both have Mali page composition: they are
sampler validation cases, **not** repeated engine-performance A/B. All eight
direction functionals, scoped maps, source fingerprints, guarded gesture trains,
Home and observer cleanup pass. The helper matches the qualified build bytewise.

| Observation | Direct-reader case | GPU-alpha case |
| --- | ---: | ---: |
|Prepared-page legacy RPC|298.82ms|304.27ms|
|Mean native bookend RPC|135.45ms|136.94ms|
|Native/legacy RPC ratio|0.453|0.450|
|Active native sampling mean|181.65ms|194.14ms|
|Native active collection body mean|41.60ms|42.41ms|
|Active observations|15|15|

Both pass the predeclared component target: native bookends at most50% of the
intervening legacy call, with identity/tick/memory correctness gates unchanged.
Prepared-page ordering is native/legacy/native, not randomized or completely
idle-system work. Active native reads still have substantial overhead. The
collection-body clock excludes launches/transport; do not assign every remaining
millisecond to one cause or infer ordinary browser speed from these two cases.
The older450..488ms measurements have different instrumentation/order and are
not substituted for this same-case legacy calibration.

The replay reconstructs38 native wire snapshots from saved counter/identity
records, rechecks protocol/calibration and frame CPU-clock agreement, then
recomputes active memory summaries. It reproduces byte-for-byte; no new browser
memory reduction, page-FPS, original-input latency or default/public promotion
is claimed. Natural IME, sustained/physical media, other-SKU observer acceptance
and the complete adaptation remain separate.

### Bound Inputs And Cleanup

Under `/srv/wpe-build/chromium-pen/diagnostics`:

- `native-resource-title-red-20261024-ax/red-replay.json`, SHA256
  `332f19863f64219441c24a8740ae022443355dbd764e4470cd86d3f609453b78`.
- Qualified `native-resource-build-20261024-ax-b/proc-resources`, SHA256
  `97ff9a0d29784c6c44678ceb06c13e5ec12f8160271791c0b5fae08123b1a4dc`.
- `native-resource-tests-20261024-ax-b.log`, SHA256
  `0355d99bc1696d89e9535079bed914d3e2c98aa91c16941f813ba48605dfa096`.
- `native-resource-analysis-20261024-ax-b.json` and `-replay.json`, SHA256
  `e18c7168697f9f6a976d02d364b72e66624bb6b7d6eda4ce420d90a930938950`.
- `native-resource-after-20261024-ax-b.json`, SHA256
  `0c3b3a0fb9663ed537ed064502938358cd905472f1d7b5425d063dd0c669cfc9`.
- `native-resource-host-prune-20261024-ax-b.json`, SHA256
  `d779bc2bb46299fd06353d42f45909c2f4a1037f98e50d50d4da93ddae24b11c`.

Full `npm test` passes after the repair, not only the earlier rejected build;
this is not a sanitized full Chromium/vendor engine. CLI check retains its
existing optional cnpm/Node advisories. Both boots/MiniApp identities, taint,
crash counters, configuration, WPE manifest and stock source/volume state are
preserved. No owned browser/observer/test app/forward remains; Y07 GPU is
suspended/utilisation0. Orange is read-only/no-node; no KO/kernel change occurs.
The same sealed archives are reused with no new AMR/runtime staging copies.
Six verified-unused test binaries (1,453,328 logical bytes) and an unqualified
22,080-byte host prototype are removed; rejected/final proof, case helpers,
sources, SDK and rollback remain. Root reserve stays22GiB.
