# PenChat contributions in Pb 1.2.1

[Machine scope](penchat-scope.json) is an exact path list. Only
`files[path].status == "approved"` identifies a migration, and only for
ls-jl's original contributions. The author confirmed ownership and authority
to offer those contributions, including work moved from PenChat, under
**AGPL-3.0-only OR LicenseRef-Pb-Alternative**. The alternative requires
separate written authorization under [LICENSE](../../LICENSE). Neither a
Git author, a shared credit nor a match below establishes rights in anyone
else's work. No other author, SDK, upstream code, data or binary is covered.

Earlier Apache-2.0 grants stand. Keep the earlier copyright credits, the
[Apache text](../../chromium/input-method/licenses/PenChat-LICENSE), the
[original NOTICE](../../chromium/input-method/licenses/PenChat-NOTICE)
and the Pb [UI](../../chromium/licenses/PenChat-UI-NOTICE),
[platform](../../chromium/licenses/PenChat-platform-NOTICE) and
[update](../../chromium/licenses/PenChat-Update-NOTICE) notices. No separately
attributed third-party snippet was identified in the eight approved files.
Any such material retains its own terms, not the Pb alternatives.

## Evidence key

Pb line numbers, groups and original hashes describe **4df1424a**, before the
header edits and decoder replacement. For the eight approved paths,
`reviewed_sha256` binds the reviewed files after the edits; a change
requires a new scope review. Reproduce the baseline with `git show REV:path` in
each local repository. PenChat paths below are under `native/lvgl-app/src/`
unless starting with `native/`, `src/` or `tests/`. Full commit IDs are in
the JSON. Comparisons included function bodies, tables, tests, call sites
and whitespace-insensitive token runs. Similar behavior alone is not a port.

- **M** = `ad33892` (0.2.16). Both Git blobs in the modes header and both
  SHA-256 values in its Python test match. The retained historical
  `PenChat-pinyin.cpp` at the Pb baseline matches M `pinyin.cpp`.
- **G** = `409c23e`, **V** = `477362f`. All four geometry and six visual
  inputs match [UI pins](../../chromium/licenses/PenChat-UI-source.json).
- **D** = `3a286ee`. Both [platform pins](../../chromium/licenses/PenChat-platform-source.json)
  match. Both [update snapshot hashes](../../chromium/licenses/PenChat-Update-source.json)
  also match their files at G. Keep the recorded working-tree snapshot
  designation and base revision; the comparison does not replace them.
- All four PenChat revisions have the retained Apache license bytes. The
  retained NOTICE matches M and V; G and D differ in an unrelated RKNN
  paragraph. No import lock, original file or historical receipt is revised.

## Approved: eight paths

The exact paths are in the JSON. The source distinguished here is the
author's contribution as used in Pb, not the PenChat snapshots themselves.

| Pb file and fragment | PenChat comparison and Pb changes |
| --- | --- |
| `pen_local_keyboard_modes.h` 34-140 | M `editor.hpp` 68-88: two parked slots, 2 s globe chain. M `app_keyboard.cpp` 7-14, 24-32, 310-318, 475-492: punctuation, preference/reset and 400 ms shift. Pb separates active state, dock transitions and clock rollback. |
| `pen_local_keyboard_modes.cc` 4-8 | Out-of-line default constructor/destructor for that helper; no editor implementation in this unit. |
| `local_keyboard_modes_test.cc` 15-297 | Compare M `tests/native/PinyinTest.cpp` 43-48 for globe/parking scenarios. Pb tests the helper's timing boundaries, reset, two slots, dock and punctuation directly. |
| `test_local_keyboard_modes.py` 3-43 | Source pins and Pb host sanitizer runner, not the PenChat editor or a bundled test binary. |
| `pen_screen_safety.h` 10-37 | G `layout.hpp` 21-48: provisional mask ratios, circle inset and fit. Pb clamps the rectangle for native orientations and requires explicit capability. |
| `pen-device-tree.h` 12-98 | D `native/platform/identity.hpp` 16-79 and `native/platform/device_tree.hpp` 17-74: model tokens, NUL entries, bounded reads and two roots. Pb uses its own family/conflict policy. |
| `BrowserUpdateBridge.cpp` 39-54, 232-257 | G `native/launcher/src/Launcher.cpp` 185-218: instance/install lookup, signature and callback. Pb adds release checks, journaling and worker dispatch. No rights claimed in Falcon ABI or SDK. |
| `update-install.js` 103-164, 185-192 | G `src/launcher/update.js` 2-36: operation deduplication, timeout, status text and package readback. Pb uses native prepare/submit/reconcile and Page visibility guards. |

## Review only: seven Apache headers

At the baseline all seven carry Apache-2.0 SPDX **and** a Chromium Authors
credit. Do not infer that the credit is a template or replace it. Generated
test includes retain the terms of their inputs. All pinyin observations are
historical only: no approval to copy fragments into a replacement decoder or
to apply this record to new contents at the same paths.

| Pb file and fragment | Finding |
| --- | --- |
| `pen_pinyin_engine.cc` 26-27, 50-55, 80-110, 286, 296-348, 351-410 | Adaptation beyond the learning comment. M `pinyin.cpp` 13-29, 104-148, 150-180: digit map, spelling and Han limits, fixed-prefix join, correction gate, 48/64 caps, confirmed-substring check, frequency and eviction. Pb adds synchronous results, offset correction, private TSV and atomic publication in place of JSON/events. |
| `pen_pinyin_engine.h` 12-53 | Candidate/result fields correspond to M `pinyin.cpp` 150-180. M `pinyin.hpp` 5-16 exposes a queued service, not this synchronous typed interface. No matching declaration block identified. |
| `pen_pinyin_engine_test.cc` 108-204, 233-302, 397-434 | M `tests/native/PinyinTest.cpp` 50-69, 84-94, 98-120, 131-145: same ordered sentence cases, T9 and learning samples, seed 28 and 96-case loop (Pb 189-196), record and long-phrase stress patterns. Treat as adapted fixtures. Allocation failure and TSV checks are different. |
| `local_keyboard_actions_test.cc` 390-428, 580, 642-714, 1156-1466 | Parking, shift, exact selection and reply scenarios parallel M `tests/native/PinyinTest.cpp` 43-48, 105-109 and G `tests/test_keyboard.py`. Pb uses fake transport and a generated controller include, not PenChat's service or LVGL harness. |
| `test_local_keyboard_actions.py` 20-64, 68-103 | Extracts Pb native and renderer methods into test includes and optionally links host ICU. Compare G `tests/test_keyboard.py` 7-45: external UI driver. No corresponding PenChat extraction code identified. |
| `local_keyboard_press_test.cc` 281-293, 381-401, 612-655 | Ink-drop stub and generated button include. Expected repeat deadlines reflect V `app_keyboard.cpp` 1686, 1890-1906. Fake clock, cancellation and invalidation differ from G `tests/test_keyboard_rollover.py` 8-71. |
| `system_keyboard_handoff_test.cc` 294-435, 484-535 | Cancel/restore and confirmation parallel G `tests/test_keyboard.py` 151-155 and `tests/test_official_preedit_handoff.py` 15-24. Pb exercises extracted methods with mailbox replies, invalidation and UTF-16 selection, not LVGL event code. |

## Review only: ten mixed paths

Preserve [Chromium BSD](../../chromium/embedder/LICENSE) context, including
patch context, and PenChat Apache notices for adapted portions. Identifying
a value, API use or call site does not assign a license to the whole file.

| Pb file and fragment | Finding |
| --- | --- |
| `pen_keyboard_clipboard.h` 11-24 | G `editor.hpp` 135-148: newest-first deque and 512 KiB policy. Pb declares UTF-16 storage and revision tracking; the PenChat copy/deduplication body is not in this header. |
| `pen_local_keyboard_layout.h` 93-158, 171-233, 277-300, 474-627, 734-740 | Close adaptation of V `candidate_rows.hpp` 13-40 (pack and distribute remainder), M `app_keyboard.cpp` 7-14, V 502-505 (mark order), G `keyboard_keys.hpp` 48-75 and `editor_layout.hpp` 57-95, 146-194, 272-280 (rows, split, globe, menu). Pb adds action strings, exact cells, dock and edge constraints. |
| `pen_local_keyboard_preview.cc` 33-50, 336-365, 691-755, 777-825 | Grip shape, diameter, menu and lens track V `icons.cpp` 182ff, `app_keyboard.cpp` 430, 1384-1399, 1440, `editor_layout.hpp` 258-266 and `keyboard_design.hpp` 100-104. Views/Skia draws the shapes; no icon asset or LVGL renderer identified. |
| `pen_local_keyboard_surface.h` 16-52 | Calls the local layout predicate and bounds. Compare G `editor_layout.hpp` 44-95: no corresponding refresh-rate or affine rotation implementation found. Dependency, not a second layout port. |
| `pen_local_keyboard_theme.h` 13-38, 59-139 | V `theme.hpp` 32-35, 44-48, `keyboard_design.hpp` 45-104 and `popup_style.hpp` 7-49: selected palette, key/candidate tokens and popup states. Pb preblends to opaque ARGB and derives browser chrome colors. |
| `pen_local_keyboard_view.cc` 124-169, 322-347, 400-406, 543-649, 1267-1285 | V `keyboard_style.hpp` 7-32, `popup_style.hpp` 7-49 and `app_keyboard.cpp` 456-460, 761, 1686, 1890-1906: row styling, corrected padding, clipboard captions and delete acceleration. Pb uses Views, revision-tagged actions and lifetime checks. |
| `pen_native_keyboard_local.cc` 128-145, 203-222, 772-802, 1069-1134 | V `app_keyboard.cpp` 541: slide timing. M `app_keyboard.cpp` 310-318, 475-492: mode behavior via helper. Pb 786-792 closely mirrors M `pinyin.cpp` 30-39, 182-194 (count consumed letters, skip apostrophes, retain suffix). Controller and target guards are distinct. |
| `0970-penchat-touch-selection-style.patch` 1-51, 52-215, 216-269, 270-305 | Two Chromium handle paths reuse Chromium icons with V `theme.hpp` 33-34 accent. Magnifier and menu apply V `keyboard_design.hpp` 77, 100-104 and `editor_layout.hpp` 258-266 metrics. Pen-specific conditionals wrap Chromium code. |
| `local_keyboard_theme_test.cc` 39-45, 68-147 | Expected colors and tokens reflect V theme/design above. G `tests/native/ThemePaletteTest.cpp` 7-21 uses the same standard contrast calculation; formula alone is inconclusive. Pb checks preblended states. |
| `pen_local_keyboard_layout_test.cc` 120-166, 259-315, 398-481 | T9 captions and both symbol-page rows (409-411) match G `keyboard_keys.hpp` 52-62. Candidate assertions reflect V `candidate_rows.hpp` 13-40; compare G `tests/native/KeyboardDesignTest.cpp` 134-136. Browser topology and presentation checks are distinct. |

## Additional BSD review

`pen_keyboard_grapheme.h` 20-59: Pb `5ddfaf15` extracted the bounded UTF-16
scan from `5ddfaf15^1:chromium/embedder/pen_native_keyboard_local.cc`
834-888. The plain-pair restart at 35-42 matches 854-861 there and traces
to `de92edd8`. M/G `editor.hpp` 23-59 instead decodes the full UTF-8 string
and tests combining marks, joiners and flag parity. No matching clipped-window
restart or BreakIterator loop was identified. The parent file's general
PenChat reference does not establish an Apache origin for this fragment.
Retain BSD. No other BSD path, including the twelve ownership candidates,
is approved here.
