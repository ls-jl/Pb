# Y02 Keyboard Latency Investigation, 2026-11-05

## 2026-11-06 Follow-Up

The older measurements below are historical, not acceptance of the current
keyboard. This follow-up targets English input as well as Pinyin:

- Native keyboard buttons receive raw touch through the existing widget
  pre-target observer. A key commits once on release, retaining a weak target
  through the contact; leaving its bounds, host blur, cancellation, multi-touch,
  disabled state or destruction cancels it. Recognizer and touch-derived mouse
  echoes cannot duplicate it. Preview/candidate gestures are unchanged.
- Do not override `views::View::OnTouchEvent`: it is final and Views does not
  deliver raw touch to child controls. `NativeKeyboard::OnTouchEvent` routes
  only button contacts using the inverse Views presentation transform once.
- Reentrant caret/text notifications coalesce into one zero-delay task. Native
  editing itself is immediate, and an explicit action refresh consumes the
  pending task. Becoming a password field still clears the mirror immediately.
  Close/handoff stop the timer; no optimistic text is written over renderer ACKs.
- Unchanged preview backgrounds and inactive interaction cancellation no longer
  invalidate the preview. Shift continues reusing key Views; font fitting uses
  Space's final displayed language caption after styling.
- Font fitting checks both content width and font height, including narrow
  captions below 14px; it runs after final styling. The language icon is a
  native stroked longitude/latitude grid, not the continent-shaped Globe icon.
- Actual Y07 scanout caught `E...` despite ample Space width after font fitting.
  `LocalKeyboardView::Layout` had omitted superclass propagation: unchanged key
  rectangles skipped their invalidated LabelButton layout managers. Call the
  pinned Views `LayoutSuperclass<views::View>(this)` API, and avoid reassigning
  an unchanged label font (which itself unconditionally invalidates layout).
  A same-bounds Chinese-to-English regression now checks child layout delivery.
- Orange rotate90 exposed a separate input conflict: the recorded clear host
  scene reserves scanout rectangles `(107,47,21,866)` and `(352,47,21,866)`.
  The old first-column key centers land inside them; their stationary-tap
  arbitration can cancel fast sequences. Narrow portrait keyboards now inset
  controls/popups 32px, without relaxing the host gate. Only these narrow
  layouts trade the previous 24px minimum key width for 20px (40px footer);
  landscape and wider portrait geometry are unchanged. The regression uses
  the production rectangle predicate and this recorded scene.
- Terminal touch events for untracked IDs no longer complete/cancel a newer
  contact. Raw keyboard touches do not borrow the mouse capture lifetime;
  actual touch cancellation, host blur and hiding still stop held keys.

Production-method ASan/UBSan cases cover raw presses/echoes, cancellation,
long press/repeat, destructive callbacks, routing, coalescing and privacy.
These use explicit framework boundary fakes; rebuilt ARM64 and physical
typing/pixel evidence must be recorded separately. Y02 remains install-only
for this batch; typing trials are limited to Y07 and Orange.

### R15 Device Acceptance

Final engine (unstripped) SHA256:
`4367be93dec994d32790104853b23ad86efdedb4bccba7458b398a7f98447c46`.
Ordinary AMR SHA256:
`ab9b86f89cad2a1e29ac81fe394563079f48b813876b89a42b219d81193ad69b`.

Five isolated local-textarea trials passed: Y07 native portrait at 90/30ms
post-UP spacing, Orange native landscape at 90/30ms, and Orange rotate90
portrait at 90ms. Each entered all 21 English characters, produced the exact
`ABCdef` Caps/Shift result, deleted to empty, composed/selected both `nihao`
and rapid `zhongguo`, then restored the original data directory byte-for-byte.
All ended with no owned browser processes and unchanged module/taint state.

English UP-to-trusted-DOM-event medians were respectively 25.8, 30.0, 20.1,
18.8 and 19.1ms; maxima 82.0, 48.7, 35.5, 35.1 and 35.8ms. These are not
physical display/preview timing or a heavy-website performance guarantee.
Retained DRM captures show full English captions and the grid globe; the
narrow portrait preview also wraps the canary onto a second line.
Evidence: `/srv/chromium-build/chromium-pen/acceptance/keyboard-r15-20261106/typing-summary.json`.

Rejected earlier trials are retained separately, not counted as passes. Their
old address coordinate hit the permissions button; the actor now reads the
actual address bounds and requires a keyboard-open notification before edits.
One unintended Y07 tab navigation was restored with SQLite backup API from
the pretrial database, retaining the posttrial copy and not clearing site data.

The repository check ran through the camera-router test, whose obsolete
CommandLine fake lacked methods used by the existing invisible-IME patch.
That fake was repaired and the remaining check script rerun successfully.
Relevant keyboard geometry/view/press/contact/controller/preview tests were
rerun after final changes under ASan/UBSan. Patch replay, engine/runtime
provenance, AArch64 ABI/closure and ordinary package admission passed.

## Artifact And Scope

Measured the installed ordinary r7 GPU AMR, SHA256
`5c2dc168e107281f16e53f43b573729722a8eaaea3b1af1e60879560c11a372e`,
on AArch64 Y02 using its configured Sitronix seat. No feature/driver changes,
new package installation, third-party page, system-keyboard automation or paid
game were used. Y07 and Orange were not changed.

The source-bound launch contract and installed engine identity passed before
mutation. Original app data was temporarily moved aside while stopped, then
restored with identical file hashes. A disposable Profile loaded a token-bound
LAN textarea fixture. Real evdev touches drove the existing Views keyboard;
no JavaScript value setter or fabricated keyboard reply supplied text.

## Measurement Boundaries

A small diagnostic actor reused the repository touch emitter and timestamped
UP immediately before writing it, using the device realtime clock. The local
page recorded trusted input/composition events, performance time origin,
handler time and wall time. Reported latency is touch-UP to DOM input-handler
receipt, not optical keycap/candidate/scanout latency. Observed page clock
cross-check error was at most1.1ms. HTTP delivery delay was not included.

The touches held for60ms. Fast letter tests waited90ms after UP, and faster
pinyin tests waited30ms; these are automated touch rates, not a human usability
score. Local CPU/memory snapshots are diagnostic context, not a full profile.

## Findings

| Case | Median | Maximum | Result |
| --- | ---: | ---: | --- |
| Landscape English,21 letters |20.8ms|55.8ms|All received |
| Landscape Caps output,6 letters |20.4ms|31.0ms|Lock and unlock correct |
| Landscape27 deletions |19.5ms|214.1ms|All received; long tail |
| Landscape pinyin,5/8 letters |75.3/44.0ms|116.5/109.9ms|Raw composition and candidate commit correct |
| Portrait26 deletions |20.6ms|150.3ms|All received; long tail |
| Portrait pinyin,5/8 letters |93.3/94.1ms|172.8/158.8ms|Raw composition and candidate commit correct |
| Portrait English,300ms post-UP gap |19.7ms|150.0ms|All21 letters received |

Two portrait fast-English runs each received20 of21 planned letters. One missed
P, another Q; this is not evidence of a consistently misplaced single key. A
later slow-English trial had no missing letter but its rapid Shift pair produced
single-letter uppercase instead of Caps Lock (`AbcDef` versus expected
`ABCdef`). Preserve these failures: input routing/gesture delivery and controller
timing are not cleared by the successful cases. The exact loss layer is not yet
established. Portrait P95 values should not be inferred from unmatched ordinal
pairs in those failed fast-English runs.

An independently compiled same-source decoder, without Profile learning, was
also timed on Y02: first query took approximately517–521ms in repeated processes,
and1975ms in the first observation; warm queries were approximately1–14.5ms.
This is real decoder initialization work, not a direct measurement of the
browser's first visible candidate. The browser lazily initializes this worker
on first query and uses a35ms coalescing deadline. This can delay first candidates
but does not prove that it causes every UI/input stall. Query work is already
sequenced off the UI thread, and Caps changes reuse key views.

Available memory in the sampled portrait trial was450500KiB, with283260KiB free
swap. These stalls therefore did not require an exhausted-memory condition.
This does not rule out allocation, scheduling, shaping, rendering or periodic
background-task costs.

## Evidence And Follow-Up

Private evidence is under `/srv/chromium-build/chromium-pen/acceptance/`:

- `keyboard-latency-20261105-134355`: complete landscape run.
- `keyboard-latency-20261105-134503`: portrait missing-letter failure.
- `keyboard-latency-20261105-134618`: full portrait run with missing-letter result.
- `keyboard-latency-20261105-134827`: slower letters followed by Caps failure.

The earlier134241 actor had an incorrect expected deletion count; its overall
failure is a test-actor error, not a keyboard regression. It was corrected before
the complete runs above. Raw device logs and generated probes remain outside
Git. Every trial restored original data, boot/framework identity, module set,
kernel taint and display sleep; no owned browser/Weston/GPU process remained.

Next work should independently investigate cold dictionary preparation and the
native touch/gesture-to-key dispatch tail. Correlate raw DOWN/UP, Views gesture
type/target, action dispatch and native IME receipt without recording real input.
Include rapid Shift recognition and navigation/close cancellation. Do not simply
lower polling delays, disable foreground gates, or call decoder timings proof
of physical display responsiveness. No production fix or latency acceptance is
claimed by this investigation.
