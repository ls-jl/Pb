# Update Controller Host Audit

Snapshot: 2026-11-02. Only test/audit files were added. Production files and
pre-existing dirty changes were not edited by this test task.

## Run

```sh
python3 chromium/tests/test_update_controller.py
python3 chromium/tests/test_update_controller.py --case 'deadline_*'
python3 chromium/tests/test_update_controller.py --case live_guest_report_not_purged
```

Requires the existing Chromium 150 host compiler, module PCM, base archives and
their pinned Rust/C++ dependencies. Override `--source` and `--out` if needed.
No dependencies are downloaded or rebuilt. Missing prerequisites are errors,
not successful skips. Compiler/linker outputs and private fixture files are in
a disposable temporary directory. Core dumps from failing assertions are off.

The runner executes cases in separate processes and returns nonzero for any
failure or timeout. There are no expected-failure exclusions. It fingerprints
production inputs and rejects a run whose source changes during execution.

## Last Result

77 cases executed: **77 passed, 0 failed**, exit status 0, against the frozen
controller including silent Shutdown before Cancel and the enqueue-reply upload
generation fence. The preceding 68- and 74-case suites also passed independently.
Controller source SHA256 for the full 77-case run:

```text
1aeb131201299872bc15279647afde8be0081c434092c5dc870957195812fe81
```

This final rerun also includes the bounded-span read required by production
code-generation checks. No new defect was reproduced. The previous
64/68 result is historical: its four failing regressions now pass without
changing their expectations or adding exclusions:

| Case | Previous defect | Verified current behavior |
| --- | --- | --- |
| `daily_same_session` | No subsequent automatic request in a continuously running session. | The next check starts at the 24-hour boundary, not earlier. |
| `cancel_deferred_manual` | The initialization reply consumes an already-cancelled manual action. | `Check(); Cancel();` before initialization completes leaves no pending request. |
| `cancel_before_upload_preparation_reply` | A queued `Storage::NextReport` reply starts a POST after cancel. | The old reply starts no POST; the report is retained and a new explicit ready notification can resume upload. |
| `cancel_before_upload_status_reply` | A queued status-storage reply restores retries after cancel. | The completed attempt's failure status is saved, but no retry starts at its deadline. |

The controller author's fixes add `ScheduleAutomaticCheck`, clear
`manual_pending_` on cancel, and fence upload callbacks with independent
`upload_generation_`. The subsequently fixed `CatalogComplete` enqueue reply
is covered by two additional cases, alongside four neighboring regressions:

| Additional case | Verified behavior |
| --- | --- |
| `daily_rescheduled_after_throttle` | A recent persisted check suppresses the ready-time check, then triggers when the remaining hour expires. |
| `daily_rescheduled_after_failure` | A failed automatic check still schedules the next daily attempt. |
| `cancel_before_issue_enqueue_worker` | Cancel before enqueue IO runs retains the eventual queued report but starts no POST. |
| `cancel_after_issue_enqueue_worker` | Cancel after enqueue IO finishes, before its reply, likewise prevents a new POST. |
| `upload_survives_independent_check` | Starting a new check does not invalidate an independent upload's queued acknowledgement/status-storage reply. |
| `cancelled_upload_old_response_ignored` | A cancelled upload's late success cannot delete the report or interfere with its replacement upload. |

Both enqueue-cancellation cases additionally verify that a new explicit ready
notification can resume uploading the retained report. Production inputs were
unchanged throughout the run according to the runner's fingerprint check.

The existing eight business-stage Notify teardown cases were kept unchanged.
Three additional cases cover the previously unasserted silent-Shutdown and
cancel-notification teardown behavior:

| Teardown case | Verified behavior |
| --- | --- |
| `shutdown_silences_observer` | Shutdown (including a repeated call) emits no Changed notification; an observer cannot reenter Check during teardown, and old replies/timers stay inert. |
| `shutdown_from_cancel_notification` | Cancel notifies once; its observer can synchronously call Shutdown without a nested notification. Owned download files are removed and late progress/completion cannot verify or install. |
| `destroy_from_cancel_notification` | Cancel's observer can destroy the controller with the same single-notification, cleanup and stale-callback guarantees. |

The initial `-Wshadow` collision between the new Storage queue field and a local
variable was reported; the controller author renamed the field to `queue_`.
The latest behavior run no longer emits that warning.

## Actual Coverage

- Whole unchanged `pen_update_controller.cc`, actual controller declarations,
  actual `pen_update_model.cc`, and actual `pen_diagnostics.cc` are compiled.
  No controller method is copied or replaced by a test transition model.
- Actual Chromium `BindOnce`/`BindRepeating`, weak-pointer invalidation,
  `PostTaskAndReplyWithResult`, `DeleteSoon`, one-shot timers, time overrides,
  Rust-backed JSON parser, filesystem operations and zlib gzip bytes execute.
- Deferred/coalesced manual checks, ready delay, persisted private last-check
  file, manual throttle bypass, exact daily boundary and clock rollback;
  automatic daily rescheduling after completion, failure and throttling.
- Cancel and new-generation old root/release/note callbacks, delayed parser
  replies, download progress/completion, directory-creation replies and archive
  worker replies before/after worker completion; shutdown and destruction.
- The check deadline spans root and release work; rejection and late parser
  replies cannot restore failed state. Malformed parser results differ from
  a successfully empty catalog; more than 64 eligible releases is rejected.
- Notify callbacks synchronously shut down or destroy the controller during
  checking, downloading, verifying and installing (eight cases). Three more
  cases assert silent Shutdown and single Cancel notification during reentrant
  shutdown/destruction, including owned-file cleanup and inert late callbacks.
- Temporary archive cleanup on cancellation/invalid verification. Only a
  successful verifier result reaches one native installer callback, with its
  path/version/facts preserved. A failed or unavailable installer keeps the
  archive through subsequent cancel and shutdown; installing rejects cancel.
- Real diagnostics queue and gzip payloads: four-field device-free envelope,
  issue projection, 16-issue cap, per-issue 24-hour suppression, missing/empty/
  failed/NUL/non-UTF8 notes, no report for zero archives still publishing,
  ambiguous newest-release fallback and ordered notes.
- Only server-issue records are auto-uploaded, never pending device reports.
  Missing/invalid credentials keep reports queued. Only HTTP 201 plus boolean
  `ok:true` acknowledges. 429/503 preserve event/body across retry; integer
  Retry-After is honored. 401/404/413 are parked.
- Cancel fences all tested enqueue/preparation/status-storage reply windows;
  cancelled network responses cannot affect replacement uploads. Check and
  upload operation identities remain independent.
- A current-session manual Guest report survives repeated controller queue
  reads, server-issue enqueue, and acknowledgement. Its assertion uses a live
  queue owner, not a fresh `Open` that would itself purge Guest records.
- A live Storage queue lock FD remains open after controller destruction and
  UI-only draining, and closes only after the IO runner drains `DeleteSoon`.

## Boundaries And Limits

- The host header adapters replace `ServiceNetwork`, `GURL`, response headers,
  `UpdateDownload`, and integer Retry-After parsing. Parser declarations come
  from the real `pen_update_catalog_parser.h`; only its asynchronous response
  boundary is replaced with named href fixtures and controllably delayed
  callbacks. No HTML utility process or real URL loader is started.
- `VerifyUpdateArchive` is an explicit result/cancellation fixture, using real
  production result/limit types. This tests controller handoff and cleanup,
  not ZIP parsing, archive hashes, app launch contracts or installer behavior.
  The separately reported GPU AMR `ET_REL` KO verifier change and its archive
  fixtures were not executed or certified by this controller test task.
- UI and IO are independently drainable queues on one OS thread with virtual
  time. This checks operation ordering and posted destruction, not true
  ThreadPool concurrency, sequence-checker enforcement, lock contention,
  writer draining, cancellation during real disk writes or cross-process races.
- Existing host GN flags/dependencies are reused, but production style/raw_ptr
  plugins are omitted for fake boundaries; global/exit constructor warnings
  are suppressed for fixtures. Sign-conversion warnings remain visible but
  nonfatal (existing controller/model sites emit them). This is not a strict
  production GN syntax/build qualification. No ASan or full UBSan run is claimed;
  only the host flags' existing array-bounds/return traps are inherited.
- No network, Ninja, device, ARM64 binary, UI pixels, AMR launch, native installer,
  TLS/DNS/proxy behavior, HTTP-date Retry-After, power-loss persistence, or
  publication authenticity is certified. Other update-module tests remain
  necessary; no package/test-registration production file was modified.
