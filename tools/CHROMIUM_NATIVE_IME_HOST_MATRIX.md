# Integrated Native IME: Cross-Site Physical Input

## Accepted Scope

2026-10-15, first ARM64 SKU only: `MEB0400008900794`, panel `960x266`, direction
270, CPU renderer and the actual HaasUI global backend. The installed test app
uses `posix_spawn`, `browser-spawn` and `browser-supervisor`, not `run.sh` or a
diagnostic MiniApp broker. WPE app/data are unchanged.

Receipt `native-ime-oopif-20261015-d/receipt.json` proves:

- The parent and child have different sites. Read-only `Target.getTargets`
  identifies a real isolated iframe target, not just a different-origin frame.
- A physical input-field tap reads the child's complete Chinese initial text
  into the native keyboard request. One activation opens one request.
- Physical cancel retains the child's two-character text. Q/confirm appends one
  character. Three physical backspaces followed by confirm delete to empty;
  no old text returns.
- A new request from empty text receives physical `nihao` keystrokes. Retained
  screenshots show the Chinese candidate `你好`, its selection using Space, and
  the confirmed text. The child receives trusted input events and native
  TextInputClient verification confirms two UTF-16 units.
- All four requests return foreground input permission. MiniApp PID/birth
  stay 1817/1317 and the supervisor/session remain intact until Home cleanup.
  Presentation is 0.962s and cleanup 0.555s: functional samples, not performance
  matrix acceptance.

No CDP DOM mutation, fabricated keyboard response, JS value setter, firmware
patch, forced foreground gate, GPU module or cloud-game session was used.

## Artifacts And Reproduction

Private evidence root: `/srv/wpe-build/chromium-pen/logs`.
Package: `miniapp-72ls7lm3/8001779591038450.1_0_0.amr` under the private package
root. SHA256 `b9413c0fa44f022e4d76ee3684bd911f5060d64a9c88a62a7ed19fdde26d2c80`.
Runtime: `pen-m150-9d4c0a0fa447-516d22f4`.

Serve only `chromium/tests/fixtures` from a bounded local HTTP server. The parent
uses the explicit LAN IP, and its child uses that IP's `nip.io` hostname; DNS
must resolve it to the same local server. The fixture refuses non-IPv4 parents
and accepts messages only from the expected frame and origin. No device hosts
file or resolver settings are changed. The package fixture URL is
`http://192.168.100.110:49153/input-seat.html?iframe=1` on this host.

```sh
/srv/wpe-build/chromium-build/venv/bin/python chromium/tests/miniapp_session_trial.py \
  --serial MEB0400008900794 \
  --archive /srv/wpe-build/chromium-pen/packages/miniapp-72ls7lm3/8001779591038450.1_0_0.amr \
  --output /srv/wpe-build/chromium-pen/logs/<fresh-output-directory> \
  --touch-actions --keyboard-cycles 2 --iframe-actions \
  --keyboard-delete --keyboard-chinese --rounds 1
```

The raw key coordinates are specific to this verified SKU's system keyboard;
the test refuses other screen configurations. Production input still uses the
configured touch device and shared display resolver. Fixtures remain outside
the AMR. After the trial, browser/compositor/supervisor, owned plane, test app,
temporary transfer directory and forward were removed; MiniApp remained running,
the server was stopped, kernel taint was zero and no owned modules remained.

## Failures Kept Separately

- Trial `-a` stopped before keyboard work because parent-only touch counters
  cannot observe contacts inside an iframe. The collector separates these
  tests now. This is not accepted multitouch evidence for that trial.
- Trial `-b` passed cancel, append and empty deletion, but did not test pinyin.
- Trial `-c` entered English candidate mode after a redundant language-button
  tap and submitted literal `nihao`. Its Chinese assertion failed; cleanup
  passed. Trial `-d` captures the initial mode and does not toggle it first.
- `npm test`, native ASan/UBSan, Python syntax and diff checks pass. Existing
  native engine/runtime/ABI checks are reused, not a new engine build claim.

## Still Unaccepted

Later password, multiline, contenteditable, closed ShadowRoot and reply-session
work is tracked in `CHROMIUM_IME_CONTROL_AND_SESSION_STATUS.md`. It has its own
artifact/evidence scope and does not retroactively extend the OOPIF trial above.

Textarea realtime/composition, selection preservation, password handling,
contenteditable, Shadow DOM, controlled-component behavior, focus/navigation
supersession, all IME timeout paths, GPU/portrait combinations and the second SKU
remain separate gates. Global submits only on final confirmation; this result
does not claim realtime global text updates. External terminal dismissal still
fails as recorded in `CHROMIUM_IME_EXTERNAL_CLOSE_STATUS.md`. Full adaptation,
performance, license and public-release gates remain open.
