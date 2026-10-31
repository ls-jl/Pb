# Renderer Loss During A Pending Profile Change

## Reproduction And Repair

`profile-crash-baseline-20261016-a` reproduces a lifecycle race in the retained
276 engine. The collector creates only fresh test Profiles, holds its own real
SQLite BEGIN IMMEDIATE writer lock, physically selects LEFT, waits for the
pending code-75 marker, then terminates the sole owned renderer after checking
its runtime executable, role and PID birth. The Profile transaction times out
and returns to DEFAULT, but dismissing the menu leaves black content with no
native Retry/Home surface. The failed receipt and DRM capture are retained.

`PrimaryMainFrameRenderProcessGone` previously returned for pending_restart as
well as closing/exiting. A pending asynchronous operation is not a completed
exit: its database/file write can fail and keep the current WebContents alive.
The handler now records recovery state, invalidates document callbacks and
prepares native recovery even while a restart is pending. Existing menu/control
locking still applies. Callbacks after actual closing/exiting remain ignored.
No automatic reload, Profile rollback workaround, schema change, process-wide
restart or CPU fallback is added.

## First-SKU Hardware Results

`profile-crash-cpu-20261016-a` and `profile-crash-gpu-20261016-a` both pass using
native 960x266 geometry and independent app8450 data:

- The real writer timeout leaves active Profile 1, a healthy quick_check and
  its single original tab. No stale code-75 restart takes place.
- Closing the failed Profile menu exposes the native recovery surface. A real
  physical Retry loads the original fixture again. Browser/Weston/GPU PID and
  birth identities remain unchanged; only the terminated renderer is replaced.
- Mali has actual GPU composition enabled, WebGL progress 38->97 before the
  fault and 53->112 after recovery, and validated GPU/Weston-only Mali maps.
- Home exits orderly in 0.778s CPU and 0.976s Mali. These are individual cleanup
  observations, not comparative startup/frame-latency acceptance.

`profile-crash-normal-regression-20261016-a` additionally passes ordinary CPU
Profile switching: competing LEFT/RIGHT taps commit only LEFT; a later writer
timeout retains LEFT, then a normal retry switches to RIGHT. The supervisor
keeps its identity and Home is orderly in 0.560s.

The opt-in GPU fixture is bounded local WebGL work, not a live site. The
collector records the exact served data-seat SHA256:
`1cf0b34616f3b35180281795c8fe8ea3f4d12ea354efd8588982a9be9ef87e43`.
Neither WPE nor user Profile/Cookie data is modified; no paid game or Douyin is
used. Only suite-owned test data is locked or removed.

## Build And Delivery

- Unstripped engine:
  `7a24f793936dd3a42e58268e404a432abd1e82a773523c09fb90305b8212337d`.
- Stripped engine:
  `38d210d633dbd109b5b2d99f5eb2b4e84fbef2b9b21243477cc6375b6465350e`.
- CPU AMR:
  `a958125054be1c4fd7144cede04369713fdd13f37fdfdf0b6f24375cd77914c8`.
- Mali AMR:
  `311000a67d0da76e1b19efa48e5c851f19b3250d75839883281769a4ebf2bcd1`.

Local jobs6/link1 build, 26-patch replay, 148 audited inputs, 11023 production
dependency targets, ABI/closure/manifest and single-engine archive checks pass.
`profile-crash-npm-final-20261016.log` records the passing full suite including
production-helper ASan/UBSan and both CPU/Mali existing-data refusal checks.
Startup still uses native spawn/supervisor, not run.sh. The new test collector
is not part of either runtime.
`npm run check` exits zero with the existing optional-cnpm/Node warnings, not a
warning-free environment check.

`profile-crash-gpu-cleanup-20261016.json` verifies owned processes, plane75,
modules, IPC, forwarding and test installation are released before normal
recovery; stock MiniApp and kernel taint zero are verified afterward. The
hash-checked stage prune removes twelve exact AMR duplicates (1596487266 logical
bytes, zero mismatches), retaining sealed AMRs, runtimes, source and all evidence.

## Boundaries

This proves the failed code-75 transaction crossed with controlled primary
renderer termination, not all possible restart faults. A successful choice
crossed with renderer loss, pending 72/73 failures, actual OOM, GPU/decoder loss,
every direction/theme/locale, another SKU, general IME and comparative performance
remain separate gates. Earlier 276 ordinary/media/child-failure results are not
silently promoted to this new engine. WPE remains default and the complete
adaptation/public-release goals remain active.
