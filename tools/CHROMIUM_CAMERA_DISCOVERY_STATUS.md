# Native V4L2 Camera Discovery

## Scope

2026-10-19. This batch repairs native Chromium **camera discovery**, following
the measured MPLANE/stepwise ISP metadata in
[CHROMIUM_MEDIA_DISCOVERY_STATUS.md](CHROMIUM_MEDIA_DISCOVERY_STATUS.md).
It does not enable a camera stream, change ordinary capture admission, replace
the ISP driver, or establish browser camera/WebRTC/encoding acceptance.
The full adaptation goal remains active.

The only maintained engine delta is
`chromium/patches/0280-native-v4l2-camera-discovery.patch`. Its production helper
is `media/capture/video/linux/v4l2_capture_capabilities.h` in the patched fixed
Chromium tree. No second source mirror, vendor libv4l2 plugin or camera-project
hardcoded video-node default is introduced.

## Discovery Changes

- Node-specific `device_caps` takes precedence when DEVICE_CAPS is set. This
  admits a genuine MPLANE capture node even when the ISP's aggregate flags also
  describe a different output node. Output, M2M, statistics-only and
  non-streaming endpoints remain excluded.
- Native `LINUX_V4L2_MULTI_PLANE=14` is appended, without renumbering persisted
  values. Descriptor strings, Mojo enum/traits, factory dispatch and metrics
  metadata distinguish MPLANE from SPLANE instead of mislabeling the queue.
- Both format enumeration passes and G_FMT use the selected queue type. Driver
  strings are bounded. Existing SPLANE support is retained; a dual-queue device
  falls back to MPLANE if its SPLANE queue has no usable browser format.
- Discrete, stepwise and continuous image sizes are handled. Candidates include
  verified current format, range endpoints and bounded common dimensions, each
  aligned to the advertised grid and deduplicated. Invalid/reversed/zero-step
  ranges do not produce invented fallback formats.
- The backend admits dimensions up to8192 on each axis and16Mi pixels in total,
  to bound potential raw-frame allocations on the low-memory target. This is an
  implementation admission limit, not a claim about physical sensor limits.
- Discrete frame intervals remain supported. For continuous/stepwise intervals,
  only the guaranteed minimum-interval endpoint is exposed, not an invented
  intermediate rational step. Invalid/unreported timing stays unknown0fps,
  following the existing upstream unknown-rate contract, not a fabricated30fps.
- NV12M and YUV420M map to NV12/I420 with two/three **memory** planes. An MPLANE
  queue is not assumed to mean NV12 necessarily has two separate allocations.
- Metadata ioctls have a4096-call total budget, per-loop bounds and at most four
  EINTR attempts. At most64 candidate nodes are probed. Opens are read-only,
  nonblocking and close-on-exec; no S_FMT, controls, REQBUFS, mmap or STREAMON
  operation belongs to this factory's discovery path.

## Tests And Commands

`chromium/tests/test_v4l2_camera_capabilities.py` extracts the actual production
header from the patch with `git apply`, rather than testing a handwritten
lookalike. Host ASan/UBSan covers capability precedence and exclusions,
discrete/ranged dimensions, step alignment, current dimensions, duplicates,
zero/reversed/UINT_MAX ranges and exact fractional interval validation.

The separate ARM64 target
`media/capture/video/linux:pen_camera_discovery_tests` instantiates the real
factory over a fake V4L2 syscall boundary. It checks read-only flags, balanced
FDs, no pixel mapping/writes, SPLANE compatibility, MPLANE node caps over
aggregate output, malformed/unknown formats and bounded interrupts/repetition.
It is `testonly`; the Pen Browser dependency gate must still reject test
libraries from the production binary.

```sh
python3 chromium/tests/test_v4l2_camera_capabilities.py
CHROMIUM_ENGINE=pen_browser CHROMIUM_CAPTURE_TESTS=1 JOBS=6 \
  bash scripts/build_chromium_pen.sh
```

The diagnostic executable also has an explicit `--query-device=/dev/videoN`
test mode (`--gtest_filter=CameraMetadataHardware.ReadOnly`) using the real
V4L2 implementation and an isolated one-device provider. It prints bounded
metadata, never pixels. Select the actual pen/node from verified metadata;
do not run it on an Android phone or treat this test mode as a camera backend.
No diagnostic binary or test page enters the AMR.

## Actual MEB Verification

The final ARM64 build and production dependency gate pass. On the independently
identified MEB pen, the real factory executable passes all six syscall-boundary
tests, then its explicit hardware case queries only `/dev/video30`:

- API is correctly reported as `V4L2 MPLANE`, not SPLANE.
- Sixteen unique logical format/dimension combinations are returned: NV12 and
  Chromium RGB24, with sizes including320x240,640x480,960x720,1280x720,
  1920x1080,2560x1440 and2592x1944, plus the advertised32x32 minimum.
- Frame rates remain0/unknown because this node does not enumerate usable
  interval metadata. This query does not measure or claim a capture FPS.
- Current960x720/NV12/one-memory-plane format is byte-identical before/after
  firmware G_FMT queries. No S_FMT, pixel mapping or capture start is performed.
- MiniApp2752/birth5863221, CaptureFrame2729/birth10329170 and rkaiq424/birth221
  remain unchanged. Both capture PCMs stay closed; crash count and taint remain0.
- The temporary executable, ICU data and its three neutral dependency libraries
  are removed. No app is installed, WPE/profile data is untouched, no plane or
  forwarding is created, and the connected Xiaomi6 phone is not operated on.

The first device attempt failed in TestSuite initialization because the isolated
test directory lacked ICU data, before any factory test or hardware query ran.
The failure receipt remains failed. The second attempt uses the exact existing
runtime's verified ICU resource; no test or ICU check was disabled. A diagnostic
link-only gfx printer dependency was avoided by checking scalar dimensions,
rather than adding more test libraries to production.

Private evidence lives under `/srv/wpe-build/chromium-pen/`:

- `diagnostics/camera-discovery-native-icu-20261019/receipt.json`, SHA256
  `e5b69acb92e3b1ecfd747f070436460f7fdef380e9f3b6154740395502d81566`.
- `factory-unit.txt`, `factory-hardware.txt`, `format-before.txt` and
  `format-after.txt` in the same directory.
- Failed first receipt: `diagnostics/camera-discovery-native-20261019/receipt.json`.
- Diagnostic collector: `diagnostics/run_camera_discovery_20261019.py`, SHA256
  `c86d7ff48ae802ae0565dc32f7aeabe1a337dc022dcc93e8d884f0b18483a108`.
- Native executable SHA256:
  `c0e509b3a8afa9780ce28ee07d54210e3194052f59b4338fe5873aebbb574170`.
- Source patch SHA256:
  `5a1f6575235a7c0d842ccfd0d1c2976fa35eb61ee02de30ce222dec8fc1eea8e`.
- Rebuilt unstripped engine SHA256:
  `996d267fb1607d5209382dbe179c3b73fc21369a9d22560877ffa0b2e233d224`.
- Full `npm test` log: `logs/camera-discovery-npm-fixed-20261019.log`, SHA256
  `c8540a457fbb2eb77f29e466c6c62e5a510d4742b140fe404cacecf514d187ec`.

The six-job/one-link local build,30-patch replay,11026-target production
dependency gate, host helper ASan/UBSan, `npm test` and `npm run check` pass.
The diagnostic plus selected libraries pass ARM64 ABI/closure validation;
the rebuilt engine separately passes the ABI ceiling check. These are not a
sanitized whole-Chromium build, a new AMR/runtime delivery, or camera-stream
acceptance. A new package will need normal runtime/manifest verification and
device regression; current WPE and earlier rollback AMRs are preserved.

## Next Streaming Batch

Update: [CHROMIUM_CAMERA_STREAM_STATUS.md](CHROMIUM_CAMERA_STREAM_STATUS.md)
records the subsequent native delegate, fault tests and actual short ISP frame
runs. The discovery evidence above remains historical; it is not itself a
camera-stream claim. The following was the streaming implementation boundary.

The `V4L2CaptureDelegate` needed native MPLANE streaming. Do not
remove the browser-side camera denial merely because discovery succeeds.
Required work includes:

1. Select the effective queue consistently for S/G_FMT, stream parameters,
   REQBUFS, QUERYBUF, DQBUF/QBUF and STREAMON/OFF. Validate returned dimensions,
   memory-plane count, stride, offsets and lengths before touching pixels.
2. Preserve correctly bounded mappings, partial-setup cleanup and stop/close
   ownership. A kernel error cannot authorize reading a stale/out-of-bounds
   frame or unmapping a live capture buffer without stopping/closing it.
3. Respect NV12 one-allocation versus NV12M/YUV420M multi-allocation layouts;
   repack only padded/separate input, retain the tight-packed fast path, and
   validate malformed DQBUF indexes/payloads before indexing the pool.
4. Do not blindly reset shared ISP controls or interrupt the firmware's
   CaptureFrame/rkaiq services. Any changed output format needs explicit
   ownership/restoration and before/after evidence.
5. Extend origin/document/foreground capture ownership, native camera Stop UI,
   selection and revocation. Then verify actual browser frames, local
   MediaRecorder/WebRTC sending and release, not just this discovery binary.

The kernel reference remains
`/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0`;
`/home/ls-jl/dictpen/miniapp-projects/Camera` and
`/home/ls-jl/dictpen/miniapp-projects/recorder` are read-only behavior references.
This batch does not edit those projects, force a KO, or bypass licensing and
sandbox/public-release gates. MPP encoding/H.265, other SKUs and full performance
remain separate uncompleted requirements.
