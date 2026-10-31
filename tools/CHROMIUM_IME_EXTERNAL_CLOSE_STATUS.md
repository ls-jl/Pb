# Chromium External IME Completion Investigation

## Current Finding

Natural global-keyboard confirmation on the first ARM64 SKU has successful GPU
evidence. External native completion is a different path: a request can be
applied/verified and acknowledged while the system input app remains foreground.
MiniApp correctly keeps browser input disabled. Do not force `input-enabled=1`
or navigate the hidden frame merely to make a test pass.

The latest `native-external-close-20261015-a` receipt remains **failed**. Its
native terminal peer sets the Home editor through TextInputClient, native logs
record confirmation, but the host input permission is still zero after ten
seconds. GPU groups/modules and the isolated test app/forward were cleaned up;
MiniApp remained running. Normal reboot restores clean kernel taint after the
unsigned browser-owned modules have been unloaded.

## Changes And Real Coverage

- `KeyboardSession.close()` now uses the same deferred close path as natural
  finish/cancel instead of synchronously calling the native method. One UUID is
  closed at most once. `unmount()` immediately flushes pending closes and cancels
  their timers, retaining deterministic destruction cleanup.
- A failing production-JS fixture demonstrated the old synchronous external
  close. New tests cover deferred close, duplicate calls, immediate destruction
  and the absence of a delayed duplicate after destruction.
- Chromium completion consumption validates both current host session and the
  active request's session before ACK/reset. Missing/foreign sessions remain
  unacknowledged and cannot close the current keyboard. WPE's existing response
  compatibility remains unchanged. Logs of rejected session tuples are deduped.
- `npm test` passes, including real JS controllers and native ASan/UBSan modules.

The deferred close change does **not** cure the observed firmware foreground
problem. The external-close archive has the deferred-close change; the
subsequently added completion-session filter was not in that archive. A later
natural-terminal archive contains both changes, but does not test the failing
external-close path. Do not combine these evidence scopes.

## Twenty Natural-Terminal Cycles

`native-ime-cycles-20261015-a/receipt.json` records twenty alternating physical
cancel/confirm cycles in one CPU/global-backend session on the first ARM64 SKU:

- Ten cancels leave the existing web text unchanged; ten Q/confirm operations
  append exactly one character each through native TextInputClient.
- Each physical activation opens one request. All twenty terminals return host
  input permission; no `requests/current.json` remains after each cycle.
- Supervisor PID/birth and host session remain unchanged. MiniApp PID/birth
  remain 1817/1317, running and unpaused. Presentation takes 0.856s and Home
  cleanup takes 0.510s; these are functional samples, not performance acceptance.
- Test app, browser children, owned plane and forward are cleaned up. Kernel
  taint remains zero, and no browser GPU modules were loaded. The HTTP fixture
  server has been stopped.

Archive: `miniapp-d1k8peh8/8001779591038450.1_0_0.amr` under the private package
root, SHA256 `b29353bfdfe1b64ab0400740a61de621be2cb4d23094b542d676bdfda258904a`.
Runtime: `pen-m150-9d4c0a0fa447-516d22f4`. No `run.sh` is packaged or called.

The collector now preserves completed-cycle evidence even if a later cycle
fails and uses `device.tp`, not a guessed evdev path. This test covers natural
global terminals and ASCII only: it does not accept external dismissal,
textarea firmware, Chinese, empty-text editing, selection, OOPIF or FD/memory
leak stability.

## Evidence And Constraints

Evidence: `/srv/wpe-build/chromium-pen/logs/native-external-close-20261015-a`.
Test package: `/srv/wpe-build/chromium-pen/packages/miniapp-yugzzbrg/8001779591038450.1_0_0.amr`.
Runtime: `pen-m150-9d4c0a0fa447-516d22f4`.

The current API notes declare `global.closeTextEdit(uuid)` returning void; they
do not provide a dismissal ACK. Firmware input-app strings expose separate
close/return-button handlers, but those strings are not an API contract or proof
of a supported remote dismissal operation. No input-app bytecode, launcher guard
or system settings were modified; no private IM_PANEL protocol was reinstated.

The full adaptation remains active. Next evidence must separate actual keyboard
cancel, superseded focus/navigation, timeout and host teardown, retain relevant
framework/keyboard state before cleanup, and verify foreground return rather than
equating a void native close call with success. Complete OOPIF/Chinese/empty/
selection/textarea/repeated-session and second-SKU coverage is still required.

The subsequent `CHROMIUM_NATIVE_IME_HOST_MATRIX.md` proves physical Chinese
candidate selection, cancel/confirm and deletion to empty in a real OOPIF on the
CPU/global first-SKU host. That result does not cure external dismissal or
accept textarea, selection, timeout, portrait/GPU combinations or a second SKU.

## Isolated Firmware API Controls, 2026-10-15

The failure now reproduces without Chromium, Weston, browser JSAPI, hole,
completion files or browser lifecycle code. A roughly 24KB diagnostic-only
8450 AMR opens one owned global keyboard from a physical click. It attempts the
UUID close at 2s and records real onHide/onShow plus the top/previous app IDs.
An optional second call happens at 3s; settled state is recorded at 5s.

| Receipt Under Private Log Root | Calls | Returned Before Cleanup |
| --- | --- | --- |
| `ime-close-uuid-20261015-b` | `closeTextEdit(uuid)` | No |
| `ime-close-app-20261015-a` | UUID close, then `closeIMApp()` | No |
| `ime-close-quoted-20261015-a` | `closeTextEdit(JSON.stringify(uuid))` | No |

All three retain the actual input-app screen after the attempted close. The
page remains hidden; settled top app is `8001666679481944` and previous app is
the owned 8450 probe. Screenshots show the English keyboard still present. A
physical Cancel returns the probe and produces its natural terminal/onShow.
No touch permission is forced and no other app is closed to mask the failure.

The initial `ime-close-uuid-20261015-a` runner incorrectly reported a missing
mount because firmware truncated its long JSON console line. The page did mount;
this is a diagnostic parser failure, not an API result. Subsequent probe records
are short, independently parseable lifecycle and metadata lines. Immediate
onShow metadata can still report the previous top app: these getters alone are
not sufficient foreground/ownership authority at a lifecycle transition.

Read-only inspection of the device's core export library confirms distinct
entry points: `JSGlobalProxy::closeTextEdit` consumes a string and emits a
string-valued signal; `closeIMApp` takes no argument and emits a separate signal.
Symbol/export presence is not proof that the installed input app handles either
signal. No receiver route or supported dismissal ACK has been established, so
no unscoped closeIMApp fallback or quoted-UUID workaround was added to production.
This isolates a framework/input-app compatibility boundary; it does not prove
the same failure on another firmware or justify modifying framework binaries.

Core export SHA256:
`88ed844a911d7c0b318808fb6109fd8159563ebfba36978ecab678167c572535`.
The binary copies stay under the private diagnostics root, not Git/runtime.

Diagnostic packages under `/srv/wpe-build/chromium-pen/packages`:

- `ime-close-s_8ur_kd`: UUID control, AMR SHA256
  `09b7d46e14979298de6af58c443e5959051c52629bb552cacd396e576f2c50ce`.
- `ime-close-f7epxz_t`: app-close control, SHA256
  `5e25af4efc1a0339f4ced96ae98933e15cf59f8c4d75c31995e80e1df59df7d3`.
- `ime-close-zkso38aa`: quoted-UUID control, SHA256
  `75a285217a044c9d8e1a33eba7922beea1496c6b5eddd1f978c4a018d186b9f8`.

Reproduce only on the verified first SKU with no occupied 8450 package/data:

```sh
python3 chromium/tests/build_keyboard_close_probe.py --mode uuid
python3 chromium/tests/keyboard_close_probe_trial.py --serial <ARM64-serial> \
  --archive <printed-AMR> --output <fresh-private-directory>
```

`app` and `quoted` are explicit diagnostic modes, not production backend choices.
The runner checks archive hash, architecture, exact screen/touch configuration,
package/data ownership and host PID/birth. Each test exits to Home, uninstalls
only its own package and removes its transfer directory. Stock MiniApp remains
PID1831/birth1310, unpaused; no browser processes, modules or forwards are used.
Node tests execute the actual Vue probe script, covering call order, ownership
replacement, natural terminal, visibility and destruction. The actual preflight
is tested against occupied data, ARMv7 and reused lifecycle tags; all reject
before device mutation. A return must follow the latest Open, not merely reuse
the page's initial onShow. The quoted trial retains the post-rescue natural
terminal and onShow; a stronger UUID repeat is in `ime-close-uuid-20261015-c`.
No later run may reuse an archive tag already in the observed log window.

External dismissal is still unaccepted. A supported receiver/ACK or corrected
framework API remains necessary; repeating the same failed close calls is not
the next repair. Other browser adaptation work can proceed independently.
