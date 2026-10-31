# Chromium Input Queue Deferral Evidence

2026-10-23 follow-up to the
[same-backend input-phase control](CHROMIUM_GPU_ALPHA_STATUS.md#same-backend-control-and-input-phases-2026-10-23).
This batch adds diagnostic evidence, not a scheduling fix or performance promotion.
The full Chromium adaptation goal remains active.

## Production Source Boundary

`chromium/patches/0470-observe-input-queue-deferral.patch` adds
`Pen.InputQueueDecision` under the existing `input.scrolling` trace category.
It is collected only during an explicit trace; ordinary execution does not read
the additional queue/clock fields. No new polling, persistent counters, log IO,
driver/refresh/memory/media change or dispatch-mode override is introduced.

Each observation records the actual queue-head metrics ID (including an explicit
presence bit), original-event timestamp, renderer arrival, clock observation,
queue size, dispatch mode, hit-test state and BeginFrame identity/geometry.
Queue coalescing/resampling can change the event timestamp without changing the
original metrics ID or arrival; do not use nearest-time matching or claim every
coalesced original was observed. Reasons distinguish arrival-after-deadline,
late hit-test reply, pending main-thread hit test, frame alignment, sample-time
deferral, BeginFrame delivery and actual queue-pop/resample-dispatch sites.

Actual-source tests reconstruct the two files from pinned upstream
`d3091a1912a6669eb7bf4afac17352c9c314b04d`, apply the patch and compare the staged
files. Removing only the trace method/declaration/calls must reproduce upstream
byte-for-byte. The real readiness method runs under ASan/UBSan over256 combinations
of category state, empty queue, hit test, frame alignment, event type, sample time
and readiness. Original/candidate fingerprints match. The real trace helper also
tests disabled/empty fast paths, missing metrics, valid zero IDs, frame identity
and clock reads. Platform/trace APIs are stubs; this is not whole-engine ASan.

The actual49-patch ARM64 engine is rebuilt with6 jobs/link1. The production
dependency gate covers11061 targets; full `npm test`, source replay, runtime85-ELF
ABI/closure and packaging checks pass. CLI check returns0 with existing cnpm/Node
advisories; it is not warning-free. Notices are freshly bound to this engine and
the resource pack (274 components/282 original files), not borrowed from the old
binary or a legal/public-release approval.

## Actual Y07 Observation

Only `7G12000010905426` runs: AArch64 stock5.10.160, measured568x1210/framework180,
built-in Mali. The same backendF, licensed driver, JSAPI9bf5, scoped Mali loading
and explicit gpu-v1 visibility reader remain. No KO/module/system change occurs.

Four-direction hole/geometry/touch/WebGL/scoped basics pass. The native heavy
window records12 starts/12 ends/0 cancels,16826px realized scroll,18.176 pagefps,
101.3ms page-interval P95,349 KMS frames and34.097ms KMS-interval P95. Gate-call
P95 is5.747ms. Exact display links cover12 first/98 regular/309 inertial updates;
generated-to-KMS P95 is131.347/146.953/135.754ms respectively. This instrumented
single window is not an equal-work A/B, optical measurement or performance pass.

| Actual queue-head reason | Observations |
| --- | ---: |
|Direct queue dispatch|88|
|BeginFrame delivery|336|
|Resampled queue dispatch|345|
|New arrival after deadline|67|
|MISSED-frame deadline return|0|
|Main-hit-test / frame-alignment / sample-time wait|0|
|Late hit-test reply|0|

Exact metrics ID, owning compositor thread and containing EventLatency root bind
observations to419 joined inputs. Another21 decisions have no joined root and
remain unassigned, not assigned a nearest event. These counts do not prove that
the zero-count branches never execute on other pages or trials.

The longest ordinary input's renderer-compositor queueing stage is71.644ms;
processing is0.111ms. Its queued head
is observed only when NORMAL BeginFrame1337 arrives, then resample-dispatched;
dispatch mode4 is upstream `kDispatchScrollEventsUntilDeadline`. No prior
MISSED/hit-test/frame-alignment rejection is recorded in that interval. Observed
same-thread toplevel scopes cover4.964ms of the queue span. The rest is **not**
proven idle, OS scheduling delay or GPU work. Renderer arrival is not a measured
InputHandler queue-admission boundary: this trace does not prove the entire
71.644ms was spent inside that queue, rather than partly before its entry task.
This sample does not justify
disabling deadline, hit-test or alignment safeguards. Next correlate BeginFrame
supply/subscription, outstanding-frame ACK and presentation backpressure to the
actual renderer/frame sink before changing scheduling. Do not repeat unchanged
NONBLOCK/finish-clock/RGA experiments seeking a passing sample.

Trace timestamps and annotation clock reads are distinct boundaries: their signed
skew spans -548..6963ns here and is preserved, not ordered or clamped. An initial
offline-reader assumption that trace time must follow the annotation was refused
before a report; the corrected reader retains this signed field. No existing
full-pipeline CPU/wall guard is changed or bypassed. Input/phase analysis still
does not certify shader, worker CPU or optical timing.

## Bound Evidence And Cleanup

All paths below are under `/srv/wpe-build/chromium-pen`:

- Frozen13 inputs: `diagnostics/input-queue-trace-source-inputs-20261023-a.json`,
  SHA256 `6ba480c7b8094016171dedb57f35e07d90a12f225d6e713562e22a7d01231b9d`.
- Full host log: `logs/input-queue-host-tests-20261023-a.log`, SHA256
  `ea11bd764fc869f5f037488a5bf3b4de506ca637af8bd93a59acf26c37b6cef6`.
- Actual engine SHA256:
  `b4f9490990c7409ce8e1fbbb0d04fe1bdfbf0e2b80205fe7494d8c1c87823217`.
  Runtime: `runtimes/pen-m150-b4f9490990c7-9b0f84830d0b83c5`.
- Device receipt: `diagnostics/input-queue-trace-y07-20261023-a/receipt.json`,
  SHA256 `d5e44712cddf44501f0b7229dc0a6bc763ca9e3b8c704108a6ad1dca12a47b92`.
- Phase/decision reports: `diagnostics/input-queue-input-phases-20261023-a.json`
  and `diagnostics/input-queue-decisions-20261023-a.json`. The latter retains
  queries, actual rows, reader/raw-trace hashes and unassigned identities.
- Independent source/engine/package/raw-log/report/live cleanup audit:
  `diagnostics/input-queue-final-audit-20261023-a.json`, SHA256
  `f8d0ec653d8cba99a6bd59675739c060495d984b018cf5e4216f366cb766bae0`.

The tested AMR and both source/package receipts remain in
`/home/ls-jl/dictpen/chromium-artifact-archives/input-queue-trace-20261023-a/physical`;
AMR SHA256 `e0034fd7368361ef0f5a7d40576c29f3f0f3293290f1f6fdb7f08b13c99435ce`.
The first archive lacked the workload query and was refused **before device
access**; it is separately sealed and not relabeled as tested. System Python
lacks elftools; actual assembly/verification uses the existing build venv.

Home reports session-matched `host_stop/143`, orderly shutdown. Independent
reads preserve boot and MiniApp273/birth89/taint0, no owned8450 executable or
forward, sole MiniApp DRM client, plane75 released and GPU suspended/utilisation0.
Two verified staging prunes remove1,204,284,864 logical bytes; a concurrent prune
is refused by its lock, then retried only after the owner completes with a new
receipt. AMRs, runtime, source, SDK, evidence and old engine rollback are retained;
root reserve remains30GiB. WPE8449/user data remain untouched. Orange is authorized
but absent; never unload its retained legacy kbase/helper. Broader performance,
ordinary/media/IME, sustained, dual-SKU, security and public-delivery gates remain.
