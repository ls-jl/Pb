# HEVC Display Order And Adaptive Playback

## Production Change

2026-10-19, private development candidate. Chromium's `low_delay` argument is
a latency preference, not proof that an HEVC stream contains no B pictures.
The direct adapter previously forwarded it to `MPP_DEC_SET_IMMEDIATE_OUT`.
In the pinned MPP HEVC parser, `fast_out` selects decode-order output instead
of the SPS/POC display-order path. See the actual pinned
[HEVC output implementation](https://github.com/rockchip-linux/mpp/blob/b29e4b798d28a5d0709bff87479d17f247645bc8/mpp/codec/dec/h265/h265d_parser.c#L1153).

The repair is in the project's single-source `chromium/media/pen_mpp.cc`:

- Remember the selected codec in the private opaque decoder object.
- Keep HEVC immediate-output disabled even when low latency is requested.
  The normal path already emits promptly when SPS declares zero reorder pictures.
- Preserve H264's existing control behavior and the ABI-v1 entry signatures.
- Keep four consumer leases, the separate24-buffer DPB, cache synchronization,
  format bounds, reset/EOS and asynchronous release ownership unchanged.

The production scheduler now treats HEVC as potentially reordered independently
of the hint. An accepted reorder tail without more input cannot cause a false
ten-second hardware timeout; idle polling backs off to33ms. Queued-input and
EOS/draining timeouts remain, and fresh work restores the2ms schedule. This is
not a frame-rate throttle or a runtime CPU fallback.

No Rockchip MPP/kernel source, firmware, GPU driver, WPE data, capture permission,
JIT, site isolation or memory-policy setting is changed. Kernel/GPU deployment
still requires the separate ABI and lifetime gates; no KO autoload is restored.

## Failure Evidence And Limits

The real adapter fault test first fails on the old implementation: a HEVC
low-latency request sends immediate-output1. With the repair it sends0; H264
still sends1/0 as requested. The same production adapter and scheduler run under
strict warnings and ASan/UBSan, including reset, error/unwind and lease cases.
These mocks verify actual API/control code, not silicon timing.

Initial Y07 adaptive trials remain failed private evidence:

- `hevc-mse-y07-20261019-a`: all six sampled pictures match independently
  decoded bytes, but the collector incorrectly selects only the final adaptive
  Initialize's log suffix for source-replacement progress.
- Trial b reaches the CPU distribution gate, whose old hardcoded feature map
  rejects legitimate native encoder/HEVC additions. It is repaired by using the
  canonical runtime policy and checking installed markers/libraries.
- Trial c observes one picture155ms ahead of the sampled media clock after a
  backward seek. Without constructor-clock bracketing this alone does not prove
  where the discrepancy arose; do not relabel it as a proven GPU fault.

The later same-X7 old-code control also passes all six snapshots and reports
no backward presented timestamps in that run. Therefore those snapshots do
**not** deterministically reproduce the old output-order defect. The API-level
failure and vendor implementation motivate this correctness repair; this batch
does not claim all intermittent visible stutter/flicker has been reproduced or
eliminated. Stronger per-output decoder-order A/B remains useful.

## Diagnostic Extensions

`generate_mse_fixture.py --codec hevc` produces synthetic Main8/level3.1,
1280x720 and640x360,30fps/12s fMP4s with B pictures. A neutral-gray ten-bit
header independently encodes each source frame number. The generator records
source/tool/command and media/HTML hashes; fixtures never enter runtime/AMR.

The existing MSE fixture accepts an explicit `codec=hevc`; H264 remains default.
It incrementally appends720p/360p/720p at0/12/24 seconds, seeks both ways,
finishes EOS, replaces the source and continues playback. HEVC adds a12s
pause/resume, longer than the native timeout boundary. Presented timestamps are
checked online within source/seek epochs; the small error sample is bounded.

Frame validation binds MP4 packet hashes, signed CTS and the independent
software-decoded presentation grid. NV12 headers must match byte-for-byte
within the existing two-level tolerance; observed checks so far have error0.
RGB-backed GPU frames validate barcode interiors without comparing undefined
alpha/chroma edges. Geometry, frame timestamp and independently encoded frame
number must agree; no white-area heuristic or relaxed clock tolerance is used.

Source replacement records a native-log offset and prefix hash. Only new
progress after that boundary may pass; adaptive Initialize calls do not reset
the accounting incorrectly, and real counter resets cannot manufacture progress.
Tests reject stale/truncated logs, a single counter and wrong codec/output.

Physical Start uses the measured control rectangle plus the selected SKU's
inset/rotation/crop, replacing the collector's fixed first-SKU tap. Device
admission remains explicit and verifies architecture/configuration/registration
and a fresh8450 data path before install. Kernel taint is sampled after admission
and after cleanup; a no-module-load trial must not change it.

## Device And Artifact Boundary

The user swapped Y07 out for X7 during this batch. Only verified AArch64
`MEB0400008900794`, `YoudaoDictionaryPen-794`,960x266/direction270 with touch
offset113 receives the subsequent tests. The MI6 phone is never operated.
X7's current5.10.160/#5 boot has `/dev/mpp_service` but **no `/dev/mali0`**.
It cannot certify Mali mode; runtime remains existing-device-only rather than
loading a differently built module based on uname. Its observed taint4096 is
reported verbatim, not described as taint0 or silently cleared.

The initial native-order-only repair on X7 (`hevc-poc-mse-meb-20261019-a`)
checks936 ordered presentations, six exact frame-number/pixel snapshots,
native MPP SHM output and continued120/240/360/480/600 replacement progress.
It exits normally and cleans Home in0.564s. This is preliminary evidence before
the separate reorder-tail scheduler update, not the final artifact acceptance.

The final scheduler engine is
`f816c9e05dc9ee35d1034054c55b463365b495272f3344a73a15181d80a12ce1`.
It replays37 patches and passes the11027-target no-Shell/test-support gate.
The native adapter is `build/direct-mpp-dcced9bc3a2a9a92/candidate`; matching
encoder is `build/mpp-encoder-da635d51e7208592/candidate`. Both are generated
from sealed sources, not patched into an installed runtime in place.

Final runtime roots under `/srv/wpe-build/chromium-pen/runtimes/`:

- CPU: `pen-cpu-m150-f816c9e05dc9-7f5cd275`.
- Private GPU: `pen-m150-f816c9e05dc9-2fdab8e9`.

## Final X7 Acceptance

`hevc-poc-mse-meb-20261019-b` passes on the final CPU artifact:939 ordered
presentation samples, zero backwards/invalid entries, and eight exact pictures
covering initial play,12s pause, resume,360p,720p, backward seek,EOS and source
replacement. All independent frame numbers agree; all NV12 byte errors are0.
The replacement reports120/240/360/480/600 decoded frames. Home cleanup0.536s.

`hevc-poc-rtc-meb-20261019-a` independently receives125 H265 decoded frames,
122 processor frames, correct changing pixel markers,628 Opus packets and
nonzero PCM energy. Eight DataChannel messages return to the native host.
Native SHM MPP output and the owned device FD are verified. The sender is alive
through Home and exits0 afterward; browser cleanup0.541s. Cold ordinary MP4,
fragmented MSE and12-frame WebCodecs also pass in that same final-artifact trial.
Main10 and HEVC encoding remain unsupported queries, not advertised features.

Both final receipts report restored=true, the test install/owned plane/children
and forwarding removed, no owned modules and taint unchanged `4096 -> 4096`. This is
not a clean-taint kernel claim. No capture, module loading or user-data import
occurs. Final GPU/second-SKU repaired-artifact, long-session, physical scanout
performance and public-release gates remain open. H264's immediate-output
selection is preserved, not certified for every reordered H264 profile here.

Private identities under `/srv/wpe-build/chromium-pen/`:

| Artifact | SHA256 |
| --- | --- |
| CPU runtime manifest | `c5f70ac4751ab6c4e57765ad75dede59823aaccad6c87efef92da7068332c094` |
| Private GPU runtime manifest | `0f4ac67479bab57cd6afc5153b28ecc089a06387f3a42e42b75dbde75e1ee7aa` |
| MSE AMR `packages/miniapp-iq91cp13/8001779591038450.1_0_0.amr` | `e8f9a9f8265dbbbb01987461dc8123aea3db1e71935f929b97ba4eef4cdf363c` |
| RTC AMR `packages/miniapp-59pk49e0/8001779591038450.1_0_0.amr` | `6c7979ebf01394b0c340fe5a2beb3a2f687775a9756ba74ce693cb26a59a44a2` |
| MSE `diagnostics/hevc-poc-mse-meb-20261019-b/receipt.json` | `17981898ab26758bc8fae45e012e15b9671cc757ad35ce7e47e1f72b7872f3d9` |
| RTC `diagnostics/hevc-poc-rtc-meb-20261019-a/receipt.json` | `e38132a162fea1a2595b0ec47550c13a9658be4be75ad1de960c7c6e96a384f6` |
| Full `npm test`, `logs/hevc-poc-npm-20261019-b.log` | `c954dbdb1ee3123331c0f7b11f99a939843fc121c06bd2d5fdf2dd90b60760d4` |

CPU/GPU runtime verification passes78/84 AArch64 ELFs, dependency closure and
GLIBC<=2.36/GLIBCXX<=3.4.29; no test target, Shell or WPE engine is packaged.
Repository tests include real isolated native ASan/UBSan checks, not whole
Chromium/vendor-driver sanitizer acceptance. Do not hand-edit manifests or
replace mapped libraries to reproduce these trials.
`npm run check` exits0 but retains the optional global `cnpm` recommendation
and Node HTTP-parser deprecation warnings; it is not a warning-free environment
check. No global package is installed to suppress them.

Generate with `generate_mse_fixture.py --codec hevc --output <fresh-dir>` and
use the CPU MSE AMR with `miniapp_session_trial.py --serial MEB0400008900794
--archive <amr> --output <new-private-dir> --rounds 1 --touch-actions
--media-actions local --mpp-actions --mse-actions --mse-codec hevc
--cpu-vpu-mse-actions --device-profile meb --require-orderly-stop
--media-fixture-directory <fresh-dir>`. The receipt URL binds the current private
LAN host; rebuild an AMR if that address changes. For real-time receive use the
separate RTC AMR and the [independent sender procedure](CHROMIUM_HEVC_RTC_STATUS.md).

## Cache And Outstanding Work

Before linking, expanded copies were compared against every runtime member of
retained, SHA-verified AMRs. Two private pruning receipts retain archive names,
hashes and complete copy counts: `diagnostics/hevc-poc-cache-prune-20261019.json`
and `hevc-poc-cache-prune-second-20261019.json`. Seven plus twelve exact copies
were removed (5107525253 logical bytes), restoring link headroom. Archives,
receipts, current baseline runtimes, SDK/source and all WPE rollback data remain.
The old unstripped e3 engine is additionally retained under `rollback/`.
The final `hevc-poc-package-copy-prune-20261019.json` compares and removes eight
more package expansions after retaining the complete AMRs/receipts and canonical
runtimes:1946654824 bytes. All three cleanup receipts total27 exact copies and
7054180077 logical bytes; no historical receipt is rewritten.

WebAudio-only remote silence is also documented upstream as
[Chromium issue40094084](https://issues.chromium.org/issues/40094084), matching
the independently retained local reproduction. No hidden media-element shim is
injected. Standard AV reception and standalone WebAudio remain separate claims.
Camera/encoder/driver, other directions/SKU, long-session/performance, license,
patent and sandbox gates remain; full adaptation is not complete.
