# Current53 Native Allocation Attribution

## Scope, 2026-10-24

This batch changes opt-in host diagnostics, not Chromium, GC, cache budgets,
codec behavior or refresh policy. Production engine remains
`d0872365bfb8d0272693f688bba5ff64d1a7ef5829dd81871a907322533e77a5`,
runtime `pen-m150-d0872365bfb8-fba76b0262865ab9` and JSAPI
`fa06c046b4c750d18bd448604b3da5fe5f066417c9ccf2b5105efc0ec74734a4`.
No engine rebuild or public acceptance promotion is implied.

The sealed local camera/PDM/H264/Opus/DataChannel package is retained at
`/home/ls-jl/dictpen/chromium-artifact-archives/current53-native-allocation-20261024-bj/8001779591038450.1_0_0.amr`,
SHA256 `72566937dd935e88c4d6dc2e10c76d7fb56b2db70ff32dda3aa04e10b3588af1`.
It explicitly enables diagnostics and a finite1800s deadline; it is not an
ordinary/performance sample. No media, heap snapshot, response body or game
session is recorded. Weighted native stacks remain private: module records can
contain command lines. Do not publish the raw profiles as sanitized logs.

## Why Endpoint-Only Sampling Was Insufficient

The completed `current53-native-allocation-y07-20261024-bj1` case records900s
with181 observations, stable Renderer identity, real native H264 encoding and
decoding, Opus and DataChannel. Its original v2 resource/release rule passes;
peak group PSS+SwapPss still grows31826KiB and sustained floor30059KiB.
It is not a new proof of reduced memory or of the stricter v1 peak criterion.

Embedder heap counters fall approximately every175--180s without a requested
collection. At896.34s they are8029840B, then976424B at901.37s. Warm/end native
profiles happen after drops, so their small stats-conversion allocation totals
cannot exclude stats-related allocations at the high water. Counter changes
alone do not identify the exact collector or a retaining root.

## Bounded High-Heap Checkpoint

`capture_native_samples.py` now captures at most one additional `high-heap`
profile after warm-up when observed embedder heap reaches6MiB. This is only a
diagnostic trigger, not a memory limit, GC threshold or production policy.
Renderer PID/birth and finite nonnegative counters are required. The callback
reads counters again after capture and explicitly records non-atomic ordering
and a possible counter decrease. Failed follow-up reads retain the private
snapshot but do not claim a valid comparison. No periodic snapshot loop is added.

Actual collector-hook tests cover opt-in behavior, wrong owners, invalid/empty
counters, duplicate/closed calls, private0600 output and failure preservation.
The missing-method red test preceded implementation. `npm test` passes, log
SHA256 `7789a98625c039f3ab58af6c23e2bbc23e6243ea50e07464c72a7388157b0263`.
`npm run check` exits0 with the existing optional cnpm advisory; log SHA256
`b04a2e310b8b7b93ff9113c85596654225f7b163bcde5f846d25f3c1239c76c8`.

## Matched Symbol Evidence

The private analyzer checks all35 allocated ELF sections against the packaged
stripped binary, BuildID `a9366c2ee8bcf3a8`, module range and exact source ELF
SHA256 before symbolization. Return-PC adjustment follows the pinned stack
implementation. Non-engine frames remain unattributed. Each allocation sample
is counted once, never once per frame; synthetic V8 totals are separate.
Wrong-module, inconsistent-offset, invalid-weight and old-engine controls reject.
These are weighted live allocation estimates, not exact RSS or retaining roots.

The new `current53-native-allocation-y07-20261024-bk1` high-heap checkpoint has329
native samples,22609920 weighted bytes, versus75/5832704 at warm-up:

| Exclusive stack group | Warm bytes | High-heap bytes | End bytes | Native Stop bytes |
| --- | ---: | ---: | ---: | ---: |
| Stats-to-IDL/iteration | 327680 | 3080192 | 4653056 | 4718592 |
| Native stats collector | 524288 | 10944512 | 14024704 | 14155776 |
| Event header | 196608 | 458752 | 1114112 | 0 |
| Other copy-on-write buffer | 1179648 | 2162688 | 2359296 | 0 |
| Send egress | 655360 | 2097152 | 2490368 | 0 |
| Video frame | 720896 | 983040 | 983040 | 917504 |
| Other | 2228224 | 2883584 | 2949120 | 1638400 |

Groups use that ordered precedence; an allocation whose stack matches multiple
owners is not counted twice. Stats-related allocations are materially larger
at high water, but this does not establish a permanent leak or justify blind
GC/allocator trimming. The fixture queries both peers' stats every250ms, so
observation workload must be distinguished from ordinary-page behavior.

## Completed Window And Cleanup

The new case completes904.990s/182 observations with stable Renderer2243/birth
45163148, actual640x480 H264 native encode/decode at approximately10fps, Opus
and DataChannel. The high-heap checkpoint is at136.327s: both sequential
embedder counters are6329624B, so no observed drop straddles this checkpoint.
Five later/earlier spontaneous drops are retained; the end sample is before the
next drop, unlike the earlier case. This directly demonstrates the danger of
attributing this workload from endpoint samples alone.

PSS+SwapPss spans333216--366233KiB. The unchanged v2 rule passes: peak warm
growth30439KiB, sustained floor29296KiB, sustained recognized FD growth0,
released FD growth0, no additional recognized DMA-BUF exports. Raw FD peak is
still+7; this is not a strict-v1 pass or improved memory result. Resource
release memory is5479KiB below its pretrial idle baseline.

**Native Stop stacks precede page reload.** Stats allocations remain at that
point, whereas event/packet groups disappear. Resource-release comparisons are
after reload and must not be substituted for pre-reload native allocation
results. Neither table nor proc counters prove the exact retaining roots.
The next bounded experiment should isolate the stats observation workload
before changing production GC, caches or media protocols. Do not repeat the
already-fixed full-payload RTP-event retention hypothesis.

Evidence is under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Artifact | SHA256 |
| --- | --- |
| Earlier `...-bj1/receipt.json` | `5aeac5e1378eb271431538c9e281397a6e18d57b8ac0c285d73268dd3852847e` |
| New `...-bk1/receipt.json` | `3fe51f81c994a7108e022560d8f746790f071e05000756756766c99490cb02e7` |
| New high-heap raw profile | `e6f391186e9c4c53bac45a10ac12afec3a171274f874aec9966d3dc5ec25cb5e` |
| Matched high-heap groups | `835668e21ea1aff374ab1f62924c5b1cfd2d8d97c18dde6dd9f2ab75c4ce0e06` |
| Retained analysis/replay | `2db045a5af80e7a6809a6f2fb2f4b01fa6d2a39898ade38feb9766470ae58076` |
| Final dual-SKU resource check | `509cb12ae69842f492d60d7d73b5fd100ce5ec292d9950a41236455dadfbbb16` |

The replay rehashes bound collector sources and all four profiles, checks
exclusive group totals, and executes the original soak/release validators.
No threshold is relaxed. Sampling stops before reload; owned capture, camera,
audio, browser, Weston, supervisor, fixture and forwarding are released. Test
app8450 is absent, owned plane75 disabled, PDM closed and stock GPU suspended.
Y07 boot/MiniApp273/birth89/taint0 are unchanged. WPE8449/user data, kernel,
stock modules, GPU driver and firmware are untouched.

The completed diagnostic does not certify ordinary performance, independent
transport/physical quality, all settings/IME, Orange GPU or public security.
The full adaptation goal remains active; no production memory fix is claimed.

## Stopped-Source Reclaimability Control

A separate explicit control, `current53-stopped-collection-y07-20261024-bl1`,
uses the same sealed AMR/engine/runtime/driver. Its active window is60.035s,
13 observations,640x480 native H264 encode/decode at approximately10fps with
Opus/DataChannel. This is not a new900s acceptance or a memory-policy A/B.
No production code, fixture cadence, threshold, driver or codec is changed.

The host tool adds `--capture-rtc-gc-diagnostic`, which requires native sampling,
release checks and exactly the short60s path. It is off by default and rejected
for ordinary or900s runs. Only the successful post-Native-Stop path can invoke
it; failed soak cleanup still uses the non-collecting path. Before the command,
the collector requires completed source state, zero live tracks and physically
idle capture. Sampling closes in `finally`, before any page reload.

Exactly one inspector collection command is requested, not a promised count of
internal collector passes. The attempt is recorded **before dispatch**, sets
`no_forced_gc=false`, and cannot be retried even if the RPC fails after queuing.
Counters and a private `collected` native profile follow; physical idle is checked
again. The ordinary sampler does not collect. Tests execute the actual method
and integration-hook bodies, rejecting live/failed sources, wrong argument
combinations, duplicate/closed attempts and queued-RPC failure.

Matched allocated-ELF/BuildID checks and the same exclusive grouping yield:

| Exclusive stack group | End bytes | Native Stop bytes | Explicitly collected bytes |
| --- | ---: | ---: | ---: |
| Native stats collector | 5046272 | 5111808 | 0 |
| Stats-to-IDL/iteration | 1703936 | 1703936 | 0 |
| Event header | 1441792 | 0 | 0 |
| Other copy-on-write buffer | 1703936 | 0 | 0 |
| Send egress | 2228224 | 0 | 0 |
| Video frame | 983040 | 786432 | 0 |
| Other | 2686976 | 1572864 | 589824 |
| Total sampled estimate | 15794176 | 9175040 | 589824 |

At the collection boundary, embedder counters fall3270736 to323704B and V8
used counters1224428 to717220B; one document/26 nodes remain. These fields
can overlap with native estimates and must not be summed. No heap snapshot,
media bytes or response body is retained. Raw native profiles remain private.
The counter helper's `no GC requested` text describes **its read commands**,
not this surrounding explicitly collecting case; the sampler's false flag and
control record are authoritative for the intervention.

The sampled stats-related allocations are reclaimable in this examined stopped
session. This contradicts treating those samples alone as a permanent leak,
but is not proof of every retaining root, workload, collector accounting or
active-page pressure response. Do not extrapolate this short control to the
earlier905s high-water allocations, or install periodic GC/cache trimming.
The concrete next source investigation is native-backing accounting/lifetime,
including shared-report ownership and iterator handles; any production change
still needs its own workload/performance and allocation comparison.

The active-window PSS+SwapPss is333303--344722KiB. Post-reload release checks
also pass mechanically with no recognized FD/export growth, but follow this
explicit GC intervention and are **not natural-release acceptance**. The
retained replay explicitly sets both natural-release and production-optimization
acceptance false. Earlier non-collecting900s receipts are not rewritten.

| Private control artifact | SHA256 |
| --- | --- |
| `...-bl1/receipt.json` | `68098e921d41a7991004518b3b0e0b7811f93fff4a7d5c739a74b5c424c3eea2` |
| Native Stop profile | `123b8dd2e4e266bc09f475bd903e48258ba74509773cac221869f93c61cc6df2` |
| Collected profile | `1e4a43d3c8020741d4f11b56681b23a9eca0bcd38f44386513b87d7f8ba44407` |
| Source-bound retained replay | `78e9f2159570f267e69541b97f0c038cffbb7d8607201ed395a8562a130c1f2f` |
| Full host regression log | `400d664dff74ee65d3495765804deceec62ba909227381fb3e3ea1a7a7686a3f` |
| Environment check log | `927dc54cf3029779a26c34174141f60dc5f1772dc0a10675cf8cd6276619c5c6` |
| Final dual-SKU resource check | `72319629f03c95eb76f4d67147bb05b7d2046dc8f7ff5e4ed01fa156211cfc9c` |

The replay rehashes all collector sources and four profiles, checks exclusive
group totals, and executes original active/release validators without changing
their thresholds. Restored=true, test app8450 absent and taint0 are recorded.
This is an ownership diagnostic, not ordinary/performance/public acceptance.
The full frozen `npm test` passes; `npm run check` exits0 with the existing
optional cnpm advisory. Independent final read-only checks preserve both boot
and MiniApp PID/birth identities, taint0 and Orange's unrelated PenChat. Owned
processes/plane/forwards are absent, Y07 PDM is closed and GPU suspended. WPE,
user data, stock modules and system kernel are not changed. No engine/runtime
build is performed, and the20GiB host reserve remains intact.

## Native Backing Source Audit

The subsequent read-only audit binds seven actual current-source files in
`current53-stats-ownership-audit-20261024-bm.json`, SHA256
`fac9abbdb3c771080cb759bdd54cb27f9aaa71d98daacb2e6b51b2dd872cb740`.
`RTCStatsReportPlatform::CopyHandle()` shares the native scoped report;
native ConstIterator also owns a report reference, and RTCStatsCollector can
deliver the same cached report to multiple requests. Counting each handle as a
new complete physical allocation would therefore be incorrect. The inspected
wrapper has no local external-memory accounter, but that alone is not proof
that all process-level backing accounting is absent or that its GC policy is
wrong. A physical unique-allocation size was not measured by this source audit.

The pinned inspector maps `backingStorageSize` to V8 `external_memory()` and
`embedderHeapUsedSize` to cppgc `used_size_bytes`. Neither is whole-process
anonymous RSS. These facts refine attribution; they do not justify charging
estimated bytes blindly, a new global ownership registry or periodic GC.
No backing-accounting/iterator-lifetime change is enabled or accepted here.

## Exhausted Iterator Release, 2026-10-24

The subsequent source fix adds patch0520, not an estimated external-memory
charge or periodic GC. `SyncIteratorBase` retains its iteration source even
after `done`; the actual `RTCStatsReportIterationSource` previously kept its
native report handle until destruction. It now resets that handle only when
iteration is exhausted, with a null guard making subsequent `next()` calls
idempotent. A live report or another unexhausted iterator still owns its shared
backing. Conversion errors and partial iteration do not release active data.

The actual pinned class, not a reimplemented iterator, runs under ASan/UBSan
with native-storage, IDL and Oilpan boundaries mocked. Original code exits6
with `EXHAUSTED_HANDLE_RETAINED`; patched code passes2048 shared/filtered/empty/
exhausted cases plus early abandonment, conversion failure and repeated terminal
calls. Removing exactly the five added lines restores the entire original file
byte-for-byte. This is not whole-Blink/WebRTC sanitization or an exact physical
allocation measurement.

### Built Candidate And Hardware Regression

The fresh54-patch build compiles one object, recreates its archive and relinks
`pen_browser`; GN/Ninja, source/overlay replay, no-test dependencies and ARM64
ABI pass. Actual output SHA256 is
`e2efb4d556acc20f7ec87c7079a65ed226cdde0d96de9787ae088803ede5eca8`,
BuildID `d42a7666e3dda4c5`. The old d087 engine is preserved as a verified
compressed copy with its original producer records in
`/home/ls-jl/dictpen/chromium-artifact-archives/rtc-stats-baseline-20261024-bq`.

New runtime `pen-m150-e2efb4d556ac-c1b51a8fd000ee52` retains696 payloads.
Only the engine and its source/build-bound notice manifest differ from fba;
the other694 payloads, platform, embedder, JSAPI, Mali and official MPP remain
identical. Fresh notice discovery passes274 components/282 original files.
The first audit incorrectly selects the older pre-memory-system profile and is
refused, with no bundle published; the correct existing memory-system profile
is byte-identical to the reviewed one in fba. No profile hashes, license text or
acceptance flags are changed to bypass the refusal.

Independent8450 case `rtc-stats-iterator-y07-20261024-bq1` passes all four real
menu rotations, viewport/corner/multitouch, actual scoped Mali/WebGL,1280x720
H264 file playback and320x180 synthetic H264/Opus/DataChannel RTC. Each workload
is about20s, not a sustained acceptance. Real `getStats().values()` iteration
and report-map codec lookups progress normally. Native MPP evidence remains
required despite redacted webpage hardware fields. Eight retained scanout/color
checks pass; they are not moving-scanline, physical audio or quality proof.
No camera/microphone, Douyin or paid cloud game is used.

Retained replay rehashes the sealed package, source/manifest binding and all696
payloads, then runs the unchanged media/pixel validators. Its initial tuple/list
JSON comparison and cumulative local+RTC-log comparison are rejected. The final
reader normalizes JSON and verifies the exact saved local-log prefix before
checking the RTC suffix; strict low-delay=1 validation is not weakened.

| Private Artifact | SHA256 |
| --- | --- |
| Actual-class source fixture receipt | `d1eb2423f01b407e629b4b4ec0d2df3b08ee54715dc4b4eac470afb0f05af788` |
| Completed engine-build receipt | `3be631722fccf22c6cceb79c2124fdaea43dcb4fe087e2275554b8d1b31dc5dd` |
| Independent GPU AMR | `5a758ad22503697b6711a7ac360a97a0938ed25b7ccbd5723f35733d1c4d114f` |
| Completed Y07 device receipt | `67254b7f44b36cc323a62e0080987706cd79fa8c36b6d381638ce2f421068874` |
| Retained replay | `46ba14ede3e229c1b70b74a556ccaf2ea82ddf886e20199df17bd3be0b0d0e01` |
| Final dual-device observations | `a45f8cbca755c2db208c4b691ba130d959cb22eb39f347f12856aeb0a5e5d3ef` |
| Full host regression log | `8092cb3bf8e87545b65adfe8235687d87e4eab55a67f30d196ddc3a00fe2f8df` |

Archives remain under `/home/ls-jl/dictpen/chromium-artifact-archives/`; receipts
and logs remain under `/srv/wpe-build/chromium-pen/diagnostics/` and `logs/`.
Full `npm test` and `npm run check` exit0, with the existing optional cnpm advisory.
Verified pruning removes602572098B of duplicate expanded stages plus a sealed-
equal126573093B tmpfs AMR, not source/SDK/rollback. LFS pruning is **dry-run
only**:470 old objects cannot be remote-verified including unreachable objects,
so none is removed; current-HEAD LFS fsck passes. The20GiB root reserve holds.

Y07 returns orderly Home and removes8450, browser/Weston/fixture/probes/forwards;
plane75 is disabled, GPU suspended and PDM closed. Original boot/MiniApp273/
birth89/taint0/absent crash counter remain. Orange receives read-only checks,
not this candidate: boot/MiniApp2000/birth1295/taint0/crash1 remain; its previously
observed unrelated PenChat has exited, without a foreign process/plane action
by this batch. WPE8449, user data, kernel and stock modules are unchanged.

**Remaining:** this fixes an unnecessary completed-handle lifetime, not the
entire observed30MiB growth. No unique native-backing charge, RSS saving,
natural-GC improvement, heavy-page speedup, ordinary/long/faulted transport or
public acceptance is claimed. Next compare held exhausted versus partially
consumed iterators on the matched53/54 engines, with shared/live-owner controls
and separately scoped native-allocation evidence before promoting a memory
benefit. Any explicit diagnostic collection must remain one-shot/post-stop,
not a new production GC policy. Full adaptation stays active.

## Held Iterator Controls, 2026-10-24

Four fresh Y07 GPU cases compare the sealed53/54 engines, in the order baseline
exhausted, candidate exhausted, candidate partial, baseline partial. Every case
retains800 real iterator objects from400 fresh reports per peer; report timestamp
uniqueness is checked separately for both peers. The local DataChannel echoes8
messages. No camera, microphone, remote STUN, video or cloud game is used.

The fixture keeps only the iterator and its expected next key, not report
wrappers or returned dictionaries. Exhausted iterators are consumed through
`done`; partial iterators consume one entry. Both peers then close. With those
JS iterator objects still rooted, the explicitly diagnostic controller requests
exactly one inspector collection, records native samples and verifies the
retained objects still return the expected result. Only then are the JS roots
released. This is a controlled ownership experiment, not natural GC behavior.
The profile label `released` means native peers closed, **not** all backing freed.

| Held Objects After Explicit Collection | All Native Samples / Weighted MiB | Stats-Related Samples / Weighted MiB |
| --- | ---: | ---: |
| Baseline53, exhausted | 60 / 3.7500 | 52 / 3.2500 |
| Candidate54, exhausted | 12 / 0.7500 | 2 / 0.1250 |
| Candidate54, partial | 60 / 3.7500 | 56 / 3.5000 |
| Baseline53, partial | 63 / 3.9375 | 53 / 3.3125 |

These are random weighted live-allocation estimates at65536B sampling interval,
one case per cell, not exact native bytes, RSS or whole-browser savings. Each
sample is counted once; synthetic V8 entries are not added. The explicit union
classifier matches a stack containing `RTCStatsCollector`, `RTCStatsReport::`,
`RTCStatsReportPlatform`, `RTCStatsToIDL` or `RTCStatsReportIterationSource`.
It is a stats-related stack category, not a unique physical-report size.
Candidate exhausted still has two sampled related allocations, not zero.

All800 objects remain rooted through collection; first/middle/last iterators are
spot-checked for correct terminal/next behavior. The partial controls remain
populated and those checked iterators continue iteration, supporting the
fix's narrow boundary: only exhausted iterator handles release early. The result
does not establish that the earlier30MiB sustained growth is fixed, a production
memory policy is needed, or heavy-page/frame-pacing goals now pass.

### Reproducible Component Evidence

`native_rtc_stats_iterator_checks.py` adds a bounded opt-in diagnostic, not a new
production path. The existing rotation controller verifies archive role/hash,
uses one native session only and records a component outcome, not four-direction
acceptance. It snapshots11 collector sources; the loopback server allowlists
exactly the four required fixture files. Unit fixtures cover actual controller
guards, queued-GC failure without retry, post-collection iterator verification
and sampler cleanup. The real allowlisted HTTP server runs under ASan/UBSan;
browser/engine sanitizer scope is unchanged.

Retained replay rehashes both sealed packages, all runtime payloads, matching
frontend/launch/JSAPI inputs, the four receipts, three allocation profiles per
case and collector/fixture sources. Symbolization binds each actual module
BuildID to its raw engine and35 matching allocated ELF sections; other modules
remain explicitly unattributed. Native grouping totals are conserved.

| Private Artifact | SHA256 |
| --- | --- |
| Four-case retained replay | `043da073a52178cd706a19deb774921d11424ddb1a666f8e3b632e56c356b768` |
| Baseline exhausted receipt | `e950927d566313997ee05dcc707bbbcaaac286c27481c6aeb5e29ec2c96a36bd` |
| Candidate exhausted receipt | `956f74025a6271b5618d213bba0ed375eb550f48c9d32894ba0a3434a84edf6f` |
| Candidate partial receipt | `6f973c62e87e02476f18083360227c2444ac7200350b1f0c6ba3fcc3211b8d28` |
| Baseline partial receipt | `f24adfbd6538428f473fb338118342ee4bb886fefd9bc1765eb6905aebab2e0a` |
| Full host regression log | `8eaf6e22625eec9041f5720a34be03cbedea335757528d6bf6e3db11600637db` |
| MiniApp check log | `65956ae3be015f043ef83ff9179b7720e7bb1f776c79bdc77096b8478e7827f4` |

Evidence is retained under
`/home/ls-jl/dictpen/chromium-artifact-archives/rtc-stats-held-20261024-br/`;
the replay controller and logs are under `/srv/wpe-build/chromium-pen/`.
All four cases restore the original Y07 host, uninstall8450 and stop sampling,
browser, Weston, fixture and forwarding. No module or production policy changes
occur. Full `npm test` and `npm run check` pass, with the existing cnpm advisory.
After symbolization the318739712B temporary raw baseline copy is removed only
after hashing it and the preserved canonical `.xz` to the same original engine.
No source, SDK, rollback, LFS object or user data is removed. This component
evidence does not promote natural-release, performance or full adaptation gates.
