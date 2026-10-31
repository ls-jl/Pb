# Alpha Phase Timing, 2026-10-22

## Scope And Decision

Diagnostic follow-up to `43fa1c3`, **not a performance fix or promotion**.
Tracefs is absent on measured Y07; no kernel mount/configuration, perf override,
driver or scheduling change is made. The complete reader still runs; no pixel
sampling, cached CLEAR, relaxed freshness or reduced refresh is introduced.

The new evidence separates full worker scanning from reply handling. It does
not supersede failed gesture/performance gates or justify replaying rejected
NONBLOCK, clock or worker-count experiments unchanged.

## Protocol And Measurement

`alpha-v2` uses a distinct magic/version and88-byte reply; request remains72
bytes. Producer and consumer, supervisor marker, common wire/time headers,
build manifest and collector are bound together. Old/mixed v1 is rejected.
Parent send time is captured before send for alpha only, so producer timestamps
cannot legitimately precede it. The old copy protocol is unchanged.

Each valid reply records receive, mapped, READ START complete, scan complete,
READ END complete and unmap/close complete on CLOCK_MONOTONIC. Optional thread
CPU time covers the worker interval. Missing, backward or excessive CPU samples
become explicit unknown/null; they are not zero or grounds to disable valid
input. Missing/backward monotonic phases fail closed with paired cleanup.

Client validates sequence, framing, all phase order/bounds, scan identity and
known CPU bounds before exposing a diagnostic observation. Expired output
decisions remain zero; the observation is separate, with no alpha decision.
Existing200/30ms freshness,200/100ms resource limits and100ms input-chain/two-
recheck cap remain. No timestamp is used to grant new authority.

A512-entry RAM ring collects only explicit diagnostic windows. Actual C
serialization happens after stop, not per-frame file IO. The Python collector
checks the same window, monotonicity, sequence, expiry and capacity, preserves
unknown CPU and refuses incomplete/mixed data. Client roundtrip excludes the
parent's plane/import/map/READ setup and final cleanup; it is not input latency.

## Tests And Build

Actual producer/client ASan/UBSan tests cover malformed/old packets, invalid
phase order/future times/CPU, all six monotonic failure points, optional CPU
failures/backward/excess values, paired READ cleanup and source immutability.
The actual worker/client/C serializer/Python reader completes32 jobs. Actual
ring tests cover capacity, bad records and null CPU serialization. Existing
source-owner, retirement,18 Wayland recheck, supervisor and copy tests pass.

Full frozen `npm test` and `npm run check` finish before device testing; the
latter retains existing cnpm/Node advisories. Preliminary clock-wrapper compile
and old version-fixture errors were corrected before the frozen full run.
Thirty code/test inputs remain unchanged after build and device capture.

Under `/srv/wpe-build/chromium-pen`:

| Artifact | Identity |
| --- | --- |
| Source snapshot | `diagnostics/alpha-v2-source-inputs-20261022-a.json`, SHA256 `a6e66671436a3528273113d65e3ee7924b9b31ff5571dd22763210c580efe5dc` |
| Full host log | `logs/alpha-v2-host-tests-20261022-a.log`, SHA256 `53338cb0b5f7d1d018d193c9721993781eaa6a1749d16868a683ed2739cc412f` |
| Backend | `platform-alpha-v2-20261022-a/pen-backend.so`, SHA256 `0e9d81648215e344cd85738f3c9bf6679c249eda8e12236b9f292255ae7b50a4` |
| Component | `build/alpha-reader-ce88ac347ce00a51`, reader SHA256 `53a36e1eaf02cbd48d25ab8352d31269b7f01bf6354a16e19674a055d908070b` |
| Runtime | `runtimes/pen-m150-03f1c8d8fd6f-710fdc8a4e8b5475` |

Engine03f1/JSAPI9bf5 remain unchanged. ARM64 ABI/source/manifest/dependency checks
pass; no Ninja/engine rebuild. A preliminary wrong-runtime package invocation
stops before staging/device access; final sealed packages below use the verified
runtime. Copies plus both receipts are preserved at
`/home/ls-jl/dictpen/chromium-artifact-archives/alpha-v2-20261022-a`:
functional AMR SHA256 `634e3357ed72285aef326624d94b74b608791fdf55313e2860ef39d998163926`;
physical AMR SHA256 `27fbc4b8c5ca76acaf3207f342bceb043317b0eb7929f316b4afb2c299f8f806`.

## Real Y07 Evidence

Same stock Y07/boot a352f245, MiniApp273/birth89, taint0 and built-in Mali.
`alpha-v2-hostscene-y07-20261022-a` passes retained hole/WebGL/scoped maps,
multi-touch/triple-pair and control-center isolation/recovery. Receipt SHA256:
`86f5ef6dce181f8fbeb35b7cb5c987209c5ee79de3df4735fd49e618f1b25797`.

The heavy fixed physical trial **fails**:12 guarded injections yield10 starts,
10 ends and zero DOM cancels; two missing DOWNs are not excused by balanced
received contacts. The111 valid observed replies contain21 expired results;
all111 have usable CPU samples. Per-job phase distributions are:

| Phase | P50 | P95 |
| --- | ---: | ---: |
| Send to worker receive |0.121ms|0.945ms|
| Validate/map |0.243ms|0.335ms|
| READ START |0.181ms|0.205ms|
| Full scan |16.481ms|20.301ms|
| READ END |0.180ms|0.197ms|
| Unmap/close |0.245ms|0.344ms|
| Completed to parent observation |1.035ms|15.109ms|
| Worker wall |17.367ms|21.170ms|
| Worker CPU |16.852ms|18.248ms|
| Whole client roundtrip |19.221ms|32.863ms|

Percentiles are not additive. CPU overlaps wall. Send/reply intervals combine
IPC, syscall and scheduling, and non-CPU wall is not scheduler delay alone.
Observed replies exclude still-pending work at stop; no complete job census or
physical input-to-pixel claim is made.

Aligning those111 reply-wait intervals with actual frame call spans finds91.10%
of their combined wait overlapping synchronous presentation calls, plus3.19%
overlapping renderer calls. For21 expired replies, presentation-call overlap is
98.47%. That main context cannot dispatch replies while inside these synchronous
calls, but the overlap does not prove that a particular commit-mode change
improves pacing. Read the preserved [failed event backend experiments](CHROMIUM_NATIVE_PERFORMANCE_STATUS.md#archived-event-driven-backend-experiment)
before proposing a new submission path. Mapping/sync alone are not the dominant
worker cost; full scan and reply handling both require attention.

Physical receipt SHA256:
`9758867b29eec52d5885b0b7a3b84c650f70ddf60ca5a0f37e29ca52b9d49cd1`.
Independent audit `diagnostics/alpha-v2-final-audit-20261022-a.json` rehashes
thirty inputs and696 archived runtime files, replays the actual log parser,
checks111/21 counts and computes interval overlap from original frame records.
SHA256 `dc6fd35159f9fd3b9c5b8ac2e5e65e20c25614bb9a03cad62b13bf65c5d3008d`.

## Cleanup And Open Gates

Both actors remove8450 and restore MiniApp. Independent final reads show no
owned Browser/Weston/reader/forward, sole MiniApp DRM master and suspended/zero
GPU. No kernel/module/firmware, WPE8449, user-data, swap or refresh change.
Orange is absent; no phone, live-site or cloud-game test occurs.
Only archived-AMR-identical package expansion is pruned; canonical source,
SDK/runtime, evidence and rollback packages remain. No default is promoted.

Next changes must reduce actual full-check cost and/or demonstrated main-context
blocking without stale authorization, premature buffer release or weaker
gesture/pacing criteria. Exact-current controls, workload equivalence, full
four-direction physical input, second SKU and sustained regressions remain open.
