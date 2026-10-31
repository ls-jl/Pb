# Y07 Native Menu Stall Attribution, 2026-10-17

## Fixed Inputs And Diagnostic Boundary

The explicit `--menu-performance-actions --menu-frame-trace` trial reuses the
immutable ca254 CPU/Mali AMRs in `CHROMIUM_Y07_MENU_PERFORMANCE_STATUS.md`.
No engine, driver, input thresholds, memory policy or media change is mixed in.
The same three warm rounds, six real forward/reverse pairs, stopped fixture
animation and native/rotate90 layouts remain. The existing backend's 1024-frame
memory timing ring is reset/stopped per round; no per-frame file logging is added.

`native_menu_trace.py` correlates each physical DOWN/UP window with complete
KMS rings and native serials. Clock errors, overflow, missing coverage, bad stage
ordering and insufficient observations fail. The original webpage trace's
minimum/coverage rules remain unchanged through a shared record validator.
Tests distinguish source gaps from slow renderer calls and reject traced runs
from the untraced comparison, even if a saved summary claims success.

Raw restored receipts:
`/srv/wpe-build/chromium-pen/logs/y07-gpu-menu-native-trace-20261017-a/receipt.json`
and `y07-cpu-menu-native-trace-20261017-a/receipt.json` in the same directory.
Full `y07-menu-trace-npm-20261017.log` passes, including ASan/UBSan modules.
These are diagnostic observations, not new 20fps/performance acceptance.

## Observed Stage P95 Ranges Across Three Rounds

| Path/Layout | Renderer Call | Fence Callback | Atomic | Between Finish/Repaint | Observed Client Gap |
| --- | --- | --- | --- | --- | --- |
| Mali portrait | 3.84-4.00ms | 20.88-24.59ms | 16.49-16.79ms | 80.31-92.05ms | 117.17-138.10ms |
| Mali landscape | 3.74-4.14ms | 17.45-23.09ms | 16.08-16.90ms | 36.69-46.71ms | 69.37-72.84ms |
| CPU portrait | 3.79-3.85ms | 0 | 16.70-16.90ms | 46.67-52.08ms | 66.24-67.20ms |
| CPU landscape | 14.30-14.89ms | 0 | 16.67-16.75ms | 39.06-42.17ms | 65.94-70.05ms |

The worst Mali portrait interval is 185.71ms: the next repaint starts after
139.74ms idle, while its renderer call is 3.78ms, fence callback 15.61ms and
atomic 13.94ms. Other 152-169ms tails have 109-135ms idle before repaint.
Large portrait tails recur in the outward stroke about 209-239ms after DOWN;
observed root-sized client gaps also reach 125-157ms. The backend renderer call
alone is therefore not the main contributor to these tails.

This does not identify shader time, the Browser/Viz scheduling cause or physical
input-to-photon latency. Client timestamps are Weston receipt, not Chromium
submission. Fence delay includes event-loop wakeup. Post-atomic finish callbacks
also have 20-23ms P95 in both paths; that callback gates the *next* frame and
must not be added to the current frame's presentation latency.

## Next Controlled Hypothesis

Current `OverflowGrid::Position()` changes seven item bounds and schedules the
entire menu for paint on every MOVE/animation tick. Each tile redraws its vector
icon and text. This is an observed invalidation path, not yet proof of the exact
GPU stall. Test two stable native page layers translated as units, with fixed
cell geometry and only page-indicator repaint, against the same current engine.
Keep hit testing, interruption, 120ms snaps, rounds, memory and pixel gates.
Do not alter gesture thresholds, lower refresh or promote traced FPS.

The subsequent experiment and renderer-aware repair are now recorded in
`CHROMIUM_Y07_MENU_PAGES_STATUS.md`. Unconditional layers improve Mali but
regress CPU and are rejected. The new 9996 candidate selects cached GPU layers
versus ordinary software bounds by actual compositing status, passes fresh
untraced menu limits on both paths and the expanded physical UI/rapid-reversal
checks. This supports the native-paint optimization; it is not a complete
shader/scheduler diagnosis or acceptance of general webpage/game pacing.

All owned processes/installation/forwarding/modules are cleaned by both actors,
with original MiniApp identity, taint zero and the earlier crash counter retained.
The firmware Skia fault, IME range/composition gap and broader adaptation matrix
remain open. No paid cloud game, Douyin, MiniApp pause or modeset is involved.
