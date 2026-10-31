# Input Authority At Visibility Completion

## Scope

Base: `b093cf6`. This fixes the input contract needed before changing the
expensive visibility read, without enabling RGA transfers in the browser.
MiniApp hole, Chromium engine, GPU/CPU profiles, refresh policy, keyboard
protocol, data schema and display geometry remain unchanged.

## Verified Failure And Repair

The actual seat fixture changes real private authority files while the pixel
reader is executing. The original implementation wrongly returns permission
in32 of34 scenarios; the two same-scene heartbeat controls pass. This is a
deterministic real-C failure, not an independent policy model. Weston, pixels
and the clock are test boundaries; it is not hardware fault injection.

The final implementation:

- Keeps the same owner,0600, regular-file, one-byte and no-symlink checks.
  Named FIFOs are opened nonblocking and rejected before reading.
- Rechecks permission, required scene, session, age, state, dimensions and
  exact active mask geometry after the full pixel read. A missing, expired,
  backwards, changed or unsupported scene cannot authorize queued delivery.
- Revokes delivered/pending contacts, replay and triple-tap quiet time when
  completion evidence changes. Held contacts must lift before fresh delivery.
- Keeps legitimate atomic heartbeat/permission-file replacement valid; a
  timestamp-only update is not a geometry change.
- Separates scene byte transport from validation and samples the checked clock
  after transport. The intermediate version rejected legitimate publication
  between its earlier clock sample and file read; three extra positive
  controls reproduced that defect before the final repair.
- Preserves the50ms clear dwell and starts it from completed observation.
  It does not omit alpha coverage, trust a cached FB_ID or add a worker/queue.

Current70 scenarios cover held input, pending admission, triple-tap quiet
state, malformed/replaced authority files, input/opacity-mask changes,
optional-scene appearance/disappearance, late publication and unsupported
initial state. Actual decoder/gesture/seat paths run under ASan/UBSan. The
legacy fallback-clock test still fails the decoder's sample, not an earlier
authority sample, after accounting for the added completion clocks.

This closes the long-read stale-evidence window, not an atomic lease over all
future device events. A later publisher can always change state after a final
check. The existing system-edge isolation remains necessary.

## Real-Hole Experiment And Transport

The ordinary Y07 test can explicitly run the unchanged private RGA probe
under an active, first-presented native hole, after actual GPU renderer/scope
checks and before keyboard editing:

```sh
python chromium/tests/ordinary_y07_ui_trial.py \
  --serial 7G12000010905426 --gpu-actions \
  --archive /absolute/path/8001779591038450.1_0_0.amr \
  --visibility-copy-probe /absolute/path/visibility-copy-probe-<fingerprint> \
  --output /absolute/path/new-private-result
```

Its source-scene decoder requires the current session and binary ABI, clear
state, measured geometry and valid rectangles. It records semantic stability
and a progressing publisher. A rejected copy is not counted as success and
does not enable any runtime path. The finite process must be observed stopped
before its files can be removed; observation timeout never restarts it.

An initial collector attempt failed because Y07 does not implement ADB
`exec-out`; it restored the framework and removed the test app. The corrected
collector uses checked shell RPC plus bounded hexadecimal `od` output, never
raw binary through a CR/LF-translating shell. Transport rejection and binary
record validation have explicit regressions. No device setting was changed.

## Evidence And Remaining Gates

The final frozen suite exits0 in288.35s with all918 enumerated source/test
hashes unchanged. `npm run check` exits0 with its existing cnpm recommendation.
The completed42-patch Chromium engine remains unchanged; the new native backend
and both AMRs pass AArch64/ABI/dependency checks. The intermediate67-case build,
its first transport failure and both original red controls remain separate
artifacts, not relabeled as final70-case/transport acceptance.

Y07 final build passes all four layouts, trusted corner taps, double-touch
failure replay, eight progressing WebGL observations and orderly Home exit.
Three same-config untraced20-second native dense-page windows pass the relative
5% regression gates against the retained same-device baseline:

| Metric | Before | After |
| --- | ---: | ---: |
| Content updates/s, median |28.7374|28.8324|
| Content interval P95 |50.8ms|50.7ms|
| KMS completions/s, median |28.9074|29.0007|
| KMS interval P95 |67.5308ms|67.5631ms|
| Stable PSS + SwapPss |311.497MiB|312.188MiB|
| Peak sampled PSS + SwapPss |334.071MiB|333.546MiB|

Only the backend and derived metadata/checksums differ in the sealed AMRs.
This is retained-baseline non-regression, not randomized interleaving or a
speedup claim; the absolute pacing tail still fails its target.

Three ordinary-package actors each complete two native menu/keyboard/power
rounds. Renderer status and scoped Mali mappings are checked. Request-specific
textarea display, remembered backend, owned Done/Cancel with unchanged address,
input restoration and non-busy launcher return pass. Native shutdown spans
0.727-0.947s. These are not new natural IME text/selection/composition results.

Their first native round also executes the same private copy probe under the
actual MiniApp hole and first-presented GPU browser, without CDP/capture lease
or deadline in the browser package. All18 owned patterns and36 source/target
primary comparisons pass; publisher timestamps advance, session and all mask
geometry remain equal around each experiment:

| Actor | Direct scan + CPU sync | Import + copy + cached scan + CPU sync |
| --- | ---: | ---: |
| B |9.048ms|3.415ms|
| C |9.088ms|3.427ms|
| D |8.906ms|3.464ms|

Each value averages twelve full-frame comparisons. The primary includes its
authenticated180x8 opacity hint, so full-frame `alpha_or=255` is expected;
the private probe does not grant input or substitute its OR for the production
masked scan. It compares every visible32-bit pixel word, including the hint.
This is real-hole component evidence, not dynamic-source fencing, browser FPS
or physical tearing acceptance. The browser still uses its original reader.

The independent final audit covers six actors, including the two explicitly
non-final attempts. MiniApp273/birth89 remains sole DRM master; primary54 is
live and75/89/103 off. No owned process, app/data, transfer, forward or module
residue remains. RGA buffers/requests and MPP sessions are zero; capture closed,
MIC OFF, Master134/134 unchanged, stock Mali preserved, taint0 and crash counter
absent. Retained kernel error-pattern matches0. Four archive-verified stages
remove3296 duplicate runtime files,2296508624 logical bytes. AMRs, canonical
runtimes, old/default rollback, intermediate source and evidence are retained.

The shared backend now matches the tested final SHA256
`1fc5725c3f3c8ce437f9ea06cf24c28a9c18de601e808be9d8b8ac21b3f7fc4a`.
No running pen library was overwritten; WPE8449 and all user data remain intact.

Private receipt index under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Receipt | SHA256 |
| --- | --- |
| `input-authority-fixtures-20261020-b.json` | `5956c6b7780708c681595ec0110385536732f397dd7cae888ee584073580f760` |
| `authority-host-tests-20261020-b.json` | `6d207f464afdd9cb9576f2fdcac6bb7509893b0b57de982f1006b9840031a780` |
| `authority-comparison-20261020-b.json` | `d00a482d7dc8a93d198ef885f80262cf24b9351e09d87172405d0ddc3473661b` |
| `y07-authority-hole-20261020-b/receipt.json` | `58159646c454b8402372bf17a1858838f675834f837e9afe02155c85e7fb4263` |
| `y07-authority-hole-20261020-c/receipt.json` | `acd7acf597f17638cf7e757f9132ee6d00cbc61a818e8366f50c348de37bb939` |
| `y07-authority-hole-20261020-d/receipt.json` | `3b4e741587a1056975702eb3e2bad0637b1a1f1c3b7923addeb7bfa49dcc2f2a` |
| `authority-final-audit-20261020-b.json` | `7cc9c77a5e2d6da422159fa3e01bd8564c4732c1d06208d9572f8ba66036c59c` |

The [static copy experiment](CHROMIUM_VISIBILITY_TRANSFER_STATUS.md) remains
only component evidence. Dynamic producer synchronization, transfer failure,
cache-pressure/lifetime, full browser performance, CPU and second-SKU testing,
and public security/dependency-license gates still apply. Input correctness
must not be traded for a faster copy. No full-adaptation claim follows.
