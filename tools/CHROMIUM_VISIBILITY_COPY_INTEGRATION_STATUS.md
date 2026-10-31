# Visibility Copy Reader Integration

## Default And Ownership

Base `f0b7494`, 2026-10-20. The real reader has an explicit `worker-v1`
experiment. **Default remains direct.** First and pooled landscape page-P95
comparisons fail admission; this is not a completed smoothness fix.

`pen-visibility-copy.c` owns one private cached DMA-BUF, capped at4MiB. An owned
64x64 self-test must match every RGBA word before primary copies qualify. Only
checked linear, offset-zero ARGB sources use it; other layouts stay direct.
The original complete ROI scan and exact authenticated opacity exception apply
without sampling. Source/target READ START/END, plane snapshots and completion-time
permission/scene validation remain. A fresh export/inode comparison additionally
rejects numeric FB_ID reuse. No cached visibility decision is reused.

Failure retires the worker before direct fallback; uncertain work retains its
buffers and denies input. Unconfirmed destruction fails the compositor rather
than recycling resources. The cache has a read lease and never targets scanout.
Source sync/copy wait remain synchronous on Weston's loop, not asynchronous
admission. Supervisor opt-in requires a sealed capability and actual GPU profile;
inherited overrides are removed. Browser/Renderer/services receive no copy-root
environment. The neutral worker has no Mali preload, inherited graphics FDs or
public socket; pidfd/sequence and bounded retirement remain mandatory.

MiniApp extraction drops ZIP execute bits. `BrowserVisibilityCopy.h` restores
only the declared helper after validating marker and regular non-writable files.
It rejects CPU-clean markers, symlinks/FIFOs, missing/unmarked payloads and
preserves bytes/library permissions. No new JSAPI method or shell launcher.

## Build And Artifacts

Build with `python3 scripts/build_chromium_copy_worker.py`, then add
`--visibility-copy <printed-candidate>` to normal cooperative/direct-MPP
`chromium/assemble_runtime.py` arguments. Omit it for the direct control.

Current artifacts below `/srv/wpe-build`:

- Worker: `chromium-pen/build/copy-worker-eb128fbb6331ab50`.
- Backend: `66b330b45f1b2519c63fd2598999e10ad9cf1ffe147242c88b4b3bcc3ae7c744`.
- JSAPI: `stage/jsapi-visibility-worker-20261020-a/libjsapi_browser.so`, SHA256
  `269ee328b6d2984724667656547664e44d08c39d9dfa77657e12cccaa5e5163d`.
- Direct/copy runtimes: `pen-m150-8577019d4709-41f889f5` /
  `pen-m150-8577019d4709-e150fd3e` under `chromium-pen/runtimes`.
- Dense AMRs: `miniapp-an4hyc0q` / `miniapp-ffd82ev4` under `chromium-pen/packages`.
  Ordinary copy: `miniapp-7dbsl5de`; CPU-off: `miniapp-s7b_jh2g`;
  native local-media/volume: `miniapp-zy0km4nd`.

Engine stays42 patches at the fixed revision. Direct/copy packages have the
same engine/backend/supervisor/JSAPI/source/settings; only the capability,
worker, RGA library and header-COPYING payload differ. Policy verifies hashes,
inputs and marker. Process scope, PSS/SwapPss/CPU and cleanup include the worker.
Default platform stage is source-matched; its predecessor `1fc5725c...` is
preserved in `rollback/platform-pre-visibility-worker-20261020-b`. Stage update
does not enable the separate runtime capability.

## Results And Nonadmission

`npm test` passes with974 frozen source/test inputs unchanged; `npm run check`
exits0 with the existing cnpm advisory. Actual-C ASan/UBSan covers allocation,
self-test/sync failures, leases/reentry, retirement, FD bounds and FB object
reuse. Production permission restoration and real-supervisor fixtures cover
GPU-only opt-in, neutral Browser environment, CPU retry, invalid markers and
shutdown. ARM64 ABI/static closure and no-test-support engine checks pass their
stated scope, not public security or hardware-driver failure acceptance.

Four independent GPU actors pass four directions, corner/multitouch checks,
progressing WebGL and stopped pixels. Each runs three20-second dense windows
per native/landscape layout:24 windows total. Reverse order was declared before
execution. All data remain, not just favorable repeats:

| Pooled six-window median | Direct | Copy |
| --- | ---: | ---: |
| Portrait content FPS |28.737|28.691|
| Portrait page P95 |50.80ms|50.80ms|
| Landscape content FPS |29.337|29.383|
| Landscape page P95 |34.60ms|42.35ms|

First landscape pair fails by44.38%; reverse pair passes, but pooled P95 is
still22.40% worse. **Not admitted.** Worker CPU ticks are zero during these
idle-input windows; no cause of the tail difference is established. KMS P95
stays about67.5ms. Similar FPS does not waive the gate. Private target allocation
is2,789,376 bytes; DMA-BUF memory may not all appear in PSS and is separately
reported, never counted as savings.

One matched10-second instrumented portrait train per configuration has12
complete contacts, no cancellation and exact display-ID/clock joins:

| Observation | Direct | Copy |
| --- | ---: | ---: |
| Admission-check median |14.79ms|8.16ms|
| Check P95 |17.17ms|11.48ms|
| First scroll-update generation to KMS P95 |202.40ms|124.69ms|
| Subsequent update to KMS P95 |180.86ms|134.20ms|

This is bounded input-path evidence, not optical/raw-interrupt latency or
untraced performance. The100ms target remains unmet. Unlinked/coalesced events
are unassigned. No refresh, JIT, isolation or engine-policy change.

Ordinary/no-CDP copy passes two launcher/menu/address Cancel/Done/power rounds
and nonbusy return; final session logs72 copies, zero failures/retiring. Text
is unchanged and terminals owned: not renewed natural Chinese/range/composition
acceptance. GPU-off compatibility passes four directions without copy activity;
not a CPU performance or CPU-clean-package renewal.

Native-only local High/B-frame H.264 and receive H.264/Opus/DataChannel pass
actual MPP DMA-BUF, scoped Mali, color and progressing frames. During RTC,
one unchanged AudioService/physical PCM FD accompanies GUI volume
`134,134 -> 109,109 -> 134,134`; input count stays5 while scene/effective gate
block/recover. No hardware capture/acoustic, all-rotation codec, HEVC or
sustained-media acceptance follows.

## Fixture Pitfalls And Cleanup

- Basic CPU/media actors need a host-reachable URL, unlike Y07 performance/IME
  device-loopback actors. Loopback with a host-only server produced a connection
  error, not a display bug. The GPU-only startup observer rejects CPU before
  device work. Correct CPU/media use owned LAN `192.168.100.110:18773`.
- Old4-second Baseline media is rejected before install. Use
  `generate_cpu_vpu_fixture.py` for the30-second High/B-frame blue-center/header
  source. Its generated manifest is retained. Failed/rejected attempts remain
  separately recorded, not relabeled as successful samples.
- Nine completed actors restore MiniApp273/birth89 as sole DRM master;
  primary54 is live,75/89/103 disabled, RGA requests/imports0, MPP summary empty,
  playback/PDM closed, taint0 and crash counter absent. No owned process,
  forward/test app remains; WPE, phone and user data are unchanged.
- Archive-identical expanded stages are pruned: about6.32GB logical bytes.
  AMRs, source, SDK, evidence and rollbacks remain; available disk about22GB.

Private receipts in `chromium-pen/diagnostics/`:

| Receipt | SHA256 |
| --- | --- |
| `visibility-pooled-comparison-20261020-b.json` | `32181751cbda3e85b831daa65d6f6c4abefdc21236c9cfa458eab72c32c7cc39` |
| `visibility-copy-input-comparison-20261020-b.json` | `5772779d86c582cfb845306e3645085d182751d3ee82da70c41e263961b6fb4e` |
| `visibility-worker-final-audit-20261020-b.json` | `0390f5548c8c8a6b19b2ea9d625ff3bb7883d1d331ca733aafe1abd952528e69` |

## Remaining Gates

Keep direct default. Investigate tail inconsistency and synchronous main-loop
work before changing scheduling/cache policy. Absolute pacing/input targets,
physical scanout, driver fault injection, second SKU, broader IME and full
adaptation remain open. Existing Mali rights/notices are unchanged. Pinned RGA
binary and official headers are not asserted to be a matched source build or
a new public-dependency approval. No KO is added or loaded.
