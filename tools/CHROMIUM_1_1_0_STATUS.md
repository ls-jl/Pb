# Chromium 1.1.0: consent, retained logs and capsule fixes

## Delivery Boundary

Source changes on `dev-capsule-toolbar`, retaining the merged platform baseline.
AppId remains `8001237796221269`; application/lockfile version is `1.1.0`.
No AMR, installation, main merge, push or server publication is performed here.
The installed devices still have the preceding package. GPU/KO admission,
g29p1, memory policy, media protocols and user browsing data are unchanged.

## Consent And Uploads

- `diagnostics/device-consent-v2` is the shared device-report decision and epoch.
  First 1.1.0 access invalidates legacy grants and starts undecided/off. The
  launcher and browser settings share this state across Profiles. The legacy
  launch-consent file is an activation/revocation fence, not a separate grant.
- Explicit opt-in enables startup diagnostics and recent serious-failure
  reporting, not continuous browsing uploads. Unknown, malformed, mismatched or
  inaccessible consent cannot authorize a device upload. Old epochs cannot
  become valid again after revoke/re-enable.
- Old device bodies are retired without rewriting the Chromium queue's
  canonical index; its next Load prunes those missing bodies. Independent
  device-free update-server issues remain allowed and are disclosed in the UI.
- The launcher offers confirmed one-shot upload without enabling automatic
  reporting. Guest manual submission selects only the current session and
  does not retain a failed Guest report. Home/cancel invalidates the one-shot
  permission; a dead worker cannot leave the launcher permanently busy.
- Manual `runtime_log_v1` reports identify app version, schema, build and a
  temporary feedback code. They contain a sanitized log snapshot, allowlisted
  capabilities and available GPU evidence; never an arbitrary file or URL.
- Existing HTTPS, gzip, external token, certificate verification, success
  `201/ok=true`, Retry-After and queue limits remain. Retry bytes/event IDs are
  stable; failed one-shot reports do not silently gain automatic permission.

## Retention And Process Ownership

- New `run-logs/` content uses 32 slots of at most 64 KiB, including segment
  headers: at most 2 MiB. Small status/lock files and the existing bounded
  upload queue are separate. Directories are 0700 and files 0600.
- Launcher open/start events are saved before navigation/spawn. A temporary
  `pen-launch-diag --record` process receives owned process output independently
  of the renderer and supervisor; EOF drains it and ends it. No permanent
  logging service or detached MiniApp DSO thread is introduced.
- Old-format chromium.log/weston.log files remain compatibility inputs but
  receive no new production writes. Weston uses stderr. Historical data is not
  silently deleted or counted as newly produced journal content.
- Rotation/periodic checkpoints and critical records are synchronized outside
  rendering/input callbacks. Idle recording does not repeatedly sync the disk.
  Small diagnostic tails read only the necessary newest segments.
- Only known producer messages/typed fields survive projection. Unknown text,
  console impersonation, URLs, credentials and arbitrary string values are not
  retained/uploaded; ALSA failures become finite markers without PCM details.
  Audio readback follows the new journal rather than stale legacy files.
- A missing/failed recorder reports storage failure but does not prevent
  browser startup. Producers ignore SIGPIPE so losing the optional log reader
  cannot kill the browser or skip GPU ownership cleanup.
- Completed records survive child SIGKILL/restart. This does not promise text
  never written by the producer, the last unsynchronized tail after power loss,
  or logs removed by firmware uninstalling/deleting the application's data.

## Capsule And Input

- The address layer is transparent from construction. Each custom surface/text
  repaint explicitly clears its backing; changing bounds invalidates the old
  and new chrome band without repainting/resizing the webpage.
- Geometry reserves navigation slots before choosing the address width;
  pathological hosts and interrupted/rounded animation sizes cannot overlap
  Back/Forward/Tabs. The whole host remains visible using the existing fit rule.
- An expanded capsule cannot shrink while root metadata still says page top,
  for touch or wheel. Once the page actually leaves top, normal shrink resumes.
- A production regression reproduced collapsed timestamps in rejected left-edge
  Back candidates: buffered DOWN/MOVE were all stamped with rejection time.
  The bridge now retains their admitted delivery intervals, including shifted
  admission timelines, without another replay wait. Cancellation, native
  multi-touch, ownership gates and system gestures are not weakened.

## Focused Verification

- Production shared journal/consent and real child death/broken-output tests:
  `python3 chromium/tests/test_run_log.py` (ASan/UBSan).
- Production host worker against local verified HTTPS only:
  `python3 -m unittest discover -s chromium/tests -p test_launch_diagnostics.py`.
  All 22 cases pass. Covers the real minute window, full ring upload, no-consent/legacy grant,
  cancellation, retry identity, queue bounds, Guest, previous failure and audio.
- Real Chromium diagnostics queue: 29 native tests through
  `chromium/tests/run_pen_diagnostics_tests.py`; actual pinned host archives,
  no substitute base implementation or Ninja build.
- Package/retired-auto-grant admission: 37 tests. Use the existing build venv
  for Pillow-dependent preflight actors; system Python lacks Pillow.
- Actual launcher lifecycle/one-shot confirmation, 25 toolbar lifecycle cases,
  capsule geometry sweeps, transparent-layer/background methods, four progress
  mutation tests and production native gesture timing run as focused checks.
- ARM64 JSAPI and host-worker compilation are checked independently. The three
  modified Views units pass actual ARM64 syntax/API compilation. Temporary
  overlay/host test warnings do not certify a full unsafe-buffer plugin pass.

These are source, native state-machine and local-network checks, not final
engine/runtime/AMR qualification, optical compositor evidence, actual firmware
crash retention, real server upload, inertia P95 or hardware regression. A new
qualified build and device acceptance remain required before shipping 1.1.0.
