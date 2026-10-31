# Interrupted Overflow Paging

## Production Fix

The old `OverflowGrid` sets its offset to zero at every scroll BEGIN, including
when a 120ms snap is still displaying a nonzero offset. Extracting that same
production math into `OverflowPaging` first reproduces a failing continuity
assertion (`overflow-paging-red-20261016.log`); it is not a claimed physical
baseline recording.

Views now uses the shared production helper for positioning and gestures:

- BEGIN preserves the currently displayed offset and cancels the old animation.
- Release thresholds and velocity use only the new gesture's effective travel,
  not the carried snap offset.
- Duplicate END/fling events cannot select another page or restart the snap.
- Old animation ticks cannot overwrite an active drag; boundary/no-op releases
  do not schedule an idle 120ms animation.

The existing grid, six-item capacity, icons, geometry, 48px/20%/600px/s thresholds,
120ms ease-out and menu/page behavior remain unchanged. No webpage resize,
readback, state-file polling, shader, driver, memory or refresh change is added.
Begin/layout telemetry is explicit-diagnostics-only, not per-frame logging.

## Automated Evidence

The actual helper runs under ASan/UBSan through the existing native geometry
test: interruption, reverse direction, carried-offset false fling, duplicate
release, stale tick, missing BEGIN, bounds and repeated transitions across
177/378/640/806px menus. Full bare `npm test` passes.

The bounded test injector checks private, readonly permission/session files
before both DOWNs. Real C execution under sanitizers verifies distinct contacts,
balanced UPs and rejection after permission/session replacement. Its JSON result
is checked explicitly because old adbd may return zero for a failed child.
The separate host-only `test_overflow_image_checks.py` uses pinned Pillow from
`chromium/requirements.txt`; default host tests gain no Pillow dependency.

## ARM64 X7 Results

`overflow-motion-cpu-20261016-d` and `overflow-motion-gpu-20261016-b` each pass
native/90/180/270, using three requested 5ms-gap reversal bursts per orientation,
twelve moves/60ms per swipe: **48 native gesture beginnings** across both paths.
Every orientation observes actual snap interruption above 8px; logged model X
equals the already laid-out View X. These are native View/layout positions,
not a physical touch-to-pixel timing claim.

The retained before/after menu regions, including selected page dots, have zero
pixel difference in all eight cases. No menu item is accidentally activated,
and webpage click/touch/cancel state is unchanged. Actual geometry/corner/circle
and physical input checks pass in each direction. Mali/WebGL/scoped mappings
are verified in the GPU run. Camera/scanline stability, menu FPS, games and the
second SKU are not accepted by this screen.

Earlier attempts remain separate: CPU `-a` encounters an upper-plane visibility
block with edge-starting input; the exact upper UI was not captured then.
Interior points avoid intentionally invoking framework gestures, without forcing
admission. CPU `-c` observes only 1--7px residual offsets in its failed direction;
its upper-layer capture is a black hole, not evidence of a covered UI. Shorter,
more central bursts strengthen the final probe; the 8px gate is not relaxed.
Intermediate CPU `-b`/GPU `-a` are not substituted for the final probe protocol.

## Build And Scope

Local six-worker/single-link build, source/overlay replay, 11,023-target production
dependency gate, ARM64 ABI, runtime closure and package inventory checks pass.

- Engine, unstripped: `12426bc1a655145f6628ce4adcafce63f6623399782fff11ee25cea8ce4d869e`.
- Engine, stripped: `0bafb19e995d19fdd83f5c34934b2958f9293565beb0378a2420d22be575795b`.
- CPU runtime: `pen-cpu-m150-12426bc1a655-23a6c668`.
- Private GPU runtime: `pen-m150-12426bc1a655-7aa53218`.
- JSAPI remains c133; the GPU supervisor remains unchanged. The CPU assembly also
  includes the already-reviewed GPU-only swap flag absent from the older f0a97cc7
  supervisor; CPU/capability policy still prevents its use. No engine-only CPU
  performance comparison is claimed.

`overflow-motion-summary-20261016.json` binds the raw observations, archives,
probe ELF and observer hashes. `CHROMIUM_ORDINARY_PACKAGE_STATUS.md` records the
1242 ordinary CPU/Mali delivery and two successful reentry rounds per path.
`overflow-motion-final-cleanup-20261016.json` independently verifies owned
processes/modules, plane75 FB, forwarding, IPC and test app absent before normal
final recovery, then stock MiniApp and taint zero. The frozen 7a24 packages remain
rollback/control artifacts; do not transfer all their media/performance/fault
acceptance to this UI candidate. WPE/default/user data remain untouched and the
full adaptation goal stays active.

## Matched Current-Candidate Regression

`ui-regression-analysis-20261016.json` recomputes the frozen 7a24 versus current
1242 results from raw samples. Each layout/revision has three untraced windows:
60-second mixed WebGL/Canvas2D or 20-second dense content (480 items, 96 distinct
images). The 36 valid performance windows retain core process identities and
pass pixel/geometry, memory headroom and actual CPU/Mali-path checks.

| Workload / Layout | Page FPS Old/New | KMS P95 ms Old/New | Stable PSS+SwapPss MiB Old/New | Peak MiB Old/New |
| --- | --- | --- | --- | --- |
| Mali WebGL / native | 30.01 / 30.01 | 51.12 / 51.11 | 272.71 / 272.68 | 278.76 / 278.87 |
| Mali WebGL / portrait | 30.01 / 30.01 | 51.11 / 51.11 | 271.09 / 270.94 | 276.31 / 276.61 |
| CPU dense / native | 29.68 / 29.63 | 51.19 / 51.18 | 255.08 / 255.64 | 289.15 / 289.56 |
| CPU dense / portrait | 29.98 / 29.88 | 51.14 / 51.13 | 254.08 / 258.44 | 300.53 / 300.28 |
| Mali dense / native | 29.78 / 29.73 | 68.00 / 67.98 | 307.11 / 308.65 | 325.52 / 327.05 |
| Mali dense / portrait | 29.88 / 29.74 | 51.15 / 51.12 | 317.09 / 319.60 | 348.82 / 349.96 |

All relative 5% gates and local 27fps floors pass. This is non-regression, not a
claimed acceleration or 10% memory improvement; 51-68ms KMS P95 still misses an
absolute 50ms target. It is not cold-start, menu-activity, real-game, hardware
touch-to-pixel, sustained-current-engine or second-SKU acceptance. GPU packages
differ only by the engine payload after verified generated-path normalization.
CPU is explicitly a whole-version comparison: the two differing payloads are
the engine and supervisor with the source-verified, inactive GPU-only flag.

The immutable raw journals stop on failures; a separate selected-run index
references the successful media retry and GPU-dense retry without rewriting the
failed receipts. The original GPU-dense `-a` completes its active windows but
fails later maps parsing; it is not silently counted as a passing full run.
`-b` repeats the full protocol with the exact same sealed AMR. Current-candidate
four-direction media evidence is in `CHROMIUM_CURRENT_MEDIA_STATUS.md`.

### Legacy Anonymous Mapping Diagnostics

The first-SKU `vma_name_probe.c` runs only on its own single-page mapping. With
no second prctl call, changing the still-live name buffer changes `/proc/maps`
from `pen-mapping-before` to `pen-mapping-after`; embedding LF yields a literal
continuation `4b e4 7f 5d 0a`. The mapping is unmapped and the test binary removed.
This proves legacy pointer/name rendering on this kernel, not GPU pixel damage.
Chromium already warns about this API lifetime in PartitionAlloc; V8's
`VirtualAddressSubspace::SetName` passes the parameter pointer before retaining
its own string copy. Exact attribution of every earlier corrupted VMA name is
not proven: those original full maps were not retained.

The collector now parses bounded, explicitly bracketed multiline anonymous
records with zero file identity, preserves other records, and still rejects
missing/truncated/error output and library leaks. Real-main and parser tests
cover those guards; failed raw stdout is exclusive/private when requested.
No V8, allocator, driver, kernel or rendering behavior is changed. The complete
host suite passes in `legacy-vma-parser-npm-20261016.log`; the red parser fixture
and the two failed device receipts remain available.

Final independent cleanup proves no owned children/modules, plane75 FB, IPC,
forwards or app8450 before normal recovery; afterward stock MiniApp is live and
kernel taint is zero. No recovery occurs between matched cases. The final prune
verifies 24 generated trees against retained AMRs before deleting 3370866876
logical bytes, zero mismatches. With the initial cleanup, removed copies total
4464895424 logical bytes; this is not a physical-space claim because links may
share storage. Root has about 44GiB free and `/home` only 8.7GiB. SDK, canonical
runtimes, AMRs, raw results, rollback packages and WPE/user data are retained.
