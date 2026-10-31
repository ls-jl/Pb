# Current X7 Capture And Awake Admission

2026-10-19. Bounded native-direction CPU/VPU tests on verified AArch64 X7
ending0794, Linux5.10.160/#5,960x266/direction270. MI6 is not a target.
WPE8449, user stores, kernel and GPU modules remain unchanged. This advances
capture/codec acceptance, not public release or ordinary-package enablement.

Later ordinary-package enablement has its own new engine/runtime, no-debug
receipt and limits in `CHROMIUM_SYSTEM_CAPTURE_STATUS.md`. Nothing below is
retroactively reassigned to that artifact.

## Failed Evidence And Diagnosis

`capture-codec-meb-current-20261019-a` and `-b` pass24-frame native H264
WebCodecs encode/decode but fail before physical capture: native input never
becomes clear. They remain failed complete trials, not passes.

The new read-only JSAPI diagnostics show the known Falcon page focused, but
`focusRendered=0`, empty `windowTypes` and pages=0. An independent read finds
backlight `bl_power=4`. The pinned WindowManager returns no renderable windows
when its visibility flag is false. Normal wake restores one rendered/focused
page, foreground=true and CLEAR with the same adapter. No ABI/role allowlist,
capture freshness, permission or foreground predicate was relaxed.

Do not treat every `unknown_or_unfocused_window` as a missing ABI or add sleeps
or bypass flags. Inspect actual focus/renderable diagnostics and display power
first. Unknown windows and genuinely background pages remain denied.

## Normal Wake

Firmware `send_event rk8xx_pwrkey` fails255 here: it searches for that literal
name, while the actual driver is `rk805 pwrkey`. Checked ADB status exposes the
error; its release attempt also finds no device. It emitted no event.

The explicit `tools/diagnostics/evdev_wake_key.c` verifies the actual character
device, name, KEY_POWER capability and unheld key. An awake display is a no-op;
only observed off state4 permits one60ms DOWN/UP. After attempting DOWN,
error/signal paths attempt UP. Success requires newly observed awake state0
within a bounded100-poll/20ms-delay budget. No sysfs,
settings, private framework calls, grabs or background wake loop are used.

Real X7 evidence records4->0, paired release, then zero key events on a second
invocation. The display is left normally awake, not falsely called restored to
its initial off state. The temporary executable was hash-checked, later proved
unmapped and removed. The helper is not packaged. Actual C syscall-boundary
ASan/UBSan tests cover held/foreign keys, awake/invalid states, partial writes,
interruption during hold and bounded failure.

## Browser Results

With the display awake, `capture-codec-meb-current-20261019-c` passes:

| Path | Observed result |
| --- | --- |
| WebCodecs H264 | 24 encoded/decoded frames, signed timestamps, exact synthetic NV12 markers and close/reopen |
| VP8 recording | 33 decoded frames,151552 decoded audio frames,51359-byte RAM blob |
| Native H264 recording | 32 decoded frames,147456 decoded audio frames,29821-byte RAM blob; actual MPP output/destruction |
| VP8 local RTC | Connected peers,14 decoded frames and88064 decoded audio frames |
| Native H264 local RTC | PenMppVideoEncoder/power-efficient=true, ExternalDecoder(PenMppVideoDecoder), advancing frames and79872 decoded audio frames |
| Recorder source end | Paused recorder finalizes once on native Stop without page recorder.stop(); restart isolation passes |

Each physical source requires native per-document camera+microphone consent.
The unchanged960x720 NV12 source is adapted to640x480/10fps; no ISP format/rate
or sensor control changes. Recording/playback are RAM-only, no camera preview
enters saved screenshots, and audio output is zero. RTC is same-browser
loopback, not independent-host sending, acoustic quality or sustained throughput.

`capture-av-meb-current-20261019-d` separately passes Deny, ungestured refusal,
independent audio/video stops, native Stop, control-center revocation, owned
CameraService loss, owned AudioService loss and Home with both devices live.
Every positive phase requires >=5 video frames and >=4800 audio frames. The
other device continues after one stops/fails; PCM/route follows the remaining
mask. Emergency fixture timeout never substitutes for native Stop.

Both successful trials exit0/restored=true, with orderly Home cleanup0.637/0.627s.
Camera format, stock MiniApp/CaptureFrame/rkaiq births and existing taint4096
are preserved. Encoder sessions are empty, capture PCM closed, MIC OFF, plane75
detached; app8450/registry/temporary processes/forwards/tools are removed.
No module operation or phone deployment occurs.

## Frozen Inputs And Validation

Paths are relative to `/srv/wpe-build/chromium-pen/`:

- Unchanged engine SHA256: `f816c9e05dc9ee35d1034054c55b463365b495272f3344a73a15181d80a12ce1`.
- CPU runtime: `runtimes/pen-cpu-m150-f816c9e05dc9-7f5cd275`.
- Diagnostic JSAPI SHA256: `087983f91f0bdcf2cc67ee1cafe50fad1487cf13d7da1f6a009a757e2afa6701`.
- AMR: `packages/miniapp-u2y22prh/8001779591038450.1_0_0.amr`, SHA256
  `541b58a84a9687f74c51e506811876805ee14808003a5d65dbd1d379975fc704`.
- Encoding: `diagnostics/capture-codec-meb-current-20261019-c/receipt.json`, SHA256
  `e95ab91822dd5f632f4f466d85be86dc8998ef752b7796717a2a8c64d9e22464`.
- AV ownership: `diagnostics/capture-av-meb-current-20261019-d/receipt.json`, SHA256
  `e5c13695f4152139724b313c70160f01dfcde6e9e1ca5d8b928eba31a4264944`.
- Independent cleanup: `diagnostics/x7-current-capture-cleanup-20261019.json`, SHA256
  `cb6b22dafa0e30008f6982fb06d67aff0d1679d0c50e8c220c7eaae0506417b7`.
- Full tests: `logs/scene-wake-npm-20261019.log`, SHA256
  `989b2ba11e28c90b1b6080937d7537bd7dabc018087be6727243579f17281256`.

JSAPI was rebuilt locally with six jobs and passes AArch64/GLIBC<=2.36 and
GLIBCXX<=3.4.29 checks; runtime/provenance/AMR validation passes. Host tests run
actual observer/scene and wake-helper sanitizers, not a sanitizer-built Chromium.
`npm run check` exits0 with the existing optional cnpm/deprecation warnings.
New focus/type fields are diagnostic-only and never grant input.

Four newly expanded runtime copies were checked against every retained AMR
file before pruning973327412 logical bytes; record
`diagnostics/capture-codec-meb-staging-prune-20261019.json`. AMRs, receipts,
canonical runtime, source/SDK and WPE rollback remain.

## Continue Without Repeating The Loop

Check serial/architecture, fresh8450 registration/data, idle encoder and measured
capture topology. Ensure normal display wake; never force scene CLEAR. Use the
AMR above with `miniapp_session_trial.py --device-profile meb --rounds 1
--touch-actions --capture-av-actions --require-orderly-stop` and current
`chromium/tests/fixtures`. Add `--capture-encode-actions
--capture-hw-encoder-actions --capture-auto-finalize-actions
--capture-paused-finalize-actions` for the encoder matrix. Always specify the
serial/archive/new output/fixture directory and verify cleanup.

Ordinary-package per-origin capture/device selection, OOPIF capture, owned camera
negotiation, independent sending, long/performance/four-direction coverage and
repaired-current Y07/GPU acceptance remain open. X7 still has no Mali node;
HEVC encoding is unsupported, and WebAudio-only RTC silence remains separate.
Kernel ABI, corresponding-source, license/patent and sandbox/public-release
gates are not closed by these tests. The full adaptation goal remains active.
