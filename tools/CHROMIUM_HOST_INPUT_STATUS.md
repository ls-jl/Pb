# Chromium Host Input Integration

## Implementation

This batch starts from `bfaf793`. It does not change the WPE package, database,
Cookie store or default engine. New Chromium tests still use appId 8450 and the
native supervisor; no run.sh or diagnostic MiniApp broker is used.

- `setBrowserVisible({workdir,session,visible})` accepts only the integration
  app. An owned 0700 directory and 0600 lock protect session checking and atomic
  permission publication. Old session IDs cannot modify a newer gate.
- Start publishes a blocked gate. The real frame publishes permission only
  after matching native UI presentation; hide, teardown, stopping and keyboard
  opening block it. Unchanged state is deduplicated to avoid repeated fsync.
- The seat still verifies upper-plane alpha and cancels/suppresses contacts on
  uncertain visibility. It does not grab evdev, enumerate fallback nodes, pause
  MiniApp or modify the framework's plane.
- Touch config comes from `device.tp`, resolved absolute touch rotation and
  `tp_xoffset/tp_yoffset`. Evdev supplies actual axis and slot ranges. Uncropped
  axes retain controller ranges; nonzero crop offsets require a fitting native
  pixel-sized region. Unsupported/negative cropping is refused, not guessed.
- On this device that produces x=113..378, y=0..960, five slots, rotation 270,
  panel 960x266, without hardcoding those bounds into the production seat.
- Native IME activation completes after physical release. Movement over 8px,
  cancellation or a second contact invalidates the candidate. DOWN/focus alone
  cannot open the keyboard during a drag/control-center gesture.
- The MiniApp bridge blurs the native textarea before removing it. Strict UUID
  filtering, native TextInputClient editing and terminal verification remain.
- Private test flags: `--touch`, `--diagnostics`, `--capture`, LAN `--test-url`,
  and `--keyboard-backend=auto|textarea|global`. Ordinary packages do not enable
  CDP. Test fixtures are hosted independently, not embedded into the AMR.

## Evidence, Including Failures

Host tests exercise actual calibration, evdev, cancellation, gate/filesystem and
lifecycle code with ASan/UBSan. Native compilation, source/17-patch replay,
production dependency gate, archive hash validation and ARM64 ABI/closure pass.
Full npm test passes, including permission deduplication, stale session rejection
and blur-before-unmount ordering. This is not full Views sanitizer coverage.

The first trial accidentally selected an existing x86-64 diagnostic binary.
It was stopped and restored, not counted. The collector now cross-compiles and
ABI-checks the real injector source before deployment.

The first auto-keyboard trial then failed: global returned a new UUID while the
visible IME retained an older session/text. The old callback was correctly
ignored, not accepted as this field's input. Cleanup restored the actual home
screen. Evidence `native-touch-20261014-b` remains a failed trial.

Two subsequent bounded CPU trials passed on serial MEB0400008900794, actual
aarch64 first SKU, kernel 5.10.160:

- `native-touch-20261014-c`: explicit global A/B. Real Q/confirm produces `q`
  in the native focused web input; no DOM setter or fabricated response.
- `native-touch-20261015-d`: default auto, fresh capability probe (the folder
  name is an artifact ID; device logs date October 14). Textarea is tried first,
  times out, then global opens. Confirm matches its new UUID; native verification
  reports sequence=1, terminal=1, units=1 and value `q`.
- In both: button taps are trusted, drag scroll increases by about 138-140px,
  two contacts are observed, a tap while control center is covered produces no
  web DOWN/click, and a tap after closing works. Drag/control-center steps do
  not add keyboard requests. Captures prove the control center was actually open.
- Auto trial first-presentation times 0.891/0.965s and Home cleanup 0.531/0.551s
  are functional timing samples, not a three-run performance acceptance.
- MiniApp PID/birth remain 1829/1331 and unpaused. Owned browser/compositor,
  IPC, forwards, temporary transfer files and test install are cleaned up;
  no GPU module is loaded and kernel taint remains zero. The fixture HTTP server
  is stopped. No Douyin or cloud game is opened.

Raw receipts/captures remain private under `/srv/wpe-build/chromium-pen/logs`.
Passing auto candidate:
`/srv/wpe-build/chromium-pen/packages/miniapp-h63tels6/8001779591038450.1_0_0.amr`,
SHA256 `f034f93333377e6322902cb3b7d9b05f2429c5bdefa8a410f8f9e14a0b3163d1`.
Runtime `pen-m150-e35d06baead5-37d5ffb4`; staged JSAPI SHA256
`d676704580c8ffadbdd19b0cd9ce426bd600ebe1ad698191ba9eb105adfe7a7d`.

The auto pass follows explicit blur and a successful global cleanup test. It
does not prove every stale-IME scenario was caused only by missing blur, or that
all firmware can reliably release a failed textarea backend.

## Remaining Acceptance

The subsequent `CHROMIUM_TOOLBAR_GESTURE_STATUS.md` records production gesture
integration and first-SKU CPU/Fullscreen/switch evidence. Other directions,
GPU, startup-admission reliability and broader input/IME tests remain separate.

Full goal remains active. The upper-plane reader costs about 7ms on this SKU;
its active/idle CPU and leading-edge input impact need profiling and improvement.
Opaque-state tests do not prove zero web delivery throughout every opening
transition. Held-contact cancellation has host/older diagnostic proof, not yet
this complete package's hardware stress acceptance.

Triple-two-finger toolbar gestures, GPU/scoped input, four hardware directions,
second SKU, textarea-capable firmware, Chinese/empty/delete/selection and OOPIF
in this host and all original functional/media/data/
performance gates remain. Do not silently choose global for all devices or relax
UUID matching to mask a failed session. Public safety/license gates are unchanged.

The later `CHROMIUM_IME_EXTERNAL_CLOSE_STATUS.md` records twenty actual
cancel/confirm cycles in one CPU/global session. Natural foreground return and
request cleanup pass; externally completed IME dismissal remains failed and
must not be promoted by that result.
