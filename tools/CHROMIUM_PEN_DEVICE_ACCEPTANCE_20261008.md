# Chromium Mali / MPP Initial Device Acceptance

Date: 2026-10-08 (Asia/Shanghai). This is an independent prototype, not a WPE
replacement or production MiniApp release.

## Build And Deployment

- Chromium 150.0.7871.256, baseline `d3091a1912a6669eb7bf4afac17352c9c314b04d`.
- Eleven replayed patches; all 148 Git dependency revisions checked.
- Final Ninja receipt: exit 0; 10 compile jobs, one link, ThinLTO/PGO off.
- Private runtime: `/srv/wpe-build/chromium-pen/runtimes/m150-a4eb94769368`.
- Content: 184,486,680 bytes (~176MiB), SHA256
  `920f0c1a86a492e7da01df19cbc2d870a660a5049b3c5ee4cc5a275184aa46b6`.
- Runtime total: approximately 289MiB, including local Mali/KO materials.
- Eighty-two real AArch64 ELFs verified; GLIBC <=2.36, GLIBCXX <=3.4.29.
- Device alias: `X7-794`, actual YoudaoDictionaryPen-794, aarch64,
  kernel 5.10.160. ADB's Nexus 4 model label is not its real hardware identity.
- Installed only to `/userdisk/chromium-pen-m150-a4eb94769368`; every manifest
  file passed device SHA256 verification. Existing WPE and user data untouched.

Device BusyBox tar lacks `-z`; use `gzip -dc archive | tar -xof - -C target`.
This ADB shell does not reliably propagate remote exit status: inspect explicit
receipts and output, not just host ADB exit 0. Wait for extraction to finish
before checking hashes; an early check of incomplete files is not acceptance.

## Actual Hardware Path

CDP after navigation reported:

| Property | Result |
| --- | --- |
| GL renderer | ANGLE / ARM Mali-G52 / GLES 3.2 |
| Page GPU composition | enabled |
| WebGL | enabled |
| Rasterization | software CPU tiles |
| WebGPU | disabled |
| Video decoder | V4L2VideoDecoder |
| Platform video decoder | true |

The owned GPU process mapped the packaged MPP library, opened
`/dev/mpp_service`, and the libv4l-rkmpp log showed DMA-BUF exports and real
decoded-frame statistics. This proves browser hardware decode, not merely
codec discovery. It does not prove a separate DRM video overlay plane.

For the generated 30-second 1280x720 H.264 baseline, 30fps clip, a 20-second
observation ended at media time 19.83s: 601 video frames, three initial dropped
frames, and no later growth in dropped frames. MPP steady decoding was 30fps.
The page received 497 video-frame callbacks. These callbacks are not physical
scanout FPS; do not infer a guaranteed 30Hz display or zero tearing from them.

A four-second looping clip also decoded, but every loop has approximately a
one-second flush/seek pause. This remains a known limitation, not silently
counted as smooth sustained playback.

## CPU Fallback And Cleanup

With GPU explicitly off, Weston used pixman and Chromium reported software
composition, `FFmpegVideoDecoder`, and platform decoder=false. The same clip
continued playing: media time 19.96s, 604 video frames, two initial drops with
no later increase; 546 video-frame callbacks. Both screenshots contain the
expected test colors with preserved video aspect ratio.

These are short functionality tests, not evidence that GPU is faster than CPU.
No controlled CPU-time, long-run memory, complex-page scrolling or audio
comparison was performed on this build.

Each trial stopped via its owned supervisor with signal exit 143. All Content
and Weston processes exited; the decoder descriptor and browser-loaded Mali
modules were removed. The original MiniApp PID 1821 was resumed and sleeping
normally. Port 19222 forwarding was removed. No cloud-game session was opened.

## Evidence And Remaining Work

Evidence is under `/srv/wpe-build/chromium-pen/logs/`:

- `ninja.json`, `source-inputs.json`, `media-inputs.json`.
- `runtime-verification.log`, `device-file-verification.log`.
- `browser-gpu-h264-long.json/.png`, `gpu-h264-long-device.log`.
- `browser-cpu-h264-long.json/.png`, `cpu-h264-long-device.log`.
- Resource snapshots are single points, not peak-memory measurements.

`npm test`, GBM scope/fd ownership, H264 splitter ASan/UBSan and production
process-group cleanup tests passed. No source changes were committed or pushed.

Still required: real-page scroll/latency comparison, physical scanout evidence,
loop-flush optimization, other codecs/resolutions, audio/system volume, touch,
keyboard, rotations, stable MiniApp hole integration and sandboxed deployment.
Public binary release remains blocked by the libv4l-rkmpp license discrepancy;
Mali and kernel materials remain local-only. The scheduled build/test follow-up
is complete and must stop rather than repeatedly launching these tests.

## Douyin Homepage Follow-up

On the user's request, three cold-profile homepage-only trials opened
`https://www.douyin.com/jingxuan`. No video card was clicked and no `play()`
was injected. Layout was 1280x355 CSS pixels, 0.75 scale on the 960x266 panel,
with Chromium's normal desktop M150 UA. Results are not directly comparable
to the earlier Chrome120-UA measurements or to different live recommendations.

| Trial | Observations |
| --- | --- |
| GPU, longer probe | Feed text appeared around 6s; sampled PSS grew to ~568MiB. The later DOM probe and screenshot timed out. |
| GPU off, longer probe | Sampled PSS reached ~551MiB; later DOM and screenshot probes also timed out. An early screenshot shows the loading shell. |
| GPU, short repeat | Feed covers and Chinese text rendered correctly; successful screenshots, sampled PSS ~476MiB at 14s, GPU composition enabled. |

PSS includes Chromium and Weston, excludes MiniApp and is not total system/GPU
memory. There was no sampled process SwapPss growth. The longer probes timed
out before the supervisor's 120s safety stop; these are real diagnostic delays,
but do not prove a permanent browser freeze. A subsequent lightweight title
query on the short GPU trial succeeded. No matching kernel GPU fault or OOM
record was observed. GPU-off delays mean this is not established as a
Mali-only fault; no controlled scrolling or input-latency claim is made.

One hidden media element reported `DEMUXER_ERROR_NO_SUPPORTED_STREAMS`.
Subsequent resource/source inspection identified Douyin's `DetectHevcFrame`
module and `uuu_265.mp4` capability probe. This is not proof that an explicitly
opened normal video failed. No verified normal Douyin stream or MPP decoder
selection was obtained from this homepage test. Local H.264 acceptance above
must not be generalized to Douyin playback. The homepage is functional, but
its memory footprint and long loading/diagnostic stalls remain concerns.

Evidence: `/srv/wpe-build/chromium-pen/logs/douyin-release-01.json`,
`douyin-cpu-01.json/.png`, `douyin-release-02.json/.png/.final.png`, and the
corresponding `*-device.log` files. All three trials ended via the bounded
supervisor, leaving no Content/Weston processes, decoder descriptor, owned GPU
modules or debugging port forwarding. MiniApp PID 1821 was resumed normally.

## Memory Research Follow-up

No production Chromium/WebKit defaults were changed. Only diagnostic tooling
and private temporary experiments were used; the 96MiB trial launcher was
removed from the device afterward.

### Observed Breakdown

The earlier CPU sample's ~551MiB PSS comprised a main renderer ~321MiB, another
renderer ~40MiB, browser ~62MiB, network ~50MiB, GPU service ~20MiB, Weston
~14MiB, and remaining services/zygotes. The extra target was a cross-origin
iframe, not established to be an unused spare renderer.

In a fresh GPU run at ~582MiB total PSS, the main isolate reported ~54MiB used
JS heap, ~27MiB ArrayBuffer/external string backing storage, and ~10MiB embedder
GC heap. These are not all renderer allocations; workers and native resources
must also be accounted for. One forced diagnostic GC request timed out, so
there is no successful forced-GC savings claim.

MemoryInfra detailed dumps from a separate run showed approximately:

- V8 all-isolate allocation category: 61MiB.
- Uncompressed parkable source strings: 39.7MiB, compressed bytes zero.
- Image decode cache: 17.8MiB; tile resources: 8.9MiB.
- Native malloc category: 63MiB; PartitionAlloc category: 74MiB.
- Script web-cache resources: 13.1MiB.

These categories include suballocation/ownership overlap. They must NOT be
summed or subtracted directly from resident PSS. The renderer smaps snapshot
also contains large anonymous/native allocations whose exact ownership needs
further attribution; a short allocator dump is not a complete leak diagnosis.

Evidence: `/srv/wpe-build/chromium-pen/logs/memory-default-01.json`,
`memory-tile96-01.json`, `memory-tile96-01-renderer.smaps`,
`memory-trace-01.json/.trace.json`, `memory-no-network-01.json`.

### Tested Hypotheses

1. The device is already low-end under M150's non-Android 2048MiB threshold.
   Forcing low-end mode additionally simulates 512MiB physical memory and can
   change texture policy; it is not a neutral missing switch.
2. Linux's small-display tile policy permits a 512MiB budget, unlike Android's
   low-memory 96MiB path. A temporary `--force-gpu-mem-available-mb=96` trial
   propagated to the renderer and kept Mali enabled, but still sampled ~533MiB
   at 21s. Different live-page timings preclude a controlled delta, and the
   actual tile dump was small. No significant savings demonstrated.
3. Earlier probes enabled CDP Network without explicit limits. M150's desktop
   default retains up to 200,000,000 bytes, versus Android's 10,000,000. This
   can perturb memory measurements; probes now default to Network disabled.
   A fresh Network-disabled run nevertheless reached ~560MiB at 33s. Thus
   instrumentation is a confound, NOT the established main cause.
4. Resource capture observed a security-related WASM module and HEVC detection.
   Their presence alone does not establish allocation ownership or justify
   blocking site security scripts. No bypass or content blocking was applied.

### Recommended Work Order

1. Establish repeatable cold/warm-profile and local-page baselines without
   response-body retention, with allocator/PSS/latency measurements kept apart.
2. Test pressure-aware source-string parking during idle. Linux already has
   compression enabled, but `LessAggressiveParkableString` pauses normal
   parking in the foreground and initial parking is delayed 60s. Preserve
   locks and source recovery; do not introduce compression while scrolling.
3. Attribute remaining native allocations, then release reclaimable caches
   using component ownership and hysteresis. Do not repeatedly broadcast
   critical pressure or discard active scanout/video buffers.
4. A/B test V8 compiler concurrency (current caps: TurboFan 4, Maglev 2) on the
   four-core pen. Lower concurrency may reduce temporary compilation memory,
   but needs startup and game-FPS validation. Keep JIT and WebAssembly.
5. Build a dedicated Content embedder instead of productionizing Content Shell.
   The current shell explicitly links web-test and test-support code. Measure
   baseline/file-backed savings; this will not remove a page's live objects.
6. Scope Mali loading to Weston/GPU where feasible. The monolithic executable
   needs `libgbm.so.1`, and current global library paths resolve its Mali facade
   in every process. `gpu-launcher` exists, but a scoped-loader trial must verify
   GBM import, Wayland, MPP and cleanup before becoming default.

Do not default to single-process mode, disable site isolation, use jitless,
or impose a small fixed old-space limit. Do not prioritize dropping fonts or
removing Weston as a solution to the main renderer's hundreds of MiB.
Savings estimates for the untested candidates are deliberately not promised.

Source locations (all from the pinned Chromium checkout):

- `base/system/sys_info.cc`, `base/features.cc` (low-end detection).
- `third_party/blink/renderer/platform/widget/compositing/layer_tree_settings.cc`
  and `cc/tiles/image_decode_cache_utils.cc` (tile/image policy).
- `third_party/blink/renderer/core/inspector/inspector_network_agent.cc`
  (debugger retention limits).
- `third_party/blink/renderer/platform/bindings/parkable_string_manager.{cc,h}`
  and `third_party/blink/common/features.cc` (parking/compression).
- `v8/src/flags/flag-definitions.h`, `content/shell/BUILD.gn`,
  `content/browser/gpu/gpu_process_host.cc` (compiler/shell/loader candidates).

MemoryInfra methodology is described in the
[Chromium documentation](https://chromium.googlesource.com/chromium/src/+/HEAD/docs/memory-infra/).
