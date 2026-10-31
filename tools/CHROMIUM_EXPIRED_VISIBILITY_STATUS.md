# Validated Expired Visibility Disposal, 2026-10-22

## Scope And Decision

Behavioral follow-up to diagnostic commit `e9ab129`, not a default promotion.
The reader no longer becomes permanently disabled merely because a **valid,
already-completed** alpha reply is observed late. The physical gesture oracle
still fails on Y07, so default direct visibility and the full adaptation goal
remain unchanged. Orange remains authorized but offline; no Orange command.

## Resource Completion Is Not Input Authority

The actual client adds alpha-only `PEN_COPY_EXPIRED`. It may nonblockingly drain
an expired packet, but only complete magic/version/length/rights/sequence,
covered/reserved, scan-budget and monotonic-clock validation proves completion.
The fixed worker sends that reply only after its READ END, unmap and FD close.
The reply decision is discarded; output reply fields remain zero. This outcome
never returns READY, renews a deadline or grants input.

Only then may the client drop source pins and keep its same worker. Visibility
finishes the parent's separate READ lease and returns IO-error, not CLEAR;
existing input cancellation remains. Any subsequent admission requires a fresh
request and all original object/plane/scene/permission/freshness checks. No
cached CLEAR, direct fallback, respawn loop or new authorization path is added.
Missing or malformed completion still retires the worker and pins until confirmed
exit. The old RGA-copy client retains its stricter old deadline behavior.

Failure diagnostics now describe the last request's first failure, clearing only
when a genuinely new idle request starts. Repeated completion/retire calls do not
erase it. This avoids attributing an earlier disposed reply to a later job.

## Tests And Build

The new production-client regression fails the previous implementation at the
EXPIRED assertion (`alpha-expired-baseline-regression-20261022-a.log`). Candidate
ASan/UBSan executes real IPC and worker: first/steady200/30ms boundaries, before/
after-receive expiry, zero returned decision, same-PID fresh completion, missing
reply, and eight different malformed expired peers. Only host DMA is mocked.
Real visibility tests verify source END/close and new snapshots/imports before
subsequent CLEAR. Existing copy and seat/authority/readiness tests pass.
The preliminary tests retain their expected-errno and signedness failures;
the corrected `alpha-expired-{client,seat}-tests-20261022-b.log` runs pass.
Full frozen-input `npm test` exits0 with all checks passed; its log
`alpha-expired-host-tests-20261022-a.log` has SHA256
`f88a5477862418867be0d80819049be276f5b23378fc6e66b72a7b1d69652f0c`.
`npm run check` exits0 with existing cnpm/Node advisories. All four bound code/
test inputs remain unchanged after the full run, build and device experiment.

Four code/test inputs are frozen in
`diagnostics/alpha-expired-source-inputs-20261022-a.json`, SHA256
`7d75b782de1553da97512172ecf98988f7764569cf71608d5f9be28a9b5c6758`.
Under `/srv/wpe-build/chromium-pen`:

- Backend `platform-alpha-expired-20261022-a/pen-backend.so`, SHA256
  `dcd3c2c80c995ddd3d88ecde323499414a8d3a33af3e1c2beb02b84dbf5d2860`.
- Peer-bound helper candidate `build/alpha-reader-5321b41a82f7181a`.
- Runtime `runtimes/pen-m150-03f1c8d8fd6f-1e78fefe145ae8c9`.
- Unchanged engine03f1/JSAPI9bf5; ARM64 ABI/closure/source/manifest gates pass.
- Sealed AMR SHA256
  `5af60b507c491cfad8ca5179e9a464058a81c486f7ec74547eb6a5028230a0ab`,
  archived with both receipts at
  `/home/ls-jl/dictpen/chromium-artifact-archives/alpha-expired-disposal-20261022-a`.

## Real Y07 Outcome: Still Failed

Same serial7G12000010905426, stock boot a352f245, MiniApp273/birth89 and built-in
Mali; no kernel, module, firmware, refresh, swap, WPE8449 or user-data changes.
One source-changed trial passes the previously failed native menu setup and
enters the heavy fixed12-swipe train. It receives **9 starts,4 ends,5 cancels**,
zero active/overflow/invalid/late contacts and1,911px range. The exact existing
12-start oracle fails; no retries, relaxed cadence or timing thresholds.

Nine failure records show validated32-byte replies with15.25-17.47ms timed alpha
scans, observed30.38-33.18ms after send, after the unchanged30ms deadline.
The surrounding visibility read, including setup, takes about32-34ms.
Each is followed by a new CLEAR/enable transition; the reader's PID/birth is
identical in before/after process samples. This demonstrates bounded recovery,
not complete input or performance acceptance. Three starts are still missing;
the reported25.86fps animation is not a comparable performance improvement.

Receipt SHA256 (`alpha-expired-physical-y07-20261022-a/receipt.json`):
`a6c1c34038244cc7c2f8ae058e99d4765a497b9c6b8808fca502aadb1c6e9a86`.
`alpha-expired-final-audit-20261022-a.json` rechecks frozen source, archived
runtime payload, nine disposal/recovery records and same-PID process samples.
It does not infer reply arrival before deadline or physical scanout integrity.
Audit SHA256:
`c08a9277f3bb44ffd06197deff173c973d2c1867f352ec121e129779f7fec3d7`.

The actor restores/removes8450. Independent final reads find sole MiniApp DRM
master, no owned processes/forwards, unchanged taint0 and suspended/zero GPU.
After archive verification,602,129,582 logical bytes of duplicate package staging
are removed; source, SDK, evidence, canonical runtime and AMRs remain.

## Next Gate

Distinguish full worker map/sync/read/unmap time, worker scheduling, socket handoff
and Weston dispatch. Current `scan_ns` measures only alpha scan, so the remaining
wall time cannot simply be called main-loop delay. Any timing protocol extension
must bind both peers and reject old/mixed packets. Do not extend freshness,
accept expired authority, keep stale input indefinitely or weaken failed-gesture
criteria. The main-context latency benefit is not sufficient while physical
contacts are lost; matched multi-round/SKU performance and control-center
regression must pass before any promotion.

## Bounded Fresh-Recheck Follow-up

From `d2d8f9f`, only a validated expired completion with successful parent READ
END/clock cleanup exposes `result.recheck`; it is still IO-error, never CLEAR.
Input retains the original permission inode and queued gesture while starting
at most two entirely new checks. A100ms absolute chain limit is enforced on
callbacks, incoming input and timers; reaching it revokes queued input even
while a worker/source still requires safe retirement. Each new result must pass
original scene/session/object/permission checks. Authority change, malformed
completion, sync failure, disconnect or destruction still cancels immediately.

Actual Wayland seat tests first fail the old implementation, then pass18 cases
covering paced DOWN/UP, two rechecks, count/time limits, late final CLEAR,
pending-resource retention, rapid permission replacement, changed geometry,
bad clock, source-submit failure, disconnect, old serial and destruction.
Production visibility tests distinguish successful expired cleanup from READ
END failure. Overflowing chain deadlines fail closed. Full frozen-input
`npm test` exits0; log `alpha-recheck-host-tests-20261022-a.log` SHA256:
`bc30354583373c25d6f323c36403943194ee4d8ee67fac773de25458485b0fff`.
Five bound source/test inputs remain unchanged, snapshot SHA256
`b25f6a68b7484ba4350a40ede2a810a83475914424f15f3b2a4875b82bd51cac`.

Isolated backend `platform-alpha-recheck-20261022-a` has SHA256
`bf9f3367c9708b1ad5170a21996eaca605a960c00c0140d59499b6fe86ef269e`;
candidate `build/alpha-reader-8db4614329444ede`, runtime
`runtimes/pen-m150-03f1c8d8fd6f-3aaef4b68519d03b`. Engine/worker bytes and JSAPI
are unchanged; assembly/source/ABI/closure checks pass. Archived AMRs and both
receipts live at
`/home/ls-jl/dictpen/chromium-artifact-archives/alpha-recheck-20261022-a`:
functional SHA256 `a67fc85d7515b31755f0417e4600059e7b812b5aecc0075b46d1bb3a771710bd`,
physical SHA256 `2ee6b96fe5604c1a4c3318f8843a7d0c9784f5cb9da9bc69df5392995bfa8ecd`.

Same Y07/boot/MiniApp passes `alpha-recheck-hostscene-y07-20261022-a`: retained
hole/WebGL/scoped maps, trusted multi-touch/triple-pair, and control-center
revoke/recovery without page-event leakage. Its receipt SHA256 is
`019dc096ba6233ca30be8f61a170677b6c8c4b04d615f7bf84f7043a440a17f9`.

The separate heavy physical trial **still fails**:12 injections,1 page start,
1 cancel,101px range. At sequence61, deadline-before-receive observes
`sent_ns=254499520992528 observed_ns=254499552518197`, deadline
`254499550992528`, `errno=11 bytes=-1 socket_events=0 process_events=0`.
Unlike the earlier valid queued replies, no completion is available; the client
retires and disables, so completed-only recheck cannot help. Two earlier menu
checks exercise the bounded recheck path, but that is not performance success.
Receipt SHA256: `1042a5a2e96cdc8d81d553c5fb1f6445072dba48a80f62817c24a4a9d244c3f3`.
Do not compare its29.95fps decorative animation with a valid scrolling workload.

Both actors restore/remove8450. No Orange test, kernel/module operation, WPE
change, live-site or cloud-game use. The next state-machine work must distinguish
the30ms **authority freshness** deadline from bounded resource-only draining.
No incomplete/expired result may grant input, the100ms input-chain cap must
remain absolute, and source pins cannot be dropped before validated completion
or confirmed exit. No default is promoted by this failed trial.

The separate [resource-drain batch](CHROMIUM_ALPHA_RESOURCE_DRAIN_STATUS.md)
implements this lifecycle distinction and retains three complete but still
performance-failing Y07 gesture trials. It supersedes the not-implemented
resource state, not the failed evidence or remaining default-promotion gates.
