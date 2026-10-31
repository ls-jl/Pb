# Repeated Native MPP MediaSource Resource Evidence

The current-engine Y07 follow-up is below. Earlier first-SKU observations retain
their original source/artifact scope and are not promoted to later engines.

## Scope And Reproduction

This extends the adaptive MSE repair in
[CHROMIUM_MPP_MSE_STATUS.md](CHROMIUM_MPP_MSE_STATUS.md), without changing the
engine, decoder, memory policy, driver or user data. The immutable runtime is
`pen-m150-08419a184d04-aaf2028c` with the same direct MPP candidate.

The explicit `--mse-actions --mse-cycles 10` trial requires
`mse-seat.html?mse=1&cycles=10`. A mismatched URL/count/backend is rejected before
device mutation; existing 8450 data still stops the collector before installation.
The fixture is served from an allowlisted external directory, not packaged.
Its lifetime is bounded to 270 seconds, within the native session's 600s limit.

After the initial adaptive/EOS/replacement checks, each of ten additional cycles:

1. Creates a fresh MediaSource and incrementally appends the three representations.
2. Plays 720p, seeks into 360p, then back into 720p and verifies decoded frames.
3. Records live owned-process PSS, SwapPss, identities and GPU descriptors.
4. Detaches the media source, cancels epoch-bound callbacks, waits two seconds
   and samples the same resources again. This is not a whole browser restart.

The final cycle also sustains decoding before release. Browser, renderer,
Weston, supervisor and GPU identity must remain unchanged. The fixed warm-up
excludes only cycles 1 and 2. Released-phase growth is bounded to eight GPU FDs,
four named DMA-BUF FDs and 32MiB PSS+SwapPss relative to cycle 3. Checkpoint guards
stop the trial above 640MiB owned PSS+SwapPss or below 80MiB MemAvailable; they are
not continuous peak measurement or a new production policy.

## Accounting Correction

Attempt `direct-mpp-mse-cycles-20261015-a` has useful lifecycle/FD observations
but is **not DMA-BUF accounting acceptance**. Its original classifier misses
this kernel's `/dmabuf:` symlink targets and reports zero. Read-only inspection
of an existing stock MiniApp FD confirms the target plus real kernel `size`,
`count` and `exp_name` fdinfo. No stock descriptor is closed or modified.

The classifier now recognizes that naming alongside the existing names. A trial
must observe more DMA-BUF descriptors during playback than after release in
every cycle; all-zero or unknown accounting cannot pass. The final validator
rejects attempt a, whose raw receipt is preserved with a separate review.json.
It was not rewritten or silently relabeled. Attempt b is the authoritative run.

## Actual First-SKU Results

`direct-mpp-mse-cycles-20261015-b`, ARM64 X7, MiniApp continuously running:

- GPU PID 2875/birth 82936 is stable across all observations, as are the other
  core process identities. Native initialization occurs 35 times; all 26
  decoder-name events report PenMppVideoDecoder. No software fallback, native
  failure or GPU CHECK/restart is observed.
- Playing GPU FD counts range 156..161, with 53..58 named DMA-BUF descriptors.
  **Every released phase returns to 105 total FDs and six DMA-BUF FDs.** A live
  browser can retain buffers; six is not a claim that all allocations are freed.
- Released owned PSS+SwapPss after warm-up ranges 270336..280897KiB, without
  growth above the predetermined cycle-3 baseline. SwapPss is zero at all
  resource checkpoints. Maximum checkpoint PSS+SwapPss is 300503KiB and minimum
  checkpoint MemAvailable is 321956KiB; these are not continuous peaks/minima.
- Final decoder output reports 120/240/360. GPU composition and scoped Mali
  mappings pass; actual MPP library/device evidence remains present while playing.
- Ready 1.945s and orderly Home cleanup 0.935s are functional timings, not a
  startup/performance comparison. Plane 75, children, own modules, test app,
  fixture server and forwarding are cleaned up, with stock MiniApp restored.

Descriptor counts include duplicate handles and are not unique allocation or
GPU-memory byte counts. Process PSS excludes some driver allocations. This
bounded plateau is not proof against every leak, ten full Home cycles or
fifteen-minute uninterrupted playback. CPU/VPU, other SKU/directions and the
broader performance/public-release gates remain unaccepted.

## Tests, Artifact And Recovery

Full npm test passes, including real existing core/policy ASan/UBSan coverage,
fixture release/epoch/bounds checks, owned process identity, missing observations,
PID reuse, restarted renderer, unrecognized DMA accounting and growth-budget
rejection. Those host fixtures are not hardware or full Chromium ASan evidence.
No engine rebuild is claimed: the reused runtime retains its 22-patch/overlay,
85-ELF ABI/closure and native-launcher validation; no run.sh is introduced.

- AMR SHA256: `651b879732f3126415f489c80a4e8f283fa0a6b8285dd946493f636a460b1440`.
- Served fixture SHA256: `dc1f5bd04a22fdbe4bdf3e402472661e5ba9b2e16b26f041ba515f36528f9548`.
- `mpp-mse-cycles-recovery-20261015.json` records ordinary post-cleanup reboot,
  a new boot ID, stock MiniApp 1831/birth 1313, taint zero, unused plane 75 and
  no owned children/modules/app/forward. Pre-reboot process continuity does not
  extend across this reboot.
- `mpp-mse-cycles-stage-prune-20261015.json` hash-verifies two generated asset
  trees against the sealed AMR before removing 575068542 logical duplicate bytes.
  The AMR, canonical runtime, sources, fixtures and raw receipts remain intact.

Only app 8450 and reversible owned resources are used. WPE/default packages,
Cookies, tabs and other user data are unchanged. No live-site/cloud-game time.
The full adaptation objective remains active.

## Current Y07 Native Census, 2026-10-20

This batch changes diagnostics/tests only, not Chromium, MiniApp, memory policy,
Mali, MPP or their protocols. Target is Y07 `7G12000010905426`, AArch64
Linux5.10.160, native568x1210/direction180. Stock MiniApp273/birth89 stays running;
the existing Mali node is used without loading/unloading a kernel module.
WPE8449/data and the connected MI6 are not operated.

### Read-Only Native Observer

`tools/diagnostics/pen_proc_fd_snapshot.c` replaces shell enumeration only in
the new ten-cycle actor path. The original MIT tool is not packaged into the
browser runtime. It opens only proc directories/stat and resolves FD links;
it never opens a peer's target device, borrows/closes a peer FD, stops a peer,
changes clocks or changes the application's buffer ownership.

- Expected PID, kernel birth time, executable and live state are checked before
  and after every scan through a held proc directory.
- Every enumerated FD link must resolve; vanished/duplicate entries restart
  the whole scan, at most three attempts. Permission, identity, overflow and
  other errors do not become zero/partial counts.
- At most8192 entries,250ms internal budget and a3s owned-process timeout.
  Failure publishes no JSON result. Caller rejects missing/duplicate/incorrect
  fields, wrong owner, partial scans and unsupported versions.
- `complete=true` means the enumerated entries resolved, **not an atomic
  point-in-time snapshot**. Output explicitly says `atomic=false`. Named
  DMA-BUF descriptors are not unique objects, allocation bytes or all GPU memory.

The resource actor builds/ABI-checks/hash-verifies its own ARM64 probe. Both
regular decoder-node observations and full resource checkpoints use that same
native implementation; an actual-controller test forbids mixing the old shell
node probe into this path. Other legacy diagnostic callers are not relabeled.
The existing8-FD/4-named-DMA/32MiB plateau bounds, complete-census requirement,
fixed two-cycle warmup,640MiB PSS+SwapPss and80MiB MemAvailable guards remain.

Run `python3 chromium/tests/test_native_fd_snapshot.py` for the real source
under host ASan/UBSan and its CLI against live proc state. Coverage includes64
repeated live-peer scans/no observer FD growth, tricky process names, transient
churn, exhausted retries, permission/overflow errors, birth/executable changes,
stopped/exited peers, clock failure/deadline and no partial-result publication.
These are syscall-boundary controls, not vendor/whole-Chromium sanitizers.

### Actual Ten-Cycle Result

Frozen engine remains `be677e78310f92a063bb93b7d24b0bdb0a5880d099e46695d17b5627198605b6`;
runtime `pen-m150-be677e78310f-ce7fd6ac`, manifest
`5453b192b6c3b49b1c98f4d4bcc117259560d8841635aa6975e01d2581fc14fc`,
JSAPI `d143554fbc8e27b1d90f190be0f6af8e166c4dee20971b4906ca4b1e56523be2`.
Package `miniapp-y084dg9x` has AMR SHA256
`8c5760d701934f1b929006dcaa6152a3a2f870893a1300dee324a16ff78dd9b8`.
It is an explicit600s diagnostic/capture/CDP package, not an ordinary release.

Final d passes initial high/low/high/back, EOS/replacement and all ten repeated
720p/360p/720p/source-release cycles. Decoder is always PenMppVideoDecoder;
35 native initializations use DMA-BUF, with scoped Mali and no software fallback.
All five core PID/birth cohorts remain stable. Summary is independently
recomputed from the raw twenty full native resource checkpoints.

| Observation | Actual result |
| --- | --- |
| Playing GPU FDs / named DMA-BUF FDs |160–162 /54–56|
| Released GPU FDs / named DMA-BUF FDs |103–104 /4|
| Playing / released MPP-device FDs, every cycle |1 /0|
| Warm released FD / named-DMA growth |1 /0|
| Warm released PSS+SwapPss range |272149–278052KiB|
| Warm released memory growth over cycle3 |392KiB|
| Maximum checkpoint PSS+SwapPss / SwapPss |290152KiB /0|
| Minimum checkpoint MemAvailable |433492KiB|
| Twenty native scan durations, excluding exec/ADB |1.069–2.262ms; no retry needed|
| Presented-ready / orderly Home cleanup |1.510s /0.668s|

This is a bounded resource plateau, not a continuous memory peak, performance
comparison, all-allocation leak proof, adaptive-H264 pixel validation, fifteen-
minute media run, ordinary package, rotated/CPU/second-SKU or public acceptance.

### Failures, Reproduction And Evidence

Attempts a/b stop before installation on collector preflight bugs (RPC newline
comparison and missing PROJECT constant). They are not hardware trials. The
new test executes the actual preflight block to cover both. Trial c completes
only two resource cycles, then an old shell device-link check returns72. It is
retained failed/restored, never counted as ten-cycle success. Final d switches
that remaining observation to the same native reader without changing the
browser or weakening resource/decoder criteria.

Paths below are relative to `/srv/wpe-build/chromium-pen/`:

| Artifact | SHA256 |
| --- | --- |
| Failed `diagnostics/current-be-y07-mse-resources-20261020-c/receipt.json` | `5807072b1d0169bdc6354831f12d80475e414f604bb85d82f51fb30d4e0a7588` |
| Final `diagnostics/current-be-y07-mse-resources-20261020-d/receipt.json` | `97d985c65c20a6a7b47aeb91af91c9494dbe08eff9bdc62ea458e8015881ca8e` |
| Native probe source | `356545e473fc8c147e94ae1c3bef2f2bfb913a1693dd74425b8f5e66f8f45274` |
| Actual13544-byte ARM64 probe | `3f62699fcc76fb1f576b43583ffa8c5b149225791d6fa29f3108cd620710ac81` |
| Independent `diagnostics/native-fd-probe-rebuild-20261020-a/receipt.json` | `82fd078bac1954fc95d9b5bf5448475d61726844e234514201094e6f1016de91` |
| Frozen host-test `diagnostics/current-be-y07-native-fd-tests-20261020-b.json` | `9ae718df73a3fd6fff1fc823b07001cbeb3b89256b5ea197012046318b72f204` |
| Final cleanup `diagnostics/current-be-y07-native-fd-final-cleanup-20261020-a.json` | `de03e29a5cfa03e7aecea96951a10e95b260a25bb7ce17e0a86c4ba74ea03a33` |

An independent rebuild produces the actual ARM64 probe byte-for-byte with ABI
<=GLIBC2.36. Final frozen `npm test` passes with unchanged input hashes; log
SHA256 `5986de1dce6ac7e3eb3d6a8ad73c0aced0d775113e2577c36a8605d0320a3e10`.
An earlier full-suite run finishes but its source-stability check fails after
setup repairs; that record is not promoted as the final frozen pass.

Cleanup audit finds MiniApp unchanged/sole master, primary54 live,75/89/103
disabled, taint0, crash counter still absent, no matching kernel fault/warning,
MPP sessions empty, capture PCM closed and MIC OFF. Owned browser/probe/run
directories, app8450/data, debug forwarding and temporary HTTP listener are gone.
No kernel, system module, WPE data or permanent engine choice changes.
Archive-verified pruning removes two expanded runtime copies,574102876 logical
bytes, retaining the sealed AMR, canonical runtime, source, SDK and all evidence.
Cleanup receipt `diagnostics/current-be-y07-native-fd-prune-20261020-a.json`,
SHA256 `3c22d7e911e52847a9bd2c1df66ba161230deebc23279e50b214d27aec115ec4`.
