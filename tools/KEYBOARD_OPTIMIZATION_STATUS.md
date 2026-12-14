<!--
Copyright (c) 2026 ls-jl.
SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

本文件是 Pb 项目的一部分。
可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。

This file is part of Pb.
Choose GNU AGPL version 3 only, or separate written authorization
from the applicable rightsholder(s), limited to the rights expressly granted.

第三方材料仍适用其原有许可。
Third-party materials remain under their respective licenses.
-->
# Keyboard optimization on feat/keyboard-optimization

Keep the existing split and docked layouts. An installed package predating these
fixes is not a hardware test of this branch. Device trials should use a local
page, synthetic clipboard contents, and an isolated test profile.

| Interaction | Evidence on this branch | Still needs a device |
| --- | --- | --- |
| Clipboard and history | Y02 split Copy, Y07 web Copy/Cut/Paste and bidirectional web/address transfer. Both keyboards scroll history without pasting. Y07 verified sensitive-field suppression and external replacement while history is open. | Cross-Profile clipboard isolation on hardware |
| Caret, selection, edit menu | Y07 native web handle drag without accidental menu execution; Y02 split handles cross and return in 91 lines with correct DOM direction. Both the Y02 split preview and Y07 address field showed live magnification during an owned drag and cleared it on release. | Broader rotated layouts and other display sizes |
| English, Shift, symbols, repeat | Real typing, repeat release, locked Shift and sliding off a key in both layouts; native action/press tests cover punctuation and cancellation. | Stress sequences and rotation while a key is held |
| Pinyin 26 and T9 | Both devices replaced a middle selection at the field limit in both layouts. Picking a partial 26-key candidate retained the suffix and correct caret. Native actions cover pending lookup, obsolete results and T9 filters. | On-device T9 exact-filter navigation and latency under rapid bursts |
| Emoji | Host ICU and pinned font checked all 48 sequences. Both devices inserted and deleted four exact sequences. Y07 deleted the entire ZWJ family from a partial backward selection after 40k units without changing neighboring text. | Rapid repeated deletion and native address-field grapheme boundaries |
| Focus and official IME | Changed-draft Confirm/Cancel on Y02 global and Y07 textarea, plus Y07 owned Done to empty. Both retired requests after OOPIF replacement and Home. Y07 delivered the real pending word via system Confirm then owned Done. | Y07 system Confirm alone was not observed to finish a composed-word request; do not present it as a completed one-tap submission |

The docked focus fixture now races the actual focus cleanup timer against the
tap-evidence retry. The old code dismissed the keyboard with a retry pending;
same-frame and cross-frame target changes now succeed exactly once when evidence
arrives, and still dismiss after retries without it. Retained native editor
focus alone does not authorize opening from a tap outside the field.

In the docked action fixture, 50 Latin insertions, 100 idle refreshes and 50
backspaces in a 20k-unit field previously caused 221 full surrounding-text reads;
the same sequence now produces zero and restores the original text. The split
preview and active candidate validation retain their text snapshots. This count
measures calls by the keyboard controller, not end-to-end device latency.

Host tests live in `chromium/tests/test_local_keyboard_*.py`,
`test_system_keyboard_handoff.py`, and `test_pen_pinyin_engine.py --sanitizers`.
No release or device acceptance is implied by these tests.

On the native 936x280 and 960x266 split layouts, the full selection menu did
not fit above or below the editor. A regression using actual preview bounds
now checks all five commands beside the editor. The split multiline actor
uses the production geometry for its anchored menu and opens history before
tapping the first row on each paste. Its growth count is a plan, not proof of
an exact paste. The split actor must not be used for docked fields.

For exact clipboard readback, serve the test-only `fixtures/keyboard-history.html`
from an isolated local origin. Open it with a fresh 32-digit lowercase hex
run ID as the URL fragment. Copy all of A, then all of B via real edit menus;
select just X in C. Open history, scroll and dismiss: C must still be
`left:X:right` with zero input events. Open history again and select A, not the
newest B. Require `PENCLIP1:` title metadata for the same run with
`ok=true`, AND separately retain evidence of the actual row gesture.
The page does not read the clipboard, move focus, write storage or send
reports. The title contains neither clipboard text nor input text.
`test_keyboard_history_page.py` verifies this readback in a private desktop
Blink process with a native text edit and negative controls; that process is
not a dictionary pen. Address-bar transfers and OOPIF remain separate trials.

### December 1: two-device history regression

The old Y07 docked keyboard painted a blank history panel: A and B were copied
on the controlled page but tapping the older row produced no input. Its Views
scroll container used preferred-size layout with zero-width buttons. Giving
the list the real panel width and sizing each row fixes the blank panel. The
host View regression checks the empty label and populated rows in split and
docked geometry; only hardware evidence below verifies painting and hit testing.

The same offline diagnostic AMR (SHA256
`edce07215a402f71e96f0336efb3509f2b5db744966655acc2bbd3a9d46bf486`)
presented with the hardware renderer on ordinary Y02 (936x280) and Y07
(568x1210). On Y02 the actor used the split preview's double-tap, long press,
Select All and Copy on two different fields. On Y07 the controlled page copied
the synthetic selections and the actor opened history through the native
keyboard. The latter does **not** establish that Y07's native Copy menu works.

Both panels displayed two distinct rows. Dismissing without choosing caused
zero edits. A native tap on the older row replaced just the selected character
in the third field, producing exactly one trusted input event, with the exact
result and expected caret. A following Latin key and Backspace restored that
text on both devices. The test installed neither package on any other SKU;
the original packages and data digests were restored. These are development
results, not a test-channel release.

### December 1: native typing and emoji deletion

On Y02 split and Y07 docked, hardware touch input on an isolated webpage
produced one uppercase letter followed by a lowercase letter after a single
Shift, and Space committed a Han candidate from both 26-key and T9 Pinyin.
Y02 also inserted and deleted the exact UTF-16 sequences for the plain face,
medium-skin-tone thumbs-up, family ZWJ sequence and Chinese flag. On the same
AMR Y07 inserted the first face, but tapping the emoji Delete target hid the
keyboard and left the face in the field. Retained pixels and independent key
geometry showed its footer overlapped the still-active docked Hide button.

Reserve the actual Hide target before dividing the portrait emoji page into
its grid and footer. The native View regression covers 280x936 and 568x1210
docks. With offline diagnostic AMR
`3a806a465da74cdd9d5d50f0800c1ae1b99138fe21e236f321ee7c6a3652a7b0`,
Y07 repeated all four exact insert/delete pairs successfully without leaving
the keyboard. This is not a claim about all 48 glyphs on either device.
On Y07 a long press in a webpage field selected the expected word and drew
handles, but no actionable Copy item was identified in the captured frames,
including after pressing the selected text again. Native web-menu copy
remains unaccepted; the history-paste result does not supersede this finding.

On that last AMR, ordinary Y02 repeated both Pinyin and all four emoji cases.
Requesting the official keyboard from the webpage fell back from the textarea
probe to a visible global IME. A tap on its top-left collapse control did not
satisfy both completion conditions (request retired and native input returned)
within 15 seconds. This does not by itself identify which condition failed or
establish that the firmware sent a cancel callback. On Y07 the web request
was published and browser input revoked; the trial did not establish matching
system editor display evidence before its deadline. Neither run certifies
successful official confirmation or cancellation. Next capture request-scoped
page visibility, editor terminal and browser input lease independently at
dismissal; do not synthesize a terminal or restart the browser as a fix.

Follow-up on the same AMR: matched the visible public controls in the MiniApp
primary plane twice before tapping, with the original session and request
still current and browser input withheld. Neither an unreadable frame nor
the absence of a page-hide callback is an editor terminal. The request-specific
framework response, native completion read by the bridge, mailbox retirement,
return of browser input and DOM readback were checked separately.

* Ordinary Y02, global editor: Backspace stayed in the system draft until
  Confirm, then the expected 11-character webpage value was read back.
  Another Backspace followed by the collapse control cancelled without
  changing the webpage. Both matching completions and the original browser
  process were observed. The earlier timeout did not reproduce in this trial.
* Y07, textarea editor: the app-owned Done/Collapse controls above the real
  system keyboard completed the same edit and cancel tests. In a separate
  initially one-character field, Backspace followed by Done really produced
  the empty string. The native panel was observed without a corresponding
  page-hide. This tests the app-owned controls, not the keyboard IME's own
  blue confirmation key or the transfer of an uncommitted Pinyin composition.

### December 1: webpage selection menu on Y07

The Pen Views delegate previously constructed a separate desktop native widget
even for the parented, nonactivating touch selection bubble. With the same
local document, coordinates, GPU path and long press, the previous build drew
the word selection and both handles but no menu. Only this bubble now uses a
child Aura widget in its editor's existing window. Other popups, top-level
windows, the keyboard layout and Weston are unchanged.

With diagnostic AMR
`5f547a1a9ec626f837dd7583069f3f46e6298e8c888383f95f5d24449639646a`:

* One child-menu creation trace and a retained frame show Cut, Copy and Select
  all below the selected first word. Pressing Copy and choosing the entry in
  keyboard history replaced one selected character in another field with
  exactly the copied word, via a single trusted edit.
* Dragging the right handle changed the selected UTF-16 range from [0,5] to
  [0,12]. The source field did not change, and the menu stayed closed after
  release. A new long press reopened it. Pressing Cut removed just the selected
  word; pressing Paste **in the native webpage menu** replaced just the selected
  destination character, once. The dock remained available.

This supersedes the missing-menu observation for the measured webpage field.
It is not evidence for a password input, address field, iframe, reversed handle
drag, or every selection geometry. The fixture's `wordPaste` bit checks text,
caret, selection replacement and trusted edit count independently of its
whole-history-entry `ok` bit. Neither bit proves which native button was used;
keep the menu and gesture observations.

### December 1: history that exceeds the popup height

The two-row paste test missed a separate failure. In the split keyboard a
ten-entry history showed only its first rows. Four physical upward drags left
the popup pixels identical and the oldest entry unreachable. The popup now
captures the finger and initial scroll offset on DOWN. Beyond the movement
threshold it cancels the row press and moves the existing ScrollView relative
to that offset; reversal never re-arms Paste. A tap still dispatches to the
original revision-bound row; teardown and multitouch clear capture.

On ordinary Y02, diagnostic AMR
`2fdf64936431a0820c707353db500fc65497ec6f964330a1eb261b0a6a1cddca`
exposed the oldest entry after two drags from the same point. No scroll
changed the recipient; tapping the earlier entry's observed pixels inserted
its exact text once. Holding Backspace for 850 ms deleted three characters
in this run and no more after release. Two Shift taps locked capitals; one
unlocked. Drifting from Q towards E produced no extra letter. These are
interaction checks, not an end-to-end latency or repeat-rate benchmark.

Y07 repeated the same ten-entry test on the same binary. Two drags exposed
the oldest entry; the scroll caused no edits and a subsequent tap pasted it
once. Held Backspace, locked/unlocked Shift and drift cancellation also
passed. In the docked native address editor a long press displayed the
vertical menu. Copying the URL's synthetic 32-digit fragment, cancelling
address editing, then picking the new history entry in the webpage replaced
the selection with that exact fragment without navigating. The reverse
web-to-address transfer is a separate gate. Both original AMRs and profile
data were restored after the trials.

The reverse direction also passed on Y07: the native webpage menu copied a
unique synthetic word. After Select all in the address field, the history row
replaced the address and a native English key appended a suffix. The official
IME request reported exactly those 10 UTF-16 units and selection [10,10] for
the address target. Cancelling that request returned input without navigating.

### December 1: frame ownership during keyboard input

On the same `2fdf6493` diagnostic AMR, the loopback main document (127.0.0.1)
and child (localhost) were separate Chromium targets. The actor checked the
child's exact URL and type `iframe`, not just an iframe element in the DOM.
Native keys produced one trusted edit per key: parent P to Pq, child 测试 to
测试w, then parent Pq to Pqe. Y07 tapped from one field to the other with the
dock open; Y02 dismissed its full-screen split keyboard between fields. The
trial selected English explicitly for each field; it does not prove language
choice persistence.

A follow-up exposed a separate usability regression on Y07: choosing English
then tapping another ordinary field without closing the dock turned the first
W into a trusted `insertCompositionText`. In the candidate `cd3dc886`,
the visible dock retains only the previous layout across ordinary web text
fields. The same cross-site parent/child/parent sequence with a **single**
initial layout choice produced direct, non-composing `insertText` in both
renderers. Shift and parked Pinyin are still target-local. Fresh keyboard
opens, URL/numeric/password fields and private input constraints keep their
existing initialization rules.

With the child editor holding the official IME request, the fixture removed
that frame and inserted a fresh one. On both SKUs the new target ID differed,
the old mailbox request retired, the browser regained input and the new child
received no stale edit. A fresh tap and R key changed only the replacement
child. One earlier Y02 launch did not yield a browser first frame and is not
an input-test result. The valid trials restored both original installations.

For repeatable desktop fixture checks run `chromium/tests/test_keyboard_focus_page.py`
with the project Python environment. It starts an ephemeral loopback server
and private browser, verifies actual OOPIF targets and trusted renderer edits;
it does not instantiate the keyboard or exercise the official IME.

**Candidate, field-limit and privacy checks (same candidate).** In a field
limited to three UTF-16 units, select X in LXR. On both native keyboards,
typing ni with 26 keys, or 64 with T9, then Space replaced only X with a
single Han character. The caret was [2,2] and the other renderer did not
receive input. In a fresh ordinary field, selecting 你好 from the expanded
nihaoq list retained q as composition; Backspace removed only q, leaving
L你好R with caret [3,3]. A password field typed a literal, non-composing q
after Chinese input. Reusing that same field with its password type removed
is **not** an ordinary-field candidate test: Blink correctly retains the
previous-password flag and this keyboard does not enable Pinyin on it.

On Y07, with the public textarea system editor visible, the native web-input
request still current and browser input withheld, an evdev Home event on the
configured gpio-keys device retired the request, stopped the browser and
released its DRM plane. Input remained withheld and no owned browser
reappeared in the four-second post-exit observation window. This used no
fabricated terminal and no second Home request.

**Backward web selection from the split preview.** On Y02, dragging the
right handle of “middle” across its left handle in a 91-line textarea made
Blink report selectionStart=6 and selectionEnd=2. This was not merely a
swapped handle drawing. The native IME supplies anchor and focus; passing
them directly into an ordered PlainTextRange lost the DOM selection contract.
Patch 0800 constructs an ordered text range but applies its positions in
backward order, with a directional selection, in the DOM editor. The existing
forward, collapsed and EditContext paths are unchanged.

AMR `f926fcfe43f968ef1cd1a9b74e3db6de5c1594ef9ac614ba507c0a88b10a6b01`
repeated the same drag: [6,12] → [2,6] backward → [6,16] forward. The
opposite endpoint remained 6; no input events or text changes occurred.
Dragging the multiline preview body changed the text pixels without changing
its collapsed selection. Patch replay and the ARM64 engine link passed;
`check_keyboard_blink_syntax.py --selection-only` compiled both the Blink
implementation and the added WebViewTest source in syntax-check mode. It
did not run the complete upstream Blink test binary.

On the same package, Y02's configured evdev Home key while the global system
keyboard was visible also retired the request, stopped the owned processes and
released the plane; no restart in the four-second observation. On Y07, repeat
web selection/Cut/Paste passed. A backward partial selection inside a family
ZWJ emoji after 40,000 ASCII units deleted the whole sequence in one trusted
edit; length 40,001, caret 40,000, final X preserved. Replacing the clipboard
from the controlled page while history was open left the displayed row bound
to the original entry. Reopening imported the new entry. A dynamically
sensitive field neither opened history on tap nor replaced the previous
clipboard entry with typed text.

For the Y07 system textarea, actual Q and A keypresses left `qa` visible in
the IME suggestion strip without prematurely changing the webpage. Pressing
the system's blue Confirm (a bounded second press only while the same request
and visible control remained) did **not** yield a terminal. Pressing the
app-owned Done afterwards returned exactly `abcqa` to the original field.
Do not conflate committing a suggestion with finishing the handoff, or assume
that Done before accepting the suggestion can read uncommitted IME contents.
Both devices were restored to their original packages and data.

### December 1: repeated emoji deletion and exact T9 filter

An ordinary Y02 run exposed data loss that the single-emoji tests missed.
With four mixed-width clusters between L and R, four presses on the picker
Delete key yielded UTF-16 lengths 12, 8, 4, **1**: the final R survived but L
was lost. The native browser controller had used a relative length computed
from a renderer snapshot, not necessarily the selection being edited.

The webpage route now sends an edit command to the owning renderer with the
node and exact focus epoch, not a browser-computed relative count. The
renderer checks the live focused widget, privacy and composition state and
calculates the operation against the current editable. Native Views clients
use the same bounded ICU segmentation synchronously. The standalone tests
exercise the actual receiver body (with frame/IME boundaries mocked), including
old nodes/epochs, focus loss, sensitive fields and mixed-width consecutive
edits. No webpage API or log of surrounding text was added.

On diagnostic AMR
`d154e092e65ec4bc8706fb16c9169d72abba558746e8fb4ab3aaee1b3341d917`
both Y02 and Y07 produced lengths **12, 8, 4, 2** in four trials per SKU:
each tap was one trusted edit and left exactly the expected sequence, caret,
and both neighbors. Y07 also repeated the partial ZWJ selection after 40k
units. In the T9 rail, tapping mi for raw 64 changed the candidate list while
keeping the digits; choosing 米 yielded L米R and caret [2,2] on both devices.
Y07's native address handle crossed the opposite endpoint with [4,0] reported
in the real address handoff and the text unchanged. Its held-contact scanout
did not show a magnifier on this AMR.

### December 1: magnifier on a live handle drag

Enable the existing Aura magnifier only for the docked Pen handle policy,
independent of the wider upstream touch editing redesign. Move it immediately
with the active caret rather than starting a second 50 ms interpolation.
In diagnostic AMR
`5e0d60c904a64edcbfb119d21c90af3cdaeb0f6a21a636d2e8d71c688427283a`:

* Ordinary Y02: the split preview retained two separate scanouts with one
  contact held, showing enlarged current text at different positions.
  Releasing removed the bubble (zero changed pixels in that area) and
  Blink reported [2,6] backward with no input or text change.
* Y07: the docked address field showed enlarged address text in both held
  scanouts during the drag. The bubble area matched before/after release.
  The address handoff still reported [4,0], with the exact text unchanged
  and no navigation.

The receipt covers those two physical layouts, not every orientation or a
touch-to-photon benchmark. The original runtime and data were retained on
both devices. This only qualifies the keyboard cases above; the existing
public-delivery and sandbox flags are not changed by the keyboard build.

For real grapheme boundaries, run `test_local_keyboard_actions.py --chromium-icu <checkout>`
with its pinned host archives already built. This runs the production editing methods
with actual ICU segmentation and a controlled text client, not a live renderer.
For font coverage run `check_emoji_font.py <pinned-emoji-deb>`.
Emoji-page backspace deliberately makes no guessed edit if an unusually long
selection or uninterrupted run provides no provable boundary within its read budget.
