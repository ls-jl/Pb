# Home With An Active System Keyboard

## Current Home Guard And Stop Fence

The follow-up candidate keeps the frozen 7a24 engine, but builds JSAPI
`c1332f8954eb898c0a0b39bfd730b0cd21e61d88e2626a1a2000f2441ab3bae2`.
`SystemHomeObserver` optionally imports the public `$am` module. The readonly
`getHostApplicationConfig()` returns the current app ID and the bounded system
package registry; only a unique system `Category=HOME` entry is trusted. No
launcher or keyboard app ID is hardcoded. Missing/ambiguous configuration or
an unavailable API leaves existing lifecycle handling unchanged.

The existing watchdog queries foreground only until it sees its own app, then
again while a keyboard session hides the page. A stable known Home for at least
one second requests ordinary browser shutdown. It does not close any MiniApp,
subscribe to framework events, add another polling timer, or mistake an unknown
foreground app for Home. Stop and optional-import callbacks remain session-bound.

`stopBrowser({workdir, session})` now fences Chromium shutdown under the same
host lock as startup. Stale sessions, an active start lock or a reused PID birth
cannot publish a stop or signal another session. A fenced request never falls
through into legacy broad process cleanup. Existing WPE calls stay compatible.
Production helper ASan/UBSan tests cover these cases and asynchronous return.

`cache-resume-home-cpu-20261016-a` proves the original programmatic Home browser
leak is repaired: orderly native shutdown takes 2.372 seconds, its keyboard
request terminates once, and five passive seconds show no restart. **The full
two-round trial still fails**: the next natural password confirmation receives
the firmware's orphan-editor behavior. Strict UUID matching stays enabled;
browser shutdown is not equivalent to a fixed system keyboard lifecycle.

`cache-resume-physical-cpu-20261016-a` passes two consecutive actual hardware
Home sessions with this candidate, including real input after launcher reentry
and rejection of the actual preceding session's protocol replies. Native exit
times are 1.096/0.877 seconds. No reboot occurs between acceptance rounds. The
normal reset after the failed programmatic trial is recorded separately as
test setup, after all owned resources are proven gone, never as acceptance.

`cache-resume-physical-gpu-20261016-a` also passes two consecutive physical Home
rounds with Mali composition/WebGL and scoped driver mappings. Native exit takes
1.306/1.277 seconds. Both paths include twenty real keyboard activations and
strict previous-session rejection; they remain first-SKU/global/native tests,
not new textarea, four-direction or comparative performance acceptance.

The retained test archives are CPU `miniapp-tb7n640v` (SHA256
`8baf7704e9af5a9c0687f6df51db27d159a9d86bfa7cb0013469c24a96f942fc`)
and Mali `miniapp-ifc61_r0` (SHA256
`100cac62343cd76f19a6c16d39d06e4e9f1dc005fc443ea1d8c296d9602cb851`).
Full `npm test`, production-helper ASan/UBSan, source patch replay, overlay
consistency, JSAPI provenance, ARM64 ABI and archive/runtime checks pass.
`npm run check` exits zero but still recommends the optional global `cnpm`;
that recommendation is not silently reported as a warning-free environment.

`cache-resume-gpu-cleanup-20261016.json` independently proves browser children,
owned modules, plane75 framebuffer, forwards, session IPC and the test app are
gone before normal post-GPU recovery; stock MiniApp and taint zero are verified
afterward. The two `cache-resume-*-prune-20261016.json` receipts retain all AMRs
and remove twenty asset/library trees only after exact archive/hash checks:
2,690,619,638 logical bytes, zero mismatches. About 680MiB of regenerable host
compiler caches are also cleared. SDKs, source, rollback files, runtime inputs,
test receipts and WPE/user data remain intact.

## Separate The Two Exit Paths

`ime-home-cpu-20261016-a` fails when the collector calls `miniapp_cli start
<home> index` while a real global keyboard owns foreground. Home is displayed,
but the browser remains live after 15 seconds. Cleanup subsequently stops the
owned supervisor; that cleanup is not a successful Home result.

The next readonly experiment, `ime-home-readonly-20261016-a`, observes another
failure: a new global call returns a new UUID, but physical confirm returns the
old hidden editor's UUID. Strict filtering correctly ignores it; current input
does not complete. This is retained as failure, not repaired by relaxing UUIDs.
The optional SDK getTopApp query also returns the input app ID despite the
header's exclusion comment. It cannot be treated as reliable IME-independent
foreground authority. The temporary query/logging changes were not promoted;
production JSAPI/lifecycle/keyboard behavior remain unchanged.

Those observations require a real hardware-Home comparison. The diagnostic
injector now accepts an explicit `home` operation on the first SKU's observed
`/dev/input/by-path/adc-keys`. It verifies character-device identity, the kernel
name, KEY_HOME support and absence of KEY_POWER before emitting a bounded
DOWN/SYN/UP/SYN pair. No evdev grab, guessed event number, power key, application
force-close or private IM_PANEL event is used. This is diagnostic tooling only,
not a new production input-device fallback.

## Same Production Candidate, Actual Home

`ime-home-physical-cpu-20261016-b` and `ime-home-physical-gpu-20261016-a` both pass
two consecutive sessions on the first aarch64 SKU/native 960x266. They use the
unchanged frozen 7a24 engine and original e61 JSAPI, not the readonly prototype:

- Each session naturally confirms/cancels password, textarea, rich editable
  and closed ShadowRoot fields, including rich-text backspace. It then opens
  the last field again and proves request-specific keyboard/page-hide evidence
  before pressing the verified hardware Home key.
- The active keyboard terminates once, its request disappears and native
  browser shutdown is orderly. Home screenshots show the stock launcher, not
  a hidden keyboard. Five seconds of passive observation detect no restart.
- The second session uses a different host session. Real input works again;
  negative update/cancel with the **actual preceding session**, plus a
  sessionless confirm, do not end or edit the new target. Normal confirm still
  works afterward. No reboot or state reset occurs between those two rounds.
- Each path covers 20 real keyboard activations, including the two Home exits.
  Native exit observations are CPU 0.899/0.890s and Mali 1.320/1.137s. Use
  `ime_home.native_exit_seconds`; the general cleanup metric also includes
  screenshots and five-second passive windows, so it is not Home latency.
- Mali composition/WebGL progress and GPU/Weston-only driver mappings pass
  before/after ordinary input. No paid game or live site is involved.

An earlier physical-Home experiment uses the readonly library and also passes;
it is not included in the unchanged-production acceptance above. A normal
reboot resets the reproduced orphan editor **before** that comparison, only
after resources are proven gone. It is test setup, not an external-close fix
or a substitute for either test's required two-round no-reboot behavior.

## Artifact And Test Identity

- Unstripped engine:
  `7a24f793936dd3a42e58268e404a432abd1e82a773523c09fb90305b8212337d`.
- Original production JSAPI:
  `e61a7abe4edf9b7dcf67fbc570b6f8c9168a81cce7fa94cd33fc45f293aa5396`.
- CPU AMR:
  `9014a3e81e956da98fd2d6a2f59b3353b7ba14ef52b33929fb5055cce3914466`.
- Mali AMR:
  `584e5ab88dea21ac281a079ac9f7f5cfa3eb1ce01b7fd52ceb9b53cb5c1d113b`.

Full host tests, actual collector existing-data refusal, native ABI/archive
checks and production-helper sanitizers pass. The injector's real executable
is additionally tested under host ASan/UBSan against ordinary files, non-input
character devices, absent paths and invalid arguments without writing them.
It uses the repository's host-CC/non-PIE sanitizer convention; Clang18 lacks
host sanitizer archives here, and PIE sanitizer startup was not reliable.
The collector passes `--ime-home-key` only with the explicit two-round global
Home test; this does not change ordinary Home or other firmware's key mapping.

## Cleanup

`ime-home-physical-cleanup-20261016.json` independently verifies all owned
browser children, modules, plane75 framebuffer, forwarding, IPC and test
installation are gone before normal recovery. Stock MiniApp and kernel taint
zero are verified afterward. The stage-prune receipt checks twelve copied
asset/library trees against retained sealed AMRs before removing 1596499330
logical bytes, with zero mismatches. Source, SDK, runtimes, failed/passing
receipts and archives are retained; no WPE/user data is removed.

## Remaining Requirement And Lessons

Physical Home acceptance does **not** resolve the separate programmatic
app-switch leak, hidden-editor stale UUID or external close ACK on this firmware.
Do not relabel failed app-start trials as physical Home passes, or use a generic
top-app mismatch/shorter timeout to stop a legitimate slow IME return. Do not
inject framework key code 102 assuming it has Linux KEY_HOME semantics; key
namespaces differ. Do not clear user data, close unrelated apps or reboot
between acceptance rounds to hide editor retention.

Current scope is first-SKU/global/native geometry. Other SKU/textarea,
composition/range/caret, mutated incremental Cancel, all-direction active-IME
Home and current performance remain separate gates. WPE stays default and its
data are untouched; the full adaptation/public-release objectives stay active.
