# Current50 GPU HEVC Adaptive Lifecycle

2026-10-23, based on `3cc801f`. This closes a bounded **native-portrait Y07
GPU HEVC MSE** scope, not the entire Chromium adaptation goal. No engine,
backend, driver, memory policy, clock, kernel or module changes occur.

## Fixed Artifact And Workload

The unchanged source-bound current50 engine is SHA256
`4070eafb34be5e6978e647232b375e8785d6b399dccf711e4750faf4ca5b5dbd`.
Runtime `pen-m150-4070eafb34be-a8d569b479bb79a4` retains direct input visibility,
scoped Mali composition, GPU tiles, official MPP and native supervisor, without
RGA-output/visibility/clock/repaint/CPU-tile experiments. No Ninja job runs.
The test uses the previous batch's696 identical runtime payloads; only MiniApp
diagnostic/fixture configuration differs from its ordinary package.

AMR SHA256:
`86d1518dc2f63d1756e57a16c4acd6051d5acbaa913f57a9115f61230f954ed9`.
It has a600-second owned lifetime, explicit diagnostics, configured touch and
retained-frame capture. These are development conditions, not ordinary-package
or public-security acceptance.

`generate_mse_fixture.py --codec hevc` produces independent1280x720/640x360,
30fps/12-second Main8 fMP4s with B pictures. Signed CTS/90000 timescale and
source/tool/command hashes are retained. Ten neutral-gray cells encode each
source frame number. The media and HTML stay outside the runtime/AMR.
Only the owned LAN fixture is contacted; no live site, microphone, camera or
paid cloud game is used.

## Acceptance Gap And Repair

The first P run passes the existing contract, but its order summary is sampled
before the ten resource cycles, and only eight initial decoded headers are
checked. It is retained as that narrower positive result, not upgraded.

The real reader now validates every observed HEVC presentation counter, rejects
missing/malformed counters, regression, backwards/invalid observations or error
examples, and preserves the final resource-loop order summary separately.
Every HEVC cycle and its final retained frame now use the existing independent
timestamp/frame-number barcode oracle. H264 phase behavior, source epochs,
seek boundaries and all resource/memory limits remain unchanged.

The actual helper tests cover late-cycle errors, counter resets, malformed
scalars, missing evidence and all ten/final pixel phases. Adapter/scheduler
ASan/UBSan and the complete repository suite pass. This does not change decoder
behavior or constitute whole-Chromium/vendor-library sanitizer coverage.

## Final Q Hardware Result

Only AArch64 Y07 `7G12000010905426` is operated, with the same stock boot,
MiniApp273/birth89 and taint0. The native GPU service actually uses
`PenMppVideoDecoder`, official MPP libraries, `/dev/mpp_service` and DMA-BUF;
35 HEVC initializations retain `output=dmabuf cacheable_requested=0`.
Scoped mapping checks reject Mali in Browser/Renderer/Zygote/services.

The actual playback covers720p ->360p ->720p, backward seek, EOS, source
replacement, a12-second pause/resume and ten further open/adapt/release cycles.

| Evidence | Observed result |
| --- | --- |
| Independent decoded-header checks |19, all BGRX frame numbers/timestamps agree|
| Presentation observations within source/seek epochs |2567, backwards0/invalid0|
| Resource cycles |10, same GPU and other core process identities|
| Released GPU FD range after fixed warm-up |107-107|
| Released named DMA-BUF FD range |4-4|
| Released group PSS+SwapPss range |275721-279105KiB|
| Sampled cycle group PSS+SwapPss peak |297497KiB|
| Minimum sampled cycle MemAvailable |495836KiB|
| Registered Home cleanup |0.750s, host_stop/143/orderly|

The original640MiB group/80MiB headroom, fixed third-cycle warm-up,8-FD/4-named-
DMA-BUF and32MiB released-growth limits stay unchanged. The fixed warm baseline
is the highest memory observation in this run, hence reported growth0; the
range is not zero allocated memory or indefinite leak freedom. Named FDs are
not unique allocations or complete driver accounting. This is functional
adaptive/resource acceptance, not continuous30fps, optical flicker, full color
quality, every-frame or matched performance acceptance.

## Evidence And Cleanup

All paths below are under `/srv/wpe-build/chromium-pen/`:

- P receipt: `diagnostics/hevc-current50-y07-gpu-20261023-p/receipt.json`, SHA256
  `a69ecc4a7327ac50a2d1faddb6049a6e20cf349342b2e0291f05dca8b2e8f0b8`.
- Final Q receipt: `diagnostics/hevc-current50-y07-gpu-20261023-q/receipt.json`, SHA256
  `d7949924eac045ddc449f99f05374171be84893c67091b376dc2963093919d8a`.
- Independent Q replay/live audit: `diagnostics/hevc-current50-final-audit-20261023-q.json`, SHA256
  `d91f3ba88128b45a58aa5934275962c178268e2105d2e926033f4f87fe2776fb`.
- Full test log: `logs/hevc-current50-host-tests-20261023-q.log`, SHA256
  `1fb7333bd061512bc3669826e46522924f6daf0e38b3561632ff24a1fc476a28`.

Replay recomputes all19 independent pixels, order counters, resource summary,
native decoder progress/output and actual scoped mappings, and hashes every
packaged payload. Nine reader source hashes remain unchanged across the saved
running-qualification snapshot and final audit. That snapshot was taken during
Q, not claimed as before-start/in-process source attestation.

Independent live checks find only MiniApp holding DRM master, detached owned
planes, suspended GPU/utilisation0, zero RGA requests/buffers, closed PDM/MIC OFF,
no owned processes/app8450/temporary directories/forwards. WPE8449, all user data
and original modules remain untouched. AMR/portable receipts are archived;
AMR-identical expanded staging removes602234828 duplicate logical bytes.

The actual public-archive hook still returns1 for the unpromoted scoped,
platform/input, full-source/license and sandbox release declarations. These
development results are not a permanent ban on licensed GPU redistribution or
permission to toggle acceptance flags. Four-direction HEVC, Orange, current
MP4/WebCodecs/RTP interoperability, sustained/physical performance, full IME and
all remaining source/security/public gates stay open. Main10 or HEVC encoding
is not added or newly certified here; the complete goal remains active. The
separate follow-up below records new measured four-direction evidence; it does
not retroactively turn the native Q run into a rotation matrix.

## Four Directions And Two Scanout Representations

The follow-up adds explicit `--hevc-mse-actions` to the existing native-menu
rotation actor, not a second display/rotation implementation. It uses the same
unchanged engine/runtime/JSAPI with a new diagnostic fixture URL. Only the five
fixed rotation/MSE files are served; unrelated files and source manifests remain
404. The isolated-GPU preflight rejects combined or CPU workloads before ADB.

Each direction runs the existing adaptive/B-picture/pause/seek/EOS/replacement
case, then explicitly plays and pauses **both**640x360 and1280x720. Independent
decoded timestamps/barcodes select the exact expected source frame. Three-by-
three patches in all ten retained DRM barcode cells must match it, with correct
letterboxing and framebuffer dimensions. Neither a nearby frame nor a white-
area heuristic can pass. Unit tests include independent known coordinates,
wrong/stale frames, stretch/crop positions, dimensions, letterboxes and allowlists.

The initial R run passed with one captured frame per direction, but all four
snapshots were360p. Its original receipt remains at
`diagnostics/hevc-mse-four-y07-20261023-r/receipt.json`, SHA256
`249620832e7b362dff7feb5e633af82237dd940c54d6c3c22cf3df8f51bc890b`.
It is not relabeled as720p DRM evidence. Final S explicitly checks both:

| Relative mode | Panel / viewport | Absolute rotation |360p/720p frame IDs|Order observations|
| --- | --- | ---: | --- | ---: |
| native |568x1210 /568x1130|180|45 /45|781|
| rotate90 |1210x568 /1210x524|270|47 /47|740|
| rotate180 |568x1210 /568x1130|0|47 /46|744|
| rotate270 |1210x568 /1210x524|90|46 /47|741|

All four cases have zero observed backwards/invalid timestamps,40 independent
decoded-header checks and eight matching retained-frame barcodes. Frame IDs are
per representation; their independently verified MSE offsets are12/24 seconds.
Actual HEVC MPP DMA-BUF output and scoped Mali pass in every mode. Returning to
the original geometry fixture releases the decoder's MPP FD to0 without a GPU
process restart, before the next native72 rotation restart.

The final registered-Home exit is host_stop/143/orderly after return to the
geometry page and a final idle-native restart; it is not an active-HEVC Home or
physical-key test. The actor records eleven exact helper source files **before
installation**, rechecks them and all six fixture hashes after testing, and
retains the snapshots. There is no engine, driver, clock, memory or kernel change.

Final S receipt: `diagnostics/hevc-mse-four-y07-20261023-s/receipt.json`, SHA256
`8ebb90678032723174ae4ce236fd422212d92f4348fb4af2828641e514719a29`.
AMR SHA256:
`6e296aa09e08be34436501d3c09facb94bfa515355b7d47f6cec19c1ed799f10`.
Independent replay/live audit: `diagnostics/hevc-mse-four-final-audit-20261023-s.json`, SHA256
`7f66536de9c8715265a5c2c4739c7bd4fc5f9e584623e00a378c785ef502e9a2`.
It rechecks all40 decoded headers/eight PNGs, replacement boundaries and native
logs joined to each unique GPU owner, actual scope maps, all696 packaged payloads,
current platform inputs, snapshots and fixture hashes. Its first host invocation
lacked PIL; the project venv performs the successful replay, not a device rerun.

Full `npm test` passes; final log SHA256:
`00b27abe6e1a414418a19f1e2179079d783abab6c4a7499f271f909191a1b244`.
Independent cleanup preserves the stock MiniApp/boot/taint0, sole MiniApp DRM
master, detached owned planes, idle GPU/RGA and no owned process/app/forward or
two temporary device directories. AMRs, raw evidence and source snapshots stay;
602234828 bytes of AMR-identical expanded staging are pruned. Orange is absent.

This closes only the stated Y07 GPU HEVC adaptive/retained-pixel rotation scope.
It is not optical scanning/tearing, continuous30fps, full color quality, every
frame, all codec APIs/transports, another SKU, complete IME or public approval.
