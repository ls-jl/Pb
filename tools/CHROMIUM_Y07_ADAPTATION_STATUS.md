# Y07 Adaptation Evidence, 2026-10-17

## Current Checkpoint

[Current IME evidence](CHROMIUM_Y07_CURRENT_IME_STATUS.md) adds exact 9996/a0e
CPU/Mali OOPIF editing with read-only MiniApp primary inspection. It is distinct
from the historical receipts below; native range/composition and natural Y07
terminal remain open.
The same report adds separately scoped fresh CPU/Mali Chinese candidate and
empty-deletion tests, with original keyboard language restored.

The earlier UI-only candidate `168adb2d0a2a...` repairs a reproduced internal-panel
layering seam and passes CPU/GPU portrait menu/tab/theme/language cases plus 28
retained-image seam checks. See `CHROMIUM_Y07_UI_STATUS.md` for exact packages,
scope and remaining regressions. The following IME/media receipts stay pinned
to their earlier engine; they are not silently promoted to the new binary.

The latest bounded CPU/native-direction trial, `y07-owned-textarea-20261017-c`,
passes real webpage increments, deletion to empty, owned Done/Dismiss and active
editor exit via the registered HOME app. Native exit takes 2.193s without TERM
fallback; the original MiniApp stays alive. This is not natural system-keyboard
terminal, physical HOME-key, range/composition, GPU or rotation acceptance.
The later loopback OOPIF trial below additionally passes basic child-frame
editing without altering its parent; this does not generalize the remaining
IME matrix to all sites or firmware.
The later bounded Chinese trial also passes real pinyin candidate commit,
owned Done and deletion to empty, using the public language button and restoring
its original layout. Range replacement and composition metadata remain open.
The subsequent private Mali trial passes native-direction cooperative output,
trusted touch, WebGL and scoped mappings. Its four-direction extension also
passes the real menu/exit-72 restart path, geometry and touch in all four modes.
The same current engine's CPU-clean package independently passes those four
directions as well.
These are platform receipts, not media, sustained performance or rotated IME
acceptance.
The later [Y07 Media Evidence](CHROMIUM_Y07_MEDIA_STATUS.md) separately passes
local H.264 and receive-only H.264/Opus/DataChannel in all four directions on
both CPU/VPU and Mali/VPU. Dynamic system volume, sustained performance, rotated
IME and the earlier host fault remain outside that bounded media scope.
The earlier MiniApp rendering-thread crash remains unresolved. Historical failed
and superseded policies below are evidence, not current production defaults.

## Device And Scope

The user confirmed the newly connected pen is Y07. Read configuration rather
than matching the model string: AArch64, Linux 5.10.160, panel/DRM 568x1210,
framework/touch direction 180, zero touch offsets. The configured `hyn_ts`
device reports X=0..568, Y=0..1210 and five slots. Its verified Home key is
`gpio-keys` with KEY_HOME and without KEY_POWER. Do not use the first SKU's
crop, Home node or keyboard coordinates.

Only fresh test app 8001779591038450 was installed. WPE and user data were not
modified. No GPU modules were loaded/unloaded, MiniApp was not paused, and no
DRM modeset or primary-plane takeover was performed.

## Real Textarea Findings

`build_keyboard_close_probe.py --mode textarea` now builds a small responsive
component-only AMR: no global module, browser, native JSAPI or dual IME entry.
The probe logs fixture identities, lengths and event phases, not input contents.

- The initial manual trial was contaminated by concurrent human input; its
  confirmation phase is **not accepted**. Incremental deletion reached empty.
- `y07-textarea-isolated-20261017-b` failed because the collector assumed English
  autocorrection would always commit `quiet`. The actual result was `q` at the
  requested interior cursor. Do not interpret that collector assumption as an
  input failure; retain the failed receipt.
- `y07-textarea-isolated-20261017-c` verifies actual keyboard insertion at UTF-16
  cursor 3 in the fixed Unicode fixture and actual backspace restoring the
  original value, with complete-text `input` events. The keyboard appears
  without page `onHide`.
- The natural Confirm button hides the keyboard, but no `confirm`,
  `textEditFinished` or `blur` reached the probe within five seconds. The trial
  therefore **fails terminal acceptance** and restores stock Home in `finally`.
- `y07-textarea-isolated-20261017-d` repeats that failure, then physically clicks
  a separate diagnostic button invoking documented `commitComplete()`. The
  existing `confirm` listener receives the correct five-unit Unicode fixture.
  This positive control rules out a broken Vue event binding; it is **not** a
  natural system-keyboard confirmation and does not turn the failed trial into
  acceptance. No production synthetic-confirm timer was added.

The original 1500ms probe can misclassify a same-page keyboard before the user
types. Focus alone still must not count as success. Do not paper over this with
a model-name branch, simultaneous global editor, delayed synthetic confirmation
or a claim that selection/composition metadata is available. A reliable shown /
terminal signal or explicit user-owned completion path is still required.

## Chromium Platform Findings

The unchanged current native engine is `741fc1223314b9b636849b4e386d8e53b66bf388c16d864b47da8d9621f44b27`
(unstripped); JSAPI is `c1332f8954eb898c0a0b39bfd730b0cd21e61d88e2626a1a2000f2441ab3bae2`.
Diagnostic CPU AMR SHA256:
`03fcabea7997a13cd173f98881aa69b3ba3f59a511e92bc29b8a98e105ac950f`.
It has a 120-second deadline and an owned local fixture, not a normal delivery.

`second_sku_platform_trial.py` refuses other geometry, existing app/data and
unowned processes. It never forces the input gate open. Private receipts are
`y07-native-platform-20261017-{a,b}` under the Chromium log root.

- Native first-presentation marker, supervisor identity, 568x1130 webpage
  viewport and 80px portrait toolbar are observed on CPU.
- The retained scanout is 568x1210 with the expected rotated content. This is
  native buffer evidence, not by itself a physical-display/interaction pass.
- The MiniApp upper-layer screenshot contains a permanent white bottom gesture
  indicator over an otherwise empty hole. The existing visibility guard rejects
  **any** opaque pixel in the browser rectangle, logs `covered`, and withholds
  all browser input. Four-corner/multitouch acceptance therefore fails.
- The second trial captures both layers and DRM state before attempting input;
  it fails at the admission gate without injecting into a bare browser. Do not
  remove the whole visibility guard to make this pass: system gesture space,
  keyboard and control-center arbitration must remain protected.

## Tests, Cleanup And Next Work

### Native Window Evidence

`framework_state_probe.cc` is a **diagnostic-only** observer, built into a tiny
component AMR only with the explicit `--framework-probe <so>` option. It is not
part of the production JSAPI, Chromium overlay or runtime. Before installing,
the actor requires the verified firmware `libfalcon.so` SHA256
`5a1017889987de01315d685b28fb832e197359aad48b2e7b9b585eb8f3995e26`.
The reader also checks symbol locations and canonical loaded-library identity;
unknown ABI returns unsupported before calling native getters.

The observer schedules one read at a time through SDK `Looper::getMainLooper()`.
Actual reads execute on UI TID 289, not the MiniApp JavaScript thread. It reads
focused/renderable windows, exported window metadata and the input-method height.
It does not hook callbacks, send private IM_PANEL messages, change focus, hide
windows or alter system files. Native objects are inspected only on that loop;
queued reads use an epoch, and stop invalidates and clears cached observations.

`y07-framework-20261017-f/receipt.json` validates 13 complete, timestamped native
snapshots through normal page, physical control-center opening, restoration,
real keyboard opening and natural keyboard dismissal:

| Visible UI | Observed native type | Layer / Flags |
| --- | --- | --- |
| Page | `falcon::FalconVWindow` | 0 / 0 |
| Persistent hint | `JQuick::FloatingWindow` | 100 / 3 |
| Open control center | `falcon::SettingPanel` | 10001 / 1 |
| Keyboard | `im::FalconIMPanel` | 10200 / 1 |

Control-center sequence is 6, keyboard sequence 22 and returned-page sequence 48.
Height is **590 even before opening and after closing**; it is configuration,
not keyboard visibility. Complete window presence is observable, but it does
**not** distinguish Confirm from dismissal. This trial still fails natural
terminal acceptance; its documented component-confirm control succeeds again.

Earlier failed private attempts remain failed: a literal library-path check was
too strict, verbose firmware console records were clipped, and a swipe collector
supplied an extra argument. The final version uses compact versioned records,
declared window counts and separate window rows. A Node test executes the actual
Vue logger and limits every record to 180 bytes; incomplete or reordered
snapshots cannot pass the observation checker.

Host ASan/UBSan tests execute the actual native getter-dispatch implementation
with mocked read-only firmware boundaries: unknown symbol/path/offset, stale
epoch and cache clearing. The isolated host link excludes `vptr` instrumentation
because discarded SDK Handler sections reference vendor RTTI; this does not
certify vendor objects or UI scheduling. The real-device TID/snapshots establish
that separate scope. Additional tests reject foreign firmware before any device
mutation and reject partial/foreign-thread/height-only observation receipts.

This enables the next implementation step; it does **not** fix production
arbitration yet. Do not whitelist every generic FloatingWindow, treat cached
height as visibility, or convert every keyboard disappearance into confirmation.
Production needs fresh, session/request-owned scene evidence, protected system
gesture regions and an unambiguous user-owned terminal path. Unknown ABI must
retain a safe unsupported path, not grant input.

The final probe AMR SHA256 is
`0e63580b89d3ba739d8b124b6e422b0fc2c54a1158cbad14de495b039a19621e`;
the observer ELF is
`b63f7837d725419b1d39bf9b6f2c9eee895c53bc99b426c842c276609a4dbef4`.
Firmware inspection files and probe ELFs remain private, outside Git. The
framework retains native-extension code mappings after uninstall; callbacks and
sampling are stopped, but those mappings are **not** claimed unloaded. Do not
force dlclose or restart MiniApp merely to hide that limitation.

`y07-framework-20261017-g` repeats the same 13-snapshot sequence after adding
explicit parent-to-child `onShow/onHide` forwarding. Its AMR is
`2dfb3d51ac0d732e163d9e43bc116723de42d41ffcf62d72055216111d055e18`.
This removes a lifecycle-observation ambiguity in the diagnostic wrapper;
native window observation passes, natural terminal acceptance still fails.
The Node wrapper test also executes these actual forwarding methods.

A final host-only review fixes a rejected-UI-post ownership bug in the new
diagnostic reader: the SDK MessageQueue already destroys its Task on rejection,
so deleting it again caused a reproduced ASan use-after-free. The raw red trace
is retained as `framework-task-red-20261017.log`; the fixed enqueue helper is
exercised under ASan/UBSan. The repaired observer ELF is
`9ae84df9061bf9b86d95c11a477e511e50c8e8082eab2e8f5a9275cd3ce6a5c7`
and passes the ARM64 ABI check. That rejection path is host-fault-tested, not
tested by stopping the device's UI looper. Its ELF has not been installed; do not
reattribute the older f/g device receipts to those new bytes.

The diagnostic helper adds read-only `info` and verified `gpio-keys` Home support.
ASan/UBSan executes its real C paths: read-only access, no emitted input, held
contacts, ioctl failure, invalid slot count, accepted Home names and rejected
foreign/power-bearing devices. Existing nine IME control tests and full
`npm test` pass. The helper's AArch64 ABI check passes. `npm run check` exits
zero with existing optional cnpm and Node deprecation warnings.

Every isolated actor restored MiniApp PID 289/birth 91, removed the test app,
terminated owned Chromium/Weston/supervisor processes and removed its forward.
Plane 75 is disabled again; primary 54 remains MiniApp-owned. Kernel taint is 0.
The initial preflight accidentally ran `miniapp_cli memoryApp`, which also trims
the framework allocator; do not describe that command as read-only or reuse its
numbers as a performance baseline. It was not repeated. No user data was lost.

Next: establish an observable system-reserved-area contract and keyboard
shown/terminal ownership, then repeat the real native IME, CPU/Mali, four-way,
media and performance matrices. This report closes neither second-SKU input nor
full Chromium adaptation. Source tests and old first-SKU results cannot replace
those device gates. Raw receipts/screenshots and firmware inspection files stay
private, outside Git.

## Production Textarea Probe Deferral

The new optional `browserPlayer.getHostInputState({workdir,session,id})` reads
window presence asynchronously on the framework UI looper. The verified native
getter adapter now has one source, `BrowserFrameworkScene.h`, shared by the
diagnostic and production observer. No private IM_PANEL messages or hooks were
added. This does not grant Chromium touch admission.

The endpoint is restricted to test app 8001779591038450, its active workdir,
current browser session and current keyboard request. Control files must be
regular, caller-owned, mode 0600 and opened without following symlinks. At most
one UI read is pending; observations expire after 500ms. Superseding or stopping
a session invalidates queued results without retaining a JSContext/player.

During the opening probe, a visible keyboard prevents a second global editor
from opening. Presence alone does not learn the backend: actual input or a valid
terminal remains necessary. Unknown/stale observations retry at most eight times
at 250ms intervals, then cancel rather than overlap editors. An unsupported ABI
keeps the existing fallback; WPE and older bridges without this optional method
are unchanged. Disappearance before any input cancels unchanged text, never
fabricates confirmation. Natural confirmation after input is still unresolved.

The candidate JSAPI SHA256 is
`f588634d3959245461c4f02340f38264662948f1f16f1fd18dd04f2522bc694a`.
Its independent CPU diagnostic AMR SHA256 is
`85b02396d84bb31f10ed68e6c3c8506cc11b7b6048f5450f5fadcce0974925cf`.
The Chromium engine remains `741fc1223314...`; tracked WPE libraries and its
default AMR were not replaced. JSAPI input manifest and ARM64 ABI checks pass.

`host-input-presence-device-20261017-{a,b}/receipt.json` record two isolated
Y07 trials using the production frame bridge and new JSAPI. Both observe the
actual inline keyboard, wait an additional three seconds before physical key
injection, receive a sequenced complete-text update and observe no global
entry. Trial b temporarily replaces its own synthetic request ID: the actual
native endpoint rejects it, then recovers after the owned request is restored.
The actor, acting as request creator, publishes a cancelled completion and waits
for its ACK. These are explicitly **protocol-peer tests**, not webpage-focus,
touch-arbitration, natural-terminal or end-to-end Chromium IME acceptance.

ASan/UBSan exercises the production observer's queue, cancellation, freshness,
unsupported ABI and failure paths. JS fixtures execute the production bridge's
deferral, empty-text input, stale owner, bounded retry and legacy fallback paths.
The shared diagnostic-reader tests and full `npm test` pass. `npm run check`
exits zero but still reports optional cnpm and Node deprecation warnings.

Both trials remove the test app and owned processes/forward, restore the stock
MiniApp (PID 289/birth 91) and release plane 75. Primary 54 remains framework
owned and kernel taint remains zero. Native extension mappings retained by the
framework are not claimed unloaded. Remaining work is unchanged: protected
gesture-area arbitration, unambiguous completion and the full native IME,
CPU/Mali, rotation, media and performance matrices.

## Floating Hint Geometry, Not An Admission Whitelist

`y07-framework-geometry-20261017-a` adds checked scalar NWindow width/height
getters to the shared reader. The pinned firmware RTTI establishes Window's
single NWindow base. All three kinds of global window report 568x1210, including
the hint's generic FloatingWindow. Its window rectangle therefore **cannot** be
used as a narrow exclusion mask. The control center moves from negative Y to
zero during its animation; a cached rectangle is insufficient too.

Trial b opts into `FRAMEWORK_PROBE_VIEW_GEOMETRY`, a diagnostic-only bounded
view-tree reader. It inspects only currently showing FloatingWindows on the UI
looper. It does not call `getDecorView()`, whose null path installs a decor.
Instead it copies the already-mounted pointer at the SHA-pinned firmware's
verified NWindow offset 0x28. This is explicitly raw vendor ABI inspection, not
a public SDK API, and it is **not** included in the production JSAPI. Do not
promote this diagnostic wholesale into a cross-firmware input authority.

Remaining reads use offset/path-checked scalar getters. Actual C++ RTTI
distinguishes ViewGroup from leaves before child access. A null root, cycle,
invalid dimensions, unsupported ABI, depth above 12 or more than 96 nodes makes
the result incomplete. No text, callback hooks, private messages or object
writes are used. The host ASan/UBSan test covers this actual traversal with
mocked vendor boundaries; it does not certify arbitrary vendor layouts.

Trial b records 11 complete native snapshots and the following stable tree:

| Node | Parent-relative Bounds | Background / Clickable |
| --- | --- | --- |
| DecorView | 0,0 / 568x1210 | absent / false |
| ModalRootView | 0,1162 / 568x48 | absent / false |
| ViewGroup hint | 194,28 / 180x8 | present / false |

The background-bearing descendant projects to `194,1190 / 180x8` in framework
coordinates. Its parent supplies a potential **48px system-owned content band**,
not a production hardcoded strip. Background and click flags do not prove the
absence of custom drawing or framework gesture interception. The receipt
checker deliberately reports `custom_drawing_excluded=false` and
`production_arbitration_accepted=false`.

Compact logs keep geometry, style and type in separate records under 180 bytes.
The checker joins them by native sequence/window/node, rejecting missing,
duplicate, foreign, truncated and cyclic data; historical receipts without
dimensions are not retroactively filled in. A post-run check of trial b's raw
receipt verifies all 11 trees and four identical background observations.

Trial b's AMR is
`7f603169461e37fec9bce8594ed469a54d7b59ccf68003eddeeea37d49f3ce7f`;
its diagnostic ELF is
`400e204acc41c31ba034c4722e35eea2443e56820efa8982cc3148a55df6b228`.
These are not the production f588 JSAPI or a new Chromium runtime. The package
receipt additionally records the shared reader and geometry-header hashes.
Both geometry trials still **fail natural keyboard terminal acceptance**;
documented component-confirm controls succeed and cleanup restores the device.
They are not relabeled as end-to-end keyboard passes.

The shared scalar-reader change was also rebuilt into an isolated ARM64 JSAPI:
`ffe05923a5724a9312706cf2e557d0387a3bfd67d75e4a6c20e4275fe13737ed`.
ABI and source-manifest validation pass. This candidate was not installed; the
raw view-tree reader remains diagnostic-only and does not enter that JSAPI.
All seven framework probe tests and full `npm test` pass. `npm run check` again
exits zero with the pre-existing optional cnpm/deprecation warnings.

Next production work must publish fresh, session-owned protected-area evidence,
map framework bounds through the existing display geometry, suppress gestures
originating in system areas and continue checking transparency everywhere else.
Unknown windows, missing authority and keyboard/control-center transitions must
revoke admission and cancel delivered contacts. Do not ignore all alpha in an
arbitrary bottom strip or allow every FloatingWindow. That diagnostic batch
changed no production input gate. Its findings are the input to the production
batch below, not an admission pass on their own.

## Production Protected-Hint Admission

The new production `BrowserFrameworkHint.h` is intentionally narrower than the
diagnostic tree dumper. It recognizes only the observed three-node, visible,
non-clickable DecorView/ModalRootView/ViewGroup tree, a single non-focusable
FloatingWindow at layer 100, its transparent containers and centered background
leaf. Extra children, different types, flags, layout or background state revoke
the exception. It checks the loaded lazy getter's actual instruction prefix
before copying its already-mounted pointer at 0x28; it never calls that getter.
All reads run on the UI looper and all unknown scenes fail closed. This is a
verified firmware ABI adapter, not universal firmware support.

Only the measured background leaf receives an opacity exception, not its 48px
parent or the full-screen FloatingWindow. The existing framebuffer reader still
checks every other pixel, plane ownership, geometry and DMA-BUF synchronization.
Row-span exclusion preserves vectorizable full-row checks instead of adding a
per-pixel mask search. The hint region is projected through the framework's
absolute output direction and calibrated scanout origin, independently of the
browser's own selected rotation. No viewport sizing algorithm was added here.

`refreshHostScene({workdir,session,visible})` is a separate native endpoint:
it cannot weaken the active keyboard-request ID checks on `getHostInputState`.
It accepts only integration app 8450 and its bound current session/workdir.
The frame heartbeat runs every 200ms, keeps at most one UI read pending and
publishes atomic mode-0600 `host-scene` records without fsync. The shared 152-byte
wire definition is included in both JSAPI and backend build fingerprints.
Readers require the exact owner, size, version, geometry and a monotonic age
of at most 500ms. Unsupported firmware retains strict whole-hole alpha checks;
pending, expired, unknown, hidden, keyboard and control-center states revoke
permission. Stop/new session invalidates old queued reads and heartbeat tasks.
WPE does not run this heartbeat.

This development policy uses the configured threshold value 7 as a 7px input
margin along all four framework edges, in addition to the actual hint. This
does not establish the firmware's complete gesture activation area or the units
of every other firmware's threshold setting. Only the hint, not
these input-only edge rectangles, is excluded from opacity checks. The decoder
validates all contacts in a SYN_REPORT before delivering any: an edge/hint
contact cancels the complete group and remains suppressed until lift. It also
cancels a pending triple-tap quiet period even when no contact is delivered.
The four output rotations use the same logical-to-scanout transform.

### Native CPU Device Evidence

Private trials are `y07-host-scene-20261017-{a,b,c}`. Trial a passed four trusted
corner clicks, two-contact delivery, retained DRM frame pixels and cleanup.
Trial b correctly blocked input when the control center opened but failed to
close it: the actor swiped from blank space rather than its bottom gesture edge.
Its screenshot shows the center still open; the failure remains recorded.

Trial c uses the bottom-edge close gesture and the delivered candidate:

- AMR: `d8e229e3c07dfb42b237e0ac05dd54f9d799ccf02fe2db0f5460f333150da208`.
- JSAPI: `fad9d07d08244130ce03057fe69f5bd58c77fdfa9219a001c62da0b80068816d`.
- Backend: `e6570bc17f407fc159608213f41145f7a44f1c590b628dd662d3ce90b0a8a3bc`.
- CPU runtime: `pen-cpu-m150-741fc1223314-47382429`; Chromium engine unchanged.

The actual supervisor and Weston environments require the matching native
scene. Four corner clicks remain trusted; two contacts are delivered. A reserved
edge tap and both control-center swipes cause **no webpage touch events**.
The wire changes from clear/one hint to blocked/no masks, then back to clear
with a newer observation. Page clicks recover. Triple-pair gestures hide/show
the toolbar once each, changing viewport height 1130 -> 1210 -> 1130. Both
native toggle log entries and the final 568x1210 retained-frame lease agree.

Trial d repeats the same candidate with a stricter edge test: the toolbar is
hidden before the edge tap and control-center swipes, placing real webpage
content behind the activation edge. It passes with no webpage events and
records `edge_test_with_toolbar_hidden=true`. This rules out an inert toolbar
background masking a leaked DOWN. It covers the tested 2px edge origin; wider
origin sweeps and long-held edge gestures remain separate acceptance work.

Sampled clear-state alpha checks take 10-19ms after the row-span change; the
initial unoptimized candidate logged about 91ms. These are transition samples,
not a latency distribution or idle-CPU acceptance. Avoid claiming the complete
low-overhead/performance gate passed; full-frame visibility scans still deserve
profiling. The wire log uses observation codes 0=expired, 1=blocked, 2=clear,
3=unsupported, whereas the wire state itself uses 0/1/2.

Cleanup restores MiniApp PID 289/birth 91, closes the system panel using the
verified Home device, removes app 8450 and owned processes/forwards, and releases
plane 75. Primary 54 and system CRTC remain owned by MiniApp. Kernel taint is 0;
GPU modules and WPE user data are untouched. Native-extension mappings retained
by the framework are still not claimed unloaded.

ASan/UBSan covers actual scene construction, four-way geometry, private-file
loading, stale/foreign/malformed records, hint rejection and complete-contact
filtering. JS fixtures exercise the production heartbeat's owner replacement,
IME blocking, cadence and teardown. This is Y07 **CPU/native-direction input**
evidence, not Y07 GPU/four-direction/media/performance or full IME acceptance.
Natural keyboard terminal, selection/composition and the remaining full-goal
matrix still need their own fixes/tests.

The final full `npm test` run (`host-scene-npm-delivery-20261017.log`) passes,
including real seat-level expired/blocked scene tests and all four protected
point transforms. `npm run check` exits zero with existing cnpm/deprecation
warnings. Runtime assembly, ARM64 ABI and the shared-input manifests pass;
the default WPE artifacts were not promoted or overwritten.

## System-Edge Follow-up: Candidate, Not Promoted

The four 7px margins above are historical, not the current candidate's policy.
Trial e reproduces a leaked webpage DOWN from an 8px top origin before the
control center takes over. Read-only inspection of the pinned firmware finds
a 20px top minimum, a 30px left minimum, adaptive 1% minima and top/bottom
corner exclusions. Bottom's configured threshold does not describe every edge.
The new adapter fingerprints those detector/constructor/dispatcher code ranges
and reads native dimensions on the UI looper. Unknown implementations do not
receive guessed protected-hint exceptions. No firmware instructions, private
IME protocol or vendor binaries are added to the repository.

The Chromium Frame now capability-checks and calls its own native Page's
`setDisableLeftSwipeBack(true)`. The readonly native getter must confirm that
flag before its left strip is released. This does not disable system controls
globally. Hardware f/g/h/i/j all observe the effective Page flag and trusted
left-edge delivery. A continuous-coordinate regression also reproduces the
21px boundary leak in f; input-only one-pixel footprints fix it without widening
the opacity exception.

`pen-system-edge.c` holds the first system-edge contact. Drags, long holds,
additional contacts and permission loss cancel it. Only a stationary short tap
with a clear native observation newer than its UP can be delivered; a single
existing compositor timer handles the bounded wait. Opaque hint contacts remain
hard-blocked. The production seat test now executes this module together with
admission, toolbar gesture and Weston delivery, in addition to its standalone
ASan/UBSan state-machine tests. Diagnostic contact/wait logs are explicitly
enabled and capped, not an unbounded per-frame log.

Trials g/i incorrectly treated later toolbar hits as lost webpage input: their
ordinary downward drags had correctly auto-revealed the toolbar. The corrected
actor verifies the content height and physically restores the hidden toolbar
before each origin. It separately checks that ordinary origins deliver events.
Trial h passes stationary edge delivery, control-center isolation/recovery,
toolbar hide/show, and a physical address tap opening exactly one textarea
backend. **It fails keyboard-active hardware-key exit**: that key opens the
system camera on this firmware, not the registered HOME app.

The candidate departure fix therefore requires both the public top-app query
and fresh request/session-bound native proof that the browser, keyboard and
control center are no longer foreground. A mismatch alone remains insufficient.
The existing keyboard poll maintains the observation at 200ms; the 1Hz watchdog
cannot itself keep a 500ms asynchronous observation fresh. Snapshot residence,
owner replacement, clock rollback, ordinary foreground and teardown are tested.
This final departure/cache implementation is **not device-accepted** yet.

Trial j checks all origins 2/6/8/16/20/21/22/30/47/64/96 with the corrected
toolbar precondition. Its recorded system-origin swipes do not reach the page;
ordinary origins do. However MiniApp restarts during a later control-center
capture: PID 289 is replaced by 3037, the post-restart firmware crash counter reads 1,
and the owned supervisor exits with `host_stop`. No kernel OOM record is found;
the restart reason remains unknown. The complete trial is failed, not a pass
or a performance result. Do not attribute it to memory, this adapter, or the
capture API without further evidence. Private receipts and the post-restart
firmware log remain under `y07-native-edges-20261017-j`.

The actor now separates the wide origin sweep from keyboard/Home tests, stops
on a changed host identity, and avoids capture requests after host loss. Setup
and cleanup use the public system launcher, not extra hardware presses which
can launch or operate the camera. This is an explicit test correction, not a
claim that the underlying restart is repaired.

All test browser/compositor/supervisor processes, forwarding and app 8450 are
removed; plane 75 is disabled and the new stock MiniApp remains running.
Primary 54 and the 568x1210 CRTC are unchanged; kernel taint remains zero.
The host restart means `restored=false` for j even though owned cleanup
completed. There is no in-place recovery, default-package promotion, device
reboot, WPE-data deletion or claim of extension mapping unload.

Next gates: diagnose the host restart before another repeated control-center
stress trial; validate the final cache/departure path in a separate short
session; then resume natural textarea terminal, native web/OOPIF writeback,
selection/composition and the CPU/GPU/four-direction matrix.

The uninstalled final private CPU candidate is `miniapp-keww1io4`, AMR SHA256
`e66226188bc25530e018f2218b3cd09568a82fe0c2c012ba57d9b08fb3f4b788`;
JSAPI is `892f97f61248537322607dba15280d6f2dfbb155c73a22eb992293b108ac4a5f`.
Its backend is `6851f0df05aca0299a40e736dc1244be04aaca9f2b031c3ce878820069e66383`,
runtime `pen-cpu-m150-741fc1223314-df071ac1`; the engine is unchanged.
Build/provenance/ARM64 checks pass. Full `npm test` passes in
`y07-edge-final-npm-20261017.log`; final foreground/lifecycle regressions and
the actual seat with toolbar gestures both enabled/disabled also pass after
that run. `npm run check` exits zero with the existing optional cnpm and Node
deprecation warnings. These host/build results do not override failed j or
accept the final candidate on hardware.

## Offline Diagnosis Of The Host Restart

The firmware saves a Breakpad dump despite `RLIMIT_CORE=0`; look under the
versioned `/userdisk/corefile/5.14.2/`, not only for ELF `core-*` files.
`miniapp-20261016210318.dmp` corresponds to the failed j trial. Its SHA256 is
`944ef1d3652628a77f1646dc623c358f2727c20d6d3922f958d67c7a594671c8`.
The dump and derived stack/register material remain private, outside Git.

The pinned Chromium checkout already contains Breakpad. Its host tools can be
built in an independent output directory without installing on the pen:

```sh
<chromium>/third_party/breakpad/breakpad/configure --disable-dependency-tracking
make -j6 CPPFLAGS=-I<chromium> CXXFLAGS='-g -O2 -include cstddef' \
  src/processor/minidump_stackwalk src/processor/minidump_dump \
  src/tools/linux/dump_syms/dump_syms
```

The explicit include root supplies Chromium's existing LSS dependency; the
forced standard header repairs this host compiler's `std::max_align_t` error.
No vendor source, firmware setting, signal handler or runtime dependency is
changed. `minidump_stackwalk -c` succeeds; `minidump_dump` reports missing optional
streams and exits nonzero, which is not treated as a successful complete dump.

Symbolization uses the actual captured `libfalcon.so`, SHA256
`5a1017889987de01315d685b28fb832e197359aad48b2e7b9b585eb8f3995e26`:

- Crash thread is TID 436, not the UI-looper observer's TID 289.
- Signal is `SIGSEGV/SEGV_MAPERR`, address `0x8`, PC `libfalcon+0x4e0144`.
- The immediate instruction reads an invalid shader reference counter in
  `sk_atomic_inc`; `SkShaderBlitter` passes a null shader plus the refcount offset.
- The frame-pointer chain reaches `SkDraw::drawPath`,
  `greenui::SkiaCanvas::drawRoundRect`, `RenderNode::replay`,
  `DRMNativeWindow::performDraw` and `NativeWindow::performTraversal2`.

This establishes a MiniApp rendering-thread fault, not a direct Chromium GPU
crash or an OOM-killer exit. It does not establish why the shader became null,
rule out allocation pressure as a precursor, or exonerate indirect corruption.
Do not patch the vendor Skia atomic function, ignore the fault, disable system
controls or declare the stability gate repaired from this stack alone.

## Owned Textarea Completion Work

The Chromium host now presents explicit Done and Dismiss controls while its
textarea backend is active. Dismiss keeps already-applied webpage increments;
it does not promise rollback or navigate/save a native URL/settings editor.
Done reads the public component `getValue()` and commits only that owner-bound
complete text. Empty/literal JSON text is valid; malformed, missing, throwing,
timed-out or obsolete getters cannot fabricate confirmation. Input arriving
during a getter causes at most two rereads, not overwriting with an old snapshot.
No private input-method message, JS DOM setter or second keyboard entry is used.
The textarea remains hidden: these controls do not expose password text.

`y07-owned-textarea-20261017-a` proves real focused URL-input increments and
successful owned confirmation after the system Confirm hides without an event.
It then fails repeated backspace on the next editor, with no incremental events;
the failure and screenshot are retained. This is not a full terminal/input pass.
The next candidate transports the native TextInputClient's UTF-16 selection
metadata and initializes the public textarea caret before focus. Legacy requests
default to the end. Noncollapsed range transfer remains explicitly unsupported,
not silently claimed equivalent to caret positioning. The following hardware
receipt must establish whether this repairs the observed deletion failure.

`y07-owned-textarea-20261017-b` passes those three actual editor cases using
engine `657bcadc5c125d72c2c0bf2854283a5d88e089a1b5caafff0b82f78c69583ef6`:
native UTF-16 metadata matches the focused renderer, real increments are
trusted, backspace reaches empty, explicit Done preserves empty, and Dismiss
keeps the already-applied preview. No file-protocol input peer or DOM setter
is involved. The registered input backend stays textarea with no global open.

Its overall receipt remains failed because a fourth hardware-key exit exceeds
the actor's ten-second wait. Logs show an additional race: the unchanged editor
is cancelled just before `onHide`, then its request disappears. The earlier
request-bound departure cache cannot cover that order. Also, this firmware's
key opens the camera rather than HOME, and Frame intentionally allows fifteen
seconds for slow IME return. Ten seconds does not prove a leak beyond that
policy; cleanup interrupted the observation. Do not shorten the product grace,
claim physical HOME acceptance, or count that whole receipt as passed.

The next candidate exposes optional session-bound `host` evidence through the
existing readonly `getBrowserStatus()`, reusing the protected-scene heartbeat
and UI-looper sampler. It remains available after keyboard completion, without
relaxing the request-ID gate on `getHostInputState()`. The redundant keyboard
departure sampler/cache is removed. A stable configured HOME retains its
one-second check; generic native departure preserves the fifteen-second grace.
Stale/unsupported evidence, a visible IME/control center and return to the own
page cannot satisfy that native departure check. Host tests include terminal
before-hide, a missing `$am` registry and ten-second foreground-return gaps.

The follow-up actor uses the unique system HOME from the registry, not another
camera-key injection. Registered-app transition and physical-key behavior are
separate acceptance items. It must still prove process exit before cleanup
sends any fallback termination. This does not resolve the pending MiniApp
rendering-thread fault or establish the remaining iframe/composition matrix.

### Registered HOME And Owned Terminal Acceptance

`y07-owned-textarea-20261017-c` passes on the unchanged MiniApp PID 3037/birth
2040343, without a reboot or camera-key injection:

- Three physically focused URL-input sessions use the actual native
  TextInputClient and textarea backend. Request UTF-16 ranges match the focused
  renderer. No global keyboard request is opened.
- Real key taps deliver trusted incremental input. The system Confirm still
  does not emit a usable terminal on this firmware; the visible owned Done
  reads the component's exact value and receives native confirmation.
- Four actual backspaces reach empty; owned Done commits empty without restoring
  the old text. A new session edits again, then Dismiss terminates once and
  preserves the previously verified preview, as its label promises.
- A fourth actual editor is active when the actor enters the unique HOME app
  from the system registry. The browser logs `host departure confirmed`; all
  native browser processes exit in 2.193s **before** cleanup can send TERM.
- Cleanup removes app 8450/forwarding and disables plane 75. MiniApp primary 54,
  its CRTC and the original host identity remain intact; crash counter stays 1
  and kernel taint remains zero. Retained extension mappings are not called
  unloaded. WPE, its data and the default package remain untouched.

The sealed AMR is `miniapp-uj2ng_gu`, SHA256
`6b48a8cb2d82669ba6c2bf3f28d23a79234bbaedc4a4e1d107d57c5778cbfade`.
Its JSAPI is `c442a3b238c3d704ef59a472a2fb95d69ae427ec567e8822eadf440535f39978`;
runtime is `pen-cpu-m150-657bcadc5c12-df071ac1`. The backend is unchanged from
the preceding system-edge candidate. Native build, source/overlay verification,
dependency/ABI/manifest checks, full `y07-session-host-npm-20261017.log`, plus the
final foreground/lifecycle/keyboard tests pass. `npm run check` retains existing
optional cnpm/Node warnings. The final slow-return tests additionally cover a
ten-second native foreground gap and resetting its deadline on page return.

Next: exercise actual cross-site iframe editing on Y07, real Chinese candidate
input and caret/range behavior beyond the tested collapsed ASCII field. Repeat
the relevant first-SKU/global regressions and CPU/GPU/four-direction tests.
The firmware Skia fault must still be reproduced/isolated before declaring
control-center stress or overall host stability accepted. This checkpoint does
not promote Chromium over WPE or complete the full adaptation objective.

## Cross-Site Native Textarea Acceptance

`y07-oopif-textarea-20261017-a` passes on Y07 CPU/native direction, engine
`657bcadc5c12...` and JSAPI `c442a3b238c3...`, without a new engine patch:

- ADB reverse is unsupported here. The existing bounded, owned loopback helper
  explicitly serves only the reviewed rotation HTML/JS in this run, on device
  port 49153. Parent is `127.0.0.1`, child is `localhost`; no insecure-origin,
  certificate or site-isolation override is added.
- DevTools reports a separate `type=iframe` target for the exact child URL.
  The native keyboard request reads the physically focused child's `abc`, not
  the parent's deliberately distinct `parent` value. Initial UTF-16 ranges
  match the child renderer.
- Actual system-key taps deliver trusted child increments, then Done completes
  after the system Confirm's missing terminal. A second editor deletes to empty
  and confirms empty. A third edits and dismisses, preserving its verified preview.
- The parent remains `parent` with zero input events after every session. Its
  observer accepts fixture messages only from the exact child Window/origin;
  host tests execute the real fixture and reject foreign senders/origins.
- The actor does not report parent corner-click or multitouch acceptance from
  child input. No protocol peer or JS DOM text setter is used for writing back.

AMR `miniapp-yjb99crp` has SHA256
`2100fa6e788c645b18ab798461bd53a009988a586999e36d1231152b221d17a5`.
The receipt records fixture/helper hashes, the actual iframe target and all
three request IDs. `loopback_fixture_stopped=true`, app 8450 and its processes
are removed, forwarding is gone, and MiniApp 3037/birth 2040343 stays alive.
The crash counter remains 1. The native runtime/default WPE artifacts and user
data are unchanged; retained SDK mappings are still not claimed unloaded.

Full `y07-oopif-npm-20261017.log`, real loopback-server ASan/UBSan routes/MIME/
symlink/shutdown tests and fixture tests pass. `npm run check` exits zero with
the existing optional cnpm/Node warnings. CPU/native OOPIF basic editing is now
evidence-backed, but real Chinese, noncollapsed range/composition, other frame
lifecycles, GPU/rotations and the unresolved host rendering fault remain open.

## Real Chinese Candidate Commit

`y07-chinese-input-20261017-a` passes on the same CPU/native engine and JSAPI.
It requests `ZhCNPreferred` for an empty plain-text field with maxlength 32.
The request does not itself change this firmware's selected English keyboard.
A separate layout-only probe observes the public globe button switching to
Chinese QWERTY and back; its key-region pixels match the original on restoration.
Concurrent user input was reported during earlier keyboard testing, so those
overlapping interactions are not used as character-input acceptance.

The isolated character trial verifies both keyboard layouts before sending
character taps. Physical `zhong` plus space commits U+4E2D through the existing
native TextInputClient path, with trusted webpage input events. Owned Done
preserves the value; reopening and physically backspacing confirms an empty
string. It restores the original English key pixels before closing. There is
no DOM value setter, private input-method message or simultaneous global editor.

The AMR `miniapp-lk878rua` SHA256 is
`cb2f6626ef2ad5c0f40c39819531c0693e84461b28973c7783e857191695435b`.
The receipt records `native_cpu_owned_chinese_passed`, `language_restored=true`
and `restored=true`, including the actual actor/fixture hashes and request IDs.
MiniApp 3037/birth 2040343 remains alive, crash counter stays 1, kernel taint
stays 0, browser processes exit and plane 75 returns to no CRTC/FB. No WPE
artifacts or user data are changed.

The diagnostic actor now checks the current request/session before each key.
Its follow-up cleanup verifies the current layout before toggling rather than
blindly switching an unknown keyboard. This is test automation, not a production
policy that overrides the user's language preference. The successful receipt
predates that last cleanup hardening; do not present it as a device rerun of the
final actor hash. Real CJK candidate commit does not prove inline composition,
noncollapsed selection, natural system Confirm callbacks, GPU or rotations.

Full `y07-chinese-final-npm-20261017.log` passes, including native ASan/UBSan,
runtime and patch/overlay checks. `npm run check` exits zero with the existing
optional cnpm and Node warnings. The HTML fixture tests and actor syntax check
also pass. No production engine/JSAPI rebuild was needed for these diagnostic
changes; the tested package and unchanged ELF identities remain explicit above.

## Y07 Scoped Mali And Four Directions

`y07-gpu-native-20261017-a` passes against the unchanged `657bcadc5c12...`
engine and `c442a3b238c3...` JSAPI. The independent private runtime is
`pen-m150-657bcadc5c12-b72a3bdd`; it uses the same verified direct-MPP candidate
and excludes the disputed plugin. No decoder/media acceptance is inferred from
packaging it. AMR `miniapp-xeb_gdh2` SHA256:
`e42722a4ee97647a39a6efb7b95e6c592a60378485020507becefd01ccfd5463`.

- Startup detects the existing `/dev/mali0` and does not load kernel modules.
- WebGL reports `ANGLE (ARM, Mali-G52, OpenGL ES 3.2)`, passes shader/readback
  validation and progresses from frame 313 to 370 across the bounded observation.
  Browser GPU-compositing status is enabled; this is not a hardware-present FPS
  measurement.
- Actual maps show Mali only in the GPU process and Weston, not Browser,
  Renderer, Zygotes or utility services. Per-process identity and maps are
  collected together; shared mappings are not multiplied into savings.
- Retained plane-75 scanout is 568x1210 and contains the WebGL red shader pixel,
  along with correctly placed corner colors. Four physical corner taps and the
  failed-candidate two-contact replay are trusted webpage events.

`y07-gpu-four-directions-20261017-a` then passes actual Views-menu rotation and
new-session readiness, not direct file rewriting or a command-line rotation peer:

| Mode | Panel | Toolbar | Absolute Output | Circle Pixels |
| --- | --- | ---: | ---: | --- |
| native | 568x1210 | 80 | 180 | 98x98 |
| rotate90 | 1210x568 | 44 | 270 | 98x98 |
| rotate180 | 568x1210 | 80 | 0 | 98x98 |
| rotate270 | 1210x568 | 44 | 90 | 98x98 |

Each mode has distinct session identity, matching WebContents viewport after the
toolbar inset, four corner pixels/taps, multitouch replay, advancing Mali WebGL
and verified scoped mappings. The saved images additionally pass independent
shader-point inspection in `shader-samples.json`. Raster geometry is not stretched.
The actor returns to native through the same menu before final teardown.

The existing first-SKU actor now requires an explicit `--device-profile y07`
and its independently measured geometry oracle. It refuses all first-SKU IME,
media, UI-stress and performance ancillary flags for Y07 before device work.
Registered Home is resolved from the firmware registry; no camera-triggering
short hardware-Home press is used. Twelve coordinate/preflight tests pass,
including rejection of altered Y07 touch/display configuration.

Initial assembly correctly rejected the stale default `platform-stage` input.
The final assembly explicitly selects the matching `platform-system-edges`
stage, whose source and ELF fingerprints are checked; no stale-source override,
manifest editing, new driver or engine rebuild is used. Runtime ABI/closure,
archive hashes, `npm test` and `npm run check` pass (existing optional CLI/Node
warnings remain). Full logs are `y07-gpu-native-{npm,check}-20261017.log`.

Both receipts restore MiniApp 3037/birth 2040343, remove the fresh test app,
processes and forwarding, and leave no owned modules. Kernel taint is 0; the
earlier crash counter remains 1. WPE, user data, primary/CRTC and system settings
are untouched. Static retained pixels and short WebGL progression do not certify
all-frame physical scanout, heavy-page latency, game performance, media, rotated
IME or the previously recorded MiniApp rendering-thread fault.

`y07-cpu-four-directions-20261017-a` independently passes the same native menu,
new-session, viewport, corner-color/contact and multitouch checks with GPU off.
It uses the existing `pen-cpu-m150-657bcadc5c12-df071ac1` runtime, package
`miniapp-p69fmq4b`, AMR SHA256
`dd20ca42954ee60ee5f7a17013340a9357f5c47948b4dc7e942f3dd9a65b4bb7`.
Its circle spans are 98x100 in portrait and 100x98 in landscape, within the
existing diagnostic's 2px raster tolerance, not the GPU's exact 98x98 result.
The CPU receipt also restores the same MiniApp identity and removes the owned
test session. This does not substitute for CPU/VPU video, rotated IME, matched
latency/performance, physical scanout timing or long-duration acceptance.
