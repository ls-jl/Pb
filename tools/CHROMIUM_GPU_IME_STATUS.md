# Mali Native IME And Same-Engine RTC Regression

## Scope

This follows `CHROMIUM_IME_CONSTRAINTS_STATUS.md` with the exact same 20-patch
engine, not an older GPU binary. Production code and GPU policy are unchanged
by this follow-up. The explicit test fixture adds a small WebGL surface; the
collector checks GPU composition, animation progress and actual process maps
both before and after the native IME matrix. Fixture JavaScript observes the
test inputs; it does not discover or write production input targets.

## Native Input On Mali

`native-ime-gpu-constraints-frame-20261015-a`, first ARM64 SKU, native 960x266:

- Actual global system keyboard, configured evdev and a verified cross-site
  OOPIF exercise seven natural confirmations: fixed/dynamic limit, existing
  over-limit/zero-limit text, phone, OTP and unconstrained number input.
- Tightening maxlength from eight to four during the real editor session
  commits the accepted value once with native_limit_verified. Existing values
  are not truncated merely on focus; OTP leading zeros remain.
- An eighth explicitly labelled protocol-peer case repeats the same over-limit
  Unicode full state as two updates and one commit. Exactly one trusted native
  input occurs and the accepted result remains five UTF-16 units. Natural late
  keyboard cancellation does not alter it. This does not accept natural
  textarea-firmware incremental input.
- GPU composition remains enabled before/after the matrix. WebGL reports
  ANGLE (ARM, Mali-G52, OpenGL ES 3.2); frame counters advance 33 to 92 and
  1978 to 2036 in the two bounded observations. These counters establish live
  animation, not comparative presentation FPS or input-to-scanout latency.
- Mali maps only in GPU/Weston, not Browser, Renderer, Zygote or utilities.
  Ready 1.636s, orderly Home cleanup 0.962s; MiniApp stays running throughout.

## Same-Engine Receive-Only Media

`native-ime-gpu-receive-20261015-a` uses only local canvas/oscillator tracks
and PeerConnection/DataChannel loopback, never live sites or cloud-game time:

- Both peers reach connected. H.264 decoded and display-callback counters reach
  336; received/echoed DataChannel messages are eight each.
- Opus packets advance 22 to 1172, decoded RMS remains above 0.001, the audio
  context and actual firmware ALSA playback route stay running.
- Owned GPU PID 2008 maps the private MPP plugin/library and opens mpp_service;
  decoder progress logs reach frames 120/240/360. This is actual browser decode,
  not a standalone probe. Webpage hardware-identification stats remain normally
  redacted rather than granting local capture to reveal them.
- Composition stays enabled and Mali scope stays restricted to GPU/Weston.
  Minimum sampled MemAvailable is 325008KiB. No memory/performance comparison
  is inferred from this short functional trial.
- Ready 1.551s, orderly Home cleanup 0.985s. Children, owned plane 75, modules,
  forwards, fixture server and test installation are released first.

## Build And Cleanup

Runtime `pen-m150-a9c3e5100cc2-8beb35f5` passes 85-ELF AArch64 ABI/closure,
source/overlay/patch identity, native-launcher rejection tests and full npm test.
The engine hashes are recorded in the preceding constraints report. Native
startup remains browser-spawn/browser-supervisor ELF, never run.sh.

- GPU IME AMR SHA256:
  `83dd2274e9b2178881e6adf84452d944fcbcba4b031cc1f83fe18a0a54ee7fe8`.
- GPU RTC AMR SHA256:
  `12b289cd7e41ec0fd25b5e727662f6feabf8643445f760e5e895a16d66ed7c8d`.
- GPU IME fixture SHA256:
  `b3c14874494a41f1804e2f7a5401c2e039fdb748deef739535f09b45e6af7f62`.

Raw receipts and artifact stages remain private under
`/srv/wpe-build/chromium-pen`. Both trials return the same stock MiniApp
1844/1314, with no owned module remaining. Loading unsigned test modules leaves
the expected taint 4096; it is not manually cleared. After proving all owned
resources released, one ordinary reboot restores stock MiniApp 1826/1316 and
taint zero, recorded in the RTC trial's recovery.json. WPE 8449/data stay intact.

After all tests finish, five fully hash-verified AMRs/receipts and canonical
runtimes are retained. Only their duplicate generated assets and Falcon assets
are removed after comparing every file with its archive, reclaiming 2598508316
logical bytes. `native-ime-validated-stage-prune-20261015.json` records the exact
allowlist and archive hashes; no source, native library or user data is removed.

## Remaining Gates

These results accept first-SKU/native/global IME correctness on Mali and short
local MPP/RTC reception only. Portrait/other rotations, a second SKU, real
textarea firmware, arbitrary caret/composition transfer, long-running games,
comparative frame latency and memory remain separate. No-sandbox development,
the private disputed MPP plugin, official CPU/VPU integration and public-release
review remain unresolved. The overall adaptation goal is not complete.

The following batch's first-SKU four-direction plain-field/global IME evidence
is recorded in `CHROMIUM_ROTATED_IME_STATUS.md`, without retroactively expanding
this native/OOPIF trial or claiming other firmware/selection acceptance.
