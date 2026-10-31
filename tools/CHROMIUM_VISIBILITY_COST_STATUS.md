# Visibility Scan Cost And Rejected Wide-Load Trial

## Scope

2026-10-20, following `dc6227d`. This batch measures the active-input visibility
cost found by the Y07 trusted-scroll trial. It does not change engine, Mali,
MPP, render fences, release/ACK, refresh, memory policy or foreground authority.
WPE and user data remain intact; the connected MI6 is not operated.

The only runtime payload changed by the measurement build is
`modules/pen-backend.so`. Chromium remains the42-patch ARM64
`8577019d4709...` engine. The baseline backend is
`cefafae030f2d7c89133384ecd4688ba91d7ba9487c63d49be80ca3c43936cd1`,
runtime `pen-m150-8577019d4709-71719a50`, physical diagnostic archive
`packages/miniapp-dvy01mxb/8001779591038450.1_0_0.amr`.

## Actual Production Instrumentation

`pen_visibility_read_profiled()` reuses the normal complete visibility routine.
Existing read APIs pass NULL, with no per-phase clocks or `getrusage()` calls.
The existing result structure is unchanged. The explicit input trace supplies
a private profile and accumulates seven non-overlapping cost buckets:

- Before/after plane snapshots.
- FB metadata/PRIME export and fresh GEM-reference cleanup.
- `mmap()` syscall, not demand faults later inside the scan.
- DMA-BUF READ START.
- Complete existing alpha scan, including the same reserved-region rules.
- DMA-BUF READ END.
- Unmapping and FD close.

Thread-only `getrusage()` deltas surround the scan. Failure is missing evidence,
not zero faults. A bad clock increments an error counter instead of wrapping
unsigned timings. It does not invent a fast sample. No mapping, FB_ID or
previous visibility result is cached, no pixels are skipped, and no gate is
bypassed. START/END pairing and failure decisions remain intact.

During a trace the native loop only updates bounded counters; one metadata
record and seven phase records are written **after** trace stop. They contain
no text, URL, input coordinates or pixel contents. Python binds them to the
exact gate trace, checks unique complete phases, clock/errors, sample/state
counts, fault coverage, max/total consistency and costs no greater than the
actual visibility durations. Older logs remain explicitly without this evidence.
Means/maxima cover the entire explicit trace, not just active KMS snapshots;
they are not P95 or independently additive stage percentiles.

Native ASan/UBSan covers the actual reader with mapped files/fake DRM,
normal-path no-sampling, sync/owner/layout/fault/clock failures and FD/GEM
cleanup. The actual seat serializes its new records and the real Python reader
consumes them in the host test; Weston/syscall boundaries are mocked there.
This is not a sanitized whole browser.

## Y07 Cost Evidence

`diagnostics/y07-visibility-profile-20261020-a/receipt.json` completes the
four-direction GPU/geometry/touch/cancel and eight advancing WebGL checks,
then orderly restores MiniApp. The trusted-scroll timing is native568x1130
only, twelve fixed swipes on owned local fixtures, not live-site/game testing.

118 profiled visibility checks are all clear, clock errors0. All118 thread
fault observations are valid, with0 observed minor and major faults.

| Phase | Mean | Maximum |
| --- | ---: | ---: |
| Two plane snapshots |0.240ms|0.427ms|
| FB/FD import and GEM cleanup |0.033ms|0.088ms|
| Mapping |0.261ms|3.058ms|
| CPU READ START |0.188ms|0.287ms|
| Complete alpha scan |13.490ms|18.656ms|
| CPU READ END |0.179ms|0.256ms|
| Unmap/close |0.246ms|1.299ms|

Total measured visibility is1729.462ms; scan is1591.875ms, about92%. Only
2.269ms remains outside the named buckets. Mapping reuse cannot reasonably be
treated as the main cure when map/close together average about0.51ms. Fault
counts do not prove the live mapping's page-table/cache attributes; the workload
is an actual DRM framebuffer, not ordinary anonymous RAM.

## Rejected LD1x4 Experiment

The baseline ELF already uses an eight-pixel NEON reduction. The explicit
experiment tests sixteen-pixel `LD1` four-register loads with independent OR
accumulators and bounded scalar tails, without sampling or changing alpha bits.
It first passes8496 actual-AArch64 guarded-memory bit-exact cases, including
unaligned starts, vector boundaries and individual alpha lanes. Those tests
prove values/bounds, **not** framebuffer throughput.

The two platform builds differ only in the scan selection. Compiling the
experiment source with selection off reproduces the baseline backend SHA256
exactly. The actual wide binary contains the intended `ld1 {v4.4s...v7.4s}`;
this is not an unverified compiler-flag claim.

| Single Instrumented Native Trial | Baseline | Wide |
| --- | ---: | ---: |
| Visibility checks |118|70|
| Scan mean |13.490ms|44.127ms|
| Scan maximum |18.656ms|55.518ms|
| Whole gate P95 |18.317ms|55.137ms|
| KMS frame-interval P95 |67.556ms|135.129ms|
| Decorative content updates/s |23.775|22.377|
| DOM move dispatch P95 |35.1ms|43.0ms|
| Stopped checked-image error |0|0|

Both actors complete their functional/cleanup gates, but wide scan is roughly
3.27 times slower per read and clearly unsuitable. Different callback counts
are not equivalent CPU work or a three-repeat promotion. This is a rejection,
not a claim that all GPU input lag is now fixed or that anonymous-RAM speed
predicts device-mapping speed.

The wide source branch/header/test and build option are **removed** from the
repository. No dormant tuning switch ships. Current platform inputs again
match the measured baseline exactly. A source snapshot and patch are retained
under private diagnostics, and an isolated replay from `dc6227d` verifies all45
saved source hashes. This source replay is not a new engine build.

`verify_platform_package()` refuses the rejected compiler define and known
backend SHA256 before external build commands or staging. Old immutable
artifacts remain inspectable. Actual repack refusal leaves package inventory
unchanged; removing a metadata flag alone does not admit the known bad ELF.
The failed backend is
`dcce6549ca8d439883f3d68b7dad129769d23ee328986233199cc6d323f658c6`.

Private replay/admission evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

- `visibility-wide-source-20261020-a.patch`, SHA256
  `28f2e13ba2966732652771db82cd5ad26afb6399c4c3a022394bdb582095b28f`.
- `visibility-wide-source-20261020-a.json` and matching source directory.
- `visibility-wide-quarantine-20261020-a.json`: source replay and actual
  packaging rejection, not just a string-search test.
- `pen-alpha-equivalence-20261020-a.json`: actual ARM guarded-memory result.
- `y07-visibility-{profile,wide}-20261020-a/receipt.json`: complete actors.

## Remaining Work

The measurement build is not a performance repair or a public-release
acceptance. Diagnose complete framebuffer read bandwidth and ways to stage or
schedule that work without weakening full coverage, fresh scene/permission
checks, CPU sync, plane snapshots or resource ownership. The PaintTree and
downstream presentation tails remain separate measured costs. Do not repeat
the rejected LD1x4 or old external-clock/release shortcuts as defaults.
The subsequent [private-copy experiment](CHROMIUM_VISIBILITY_TRANSFER_STATUS.md)
now validates full-word RGA transfer into a private system-dma32 buffer on Y07.
Static component costs improve, but transparent-hole authority, dynamic-source
sync and browser performance remain unaccepted; the original reader stays on.

Clock-failure tests above concern the visibility reader/profiler, not every
input authority clock. The separate unchecked `read_gate()`, gesture and
decoder paths are addressed by the subsequent
[input-clock batch](CHROMIUM_INPUT_CLOCK_STATUS.md), with actual seat/decoder
failure injection. That batch is not a visibility-performance repair.

Second-SKU, true physical scanout, complete CPU/GPU performance, capture/IME
capability and public security/license gates retain their own requirements.

## Profiler-Off Regression And Cleanup

The frozen host suite exits0 in286.59s; all908 enumerated source/test hashes
remain unchanged. It includes the actual native serializer→Python reader,
seven gate-parser and thirty runtime/distribution tests, plus existing native
ASan/UBSan. `npm run check` exits0 with its existing cnpm recommendation and
Node warnings. None is a whole-engine sanitizer or public-security pass.

The initial ordinary candidate (`y07-visibility-off-candidate-20261020-a`)
uses a differently serialized test-URL query; it remains exploratory. The
final `-b` package matches every packaged configuration byte and URL literally.
The recorded GPU preference origin differs (runtime-default versus explicit),
but both resolve to `auto`, with actual Mali verified. The new host-only
rejected-package guard changes its receipt hash, not target code. Complete AMR
member hashing allows only backend, runtime/ELF reports and corresponding
top-level checksum changes; probe/fixture/source/device and warm core-process
identities are checked before comparison.

Three untraced, full-sampled20-second native windows per build:

| Median (Peak Uses Maximum Sample) | Old Backend | Profile Capable, Off |
| --- | ---: | ---: |
| Content updates/s |28.737|28.729|
| Content interval P95 |50.800ms|50.700ms|
| KMS commits/s |29.006|28.872|
| KMS interval P95 |67.537ms|67.539ms|
| Stable PSS + SwapPss |312.293MiB|312.017MiB|
| Peak sampled PSS + SwapPss |334.981MiB|333.261MiB|

All relative5% regression gates pass; there are no visibility-profile records
in ordinary logs. Absolute50ms content/KMS tails remain unaccepted. This is
not a performance cure, physical scanout proof, cold-start, portrait/landscape
performance equivalence, CPU compatibility renewal or second-SKU acceptance.
All four layouts still complete their bounded functional/WebGL checks.

Private SHA256 index under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Artifact | SHA256 |
| --- | --- |
| `visibility-host-tests-20261020-a.json` | `cb2681eb6f6111aaf92d509979bc73aa13487f7a7f1f845725a8ed1ab16d0514` |
| `visibility-comparison-20261020-a.json` | `64d06ffc7c1dee07f09517488b27f6130a7e58fd9b49b7b1f69755410c7761d0` |
| `visibility-wide-quarantine-20261020-a.json` | `087c7c89aad4ce87ef6f66a8d55ca8e869d3d19a2f0df2ac3af0f8f4b37f5664` |
| `visibility-final-audit-20261020-a.json` | `69bf4467b16c62b3dd4b9ca88c9b2bd71bae3c486522e95135c60f2a311eb8ae` |
| `visibility-final-staging-cleanup-20261020-a.json` | `b64da3ae4872c4bfe88429373d338d2aa3c7970d0c58a758f5110aeb4505d28f` |

The final audit independently checks five actors, all owned transfer/app/data
paths and forwarding absent, MiniApp273/birth89 live as sole DRM master,
primary54 live and75/89/103 disabled, stock Mali preserved, no browser modules,
taint0, unchanged absent crash counter, ALSA capture closed, MIC OFF, empty MPP
sessions and unchanged Master134/134. Retained kernel error-pattern matches0.
The anonymous ARM test directory is also absent.

The old `9e75752b...` shared platform output is copied and hash-verified at
`rollback/platform-pre-visibility-profile-20261020` before refreshing the
shared stage to the measured baseline `cefafae0...`; no running pen library
is overwritten. Rejected `dcce6549...` is never the shared default.

Both verified cleanup receipts remove only3296 duplicate expanded runtime
files,2296478158 logical bytes, preserving all sealed AMRs, canonical runtimes,
source/SDK, rollback and failed/passing evidence. No unrelated project or
user-data cleanup occurs. WPE8449 is not replaced and no cloud time is used.
