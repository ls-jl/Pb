# Readiness-Driven Copy IPC

## Scope And Defaults

Base `0dc3600`, 2026-10-20. The production copy client now separates submission,
readiness completion and process retirement. The blocking compatibility API
uses that same state machine instead of maintaining another protocol loop.

**This is not yet nonblocking browser input admission.** `pen-input.c` and
`pen-visibility-copy.c` still call the synchronous reader/wrapper; source cache
sync, initial spawn, target sync and alpha scanning are not moved off Weston's
loop by this batch. The new API is necessary preparation for that change, not
a claim that scroll latency or the67ms pacing tail is repaired.

Default visibility remains direct. No engine, refresh, JIT, site-isolation,
driver, media protocol, CPU-fallback or user-data policy changes. The previous
copy experiment's page-P95 failure remains unaccepted.

## State And Ownership

The worker wire layout/version stays v1. Only the diagnostic evidence rows
become version2, so parser versioning must not be confused with service ABI.

- `submit()` returns `PENDING` after sending exactly one request; it never waits
  for its reply. `BUSY` preserves the existing sequence, borrowed socket, pins
  and deadline, even if the attempted replacement has different buffers.
- The caller watches `fd()` and arms the absolute monotonic `deadline_ns()`.
  `complete()` performs a nonblocking receive. `EAGAIN/EINTR` retain `PENDING`
  and do not extend the deadline. There is no new polling thread or queue.
- `READY` is delivered exactly once, after matching sequence/version/status,
  no returned FDs and valid completion-time clock. Further completion is
  `IDLE`. Borrowed watches must be removed before submitting another request.
- Clock failure, reversal, expiry, malformed/stale reply, EOF or cancellation
  retires the worker. A timeout is not proof that copying stopped.
- Source/destination duplicate FDs remain pinned until a valid completed ACK
  or confirmed child exit. `retirement_fd()` exposes the borrowed pidfd for an
  exit watch; missing pidfd needs bounded retirement polling. PID reuse or
  ECHILD alone cannot authorize release. No failure respawn is added.
- Existing200ms first/30ms subsequent deadlines and the bounded fail-stop
  destruction contract remain. These are failure limits, not latency promises.

Malformed ancillary/truncated messages now set `EPROTO`; a stale `errno=EAGAIN`
must not disguise a protocol error as an incomplete nonblocking read. All
received FDs are still closed on rejection.

## Actual-Source Host Tests

`test_copy_worker.sh` compiles the real client and worker under ASan/UBSan with
an explicitly host-only RGA boundary fixture. The old synchronous cases remain.
New cases cover:

- Closing submitted descriptor numbers while their duplicate pins remain live.
- `BUSY` through both APIs, one completion, idle/reset and constant deadlines.
- Injected receive EINTR, malformed-message EPROTO and stale duplicate ACK.
- Five hung requests while25 independent timerfd callbacks continue; fake
  clocks make expiry assertions deterministic, not a host timing benchmark.
- Clock error/reversal/deadline both before and after receipt of a valid ACK.
- Cancellation/HUP, retained pins through unconfirmed reap, and complete FD
  accounting. An old ACK cannot free the next request's pins.

These prove client-state behavior, not GPU driver completion, Wayland callback
integration or touch-to-photon latency. The actor now uses the shared strict
candidate verifier rather than a second weaker receipt validator.

## ARM64 Artifacts And Private-Buffer Test

Source-bound candidate below `/srv/wpe-build/chromium-pen/build/`:
`copy-worker-0128568d300a2f9a`. It binds220 source/header/compiler inputs,
official RGA headers and the unchanged pinned RGA library. No ABI mock enters
the candidate. The earlier `fe3dde41...` build is superseded before deployment,
not silently reused after source edits.

| Artifact | SHA256 |
| --- | --- |
| Worker | `5da5b5d834926822094a605c8284f570f22f89c441e5bd79f65b6fb5f9632068` |
| Device probe | `df7e52960d510d71bbb0d8009fe4313358a778a3803e1183630999451549c04b` |
| Isolated backend | `1e0910ad98a68533a1337399cb68be652d806df3c17e3d280c9dbb4c8acc30e0` |

Y07 `y07-readiness-worker-20261020-a/receipt.json` completes three finite
private-buffer processes. There are54 full-pixel/source-preservation checks
across568x1210,1210x568 and960x266;27 use caller-driven readiness and27 the
compatibility wrapper. Every worker remains neutral, without Mali mappings.

Each process then pidfd-stops **its own worker before a new request**, observes
a fixed-deadline timeout, confirms worker exit, checks pin release and refuses
respawn. This is real process/socket retirement, not an injected kernel hang or
proof of interrupting an already-running RGA job.

The three native component means are7.99/7.94/7.94ms for direct scan+sync versus
3.72/3.76/3.79ms for mixed wrapper/readiness copy plus cached scan+sync. They are
not a matched A/B, browser speedup, input-admission or performance acceptance.

The probe does not install an app, take DRM master, commit a plane or inject
touch. The original MiniApp remains sole master; RGA imports/requests return
to0, owned processes/files are removed, taint/crash state unchanged.

## Browser Compatibility And Nonacceptance

Runtime `pen-m150-8577019d4709-c96f6b26` and AMR `miniapp-nnodifx3` bind the new
isolated backend/client and worker. The engine stays byte-identical at
`5f384c8e...`; JSAPI remains `269ee328...`. No Chromium Ninja rebuild was
needed. Native artifacts pass the ARM64 ABI/closure checks during assembly;
the package is source-checked and excludes WPE and the disputed decoder plugin.

The first actor `y07-readiness-browser-20261020-a` **fails and is retained**:
the screen had been powered off before the trial. Framework scene stays blocked
while permission/ready files exist, so input readiness correctly refuses it.
It restores resources; it is not a browser acceptance sample. Read-only sysfs
then confirms power4/brightness0. The verified `evdev_wake_key` sends one short
DOWN/UP pair to the named power device, observes power0 and removes itself.
It does not write settings, backlight or input authority. The native firmware
screen-state protection is not bypassed or relaxed.

With the display awake, `y07-readiness-browser-20261020-b` completes all four
directions, native corner/multitouch checks, stopped color/circle pixels,
progressing WebGL and actual scoped Mali mappings. There are three20-second
dense windows per native/landscape layout, all retained with PSS/SwapPss/CPU
samples and final image checks:

| Three-window summary | Native portrait | Relative90 landscape |
| --- | ---: | ---: |
| Median actual page updates |28.73fps|29.34fps|
| Median page interval P95 |50.80ms|34.70ms|
| Median KMS interval P95 |67.52ms|67.49ms|
| Maximum sampled PSS+SwapPss |333.22MiB|325.53MiB|

This is a compatibility regression, not a same-session/order-controlled A/B
or input-latency measurement. It still uses the synchronous wrapper on Weston.
The absolute pacing gate fails; no smoother rendering or performance promotion
is claimed. Static pixel checks do not prove every physical scanout is tear-free.

`npm test` completes on nine frozen native/collector/test inputs, including
actual-source ASan/UBSan. `npm run check` exits0 with the old cnpm advisory;
pre-existing skipped platform cases are not device acceptance. Full-suite log
SHA256: `bdbe7cb14a4648f8bac172ba47e531f12ebeeb3967941efed3398e62f4710f74`.

The source-matched default **build stage**, not installed WPE, now contains the
tested backend. Its earlier `66b330b4...` stage is retained at
`rollback/platform-pre-readiness-client-20261020-a`. An initial inventory guard
refuses an extra old diagnostic before mutation; the resumed update explicitly
preserves that `touch-injector` rather than deleting it. Future assemblies still
default to direct visibility unless separately given the sealed copy capability.

Both original MiniApp identities remain; primary54 stays active and75/89/103
are disabled, each MiniApp sole DRM master. RGA request/import counts return0,
MPP summaries are empty, all exposed PCM endpoints closed, kernel taints0.
Y07 crash counter stays absent and X7's pre-existing1 is unchanged. No owned
browser/worker, test8450, transfer or forwarding remains. Stock modules, WPE8449
and user data are untouched. Verified duplicate package expansions release
574,627,442 logical bytes; the sealed AMR and evidence remain.

Private receipts under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Receipt | SHA256 |
| --- | --- |
| `y07-readiness-worker-20261020-a/receipt.json` | `f48f8f7301bc866c0822ee9ff8d9da59675b08ed265fc35ee8fd67099760c13e` |
| `y07-readiness-browser-20261020-b/receipt.json` | `7a1a28513838fd1dcd4c14fd4271f6491d3bebb4c39cc8f745a0a4ce387471ba` |
| `readiness-final-devices-20261020-a.json` | `63a6745c9a62f057dd808db5c957a4adb5b6117940fba4400f6bd9b307f47ce6` |
| `readiness-batch-audit-20261020-a.json` | `bef7b5a655c1e03500b144eb20ee9e37ca0be5b9ecadb039a0fb1be1db59b740` |

## Next Integration Gate

Use the new readiness/deadline hooks in the visibility reader, then in native
input admission. Preserve complete ROI/opacity validation, source and target
sync leases, fresh DRM object identity and completion-time permission/scene
authority. Pending raw contacts must not be lost, replayed after cancellation,
or burst into stale scroll. One bounded request and correct DOWN/MOVE/UP/CANCEL
ordering are mandatory before actual-browser latency comparisons.

Do not enable a new default from component tests. The absolute pacing/input
targets, broader media/IME/capture matrix, X7 GPU kernel, public dependencies
and security gates remain open. Official header revision is not asserted as
the existing RGA binary's source revision or redistribution approval.
