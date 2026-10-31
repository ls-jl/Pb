# Direct MPP Chromium Backend: First-SKU Receive Evidence

## Implementation

The independent Pen Browser now has an opt-in `PenMppVideoDecoder` implemented
over the original direct MPP C API, not libv4l-rkmpp. It uses upstream
VideoDecoderPipeline, NativePixmapFrameResource and SharedImage conversion; it
does not read back the webpage or implement a separate video scanout protocol.

Decoder input and callbacks run on the decoder sequence. Accepted input is
bounded, output leases stop at four, and DPB remains separately bounded at 24.
The client is told the actual four-request limit rather than inheriting the
pipeline's default eight. Frames retain their original MPP lease and helper
library through consumer destruction; release is posted back to the decoder
sequence. Decoder/frame handles use explicit unique ownership. Reset and
reinitialization cannot revoke leases still held by consumers. Low-delay requests
invoke MPP immediate output instead of being silently ignored.

The backend reports its own decoder type/name, appended without renumbering
upstream types and reflected in telemetry metadata. Source staging maps the
single canonical C header into the explicit embedder overlay. The new engine
patch only integrates factory/configuration/name plumbing; no duplicate backend
implementation is maintained in patches.

## Packaging Boundary

`assemble_runtime.py --direct-mpp <candidate>` is explicit/private/cooperative/GPU
only. It validates core source, pinned dependency, compile-command and artifact
hashes, forbids unlisted/escaping payloads, and copies original MIT/Apache notices.
Only the GPU child receives the loader switch. Browser/renderer/utility processes
do not load the helper or MPP. The native supervisor disables plugin discovery
and never creates `/dev/video-dec0` for this backend. CPU/GPU-off is explicitly
software video until the CPU/VPU path is implemented. There is no silent fallback
to the disputed plugin; Chromium's ordinary software decoder remains possible
on decode failure, which the hardware acceptance collector rejects.

Default/old packages, WPE and user data are unchanged. This is not a public release
or default-engine promotion. Startup remains native spawn/supervisor, not run.sh.

## Failure Then Real Browser Success

`direct-mpp-browser-local-20261015-a` is retained as failed. MPP initialized, but
NativePixmapFrameResource rejected one FD for a two-plane NV12 layout, after
which Chromium selected FFmpeg. Playback alone was correctly rejected as proof.

The fix duplicates the allocation FD once per plane, retaining one underlying
buffer/lease. No extra image copy or guessed retirement delay is added.

`direct-mpp-browser-local-20261015-b` passes on the first aarch64 X7:

- CDP reports **PenMppVideoDecoder**, platform=true. The one owned GPU process
  maps the direct helper/MPP and holds `/dev/mpp_service`, with no old plugin.
- Native decoded-frame logs reach 120/240/360/480/600/720. Video callbacks rise
  32 to 666, quality counters 37 to 693; dropped counters rise 2 to 28 during
  the instrumented 23-second observation. This is not a baseline FPS comparison.
- Controlled 1280x720/30fps H.264 source contains 900 frames, no loop/seek.
  Source SHA256 `991afc4e6716db341eda2674363082573126b43e6eda3be895afba13288b4613`.
- Minimum sampled MemAvailable 342312KiB; ready 1.863s, orderly Home 0.917s.

`direct-mpp-browser-rtc-20261015-a` passes on the same final engine/runtime:

- Generated canvas/audio tracks only, no physical/display capture or game time.
  Both peers connect; eight DataChannel messages travel each direction.
- H.264 decoded counter 9 to 347, video callbacks 14 to 351, native direct decoder
  reports 120/240/360 with its actual MPP device/library evidence retained.
  M150 redacts webpage decoder implementation fields without physical capture;
  the test does not grant capture just to expose them.
- Opus packets 23 to 1148, nonzero final RMS and native PCM playback continue.
- Source, decoded readback and leased scanout sample all equal RGB(33,150,243),
  max-channel error zero. This one sRGB case is not broad/HDR color acceptance.
- Minimum sampled MemAvailable 344400KiB; ready 1.601s, orderly Home 0.959s.

Maps show Mali only in GPU/Weston. These observations do not prove physical
tearing absence, prolonged stability, pause/seek or a performance matrix.

## Build And Identity

21 production patches replay; the 11021-target production dependency gate has no
Content Shell/web-test/test-support dependency. Full npm test, actual core and
supervisor ASan/UBSan, overlay/inventory/negative evidence tests and 85-ELF ARM64
ABI/static-closure validation pass. This is not a full sanitized Chromium build.
Initial compilation exposed Chromium style/API errors; fixes did not suppress
compiler checks. The shared decoder enum caused one larger dependency rebuild;
no concurrent Ninja or old build host was used.

- Runtime: `pen-m150-c070403d390d-aaf2028c` under the private runtime directory.
- Unstripped engine SHA256:
  `c070403d390d5a5358260ac622ee696f11aa0c37e0baefe2df6b918702cca1a9`.
- Stripped engine SHA256:
  `fe65058f749b3fed796277b0dd98e77c87c9c824a2f5cd28f1cd0c7b6d56b111`.
- Packaged direct helper SHA256:
  `58114280c817904ef3826de44dfb6a89799d248d33a79f1195068b802b18736c`.
- Packaged rebuilt MPP SHA256:
  `bcd168b76a30248b5a5574bb348a54668498dd64044960b520c2dca97ff64693`.
- Local AMR SHA256:
  `a99d0887a9eee675cb650a234969fba90fd9c6cd0239f8265c2f8f20a726cc08`.
- RTC AMR SHA256:
  `37cdb07fffbd0971591f60553f876558a50bd760ef8e8b16f9e7dfdad8574d9f`.

Private receipts, captures, source/build records and AMRs remain under
`/srv/wpe-build/chromium-pen`; no raw device data is committed. All trials remove
their app, children, forwards, server and owned GPU modules; plane 75 is unused
before recovery. Unsigned-module taint 4096 survives unload; normal reboot and
its recovery receipt are separate from runtime cleanup evidence.
Recovery confirms stock MiniApp 1823/birth 1307, taint zero, no children/modules,
no test installation/forward and plane 75 unused. PID 1823 was reused across
reboot; its boot ID and birth differ, so this is not process continuity.

Six duplicate generated asset trees are removed only after archive SHA256 and
every asset byte match the corresponding three AMRs. This reclaims 1725204114
logical bytes; AMRs, canonical runtimes, sources and receipts remain. The exact
allowlist is `direct-mpp-browser-stage-prune-20261015.json` in the private logs.

## Next Gates

The current ten-second output watchdog must distinguish intentional non-low-delay
B-frame reordering/pause from stuck hardware before promotion. Add actual pause,
resume, seek, reinitialization, EOS/replay and MSE tests, including retained frames
and late callbacks. CPU/VPU conversion, other directions/SKU, prolonged sessions,
comparative performance, license/security/public packaging remain unaccepted.
The complete adaptation goal stays active, without permanently replacing WPE.

Later work in `CHROMIUM_MPP_TRANSITIONS_STATUS.md` fixes the ordinary reorder-tail
watchdog and adds first-SKU High/B-frame pause, seek, EOS, replay and reload
evidence. The earlier failures and artifact identities above remain historical;
that later scope still does not accept MSE, CPU/VPU or other SKUs.
