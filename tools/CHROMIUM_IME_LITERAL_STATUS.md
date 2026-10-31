# Literal Keyboard Text Preservation

## Reproduced Failure

On the first ARM64 X7, `ime-literal-baseline-20261016-a` opens the real global
system keyboard on the fixture value `{"value":"keep literal"}`. Without
editing, physical Confirm changes the page to `keep literal` and dispatches
one trusted native input. The failed receipt retains both observations and
orderly cleanup. No protocol peer supplies a terminal response.

The shared MiniApp event decoder recursively parses strings even after entering
a named `value/text/contents` slot. Separately, the bridge parses already decoded
text again in both the final-response path and nonterminal textEditFinished
forwarding. Fixing only the event decoder would leave the second corruption.

## Fix And Host Coverage

Serialized event envelopes still support the existing wrappers, arrays, records,
depth bound and empty-string handling. Named text slots preserve literal strings
instead of interpreting their contents as another event. Internal terminal
publication consumes an already decoded string; missing text alone falls back
to the latest state. Nonterminal forwarding wraps its decoded value explicitly.
Terminal detection also refuses to interpret a string inside a value slot as
metadata: text containing `editConfirmed:false` must not cancel the session.
No new backend heuristic, private IME API or DOM value setter is introduced.

The initially failing event/state tests now pass. Coverage includes literal
objects/arrays, embedded editConfirmed fields, explicit empty text, serialized
outer events, the actual global listener-to-terminal bridge, textarea incremental
and both terminal paths, de-duplication, sequence and WPE/Chromium session rules.
The actual HTML fixture controller and literal-result validator are tested;
incompatible diagnostic options are rejected before any ADB access.

Full `npm test` passes, including existing native ASan/UBSan tests. This is not
a Chromium-wide sanitizer build or real textarea-firmware acceptance.

## Device And Artifact Evidence

`ime-literal-{cpu,gpu}-20261016-b` each passes four natural, unchanged
confirmations: a JSON object, array, nested terminal-looking object and Chinese
plus Emoji. Every value remains byte-for-byte equal and dispatches **zero**
page input events, with one keyboard opening per physical activation. The GPU
case additionally verifies Mali composition/WebGL and scoped process mappings.
Seeded Unicode preservation does not mean natural Chinese composition was newly
tested here.

| Package | SHA256 |
| --- | --- |
| Failing control | `7ecb572dc29b8a42f2c1c419a58f7c8523cabd36aea33bc0a5c5f8f0f37b2eb7` |
| Fixed CPU | `7cdc606e2582e660c116a8394be51555491617001e048238aa0a8f91047ae668` |
| Fixed Mali | `b4e529f0a6e63cf22b45f7bc346355d708b905747e26b81ee7c65707ba7f0527` |

The control and fixed CPU have identical native runtime/JSAPI/fixture inputs;
only `src/utils/keyboard-event.js` and `src/utils/keyboard-bridge.js` change in
the MiniApp sources. The existing 7a24 engine, c133 JSAPI, f0a97cc7 CPU and
7aa53218 Mali runtimes are reused, not recompiled. Packaging retains single-
engine, ABI, dependency, manifest and native-supervisor checks, never run.sh.
`ime-literal-delivery-summary-20261016.json` binds archive hashes, changed sources,
fixture and raw failed/passing observations. The initial fixed `-a` packages are
intermediate: both final packages are rebuilt after the nested-terminal guard,
then rerun rather than borrowing their earlier device results.

`ime-literal-delivery-cleanup-20261016.json` independently verifies owned processes,
modules, plane75 framebuffer, IPC, forwarding and test installation absent
before final normal recovery, then stock MiniApp with taint zero. The final
CPU/Mali pair has no intervening reboot. WPE/default data and all rollback archives are retained;
archive-verified duplicate staging is pruned after testing.

This closes the confirmed literal-text corruption, not arbitrary caret/range
transfer, composition, real textarea IME, a new OOPIF matrix, slow firmware
external-close behavior, second-SKU acceptance or the full adaptation goal.
