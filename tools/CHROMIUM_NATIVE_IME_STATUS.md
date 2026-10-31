# Chromium Native Keyboard Adaptation

## Scope

This is one stage of the full Chromium migration, not acceptance of the final
browser or app `8001779591038450`. WPE and its user data remain unchanged.

The independent Views window now owns `NativeKeyboard`. It observes the
widget's native InputMethod and uses the focused `TextInputClient`, including
Chromium's active RenderWidget routing for cross-site iframes. No injected
JavaScript discovers fields or assigns their values.

## Implementation

- A completed non-synthetic physical touch/mouse tap grants one bounded activation. Focus and
  surrounding-text updates settle before opening; autofocus alone cannot open
  the keyboard. A completed activation cannot reopen the same session.
- Integrated windows use the MiniApp host session ID; standalone windows have
  their own UUID. Each request has a unique UUID. Client weak
  pointers, focused-frame identity, navigation and node-focus notifications
  invalidate stale targets. Old asynchronous IO replies cannot alter a new ID.
- `--pen-workdir` points to the supervisor's private work directory. A sequenced
  blocking worker owns all request/response/completion IO. The UI thread does
  not poll or fsync files. Polling exists only while a keyboard request is active.
- `requests/current.json` and `status/<id>.json` are atomically published with
  fsync and private permissions. Responses are renamed to consumer-owned names
  before reading, so concurrent atomic `.update` replacement is not lost by a
  read-then-unlink race. Links, FIFOs, public directories and oversized bodies
  fail closed. A foreign live request is never replaced.
- Complete text updates select the native text range and insert through native
  IME operations. Empty text uses native selection deletion. Only one edit is
  being verified; newer updates coalesce, and explicit terminal text wins over
  the last incremental value even with sequence zero or empty content.
- Chromium's surrounding text must match for at least 50ms before an edit is
  acknowledged. Failure reports a failed completion, not false confirmation.
  The address field navigates only after a confirmed native edit.
- Requests use `maxlength=-1`; actual HTML/native controls enforce constraints.
  There is no guessed eight-character OTP limit. Protocol bodies remain bounded
  (64KiB UTF-8 text, 128KiB file; readable surrounding text up to 32768 UTF-16
  units). Logs contain IDs, reasons and lengths, not entered text.

## Build And Evidence

2026-10-14, the connected aarch64 X7, `960x266`, direction 270:

- `npm test` passed, including production queue/mailbox ASan/UBSan tests.
- The independent ARM64 target built with six jobs and the production dependency
  gate passed (no Content Shell/web-test/test-support linkage).
- Private runtime:
  `/srv/wpe-build/chromium-pen/runtimes/pen-m150-50590bcd18ec-08906928`.
  Stripped engine SHA256:
  `76c9b38f9da151b2b2b3941c522abf49d8085381cf77f88be1818285e21a954a`.
  Runtime validation passed for 82 ELF files, ARM64 ABI and static closure.
- `logs/native-ime-20261014-c`: physical evdev focus opened HaasUI's global
  keyboard; physical Q and confirm changed `123456` to `123456q` in Chromium.
  The page received a trusted input event and native verification completed.
- `logs/native-ime-iframe-protocol-20261014-b`: two local HTTP origins plus
  `--site-per-process`; CDP verified an actual OOPIF target. Test-written complete
  protocol states applied Chinese text, deleted to empty, then committed Chinese
  text in that frame. All generated input events were trusted. CDP only read
  values; it never assigned DOM text. This proves native routing/serialization,
  **not** physical Chinese IME composition or textarea-backend acceptance.
- MiniApp stayed running. The diagnostic app was uninstalled, owned child
  processes stopped, the overlay released and forwards/fixture server removed.
  CPU trials did not load GPU modules or spend cloud-game time.

Raw evidence is private under `/srv/wpe-build/chromium-pen/logs`; do not commit it.

## Historical Diagnostic Gates

The later reply-session repair and real native-control matrix are recorded in
`CHROMIUM_IME_CONTROL_AND_SESSION_STATUS.md`; the limitations below describe the
older diagnostic artifacts, not an absence of the new session validation.

The following findings describe the original October 14 diagnostic package,
not the latest integrated host. Later natural 20-cycle evidence is in
`CHROMIUM_IME_EXTERNAL_CLOSE_STATUS.md`; actual cross-site Chinese composition
and empty deletion are in `CHROMIUM_NATIVE_IME_HOST_MATRIX.md`. External IME
dismissal and the other unaccepted paths remain explicitly open.

- Repeated global backend sessions after an aborted diagnostic page showed a
  stale framework UUID. The bridge ignored it correctly, but confirmation did
  not reach the current request. A fresh framework session passed. Root cause
  and repeated cancel/reopen behavior remain to be isolated; reboot is not the
  production fix. Trial a also had a collector key-name error, now fixed.
- The firmware's adbd does not support reverse forwarding. Cross-site tests
  used an explicit LAN-bound, fixture-only server (`--fixture-host`); no private
  files were served. The server stopped at test completion.
- Actual textarea incremental IME, Chinese composition, selection preservation,
  passwords, contenteditable, Shadow DOM, controlled-component rollback,
  address navigation/cancel and repeated sessions still need device coverage.
- Request IDs are unique and session-tagged. Existing MiniApp/JSAPI response
  compatibility still scopes by ID; explicit session validation on both ends
  belongs to the final host protocol integration.
- Native keyboard GPU/four-direction/second-SKU coverage, full UI/data migration,
  low-cost visibility arbitration and final supervisor/AMR remain unfinished.
- Development no-sandbox and disputed private media dependencies are unchanged;
  this runtime is not approved for public delivery.

Continue the active full-adaptation goal through these gates and the complete
browser UI, rather than treating this diagnostic stage as completion.
