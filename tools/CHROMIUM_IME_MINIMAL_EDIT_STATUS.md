# Native IME Minimal Text Edits

## Reproduced Failure

`native-ime-rich-baseline-20261015-a` uses the retained 37e112d52738 engine
with a local contenteditable field containing a `strong` node and plain text.
Actual evdev taps open the system global keyboard, append Q and confirm.
Native text equality succeeds, but the unchanged `strong` node disappears.
The runner fails `Native edit destroyed unchanged rich-text markup`; it is not
accepted. Password and multiline controls preceding that failure pass. Cleanup
restores the stock MiniApp with no browser child, owned module or kernel taint.

The old NativeKeyboard selected the entire accessible text range for every
complete-text update. That was correct for plain value equality but destructive
for rich-text structure, and unnecessarily replaced unchanged surrounding text.

## Repair

`pen_keyboard_edit.h` computes a common prefix/suffix and returns only the
changed UTF-16 selection and replacement. Both boundaries expand when necessary
to avoid splitting a surrogate pair. NativeKeyboard applies that plan through
TextInputClient selection, InsertText or ExtendSelectionAndDelete. It still
verifies the final complete native value before acknowledging success.

No JS field discovery/value setter, new keyboard backend, DOM rewrite or
protocol change is introduced. Session, focus/frame ownership, reply sequence,
timeout and terminal validation remain in force. The helper is part of the
explicit production overlay, not a second implementation maintained in patches.

ASan/UBSan executes the production helper for append, middle replacement,
deletion, empty/no-op, Chinese, newline and shared-high/shared-low surrogate
cases, plus 5000 deterministic generated valid UTF-16 pairs. Each plan must
reconstruct the requested full text and never select half a surrogate pair.

## Fixed Device Evidence

`native-ime-rich-fixed-20261015-a`, ARM64 first SKU, native 960x266, CPU-clean
runtime and actual global system keyboard:

- Four natural confirms and four natural cancels: password with an existing
  interior selection, multiline textarea, formatted contenteditable and a
  closed ShadowRoot input. Only fixed synthetic strings are used.
- Rich-text append retains the original `strong` node. A ninth physical
  activation backspaces the appended character and confirms; the original text
  and node remain, with trusted native input-event count advancing from 1 to 2.
- Cancel leaves text, native input count and rich markup unchanged. Each
  physical activation opens exactly one request, returns foreground permission
  and leaves no current request. The multiline append now emits one trusted
  input event, not the baseline's full-replacement sequence of three.
- Foreign-session update/cancel and a sessionless confirm are consumed without
  changing the active request or page. Accepted confirms/cancels come from the
  actual keyboard, not an artificial terminal response peer.
- Ready 0.864s, orderly Home cleanup 0.752s; these are functional observations,
  not comparative latency results. Host PID/birth 1839/1309 remains running;
  plane, test app, browser children, forwards and fixture server are released.
  No GPU modules load and taint remains zero.

## Build And Boundaries

Local six-job/one-link incremental build, 18-patch replay, explicit overlay and
11020-target production dependency gate pass. No Content Shell/web_test/test
support enters Pen Browser. Full `npm test`, native sanitizers, 75 AArch64 ELF
ABI/closure, archive hashes and native-launcher rejection checks pass.

- Runtime: `pen-cpu-m150-54b5833e22ff-ba0caed1`.
- Unstripped engine SHA256:
  `54b5833e22ff9e6fb6c3cc48844e0c44a93b54aa96816204ffc67b7daa4b2013`.
- Stripped engine SHA256:
  `85214462088ba03cdfd53eb4898e33c1b9e340fa20d1a68f46700d75669dfe6b`.
- AMR `miniapp-v51u5pus/8001779591038450.1_0_0.amr`, SHA256
  `2b7f9df9d2c1b7c4d83f12c97d3bc57baabcb0172dbc306722738295b5d9dcd0`.
- Fixture SHA256:
  `7de5efeebe4a8fd3648f96c91262d0c721e232b0077d311ea0bb43398cfd8fa6`.

Artifacts and raw receipts remain private under `/srv/wpe-build/chromium-pen`.
WPE 8449 and user data are unchanged. Native startup still uses ELF helpers and
supervisor, not run.sh. This scope does not accept arbitrary system-IME caret or
composition transfer, textarea-capable firmware, maximum-length handling,
controlled-editor rerenders, GPU/portrait IME or another SKU. Firmware external
close remains a separate unresolved gate. Full adaptation remains active.
