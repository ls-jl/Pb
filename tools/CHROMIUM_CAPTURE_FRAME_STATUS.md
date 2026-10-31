# Real Cross-Process Frame Capture Ownership

Current [permission-isolation follow-up](CHROMIUM_FRAME_PERMISSION_ISOLATION_STATUS.md)
binds same-engine four-direction CPU capture/observer evidence and a separate
active-Home case from2026-10-25. The older evidence below retains its own scope.

2026-10-20, follow-up to `CHROMIUM_SYSTEM_CAPTURE_STATUS.md`, based on
`085dfdb`. This adds real source ownership across two documents, not another
consent-only probe. Scope is **diagnostic CPU/native-direction X7**, not ordinary
no-debug, GPU, portrait, second-SKU or public-release acceptance.

## Implementation

External `capture-frame.html` is never packaged. Parent127.0.0.1 and child
localhost share loopback port49153 but are different sites/origins. The iframe
explicitly delegates camera/microphone policy to its one child origin. Message
origin, contentWindow and a new32-hex token isolate metadata across recreation.
Target.getTargets verifies actual iframe targets before/after replacement,
not merely a DOM iframe. Every capture request uses physical touch and native
consent, not CDP user-gesture emulation.

The parent counts real PDM audio samples; the child counts/ closes advancing
camera VideoFrames. No media is saved or sent and audio output remains zero.
Timeout is an error, never Stop success. Native grants, physical activation,
foreground freshness and source ownership are unchanged. Sealed system discovery
selects devices; test device-path sidecars are absent.

`--capture-frame-actions` requires the measured meb system-AV path, one round
and orderly cleanup; encoding, Y07 and legacy-provisioning combinations reject.
This collector explicitly uses CDP and an owned DRM lease. It cannot replace
the earlier ordinary-package no-debug evidence.

## Failed Draft And Repair

`capture-frame-meb-20261020-a` remains failed/restored=true. Parent/child grant
separation and removal of a real camera child work, but a recreated child click
misses. Its first metadata describes a300px viewport/button on row two while
the containing iframe has become900px. No request reaches that child's handler.

The fixture now republishes on real resize; the collector waits for child
innerWidth/innerHeight to match the parent iframe. No blind delay, permission
bypass or production touch modification was added. Actual-script tests cover
300->900 geometry, foreign/stale messages, untrusted input, pending deduplication,
samples/frames, setup/invalid-timestamp failures, close and timeout. Negative CLI
tests confirm invalid frame-trial combinations fail before any device operation.

## Actual Results

X7 `MEB0400008900794`, AArch64 Linux5.10.160/#5,960x266/270 degrees.
MI6 is inventory-only. Passing `capture-frame-meb-20261020-b` records:

| Operation | Observed result |
| --- | --- |
| Parent mic allowed; child mic denied | Separate child prompt, parent continues beyond60416 samples |
| Live child camera physically removed | Seven960x720 frames, browser camera FD closes; parent continues beyond284672 samples |
| Recreated OOPIF denied camera | New target/token and fresh prompt; camera stays closed, parent exceeds509952 samples |
| Native Stop across two documents | Native `removed=2 stops=2`, both tracks end, camera FD closes, PDM/route off |
| Fresh consent then Home |69632 parent samples/seven child frames; orderly host_stop143, cleanup0.588s |

Counters are not FPS/acoustic measurements. FD scanning adds observer overhead;
stop latency and the1.186s diagnostic-ready observation are not performance
promotion. The CPU camera utility's optional context-provider failure log remains;
real V4L2 frames establish this path, not EGL success or that log line.

Receipt and independent final reads verify no browser/Weston/supervisor, PCM
closed, MIC OFF, unchanged camera format/MiniApp birth, no modules/forwards,
and unchanged existing taint4096. Fresh8450 is removed. WPE8449/user stores stay
untouched; no module operation, harness mixer write, camera reconfiguration,
power-setting change, paid game or external-site test occurs. The display was
already awake, so no wake helper was used.

## Identity

Private root `/srv/wpe-build/chromium-pen/`:

| Evidence | SHA256 |
| --- | --- |
| Failed `diagnostics/capture-frame-meb-20261020-a/receipt.json` | `08accd2370ee597bfdd875c201b00a2db5a277a17dcf3738f5413bfd86bca2af` |
| Passed `diagnostics/capture-frame-meb-20261020-b/receipt.json` | `77e3638e5853973a44b9cce2c9a913bee96b73964ec16172067064f464405bea` |
| `packages/miniapp-yer6fy0m/8001779591038450.1_0_0.amr` | `e214aa08b5578fd90e5a8fe10bfd5b4560b97fe370ae58843a167d3900067616` |

Engine28bd7bffbc6c, corrected runtime3b54c955 and JSAPI087983f91f0b are unchanged
from the ordinary report. This distinct AMR enables diagnostics,600s lease and
the explicit frame-fixture URL. External fixture and collector hashes are bound
in its receipt. No engine/driver rebuild was required; old ordinary receipts
are not reassigned. The failed draft hashes do not describe the final source.

Full `npm test` exits0 with `check_repo: all checks passed`, including actual
fixture execution and the new CLI rejection test. Private log
`logs/capture-frame-npm-20261020.log` SHA256:
`d9af5f9db43c294864d9fdf40fa08126481f6dde5054f5b53e2629b7ee572de6`.
AMR assembly/ABI checks pass with the existing optional theme/native-module
warnings; this is not a warning-free package or an additional engine build.
The passing receipt's collector/fixture hashes match current source.

```sh
python3 chromium/tests/miniapp_session_trial.py \
  --serial MEB0400008900794 \
  --archive /srv/wpe-build/chromium-pen/packages/miniapp-yer6fy0m/8001779591038450.1_0_0.amr \
  --output /srv/wpe-build/chromium-pen/diagnostics/<new-owned-trial> \
  --touch-actions --capture-av-actions --capture-frame-actions \
  --capture-source system --rounds 1 --require-orderly-stop \
  --media-fixture-directory chromium/tests/fixtures
```

Admission requires fresh8450, no other browser/server and no concurrent manual
touch. Ordinary no-debug OOPIF, four-direction/current-GPU/Y07 capture,
independent-peer media, IME selection/composition, matched-kernel hardware,
sustained performance and source/license/sandbox gates remain open. Full goal
stays active; this does not complete the browser or approve public release.
