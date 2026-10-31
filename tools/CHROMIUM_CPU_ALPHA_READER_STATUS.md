# CPU Alpha Reader Foundation, 2026-10-22

Historical component batch at `e107882`: the later explicit browser integration
and its **failed physical-scroll trial** are recorded in
[the integration report](CHROMIUM_CPU_ALPHA_INTEGRATION_STATUS.md).
Neither batch promotes the reader or replaces the default direct path.

This is an isolated component candidate, **not a browser performance repair or
default promotion**. Existing direct visibility and the optional RGA worker
remain unchanged. No engine, Weston backend, JSAPI, runtime or AMR is replaced.

## Motivation And Source

The earlier [physical input comparison](CHROMIUM_PHYSICAL_VISIBILITY_COMPARISON.md)
attributes about13.7ms per direct check to the full primary alpha scan, on the
Weston main context. The optional RGA worker shortens that context's segments,
but still fails broader pacing gates. Repeating its old failed promotion screen
or skipping visibility checks is not a solution.

The new `pen-alpha-worker.c` tests a CPU-only alternative: move the complete
read to an owned helper, without RGA, another full-screen destination or GPU
libraries. It shares the existing bounded SCM_RIGHTS transport helpers, not the
copy protocol's messages. A separate magic/version, strict sequence, geometry,
stride/offset/size bounds, one source FD and source READ START/END define the
experiment. The mapped source is read-only. Only covered/CLEAR and numeric scan
duration return; pixels, input authority and frame/DRM operations do not.

The worker verifies its actual parent and private socket peer, uses PDEATHSIG,
and closes inherited descriptors. Invalid/truncated metadata, FD count, source,
mapping or synchronization never produces a CLEAR acknowledgement. The future
caller must retain source ownership until reply or confirmed reader exit.
There is no production async-client or timeout-retirement integration yet.

`pen-alpha-scan.h` keeps the complete row reduction. The actual existing
`scan_alpha()` body is compiled into equivalence tests, not replaced by an
independent expected-value model.8192 deterministic cases cover differing ROI,
stride, offset, opacity region and alpha locations. Actual worker process IPC,
mapping, source integrity, sequence/truncation and failure cases execute under
ASan/UBSan. Only DMA sync is mocked for host memfd tests. The artificial-delay
parent-progress case is not a Weston event-loop or real-device timing claim.

## ARM64 Build And Owned-Buffer Test

`python3 scripts/build_chromium_alpha_reader.py` creates a new fingerprinted
directory and binds preprocessor inputs, compiler/linker, actual commands,
ELFs and original SDK libdrm copyright. It preserves the20GiB reserve and never
overwrites a prior output. Worker, diagnostic probe and SDK libdrm pass the
ARM64 `GLIBC<=2.36 / GLIBCXX<=3.4.29` checks. Only libc is DT_NEEDED by the worker.
This is not a complete SDK-link provenance or public-release approval.

Final bundle: `build/alpha-reader-410cf0e2a3ed83c9` under
`/srv/wpe-build/chromium-pen`.

| Artifact | SHA256 |
| --- | --- |
| Reader | `b9437a043910b9b3ef34770b23e070e948ec769a14219f93a8ad30d58442292d` |
| Probe | `84955f6279ecf054f5c87d08ac1a25538f461c6e3940dc32647bfe40a40cb2c9` |
| Manifest | `ce0208878506fe02af608b03e8d1d62331c903ef9803fc7bea5c35d0081b768a` |

Only measured AArch64 Y07 `7G12000010905426` is operated. The bounded probe
creates its own non-master dumb buffers and exported DMA-BUFs. No framebuffer
ID, plane, modeset, MiniApp pixel read, input, capture, browser install or user
data is involved. Each size gets three repetitions of transparent, last-pixel
opaque and reserved-last-pixel cases:36 jobs. Every source pixel is checked
unchanged after the reply; the integrity oracle is outside the timed interval.

| Own-buffer size | Scan median | Send-to-reply median | Parent2ms poll timeouts, nine jobs |
| --- | ---: | ---: | ---: |
|64x64|0.050ms|0.113ms|0|
|960x266|2.996ms|3.462ms|8|
|266x960|3.160ms|3.631ms|5|
|568x1210|8.052ms|9.071ms|18|

All jobs finish within the unchanged experimental200ms first/30ms steady
deadline. Readback of the actual reader executable/maps verifies libc and no
Mali/EGL/GLES/RGA mappings. These are wall timings, not isolated CPU times.
The parent's polling progress is **not** a production reactor measurement.
Own dumb buffers need not have the same cache/mapping characteristics as the
live MiniApp primary; do not compare this8ms to the earlier13.7ms as a speedup.

Receipt `diagnostics/alpha-reader-y07-20261022-a/receipt.json` SHA256:
`460d4afabb9ddce1b897c4a157f013eee11bb086a15a31c5361d6c9e74ea11e1`.
Raw36-row log SHA256:
`65d3d2e78a6da429440679370d892da19741c0981e13e5f88df1582dbd82fe08`.
Same MiniApp273/birth89/boot/taint0, unchanged module rows and DRM clients,
no new recognized kernel diagnostics, byte-identical before/after DRM state
and removed owned process/directory are checked. Final GPU is suspended/0.
There is no module, kernel, firmware, refresh, swap or driver change. Orange is
offline and receives no command; no cloud game or live-site time is consumed.

## Regression And Evidence Limits

Full `npm test` exits0 with `check_repo: all checks passed`; log
`logs/alpha-reader-host-tests-20261022-a.log` SHA256:
`450414e2e38dbb4bee45e039cb3644fd9acc7ad61432a244abc9ff2a96510f98`.
Thirteen recorded source/test inputs remain unchanged. Their receipt
`diagnostics/alpha-reader-source-inputs-20261022-a.json` SHA256 is
`d4b628ef3f03ca0c3cc761813e11ede4e9ae7078721f2b852bf228d30a153198`.
`npm run check` exits0 with its existing optional cnpm/Node advisories.

Independent audit `diagnostics/alpha-reader-final-audit-20261022-a.json`, SHA256
`f93476788c11ab2651a5d8a326722befa7ef063aa59fc526262f78a60d552fd0`,
rechecks all build inputs/outputs, actual collector,36 raw geometry/timing rows,
neutral-map record and byte-identical DRM state. Coverage and pixel integrity
are verified by the bound native probe; raw logs do not independently retain
each source pixel or copy the covered field from every reply. Do not fabricate
an independent per-pixel replay from the expected test mode.

No large engine/package cache is created. The two preliminary, never-deployed
probe builds are hash/inventory checked before removing424,972 bytes; their
manifests/logs are retained. Final sealed bundle, source, SDK, browser rollback
and raw evidence remain, with root above the20GiB reserve.

## Required Next Integration

Add a bounded one-job, neutral-environment posix_spawn client with pidfd-confirmed
retirement and absolute deadlines. Reuse the existing readiness-driven input
queue, but retain fresh before/after plane/object identity, scene, permission
generation and expiry checks. Uncertain completion must not release/reuse the
source. Explicit capability packaging must bind both endpoints; do not invent
an environment switch that silently skips authority or promotes this probe.

Then test actual dynamic MiniApp/control-center/keyboard ownership and real
browser latency/pacing on both SKUs, against a matched current direct control.
The old RGA landscape regression remains failed. Browser throughput, physical
scanout, input latency, source lifetime under live rendering, full performance,
remaining IME/media and public-release gates stay open.
