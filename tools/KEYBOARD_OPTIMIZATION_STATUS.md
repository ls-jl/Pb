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

For real grapheme boundaries, run `test_local_keyboard_actions.py --chromium-icu <checkout>`
with its pinned host archives already built. This runs the production editing methods
with actual ICU segmentation and a controlled text client, not a live renderer.
For font coverage run `check_emoji_font.py <pinned-emoji-deb>`.
Emoji-page backspace deliberately makes no guessed edit if an unusually long
selection or uninterrupted run provides no provable boundary within its read budget.
