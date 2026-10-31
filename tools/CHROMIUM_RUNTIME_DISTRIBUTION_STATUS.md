# Native Chromium Runtime Distribution

## Current Distribution Boundary

The capability descriptions below are historical2026-10-15 receipts, not the
current payload inventory. Current53's GPU-capable runtime uses the pinned,
conditionally redistributable Mali inputs, official direct MPP and native
supervisor; it contains neither a KO nor the disputed libv4l-rkmpp plugin.
The legacy variant name `gpu-private` does not prohibit public GPU delivery.
Actual files, original notices/provenance, matching source obligations and
artifact-specific codec/security/acceptance gates still control release. See
[the current requirement index](CHROMIUM_ADAPTATION_GATES.md) and
[conditional public archive checks](CHROMIUM_GPU_PUBLIC_ARCHIVE_STATUS.md).

Selecting GPU off in a GPU-capable test package is CPU-path validation, not a
CPU-clean distribution. Packaged MPP encoder availability likewise is not proof
of hardware encode on every device: current Orange exposes decode only and its
[real-source H264 sender uses OpenH264](CHROMIUM_CURRENT52_MEDIA_STATUS.md#current53-orange-camerapdm-and-software-encoding-2026-10-24).
No old KO-loading, plugin or hardware receipt is automatically promoted.

## Scope

Development candidates only; WPE 8449, its artifacts and user stores remain
unchanged. Both variants use JSAPI `posix_spawn`, the `browser-spawn` ELF and
`browser-supervisor` ELF. Neither contains or launches `run.sh`. Negative gates
reject missing native executables, extra shell launchers and shell metadata.

## Capability And Delivery Boundaries

- `gpu-private` retains scoped Mali, owned KO loading and the current disputed
  experimental MPP plugin. It is not a public delivery artifact.
- Default `cpu-clean` has no Mali, KO, GPU loader/probe, MPP library/plugin or
  decoder configuration. Neutral libv4l dependencies required by Chromium remain.
  The explicit direct-MPP/shared-memory combination below adds only the two
  validated native decoder libraries, not GPU components or the disputed plugin.
  The software-only default is unchanged; wider CPU/VPU acceptance is separate.
- Manifest-bound `runtime-capabilities` controls package capability separately
  from saved GPU preference. CPU-clean `auto` resolves to CPU unavailable;
  `required` fails before launching children. An empty private 0700 video-plugin
  directory prevents fallback to device plugins.
- Full on-disk inventory, ELF ABI/dependency closure and archive hashes are
  checked. The CPU gate rejects undeclared files as well as forbidden payloads.
  Compiler/linker hashes and actual helper compile commands are recorded.
- Public archive checks also reject disputed plugins and unaccepted Chromium
  release/sandbox metadata. Absence of private blobs is not license approval.

## CPU Device Evidence

`native-clean-cpu-media-20261015-b`, first ARM64 X7, native 960x266 only:

- Runtime `pen-cpu-m150-37e112d52738-ba0caed1`: 75 AArch64 ELFs,
  GLIBC <= 2.36 / GLIBCXX <= 3.4.29 and dependency closure pass.
- AMR `miniapp-vr9jg6wg/8001779591038450.1_0_0.amr`, SHA256
  `17f2b8ae1d481211db504f7644240da57f4176387efc7fae1b03ada3f967b53b`.
- GPU preference `auto` still gives software composition; actual browser,
  renderer, software GPU process, zygotes, utility and Weston maps contain
  neither Mali nor experimental private video libraries.
- Physical playback tap starts local 1280x720 H.264. Decoder is
  `FFmpegVideoDecoder`, platform=false; callbacks advance 35 to 397, playback
  quality frames 40 to 410. MemAvailable stays at least 435824KiB.
- Ready receipt 1.186s; Home orderly cleanup 0.582s. MiniApp PID/birth
  1831/1310 stays running. Owned children, plane, install, forwards and fixture
  server are released; taint remains zero and no owned modules remain.

The preceding `-a` trial is a retained failure: playback passed, but a collector
compared literal paths and rejected the framework's equivalent double-slash
plugin path. Normalized-path checks and regression tests fix the collector;
the earlier failure is not relabeled as a pass.

These frame counters are not physical display FPS or comparative memory data.
CPU-only software video is not final hardware-media parity. Other directions,
second SKU, full license/sandbox audit and official MPP remain separate gates.

## Private GPU Regression

`native-gpu-performance-distribution-20261015-a` is a bounded local media
functional regression, not a performance benchmark despite the receipt prefix.

- Runtime `pen-m150-37e112d52738-8beb35f5`: 85 AArch64 ELFs and CPU/GPU
  dependency profiles pass. Engine source/binary is unchanged from this batch's
  CPU candidate; only package capabilities and native helpers differ.
- AMR `miniapp-o5znlear/8001779591038450.1_0_0.amr`, SHA256
  `9a9ac079b7db23b07027616a28eafde6369195a5a6cd66536a16b8dac2f3abda`.
- Actual local H.264 decoder is `V4L2VideoDecoder`, platform=true. Owned GPU
  process 3724 maps the experimental plugin and opens the decoder device;
  MPP frame reports reach 120/240/360/480/600/720. Display callbacks advance
  27 to 680. This does not certify physical scanout FPS or all video formats.
- Mali maps occur only in GPU and Weston. Browser, renderer, utility and both
  zygotes have no Mali mapping. MemAvailable minimum is 323660KiB.
- Ready 1.567s, orderly Home cleanup 0.941s; owned modules are absent after
  cleanup. The unsigned-module taint remains 4096 after unload, as expected.
  Ownership checks prove no child, module, app install, forwarding or plane75
  remains before a normal reboot. `recovery.json` then records stock MiniApp
  PID/birth 1839/1309 with taint zero. No taint flag is manually cleared.

No live site, cloud-game account or WPE user store is used by either trial.

## Validation And Follow-Up

`npm test` passes, including actual native supervisor ASan/UBSan CPU capability,
GPU startup/fallback and owner-cleanup cases. Both assembled variants pass
negative runtime launcher tests. CPU inventory and live-mapping fixtures cover
undeclared files, capability mismatch and private decoder/GPU leaks. The CPU
AMR is intentionally rejected by the public-release gate until license,
sandbox and release acceptance are complete.

WPE AMR SHA256 remains
`b3ce392beac43480dba0ada9ac01289a692a2dfb57c71905f9c588bd889b2cf1`;
its JSAPI and WebKit hashes also match the retained baseline. Official MPP,
full media/IME parity, other orientations/SKU, prolonged performance and public
release checks remain unfinished. Native launch validation is not a claim that
the complete Chromium migration is finished.

## Blob-Free CPU/VPU Candidate (2026-10-15)

Assembly accepts `--variant cpu-clean --direct-mpp <candidate>
--mpp-cpu-output`, optionally `--mpp-cpu-cacheable`. Omitting shared-memory
output is rejected. Only canonical `lib/libpen_mpp.so.1` and
`lib/librockchip_mpp.so.1` are allowed; aliases elsewhere, Mali dependencies,
KO, GPU loaders and the disputed plugin still fail validation. Raw direct-MPP
licenses and input fingerprints accompany the libraries. Public assembly remains
blocked: this is a private development candidate, not license/sandbox approval.

`clean-vpu-trial-20261015-a`, first ARM64 X7, native direction:

- Runtime `pen-cpu-m150-dd8abcbe6584-547e9562`: 77 AArch64 ELFs, dependency
  closure and GLIBC/GLIBCXX limits pass. Payload is 242213179 logical bytes,
  versus 286597816 for the corresponding private GPU-bearing candidate.
  This disk difference is not a memory-saving claim.
- AMR `miniapp-wzw3go7g/8001779591038450.1_0_0.amr`, SHA256
  `5831dd4554272d5aaccee068065caaaab29344df58254dad8d73b93e056a4412`.
- `auto` GPU preference still gives software composition; no process maps
  Mali. Actual MPP mappings and decoder device occur only in the decoder
  process. Installed files contain no GPU payload or run.sh; the supervisor
  is an ELF. No modules are loaded; the private plugin directory is empty.
- Physical playback starts local 1280x720/30 H.264 with B-frames. Native
  `PenMppVideoDecoder` returns shared-memory NV12, cacheable request=1.
  Seven complete 120-frame windows average copy 3.190ms, total 5.091ms;
  maximum 11.365ms. The sampled 46080-byte dynamic header at frame 782 and
  center pixels match independent FFmpeg decoding exactly.
- Video callbacks average 29.288fps, P95 51.3ms; this is not physical scanout
  FPS and does not pass the separate absolute 50ms P95 target. One bounded
  run is not a new comparative performance matrix or long-run acceptance.
- Ready/Home cleanup 1.098s/0.725s; MiniApp 1836/birth1312 survives. Test app,
  processes, plane, forwarding and server are released; taint remains zero.

Full npm tests, actual native supervisor ASan/UBSan, fixture preflight and
negative launcher checks pass. In particular, GPU preference cannot load
unpackaged GPU components and `required` fails closed. CPU WebRTC/MSE, other
directions/SKU, broader IME/performance and release gates remain unfinished.

Default software regression `clean-software-trial-20261015-a` uses the same
engine with runtime `pen-cpu-m150-dd8abcbe6584-3fcd5aa7` (75 verified ELFs),
AMR SHA256 `fc9164eabc652b2634702178255fcf8e5b00240f13b53c1abceded3b5e9447a8`.
Actual decoder remains FFmpeg/platform=false, every process has no Mali or MPP
mapping, and no system plugin fallback occurs. Ready/Home 1.089s/0.617s,
stock MiniApp retained and taint zero. This is a functional default-path
regression, not a three-pair CPU/VPU performance comparison. `npm run check`
exits zero but still recommends global cnpm; it is not reported as a clean
environment check. No unnecessary global package is installed.
