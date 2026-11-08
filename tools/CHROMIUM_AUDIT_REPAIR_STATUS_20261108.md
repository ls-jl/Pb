# Audit repair implementation: 2026-11-08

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

## Implementation ledger

| Issue | Owner | Source state | Commit / boundary |
| --- | --- | --- | --- |
|1 Linux system pressure |Arendt |Implemented; parent static review complete |`69bf6a7`; tests/build/device pending |
|2 SPA persistence work |Hume |Implemented; parent static review complete |`afe1948`; tests/build/device pending |
|3 GBM fallback FD ownership |Aristotle |Implemented; parent static review complete |`583e53d`; tests/build/device pending |
|4 Keyboard activation target |Arendt |Second round assigned |Not yet reviewed or accepted |
|5 Previous-run evidence and consented diagnostics |Hume |Second round assigned |Not yet reviewed or accepted |
|6 Lifecycle fixture resolver |Aristotle |Second round assigned |Not yet reviewed or accepted |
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
