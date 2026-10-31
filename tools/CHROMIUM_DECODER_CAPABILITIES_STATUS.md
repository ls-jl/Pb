# Native MPP Decoder Capability Admission

## Reproduced Defect And Repair, 2026-10-25

`PenMppVideoDecoder::GetSupportedConfigs()` returned both H264 profile ranges
before checking Enabled, library loading or native H264 initialization. Only
HEVC had a real context probe. A packaged adapter/launch flag therefore sufficed
to report H264 hardware support even when that backend could not initialize.

The retained old-method sanitizer failure reports
`enabled=1 load_ok=0 ... expected=0 observed=2` in
`/srv/wpe-build/chromium-pen/logs/decoder-capabilities-20261025-ck-baseline-v2.log`.
It executes the actual production method with mocked loader/native boundaries;
it is not a device decoder failure or a whole-browser sanitizer result.

The method now returns no native profiles when disabled or loading fails, then
probes H264 and optional HEVC independently. Each context is destroyed before
the next opens and before library unload. A HEVC failure cannot remove usable
H264, nor does H264 failure hide usable HEVC. Existing profile/size/encryption
ranges and C ABI remain unchanged. The function adds no persistent cache;
direct repeated queries can retry a transient failure. This is not a promise
that Chromium's higher-level per-GPU capability cache refreshes without restart.

The new test injects this exact method into a sanitizer fixture and runs all64
enabled/load/codec/flag/API combinations plus transient retry. It checks returned
ranges, call counts, destruction order and at most one probe context live.
Loader/Chromium/MPP boundaries are explicitly mocked, not simulated hardware.

## Build And Payload Boundary

Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/decoder-capabilities-20261025-ck/`.
New raw engine SHA256:
`bef1fb786de1302ffb6bd19f3a766a1a93b862190b6e36340b8758cf842dedf4`.
The previous438 engine, build/source/dependency receipts and existing rollback
AMRs remain. Source replay is55 patches plus the fixed WebRTC dependency patch;
the sole production change is this embedder method, not another patch mirror.
The build uses6 jobs/one link and the production dependency gate checks11061
targets. No Content Shell/web-test dependency is introduced.

CPU/GPU runtimes:

- `pen-cpu-m150-bef1fb786de1-d4b435db5f0bca50`
- `pen-m150-bef1fb786de1-e3362602ead64e64`

Compared with their438 counterparts, both inventories differ only in
`pen_browser` and the engine notice manifest. Platform, JSAPI, MPP libraries,
licensed Mali bytes/notices, media/helper inputs, scoped-loading and session
policies remain unchanged. The new notice audit binds274 components/282 original
notice files. Source, ABI, closure, package and module-sanitizer checks pass;
this is not public legal/security clearance. The GPU ordinary AMR has no CDP,
capture endpoint, forced lifetime, test URL or WPE import; it remains **unverified
on hardware** while Y07 is offline. Do not replace the last qualified GPU result
with a CPU result or this build.

## Actual Orange CPU/VPU Regression

Two fresh timed diagnostic8450 cases on current Orange, not ordinary-package or
GPU acceptance:

- H264 High1280x720/B-frame local clip: actual PenMppVideoDecoder/MPP FD/library
  evidence,881 display callbacks; native reports progress through840+. Controlled
  source/decoded RGB error1 and retained NV12 header verification pass. Seven
  native120-frame copy windows average5.47ms total/3.37ms copy, maximum18.161ms.
  These are copy diagnostics, not whole-browser pacing or A/B performance proof.
- HEVC Main8: WebCodecs12 exact NV12 markers/timestamps/chroma; MP4 and MSE each
  decode60 frames with58 display callbacks/2 reported drops. Main10 and HEVC
  encoding remain unsupported; these are not silently turned on by probing.

Home cleanup is0.658/0.808s. Both receipts are restored=true, retain MiniApp and
kernel health, remove owned resources/app8450/forwarding and leave user/WPE data
untouched. No kernel, module, DT, volume, memory, refresh or media protocol change
is used to obtain these results.

## Actual Y02 Four-Direction CPU/VPU Regression

The first `y02-media-four` attempt remains failed/restored=true: no presented
session or media result, followed by independently observed backlight power4.
Do not call that an MPP failure or overwrite it with the repeat. The checked
existing wake helper verifies the actual rk805 power-key character device,
KEY_POWER capability and unheld key, emits one60ms DOWN/UP and observes4->0;
a second invocation emits zero events. Its hashed executable is removed. No
backlight/sysfs, persistent setting, input grab or foreground predicate is
written/bypassed. Y02 is left normally awake, not falsely restored to sleep.

Fresh `y02-media-four-v2` then passes on the same candidate AMR
`4be90e6c950cea46ea52457e66bc65bd81ae0241ed6985bf71ffae087ad9817e`:

| Relative Mode | Local Display Callbacks | RTC Decoded Frames | Echoes |
| --- | ---: | ---: | ---: |
| native |605|293|8|
| rotate90 |595|286|8|
| rotate180 |600|293|8|
| rotate270 |595|292|8|

All eight local/RTC cases require fresh native MPP output, complete owned FD and
library evidence, cached SHM output, CPU-without-Mali mappings and exact retained
scanout color/letterbox checks. They use Y02's936x280/270 calibration and
sitronix two-slot touch device, not Orange/Y07 coordinates. RTC is synthetic
canvas/oscillator in two same-browser peers, H264/Opus/DataChannel; it is not
independent sending, real capture or hardware encoding. Missing webpage hardware
statistics are not invented; native log/FD/library observations supply the
decoder evidence. These asynchronous counters are not a performance/optical test.

Actual72 transitions and restored native mode pass. Cleanup requests Home and
then sends an identity-checked supervisor TERM; its `signalled` receipt is not
independent proof that Home alone stopped media or met an orderly-exit deadline.
MiniApp216/birth89, boot/taint0, original modules and foreign applications remain; test8450,
owned processes/plane/forwards/fixture are removed. Y02 camera/microphone,
natural IME, HEVC and system-volume acceptance remain separate open scopes.

The later [active-media Home observer](CHROMIUM_ACTIVE_MEDIA_HOME_STATUS.md)
separately leaves RTC running and verifies Home-only shutdown on both Orange
and Y02 with this same candidate. Its zero-signal native-direction result does
not retroactively change the four-direction collector's `signalled` cleanup
receipt or certify GPU/long-run media shutdown.

## Validation And Limits

`npm test` and `npm run check` pass (existing optional cnpm recommendation).
Build/runtime/AMR notices, source replay and ARM64 ABI/closure checks pass.
Only four new packages' archive-verified expanded runtime/native copies are
pruned,2148556524 logical bytes. Sealed CPU/GPU AMRs, baseline raw engine,
source/SDK, canonical runtimes, failures and measurements remain.

Y07 stays USB/ADB-offline throughout; the earlier interrupted capture session's
cleanup is still unverified. This batch neither retries its fault nor closes
GPU/PM, post-fault soak, composition/selection SDK, heavy-page pacing, physical
tearing or public-security/source-delivery requirements. No permanent WPE
replacement, stock-module operation, kernel/DT/boot edit or paid-game test occurs.

| Retained Evidence | SHA256 |
| --- | --- |
| GPU ordinary AMR (hardware unverified) | `ffcd56095768d76a8b44c14a00656a2bba4c416c918f4bf609e53ed2503e77f7` |
| Orange H264 receipt | `a951205945c3c6999fac037a94c126d058fbf51bcba94bc3d61a7ded48cac977` |
| Orange HEVC receipt | `29001a775b878e9771e0e7dd9333070d2649ae92b0211bed7647092f177c0fc1` |
| Y02 first failed receipt | `55f3cffab6bae9333b67e06be0348fdcba839c29ce86b038b73dae618e6d49ce` |
| Y02 awake four-direction receipt | `0bda4d7fc168f40e32935d560f059090ba0b7f6c4b7056f904d10e838b063b61` |
