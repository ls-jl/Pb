# Y07 Dense-Page Regression Evidence

## Boundaries And Fixed Inputs

2026-10-17, ARM64 Y07 `7G12000010905426`, native `568x1210/direction=180`.
The other connected landscape SKU `MEB0400008900794` receives read-only identity
checks only. WPE and user data are not targeted; every case uses a fresh app8450.
There is no live website, Douyin or paid cloud game.

The frozen complete-UI control is `ca254cf07da0...`; candidate is the unchanged
`9996b05a161c...` engine. Within each CPU/Mali pair, sealed AMRs match frontend,
JSAPI `a0e243d31a82...`, SDK, native helpers, libraries, drivers, media, memory
policy and fixture inputs. Only `pen_window_menus.cc` differs in the embedder.
The comparator rejects broader source exclusions or mismatched inputs.

This isolates the renderer-aware menu-pages change, not the whole migration
from `59f1002`/Content Shell. It neither establishes a ten-percent memory saving
nor replaces earlier first-SKU results. No production runtime is modified.

## Actual Workload And Measurement

The existing rotation actor now permits parameterized Y07 page workloads but
still rejects the first-SKU physical-scroll train. No hardcoded landscape
keyboard/touch action is reused. Real menu/72 restarts, native presentation,
corner touches and retained raster geometry still run through four directions;
timed workloads run only in native portrait and rotate90 landscape.

Each configuration has three warm 20-second windows per layout. The canonical
dense fixture creates 480 cards, 96 distinct PNGs, 480 decoded images, shadows
and transforms, then drives programmatic 30Hz scrolling. It is not a real
React/GitHub/Poki page or a physical-input latency measurement. All image decode
preparation finishes before timing. Network response bodies are not collected.

The new finite loopback allowlist serves only reviewed benchmark fixtures.
Default lifetime stays 600 seconds; explicit 1800 is host-tested for future
bounded soak work, not a claim a fifteen-minute device soak passed here.
The actor never changes swap, clocks, refresh rate or system cache policy.

During active windows it samples owned PSS/SwapPss/CPU and native KMS STATS,
checking stable core identities, sufficient interval-ring coverage and system
headroom. A group over 640MiB PSS+SwapPss or MemAvailable below 80MiB is a failed
protective stop, never a valid steady sample. No tracing or framebuffer lease
is held during timed windows. Source fingerprints and fixed order are written
before the first trial; failed samples cannot be selected away.

## Results

All four cases complete, 24 valid windows. Fixed order is CPU control,
CPU candidate, Mali candidate, Mali control, with ten seconds between cases.
This is not a fully interleaved or thermally controlled study. Three-window
medians are shown; peak is the largest sampled active/edge value.

| Path/Layout | Page FPS Control/Candidate | KMS FPS Control/Candidate | KMS P95 ms Control/Candidate | Stable PSS+SwapPss MiB Control/Candidate | Candidate Peak MiB |
| --- | --- | --- | --- | --- | --- |
| CPU portrait | 27.88 / 27.75 | 28.07 / 27.62 | 67.55 / 67.55 | 269.14 / 270.20 | 303.79 |
| CPU landscape | 27.32 / 27.35 | 27.16 / 27.13 | 50.70 / 50.72 | 275.89 / 276.43 | 305.81 |
| Mali portrait | 28.69 / 28.49 | 28.87 / 28.68 | 67.54 / 67.58 | 310.96 / 310.24 | 331.96 |
| Mali landscape | 29.14 / 29.24 | 29.35 / 29.37 | 67.54 / 67.53 | 306.58 / 305.42 | 326.90 |

Both same-path comparisons pass the five-percent limits for page/KMS rates,
page/KMS P95 and sampled stable/peak PSS+SwapPss, plus 27fps page/KMS floors.
CPU candidate group load is about 207%/228% of one core; Mali about 172%/162%.
These separate paths are not a controlled GPU-speedup experiment.

SwapPss stays zero. Minimum sampled system MemAvailable is 251.96MiB across the
matrix. Every case orderly exits through registered Home with storage callbacks
complete; there is no accepted renderer restart, forced stop or memory abort.
An independent read of all 24 retained PNGs reproduces all 294 image-cell
observations with maximum channel error zero. This is stopped-image coverage,
not every text pixel/intermediate frame or physical scanout continuity.

**Absolute pacing remains unresolved:** KMS P95 still approaches 68ms, rather
than the separate strict 50ms observation. This batch demonstrates no dense-page
regression from menu pages; it does not fix the underlying tail latency. Further
work must correlate current client production, frame-callback backpressure and
KMS scheduling, without repeating unsafe asynchronous-buffer reuse or lowering
refresh. Hardware input-to-photon, startup, real games and sustained resources
are still separate gates.

## Artifacts And Source Binding

Private package root `/srv/wpe-build/chromium-pen/packages`:

| Case | Package | AMR SHA256 |
| --- | --- | --- |
| CPU control | `miniapp-t289321_` | `3effe67e627d5ab0e8c0600cb288da39e5cabd1a42d3d4b78d467bf9eb64a4c9` |
| CPU candidate | `miniapp-io2lvdos` | `58d8ad8cb586228ba10827df23d251da1d1bbcebc70ae9cdfb3e0db72b75a9ce` |
| Mali candidate | `miniapp-9y6tvjjj` | `13b4b41d1906d1643f542098488face512db66c5528b0c70657aff51cb9c06f7` |
| Mali control | `miniapp-x06ximwv` | `1630de50498b62b9339fbb3cc2eb4a4497f43e81f2d49b05604c6a52b5171f92` |

Raw evidence: `y07-dense-{cpu,gpu}-{control,candidate}-20261017-a` under the
private log root. `y07-dense-plan-20261017.json` predates device runs;
`y07-dense-run-20261017.json` binds execution/receipt hashes. The CPU/Mali
`y07-dense-*-comparison-20261017-a.json` files recompute metrics from raw samples,
not saved summary fields. Baseline/candidate identities are never relabeled.

Measurement source is commit `788c48a`, frozen throughout all four cases. Its
read-only provenance snapshot is `diagnostics/dense-benchmark-788c48a`, checked
against every receipt's actual driver/fixture fingerprints. The later cleanup
follow-up only retains the owned HTTP directory when server closure fails and
refuses restoration; an actual-main mocked-ADB fault test covers this path.
The four successful receipts are not reassigned to that later source hash.

## Validation And Cleanup

Both `y07-dense-npm-20261017.log` and the cleanup follow-up's full
`y07-dense-cleanup-final-npm-20261017.log` pass, including native ASan/UBSan,
ABI/runtime/patch gates and actual-controller refusal tests. `npm run check`
returns 0 with the existing global-cnpm recommendation. No fully sanitized
Chromium rebuild is claimed; this diagnostic-only batch reuses verified engines.

`y07-dense-cleanup-pixels-20261017.json` verifies every owned fixture, transfer
directory, session IPC, forward, process, test installation and plane is gone.
MiniApp `3037/birth2040343` remains sole DRM master, crash counter 1 and taint 0;
volume remains 134/134, amplifier 0. Landscape MiniApp stays `1804/birth1289`.
Sixteen new staging trees are removed only after complete byte-for-byte AMR
validation: 2,193,866,040 logical bytes, not physical-filesystem savings.
Archives, canonical runtimes, raw evidence and rollback material remain.

This closes only the stated Y07 warm dense-page regression. Full migration,
absolute pacing, fifteen-minute soak, wider input/UI, ordinary-package parity,
security/license release gates and the overall adaptation goal remain open.
