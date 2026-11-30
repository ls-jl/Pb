# Keyboard optimization on feat/keyboard-optimization

Keep the existing split and docked layouts. An installed package predating these
fixes is not a hardware test of this branch. Device trials should use a local
page, synthetic clipboard contents, and an isolated test profile.

| Interaction | Evidence on this branch | Still needs a device |
| --- | --- | --- |
| Clipboard and history | Production actions: bounded selection read in a 40k-unit field, reverse selection, cut after selection changes, stale history row, late paste and password transition | Copy in the address bar, paste into a webpage and back; scroll a long history without pasting; clear or replace the clipboard |
| Caret, selection, edit menu | Preview regression reproduces the wrong command on press and the swapped moving handle; fixed. Includes multiline, cross-handle drag, magnifier, cancellation and late selection replies | Physical dragging and menu taps in split preview, docked address field and webpage (three different controllers) |
| English, Shift, symbols, repeat | Action, press and Views fixtures exercise one-shot and locked Shift, punctuation, press/release, cancellation and held backspace | Rapid typing, thumb drift across key boundaries, and release after repeat in both orientations |
| Pinyin 26 and T9 | Real decoder plus production action tests: first-candidate acceptance during debounce or lookup, old reply, cancellation, partial candidate, T9 filters and field length | Fast space after typing, mid-string composition, real renderer selection acknowledgement and field limits |
| Emoji | Action and Views fixtures exercise page transitions, restricted targets and insertion of complete sequences; deletion fixtures supply grapheme boundaries | Real ICU boundaries, actual glyphs, deleting flags, modifiers and ZWJ families at caret and selection edges |
| Focus and official IME | Native contact and handoff fixtures cover focus evidence, old replies, cancel/failure restoration, final-only commit and empty confirmation | Redirected focus, cross-origin iframe, Home and real textarea/global callbacks without closing the browser |

Host tests live in `chromium/tests/test_local_keyboard_*.py`,
`test_system_keyboard_handoff.py`, and `test_pen_pinyin_engine.py --sanitizers`.
No release or device acceptance is implied by these tests.
