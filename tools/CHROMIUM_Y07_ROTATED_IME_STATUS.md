# Y07 Four-Direction Chinese And OOPIF Input

## Identity And Scope

2026-10-17, Y07 `7G12000010905426` only. MiniApp keeps its native `568x1210`,
direction-180 configuration. Browser rotation uses the existing menu, exit 72,
frame resolver and native supervisor; this batch changes diagnostic code, not
the engine, frontend, drivers, coordinate mapping or native IME implementation.
The other connected device `MEB0400008900794` is not a test target.

Engine SHA256 remains
`9996b05a161cd693f3f9b41d50336834f0f258d4f12326991c7fef89e7dda0d1`;
JSAPI remains
`a0e243d31a82775bc27dcf72843face8cb2296b6dd33f8a6151291a6aa54dcd4`.

| Variant | Package | AMR SHA256 |
| --- | --- | --- |
| CPU | `miniapp-an_ffshk` | `21c660564800b4815e6aa3829bb7b2c8598b433c3e01203eef6f45470e60192f` |
| Private Mali | `miniapp-iw1ptyvk` | `741b57a2dae66631f493d17cf8675cbaa0a947d47a38e43ed497d811574bec14` |

Both are explicit auto-keyboard/capture/CDP diagnostics with a 600-second bound
and real device-loopback fixtures, not ordinary packages or public-release
acceptance. No WPE data, remote site or paid game is used.

## One Combined Input Matrix

`--y07-ime-actions` is separate from the first-SKU/global-keyboard collector.
It requires Y07's measured display/touch configuration and public keyboard
reference, refusing other SKUs before install/input. The shared Chinese-key
driver also serves Profile-name tests, removing duplicate language-toggle,
layout-check and restoration code without changing its request-ownership guard.

Before input in each direction, physical corner taps, failed-pair multitouch
replay and retained DRM marker/circle checks validate page geometry. The test
then navigates to the explicit cross-site iframe variant. A real `type=iframe`
target at `localhost` and unchanged parent at `127.0.0.1` are both required.
CDP only reads/navigates; it never writes successful text or edits DOM controls.

Each direction performs three physically activated native sessions:

1. An actual focused child URL input starts at `abc`. Native request text,
   HTML/native maxlength 32 and collapsed UTF-16 caret must match the child.
   Physical pinyin/candidate keys produce trusted incremental `abc中`; the
   public keyboard controls are restored to English before owned Done.
2. Reopen that child and physically backspace to empty. Every deletion must
   decrease the real value and increase its trusted input count; Done must
   preserve the empty value rather than restore prior text.
3. Reopen empty, type and commit the English candidate `q`, then use owned
   Dismiss. The current contract keeps already-applied preview text `q`; it
   does not promise cancellation rolls back incremental edits.

Every terminal needs native completion, removed request, authoritative scene
clearance and returned input permission. Exactly three opens per direction,
no global backend and no parent-field edits are permitted. Afterward the helper
navigates back to the original fixture before the next rotation. System keys
always use fixed framework coordinates, never the browser's current rotation.

## Actual Results

CPU `y07-rotated-ime-cpu-20261017-b` and Mali
`y07-rotated-ime-gpu-20261017-a` both pass all twelve editor sessions each:
eight confirmations and four cancellations per variant, twenty-four total.

| Mode | Panel | Web viewport | Absolute rotation | CPU ready | Mali ready |
| --- | --- | --- | --- | --- | --- |
| native | 568x1210 | 568x1130 | 180 | 1.506s | 2.289s |
| rotate90 | 1210x568 | 1210x524 | 270 | 1.047s | 2.328s |
| rotate180 | 568x1210 | 568x1130 | 0 | 1.560s | 2.911s |
| rotate270 | 1210x568 | 1210x524 | 90 | 1.859s | 3.212s |

These are functional observations, not matched startup/performance results.
Mali additionally requires enabled GPU composition, progressing shader frames
and scoped actual mappings in every direction: Mali only in GPU/Weston, not
Browser, Renderer, Zygote or utility services. Retained circles remain 98x98
in the Mali samples. These pixel checks do not prove all physical scanout,
arbitrary rich-editor rendering or heavy-page pacing.

CPU receipt SHA256:
`c453f7524386e948fcea09ada0e4b3c2275e53151762735a5073757f545cc4ac`.
Mali receipt SHA256:
`1ee04a44d1397ca9e9666a82c9b0595e997bfe998eafcdb6ae01994b84c2084d`.
Receipts bind actual actor/helper/fixture inputs and the new archive contents.
The earlier CPU `-a` failure is retained: a letter was still an uncommitted
system-keyboard candidate. The successful run uses its real public Space
commit, not injected text or an artificially accepted timeout.

## Validation And Cleanup

Both successful paths return through the real menu to native, then registered
system Home. No TERM fallback precedes acceptance; the final session records
`host_stop/code=143/shutdown=orderly` and completed storage callbacks. This is
not Y07's short hardware-Home-key behavior, which can open the camera.

`y07-rotated-ime-cleanup-20261017.json` verifies successful and failed runs:
all owned processes, fixture, session IPC, forwarding, test app and plane are
released; MiniApp `3037/birth2040343` remains sole DRM master, crash count 1,
taint 0, volume 134/134 and amplifier 0. The landscape device remains at
`1804/birth1289`, counter 1/taint 0, with read-only checks only.

The ARM64 touch and read-only primary helpers reproduce byte-for-byte from
the recorded source/flags for both successful trials, with ABI checks, in
`y07-rotated-ime-probe-rebuild-20261017`. Full frozen-source `npm test` passes,
including actual-controller refusal tests and existing native ASan/UBSan.
`npm run check` returns 0 with the existing global-cnpm recommendation. No
fully sanitized Chromium build is claimed.

This closes the bounded Y07 four-direction Chinese/OOPIF/collapsed-caret and
owned-terminal matrix. Natural system Confirm, noncollapsed selection and
composition metadata remain unaccepted without a public framework interface;
no private IM_PANEL protocol is used. Wider rotated control types, address
editing, sustained/performance, ordinary-package parity and full browser
acceptance remain separate gates. WPE stays the default and the goal stays open.
