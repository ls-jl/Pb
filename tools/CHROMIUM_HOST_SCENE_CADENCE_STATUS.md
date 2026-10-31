# Host Scene Completion-Throttle Repair, 2026-10-22

## Reproduced Production Defect

The100ms JS heartbeat did not imply100ms UI observations. `Observer::sample()`
also throttled requests against the **completion** timestamp. A request at1000,
UI completion at1010 and next caller tick at1100 leaves only90ms since completion,
so that tick was skipped. The next observation waited until the1200 tick. This
is an avoidable publication gap, independent of whether the framework actually
stalls long enough to require capture revocation.

A regression executes the actual production Observer and fails on the old
header at the skipped1100 request. The repair lets callback subscribers use
their existing caller cadence, retaining one UI read and one callback in flight.
Poll-only keyboard/status clients retain the original100ms cache interval.
The tests also cover burst requests, latest visibility, failed posts/reads,
session replacement, teardown and delayed callbacks. A callback delivered501ms
after observation is still stale. No new thread, perpetual native timer, old
timestamp renewal or capture-resume exception is introduced.

This fixes a measured scheduling defect, **not arbitrary UI/JS stalls**. The
500ms native expiry, real foreground/keyboard/control-center checks and explicit
consent/reconsent remain authoritative. The earlier failures in
[the Renderer attribution report](CHROMIUM_CAPTURE_RENDERER_MEMORY_STATUS.md)
are preserved, not relabeled as successful tests.

## Artifact Isolation

The fixed JSAPI builds with the existing ARM64 GCC toolchain and passes
`GLIBC<=2.36 / GLIBCXX<=3.4.29` checks plus source/binary manifest verification.
Only JSAPI and its AMR manifest differ from the previous100ms candidate; ZIP
comparison proves all694 runtime payloads and generated MiniApp JS identical.

| Artifact | SHA256 |
| --- | --- |
| Baseline AMR | 27b2c2c53f3b6940971140026e184f02fe3f6adb6b81a000c1d8abee4ee06990 |
| Fixed AMR | 02b44831095b03c31e520664637afa41c92ba3763ae931c2195ce1f9ada28fd4 |
| Fixed JSAPI | 9bf57371925399da223233a18fa4a16bd4702aa50ee4ab7f8937f79424fbb942 |

The fixed sealed AMR, native library, source manifest and package/runtime
receipts are retained under
`/home/ls-jl/dictpen/chromium-artifact-archives/host-scene-eager-20261022-d/`.
Engine `d7ec285a...` and backend `3bdab524...` remain unchanged. This is a
development GPU/scoped/system-ask capture package, with explicit diagnostic
endpoints and1800s lifetime, not an ordinary/public release. No driver, kernel,
media protocol, memory-policy, site-isolation, JIT or refresh change occurs.

## Hardware Evidence

Both collectors use Y07, real camera/mic and native H264/Opus loopback, the same
60s v2 active/released limits and read-only heap/object/host observation options.
Their private receipts and observer logs remain under the diagnostics root.
The observer reads files every20ms for at most120s; it cannot grant authority.
First-seen age is not continuous freshness or input-to-photon latency.

The fixed case completes60.054s/13 samples, encode/decode9.991/9.974fps at640x480.
Its sustained group growth is19783KiB and released growth3970KiB, with zero
released FD growth, no new recognized export and no retained MPP handle.
Receipt `current46-y07-scene-eager60-20261022-d/receipt.json` SHA256:
`583d32408605bcedafd4744b8dfd7fdbc83be0daa934d2301248e15e663cd3a9`.
The independent observer records1153 new fresh publications, first-seen age
P95=24528us/max53915us, zero observed regressions/expired-clear samples. The
browser log has no authority-expiry line in this bounded case. These are not
15-minute, independent transport, physical image/acoustic quality or broad
performance results. Renderer native-memory attribution remains open.

The unchanged-JSAPI control also completes60.106s with all original gates.
Receipt `current46-y07-scene-control60-20261022-d/receipt.json` SHA256:
`73791de836b21c3aa3a12bf8ea922d646d679e1917c0ec957ad867588fcbfc4f`.
It retains zero additional recognized exports/MPP handles after release.
Independent revalidation recomputes both raw media summaries and release gates.

| Bounded Observer Result | Control | Fixed |
| --- | ---: | ---: |
| New fresh publications | 578 | 1153 |
| Observation timestamp gap P50, us | 206000 | 103000 |
| Observation timestamp gap P95, us | 224000 | 119000 |
| Observation timestamp gap maximum, us | 414000 | 337000 |
| First-seen publication age P95, us | 25503 | 24528 |
| First-seen publication age maximum, us | 138805 | 53915 |
| Observed expired-clear samples | 0 | 0 |

Gaps use consecutive distinct coherent CLEAR timestamps, without summing
overlapping counters. First-seen age and publication gap are different metrics.
These are one fixed-then-control diagnostic pair, not three randomized
performance repetitions. They confirm the avoidable half-rate effect; neither
short run proves that long-run stale revocation is eliminated. Full900s
acceptance remains open, including the separate Renderer memory-growth gate.

## Orange Ordinary Regression

A separate ordinary GPU app8450 package uses the same fixed JSAPI, with no CDP,
capture endpoint, fixture server, startup URL or diagnostic deadline. AMR SHA256
`09464c30f7a932b75e23ffe644982bc2c3422417f7aec4d6f7911e8a4d1fffed` is retained
under `chromium-artifact-archives/host-scene-ordinary-20261022-d/`.
The measured Orange actor admits only its explicit same-boot original module
ownership receipt and existing-device-only policy; it never loads/unloads them.

Ten actual scoped-Mali frame starts and registered-Home exits pass, preserving
the seeded eight tabs, navigation stacks, two Profiles, history/bookmark/settings.
Ready takes2.333-3.684s and Home cleanup1.078-1.275s. Post-warm-up whole-host
PSS+SwapPss growth is1224KiB/+0FD; minimum sampled headroom135652KiB. Summary and
source hashes are independently rechecked. Receipt
`scene-eager-ordinary-orange-20261022-d/receipt.json` SHA256:
`d25967524987ef377dc0fff26647622213dfbecb9fe0fb9efc2e474737dd95d0`.

Final live reads preserve MiniApp3045/birth1391209, boot and taint4096, idle
original modules, suspended GPU/utilisation0 and disabled owned plane75. Fresh
app8450/owned processes are gone. MemAvailable returns to257552KiB, but SwapFree
remains0; no foreign memory reclamation/reboot occurs. This blank-page lifecycle
pass does not resolve Orange's high parent residency or renew its failed GPU
camera/media/headroom acceptance. WPE and all user data stay untouched.

## Verification And Retention

Full `npm test` passes, including the actual production Observer/scene
ASan/UBSan cases. Full-suite log `host-scene-regression-20261022-d.log` SHA256:
`d30c647c5a496579498b62207f7cac6c946315917cc45ea08bddd8890f1e2efd`.
The standalone four-case observer suite also passes using the repository's
non-PIE sanitizer configuration. An ad-hoc PIE ASan launch produced recursive
signal output and was explicitly killed; it is not a passing test or a device
failure. No sanitizer/toolchain installation is used to hide that observation.
`npm run check` exits zero with its existing optional cnpm advisory.

Independent final Y07 checks bind the actual collector/probe sources, preserve
MiniApp273/birth89, boot and taint0, and find suspended GPU/utilisation0, closed
camera/PCM/MIC OFF, unchanged960x720 format, disabled owned plane75, absent fresh
app8450 and no owned processes/forwards. No WPE/user-data/kernel/module change
occurs. Source, SDK, canonical runtime, rollback and raw positive/negative
evidence remain. Byte-verified pruning removes1202931232 logical bytes of AMR-
identical expanded diagnostic/ordinary staging, followed by their archived-
identical ZIP duplicates. The separately archived native library/manifest also
match before their temporary copies are removed.
