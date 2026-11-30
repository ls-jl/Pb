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

The legacy multiline device script taps the clipboard toolbar button twice
after copying. This no longer selects a history entry. Its planned growth
count is not paste evidence. A new trial must tap an actual displayed row and
check the resulting canary text (including selection replacement), separately
from scrolling or closing the history without insertion.

For real grapheme boundaries, run `test_local_keyboard_actions.py --chromium-icu <checkout>`
with its pinned host archives already built. This runs the production editing methods
with actual ICU segmentation and a controlled text client, not a live renderer.
For font coverage run `check_emoji_font.py <pinned-emoji-deb>`.
Emoji-page backspace deliberately makes no guessed edit if an unusually long
selection or uninterrupted run provides no provable boundary within its read budget.
