# ADB Status Validation And X7 Codec Retest

2026-10-19. This batch changes diagnostic orchestration, not the browser engine,
AMR, firmware or GPU driver. The returned X7 is the explicitly selected device
ending `0794`; the simultaneously connected MI6 phone was not tested.

## Failure And Fix

This X7's legacy ADB transport reports host exit status zero for remote `false`,
`exit 37` and a missing `/dev/mali0`. A successful `subprocess.check_output()` is
therefore not evidence that a prerequisite or device operation succeeded.

`chromium/tests/remote_shell.py` runs a finite command in a child shell, then
requires exactly one fresh random completion marker at the end of the response.
It verifies the remote status separately from transport status. Missing,
truncated, duplicated, malformed or trailing receipts fail closed. Transport
errors/timeouts are not retried, even if captured output contains a receipt.
Default exception messages redact command and output bodies. Empty successful
text is valid; NUL-separated device-tree properties remain readable.

A later real `ps` query exposed a framing collision: it echoed the wrapper's
own argv, including the complete receipt token. The wrapper now formats the
nonce from two separate arguments, so argv cannot contain a complete marker.
A real-shell parent-process-list regression preserves strict duplicate-receipt
rejection without rejecting that valid diagnostic. The historical codec receipt
remains tied to its original runner; this change does not relabel it.

The eight converted collectors are `miniapp_session_trial`,
`miniapp_rotation_trial`, `ordinary_package_trial`, `ordinary_lifecycle_trial`,
`ordinary_y07_ui_trial`, `second_sku_platform_trial`, `cooperative_trial` and
`native_mpp_codec_trial`. Their raw ADB helpers must not strip response whitespace
before framing validation. Explicit optional commands retain their own `|| true`
semantics. Encoder-session admission now requires a readable driver table;
missing or denied state is not interpreted as an idle encoder.

This is a finite text-RPC helper, not a binary transfer or asynchronous process
launcher. Existing streaming READY/owner/birth-identity protocols are unchanged.
Historical standalone collectors are not all converted; do not assume their
host exit codes prove remote success. Compound scripts still need to check the
status of intermediate operations, not just their final command.

## Regression Coverage

`test_remote_shell.py` executes the real wrapper under `/bin/sh`, including
child exit/exec/signal/syntax failures with a successful outer transport. It
also tests corrupt receipts, privacy, timeout, quoting and text boundaries.
Actual collector `shell()` functions are exercised for success, remote failure
and missing completion. Existing orchestration fixtures decode the wrapper
without contacting devices. Package and rotation tests additionally prove that
plausible architecture output with a nonzero remote status cannot reach install.

Full `npm test` passed, including the repository's existing native ASan/UBSan,
runtime and patch-series gates. The final log is
`logs/adb-status-npm-final-20261019.log` under the artifact root below; SHA256
`6cf75c3f28658d7b7e8d924b36b99512dff594f5cef24872c6d0e08266c9c99c`.
`npm run check` exited zero with its existing optional global `cnpm`
recommendation and Node deprecation warnings. The rebuilt two-ELF diagnostic
passed AArch64, GLIBC<=2.36/GLIBCXX<=3.4.29 and dependency-closure validation.
No new Chromium engine or MiniApp AMR build is claimed.

## Fresh X7 Native MPP Evidence

The sealed probe was rebuilt against the matching pinned official MPP library,
then run in a unique temporary device directory with synthetic frames only.
No camera, microphone, paid game, browser session or user site data was used.

| Path | Result |
| --- | --- |
| H.264 encode/decode | 12 encoded and 12 decoded frames, EOS and pixel markers verified |
| H.265 Main8 decode | 12 decoded frames, EOS and pixel markers verified |
| H.265 encode | Rejected at encoder initialization; unsupported by this pinned RK3562 capability table, not an encoder pass |
| Production H.264 encoder | 72 encoded/decoded frames, two cycles, two rate changes and ten keyframes |

The native receipt explicitly records `browser_accepted=false`. This does not
certify Chromium media APIs, sustained performance, Mali rendering or a second
SKU. The existing taint value remained `4096`; it was not zero before the test.
MiniApp/CaptureFrame/rkaiq process births were unchanged, encoder sessions
returned to empty, no owned process remained and the temporary bundle was
removed (`restored=true`). No modules were loaded or unloaded.

Artifacts under `/srv/wpe-build/chromium-pen/`:

- Probe: `build/mpp-codec-probe-590df4fc15f9bb7b`.
- Receipt: `diagnostics/adb-status-codecs-meb-20261019/receipt.json`.
- Receipt SHA256: `793710864a3d91452f4268f49c1249591d2a1b4d70c516f442dc3b093a7191f2`.
- Probe manifest SHA256: `e886f411b551b2b0a5b3ef0a83e78ae16121c208ac7e4e0e8257890d3d858edb`.

The stock X7 has no `/dev/mali0` and lacks the new managed OPP symbols. The G17
source candidate cannot be force-loaded into it. Matched kernel/config/DT,
module integration, browser validation, full IME and release-license/sandbox
gates remain open. WPE and its installed package remain unchanged.
