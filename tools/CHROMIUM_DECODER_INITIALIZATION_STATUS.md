# MPP Decoder Initialization Without Redundant Probes

## Change And Boundaries

Baseline: `1d92812`, raw engine `e76c48d8e011...`. The production initializer
called `GetSupportedConfigs()` before opening its actual decoder. With HEVC
enabled, one H264 initialization therefore opened two libraries and invoked
H264 creation twice plus HEVC creation once. The native probe contexts were
temporary, but their creation/destruction was unnecessary for every stream or
adaptive reinitialization.

`pen_mpp_video_decoder.cc` now shares the small format-limit description between
enumeration and initialization. Initialization validates codec/profile/size and
encryption without creating hardware, then opens and creates only the selected
real decoder. Initialization still succeeds only after native creation and the
requested low-delay/cacheable-output controls succeed. Native load/create errors
report `kFailedToCreateDecoder`; missing optional HEVC API remains unsupported.

Public capability enumeration still independently opens/probes real H264/HEVC
contexts and releases each before probing the next. This does **not** replace
hardware detection with a static advertised list or cache failed/successful
capabilities indefinitely. No new persistent cache, native ABI, decoder protocol,
DPB/in-flight limit, repaint/fence rule, GPU driver or refresh policy is added.
It is not a measured steady-state RAM/FPS or Mali-white-flash improvement.

## Source And Build Checks

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/decoder-init-contexts-20261025-cv/`.

- `baseline-repro.json` executes the old initializer and capability method
  bodies with counted native boundaries, reproducing
  `REDUNDANT_NATIVE_PROBES opens=2 h264=2 hevc=1` (exit5).
- `candidate-methods.json` passes24 initialization/reinitialization/admission/
  failure cases and transient retry under ASan/UBSan. Each successful initializer
  calls only the selected native create once. Chromium scheduling, matching,
  clock/log/library and MPP are explicit mocks, not whole-engine sanitizers.
- The existing64-case actual capability-method suite still requires native
  load/context success, codec-specific availability, flags and transient retry.
- Full `npm test` and `npm run check` pass; check retains its optional cnpm
  recommendation. ARM64 build uses6 jobs/link1 and55 unchanged engine patches.
  Source/overlay/dependency replay, ABI/closure and fresh license discovery pass.
  License discovery binds274 components/282 notice files; no terms are changed.

## Actual Device Checks

Only confirmed AArch64 Orange/Y02 are used. Y07 remains offline. Both tests use
the separate **CPU/VPU compatibility control**, not a substitute for Mali
acceptance; the GPU-auto artifact remains the primary development candidate.

| Device | Workload | Result |
| --- | --- | --- |
| Y02 `MEA2300009007113` | HEVC Main8 MSE, native/90/180/270 | Four sessions pass adaptive360p/720p changes, seek/reinitialization, real MPP FD/library and continuing decoded frames. All eight paused DRM barcode/letterbox checks pass. |
| Orange `MEB0400008900794` | Native H264 MP4 and page-local receive RTC | Real MPP local/RTC decoding, progressing video, Opus/output graph and eight DataChannel echoes pass; retained scanout colors/letterboxing match. |

Y02 reports six successful HEVC initializations per measured direction, with
native frame reports reaching480 and higher in the initial window. Orange
reports600 local frames and240 RTC frames. These are native log progress
counters, not a device measurement of every underlying MPP allocation. The RTC
peer is page-local synthetic canvas/oscillator, **not** independent-host media,
physical camera/microphone, encoder-hardware or cloud-game acceptance.

The first historical MSE fixture is rejected before device mutation because its
HTML no longer matches the current reader. A fresh generator run binds current
HTML, actual ffmpeg hash and regenerated representations. The next installed
attempt correctly defers startup while display power is4, then cleans up; it
does not reach a decoder. Both failures remain retained, not relabeled passes.
After a verified60ms rk805 wake on each device's measured `backlight/bl_power`,
the final runs pass. No sysfs writes or idle-setting changes bypass this guard.

`two-device-health.json` verifies unchanged MiniApp PID/birth/boot/taint0,
test8450 absent from registry/data, no owned browser/media/module/forwarding
resources, and plane75 unbound with FB0 while primary54 remains MiniApp-owned.
Both displays return to their original power4 state and temporary key helpers
are removed. Foreign apps, WPE8449 and all existing user data remain untouched.

## Artifacts And Space

Raw engine SHA256:
`9254bc5d84989259a80a3e4d6a69c69b20ffbd0724abf34cea4f1e64dced2f84`.
Stripped runtime engine:
`e07fb7aa9b37760141bf9dbf74e484bd52d464f12f6ad9a89bde843fe38eb8b2`.

- Main GPU-auto runtime: `pen-m150-9254bc5d8498-ee636363f6ab4755` under
  `/srv/wpe-build/chromium-pen/runtimes`; GPU AMR SHA256
  `736092a441606d4520291923cec3f7a83b0cf9438eb09aca2373e9a88b3724d3`.
- CPU/VPU test runtime: `pen-cpu-m150-9254bc5d8498-190d9b2085af1673`;
  diagnostic AMR SHA256
  `b32d4e5aba4bea8469ea1c92b28161aacdffc2acf805d70c5786ace6b96373d4`.

Publication first fails its20GiB reserve; no reserve bypass or repeated Ninja
is used. Four old failed/negative-control generated caches are copied with
identical per-file hashes/modes and fsynced to `relocated-generated-caches/`
before their1,024,782,864bytes are removed from the build partition. Their bytes,
metadata and historical AMRs remain retained. Inspected failed publication
stages are then byte-identical to the final published runtimes and pruned with
original manifests retained. Together with sealed-AMR-verified expanded stages,
this removes1,658,515,176 logical duplicate bytes from temporary staging.

GPU/Mali physical rendering, pacing, sustained memory and the interrupted Y07
session remain unaccepted by this batch. Public sandbox/source/license/patent
gates, Guest hard restart and unavailable IME selection/composition SDK remain
separate. Existing development packaging names do not establish a universal
private-only GPU restriction or public approval. The full goal stays open.
