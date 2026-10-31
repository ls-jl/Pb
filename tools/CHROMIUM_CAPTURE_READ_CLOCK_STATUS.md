# Capture Authority Read-Completion Clock, 2026-10-22

## Reproduced Race

The previous RTC long window in `CHROMIUM_RTP_EVENT_MEMORY_STATUS.md` ends with
host-authority loss, not the memory cap. Its exact rejected read was not
recorded. Inspection finds a genuine independent race: production callers
sample monotonic `now` before `ReadCaptureHost` opens the files. A newer valid
host-scene publication during that IO then looks like future evidence.
This is not proof that every previous revocation had this cause.

The native regression runs the actual production header against real private
files. It intercepts only the `openat("host-scene")` boundary to atomically
publish a later monotonic observation. With the old caller/API, the valid
publication is rejected and the executable exits5. After replacing the API,
the same boundary and acceptance assertion pass. The test does not replace
the validation with a separate model or mutate device authorization files.

Preserved host ASan/UBSan executables under
`diagnostics/capture-completion-clock-20261022-a/`:

- Before SHA256: `dc048b51bacda3412a923d7a669d8a59968fbee45062f9db35d61960a681a890`.
- After SHA256: `e678f71945a60a965ed768d3fb17ce314ed5f22473c95e47ca1e879aa9658a91`.

## Repair And Privacy Invariants

The reader samples its completion clock after reading/closing both files.
Production callers, including the ALSA route-acquisition guard and diagnostic
observer, use the default real monotonic clock. The explicit clock callback is
for deterministic tests; no environment, JSAPI or webpage can select it.
The producer timestamp remains unchanged, never refreshed by receipt time.

The deadline remains500000us, including its inclusive boundary. Actual-reader
tests verify that a snapshot accepted at exactly500000us is rejected at500001us,
genuinely future observations are rejected, the clock runs after the file read,
and BLOCKED, UNSUPPORTED or disabled input still deny access. Existing tests
cover wrong sessions, permissions, symlinks, cache revocations, route ownership
and stream teardown. Focus, foreground, consent, generation, IO permissions,
privacy revocation and the100ms sampling cadence are unchanged.

Five focused permission/route/grant tests and three observer tests pass with
the existing non-PIE ASan/UBSan configuration. This is not whole-Chromium ASan
or physical-device acceptance. The new host-only test is not an engine
dependency or AMR payload.

## Build And Validation Scope

The source-bound engine rebuild uses6 jobs/link1, root46 patches and the exact
WebRTC gitlink/dependency patch from the previous memory repair. New engine
SHA256 `47cd4c81511f2e86481bc63055129c34fcdbec95503b0d0afa028559de7fa6bf`,
BuildID `665f32e79475b010`. The actual11061-target no-test dependency gate
passes. Fresh notice/runtime/AMR and hardware results are recorded below when
complete; do not relabel the earlier failed long window or reuse an unrelated
engine notice bundle.

WPE8449/user data remain untouched. No kernel, boot, DT, GPU module, codec,
memory threshold, refresh, JIT, site-isolation or sandbox policy is changed.
Development GPU packages still require their separate full-delivery and
security acceptance; this clock repair is not that approval.

Fresh source-bound runtime assembly and AMR checks pass, including ARM64 ABI,
dependency closure, original engine/Mali notices and provenance. The bundle
again includes274 components/282 original notice files. Diagnostic AMR SHA256:
`320e50e12518ab06b5bc164603c025f899372b936d09702725cd2e7c13ec2bb0`.
Fifteen non-engine manifest settings/inputs match the previous1fd runtime,
including cooperative backend, driver scope, MPP and memory policy; fixed
JSAPI `9bf57371...` remains unchanged. No new codec or driver is mixed in.

Frozen full `npm test` passes. Log
`capture-completion-clock-tests-20261022-a.log` SHA256:
`dfb23f09cc9d59e4893431061a3055e30c0e7f79b5c279bf223595a281dc6a2f`.
This includes actual-reader ASan/UBSan and existing independent module tests,
not whole-engine sanitizer or hardware approval. Long-run results remain
separate from this host/build evidence.

## Bounded Hardware Read Observation

The explicit120s read-only observer in
`current46-y07-clock-heap900-20261022-a/capture-host-probe.log` completes with
1154 rows, zero denied observations, zero detected timestamp regressions and
zero sampled expired-clear states. Its SHA256 is
`ec11241a41fb4f859fb4fcce6f6598455d1e320e929412b3cdee273bad85efd6`.
First coherent positive-age publication observations have P95=25261us and
maximum48060us, not continuous freshness or input-to-presentation latency.

One coherent admitted row has the actual authority observation4009us newer
than the probe's pre-read clock; the whole independent read pair takes9351us.
The returned authority timestamp equals the separately read scene timestamp,
with CLEAR and enabled input. The old API using that pre-read clock would
reject it as future; the completion-clock reader accepts it. This supplements
the deterministic host counterexample with a real Y07 IO window. Independent
file reads are not an atomic snapshot, and this does not identify the exact
unrecorded read from the preceding failed run or certify a15-minute soak.

## Complete900s Y07 Hardware Result

`diagnostics/current46-y07-clock-heap900-20261022-a/receipt.json`, SHA256
`81cfb425f6b55fab04683c3701a60a416e1ca2b82e35cd4c0887ed4a119c204a`,
passes900.028s/181 raw observations. Independent replay of every observation
recomputes the exact complete summary and released-object verification.
Real camera/PDM feed native MPP H264 encode/decode at640x480,
9.9997/9.9986fps, Opus and a new acknowledged DataChannel heartbeat per sample.
All required pipeline PID/birth identities stay fixed. The10fps track constraint
is unchanged; it is not a browser/display refresh reduction.

| Metric | Actual result |
| --- | ---: |
| Group PSS+SwapPss range, KiB | 331824-364143 |
| SwapPss maximum, KiB | 0 |
| Minimum system MemAvailable, KiB | 429056 |
| Post-warm-up peak memory growth, KiB | 29915 |
| Sustained-window memory growth, KiB | 28215 |
| Sustained GPU/named-DMA-BUF FD growth | 0/0 |
| Peak GPU/named-DMA-BUF FD growth | 1/0 |
| Released total/named-DMA-BUF FD growth | 0/0 |
| Released PSS+SwapPss growth, KiB | 13394 |

The original640MiB group,80MiB system-headroom,32MiB sustained/released and
descriptor/identity guards remain. Released-phase snapshots retain no new
recognized DMA-BUF exports or additional MPP FD ownership. Nonzero memory
growth is not hidden: samples also show natural declines between growth phases.
This is a bounded15-minute result, not zero allocation, universal leak freedom,
an indefinitely flat plateau or a matched ordinary-performance improvement.

Before/after real GPU feature/WebGL pixel checks and actual maps confirm scoped
Mali, with no renderer/browser/zygote Mali loading. Local VP8/H264 recording,
short VP8 RTC and24-frame encoded H264 color checks also pass in this actor.
No raw/encoded physical media is saved. This remains same-browser loopback,
not independent transport, acoustic quality or physical display/video acceptance.

There is no authority rejection during the active long stream. The complete
native log contains one later unavailable-authority warning after the explicit
orderly Home stop of the separately started final source; this is expected
privacy revocation, not a hidden long-stream failure. Do not delete that warning
or claim the entire log has no rejection. Earlier failed receipts remain failed.

## Independent Cleanup And Remaining Scope

`diagnostics/capture-clock-final-audit-20261022-a.json`, SHA256
`66cbaab1650fb1b618126f3b2361d0c3199bc7b622ec408a0dc68bd7e2658cfc`,
checks raw metrics/release objects, current source/probe hashes and real GPU
checks, then reads device state independently. MiniApp273/birth89 and the same
boot/taint0 remain, with no owned browser/compositor/supervisor/helper process,
test app8450 or forward. Camera/PDM/MIC are idle, GPU suspended/utilisation0,
plane75 disabled and camera G_FMT unchanged960x720 NV12. No original module is
unloaded, no kernel/boot/DT is changed, and WPE/user data remain intact.

Sealed AMR/receipts and exact unstripped engine/build inputs are byte-verified
into home archives `capture-clock-20261022-a` and
`engine-symbols-47cd4c81511f`. Verified AMR-identical expanded staging cleanup
removes602016520 logical bytes, preserving source, SDK, canonical runtimes,
rollback and all evidence; root free space remains above20GiB.
`npm run check` returns0 but retains the existing optional-cnpm advisory.

Only Y07 is online and operated. Orange/current-engine parity, wider ordinary
UI/IME/rotation/media/pacing, sustained games, independent/physical media and
public security/source/license gates remain open. Full adaptation stays active;
this result closes only the stated Y07 diagnostic local-capture long window.
