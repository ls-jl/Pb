# Native IME Constraints And Frame Ownership

## Remaining Y07 Selection And Composition Interface

The current Y07 path in `CHROMIUM_Y07_ADAPTATION_STATUS.md` transfers a
collapsed UTF-16 caret and verifies real Chinese candidate commit, but it does
not transfer a noncollapsed range or expose inline composition metadata. Those
requirements remain open, not accepted by the older constraint tests below.

The local published textarea API provides `getCursorPosition` and
`setCursorPosition(index)` plus complete-text getters/editors, but no documented
range setter or composition contract. The user confirms no native
HaasUI/GreenUI InputConnection/Textarea SDK headers or source are available.
The repository's extension SDK is not that native widget interface; Android
InputConnection sources elsewhere on the workstation are not interchangeable.

Do not guess a firmware vtable or replay private IM_PANEL messages. Likewise,
projecting only the first insertion over a selected range while leaving the
external editor's old text intact is not a correct solution: subsequent
backspace/caret operations can act on a different state. A verified interface
or a fully validated editor synchronization design is required before these
gates can be closed. Global-only firmware still offers final complete text,
not an invented stream of composition events.

`CHROMIUM_IME_LONG_TEXT_STATUS.md` separately repairs the shared global wrapper's
4096 maxlength ceiling and verifies natural5000-to5001 edits on native X7 CPU.
It does not close the selection/composition requirements above.

## Verified Baseline

`native-ime-limits-baseline-20261015-a` reproduces a real confirmation failure
on the first ARM64 SKU: HTML maxlength is 4, native sends unlimited (-1), and
physical system-keyboard Q/Q/confirm produces `abcq` in the page. Native waits
for `abcqq` and completes failed/value_not_verified. The failed receipt is
retained; no real user text is involved. Test resources are released afterward.

## Implementation

Patch `0190-pen-native-text-input-constraints.patch` adds versioned native IME
metadata: UTF-16 maxlength and the focused local-frame token. Text controls
receive their HTML limit; number/contenteditable remain unlimited. The token
and node ID prevent borrowing state from a previous frame or element. A focused
maxlength attribute change schedules one normal state update, not a poll.

The public getter returns an owned snapshot only when current focused RFH,
active widget, frame token and node match. Pen NativeKeyboard consumes that
getter, never DOM JavaScript. Its final expected value comes from an edit-range
projection, retaining the unchanged tail and avoiding split surrogate pairs.
External-editor hints do not truncate an initially over-limit script value or
zero-limit field merely because it received focus; native constraints remain
authoritative.

ASan/UBSan revealed a second issue in the first stateless projection: repeating
an over-limit Unicode complete state could fill a leftover gap differently.
The production projector now remembers only verified raw/max/result triples,
and reuses them only while the current native value still matches. Changed
text, limit, request or target invalidates that reuse. Deterministic generated
UTF-16, unchanged-tail, over-limit deletion and replay tests pass. This does not
constitute textarea-firmware integration acceptance.

## Device Acceptance

First ARM64 SKU, CPU-clean runtime, native 960x266, actual global system keyboard:

- `native-ime-constraints-main-20261015-b`: seven natural confirmations cover
  fixed/dynamically tightened maxlength, initially over-limit and zero-limit
  values, 11-digit telephone, six-digit OTP retaining leading zeros, and number
  inputs whose DOM maxlength attribute must not constrain them. Dynamic 8-to-4
  tightening while the keyboard is open confirms once with native_limit_verified.
  Over-limit/zero-limit no-ops preserve initial text and emit no native input.
- `native-ime-constraints-frame-20261015-c`: repeats all seven in a verified
  cross-site OOPIF (a distinct origin alone is insufficient). A separate explicit
  protocol-peer case sends one over-limit emoji state twice plus a final commit:
  accepted text remains five UTF-16 units and exactly one trusted native input
  event occurs. The real keyboard is then naturally cancelled; its late callback
  does not alter the confirmed result. This peer case does **not** accept the
  textarea backend or natural incremental firmware behavior.
- `native-ime-constraints-controls-20261015-a`: four natural confirms/four cancels
  cover password, multiline textarea, formatted contenteditable and closed
  ShadowRoot. Rich append/backspace preserve the original strong node. Foreign
  session updates/cancels and sessionless confirm do not change the current field.
- Ready observations: 0.867/0.917/0.846s; orderly Home cleanup:
  0.750/0.763/0.583s. These are functional observations, not performance claims.
  All receipts report restored, taint zero and no remaining owned modules.
  Stock MiniApp PID/birth 1844/1314 remains running; plane 75, test application,
  browser processes, forwards and fixture servers are released.

The first main collector attempted the next tap before authoritative foreground
permission returned. It now waits for a fresh input-gate enabled/clear signal,
not a forced gate or a sleep; the failed receipt remains. An initial OOPIF trial
failed its pre-input geometry assertion; geometry and child readiness are now
recorded explicitly. That failure is not retrospectively counted as a pass.

## Firmware Numeric Layout

Isolated observe-only probes use the published Number hint, no browser/JSAPI,
no external close calls or close timers. This firmware still opens QWERTY;
its visible `123@#` control reveals digits. Phone/OTP tests naturally toggle
that layout, type and restore letters before confirmation. The browser passes
Number correctly; automatic numeric layout on this firmware is not claimed.

## Build And Artifact Identity

Local six-job/one-link compilation, 20-patch replay, explicit overlay, production
dependency audit, full npm test, native sanitizers, 75 AArch64 ELF ABI/closure
and native-launcher negative tests pass. The embedder was explicitly restaged
and rebuilt after the initial transport build; no intermediate stale overlay
was assembled. Startup remains browser-spawn/browser-supervisor ELF, never run.sh.

- Runtime: `pen-cpu-m150-a9c3e5100cc2-ba0caed1`.
- Unstripped engine SHA256:
  `a9c3e5100cc26103933de2b0b5480c8439db29c88574c12baf5070809c88aa4c`.
- Stripped engine SHA256:
  `a38dd1f2bb6feb75bd97ca43c5fe271e83af37ac0c43a236439eadab5315a9ab`.
- Patch SHA256:
  `3ef45a77398579276d8dcfd66ae048a6e400c2d6215115f27ded70ccff503281`.
- Final fixture SHA256:
  `ebf171485388dd7ef23e446638afb6e43f2c130d3239a3720664740ae885f3f1`.
- Main AMR SHA256:
  `ae8c2b1b4bae479f94ef31374dfdf677f870df59de5ff0060f843dfa095989ea`.
- OOPIF AMR SHA256:
  `2fd3f494995c6662751744a403874b9e2c040dc5a4668acc399ab0bf48757595`.
- Controls AMR SHA256:
  `b19b0db087cfa9aab36b58291f0521da322d8d1fae91d43f2a6a05a996338aca`.

Private artifacts, raw receipts and the earlier failed baseline are retained
under `/srv/wpe-build/chromium-pen/logs`. WPE 8449/data remain unchanged. Arbitrary
caret/composition transfer, textarea-capable firmware, another SKU, GPU/portrait
IME and comparative performance remain unaccepted by this CPU-only batch.
Firmware external-close behavior remains a separate unresolved gate. The full
adaptation goal stays active; these results are not public-release approval.

The subsequent same-engine Mali/native acceptance and local RTC regression are
recorded separately in `CHROMIUM_GPU_IME_STATUS.md`; they do not broaden this
CPU trial's original evidence or accept portrait/another firmware.
