# Native IME Reentrancy And Focus Ownership

## Production Change

Source review found that ApplyNext checked its target before editing, but then
called native selection/insert/delete methods and unconditionally started the
verification timer. Those methods can synchronously notify observers. A
cancelled/replaced request, destroyed owner or changed target must not receive
the remaining edit or start an orphan verification loop.

`ApplyKeyboardEdit` is the production dispatch helper, not a parallel test model.
It revalidates ownership before selection, after selection and after mutation.
NativeKeyboard binds a weak owner plus the exact request ID, then checks both
again before reporting errors or scheduling verification. A replacement request
is never failed by its predecessor's callback. Unchanged text does not mutate
selection; unsupported selection still fails explicitly for the current owner.

ASan/UBSan runs that production helper with synchronous callback injection:
owner destruction, request replacement and target loss during selection and
insertion, selection refusal, an initially stale target and unchanged text.
Existing UTF-16 projection/idempotency cases also run. These are host tests of
the actual dispatch implementation, not an observed hardware crash or a full
Chromium ASan build.

## Actual Focus And Old-Reply Trials

The opt-in `ime-controls.html?focus=1` fixture transfers focus while the real
global system keyboard is open. One case retains the old node, the second
removes it. It does not use production JavaScript discovery/value setters.

CPU and Mali trials each verify:

1. A physical tap opens the old field exactly once. Script focus transfer
   terminates its request as superseded/editable_node_changed; it does not
   automatically open another keyboard.
2. The still-visible system IME is naturally cancelled when necessary. A fresh
   physical tap opens the new native target under a different request ID.
3. An explicit negative file peer publishes update and confirm with the **valid
   current session but obsolete request ID**. The new request remains active;
   neither control changes and no trusted input is emitted by those replies.
4. Physical Q/confirm on the real new keyboard changes only the new field from
   next to nextq, emitting exactly one trusted native input. The original field
   stays abc with zero inputs, including after its node is detached.

The negative peer is not textarea-firmware acceptance. No input-permission file
is forced; authoritative primary visibility/input-gate return is awaited.

| Receipt | Ready | Orderly Home cleanup |
| --- | --- | --- |
| native-ime-focus-20261015-a | 1.171s | 0.764s |
| native-ime-reentrancy-controls-20261015-a | 0.858s | 0.796s |
| native-ime-focus-gpu-20261015-a | 1.622s | 0.973s |

The control regression performs four natural confirms/four cancels for password,
multiline, rich contenteditable and closed ShadowRoot, plus rich-text backspace.
Unchanged strong markup survives. Foreign-session/sessionless replies are also
rejected. The Mali focus trial confirms composition enabled before/after,
WebGL frame progress 32 to 90 and 842 to 901, and Mali mappings only in GPU and
Weston. Ready observations and animation counters are not performance claims.

## Build And Identity

Local six-job/one-link build, 20-patch replay, explicit production overlay and
11020-target no-test-dependency gate pass. CPU/GPU runtimes validate 75/85
AArch64 ELFs, ABI and dependency closure. Full npm test, native sanitizers,
fixture/preflight checks and native-launcher rejection tests pass. Startup is
browser-spawn/browser-supervisor ELF; run.sh is not packaged or used.

- Unstripped engine SHA256:
  `cb36cf46bd7fb52f0cb82a1c4ba9efd9fb877bfaae12921322971e4ea53be038`.
- Stripped engine SHA256:
  `3da2ccc25d1cebbeea77f4f3042d97385378be840d5106c3475ef2911d8e6d26`.
- CPU runtime: `pen-cpu-m150-cb36cf46bd7f-ba0caed1`.
- Private GPU runtime: `pen-m150-cb36cf46bd7f-8beb35f5`.
- CPU focus AMR SHA256:
  `6071e040a5398430c581f10054324fdae1d87e012fa458c331289fa1ff5cdf4f`.
- CPU controls AMR SHA256:
  `c1ede798abd0aeedc2441c48ac9d25e20ac0c67c6ae9f1d181cf1c11d175c19b`.
- GPU focus AMR SHA256:
  `2323025cdf8628de4d2affa10f907bcbace63f90b53b19425de328201d638095`.
- Fixture SHA256:
  `ebd783876e8714331447ccac5799eac16d8f7c7eee74bf86d3005d60f0f0c592`.

Private artifacts and raw receipts stay under `/srv/wpe-build/chromium-pen`.
Every trial restores stock MiniApp 1833/1320; owned plane, children, forwards,
server, installation and loaded modules release. GPU's unsigned-module taint
4096 is expected and never manually cleared; ordinary post-cleanup reboot and
its recovery receipt restore stock MiniApp 1822/1316 and taint zero. WPE/data
are untouched.

Three archives, receipts and canonical runtimes are retained. Only duplicate
generated assets/Falcon assets are removed after every byte is checked against
the corresponding AMR, reclaiming 1540586430 logical bytes. The explicit stage
allowlist and archive hashes are in native-ime-focus-stage-prune-20261015.json.

## Still Required

The public keyboard notes return cursorIndex without specifying its unit and
expose no initial selection field. This batch does not guess a unit or add
unsupported configuration. Arbitrary caret/selection and composition transfer,
real textarea firmware, another SKU, this binary's complete rotation/media/
performance matrix, Guest controlled-restart semantics, official CPU/VPU and
public-release gates remain open. The complete adaptation goal is still active.

## Public Cursor Observation, 2026-10-16

The isolated API-only probe now has an explicit `--cursor-layout` build mode,
restricted to `observe`, and a matching `--cursor-confirm` device action. It
starts the documented global keyboard with fixed ASCII/Emoji/Chinese text,
physically appends Q and naturally confirms. No extra native configuration keys,
private IM_PANEL signals, remote-close retries or browser runtime are used.

Two fresh test-app installations on the first SKU return one matching terminal
each: numeric cursorIndex=6, text length=6 UTF-16 units and 5 Unicode codepoints,
with exact expected text equality. The fixed text is 10 UTF-8 bytes; index6 is
inside a multibyte character under that interpretation. These observations are
consistent with UTF-16 units for this firmware's submitted end position. They do
not establish a universal contract, an interior caret, a non-collapsed selection,
initial cursor positioning or arbitrary composition transfer.

Private receipts: `ime-cursor-probe-20261016-{a,b}/receipt.json`. The final probe
AMR is `ime-close-q17mqn6m/8001779591038450.1_0_0.amr`, SHA256
`6a2a1f5096f4ffc5b2cfeb504055f38680cad0daf536ad873bb453fcd8216643`;
Vue source SHA256 `3bc40bcc55316e8217b3737d94bcaa6a3324fe485ddfc61f9a26fa398fa0f608`.
Only bounded type/index/length/equality metadata is logged, never input text.
Tests execute the real diagnostic component for Unicode, malformed data,
non-numeric/negative indices, wrong/empty UUIDs, duplicate terminals, bounded
logs and absence of remote-close calls. Preflight rejects a cursor action with
the wrong archive before contacting ADB; existing foreign-device/occupied-data/
reused-tag checks remain. Full npm/check passes with the existing cnpm warning.

The local HaasUI documentation does expose **textarea component**
`getCursorPosition(callback)` and `setCursorPosition(index)`, as well as native
text editing helpers. Source ID is `app/ui/textarea`, available under
`$DICTPEN_ROOT/haasui-docs/docs/app/ui/textarea.md`; SHA256
`f3866fedb85361b475e868208ebe10a5e338107208d556ee619ab5b7870db49e`.
This opens a documented path to test initial collapsed-caret placement for the
textarea backend. Availability, index units, focus timing and whether setter
calls emit input events still need actual component checks. These are not
global.startTextEdit parameters, and no range-selection setter is documented.

Both observations return naturally without a rescue. The independent probe app
is uninstalled, its temporary files removed and stock MiniApp remains PID1805/
birth1307, unpaused. `ime-cursor-probe-cleanup-20261016.json` verifies no browser
children, owned modules, plane75 allocation, IPC or forwards and taint zero,
without reboot. WPE and user data remain unchanged. This batch changes diagnostic
tools only: production cursor transport and selection behavior are not promoted.

## Textarea Component Cursor And Focus

The explicit `--component-cursor` addition runs only with the Unicode/global
observation above. After its natural terminal and onShow, it exercises documented
textarea getters/editing methods plus the adapter's existing focus method on a
separate fixed-text component with **softInputEnable=false**. It never opens a
second keyboard or calls a remote-close fallback. Async operations stop on hide,
destroy, a replacement request, completed step or timeout. No component result
is used to learn or certify a keyboard backend.

`ime-component-cursor-20261016-a` first passes read/set/append/backspace without
focus. `ime-component-focus-20261016-{a,b}` then pass all five stages on the real
first-SKU component:

| Operation | Native Cursor | UTF-16 Length | Input Events During Stage |
| --- | ---: | ---: | ---: |
| Read initial fixed text | 0 | 5 | 0 |
| Set cursor after ASCII + Emoji | 3 | 5 | 0 |
| Focus with soft input disabled | 3 | 5 | 0 |
| Append Q at that cursor | 4 | 6 | 1 |
| Backspace the appended Q | 3 | 5 | 1 |

Actual native value getters verify the expected middle insertion, then restoration
of the original text. This tests more than a setter/getter echo and establishes
UTF-16 interpretation for these component operations. The captured component
screen shows the middle caret and no keyboard. It does not prove the same focus
behavior with softInputEnable=true, a browser request or a non-collapsed selection.

Host tests execute the real component controller. A codepoint-indexed fake is
correctly rejected by the value check despite matching numeric set/get positions.
Tests also cover getter serialization, setter input-event measurement, foreground
ordering, page destruction/replacement and bounded logs. A component archive
without the required cursor-confirm action is rejected before contacting ADB.
The event decoder is shared with production and its hash is bound in the probe
receipt; there is no duplicate parsing implementation or production UI change.

Final tiny AMR: `ime-close-bwco67ie/8001779591038450.1_0_0.amr`, SHA256
`3e81957be07ae43f1b2537725852a22977b803e29c9b8225fb791604fed729b5`;
probe source SHA256 `b57cba90085e9c87502342e797d575713c8071e565e4b4cfad12c652d63633e9`.
Raw receipts remain private under the Chromium log root. The final cleanup
report verifies the uninstalled probe, no children/modules/plane75/IPC/forwards,
stock MiniApp PID1805/birth1307 unpaused and taint zero without reboot. WPE and
user data remain unchanged. These tests unblock a real textarea initialization
test; they do not accept the full browser textarea IME path or the second SKU.

## Direct Textarea Activation Check

The first SKU is also checked with a separate component-only AMR: a visible
textarea has explicit `softInputEnable=true`, no global module and no browser
runtime. One fresh installation calls documented cursor placement then focus
before a physical tap; another physically taps the initially unfocused field
first. Both emit focus and show the native caret, but neither presents the
keyboard, hides the page or emits an input/confirm within the bounded observation.
Screenshots confirm the textarea, not a keyboard. This rules out treating the
earlier hidden-component failure as proof that only its size or focus ordering
was wrong; it does not identify the firmware's internal implementation.

Private evidence: `textarea-direct-{tap,first}-20261016/receipt.json`, component
source and orchestration beside those directories in the Chromium log root.
No backend learning, remote-close API, input-gate override, WPE data or production
UI is changed by this experiment. Both probe installations are uninstalled;
stock MiniApp PID/birth 1805/1307 survives. A real textarea-IME-capable firmware is
still required. The documented global configuration still has no initial cursor
or selection key, so component cursor success is not promoted to that API.
