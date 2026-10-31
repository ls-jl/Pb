# Stopped-Browser Host Residency, 2026-10-22

This is a read-only attribution screen, not a memory-reclamation fix or another
browser performance result. It follows the ordinary lifecycle renewal in
[Y07/Orange lifecycle evidence](CHROMIUM_Y07_ORDINARY_LIFECYCLE_STATUS.md).
No engine, backend, driver, package, capture policy or user data changes.

## Collector And Boundaries

`chromium/tests/host_residency_trial.py` extends the existing production-test
`native_host_resources.py` parser rather than maintaining a second smaps parser.
The default lifecycle result shape stays unchanged. Explicit `residency=True`
adds disjoint pathname classes, a bounded twelve-VMA ranking and whitelisted
DRM/Mali/RGA node counters. All five counters conserve the original totals;
duplicate/incomplete sections fail instead of fabricating zero.

The actor requires an explicitly selected known ARM64 pen, one unchanged live
MiniApp PID/birth, no running Pen Browser/Weston/supervisor/copy worker, and an
idle Mali. It takes at most five samples, reads real system pressure and checks
boot, taint, PID/birth and existing modules afterward. DRM node identity comes
from that node's actual sysfs DRIVER value, not an assumed card number. Source
hashes are checked before/after. Only a new host-side private receipt is written.

There is no install/uninstall, signal, debugger attachment, memory-content read,
GC, allocator call, cache dropping, swap write, module operation, or framework
restart. Original file paths/addresses are not saved; mapping IDs are opaque.
Missing counters/driver identity remain failure/unknown as appropriate. The
live smaps read is explicitly **non-atomic**, despite checking process identity.

Example, after the browser is already stopped:

```sh
python3 chromium/tests/host_residency_trial.py \
  --serial MEB0400008900794 --samples 3 --interval 2 \
  --output /srv/wpe-build/chromium-pen/diagnostics/host-residency-NEW
```

## Actual Two-Device Observations

Three samples per device use the final source, with two-second sleeps. Both keep
their original MiniApp: Orange3045/birth1391209 and Y07273/birth89. Browser
processes remain absent and Mali remains suspended/utilisation zero. Orange's
existing modules and taint4096 are unchanged; Y07 retains taint0. The actor does
not stop foreign applications or operate cameras/audio.

The table uses the final sample, **KiB**, and does not add overlapping counters:

| Observed Counter | Orange | Y07 |
| --- | ---: | ---: |
| Whole MiniApp PSS | 390476 | 242808 |
| Whole MiniApp SwapPss | 395928 | 113232 |
| PSS+SwapPss range across three samples | 786224-786404 | 356040-356040 |
| Unlabeled VMA PSS / SwapPss | 98936 / 377960 | 54568 / 101180 |
| Heap-labelled PSS / SwapPss | 70592 / 15012 | 50188 / 3528 |
| Named app8450 browser-bridge PSS / SwapPss | 740 / 140 | 3300 / 3756 |
| card1 mapping PSS | 189352 | 115272 |
| card0 mapping PSS | 3600 | 5448 |
| System MemAvailable | 235292 | 645952 |
| System SwapFree | 0 | 847652 |
| MiniApp FD count, all samples | 144 | 70 |

On **both devices**, sysfs identifies card1 as `RKNPU` and card0 as
`rockchip-drm`. The large card1 mapping is therefore not evidence of Mali
browser framebuffer retention. These are kernel mapping counters, not a unique
physical NPU allocation census, and they do not establish that a model is live,
unused, or safe to free. Mali-zero smaps counters likewise do not prove zero
GPU allocation: driver-backed physical memory is not fully represented here.

The named browser bridge is a small fraction of Orange's observed total. Its
anonymous allocations cannot be excluded merely because named PSS is small;
the earlier same-install bounded-growth test is a separate observation. There
is **no** evidence identifying the remaining anonymous mappings as Chromium,
JavaScript, allocator-free capacity or reclaimable cache. A pathname partition
must not be presented as allocation-stack ownership.

## Evidence And Next Action

Receipts under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Directory | receipt.json SHA256 |
| --- | --- |
| host-residency-orange-20261022-c | 75fe853c4cb3adfcfb0ae47f3d710af836fbb563a73127bf63be4a3d2bfd0971 |
| host-residency-y07-20261022-c | 0979f4fdaaed36b59b089e7b9e748d8682769d2ca5d7353e2e025f52adfa8689 |

Earlier a/b receipts remain exploratory observations of their pinned sources,
not relabelled executions of the final before/after-source-bound actor. The
host privacy test initially rejects the intentionally exposed whitelisted DRM
node; its corrected assertion still forbids all original private paths and
checks the device-node allowlist explicitly. Ten focused host tests pass:
partition conservation/ranking, deleted bridge identities, malformed/duplicate
counters, FD and PID failures, pressure fields, live-browser refusal, and actual
DRM-driver lookup including unknown/ambiguous identity and path-injection refusal.
Hardware receipts, not mocks, provide the two-device results above.

A separate same-input check runs the actual `a822ff8` parser and the new parser
over each device's identical in-memory smaps input. Default results match
exactly, and the optional partition conserves all counters over1366 Orange and
2715 Y07 VMAs. `host-residency-equivalence-20261022-c.json` records both parser
identities and receipt hashes; no raw smaps is retained. Historical lifecycle
receipts keep their older observer hashes, not retrospective source promotion.

The frozen-source full `npm test` passes, including existing native ASan/UBSan,
runtime and patch checks. Log `host-residency-tests-20261022-b.log` has SHA256
`eb1a642e33dc915a22a5bafa07db80b7966e96572aebd978b22316e914ef833d`.
`npm run check` exits zero with the existing optional cnpm/Node advisories.
These are host tests, not a rebuilt/sanitized Chromium or a new media test.

Do not use an automatic browser GC, dlclose, NPU reset or forced framework
restart to "repair" this baseline. Further reclamation requires actual resource
owner evidence and a normal owner-controlled release path. Keep Orange's
existing headroom guard; the rejected heavy-page sample is not a passing score.
Y07 can continue media/input/performance work without waiting for Orange's
foreign host state to be resolved. No broad adaptation or public-release gate
is closed by this screen.
