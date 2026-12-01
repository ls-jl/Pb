# Keyboard optimization on feat/keyboard-optimization

Keep the existing split and docked layouts. An installed package predating these
fixes is not a hardware test of this branch. Device trials should use a local
page, synthetic clipboard contents, and an isolated test profile.

| Interaction | Evidence on this branch | Still needs a device |
| --- | --- | --- |
| Clipboard and history | Production actions: bounded selection read in a 40k-unit field, reverse selection, cut after selection changes, stale history row, late paste and password transition. A clipboard change refreshes format availability without importing its body; an explicit history pick during composition preserves the raw prefix and field limit. | Copy in the address bar, paste into a webpage and back; scroll a long history without pasting; clear or replace the clipboard |
| Caret, selection, edit menu | Preview regressions reproduce a menu that moved on press, a swapped moving handle and an off-centre grip that moved the text hit on the first drag event. All three fixed. Includes multiline, cross-handle drag, magnifier, cancellation and late selection replies | Physical dragging and menu taps in split preview, docked address field and webpage (three different controllers) |
| English, Shift, symbols, repeat | Action, press and Views fixtures exercise one-shot and locked Shift, punctuation, press/release, cancellation and held backspace | Rapid typing, thumb drift across key boundaries, and release after repeat in both orientations |
| Pinyin 26 and T9 | Real decoder plus production action tests: first-candidate acceptance during debounce or lookup, old reply, cancellation, partial candidate, T9 filters and field length | Fast space after typing, mid-string composition, real renderer selection acknowledgement and field limits |
| Emoji | Actions with the pinned host ICU and its break data exercise all 48 picker sequences after 40k characters, including interior caret and both selection directions. Partial clusters are selected before deletion. The pinned font shapes all 48 to non-missing glyphs | Actual glyph painting, native select-then-delete acknowledgement in both Views and Blink, and rapid repeated backspace |
| Focus and official IME | Native contact and handoff fixtures cover focus evidence, old replies, cancel/failure restoration, final-only commit and empty confirmation | Redirected focus, cross-origin iframe, Home and real textarea/global callbacks without closing the browser |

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

For real grapheme boundaries, run `test_local_keyboard_actions.py --chromium-icu <checkout>`
with its pinned host archives already built. This runs the production editing methods
with actual ICU segmentation and a controlled text client, not a live renderer.
For font coverage run `check_emoji_font.py <pinned-emoji-deb>`.
Emoji-page backspace deliberately makes no guessed edit if an unusually long
selection or uninterrupted run provides no provable boundary within its read budget.
