# Chromium Local Keyboard

## Layout And Editing Follow-Up (2026-11-02, 1.0.2)

The language popup uses the actual globe key as its anchor, with its lower edge
above the key and its bounds clamped to the keyboard overlay. Shift and Caps
Lock update existing key captions/actions instead of recreating the key views.
Candidate/state updates avoid unrelated full keyboard layout and styling work.

The native preview now uses top-aligned multiline RenderText, wrapping long
words and following the caret vertically. A drag before the long-press threshold
scrolls overflowing text without changing its selection. The magnifier is a
non-interactive sibling layer above the preview, positioned one extra bubble
height above the finger. It draws the existing shaped/scrolled RenderText and
current caret at 1.5x, not a screenshot, a second editor or a separately shaped
string. Pending native selection acknowledgements cannot pull an active drag
back to an old position; hiding/destroying the preview also hides the bubble.

Pinyin remains off-thread with at most one query in flight. New spelling is
coalesced into the first pending deadline rather than repeatedly postponing it.
Polling retains a text freshness bound and eager native-edit notifications;
unchanged candidate strings are not converted every poll. Privacy, target and
request checks remain in force. Tests and device results for this batch are
recorded separately below; host fixtures alone do not certify shaping, display
latency or hardware input.

### Validation And Delivery

- Full `npm test` passed; final preview production-method fixtures passed
  40/40 ASan/UBSan cases. Real ARM64 Chromium compilation and the rebuilt
  engine passed. Host boundary fakes do not establish real shaping or latency.
- Source/patch replay, production dependency admission, runtime ABI/closure and
  content-bound standalone archive checks passed. The engine notice inventory
  binds 280 components and 288 original notice files to the new engine.
- Y02 and Y07 both passed the capture-enabled physical-keyboard trial, then
  received the ordinary 1.0.2 package through preserving installation. Both
  ordinary startup/address/exit trials passed. Orange was offline, not tested.
- Retained DRM captures show five visible preview lines on Y02 and 28 on Y07.
  Forward/reverse body scrolling changed text pixels and restored them with
  zero mismatch, without changing the collapsed selection. Held-finger frames
  contain both the preview caret and magnified caret; the bubble is an extra
  52px above the former position on both pens. Popup pixels match the shared
  globe-button anchor. Compact/expanded Chinese candidates and selection pass.
- The first physical batch exposed the old ADB daemon's 4KiB command limit;
  the actor now bounds its real quoted payload while preserving every per-tap
  identity/input/contact check. A second actor issue treated recreated SQLite
  row IDs as user data. Semantic tab/navigation checks preserve logical tab IDs,
  order, URLs and existing history; bounded startup visits to the already
  active URL are reported separately, not described as unchanged history.
  Failed receipts remain alongside the successful retry2 evidence.
- Installation preserved all pre-existing data bytes before launch. Final
  ordinary Home exits were orderly; browser children, owned display resources
  and capture endpoints were retired. WPE8449 and system input methods were
  not replaced. Official-editor and real password-target testing were not part
  of this address-only trial; no comparative hardware latency claim is made.

Ordinary AMR SHA256:
`f36fe68428cbda62649f8a814ea1490f2186068f380de30c603cfbb9cd3af4ca`.
Unstripped engine SHA256:
`6747e96d15efd06e4b0bca990cfc5618a0c49e86b9c588495d515271a1bdef61`.
Host evidence is under `/srv/wpe-build/chromium-pen/keyboard-1.0.2-*`;
ordinary AMR is under `packages/keyboard-ordinary-1.0.2-20261102/miniapp-0qy5e5_6`
in that same build root. Runtime is
`runtimes/pen-m150-6747e96d15ef-61bee7e058dae213`. These records are not public
redistribution or sandbox approval.

## In-Place Device Delivery (2026-11-01)

The user requested replacing the installed keyboard path, not just producing
an AMR. Both online AArch64 pens, Y07 `7G12000010905426` and Y02
`MEA2300009007113`, were upgraded through `miniapp_cli install`, without
uninstalling app8450 or changing WPE8449/system input methods. Before mutation,
the current-source standalone launch contract passed and each original package
and complete data directory was copied to a private device-local backup.

Installed AMR SHA256:
`64128b883a4cec3c665f88e40e6623c34aefcb796727dbba73bceec8c62f9b92`.
It includes the later audio fix and naming cleanup. Both installers return
`ret=0`; the active `b` slot has `appName=Chromium`, keyboard marker `chromium`,
and the matching packaged engine SHA256
`3aaf2002c58de0c186820c9039ce4475586f9ccfa6d93ab5f2dce78938d54999`.
All pre-existing data-file hashes remain identical immediately after upgrade.

Rollback copies are `/userdisk/chromium-keyboard-update.7Hkju7/pkg` on Y07 and
`/userdisk/chromium-keyboard-update.iH5dO2/pkg` on Y02. Transfer AMRs were removed;
backups remain. Each successfully opens the index page. No browser, Weston or
GPU owner was started by this delivery; MiniApp273/224, boots and initial taint
0/4096 are unchanged. Real key presses, Chinese composition, OOPIF typing and
visual quality are still pending device acceptance; installation alone does
not certify those. Orange is offline and was not updated.

## Scope

This change copies the independently pinned PenChat decoder and plain-text Rime
dictionary into this repository. PenChat itself is not modified or required at
build/runtime. Its LVGL UI, platform input reader, service/event loop and system
keyboard launcher are not imported. Original notices and import hashes are in
`chromium/input-method/{licenses,provenance}`; legal/publication gates remain in
force, including the recorded upstream attribution limitations.

## Production Path

Configured evdev input continues through cooperative Weston, Wayland, Aura and
Views. There is no additional touch-device reader or Falcon coordinate mapping.
`LocalKeyboardView` is a full-window, non-focus-taking overlay: landscape places
keys left and editor/candidates right; portrait places editor/candidates above
the keys. Theme/language follow browser settings. Chromium renders all keys,
preview, scrolling candidates and controls with Views/Skia.

`NativeKeyboard` retains the actual focused `TextInputClient`, frame and node
identity. Composition and committed text use native IME operations, not JavaScript
value setters or replacement of the whole webpage field. Native key events and
RenderText provide deletion, selection and cursor behavior. Letters, numbers,
symbols, Chinese 26-key/T9, correction, exact T9 filters, copy/paste/cut/undo,
confirmation and dismissal are local. Clipboard is private Profile-context
memory, surviving logical tab replacement but not Profile/Guest destruction;
it is not a system-wide clipboard integration. OCR is outside keyboard scope.

Candidate lookup is sequenced off the UI thread, with one query in flight and
latest-revision coalescing. Old request/revision replies and candidate presses
cannot select a new request's word. Typing/deletion remain enabled while lookup
is busy. Learning is profile-specific and written atomically as bounded 0600
TSV, only on explicit completion. Guest/password/revealed-password input cannot
preview/export secrets or teach the dictionary. Input text is not logged.

Dismissal cancels an uncommitted composition; edits already committed to a
webpage remain, matching a native browser IME. It is not a transactional modal
editor that rewinds webpage state. With a pending composition, Done first selects
the first candidate (or commits raw spelling); press Done again to finish.
Enter explicitly keeps raw spelling. Numeric/URL/password fields initially use
the corresponding non-pinyin layout. Missing dictionaries leave direct input
usable and show an error; they never invoke Falcon as an automatic fallback.

MiniApp production props require `browser_keyboard_renderer=chromium`; the
Falcon textarea and mailbox polling are disabled. `--pen-keyboard-backend=system`
and the old bridge remain diagnostic-only compatibility code, not normal package
behavior. New runtime assembly binds decoder, Views overlay, resources, original
notices and locks to the actual engine receipt. Packaging rejects an older
engine without this capability rather than attaching dictionaries to an old ELF.

## Verification

- Decoder host and ASan/UBSan/leak checks: pass, including 26-key, T9, correction,
  fixed-prefix filtering, empty input, exceptions, storage permissions/links,
  confirmation-only learning, eviction and profile separation.
- Actual geometry/action code: sanitizer checks pass for 266x960, 280x936,
  568x1210 and their landscape variants, plus tiny/invalid bounds.
- Extracted production reply/privacy branches: sanitizer checks pass for stale
  jobs, request replacement, latest-query scheduling, close and password history.
- MiniApp local-only regression passes: no system keyboard session, listener,
  native mailbox poll or Falcon textarea enabled by default.
- Full ARM64 engine build: pass. Production dependency graph has 11063 targets,
  without Content Shell/test-support dependencies. The pinned vendor source
  stays byte-identical; only its separate GN target excludes Chromium's
  first-party unsafe-buffer plugin for three reviewed, range-bounded array
  accesses. Our wrapper/controller/Views keep the full checks. Host sanitizer
  tests still execute the original decoder.
- Fresh engine notice audit: complete, 274 components and 282 original notice
  files. This is inventory verification, not resolution of upstream grants or
  public-release approval.
- New stock-GPU runtime and AMR: assembled and validated, including AArch64 ABI,
  static dependency closure, source receipts, dictionary/notices and local-only
  keyboard capability. Physical UI acceptance remains pending.
- Repository checks were completed in segments: the initial `npm test` reached
  the toolbar fixture, which needed the new local-keyboard state; that fixture
  and the remaining checks were rerun. A historical license-profile assertion
  was pinned to its historical GN hash, with a separate current-keyboard profile
  check added. All segments then passed; no final single uninterrupted
  `npm test` invocation was performed. After the final clipboard-context change,
  ARM64 build, Profile storage, controller/geometry, resource, artifact-admission
  and standalone checks passed again. Host Python uses the prepared environment
  with Pillow/pyelftools, not the unprepared system Python.

## Built Candidate

Engine SHA256: `e7828a0745be1c41dcae7c0c43157aa96690e2dc36d00e48caff5ee4a1125b04`.

Runtime: `/srv/wpe-build/chromium-pen/runtimes/pen-m150-e7828a0745be-72cea985b13abb0f`.

AMR: `/srv/wpe-build/chromium-pen/packages/local-keyboard-final-20261101/miniapp-ddxc5bgg/8001779591038450.1_0_0.amr`.

AMR SHA256: `c9e9d6b8aa4016160cc0c79b32a9960d12607c744685b2219cda9a652fe20d4d`.
This is a bounded private development package with touch/capture diagnostics and
a 600-second deadline, not a public or unlimited-duration release. Existing
rollbacks, device installs and data were not replaced.
The earlier `c075c7b7a414` keyboard package predates the clipboard-context fix;
it is a superseded intermediate, not the current-source install candidate.

Y07 and Y02 are currently AArch64. Their occupied test-app roots and user data
remain untouched. No new keyboard rendering, actual Chinese composition, OOPIF
typing or touch accuracy on these devices is claimed yet. Source geometry and
regex-only UI scans cannot certify visual quality or real editing behavior.

Reproduce source checks with `npm test`; focused runners are
`chromium/tests/test_pen_pinyin_engine.py --sanitizers`,
`test_local_keyboard_layout.py`, `test_local_keyboard_controller.py` and
`test_pinyin_inputs.py`. Build through `npm run build:engine`, then assemble a
new runtime/AMR; never rewrite old manifests or launch-contract markers.
## PenChat Reference Alignment: 2026-11-01

This follow-up changes only the native keyboard layout/view and related tests.
It does not replace the controller, pinyin decoder, focus/IME protocol or data.

### Reference Evidence

The actual PNG was opened with `view_image` before editing, not inferred from a
description: `/persistent/home/ls-jl/dictpen/miniapp-projects/PenChat/.work/keyboard-capture-20261101/PenChat-0.2.16-113-keyboard-existing.png`.
It is936x280,29866 bytes, mtime2026-11-01 00:11:33.894332912+08:00, SHA256
`f2a4b983f16410110e57f0d6f3de72ba20cd8efd72c09dec206094e659be9079`.
This is the supplied existing PenChat capture, not a new device observation.

Observed structure: four keyboard rows on the left, staggered second letter
row, double-width delete, shorter bottom row, a large right-side editor,
top-right expand control and fixed bottom actions. The previous Chromium
implementation used five rows and permanently displayed two extra edit rows.

### Changes And Checks

- Shared C++ geometry now uses four rows and a61% landscape split. At936x280,
  the key region is566px wide and the editor begins at x578. Empty composition
  no longer reserves candidate/filter bands. Portrait keeps the keyboard below
  the editor; all rectangles remain bounded, including tiny hosts.
- Advanced selection/copy/cut/undo controls remain accessible via Expand.
  Layout, symbols, paste, Cancel and Done remain available in the fixed footer.
  PenChat's Official button is not copied as an inert or system-input entry.
- Dark surfaces,8px corners, fixed font steps fitted to the individual button,
  a larger completion action and native return/delete vector icons align the
  reference structure. Light theme and all existing input actions remain.
- ASan/UBSan geometry/action matrices pass, including expanded/composing states,
  all layouts/pages and supported landscape/portrait sizes. Production keyboard
  controller regressions pass. The actual pinned Chromium headers/GN flags
  syntax-check the keyboard view and six existing application translation units.
  The first attempts caught font-access/metadata API errors; the final run passes.
- Standalone source policy and `git diff --check` pass. Mechanical design scan
  reports no findings; it does not certify native rendering or touch behavior.

### Transferable Comparison And Limits

`/srv/wpe-build/chromium-pen/acceptance/keyboard-reference-20261101/` contains
`comparison.png`, `comparison.html` and `evidence.json`. The renderer compiles
the actual old/new C++ layout headers, records their hashes and draws those
bounds in HTML beside the unmodified reference. The comparison was also opened
with `view_image`. The PNG explicitly labels the generated panels as geometry
diagnostics: they are NOT Chromium Views screenshots or device acceptance;
font/icon rendering is illustrative. The portrait diagnostic is included.

No device was installed, restarted or injected in this follow-up; only ADB
availability/process state was read. No commit/push/publication was performed.
The installed AMR from the earlier batch does not contain these changes.
A fresh engine/runtime/AMR build and an owned Views/DRM capture are still needed
before claiming on-device visual/input acceptance. Do not retrofit the prior
AMR's source-bound launch contract to bypass that build requirement.

## Portrait Option And PenChat Interaction Follow-up

The forwarded PenChat source explanation was received and checked against the
clean local0.2.16 checkout, revision `ad338923c5a46faf28c10a18913d2b03e0602036`.
`editor.hpp` SHA256 is
`438bfd5aeecc3eccfd57eecda0d653ec8e19f61cf71d32091a9b949e54559027`;
`app_keyboard.cpp` SHA256 is
`e16f543c51555d535f002bf5f9f7c83414bf9f80721c8a06cef715a278bb80e7`.
No PenChat source, user dictionary or device data was modified or imported.
The adapted mode helper retains Apache-2.0 attribution and source identifiers.

### Confirmed Portrait Behavior

Settings / Appearance now contains `keyboard_landscape_in_portrait`, displayed
as "竖屏时使用横屏键盘" / "Landscape keyboard in portrait". It defaults to0,
persists in the existing SQLite `meta` table, and is global UI state rather than
a site/Profile preference. Invalid saved values fall back to off. No schema
migration or webpage reload is introduced.

When enabled on a portrait host, the SAME keyboard View receives swapped logical
dimensions and a clockwise90-degree `gfx::Transform::Affine(0,1,-1,0,width,0)`.
Views painting and target-event inverse mapping use that single transform.
WebContents, the host widget, DRM geometry and raw touch mapping are unchanged.
Off, landscape, square and zero-sized hosts keep identity presentation. Open,
resize, subsequent sessions and restarted Windows read the saved preference.
The original unresolved orientation choice was not guessed; this implements the
later explicit instruction to rotate only the keyboard, not squeeze columns.

### Adopted Interaction Rules

- Globe uses the source's `<2000ms` rapid three-layout cycle; ordinary taps
  toggle English and the most recently actually used Chinese layout. Content
  edits and explicit layout selection break the chain. Separate zh26/zh9 slots
  park raw composition and exact filters without committing them to the field.
- `pinyin_chinese_layout` is saved through the existing global store only after
  actual Chinese input/selection changes the preference, not while browsing
  layouts. This asynchronous write does not rebuild the active editor.
- Shift has lowercase, one-letter uppercase and locked uppercase states with
  the source's `<400ms` second-press boundary. Chinese uppercase is direct Latin
  input; Chinese punctuation mapping follows the source's ten mappings.
- Numeric/symbol pages use the source key rows; ABC returns to the main layout,
  and the next123 enters numbers. Switching pages commits pending raw input;
  switching Chinese/English layouts parks it instead.
- T9's1 opens the twelve-mark popup;2-9 append raw digits. A bounded vertical
  rail contains All/exact phonetic filters. All preserves raw digits, filters
  never insert Han characters, and deletion removes one raw character and
  clears the filter. Candidate consumption uses the engine's consumed count,
  not Han-character length. T9 has no Shift.
- Space/Done use a valid first candidate while composition remains; missing,
  pending or stale candidates do not erase/commit raw input. Enter commits raw
  letters/digits. Native replies retain request/job/revision ownership checks.
  Queries coalesce for35ms and permit only one worker request in flight.
- Unknown actions and stale exact-filter callbacks outside T9 fail closed;
  they cannot fall through to raw commit. Password transitions clear both
  parked slots, force English and disable Chinese layout controls. New input
  sessions reset transient menus and discard parked compositions.

### Native Adaptation Boundaries

The controller continues to use Chromium TextInputClient composition/commit
APIs, including native iframe focus, UTF-16 selections and field constraints;
it does not port PenChat's full-text editor storage or JS value replacement.
The pinned Aura `ClearCompositionText` calls `ImeCancelComposition`, while
`InsertText` calls `ImeCommitText`; native Views Textfield cancels its model
composition. Cancel clears the current composition, not all previously committed
webpage edits. Done does not synthesize Enter to submit a web form; Enter retains
the native field behavior. Address/native setting confirmation keeps its existing
callback semantics.

Globe long-press opens the same layout popup and consumes its following tap,
using Chromium's native gesture threshold (default500ms), not a claimed450ms
PenChat timer. PenChat's accelerating hold-delete, full editor selection gestures,
compound-learning chains, OCR and official-keyboard UI were not copied. Existing
Views editing tools, single delete routing and confirmed-choice learning remain;
this patch is not a claim of complete PenChat editor parity. No LVGL/Falcon
renderer or PenChat private user dictionary dependency is introduced.

### Verification And Handoff

- Production modes and geometry/action tests pass ASan/UBSan. The thirteen
  extracted production-controller scenario groups pass with explicit native
  editing/focus/base-utility/async-transport mocks. They include parking, stale
  results/exact actions, partial consumption, page resets, uppercase, password
  transition and reentrant session replacement.
- Actual native layout/toggle/resize method bodies run against mocked Views
  boundaries. All key centers round-trip through the production affine data at
  supported and narrow dimensions. This is not real-device gesture acceptance.
- The19-case embedder suite passes, including real SQLite close/reopen tests for
  on/off restoration, Guest/global scope, preferred Chinese layout and retained
  unrelated metadata. Preference effects verify no page reload.
- The real pinned pinyin decoder/wrapper passes normal and ASan/UBSan tests for
  zh26, T9, correction, learning/privacy, corruption, limits and allocation
  failures. Fifteen pinyin source/build-binding tests pass.
- Nine translation units pass syntax checks using actual pinned Chromium GN
  flags/headers. This does not constitute a linked engine build or AMR.

Transferable HTML geometry diagnostics (NOT Views/device screenshots):

- `/srv/wpe-build/chromium-pen/acceptance/keyboard-options-delivery-20261101/comparison.png`
  includes reference, old/new, T9, popups, numeric/symbol pages and portrait pairs.
- `/srv/wpe-build/chromium-pen/acceptance/keyboard-portrait-delivery-20261101/comparison.png`
  focuses on the full-keyboard portrait OFF/ON pair. Both directories include
  HTML and `evidence.json` binding reference, layout/view/surface and renderer
  hashes. The reference and generated comparisons were opened with `view_image`.

This follow-up is source-only. No engine/runtime/AMR was built, installed,
published or pushed, and no device input or user-data mutation was performed.
The earlier installed AMR does not contain these changes. Physical touch/IME,
cross-iframe behavior, widget transformation rendering and natural interactions
still require an authorized fresh build and device trial.

## Light Keyboard Colors: 2026-11-01

This source-only follow-up changes keyboard colors and feedback only. The layout
and keyboard-surface hashes remain respectively
`1ed250daf15e24b9742fa9ccdcc96c5a243621b7afa39add4554351b8e704c50` and
`12a097102d94f6370cded742e1957f6c3d2a708ecc0347b9f0a90a531e98b98c`.
The input controller, portrait preference/transform and user storage are unchanged.

`pen_local_keyboard_theme.h` provides the production palette and state colors.
Light uses the browser's `#f1f3f4` canvas, white surfaces, `#202124` text and
`#1a73e8` accent. Selected controls have a pale-blue surface and dark-blue text;
Done remains the solid-blue primary action. Disabled text/icons, hovered/pressed
backgrounds and focus outlines are explicitly defined instead of inheriting
incompatible defaults. Preview/selection, candidate rows, status, popup surfaces
and their boundaries use the same roles. Outlines are painted without changing
border insets, keyboard geometry or hit regions. Buttons remain non-focusable so
they do not steal the native editor/IME target.

Dark retains its existing base colors and the native MdTextButton feedback path.
Returning to dark removes light-specific hover/pressed/disabled image overrides
and restores the native disabled-color role. Candidate hover highlighting and
extra outlines are light-only; selection/revision/activation logic is unchanged.

Verification:

- Production palette ASan/UBSan:132 checks,0 failures. Lowest tested text
  contrast4.505031:1; lowest required enabled boundary contrast3.214757:1.
- Extracted actual `ConfigureColors`, `UpdateColors` and `StyleAction` methods
  pass hover/pressed/focus/disabled/selected and light-dark-light transition tests
  with mocked Views/painter boundaries. No actual native ink-drop pixels are
  inferred from this fixture.
- Existing geometry, portrait-surface and13 production controller action groups
  pass their sanitizer regressions. Actual Chromium-header syntax checks pass
  for the nine application translation units; source/build-binding tests pass.
- Mechanical design scan reports no findings. This does not certify physical
  readability, native high-contrast behavior or complete widget rendering.

Transferable comparisons, rendered from actual C++ geometry and palette:

- `/srv/wpe-build/chromium-pen/acceptance/keyboard-light-theme-20261101/light.png`
- `/srv/wpe-build/chromium-pen/acceptance/keyboard-light-theme-20261101/dark.png`
- The same directory contains HTML, `evidence.json`, source/output hashes and
  the132-case contrast report. Both PNGs were opened with `view_image`.

These are clearly marked HTML diagnostics, NOT Chromium Views/device captures.
Dark state swatches show legacy base colors and explicitly do not simulate
native feedback. No engine/runtime/AMR build, installation, device access,
publication or push was performed. Device visual/theme-switch acceptance is
still pending; the existing installed package is unchanged.

## Keyboard Build And Installation: 2026-11-01

Following explicit installation authorization, the current keyboard implementation
was rebuilt and installed on both online AArch64 devices. The reviewed engine
notice profile now binds the updated keyboard BUILD.gn; no license text or
validation rule was bypassed. Assembly used tmpfs scratch after the normal disk
reserve rejected disk staging. The completed runtime passed88 AArch64 ELF ABI
and static dependency checks and current-source package launch admission.

- Engine SHA256: `dd028b79809b27a6984712614fc485eae1f1fa5630cde61866e15003ba6e8bc0`.
- Runtime: `/srv/wpe-build/chromium-pen/runtimes/pen-m150-dd028b79809b-da20d325ea45c6b5`.
- AMR: `/srv/wpe-build/chromium-pen/packages/keyboard-install-20261101/miniapp-hf847y7w/8001779591038450.1_0_0.amr`.
- AMR SHA256: `be053d329272b54590d82b609ef7aef7939ecc51c2519421e3288dc3cce660bd`.
- Y07 `7G12000010905426`: preserving install, physical launcher click and GPU
  presentation passed; first presentation2.019s, native orientation.
- Y02 `MEA2300009007113`: same checks passed; first presentation2.817s, native
  orientation. Its existing browser was stopped through system Home before update.

Both installations preserved data-file hashes before launch. Home shutdown was
orderly, owned planes/modules returned to baseline, and final process checks
found no browser/supervisor/Weston processes. Existing boot, MiniApp identity
and kernel taint remained unchanged. Evidence is under
`/srv/wpe-build/chromium-pen/acceptance/keyboard-install-{y07,y02}-20261101`.

Palette132 checks, actual color-method transitions,13 controller action groups,
portrait-surface transforms,15 pinyin bindings, launcher and system-keyboard
terminal regressions were rerun successfully. This was not a full npm test run.
Device smoke certifies installation, native presentation and cleanup only;
natural keyboard editing, theme pixels and rotated keyboard interactions remain
pending hardware acceptance. No push or public release was performed.

## PenChat Interaction Review: 2026-11-01

The complete PenChat0.2.16 keyboard controller, editor model/layout and pinyin
service were reread, together with dispatch, keyboard/pinyin/edge tests. Its
clean source remains unchanged. Reference SHA256 values:

- `app_keyboard.cpp`: `e16f543c51555d535f002bf5f9f7c83414bf9f80721c8a06cef715a278bb80e7`.
- `editor.hpp`: `438bfd5aeecc3eccfd57eecda0d653ec8e19f61cf71d32091a9b949e54559027`.
- `editor_layout.hpp`: `86fffc16f430f48be9f04baada352545b80d92da8281058b8d51a17a32dd8806`.
- `pinyin.cpp`: `854a3383e2da0574902a39eb357f2a3b5b782aaa1ae7030ee72d1f44572d0358`.

The Chromium implementation now provides:

- Backspace hold: first repeat450ms, then160/140/120/100/80/60ms, with no
  extra release deletion. Capture loss, cancellation, hiding, disabling, blur
  and multitouch stop held actions. Synthesized mouse events cannot duplicate
  touch or restart timers. Synthesized touch cancellation still retires contact
  IDs. A new local session starts with an empty contact set.
- Separate candidate-expansion and editing-tools controls. Compact candidates
  scroll horizontally; expanded candidates wrap and scroll vertically. Both
  drawing and hit testing use font-measured cells. Results retain revision and
  press guards. Every supported compact viewport fits at least one44px row;
  expanding candidates preserves keyboard and footer geometry.
- Preview double-tap/long-press word selection uses Chromium RenderText. Clicking
  a caret/selection while composing commits raw pinyin and applies that selection
  on the same tap, with target/session reentrancy checks. T9 fixed spelling is
  visible beside the raw digits.

Production-method tests pass35 press scenarios,8 contact-routing scenarios,
16 controller-action groups, geometry/rotation, palette/theme transitions and
the real pinned pinyin decoder/learning/storage checks under sanitizers. The
platform APIs in extracted-method tests are explicit mocks. Engine compilation
checks the real Chromium APIs; none of those host checks alone certify gestures
or pixels on hardware.

The C++-geometry HTML comparison at
`/srv/wpe-build/chromium-pen/acceptance/penchat-keyboard-improvements-20261101/comparison.png`
was visually inspected. It includes expanded/compact candidates and portrait
cases, with illustrative candidate measurements and icons. It is not a device
capture. Full PenChat editor transactions, magnifier/selection handles,
clipboard history, compound learning, OCR and keyboard-settings parity remain
outside this batch; original attribution/license texts are retained.

### Native Editing And Measured Delivery

Manual review of the initial device captures rejected their editing behavior:
letters appended to the old address and held Backspace did not remove them.
Those collectors completed their action/launch flow; their earlier `passed`
receipts do not constitute successful text editing. The first Y07 capture
attempt also stopped on an observer's incorrect `/tmp` endpoint assumption;
the observer now checks the session-owned `/run/pen-browser-.../capture.sock`.
All earlier evidence is retained.

The actual Linux InputMethodAuraLinux implementation requires fabricated
virtual-keyboard events to carry `ui::kPropertyFromVK`. Without it Wayland's
physical-key peek/key handling can filter these edit commands. LocalKey now
tags both press and release using Chromium's published constant and property
size, taking its post-IME route. The actual-method fixture asserts the property
on every dispatched key. Covered native Textfields also retire their original
touch-selection handles when opening the preview, avoiding blue handles over
keyboard keys.

Final engine SHA256:
`2cbb1de57dc917fc1b327fe1a0ffdcd323c503d2721dbe2994beea457e67cd51`.
Its bound runtime is
`/srv/wpe-build/chromium-pen/runtimes/pen-m150-2cbb1de57dc9-0213e9ea1bacc083`.
Notice discovery282 originals/274 components, ARM64 ABI/static closure88 ELFs
and current-source launch admission pass. The full npm test suite was not run
in this batch; targeted source/sanitizer tests and the real engine build were.

Both devices ran the explicit capture-enabled package with physical keyboard
taps/hold and no CDP. Y07 used portrait26-key; Y02 retained its nine-key preference
in landscape. Actual retained-DRM PNGs were opened and visually checked:
Select All followed by typing produced exactly `qwe`, holding Backspace1100ms
left an empty preview, candidates expanded, and choosing the first candidate
produced `你好`. Address edits were cancelled without navigation. The images
are real device framebuffer captures, unlike the earlier HTML comparisons.
They do not certify optical scanout, every gesture, all rotations or all web
editors. Sources and user preferences were not reset.

Capture evidence:
`/srv/wpe-build/chromium-pen/acceptance/penchat-keyboard-{y07,y02}-native-edit-20261101`;
visual review with image hashes:
`/srv/wpe-build/chromium-pen/acceptance/penchat-keyboard-pixel-review-20261101.json`.
Capture AMRs/receipts are archived under
`/srv/wpe-build/chromium-pen/acceptance/penchat-keyboard-capture-artifacts-20261101`.

Both devices were then updated to the ordinary package, SHA256
`18948e4cfcc6c7dbaa24b9048efb5bcfeefa268714b48eab52e8ddb68d3a0200`, at
`/srv/wpe-build/chromium-pen/packages/penchat-keyboard-native-edit-20261101/miniapp-oy3ssyhv/8001779591038450.1_0_0.amr`.
Ordinary GPU first presentation was2.098s on Y07 and3.783s on Y02. Preserving
installation, actual launcher start, orderly Home and return of owned modules/
planes pass on each. Final processes are stopped; session-matched stale capture
markers were removed after confirming their sockets gone. Normal delivery
enables neither capture nor remote debugging and has no diagnostic deadline.
Orange is offline and has no acceptance from this batch. No commit or push was
made. Only verified expanded package duplicates were pruned; AMRs, receipts,
source and device backups remain.

### Candidates Above Preview

The candidate band now precedes the editing preview, directly below the
pinyin/status heading, in both orientations. Expansion, candidate scrolling,
key geometry, editing tools and footer behavior are unchanged. The existing
ASan/UBSan geometry matrix and `git diff --check` pass. The generated geometry
comparison was visually inspected; it is an HTML diagnostic, not a new device
capture of the keyboard.

Rebuilt engine SHA256:
`62a287438f6c6d1d278e4e9a784678b12bdc44867327e52d4cce6659734a2197`.
Runtime:
`/srv/wpe-build/chromium-pen/runtimes/pen-m150-62a287438f6c-3866ec0654b7e069`.
Ordinary AMR SHA256:
`c26b96bbd68cfc83e60dfee11796fbce9b5f262ec2377e648695ed4552a4e4f7`, at
`/srv/wpe-build/chromium-pen/packages/keyboard-candidates-top-20261101/miniapp-gcbt5k5n/8001779591038450.1_0_0.amr`.

Current-source launch admission, notices and runtime checks pass. Preserving
installation and native launcher/Home smoke pass on Y07 (first presentation
1.819s) and Y02 (3.382s), with actual GPU presentation and unchanged data hashes
across installation. Y02's initial attempt correctly refused to install over
a running browser; it was stopped through normal Home before the successful
retry. Evidence is under
`/srv/wpe-build/chromium-pen/acceptance/keyboard-candidates-top-y07-20261101`
and `keyboard-candidates-top-y02-delivery-20261101`. Both finish stopped, with
owned planes/modules returned. This smoke does not re-certify keyboard pixels
or all input paths; the preceding physical keyboard evidence remains separately
recorded. No full npm test suite, commit or push was performed for this reorder.

## Touch Editing And Official Handoff (2026-11-01)

The right pane now reserves44px for candidates and24px for raw pinyin/T9 code
or status, then the preview and footer. Editing-tool expansion and the duplicate
26/123 footer controls are removed; Official is a one-session handoff. The globe
and left numeric-page key retain their original functions. Portrait orientation
preferences are unchanged.

The unfocused RenderText preview supplies the green cursor, long-press caret
drag/magnifier, word selection, draggable endpoints and contextual edit actions.
The real native TextInputClient remains authoritative. Passwords are obscured,
with copy/cut denied. Capture-only gesture tracing contains event types/counts,
never input text. Both touch-derived and other synthesized mouse events must be
ignored, and outer-container lifecycle events must not cancel a child gesture.

Official handoff preserves the native composition/selection and parked local
state. System updates are buffered; only a verified terminal text edits the
target. Cancel/open failure/timeout resumes the retained local state, provided
its target is still current. Old UUID/session replies cannot resume new targets.
The ordinary MiniApp bridge is available but opens only from native requests.

Hardware exposed a separate15s host-departure watchdog killing the browser
while the global official IME was open. Retention now requires an owned request,
browser session and live global UUID, bounded by120s; configured HOME still wins.
JSAPI optionally supplies the trusted third-party system registry, whose Y02
`Youdao_IM` entry is absent from its minimal HOME registry. Missing/ambiguous
metadata cannot replace HOME authority. Navigation commits also no longer
overwrite an address field while a local or suspended official edit owns it.

Do not count early collector `passed` results as editing acceptance: initial
captures showed an unselected cursor, residual text and navigation overwrites.
The observer now uses a bounded80ms inter-tap gap, requires selection pixels and
two green handles, and checks an actual handle crossing. Early failed evidence
and natural official cancel/confirm observations remain in the dated acceptance
directories. Final same-artifact hardware acceptance is recorded below when
complete, not inferred from the host sanitizer tests.

The runtime keyboard binding is now `views-pinyin-v2`. Historical v1 evidence
remains read-only inspectable, but current packaging still requires exact v2
source/overlay/build bindings. Never upgrade an old AMR by adding a marker.

### Final Same-Artifact Device Acceptance

The qualified engine is
`5192d090d34add0bc37dd77e3708c14b3cec6c039fa6387ae2039059738b7dde`.
Runtime:
`/srv/wpe-build/chromium-pen/runtimes/pen-m150-5192d090d34a-5b181169e6d24abd`.
The source-bound capture AMR is
`5dcd86b94da3beee7c206d24be3c12ad634624146e7a5f886ae5d3a43e653e4a`.
Full `npm test` passes, including the extracted production editor, handoff,
candidate and targeting methods under ASan/UBSan. Shaping/platform fakes in host
tests do not certify the physical font or every web editor. The final root-only
targeting guard also passes its recursive regression and the ARM64 build.

Two additional hardware failures were corrected before qualification:

- Native address Select All must use the actual selection API; relying on a
  synthesized Ctrl+A left residual text. The collector now requires an empty
  preview after held Backspace, not merely a surviving process.
- Views rect-based touch targeting could prefer the small toolbar button below
  the full-height candidate view. Modal point targeting now confines keyboard
  contacts to its subtree. The first implementation recursed because children
  inherit the root targeter; that failed build is not delivered. The qualified
  version redirects only the actual root entry and uses normal child recursion.

Actual retained-DRM captures and natural system-IME replies pass on both Y02
(`MEA2300009007113`) and Y07 (`7G12000010905426`):

- English replacement produces `qwe`; held deletion leaves no text pixels.
- Long hold shows a green caret and magnified text; double tap produces a word
  selection with two green handles, and dragging one end across the other
  changes the selected word without losing the fixed endpoint.
- Chinese candidates precede the raw `nihao` line; expansion and first-candidate
  selection produce `你好`, with an empty composition line afterward.
- The official button opens the real system editor. Physical cancel returns
  to the local keyboard; physical confirm reports `native_value_verified` and
  keeps the browser running. No response files were forged.
- Home releases browser processes, owned plane and modules; MiniApp PID, boot
  and kernel taint remain unchanged. Installation preserves existing data.

Evidence directories are
`/srv/wpe-build/chromium-pen/acceptance/keyboard-touch-editor-y02-root-entry-20261101`
and `keyboard-touch-editor-y07-root-entry-20261101`. These are address-editor
trials, not a new qualification of every iframe, password field, rotation,
system-IME selection/composition API or optical scanout. Handoff failure,
timeout, stale replies, parked composition, passwords and multi-touch
cancellation have production-method regression coverage; not all were injected
on hardware in this batch. No private textarea selection/composition SDK was
available, and this change does not invent one.

The ordinary package disables capture and remote debugging and has no
diagnostic deadline. Its AMR SHA256 is
`8984430af7d8746dee1b0e794e2b6864aae1235907cf7becc00f71b0d73c8d88`:
`/srv/wpe-build/chromium-pen/packages/keyboard-touch-editor-20261101/normal/8001779591038450.1_0_0.amr`.
Receipts and the separate capture artifact are archived alongside it; copied
artifacts pass current-source launch admission again. Normal-package device
results are recorded separately under `keyboard-touch-editor-{y02,y07}-normal-20261101`.
Both ordinary-package trials pass: GPU first presentation is3.746s on Y02 and
2.279s on Y07. Data hashes across installation are unchanged. Both finish with
all owned browser processes stopped, owned plane disabled and modules returned;
Y07's initially sleeping display is restored to sleep. Neither device retains
a live diagnostic capture endpoint. No commit or push was made for this batch.

### Touch-Disabled Ordinary Delivery Correction

The ordinary AMR `8984430a...` above is **superseded and not suitable for use**.
Its packaging invocation omitted `--touch`, leaving
`browser_input_enabled=false`; the capture package had it enabled. Its earlier
ordinary smoke certified presentation and Home, not interaction. The user
correctly reported that the entire browser had no touch. This is a packaging
regression, not evidence that cache cleanup removed a device input component.

Ordinary packaging now enables the configured seat by default and refuses
`--no-touch`. Output-only diagnostics remain explicitly available with capture
or CDP; diagnostic GPU cohorts still require their existing explicit touch and
bounded admission. Scene, control-center, foreground and configured-device
arbitration are unchanged. The source MiniApp default is also enabled.

The preserving-install actor now refuses touch-disabled manifests/receipts
before device access. Normal delivery must additionally prove that the actual
configured evdev seat opens the native address keyboard and reaches its Cancel
button, rather than treating a presented framebuffer as input acceptance.
Parser regressions exercise the real packaging entrypoint for default ordinary,
explicit touch, rejected ordinary no-touch and diagnostic opt-in behavior.
Replacement artifact and per-device results are recorded below after testing.

Replacement ordinary AMR SHA256:
`ebb1f625b635f924c2998732e0c8dafe05d9fc1f517f6711516467cc5f41146e`.
Package and receipt:
`/srv/wpe-build/chromium-pen/packages/touch-delivery-fix-20261101/`.
The engine, platform and JSAPI binary are unchanged; the new source-bound AMR
contains the corrected configuration. Capture/CDP remain off, timeout remains0,
and saved user data are preserved across installation.

Y02 and Y07 both pass current-source admission, preserving update, actual
configured-seat address tap, native local-keyboard Cancel, GPU presentation and
orderly Home. First presentation is3.280s/2.470s respectively. Evidence is under
`/srv/wpe-build/chromium-pen/acceptance/touch-delivery-fix-{y02,y07}-20261101`.
Each result now has `ordinary_touch` observations in addition to presentation.
Both finish stopped with owned planes/modules returned and unchanged MiniApp,
boot and taint; Y07's initial display sleep is restored. These tests do not
certify every website gesture or a new graphics/driver behavior.

Full `npm test` completes with exit0, including12 packaging/preflight cases and
the shared ASan/UBSan tests. The bad input flag, missing flag and non-boolean
manifest/receipt forms are rejected before output-directory creation or ADB.
Log: `/srv/wpe-build/chromium-pen/logs/touch-delivery-fix-npm-test-20261101.log`.
The sealed before/after configuration, identical runtime/engine/JSAPI payloads
and device evidence are summarized in
`/srv/wpe-build/chromium-pen/acceptance/touch-delivery-fix-root-cause-20261101.json`.
