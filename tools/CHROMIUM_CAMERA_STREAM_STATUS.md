# Native MPLANE Capture Backend

2026-10-19 continuation of [camera discovery](CHROMIUM_CAMERA_DISCOVERY_STATUS.md).
Chromium's actual `V4L2CaptureDelegate` now streams the measured ISP output.
This is backend acceptance, **not webpage getUserMedia camera acceptance**.
The subsequent [bounded browser camera trial](CHROMIUM_CAMERA_BROWSER_STATUS.md)
validates actual tracks without changing the ISP format; ordinary packages
still deny cameras pending general selection/recovery. No default WPE package
is changed.

## Implementation

The only maintained engine source delta is
`chromium/patches/0290-native-v4l2-multiplanar-streaming.patch`, following0280.
It changes the production delegate and adds
`media/capture/video/linux/v4l2_capture_payload.h`. No vendor libv4l2 plugin,
hardcoded production video-node default or separate source mirror is used.

- Queue selection honors effective node caps and the discovered MPLANE API.
  ENUM_FMT, G/S_FMT, REQBUFS, QUERYBUF, DQBUF/QBUF and STREAMON/OFF use that
  queue consistently. Returned type, index, memory mode, plane pointer/count
  and lengths are validated before indexing or dereferencing mapped input.
- Each buffer owns every mmap separately. NV12 in an MPLANE queue can have one
  memory allocation; NV12M has two, YUV420M three. Logical image components are
  not confused with independent DMA allocations.
- Payload planning validates offsets/bytesused/capacity, stride, row extents,
  dimensions and format. Padded or separate data is packed into reusable
  tracker-owned storage; correctly tight contiguous frames keep a direct-view
  path. Only valid image bytes, not padding or unused tails, reach the client.
- Bounds are eight buffers,64MiB per mapped plane/payload and128MiB total
  mapped pool. Dimensions inherit the discovery backend's16Mi-pixel limit.
  Packed storage is separately bounded by the admitted payload and is released
  with its tracker. This is not a zero-extra-memory claim for padded formats.
- Corrupt payloads are dropped without publishing pixels. Invalid DQBUF
  indexes/pointers, setup, enqueue and disconnect errors stop/retire the queue.
  Partial mapping/setup paths release successfully acquired mappings as well.
- Stop invalidates queued capture callbacks. Normal teardown is STREAMOFF,
  unmap, REQBUFS0, conditional format restoration, close. A failed STREAMOFF
  closes the owner before retiring mappings and never issues blind format
  writes to an unconfirmed queue. Vendor kernel release behavior still needs
  its own device/driver audit; syscall-order tests are not that proof.
- The MPLANE path does not reset shared ISP controls, anti-banding or sensor
  timing. It snapshots G_FMT before changing the output and skips S_FMT when
  the requested geometry/FourCC already matches. Normal stop restores a changed
  format only if it still matches the format this owner applied. Uncertain or
  failed restoration is logged, not disguised as successful reconfiguration.
- Existing single-plane control/timing behavior remains; its raw capture path
  also benefits from stride/payload validation. The legacy stream restart on
  first timeout remains, without restoring the original format mid-restart.

The API's incoming-data client copies synchronously before QBUF. No new source
buffer is handed out for asynchronous reuse, and no webpage framebuffer readback
or native browser UI rendering strategy is changed.

## Actual Tests

The separate `pen_camera_stream_tests` executable uses the real delegate over
injected V4L2 boundaries. Seven ARM64 tests pass on MEB:

1. MPLANE NV12 in one allocation, nonzero data offset and padded rows.
2. Two independent NV12M allocations with offsets/padding and exact byte checks.
3. Single-plane capture compatibility.
4. Invalid dequeue index and replaced plane pointer before dereferencing.
5. Oversized payload drop without publishing image data.
6. Partial mmap, QBUF/STREAMON setup failure and device HUP cleanup.
7. STREAMOFF failure closing its owner before unmap.

`chromium/tests/test_v4l2_capture_payload.py` extracts the exact production
helper from0290 and its capability dependency from0280. Host ASan/UBSan checks
one/two/three allocations, layout/format identity, offsets, truncation, strides,
plane counts, contiguous versus packed plans, compressed payloads, invalid
dimensions/FourCCs and extreme stride arithmetic. This is not an ASan rebuild
of all Chromium or a claim that every advertised hardware layout was measured.

### Real ISP Frames

The explicit native hardware case uses the real V4L2 implementation and the
same delegate, not firmware FFmpeg/v4l2-ctl streaming. It runs only when
`--stream-device=/dev/videoN` is supplied. The selected MEB output is video30;
that number belongs to this controlled test, not production device selection.

| Mode | Actual Delivered Frames | Bytes | First-to-Last Span |
| --- | ---: | ---: | ---: |
| Original960x720 NV12, one memory plane | 4 | 4147200 | 99977us |
| Changed640x480 NV12, then restored | 4 | 1843200 | 99850us |

Both spans cover three intervals, approximately30fps over this short sample;
they do not establish long-run rate, image quality, color correctness or sensor
orientation. Only counts, timings and an aggregate checksum are retained: raw
images are not saved or transferred to the host. Before/after firmware G_FMT
text is byte-identical after both cases, including the resize/restore case.
Crop/selection and all possible ISP global state are not inferred from G_FMT.

Independent before/after identities preserve MiniApp2752/birth5863221,
CaptureFrame2729/birth10329170 and rkaiq424/birth221. Both capture PCMs remain
closed, crash count and taint0 are unchanged. The temporary executable/data/
neutral libraries are removed; no app, plane, forwarding or kernel module is
created. WPE and the connected Xiaomi6 phone are untouched.

### Evidence

Paths below are relative to `/srv/wpe-build/chromium-pen/` unless absolute.

- Receipt: `diagnostics/camera-stream-native-20261019/receipt.json`, SHA256
  `38098f7638274709e0b4745244e2ec2290692be3078763ce83c5246ef54537f7`.
- `stream-unit.txt`, `stream-original.txt`, `stream-resize.txt` and three
  `format-*.txt` files in that directory bind the actual cases.
- Collector: `diagnostics/run_camera_stream_20261019.py`, SHA256
  `56707797d8554e02feadd37eb1f28f6070297952f75f5a219bf874fa78ed99e2`.
- Native test executable SHA256:
  `a66c5db16bee690a45da3e8c886b1f2890e1d94a3026d3f8912ddd53c85b85de`.
- Source patch SHA256:
  `33463d9342fb8c20750f040974e50ee677a9b0a480c6557312cdbb576928b1fb`.
- Rebuilt unstripped engine SHA256:
  `a9c78485cd4f6984f91e26e856bc69c97f4722f9a7a556746bcecebc348baf99`.
- Discovery regression receipt:
  `diagnostics/camera-stream-discovery-regression-20261019/receipt.json`, SHA256
  `a7562fc796943d464194c56593cd5b0000100f2c703630a8a0e313849c462639`.
- Full `npm test` log: `logs/camera-stream-npm-20261019.log`, SHA256
  `7e82dc04a6e7c773acd4053b3659a9cc60b3e4ae03998f5e4bd7650262abf4fd`.

The local six-job/one-link build,31-patch replay,11026-target production
dependency gate, `npm test`, helper ASan/UBSan and `npm run check` pass. The
native diagnostic's four-ELF selected dependency closure and the rebuilt engine
pass ARM64/ABI ceiling checks. Six discovery tests and the real read-only factory
query also pass again with the new capture library. No new AMR/runtime is
promoted from these primitive tests; that still requires its normal manifest,
closure and actual browser feature/lifecycle checks.

Build with `CHROMIUM_ENGINE=pen_browser CHROMIUM_CAPTURE_TESTS=1 JOBS=6 bash
scripts/build_chromium_pen.sh`. The optional target is testonly and not packaged.
Run `--gtest_filter=CameraStream.*` for injected tests; the bounded hardware case
is `--gtest_filter=CameraStreamingHardware.BoundedFrames --stream-device=...`,
optionally adding `--resize-test` for the explicit640x480 restoration case.
Provide the matched ICU resource and verified neutral shared-library closure.

## Remaining Integration Gates

- The subsequent fixed-format diagnostic binds native origin-specific camera
  admission, explicit selection, visible Stop and foreground/Home revocation
  to real tracks. General selection/recovery remains a gate; ordinary camera
  access is still denied. See the browser acceptance record above.
- Add service/browser crash recovery and durable camera format ownership. The
  primitive's graceful restore cannot run after SIGKILL; do not pretend that
  its current destructor handles process death or arbitrates foreign clients.
- Audit crop/selection and timing ownership, additional ISP/USB topologies,
  sensor orientation, actual multi-allocation hardware, GPU capture and longer
  frame/resource/performance runs. No generic compatibility claim follows from
  one node's NV12 success.
- Validate actual browser getUserMedia, MediaRecorder and local WebRTC sending;
  continue official MPP H.264/H.265 decode/encode, matched driver patches and
  licensing/sandbox/public-release gates. Do not install ARM64 tests on phones
  or ARMv7, force a KO, modify the original kernel tree or consume cloud-game
  time. The original full goal remains active.
