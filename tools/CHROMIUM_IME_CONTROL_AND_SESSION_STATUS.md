# Native IME Controls And Reply Session Isolation

## Protocol Repair

The integrated request/completion protocol already carried the host session,
but incremental and terminal replies did not. NativeKeyboard accepted a cancel
before parsing its body. A matching filename alone therefore allowed a reply
from the wrong session to finish the current request.

The actual old AMR reproduces this in
`native-ime-stale-baseline-20261015-a`: while a real password-field keyboard was
open, the negative test peer published a wrong-session `.cancel`. Native logged
`status=cancelled reason=user_cancelled` before any physical Cancel. The runner
subsequently failed waiting for the remaining replies to drain. That receipt is
**failed**, not acceptance. Its fallback physically cancelled the still-visible
input app, then cleaned up the independent package; stock MiniApp remained alive,
no modules were loaded and kernel taint stayed zero.

The repair has three boundaries:

1. MiniApp sends the originating `session` with every update/confirm/cancel and
   refuses replies when its active browser has changed session.
2. JSAPI validates the private current `browser-session` before publishing. A
   genuinely absent session preserves the legacy WPE protocol; invalid or
   unreadable session state is not treated as a legacy session. WPE method names
   and its file layout are unchanged.
3. NativeKeyboard parses and checks the session before cancellation, queue
   sequence changes or text application. Missing/foreign sessions are consumed
   and ignored, leaving the active request intact. Rejection logs are bounded to
   one per request and never include entered text.

Chromium response bodies now have this shape (cancel omits text):

```json
{"session":"<32 lowercase hex host session>","sequence":1,"text":"<complete text>"}
```

The MiniApp bridge, JSAPI and native engine must be packaged together. This does
not add real-time capability to global-only firmware or fix the firmware's
external `closeTextEdit` foreground-return failure.

## Control Matrix And Evidence

The local fixture covers password input, multiline textarea, contenteditable and
an input inside a **closed** ShadowRoot. Each case starts with known synthetic
text; actual physical evdev taps open the system global keyboard, type Q and
confirm. A second actual activation types Q then cancels. Cancel must leave both
the page value and input-event count unchanged.

- `native-ime-controls-20261015-a`: four natural confirmations on the old engine.
- `native-ime-controls-20261015-b`: four natural confirmations plus four natural
  cancels on the old engine. Every activation opens once, returns foreground
  permission and leaves no request file. These are controls, not session-fix
  evidence.
- The password fixture begins with a nonempty interior selection. The protocol
  edits complete text states, so this proves replacement of the complete native
  range despite that selection, **not** preservation of an arbitrary remote
  keyboard caret/selection or composition range.
- Multiline text retains its newline. The contenteditable and closed-shadow
  controls receive trusted native input events. Neither field discovery nor
  value assignment uses injected JS; CDP only reads the fixture state.
- All values recorded in these private receipts are fixed synthetic fixture
  strings. The test does not access users' passwords or site data.

The fixed-engine trial also publishes wrong-session update/cancel and a
sessionless confirm while a real request is open. The negative peer is used
only for rejection testing; accepted edits and final confirmation/cancellation
still come from physical system-keyboard operations.

`native-ime-controls-20261015-c` is the successful fixed-engine receipt. All three
negative replies are consumed without changing the request, field or terminal
state. Native emits one bounded rejection log. The subsequent four natural
confirms and four natural cancels pass, with one request per physical activation,
all foreground returns and no remaining request file. All four controls retain
960x222 content geometry; textarea emits three trusted input events while
inserting its multiline complete state, the other controls emit one each.

Ready is 0.863s and orderly Home cleanup is 0.753s, functional observations rather
than a performance baseline. Stock MiniApp remains PID1831/birth1310, unpaused;
the owned browser children, plane, installation, HTTP server, temporary transfer
files and CDP forward are removed. No GPU module was loaded and taint stays zero.

## Build And Tests

Engine is built locally with six jobs, one link job, the fixed Chromium revision,
18 production patches and the explicit embedder overlay. The production
dependency gate rejects Content Shell, web_test and test_support.

New runtime: `pen-m150-50c5928f67fe-c9916d58`.
Unstripped engine SHA256:
`50c5928f67fe67c68ad9d4ab7ffa76ddecad34cc0aff452cd834eea0bb3cd71e`.
Stripped engine:
`993b90702c272c15cc64a6c56b94af9894a0e82e3e068b42e657b06cf79e4012`.
JSAPI: `1f7fccd9c9eb578809c587f1804abb9d374451b8abfe267a5bcb825df1d191bc`.
AMR: `miniapp-5r7b2qq4/8001779591038450.1_0_0.amr`, SHA256
`26ffe826fdf1433797b4febb4a860ee155d50d08bc9e4eb37ccb8211056bfedb`.
Fixture: `e80172e5c2f28589f6d12a3213e32221402cf41bff91a9a637fd4bfb27657cdc`.
All AMRs/receipts remain under the private build roots, not public Git artifacts.

The production JS regression first failed because replies had no session. It now
checks both reply types and suppression after session replacement. ASan/UBSan
tests execute the actual native session matcher, queue/mailbox and JSAPI session
file validator, including absent legacy state, permissions and session rollover.
Fixture tests cover all four target types, trusted navigation and multiline text;
collector tests reject untrusted edits, failed selection setup and changed
cancelled values. Actual runner preflight refuses existing test data before any
installation or cleanup. Full `npm test`, patch/overlay checks, 85 AArch64 ELF
ABI/closure checks and archived runtime hash checks pass.

## Remaining Gates

This first-SKU CPU/global matrix does not accept textarea incremental firmware,
GPU/portrait IME combinations, framework-controlled rerenders, numeric maximum
length, arbitrary selection/composition, navigation/focus supersession, timeout,
external dismissal or a second SKU. Existing OOPIF Chinese/empty-text evidence
remains separate. Guest metadata/settings are still process-local across
controlled browser restart; this batch does not solve that lifetime gap or
persist Guest data to evade it. Full adaptation remains active. These are private
no-sandbox/media-development packages, not public release.

The later `CHROMIUM_IME_MINIMAL_EDIT_STATUS.md` records a separately reproduced
rich-text markup-loss bug, its native minimal-range repair, and actual physical
append/backspace/confirm/cancel checks. It does not promote arbitrary remote
caret/composition transfer or the other firmware/SKU gates above.

## Missing Terminal Text, 2026-10-16

Two actual JavaScript control paths conflated a missing terminal `text` field
with an explicit empty edit. The public global callback converted `found=false`
to `''`; `KeyboardBridge.finishRequest()` also defaulted an absent value to `''`.
Production-controller fixtures reproduce both failures independently: an initial
`initial-value` and the latest `12345` are replaced by an empty terminal state.
Private red logs are `ime-missing-text-{red,bridge-red}-20261016.log` under the
Chromium log root. This is a verified code-path bug, not a claim that the current
firmware was observed omitting text during a natural confirmation.

`KeyboardSession` now retains the current UUID's initial text as a fallback only
when a confirmed callback has no text field. Explicit `text: ""` still deletes
to empty. Finish, cancellation, close, failed open and disposal release that
fallback; an old UUID cannot replace a new request's fallback. The bridge uses
its latest known full text only when the terminal field is absent, preserving
sequence when no actual value changes. Confirmation remains authoritative when
it explicitly supplies text. No cursor unit, selection option, private input-app
event, dual backend or JavaScript webpage value setter is introduced.

Node fixtures execute the real session and bridge, including the full public
callback-to-response path with a mocked native IO boundary. They cover missing
versus empty, latest empty state, Unicode, UUID replacement, foreign/duplicate
callbacks, WPE/Chromium sequence/session fields, and fallback release. Full
`npm test` and aiot-cli check pass (the existing optional cnpm warning remains).

The actual first-SKU CPU/global trial is
`ime-missing-text-device-20261016-a/receipt.json`. Nine natural keyboard opens
cover four confirmations, four unchanged cancellations and one rich-text
backspace/confirmation: password with initial interior selection, multiline
textarea, formatted contenteditable and a closed ShadowRoot. Trusted native
edits, preserved rich markup, one open per activation, foreground return and
request cleanup all pass. Wrong-session update/cancel and sessionless confirm
remain rejected. This firmware's natural results carry complete text; the
missing-field fix is established by the production-controller fixtures, not by
pretending that the device emitted a malformed result.

Ready/Home observations are 1.099/0.771s, not a comparative performance gate.
MiniApp PID/birth 1805/1307 stays alive and unpaused. The CPU runtime
`pen-cpu-m150-1af20c688696-1c77fabb`, engine and JSAPI are unchanged; only MiniApp
JavaScript is repackaged. The independent 8450 AMR is
`miniapp-m_r3zf6a/8001779591038450.1_0_0.amr`, SHA256
`e4bede5eee0d41e988f1cc0bbd3224ae1a1732899709c8443c6cf98b49081453`.
The isolated package builder verifies archived inputs and ARM64 ABI/closure.

`ime-missing-text-cleanup-20261016.json` verifies no browser children, owned GPU
modules, occupied plane75, IPC namespaces or forwards; stock MiniApp/taint zero
remain without reboot. Four sealed-AMR-identical staging trees (502551152 logical
bytes) are removed by `ime-missing-text-stage-prune-20261016.json`. Packages,
evidence, source and WPE/user data are preserved. No live site or cloud game is
used. Textarea firmware, arbitrary caret/composition transfer and the second SKU
remain unaccepted; full adaptation is still active.

## Textarea Startup Ownership, 2026-10-16

Production-controller fixtures reproduce a startup race: native textarea
`focus()` can synchronously deliver input or page-hide evidence, but the caller
then arms a new failure probe after that evidence has already cleared it. Old
focus/probe callbacks also clear timer fields before validating ownership. A
late focus return or exception can therefore disturb a replacement request.

Focus and probe tasks now validate generation, request object identity and
timer identity before touching current state. Only `opening` can arm a probe or
fail a backend; an already active keyboard is not another startup attempt.
Both normal and exceptional native-focus returns revalidate the owner. Tests
execute the real bridge with synchronous input/hide, stale callbacks, disposal,
and replacement requests including the same ID. This repairs these startup
tasks, not every timer or external keyboard-dismissal case.

The forced-textarea device baseline
`ime-textarea-baseline-20261016-a/receipt.json` failed: the component focused,
but no keyboard page-hide/input evidence arrived before the 1.5s probe expired.
Its early `input-enabled=0` only meant browser input was suspended, not that a
keyboard was visible. The public component cursor/focus method evidence in
`CHROMIUM_IME_FOCUS_OWNERSHIP_STATUS.md` does not establish IME-launch support.
Do not promote forced textarea on this firmware or attribute that observed
failure to the separately reproduced synchronous-focus race.

The runner now offers explicit `--ime-backend=auto|textarea|global`, defaulting
to its previous global diagnostic. Auto discovery requires an entirely fresh
workdir, including backend state, and matching archived configuration. Explicit
discovery waits for page-hide evidence belonging to the current request before
injecting keys. First-SKU auto checks specifically expect textarea failure then
global success; they are not a universal backend assertion for other firmware.

Final trial `textarea-focus-state-auto-20261016-c/receipt.json` passes two Frame
instances separated by Home: 18 natural keyboard interactions, eight control
checks, one initial textarea timeout, then learned global throughout the rest
of both instances. Password, multiline textarea, formatted contenteditable and
closed Shadow DOM confirmation/cancellation and rich-text deletion pass. Each
request has its own display evidence; learning survives page destruction.
Ready/Home observations are 1.092/0.650s and 1.109/0.592s, not performance gates.

Only MiniApp JavaScript is repackaged; engine, native IME and JSAPI are unchanged.
AMR `miniapp-acuxfk6d/8001779591038450.1_0_0.amr` SHA256 is
`03e5463844e7081fbbf7ef1c2f909ffb43283800d4eb62d08bd4f42c8b9abb88`.
Archived bridge SHA256 matches source:
`23d01c95e8508f67edd19f5008db2db852a94f1060a9a7a7ea5c36cc2bcbf236`.
The isolated package's ABI/closure checks and full `npm test` pass; aiot-cli
check exits successfully with its existing optional cnpm warning.

`textarea-focus-state-cleanup-20261016.json` verifies stock MiniApp
PID/birth 1805/1307 remains unpaused, taint zero, no browser children, owned
modules, occupied plane75, IPC or forwards. No reboot was needed. The sealed
AMR hash/content-checked prune removes 16 duplicate staging trees totaling
2010204608 logical bytes, retaining archives, evidence, source, SDK, rollback
and WPE/user data. Actual textarea-IME firmware, arbitrary caret/composition,
external dismissal and the second SKU remain unaccepted. No live site or cloud
game was used; the full adaptation goal remains active.

## Mailbox Failure Recovery, 2026-10-16

Two real production-mailbox tests fail on the previous implementation:

- A child-directory creation/open failure retains partially initialized FDs;
  every later Prepare/Open fails even after the blocking file is removed.
- A failed terminal publication leaves current_id set, but NativeKeyboard has
  already finished its request. Later Opens never retry that completion, so a
  recovered filesystem cannot restore input without a process restart.

The red sanitizer binaries/logs are retained as
`keyboard-{prepare,completion}-recovery-red-20261016.log`. The fix commits directory
handles only after complete preparation and closes every partial handle on error.
A terminal keeps one immutable pending payload until durable publication and
request/response cleanup succeed. A new Open must finish that owned terminal
first; it cannot overwrite a live request or replace the terminal's result.
Already published status is not recreated after MiniApp acknowledgement if only
the remaining directory cleanup needs retrying.

Finish uses three maximum attempts on its existing blocking IO sequence, with
50/200ms waits only after failure. There is no added normal-path sleep, UI-thread
wait, polling timer, parallel writer, JavaScript value setter or weakened session
check. Persistent faults retain ownership and remain explicit failures; a later
Open can recover after storage does. This does not claim continued operation
through permanent IO failure or power-loss persistence.

The actual mailbox and retry implementation runs under ASan/UBSan: repeated
partial setup without FD leaks, blocked publication and cleanup, immutable
terminals, stale IDs, bounded waits, acknowledgement before cleanup recovery,
oversized payloads, permissions, symlinks and FIFO replies. The same production
module/test is cross-compiled and runs on the aarch64 pen, returning
`MAILBOX_TEST_EXIT=0`. It uses isolated temporary directories, not user data;
this is EEXIST/EISDIR-style module fault injection, not actual flash exhaustion
or a GUI-wide forced IO outage. The first attempted diagnostic build lacks
filesystem headers and is retained as failed. The successful diagnostic uses
the independent SDK headers, passes GLIBC<=2.36/GLIBCXX<=3.4.29, and is removed
after execution. No diagnostic C++ runtime is added to the browser package.

### New Engine And Actual Global IME

Unstripped engine SHA256:
`e5b0c4ea9ea591da89b81651767a4d71c753c39dc9f0b775f588cca371408ad1`.
Stripped engine SHA256:
`705fc3949fcbcec89430b89a65eb2cc0b3d6eae6adc619c6a85cef2f1f012270`.
CPU/private-Mali runtime suffixes remain `23a6c668`/`7aa53218`; JSAPI remains
c133. The local six-worker/one-link build, 26-patch/overlay verification,
11023-target no-test-dependency gate, ABI/closure and AMR inventory checks pass.

`keyboard-recovery-ime-cpu-20261016-a` and
`keyboard-recovery-ime-gpu-20261016-b` pass four real menu-driven rotations and
sixteen natural global-IME opens across both paths: confirmed abc-to-abcq edits
emit one trusted native input, subsequent cancels leave text and count unchanged.
Each activation opens once and returns foreground authority. GPU composition,
WebGL progress and GPU/Weston-only Mali mappings pass in every direction.
CPU AMR SHA256:
`b7a1b53360acc4032b127cbfcc91f71eb030ec918a0dcf0f4e7e82dec9a8a7dc`.
GPU AMR SHA256:
`1057f30f06e814b01a9f542ae78dc281855379fdefd177d5430d834bc83bd343`.
Ready observations are CPU 1.077-1.795s and GPU 2.470-2.991s; these directed
diagnostic sessions are not matched startup-performance acceptance.

Retain GPU `-a` as failed: its first field touch produces no native request
while Weston records changed/covered primary visibility. The exact covering UI
was not captured, so it is not identified as the keyboard or control center.
The observer now checks current clear scene plus host permission before tapping,
never forces admission or retries the same tap. The collector preserves bounded
failure screenshots when available. The same sealed AMR passes the full `-b`
run; this is not a production-arbitration fix or a relabelled `-a` pass.

Full `keyboard-recovery-final-npm-20261016.log` passes, including the production
mailbox sanitizer and three existing rotated-IME module tests. Independent final
cleanup proves no owned processes/modules, plane75 FB, IPC, forwards or test app
before normal recovery; stock MiniApp and zero taint afterward. Eight generated
trees are removed only after matching retained AMRs (1094028548 logical bytes).
WPE, SDK, runtimes, raw failures and rollback packages remain untouched.

This batch changes native keyboard reliability, not renderer pacing or IME
capabilities. Current-engine media/performance, another SKU, actual textarea
firmware, arbitrary initial caret/range/composition transfer and the firmware's
programmatic-Home orphan remain separate unaccepted requirements. The previously
verified ordinary 1242 packages stay available; no permanent WPE switch occurs.

The user can provide another firmware and will identify its model. Until its
actual architecture/configuration is confirmed, no further device commands are
issued by the ordinary-package step. Host-only ordinary assembly produces
`deliveries/ordinary-unaccepted-e5b0c4ea9ea5-20261016/{cpu-clean,gpu-private}`.
Both archives have auto keyboard discovery, no default CDP/capture/test URL or
session deadline, and native entry. The publisher verifies every runtime byte,
source hash and exact ordinary configuration, then hardlinks retained AMRs;
it does not relax the separate device-acceptance publisher or invent a receipt.
CPU archive SHA256 is
`80861577f453e3dbb6481a87a1ad354a538e3cc3d359b534f4b3e03df83a9668`;
private-GPU is
`eed1790cfdc070e57e6c51571e4736e9ea1fce460914f4bc7d4b68a3703e63ab`.
The manifest explicitly sets ordinary-device/full-adaptation/public-release
acceptance false. These new ordinary packages are not installed or substituted
for the tested 1242 ordinary delivery. Existing first-SKU scripted coordinates
are not used on the next device without a configuration-specific collector.
The ordinary-package prune verifies another eight generated trees against those
retained AMRs before deleting 1094028548 logical bytes; no source, SDK or archive
is removed. Host root free space is about 43GiB and `/home` remains 8.7GiB.

## Global Native Startup Reentrancy

Further production-controller tests reproduce the analogous global boundary:
`startTextEdit()` can return after `close()` or page teardown, registering a
UUID and fallback text for an already obsolete owner. A late exception can also
erase a replacement session. The bridge can fail/cancel its replacement after
an obsolete blur/open returns. Private red logs are
`global-open-owner-red-20261016.log`, `global-open-owner-bridge-red-20261016.log`
and `global-open-owner-integrated-red-20261016-b.log`.

`KeyboardSession` now owns a pending open before invoking native code, blocks
recursive opens and regards startup as cancellable active work. Native returns
and exceptions validate that operation and manager before changing session
state. An obsolete returned UUID gets one deferred close through its original
manager; it never becomes the new active UUID. Deferred close tasks retain their
manager rather than resolving whichever page manager exists later. The bridge
rechecks generation, exact request object, session and backend after native blur
and native open, before touching timers or triggering a fallback.

Fixtures execute the actual adapter and bridge, both separately and together:
close/unmount during native startup, page remount/replacement followed by old
return or exception, recursive open, supersession before a UUID exists and blur
replacement. Assertions are made outside mocked native calls so the adapter's
normal exception handler cannot swallow a test failure. Existing missing/empty
terminal, deferred-close, session and backend cases remain. This is injected
reentrancy evidence, not a claim the device naturally reproduced a teardown
during the native call. It does not repair firmware that ignores an external
close UUID or establish arbitrary caret/composition transfer.

Final device receipt `global-open-owner-auto-20261016-b/receipt.json` verifies
two distinct native sessions with Home between them: 18 real keyboard opens,
eight password/multiline/rich-text/closed-shadow checks, exactly one initial
textarea timeout, and learned global reused after page recreation. Confirmation,
unchanged cancellation, rich-text backspace and request-specific page-hide
evidence pass. Ready/Home observations are 1.092/0.588s and 1.128/0.601s; no
performance promotion is inferred. The earlier `-a` receipt uses an intermediate
adapter and is not substituted for the final package.

Final AMR: `miniapp-bdwast1m/8001779591038450.1_0_0.amr`, SHA256
`e5f764622ffc83e381923a31684f735cf54e9e6ea5a9003f3e3abb088180aa1d`.
The receipt binds the current adapter/bridge hashes, unchanged engine/runtime
and JSAPI; archive equality and ARM64 ABI/closure checks pass. Full final npm
passes including existing native sanitizer suites. aiot-cli check exits zero
with its existing cnpm recommendation. These JavaScript changes do not require
or pretend to be a new WebKit/Chromium engine build.

`global-open-owner-cleanup-20261016.json` confirms MiniApp 1805/1307 remains
unpaused, taint zero, no owned processes/modules/IPC/forward and plane75 detached.
No reboot, live site, cloud game or WPE/user-data change is involved. The final
stage prune removes eight sealed-AMR-identical duplicate trees, 1005102304 logical
bytes, retaining both packages and reports. Textarea-IME firmware, arbitrary
selection/composition, external dismissal, remaining performance gates and a
second SKU are still unaccepted; the full goal remains active.

## Request-Owned Incremental And Terminal Writes, 2026-10-17

Host tests reproduce two further failures in the actual MiniApp KeyboardBridge:
an incremental JSAPI error was discarded after text deduplication advanced, and
a native terminal return/error or an obsolete timer could consume a replacement
request's pending write. The original thirteen failing subtests are preserved in
private `keyboard-write-ownership-red-20261016.log`; they are injected native
boundaries, not claims that a device naturally reproduced every interleaving.

Incremental writes now retain only the latest complete text and sequence,
including empty text. A failed write gets at most three retries, after
50/200/750ms; newer input supersedes that payload and its timer. Persistent update
failure leaves the keyboard active and does not loop or reopen it. A final
confirm still carries the complete authoritative text. Confirm, cancel, teardown
or supersession discards pending updates before publishing a terminal response.
Healthy input writes immediately and creates no retry timer or new polling loop.

Both write paths share the production retry dispatcher. Each pending write owns
an exact request object and generation; retry callbacks also check their timer
and payload identities, and Chromium responses must retain the browser session.
Native returns are revalidated before clearing pending state, scheduling another
attempt or closing the keyboard. Final response retry delays and reliable
fsync-backed JSAPI behavior stay unchanged; incremental writes still avoid fsync.
No new native interface, engine build or IM_PANEL protocol is introduced.

Nineteen deterministic subtests execute the real bridge: WPE/Chromium thrown and
false incremental returns, empty/duplicate input, latest-state coalescing, bounded
exhaustion, confirm/teardown priority, session change, replacement requests,
synchronous native reentry and obsolete timers for both write paths. They also
verify that healthy writes create no retry timers. Existing global UUID, terminal
text, literal JSON, startup, focus and close-ownership tests remain in the suite.
These tests do not supply the missing firmware's real textarea events, initial
caret/range API or composition metadata. Global-only devices still submit their
documented final result rather than gaining an invented incremental protocol.

Complete `keyboard-write-ownership-npm-20261017.log` passes, including all nineteen
new subtests and existing native sanitizer suites. aiot-cli check exits 0 with
the existing cnpm recommendation/Node warnings. The bridge SHA256 is
`1106ae005e286fc82590555ad82c152d58a68824b9166e84bff995f2e221e3dd`.
It is packaged with the unchanged 741f engine/runtime and c133 JSAPI; both AMRs
pass archived-file hashes, provenance, ARM64 ABI and static dependency checks.

| Ordinary Variant | Package Directory Under `/srv/wpe-build/chromium-pen/packages/` | AMR SHA256 |
| --- | --- | --- |
| CPU-clean | `miniapp-ait6herg` | `c3fecaf174fe637c00909c539a0daf86475be0b43e2235ac5dcd412a4b5e5263` |
| Private Mali | `miniapp-2lr4zclm` | `eb362b9747d58f50e1137d7cf78679431fc04f779335b32d7bde9b1349792e1f` |

Each directory retains `8001779591038450.1_0_0.amr` and its receipt. Both use auto
keyboard discovery, configured touch and native ELF entry, no CDP/capture/test
URL/GPU override/WPE import or session deadline. No device command was issued in
this batch while the user prepares another firmware/model. These are host-built,
uninstalled candidates, not new hardware/performance acceptance. Old packages,
WPE and user data are unchanged; the full adaptation goal remains active.
`keyboard-write-ownership-stage-prune-20261017.json` records eight generated
trees removed only after exact retained-AMR matching, 1,094,028,548 logical bytes.
Archives, canonical runtimes, raw failures and SDK/source are retained; logical
bytes are not a claim about physical disk reclamation.

## Cleanup And Native Callback Ownership, 2026-10-17

The real KeyboardSession/KeyboardBridge regressions reproduce sixteen cleanup
failures, then eight additional native-return failures and a completion-poll tail
failure. Retained private receipts are `keyboard-cleanup-owner-red-20261017.log`,
`keyboard-cleanup-native-boundaries-red-20261017.log` and
`keyboard-cleanup-poll-tail-red-20261017.log`. These are injected interleavings,
not reports of thirty naturally reproduced hardware failures.

Global unmount now detaches its manager, listener, active UUID, fallback text and
timer collections before native listener removal/close. It flushes only those
captured old resources, even if either call mounts a new manager. Listener-removal
errors do not prevent the original UUID close attempt. Current listener/manager
identity is required in addition to UUID equality, including queued result tasks;
an old listener cannot finish a remounted manager that happens to reuse the ID.
The new manager still accepts its own valid confirmation.

The bridge captures state object, generation, exact request, keyboard session and
browser session across cancellation, completion read/ACK, blur, reset and teardown.
It never clears replacement flags, timers or sessions after native reentry.
An explicit false ACK keeps completion unconsumed. Polling cannot run its old
timeout tail against a replacement. Backend-learning returns cannot feed old text
into a new request or start an obsolete backend; request read/admission and fallback,
page-return-cancel and inactive timers also retain their owners/handles.
Existing timing, strict UUID/browser-session checks and textarea/global capability
policy remain unchanged; no private IM_PANEL signal or new native API is used.

Thirty cleanup subtests exercise production adapters, separately and together,
alongside the previous nineteen write tests and existing global/literal/backend
coverage. Positive cases verify idempotent cancellation, one old-manager close,
current-manager confirmation, successful fallback and complete bridge/global
reentry. A shared test-only module loads the production sources once per process
and removes duplicated fixture/timer setup. `npm run test:keyboard` and full
`npm test` pass, including existing native ASan/UBSan; aiot-cli check retains its
existing cnpm recommendation and Node warnings. JavaScript tests are not a full
Chromium sanitizer build or new device acceptance.

This MiniApp-only change reuses the 741f native engine/runtime and c133 JSAPI.
It does not establish queued native textarea-event routing, firmware external-close
reliability, real incremental composition/initial selection, another SKU or new
physical-Home/performance/media results. No ADB command was issued during this
batch while the user prepares another firmware/model. WPE and its user data stay
untouched; the complete adaptation goal remains active.

Current adapter SHA256:
`0aa6a315cf6ce54938488b5bbe3520008728d8404c54fdb5e9174a2e27b8dffc`;
bridge SHA256:
`5cc85066050271a6ba9dd6371fb83d834ba5e9565c0a0b367806788dda811dc6`.
The exact source pair is bound into these ordinary, uninstalled candidates:

| Variant | Package Directory Under `/srv/wpe-build/chromium-pen/packages/` | AMR SHA256 |
| --- | --- | --- |
| CPU-clean | `miniapp-ki0qk5ns` | `a98fe286939aa195923bb4ce24d4e938e5e6dbb415591eca7968214e4a1dd0db` |
| Private Mali | `miniapp-3_6zefck` | `caef563355a91255fc92d7fad7dd6a7bb7c04481fc7b9cfef0e10907d1711f0e` |

Each directory retains `8001779591038450.1_0_0.amr` and `package-receipt.json`.
Both contain one native-entry Chromium engine, auto keyboard, configured touch,
no CDP/capture/test URL/GPU override/WPE import or diagnostic deadline. Archive
contents, source hashes, provenance, ARM64 ABI and runtime static dependency
closure pass; the native runtime manifests are identical to the preceding 741f
packages. Development no-sandbox/public-release limitations remain unchanged.
`keyboard-cleanup-stage-prune-20261017.json` records eight generated trees removed
after exact retained-AMR matching, 1,094,028,548 logical bytes. It preserves all
archives, receipts, canonical runtimes, source/SDK and failure evidence; logical
bytes are not a physical disk reclamation measurement.
