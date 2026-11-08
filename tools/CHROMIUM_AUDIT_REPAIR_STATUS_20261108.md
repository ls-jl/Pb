# Audit repair implementation: 2026-11-08

Follow-up: the user subsequently authorized tests and required parent-only
failure repair. See [test execution and fixes](CHROMIUM_AUDIT_REPAIR_TESTS_20261108.md)
for the current result. The no-test statements and pending markers below record
the original implementation batch, not the later authorized testing batch.

## User boundary

Three explicitly requested workers implement issues1/2/3 first. Only after all
three complete and receive parent static review may those same workers implement
issues4/5/6. Parent handles issue7 and integration. Current branch is `dev`;
`main` remains unchanged. No release/push/version bump is authorized.

**Do not run tests until the user asks.** This includes focused scripts, compiler
and syntax checks, sanitizers, full tests, builds, packaging, installation and
ADB/device trials. Regression code may be authored/read but is unexecuted.
Static source/diff/API inspection and Git source-inventory reconciliation are
not test acceptance. Never attach an older binary's results to these repairs.

## Initial Implementation Ledger

| Issue | Owner | Source state | Commit / boundary |
| --- | --- | --- | --- |
|1 Linux system pressure |Arendt |Implemented; parent static review complete |`69bf6a7`; tests/build/device pending |
|2 SPA persistence work |Hume |Implemented; parent static review complete |`afe1948`; tests/build/device pending |
|3 GBM fallback FD ownership |Aristotle |Implemented; parent static review complete |`583e53d`; tests/build/device pending |
|4 Keyboard activation target |Arendt |Implemented; parent static review complete |`56e88a9`, teardown guard `c5a72ee`; patch/build/device pending |
|5 Previous-run evidence and consented diagnostics |Hume + parent integration |Implemented; parent static review complete |`7b33a5a`; tests/build/network/device pending |
|6 Lifecycle fixture resolver |Aristotle |Implemented; parent static review complete |`ca90785`; fixture unexecuted |
|7 Inherited production source in Git |Parent |Snapshot reconciliation complete |See source-reconciliation record; no build claim |

## First-round review decisions

- Issue1 removes baseline's OS-pressure gate only. Balanced source compression
  and compiler policy are not promoted. Existing asynchronous sampler, monitor,
  hysteresis and notification behavior remain; explicit pressure off remains.
- Issue2 combines latest session state in a300ms non-sliding window with one
  full save in flight. Persistent save failure alone cannot create an endless
  retry timer. Actual push/traversal visits remain distinct; replacement updates
  merge and cannot recreate a cleared/pruned database row. Final shutdown still
  owns an explicit final save. True rapid pushes can still generate history IO.
- Issue3 reserves a linked ownership record before obtaining vendor resources,
  serializes first fallback acquisition and resolves device symbols once.
  Borrowed caller FDs remain borrowed; only fallback duplicates are closed.
  Concurrent use while destroying the same GBM device remains caller-invalid.
- New navigation regression code is connected to the existing source-test
  entry point, but that entry point has not been executed in this batch.

All workers report no test/build/device commands for the first round. The
parent inspected the changes and relevant pinned Chromium API declarations,
not compiled behavior. The original audit remains historical evidence of the
pre-repair state; implemented does not mean runtime-verified or hardware-fixed.

## Second-round review decisions

- Issue4 binds physical press timestamps to the routed widget, then requires a
  native hit on the focused editable or a fresh native focus request in that
  document. Repeated direct taps and same-widget hidden-editor wrapper focus
  retain explicit paths. Native address/profile editors keep their own gate.
  Pending activations retire on drag, cancellation, multitouch, blur or document
  teardown. No DOM injection or caret-box-only heuristic was introduced.
  Cross-widget focus transfer (press in parent, focus in a different OOPIF
  widget) is deliberately not authorized without corresponding press evidence;
  it remains a compatibility limitation. Blink producer tests and extracted
  production-method fixtures were authored, not run. Patch replay, generated
  Mojo, real frame routing and IME behavior remain unverified.
- Issue6 evaluates the real display resolver in the existing fixture VM rather
  than substituting the obsolete data-path mock. Assertions cover the current
  session-data resolver, ordinary/diagnostic path policy and engine rejection.
  The fixture has not been run; it is test source, not a passing test result.
- Issue5 uses one bounded private evidence bundle rather than independently
  rotating logs and receipts. JSAPI start/consume and cleaned supervisor
  restarts share the POSIX helper. Failure to archive prevents the next
  generation, retaining the old evidence. Controlled restart receipts retain
  original bytes; only an explicitly known failed generation may synthesize a
  startup-failure receipt. Generic host fallbacks use Linux atomic no-replace
  rename, not a check-then-overwrite or a link/unlink crash window.
- Diagnostics now has a native Privacy entry, default-off global consent,
  separately confirmed manual submission, Guest restrictions, status/retry and
  local clear actions. Revoke invalidates collection generations and queue
  epochs, cancels device transport and clears device records. Server-anomaly
  reports retain their independent device-free construction. Prior failures
  are deduplicated; ordinary Home, controlled exits and timeouts are excluded.
  Collection and queue work stay on IO tasks; the existing network layer is
  reused. Synchronous observer destruction is guarded before follow-up work.
- The shared evidence header is a runtime helper build input. Existing JSAPI
  shared-tree inventory and Browser PM quoted-include closure also cover it;
  those inventory scripts were read, not executed. Existing manifests were not
  rewritten and no old binary was relabelled as a rebuilt repair.

## Deferred acceptance and limitations

All three requested workers have completed their source assignments and have
been closed. Parent handled issue7, integration and static review. Every source
repair is committed locally on `dev`; no push, release, version bump, main
merge, test, compiler/syntax check, build, packaging or device operation occurred.
The g29 default remains unchanged. Device binaries therefore do not contain
these repairs.

- Keyboard cross-widget focus transfer and conservative cancellation on frame
  teardown remain explicit compatibility boundaries, not certified behavior.
- The evidence archive is bounded, but live stdout log rotation was not added.
  Host archive IO remains a bounded synchronous part of the existing JSAPI.
  Linux no-replace rename, filesystem durability and injected failure recovery
  require execution after authorization; unsupported publication fails closed.
- The private diagnostic index accepts old four-field metadata and writes an
  additional bounded receipt-dedup field. Downgrading to an old binary reading
  that new private index has not been qualified. Unknown DRM envelope fields
  stay omitted rather than being inferred from panel dimensions.
- Actual native Views layout, upload/revocation races, Blink/Mojo generation,
  patch replay, host sanitizers, ARM64 ABI and hardware input/resource behavior
  all remain pending. No real diagnostic upload or token handling trial ran.
