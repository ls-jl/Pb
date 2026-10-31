# Native Media Discovery Baseline

2026-10-19, first implementation batch under the expanded capture/codec goal.
This adds a query-only diagnostic and evidence, not browser capture permission,
camera streaming, microphone recording, a new encoder or a replacement kernel.

## Production Diagnostic And Tests

Original MIT source `tools/diagnostics/pen_video_capabilities.c` reads only
V4L2 QUERYCAP/ENUM_FMT through an explicit read-only character FD. DEVICE_CAPS
overrides the envelope capability bits. Single/multi-planar queues are reported
separately; statistics/output nodes do not become cameras merely because they
advertise STREAMING. There is no STREAMON/S_FMT/REQBUFS/mmap/control/pixel access.

Fixed-size driver/format names are bounded and JSON escaped, including missing
terminators and arbitrary bytes. At most64 formats plus one end/truncation query
are allowed per queue, and EINTR has at most four attempts. Partial IO errors
and truncation stay incomplete, not a successful empty list. A metadata query
can complete with no camera queue; it never claims streaming was tested.

Eight host tests include the actual production C implementation with injected
open/stat/ioctl/close boundaries under ASan/UBSan. They assert read-only flags,
FD closure and that every ioctl belongs to the two-command allowlist, alongside
device-capability precedence, strings, both queue types, error paths, bounded
interrupts, exactly64 versus truncated enumeration and pre-open argument refusal.
These are syscall-boundary tests, not proof of real sensor/frame operation.

The diagnostic is an optional Makefile target, not a runtime dependency or AMR
asset. It cross-compiles with Clang18/AArch64, the existing Debian12 target SDK
and strict C11 warnings. ELF ABI checks pass (GLIBC<=2.36, GLIBCXX<=3.4.29);
this does not prove arbitrary firmware compatibility or a full dependency audit.

- Source SHA256: `f58006342ca804ec3d22acd7c6a372ad86c8de5947c268039eb55365eaf62881`.
- ARM64 binary SHA256: `76cfd10be3ee7507de2c233bf13305f28c45279404646704f1da62d6429d354d`.
- Full frozen `npm test` log `media-video-query-npm-20261019.log` SHA256:
  `5b1ce2fe10174a2b91dd8a35bcf70f3ec859d39916b178e5cfc1de08ec4feaf7`.
  All checks pass, including existing native sanitizers; this is not a complete
  Chromium sanitizer rebuild. aiot-cli retains its optional cnpm/Node warnings.

## Actual MEB Metadata

Only serial `MEB0400008900794` is queried: uname AArch64/5.10.160 and hostname
YoudaoDictionaryPen-794, not its misleading ADB Nexus4 model label. The newly
connected Xiaomi6 `93542fd2` is identified from `adb devices -l` only; it is not
installed/touched. The user's OnePlus is no longer connected. Y07 is offline.

The temporary helper's device SHA256 matches the compiled binary. Three actual
query outputs are retained under
`/srv/wpe-build/chromium-pen/diagnostics/video-capabilities-20261019/`:

| Device | Driver/Card | Image Queue | Observed Formats |
| --- | --- | --- | --- |
| video29 | rkisp_v8 / rkisp_mainpath | multi-planar type9 only | UYVY, NV16, NV61, NV21, NV12, NM21, NM12 |
| video30 | rkisp_v8 / rkisp_selfpath | multi-planar type9 only | above plus GREY, XR24, RGBP, RGB3 |
| video34 | rkisp_v8 / rkisp-statistics | none | no image capture formats; not a camera |

JSON SHA256 values, respectively:
`83f59c46f745430327a156367d5d6f8bc553fb4a3c5dad91b7cdb1bb9f8f028a`,
`aaf94241417666b5b521fa0e6d53847f76ce259aa4a93dadf730dd5b2d017120`,
`8ed1a03f3576c5f097cedbc50bb0c3f85ae009f620183d7d3810c29c763b8950`.
Separate firmware v4l2-ctl queries report stepwise image dimensions, not only
discrete sizes. No S_FMT negotiation or actual capture follows these queries.

`meb-media-metadata.txt`, SHA256
`ac2c151859765cf69feb9e492c396ef1f48d799e2adc7980c9cc4163ba01e3b0`,
records two ALSA capture endpoints (RK817 SAI and PDM) and the current MPP
driver reporting RKVDEC/RKJPEGD only, no RKVENC. That does not prove physical
encoder absence, HEVC support or usable microphone format/routing. Both capture
PCMs remain closed. The prepared local kernel config also disables its VENC
options, but it is not evidence of the running firmware's exact configuration.

## Integration Consequences

The pinned/current Chromium Linux factory creates only
`LINUX_V4L2_SINGLE_PLANE`, and its capture delegate uses single-planar buffer
types. Therefore removing `pen-deny-local-capture` alone cannot admit these ISP
image nodes. Native multi-planar ownership, strides, plane counts and bounded
stepwise size negotiation must be implemented/tested before a browser claim.

The previously excluded vendor camera patches are not automatically enabled:
0006 routes through custom libv4l2/plugins and a system library path;0009 changes
enumeration ordering;0012 admits devices without supported formats. They are
not a substitute for verified native multi-planar handling/selection. No
disputed plugin, format-validation bypass or hardcoded video29/30 default is
introduced by this batch. The node numbers above describe this pen only.

Next work remains the native source-specific permission/UI, camera backend and
actual microphone/codec paths in `CHROMIUM_CAPTURE_CODEC_DRIVER_PLAN.md`.
MPP encode capability, DT/config/ABI-matched module variants and public-license
delivery remain open; no stock driver is replaced just to make its name appear.

## Cleanup And Limits

All three helper invocations finish, close their FDs and the temporary remote
directory/binary is removed. No browser/Weston/supervisor or helper remains.
Independent reads preserve MiniApp2752/birth5863221, crash0/taint0, closed capture
PCMs and the same MPP support report. No app is installed, no plane acquired,
no forwarding created, and no module/mixer/format is changed. Existing WPE,
user data, Xiaomi and other projects' camera/recorder processes remain untouched.
Full browser capture, second-SKU, security/licensing and performance gates are
not accepted by this metadata batch. The full goal stays active.
