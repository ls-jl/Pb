# Y07 Stale Keyboard Replies And Active-Editor Home

## Identity And Boundaries

Engine `9996b05a161c...`, JSAPI `a0e243d31a82...`, frontend, drivers and native
keyboard implementation remain unchanged. This batch verifies existing native
guards rather than adding model-name exceptions or weakening session ownership.
Only fresh app8450 data and bounded device-loopback fixtures are used. WPE,
user Cookie/Profiles, system settings and stock GPU modules are not modified.

All packages are explicit capture/CDP diagnostics with a 120-second deadline,
auto keyboard and configured touch; they are not ordinary-package input or
public/no-sandbox security acceptance. No new engine build is necessary.
Read-only MiniApp primary snapshots and retained browser-plane leases remain
separate; neither permits writing a scanning framebuffer or firmware capture.

## Stale File Protocol Faults

`--textarea-stale-responses` requires real focus and an already verified physical
backspace in the **current** request. `native_ime_stale_checks.py` then atomically
publishes five deliberate faults into this test's private mailbox:

1. Completed previous request ID, same session, high-sequence update.
2. Current request ID, foreign session, high-sequence update.
3. Current request ID, foreign session, confirmation.
4. Current request ID, foreign session, cancellation.
5. Current request/session, duplicate of the actual verified increment sequence.

The high sequence is 1073741824, within the native JSON integer range. The
canary text is synthetic fixture text, not user input. The completed-ID file
must stay unclaimed; only this probe's file is removed afterward. The other
four must actually be consumed, and native session-rejection logging is required.
After every fault, request ID/session, input ownership, value, input count and
caret must remain unchanged; the iframe parent stays untouched. Real subsequent
backspaces and Done must still work, proving the foreign high sequence did not
poison the current watermark. No successful text is injected through this helper.

Both `y07-current-ime-stale-{cpu,gpu}-20261017-a` pass in a real cross-site OOPIF,
then finish real delete-to-empty and a fresh input/Dismiss. CPU receipt SHA256
is `818a2c68f96003a9fde202a0f05ab5fa76fc0346d575ad081c6701db4f44b747`;
Mali is `2e4c836a67421abde24fe11c130707a8ce68d84c113d40ce365705d26530c379`.
They reuse the diagnostic AMRs in [current IME status](CHROMIUM_Y07_CURRENT_IME_STATUS.md)
and pin their actor/helper source at `cec2ca6`.

Host tests execute the actual probe's ownership/sequence planning and refusal
oracle, including a visible mutation before any publication. They do not stand
in for hardware. This is **file-protocol isolation**, not an injected late UI
callback, stale system UUID, focus-destruction race or proof for every site.

## Home With A Real Editor Still Open

The plain-field diagnostic packages are:

| Variant | Package | AMR SHA256 |
| --- | --- | --- |
| CPU | `miniapp-ueucaqn0` | `485b665d2ffbff6881c6c37dde968b3707de6486eb24c1bda4e17ac10e69c5bf` |
| Private Mali | `miniapp-9w8bfsry` | `f5ea0f4bcd063c79b0a1779b0dc0e075d930c70aa091e4d0d4c4c3bcd93eed1c` |

After the same fault/real-input sequence, the actor opens a fourth actual editor
and starts the registered system Home app. It never injects the Y07 short Home
key, which opens camera. No Done/Dismiss or host TERM fallback precedes success.
The native receipt must match the current session, `host_stop/code=143`,
`shutdown=orderly` and completed database/storage callbacks. A diagnostic timeout,
forced kill, old receipt or merely absent PID fails the new Y07 receipt oracle.

Before cleanup's second Home call, read-only images are taken immediately after
native exit and after a **16-second passive wait**, beyond the 15-second keyboard
grace. The known keyboard controls must be absent, no browser may restart and the
session marker must remain unchanged. Actual image inspection must show system
Home rather than the browser launcher or keyboard; pixel inequality alone is not
treated as a system-window lifetime proof. `system_window_lifetime_accepted=false`
explicitly preserves that distinction.

CPU `y07-current-ime-home-cpu-20261017-c` and Mali
`y07-current-ime-home-gpu-20261017-a` both pass: native exit is about 1.92s and
1.93s respectively. All four before-cleanup images show stock Home without
keyboard; the 16-second checks find no late restart. Their collector/helper
inputs match the final source. Earlier CPU a/b observations remain intermediate,
not relabeled as this final actor.

Final Home receipt SHA256 values are CPU
`cc3917d594145596b7096f401acd5d5e07505f2c9fa9de938fd03f155ee7201c`
and Mali `a37022644d941fcb868d7ee7bb6f03217dea8828d61f0df060c136abcc641d51`.
These are bounded native-direction functional timings, not hardware-Home-key,
rotated IME, matched performance or all system-window/callback lifetime proof.

## Regression And Cleanup

Final frozen-source `npm test` passes, including native module ASan/UBSan and
the actual Home-receipt validator's timeout/foreign/duplicate/forced/missing-save
refusals (`y07-current-ime-stale-final-npm-20261017.log`). Existing first-SKU
Home helper source is unchanged. No full sanitized Chromium build is claimed.

`y07-current-ime-stale-final-cleanup-20261017.json` verifies all six final and
intermediate trials: session IPC absent, no owned native processes/modules or
forward, test app/temporary directories removed, original MiniApp/master/primary
preserved, overlay75 disabled, crash counter still one, taint zero and volume
134/134 with amplifier zero. WPE/default/user data remain untouched.

Eight generated assets/libs trees are removed after byte-for-byte validation
against these two retained receipt-verified Home AMRs: 1096933020 logical bytes,
zero mismatches (`y07-current-ime-stale-stage-prune-20261017.json`). Canonical
runtime, SDK, source, rollback AMRs, receipts and raw evidence are retained.

## Remaining Scope And Maintenance

Natural Y07 system Confirm, noncollapsed selection, composition metadata,
rotated/ordinary input and the wider performance/data matrix remain open. No
SDK was provided, so no private InputConnection or guessed event protocol is
introduced. Full browser adaptation is still active.

Keep the existing generic `native_ime_home_checks.py` and its first-SKU APIs
unchanged; the new receipt oracle lives in `native_y07_ime_home_checks.py`.
Check filename collisions before adding helpers. Freeze `scripts/check_repo.sh`
while it runs: editing a long-running shell script in place can splice its later
reads at obsolete byte offsets. An intermediate invalid runner result is retained;
only the final frozen-source full regression may count as passing.
