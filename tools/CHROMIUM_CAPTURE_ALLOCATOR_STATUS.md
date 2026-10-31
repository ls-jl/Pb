# Capture Allocator Attribution, 2026-10-22

## Scope And Contract

This follows [Renderer heap counters](CHROMIUM_CAPTURE_RENDERER_MEMORY_STATUS.md)
and [the native host cadence repair](CHROMIUM_HOST_SCENE_CADENCE_STATUS.md).
The unchanged fixed-JSAPI diagnostic AMR is
`02b44831095b03c31e520664637afa41c92ba3763ae931c2195ce1f9ada28fd4`.
No engine, driver, memory policy, browser refresh, JIT, isolation or media
protocol changes. WPE/user data remain untouched; full adaptation stays active.

Explicit `--capture-rtc-allocator-trace` requires isolated RTC heap/object checks.
It requests four light MemoryInfra dumps: idle source, warm stream, end and
released source. Recording has a4096KiB native buffer, no periodic triggers,
and a16MiB export ceiling. The original640MiB group/80MiB system-headroom and
32MiB sustained-growth/release gates remain. All positive/failed runs retain
their actual thresholds and source hashes. Profiling overhead is explicit;
these are not ordinary-package or performance acceptance samples.

The pinned native Tracing handler maps `deterministic:false` to no forced-GC
request; no trim, pressure broadcast, heap-object snapshot, stack sampler or
network-body collection is enabled. Light dumps retain allocator/partition
counters but omit detailed per-page/type breakdown. Their counters identify
allocation classes, not callers or reachability. Custom exported units can be
normalized by legacy conversion: interpret fields against the pinned provider.
The byte-valued fields below are checked against that source. Do not sum parent,
child, effective-size, V8, Blink and process totals or equate them with physical
RAM/GPU allocation ownership.

## Export Identity Fix

Perfetto's legacy JSON exporter rewrites dump IDs. The real marked run requests
`0x1..0x4`, while exported events use `0x0..0x3`; they must not be equated.
Each request now has unique begin/end clock-sync markers. The parser selects
the bound Renderer PID inside each nonoverlapping window, requires exactly one
exported dump identity, merges consistent fragments and requires real malloc
evidence. Duplicate/missing markers, multiple IDs, changed counters, wrong PID,
invalid scalars or absent evidence fail. Original GUIDs and exported IDs remain
separate metadata. Raw files are0600 and cannot overwrite evidence.

The real parser/trace wrapper tests cover remapped IDs, foreign processes,
parent/child separation, marker loss/overlap, malformed data, capped streaming,
cleanup and diagnostic failures. The real soak-loop hook cannot turn a failed
diagnostic into a completed media window. Defaults do not start tracing.

## Preserved Failures

All evidence lives under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Receipt directory | Actual outcome | receipt.json SHA256 |
| --- | --- | --- |
| current46-y07-rtc-alloc900-20261022-e | Growth gate at146.327s; export fails | 08fe5162b2a4d7ebd4c835c038991d04fc11e8fe7dc85729423997d17b0062bb |
| current46-y07-rtc-alloc900-20261022-f | Growth gate at166.390s; parser fails | 19666eea043e62df047b8d5bf3530cd071e77b0b6563d2dad3ea2443beabe33a |
| current46-y07-rtc-alloc60-20261022-g | Marked diagnostic completes64.871s | 954b054aed20d53087e0e6e4c8e9f28eb80c382f49e77aa4bed990934a62177e |

The first version used detailed dumps and only retained a RuntimeError class
on export failure. Its exact export cause is unproven; do not invent buffer-loss
evidence. The next version records export/parse stage and safe reasons, uses
light counters without increasing the capacity ceiling, and exports3654016 bytes.
Its parser incorrectly compares request GUIDs to rewritten IDs. Raw data is
retained; it confirms that mismatch but does not acquire later clock markers.
Neither failed900s receipt is upgraded or called a completed15-minute test.
Their actual collector versions are preserved in per-run `source-snapshot/`
and verified against the original receipt, rather than rewritten after repairs.

Both partial long runs have no logged host-authority expiry, a bounded
observation after the cadence repair, not proof of universal freshness.

## Marked Hardware Result

The corrected Y07 GPU run verifies real H264 encoder/decoder, Opus and new
DataChannel round trips across14 observations. It completes64.871s, about
10.020/9.989 encode/decode fps at640x480, with all v2 active/released limits.
Raw peak descriptors transiently grow7, but the sustained floor grows0; no
new recognized export or MPP handle remains after stop. Released total FD
growth2 and PSS+SwapPss growth13631KiB remain within the unchanged release gate.
This is diagnostic same-browser loopback, not independent/physical media quality.

Four marked dumps reparse independently with exact PID/window/fragment binding:

| Source phase | malloc resident bytes | malloc allocated-object bytes | allocator thread-cache bytes |
| --- | ---: | ---: | ---: |
| Idle | 17548624 | 11533040 | 4367696 |
| Warm | 26729616 | 20083280 | 5700752 |
| End | 40338144 | 37486304 | 1000160 |
| Released | 27072800 | 12449120 | 186656 |

Allocated-object counts rise17403024 bytes while thread-cache size falls4700592.
That contradicts a simple growing unused-thread-cache explanation. Stop releases
most of those active counts, but resident pages remain: these are different
phases, not proof of permanent leakage or safe reclaimability. Blink's own heap
counter also grows; its overlaps must not be added to malloc. Do not add a blind
periodic trim or weaken GC/JIT/security based on these aggregates. The next
native investigation needs bounded allocation call stacks to locate the owner.

The raw trace is3628531 bytes, SHA256
`d0bdc4e84d22a02a2081d404ad1df079c0208db4a743ad9ca46d142fae05ea3d`.
Its four requests take0.204-0.494s; profiling is nontrivial and explicitly
`performance_accepted=false`. No same-build ordinary performance improvement,
allocation stack, long-run completion or public-release acceptance is claimed.

## Regression And Cleanup

Full `npm test` passes, including the new real parser/stream-wrapper tests and
existing independent native ASan/UBSan modules. The final focused allocator and
encoder suites also pass (3+11 cases). This is not a whole-engine sanitizer run.
Log `rtc-allocator-tests-20261022-g.log` SHA256:
`a4e8aa031367c8f66c3302e7841f500f020ab66415d456624c7537647bfdf5a0`.
Earlier e/f suite logs remain with their corresponding source versions; they do
not replace the final frozen-source run.

Independent final verification recomputes the marked raw parser output, media
summary and release comparison, and checks all capture-source/probe hashes.
MiniApp273/birth89, boot and taint0 remain unchanged. GPU is suspended with
utilisation0, camera/PCM/MIC OFF, camera format unchanged960x720, owned plane75
disabled, fresh app8450 absent, and no owned browser/helper or ADB forward remains.
All three actors report restored state. No module/kernel operation, foreign
process termination, new AMR/runtime build or engine-build restart occurs. The retained
small diagnostic reports are evidence, not disposable download caches. Source,
SDK, rollback packages and user data are preserved. Orange's separate headroom,
broader IME/media/pacing and public-release requirements remain open.
