# Source-Built RGA Browser Output Candidate

2026-10-23, based on `b7cdc26`. The full Chromium adaptation goal remains
active. This batch changes real cooperative-browser output, not just an
offscreen allocation probe. Ordinary/default packages remain unchanged.

## Implementation And Ownership

`chromium/platform/pen-rga-output.c` consumes the source-built Linux library
qualified in [the source receipt](CHROMIUM_RGA_SOURCE_STATUS.md). It does not
replace WPE's unrelated librga, change kernel modules or introduce Android code.

The explicitly selected backend retains both Weston buffer references before
core damage accumulation can drop them. It also duplicates the source DMA-BUF
and acquire fence. Only one full-size opaque, unscaled, linear, single-plane
ARGB/ABGR surface is eligible. Missing fences, unsupported geometry, additional
surfaces and unsupported IM2D capabilities use the existing GL compositor;
arrival is never treated as producer completion.

Fence completion uses the existing event-loop FD watch and bounded timeout.
After completion, synchronous IM2D copies/rotates into one of two persistent,
exported dumb buffers. The current scanout buffer is never written. Successful
copy releases the source references; successful blocking KMS replacement makes
the previous target available. These targets are not CPU mapped or modified.
Unknown copy/import/release completion quarantines resources until orderly
process teardown rather than returning potentially active storage to the client.

The four output transforms use an explicit Weston-to-IM2D rotation mapping.
Imports are cached only for the two stable targets and released before their
FDs close. Output re-enable recreates the validated library context.

## Selection And Delivery

Build the backend with `CHROMIUM_RGA_OUTPUT_CANDIDATE=<qualified candidate>`;
assemble with `--rga-output <same candidate> --wayland-sync-file`. Assembly
checks the actual compiler dependencies, candidate manifest, library and source
fingerprints. The supervisor supplies the selected root only to GPU Weston,
never Browser/Renderer or the CPU fallback. Inherited root overrides are cleared;
unmarked libraries and unsupported markers are rejected.

The runtime includes the exact source archive and original notices. License
headers retain their bytes under `.h.txt` names; development headers are not
packaged. The selection remains restricted to explicit 15-600 second GPU
diagnostic packages. Fine-grained GL-stage tracing is refused for this path
instead of reporting RGA timings as GL events. Ordinary KMS metrics still work.

## Host And Hardware Evidence

ASan/UBSan runs the production lease/copy code and the pinned Weston's actual
reference implementation. Cases cover dual-reference lifetime, pending fences,
source/explicit-resource destruction, four rotations, alias rejection, cached
target reuse, unsupported fallback and uncertain-work quarantine. Only IM2D
hardware and Wayland transport are mocked; eventfd tests do not claim to model
GPU execution. Runtime policy and actual supervisor tests cover source payloads,
marker/sync-file admission and process-local environment routing.

The fresh backend has SHA256
`e17fde2f822de042871206927ed9a0950678f43eafe030b8348edec623f41b2e`,
with 398 actual compiler dependencies. Runtime
`pen-m150-4070eafb34be-a6d2c672f376a135` contains 703 payloads; manifest SHA256
`b74dc22f3600daa69c91dc20c568aed02eb4c335d479e42a6dcc83749c3ab315`.
The unchanged current50 engine remains SHA256
`4070eafb34be5e6978e647232b375e8785d6b399dccf711e4750faf4ca5b5dbd`.

Y07 `7G12000010905426` passes four actual menu-driven directions, retained
marker/circle pixels, Mali/WebGL and scoped-library checks. Three untraced
20-second dense programmatic-scroll windows run in each of native portrait and
rotate90 landscape. Stopped image cells match their expected decoded pixels.
The logs prove actual RGA browser output, not only an enabled flag.

Candidate medians are 28.24/28.68 completed KMS frames per second, with
67.55/67.49ms interval P95 for portrait/landscape respectively. The 50ms tail
target remains unmet. This is not physical-input latency, physical-scanout,
long-run, media, IME or broad smoothness acceptance, and is not a default
promotion.

The matched control changes only `modules/pen-backend.so` among common payloads;
695 others are byte-identical. The candidate adds exactly seven selected
RGA/library/source/notice payloads. Engine, supervisor, MiniApp, fixture,
toolchain, settings, boot and host identity match. The actual three-round
medians are:

| Layout | GL KMS fps | RGA KMS fps | GL P95 | RGA P95 |
| --- | ---: | ---: | ---: | ---: |
| Portrait | 28.07 | 28.24 | 67.54ms | 67.55ms |
| Landscape | 28.89 | 28.68 | 67.50ms | 67.49ms |

The small differences do not establish a throughput/latency improvement. Both
pass the relative warm-screen nonregression checks, but fail the absolute 50ms
tail target; do not promote the experiment. The canonical log proves at least
3345 RGA browser frames across the four directions. End-of-window cumulative
RGA copy averages are approximately 3.17/3.41ms in the two performance layouts;
these are not isolated benchmark-window or physical-scanout measurements.

Matched analysis: `diagnostics/rga-output-comparison-20261023-l.json`, SHA256
`76a67383806ad0d80fdf66ec72f7877bacd0bdfb68497f7f80516358893febbd`.
Control hardware receipt SHA256:
`4f03fd5a8dda816ccdc78b7194cc6d4433b58f5c7be67858014249d40f42b475`.

Candidate hardware receipt under `/srv/wpe-build/chromium-pen/diagnostics/`:
`rga-output-y07-20261023-l/receipt.json`, SHA256
`1ee0621e6de9e5261342dd92583b35b2575b4c13e836a3da52d3a39a0dbcee2c`.
The sealed AMR SHA256 is
`2335e69f045245b5623e3dc3423ad2355ceef5baab5946146133b3f12dc96ba6`.
Candidate/control AMRs and portable receipts are retained under
`/home/ls-jl/dictpen/chromium-artifact-archives/rga-{output,control}-20261023-l/`.
Full `npm test` passes; `npm run check` exits zero with the existing optional
cnpm advisory. Module sanitizer coverage is not a whole-driver/kernel result.

## Cleanup And Remaining Work

The candidate actor returns through orderly registered Home, removes only its
fresh app8450/data/fixtures/forward, and preserves MiniApp273, boot, taint0 and
WPE8449. A follow-up read confirms sole MiniApp DRM ownership, suspended GPU and
zero RGA buffers/requests. Generated package trees are pruned only after exact
comparison with their preserved AMRs; source, SDK and rollback artifacts remain.
Independent final audit SHA256:
`39959f5561df28f8244a7c034e748a9956e98309800573fca2ad92666860026f`.
Stock WiFi/USB/camera modules remain; the no-modules receipt refers specifically
to GPU modules, not to an empty system module list.

Next investigate measured producer/main-thread/authority scheduling and shader
work. Removing an extra GL composition stage did not remove the tail. Do not
repeat rejected clock/NONBLOCK/repaint variants, relax synchronization or remove
the relative performance gates to declare this complete.

Orange is authorized for testing, but ADB currently lists only Y07. No Orange
result or KO admission follows from that authorization; no system kernel,
boot, DT or original module is changed. The remaining whole-browser, multi-SKU,
performance and public-release gates remain open.
