# Explicit Local Capture Refusal And RTC Receive Regression

## Baseline And Repair

`native-capture-baseline-20261015-a` is deliberately failed, not acceptance:
real secure-loopback microphone/screen requests return NotSupportedError and the
camera request returns NotFoundError. All three APIs exist and physical clicks
are trusted, focused and transiently activated. Default WebContentsDelegate
prints "Not supported" twice. No stream is granted, but missing hardware and
unsupported defaults do not establish the intended permission policy.

The Pen MainDelegate now unconditionally enables the internal
`pen-deny-local-capture` policy in the browser and copies it to child processes.
Patch `0180-pen-deny-local-capture.patch` implements:

- Renderer UserMediaClient rejects local device/display requests with
  PERMISSION_DENIED before the request queue and capability enumeration.
- Browser MediaStreamManager also refuses requests before enumeration; a
  renderer bypass cannot obtain a grant by invoking that normal IPC path.
- Refusal logging saturates at eight messages per process and contains no
  origin, constraints, device IDs or input text.

No JS interception, permission prompt, fake device, insecure-origin exemption,
MediaStream disable or WebRTC feature removal is used. Canvas-generated video,
AudioContext-generated tracks and remote RTC reception do not enter the denied
device-request path. The browser backstop is source-checked, not a claim of a
compromised-renderer security/fault-injection test.

## Actual Refusals

`native-capture-fixed-20261015-a`, first ARM64 SKU, native 960x266, CPU-clean:

- Independent real clicks call getUserMedia(audio), getUserMedia(video) and
  getDisplayMedia(video). Each API remains available; secure context, focus,
  trusted event and active user activation are all true.
- All three return **NotAllowedError**, no stream is granted, and renderer PID
  542 logs exactly three policy refusals. Camera rejection no longer depends
  on a camera being present. An unexpected grant would immediately stop every
  track and fail the collector; no audio/video payload is recorded.
- Ready 0.902s and orderly Home cleanup 0.771s are functional observations,
  not comparative performance data. The loopback server, browser, owned plane,
  installation, forwards and temporary files are released. Stock MiniApp
  PID/birth 1839/1309 stays running and taint remains zero.

## Same-Engine Mali/MPP Receive Check

`native-gpu-performance-capture-receive-20261015-a` is a functional RTC trial,
not a benchmark despite the retained prefix. Only local canvas/oscillator media
and DataChannel loopback are used, never camera/mic acquisition or cloud time.

- Both peers connect; H.264 decoded frames reach 336, display callbacks 0 to
  335. Opus packets advance 23 to 1173 with decoded RMS about 0.01375 and an
  active native playback route. Eight DataChannel messages pass each way.
- Actual owned MPP device/plugin decode reports frames 120/240/360 in GPU PID
  3320; the collector rejects software fallback. JS hardware statistics remain
  redacted under Chromium's normal privacy rule, not falsified for testing.
- GPU composition is enabled; Mali maps only in GPU and Weston. Renderer,
  browser, utility and zygotes have none. No capture-refusal message occurs
  during this generated/received-media test. MemAvailable stays >=320772KiB.
- Ready 1.533s, orderly Home 0.960s. All owned modules/children/plane/forwards
  release before normal reboot. Unsigned-module taint 4096 is not manually
  cleared; recovery proves stock MiniApp PID/birth 1844/1314 and taint zero.

## Artifacts And Validation

Unstripped engine SHA256:
`a42929e9c5f21ed935bfff882ce580745f6bcc83f98239a1b084344b24a27f40`.
Stripped:
`1c54804ccab94180e0dd4dae089874fadc121d2a24e3264968195f0938ad8ff0`.

- CPU runtime `pen-cpu-m150-a42929e9c5f2-ba0caed1`, 75 AArch64 ELFs.
  AMR `miniapp-_g1nbvjc/8001779591038450.1_0_0.amr`, SHA256
  `89c573dd34c155375322fc5fb382dfa32f13bf2d7abc0d819709515126eb63c0`.
- Private GPU runtime `pen-m150-a42929e9c5f2-8beb35f5`, 85 AArch64 ELFs.
  AMR `miniapp-fyulqit_/8001779591038450.1_0_0.amr`, SHA256
  `c764e175e3f3443979d8941b5639ce8a8294d97674962749d3f58cfb44a7fbf3`.

Local six-job/one-link builds, 19-patch replay, unique embedder overlay,
11020-target production dependency gate, ARM64 ABI/closure, archive hashes and
both native-launcher rejection tests pass. Full `npm test` includes existing
native ASan/UBSan modules and new collector/fixture/preflight checks. It is not
an ASan build of Chromium. Neither runtime uses run.sh; WPE stays unchanged.

Second SKU, other orientations, capture requests from OOPIFs/workers, full
performance and broad site compatibility remain separate. Browser-side hostile
IPC injection has not been tested. Root/no-sandbox development and the private
disputed MPP plugin still block public release; the overall adaptation is active.
