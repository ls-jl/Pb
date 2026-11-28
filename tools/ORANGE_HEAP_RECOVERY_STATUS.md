# Orange Bounded DMA Heap Recovery

The later [Y02/Y02-1/Y07 regression](Y02_1_GAME_MEMORY_INVESTIGATION.md) uses the
same allocator KO, observes actual successful recovery on Y02-1, and separately
adds session memory containment. This Orange report retains its original AMR
and evidence; Orange is not silently upgraded to that later package.

## Scope And Original Failure

2026-11-28, `refactor/browser-platform`, based on `9132f2f`. Only Orange
`MEB0400008900794` / `RK3562_Orange_V0` is updated in this batch. App ID remains
`8001237796221269`, version `1.0.13`. No release, push or main/dev merge.
Firmware, boot, DT, system libraries and user data are not replaced.

The preceding four-device trial captured an order-0 page allocation failure
inside `pen_system_heap` on Orange, with roughly 18 MiB free RAM and substantial
file cache/free swap. It was an allocation warning, not an MMU fault or panic.
The original warning and successful presentation results remain in
[the preceding report](GPU_PROVIDER_PRESENTATION_STATUS.md).

## Production Change

- Retain zeroing and `__GFP_NORETRY` limited VM direct reclaim. Do not escalate
  to the OOM killer, use NOFAIL, change swap settings or flush global caches.
- A failed page attempt returns only this unexported transaction's partial
  pages. The byte charge stays reserved; live DMA-BUFs, scanout and attachments
  are never reclaimed by this recovery path.
- At most three buffer retries, with killable 4/8/16 ms waits and a single
  64 ms monotonic recovery deadline. Check before/after recovered allocations,
  including the last page. An overdue operation cannot publish success.
- Only one recovery owner. Another failing request returns ENOMEM instead of
  joining an unbounded wait queue. Signals cancel; all error paths release
  transaction pages, charge and reserved FD.
- This is a bound on starting new recovery work, not a hard real-time cap on
  the complete ioctl. An already running VM reclaim pass, scheduling or metadata
  allocation can overrun; no new attempt starts afterward.
- `__GFP_NOWARN` suppresses speculative VM stack spam, not failures. Read-only
  `recovery_stats` counts requests/retries/recovered/failed/cancelled/deadline/busy;
  bounded structured messages record recovered and final failed allocations.
  Permanent failure still returns ENOMEM.

The 64 MiB per-buffer / 128 MiB total limits, g29, engine, rendering, input and
browser memory policy are unchanged. No persistent pool, worker or service is
added. Current KO imports pass the actual Orange kernel feature/export checks.

## Rejected Candidate

The initial experiment removed direct reclaim and relied on kswapd plus the
same bounded release/wait/retry. Although browser pixel checks passed, the
controlled pressure actor failed **all 32 of 32** 16 MiB requests, with 96
retries and no recovery. That candidate is rejected, not promoted because its
stack dumps disappeared. Its AMR, failure counters and assessment are retained
under `orange-heap-recovery.hpWWTIg9` in the private observations directory.
The final candidate restores limited direct reclaim.

## Focused Tests And Orange Results

Host normal and ASan/UBSan tests execute the actual allocator functions. They
cover partial rollback, transient recovery, permanent failure, retry/deadline
limits, overslept waits, a late final page, global recovery contention, signals,
zeroing, byte charges, DMA-BUF/export/FD/output-copy failures. Heap limits and
all 11 corresponding-source/receipt/input checks pass. These are not DMA
hardware emulation.

The admitted temporary capture package starts the real MiniApp supervisor and
cooperative Weston; no manual KO insertion or alternative foreground backend.
It uses an isolated test Profile, removed afterward.

| Orange check | Actual result |
| --- | --- |
| Dense page, 480 decoded images, 20 s | Retained DRM pixels correct; 210 commits in the separate 7 s trace |
| WebGL + Canvas2D, 20 s | Retained shader pixels correct; 211 commits in the separate 7 s trace |
| Renderer / mappings | g29p1 Mali-G52; Mali only in GPU process and Weston |
| Bounded native pressure | 64 MiB test-owned swappable memory; 32/32 real 16 MiB heap allocations succeed |
| Longest measured allocation ioctl | 10,288 us; minimum sampled MemAvailable 318,668,800 bytes |
| Ordinary package after capture test | Installed; its own GPU first frame presented |
| New allocation warnings / GPU faults | None in the recorded trial |
| Final installed content | All 1,014 runtime files and framework-rewritten JSAPI binding verified |
| Cleanup | Browser/owner/probe gone; plane 75 free; owned heap/KMD released; original modules, boot, MiniApp and screen state restored |

**The final device run did not trigger outer recovery:** all recovery counters
remain zero. The 32-request test proves that retaining direct reclaim avoids the
rejected candidate's regression under this workload; it is not proof of a
recovered real-device allocation failure. Retry/failure/deadline behavior is
covered by production-function fault tests. No uncontrolled near-OOM trial or
claim of endurance acceptance is made.

An optional three-start follow-up did not obtain a fresh session by issuing
CLI routes into a stopped, cached frame. Both attempts timed out with zero
completed rounds and restored the screen. They remain harness/launch-route
failures, not three successful lifecycle cycles or allocator failures. The
ordinary package installation/start evidence above is independent. No unrelated
cached-page lifecycle behavior is changed in this batch.

## Bound Deliverables And Limits

| Artifact | SHA256 |
| --- | --- |
| Ordinary AMR, installed on Orange | `66b9fc7769ff7f4e468141dd364025370cc1c515a3ed9d0e8f56779924b7abd7` |
| Temporary capture AMR | `fce3f227954cdd0de71035e9452f96692dc38638d3f18b8740d572dea2ac7824` |
| Allocator KO | `50ca842ae3bf6e6512609af47d92c4133e4a17e1af7eae384afe63d6e139c22f` |
| Allocator build receipt | `5db9f4977156d7b51e68e4b215140e320e7faae14e74504acc1746bf5fb76184` |

Private evidence root:
`/srv/chromium-build/chromium-pen/observations/orange-heap-recovery-final.ypGyO6Dl/`.
The ordinary AMR is under `ordinary/miniapp-1_orw1kz/`. Receipts, rejected
controls, kernel deltas, retained pixel images and final checks remain local;
no binaries, device logs or credentials are committed.

The engine is reused only after source/patch/overlay fingerprint checks.
Runtime, AArch64, glibc 2.31 provider, dependency, licensing, current-source
launch and source-delivery gates pass; this is not a full release suite.
Y02, Y02-1 and Y07 are not updated or retested for this allocator change.
The fixture is 30 Hz; no uncapped gameplay, optical tearing, all-directions,
suspend, prolonged low-memory or public no-sandbox safety claim follows.
