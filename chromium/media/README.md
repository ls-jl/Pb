# Direct MPP Adapter Candidate

This is the independently built core of the experimental Chromium MPP backend.
Private cooperative Pen Browser assembly can explicitly select it with
`--direct-mpp <candidate-directory>`. Default/older runtimes are unchanged; do not
remove the rollback path or declare public delivery from these tests.

## Source And License

The adapter is original project code under the root license. It calls only public APIs in
Rockchip MPP headers, not the disputed libv4l-rkmpp implementation. The upstream
API and buffer ownership documentation are in the
[official Rockchip repository](https://github.com/rockchip-linux/mpp).
`chromium/sources.json` pins the already-used MPP mirror to
`b29e4b798d28a5d0709bff87479d17f247645bc8`; its Apache-2.0 and MIT notices are
copied unchanged into the isolated candidate. No upstream update is implied.

## Build And Test

```sh
python3 chromium/tests/test_direct_mpp.py
JOBS=6 python3 chromium/build_direct_mpp.py
node scripts/verify_elf_abi.mjs <printed-candidate-directory> --closure
```

The host test uses the pinned source's actual public headers and injects MPP
faults into the real adapter under ASan/UBSan. The existing checkout under
`$CHROMIUM_PEN_ROOT/sources/mpp` is required; revision/cleanliness checks fail
rather than silently substituting host or system headers.

The builder takes the existing build lock and uses a content-addressed isolated
directory under `/srv/chromium-build/chromium-pen/build`. It builds MPP and the adapter
with the existing ARM64 toolchain, records source/configuration/compiler inputs,
actual compile-command hashes and output hashes. It neither updates shared
runtime staging nor builds/replaces an AMR. Missing/mismatched inputs fail.

## Ownership Contract

- Versioned C ABI with exact structure sizes; only `pen_mpp_*` symbols exported.
- The original `pen_mpp_create()` remains H.264. Additive ABI-v1
  `pen_mpp_create_codec(..., PEN_MPP_CODEC_HEVC_MAIN)` explicitly selects HEVC
  Main8; unavailable hardware/unknown codec returns null, never H.264 fallback.
  Both paths require progressive linear NV12. Interlaced, AFBC and10-bit output
  remain rejected. Geometry, stride, crop and allocation bounds are checked.
- Input is Annex-B, either complete access units or explicitly split chunks.
  Queue-full returns AGAIN; callers retain/retry that input. EOS is explicit.
- At most four consumer-held frame leases. Decoder DPB uses a separate,
  on-demand 24-buffer DRM group; it is not artificially limited to four buffers.
- Each lease retains its MppFrame, allocation group and decoder context. Releasing
  a duplicate FD alone is not enough. Callers must retain the lease through GPU
  import, copy and scanout completion; no fixed-delay release is allowed.
- Reset preserves an external group still referenced by MPP. Replacement retires
  the old group only after its last lease. Destroy does not revoke held frames.
- Decoder methods are sequenced off the UI thread. Frame release is thread-safe,
  but the final release can destroy the MPP context and join workers; Chromium
  must post that cleanup to its blocking decoder sequence, not the UI/Viz thread.
- Corrupt frames are dropped; unsupported layouts or hardware/API errors stop
  this decoder. They never publish a half-valid frame or false confirmation.

## Next Integration Gate

`pen_mpp_set_output_cacheable()` is an optional additive ABI-v1 entry. Existing
structures and entry points are unchanged; the default does not request cached
allocations. Set it before any accepted packet or allocation group, never during
reset/reuse. The C allocator bridge preserves MPP's documented high-bit flags
without storing an out-of-range C++ enum; enum sanitization remains enabled.
CPU consumers must pair DMA-BUF READ START/END and retain the frame lease while
copying. The experimental runtime marker only requests caching in CPU shared-
memory mode, never for GPU DMA-BUF output. Unsupported/missing API fails the
explicit request rather than pretending cached output was enabled.

The opt-in backend now uses M150 VideoDecoderPipeline/FrameResource conversion,
native timestamps and a destruction observer retaining the lease/library through
consumer release. NV12 uses two FD duplicates for its two color planes, not two
pixel allocations. MPP immediate-output configuration honors low-delay requests;
unsupported configuration fails initialization rather than ignoring the request.
First-SKU local H.264 and generated-track WebRTC pass in the scope documented in
`tools/CHROMIUM_DIRECT_MPP_BROWSER_STATUS.md`. The later first-SKU High-profile
B-frame pause/seek/EOS/reload checks and watchdog repair are recorded in
`tools/CHROMIUM_MPP_TRANSITIONS_STATUS.md`. Dynamic format/resolution changes,
MSE, CPU/VPU copy and the broader device/performance matrix still need separate
acceptance before default capability selection changes. Native probe success
alone does not satisfy those gates.

The later browser HEVC experiment requires explicit assembly `--mpp-hevc` in
addition to direct MPP. It preserves actual queried CPU/VPU profiles when only
graphics acceleration is disabled, rather than declaring codecs by command line.
See `tools/CHROMIUM_HEVC_BROWSER_STATUS.md` for CPU/Mali WebCodecs, MP4/MSE and
negative capability evidence; HEVC encoding and wider device coverage are separate.

Subsequent MSE and CPU shared-memory functional evidence is in
`tools/CHROMIUM_MPP_MSE_STATUS.md` and `tools/CHROMIUM_CPU_VPU_STATUS.md`;
these do not promote CPU/VPU performance or other-SKU capability defaults.

Current first-SKU results and exact artifact identities are recorded in
`tools/CHROMIUM_DIRECT_MPP_CORE_STATUS.md` at the repository root.
