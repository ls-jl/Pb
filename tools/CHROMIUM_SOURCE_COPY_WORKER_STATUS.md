# Source-Built Visibility Copy Worker

2026-10-23, based on `f4c8485`. This is an explicit source-bound input-copy
candidate, **not a default/performance/public promotion**. Direct visibility
remains ordinary default. GPU composition, the engine, DRM submission, refresh,
input authorization, keyboard and codec implementations are unchanged.

## Source And Build Boundary

The historical worker used an independently pinned but source-unidentified RGA
binary. `build_chromium_copy_worker.py --rga-source <qualified-candidate>` now
uses the [verified Linux source build](CHROMIUM_RGA_SOURCE_STATUS.md), its actual
headers and library. Invalid source inputs fail rather than falling back to
that legacy binary. No-argument legacy diagnostics remain a distinct historical
type, not newly approved source distribution.

`visibility_copy_worker_source_v1` binds445 source/header/SDK/tool/peer inputs,
two actual C compile commands, the underlying RGA build record, locked header,
library, source kit and original notices. `copy-v1`/`worker-v1` remain protocol/
capability identifiers, **not** a library-source attestation. Legacy/source
metadata, missing or modified notices/source/headers, extra payloads, mock ABI,
stale peers and linked candidates are rejected. The runtime includes the
source archive and all original Apache/permissive DRM notice materials.

The worker ELF is byte-identical to the prior5da5 worker; the selected library
is now the qualified1.9.3_[2] Linux build, not the old8935 binary. Its source
resides in a Rockchip Android SDK directory, but this is GNU/glibc Linux
userspace, not an Android kernel/NDK binary. No kernel/module is built or loaded.

| Material | SHA256 |
| --- | --- |
| Worker ELF | `5da5b5d834926822094a605c8284f570f22f89c441e5bd79f65b6fb5f9632068` |
| Source-built RGA ELF | `46b9128f91a936925716caa62890459a7d5aaa7ec9aafa9119cee3db5a3e778a` |
| Worker manifest | `66b3f956c489b21757b87b31e0c756d45619ec18e9436590824f1da345a222b0` |
| Runtime manifest | `80f3b0d1cd8b51a18a5513e90a05e4c03c6ca41f25b518a7d14854ea99c7a93e` |

Candidate: `/srv/wpe-build/chromium-pen/build/copy-worker-b6bd6ef672811cb8`.
Runtime: `pen-m150-4070eafb34be-c251f788e5fa88c2`. All696 common runtime
payloads match the admission-only control; exactly nine worker/library/marker/
source/notice files are added, for705 payloads. No new Ninja/engine build occurs.
The worker's separate SDK-link/firmware limits remain explicit; a source-bound
dependency is not whole-browser source/license/security acceptance.

## Actual Y07 Results

Only AArch64 Y07 `7G12000010905426`, stock5.10.160, built-in Mali and RGA1.2.25
is operated. WPE8449 and user data remain untouched; tests use owned8450.

Three native probe runs each pass18 full-word patterns across568x1210,
1210x568 and960x266:54 cases, exact copied ARGB, unchanged sources and no Mali
in the neutral worker. Pending-retirement checks retain pins until confirmed
exit, preserve the deadline and do not respawn. All RGA resources return to0.
In the nine **transparent native-size** observations, direct scan/sync is about
8.04-8.10ms; copy IPC2.24-2.28ms plus cached scan1.32-1.41ms. These private-buffer
measurements are not browser latency or physical-scanout evidence.

Source-copy and matched direct-control AMRs each pass the fixed twelve native
short swipes, no lost DOWN/UP/cancels, four-direction corner/multitouch/raster
geometry and advancing scoped Mali WebGL. One profiled10s native-portrait
dense-page window per configuration is recorded, source first, then control:

| Observation | Direct Control | Source Copy |
| --- | ---: | ---: |
| Page updates |17.69fps|18.07fps|
| Page interval P95 |101.1ms|101.4ms|
| KMS interval P95 |67.53ms|33.86ms|
| Main-context gate P95 |19.01ms|3.92ms|
| First generated scroll update to KMS P95 |233.81ms|150.69ms|
| Following generated scroll update to KMS P95 |207.85ms|152.64ms|
| DOM DOWN dispatch P95 |68.1ms|150.1ms|

Source trace contains113 successful copy results and no expired/changed
visibility samples. All twelve first-scroll display IDs join exact native
presentations; unlinked/coalesced later events remain unassigned. DOM dispatch,
input generation, KMS completion and physical response are different measures.
One window and better gate/KMS numbers do not override the >100ms first-update
target or establish general input-tail/non-regression. **No promotion.**

Phase-tree analysis observes first-update receive-to-draw P95 about85.08ms
direct versus30.45ms copy; submit-to-presentation remains about93.20ms in the
copy case. These nested/overlapping phases are not additive or shader/GPU
stall proof. Further work must address the measured remaining pipeline, not
blindly repeat rejected clock/NONBLOCK/worker-count experiments.

The worker is included in PSS sampling (about496-499KiB at the two candidate
edges). Its2789376-byte cached DMA-BUF is additional and may not all appear in
PSS. Edge snapshots are not peak/steady-state memory acceptance or savings.

The ordinary/no-CDP source-copy package also passes native per-document
camera/PDM consent, cross-origin removal/recreation, Stop, real control-center
revoke/reconsent without automatic resume, and Home: nine requests, orderly
exit0.833s. The worker has no Mali mappings; only GPU/Weston do. This is native
Y07 functional arbitration, not renewed full IME/media/performance acceptance.

## Evidence And Delivery

Paths below `/srv/wpe-build/chromium-pen/diagnostics/`:

- `source-copy-worker-y07-20261023-c/receipt.json`: native54-pattern evidence.
- `source-copy-physical-y07-20261023-c1/receipt.json` and its matched control.
- `source-copy-input-analysis-20261023-c1.json`, control counterpart and both
  `input-phases` reports: pinned trace processor, exact input/display/KMS joins.
- `source-copy-final-audit-20261023-c.json`, SHA256
  `257363617806473e4f26f385d27f090354fa860ed5896cf9b45c2a174e566594`.
- Ordinary receipt SHA256:
  `9ea7dfb57d57595e637d66db7085180fabbe5117033e72618fb8279e30589a18`.

Full `npm test` passes, including actual IPC/ownership ASan/UBSan and new source
policy rejection cases. Log SHA256:
`db82823c8f2ef05d7f866565b8526351e7a2c547e31a1044b5a97d97ea1f9b45`.
CLI check exits0 with the existing cnpm advisory. ABI/dependency/package checks
pass; original notices/source archive are reverified from the assembled runtime.
Preliminary Python/metadata fixture failures are retained in a/b logs and are
not hardware failures or qualified artifacts; final c is used throughout.

AMRs/receipts are archived in `chromium-artifact-archives/source-copy*-20261023-c`.
Only sealed-AMR-identical expansion is pruned (1809491128 logical bytes), then
390259878 bytes of temporary AMR duplicates are removed after home-archive
verification. Root free space remains about24GiB; source, SDK, evidence and
rollback remain. Independent live audit confirms unchanged boot/MiniApp273/birth89/taint0,
sole MiniApp DRM master, detached owned planes, suspended/zero GPU, RGA0 buffers/
requests, PDM closed/MIC OFF, restored camera/volume and no owned app/process/
directory/forward. Orange remains absent and unaccepted.

The public-archive gate still blocks this unpromoted experimental capability,
independently of Mali redistribution rights. No public/source/security flag is
manually flipped. Broader performance, CPU compatibility, multi-SKU, sustained,
driver-fault and complete browser adaptation gates remain open.
