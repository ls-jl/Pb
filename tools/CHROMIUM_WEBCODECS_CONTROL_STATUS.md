# Native WebCodecs Control Matrix

## Scope, 2026-10-24

The new diagnostic executes real `VideoEncoder`/`VideoDecoder` APIs on the owned
local fixture, without camera/microphone access, RTC, uploads or saved media.
It reuses the55-patch diagnostic engine `540b040ad2f0...`, bridge `fa06c046...`
and AMR `d62a2942ab87835d45bef17bf40ffe3dc3a31384c93f4f01413dfa006a9aa1cb`.
No engine, Mali, MPP, frame/memory policy or installed WPE payload changes.
The package is diagnostic/development-only; that does not make licensed Mali
categorically private or clear the separate public/security/source gates.

For each CBR (`constant`) and VBR (`variable`) run, one JS encoder processes:

| Phase | Size | Requested Bitrate |
| --- | --- | ---: |
| 0 | 640x480 | 300000bps |
| 1 | 640x480 | 600000bps |
| 2 | 960x720 | 800000bps |
| 3 | 640x480 | 400000bps |

Each phase encodes six I420 frames, flushes, decodes through a fresh decoder,
and checks signed timestamps, exact dimensions and ordinal gray pixels. Known
packed RGB or planar luma is required, with the existing18-unit pixel bound.
Only a32x32 decoded rectangle is read, not an entire browser framebuffer.
Compressed chunks are capped at8MiB; a45s guard and bounded8s observation holds
close owned codecs on failure/navigation. Old callbacks cannot update a new
diagnostic owner. These are test-fixture bounds, not production memory policy.

The native runner checks actual codec library mappings, complete owned MPP FD
censuses, GPU/session identity,24 native encoded outputs and four6-frame native
decoder flushes per mode. Preference/support flags alone cannot pass. Phase
holds make observations possible; this is not a throughput or bitrate-quality
measurement. PSS+SwapPss remains under640MiB and MemAvailable above80MiB at each
sample, not continuously proven peak bounds.

## Initial Observer Failure

The first CBR run produces24 correct encoded/decoded frames, then fails the
observer's assumption of four decoder initializations. Its failed/restored
receipt/log/source snapshot remain untouched; it is not relabeled a passing run.

The pinned `DecoderTemplate::OnFlushDone` explicitly calls `InitializeDecoder`
after an explicit flush. Actual logs show `init -> flush6 -> reinit` on the same
GPU/thread, once per phase. The corrected reader requires exactly that ordered
triple four times, including DMA-BUF/low-delay fields; it does not simply accept
an arbitrary larger count. A private snapshot/hash binds the inspected upstream
source. Eight initializations do not mean48 decoded outputs or two browser
processes: the flushed output total remains24.

## Fresh Native-Direction Y07 Result

A second independent run completes both modes:48 encoded/48 decoded frames,
all eight phase configurations/timestamp/pixel checks, actual MPP library/device
observations and orderly close. Each mode's native encoder destruction count
is24; decoder flush counts are `[6,6,6,6]`. Post-close scope observations retain
Mali only in GPU/Weston, not Browser/Renderer/Zygote/utility. A separate replay
checks native log PIDs against observed GPU birth identities and original
fixture/source/payload bindings.

Receipt SHA256:
`ab2d0a3346624f07ffda6dc33ca0a00afca72bda95a4fa58dddbe9e783409b65`.
Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/webcodecs-controls-20261024-bx/`.
Initial failure is `y07/`; corrected fresh case is `y07-v2/`.

The actual JS fixture runs with mocked codecs under Node for CBR/VBR, resize,
close, stale callbacks, malformed output, pixel failure and timeout. Python
tests execute the real validators/controller guard/dispatch and reject partial
native output, fallback, wrong owner/order and wrong pixels. These are not
whole-engine/driver sanitizer tests. Full `npm test` passes, log SHA256
`3d7a50489565acc1dbf0868fc09dbf9a6145a7e5683a453759c670bee9e4fc1a`;
environment check retains the existing optional cnpm advisory. Runtime ABI and
dependency closure pass; all new test code stays outside formal AMRs.

The owned8450 app, processes, fixture and forwarding are removed; original
MiniApp/kernel/modules/WPE/user data remain. No cloud-game time is used.

## Four-Direction Followup

The runner now permits the existing real72-restart rotation matrix when
`--media-native-only` is omitted. The same strict codec checks, fixture and AMR
are reused; no four-direction claim comes from changing an outcome label on a
native-only case. Guard/dispatch/outcome tests cover both scopes and prohibit
combining unrelated capture/performance/IME actions.

The first four-direction attempt is failed/restored **before codec testing**:
browser readiness exists but scene/input admission stays blocked. Independent
reads find backlight power4 and brightness0. One existing, source/ABI-verified
`rk805 pwrkey` tool sends a60ms press/release only while the display is off;
power becomes0/brightness5 and the tool is removed. No sysfs setting, permission,
scene gate, kernel or module is forced. The failed receipt remains unchanged.

A new awake run completes all four real orientations:

| Relative Mode | Panel | Absolute Output | Toolbar | Native Encode/Decode |
| --- | --- | ---: | ---: | --- |
| native | 568x1210 | 180 | 80px | 48/48 |
| rotate90 | 1210x568 | 270 | 44px | 48/48 |
| rotate180 | 568x1210 | 0 | 80px | 48/48 |
| rotate270 | 1210x568 | 90 | 44px | 48/48 |

All32 phase configurations pass:192 encoded/192 decoded frames, exact signed
timestamps/dimensions, and gray samples with maximum error0.548 under the
unchanged18-unit bound. Eight encoder destruction counts are24; each mode has
four six-frame decoder flushes with ordered same-thread reinitialization.
Four distinct GPU birth identities reflect controlled rotations; each remains
stable within its two codec runs. Post-codec Mali mappings remain only in the
owned GPU/Weston processes and inside the licensed bundle driver directory.

The separate replay reexecutes real validators on retained raw observations,
matches native log PIDs to held-phase GPU identities and verifies frozen inputs.
Receipt SHA256:
`5f1db50bd805a1ecff3ca8d7ef2a41eb686d0a3b2fbb981284eadbe827650dd1`.
Evidence root:
`/home/ls-jl/dictpen/chromium-artifact-archives/webcodecs-four-20261024-by/`.
The asleep failure is `y07/`, wake is separately recorded, and the fresh awake
case is `y07-awake/`. Full `npm test` passes, log SHA256
`16127487c9fe852af382a5350e58c928df5340f7a1fc82bb4402df60e3824d89`.
An initial host outcome test incorrectly searched only top-level AST statements;
it is corrected to include the enclosing try block before final acceptance.
The environment check retains its existing advisory; runtime payloads remain
unchanged. Final live checks find both original MiniApp PID/birth identities,
taint0, no owned browser/app/forward, closed capture routes and suspended Y07 GPU.

Reproduce with an explicitly awake measured Y07, a new output directory and the
source/manifest-matched artifacts:

```sh
python3 chromium/tests/miniapp_rotation_trial.py \
  --serial "$Y07_SERIAL" --device-profile y07 \
  --archive "$CONTROL_AMR" --output "$NEW_DIRECTORY" \
  --gpu-actions --media-actions --webcodecs-controls \
  --fixture-directory "$BOUND_FIXTURES" --capture-tool "$MATCHING_CAPTURE"
```

Add `--media-native-only` only for the separately labeled native subset. These
controls do not play the fixture MP4 or start RTC/capture, despite reusing that
runner's fixture transport. Do not clear a scene gate to bypass asleep/covered
input protection. Codec pixel checks are offscreen; the base geometry/scanout
checks do not turn them into physical video-quality or input-latency evidence.

## Remaining Boundaries

The later case closes the four-direction Y07 GPU control matrix, not Orange
encoding, camera, chroma quality, HEVC encoding, physical video output,
sustained resources, frame pacing, public/security or full adaptation. Actual
VBR rate-control quality/quantization is not inferred from a low-entropy gray
stream. The earlier intermittent RTC rate rejection stays independently open;
these legal WebCodecs controls are not proof of its cause or repair.
