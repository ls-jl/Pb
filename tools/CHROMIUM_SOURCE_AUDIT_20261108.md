# Core production audit: 2026-11-08

Source-repair follow-up: see [implementation ledger](CHROMIUM_AUDIT_REPAIR_STATUS_20261108.md)
and [source reconciliation](CHROMIUM_SOURCE_RECONCILIATION_20261108.md). The
findings below describe the pre-repair audit; later edits have not yet been
tested, built or hardware-accepted.

## Scope and boundaries

Reviewed the current working tree on `dev` after `b50c70d`, not a clean checkout
of that commit. Coverage includes MiniApp lifecycle/keyboard/foreground logic,
native spawning and scene authority, evdev/admission/gesture routing, cooperative
Weston fence/KMS submission, Content navigation/session persistence, keyboard
activation/editing, MPP consumer ownership, memory-policy integration, diagnostics
and update dispatch. Upstream Linux monitor and console behavior were inspected
in the pinned local Chromium source. This is not an exhaustive proof of every
code path, website or hardware configuration.

No browser/driver strategy was changed. No device was woken, installed, touched
or started during this audit; no engine build, full release matrix, release,
push or main merge ran. Y02's preceding manual trial remains separately scoped.
Host reproductions below use production method bodies or the actual shim, with
explicit fake platform boundaries. They do not establish that every finding
occurred in that game session.

## Findings

### P1: System-pressure feedback is missing from the ordinary Linux policy

`chromium/patches/0160-shared-pen-memory-runtime.patch` turns pressure off when
memory policy resolves to baseline. `chromium/embedder/pen_browser_main_parts.cc`
only attaches the custom evaluator for balanced+on. Ordinary auto currently
resolves to baseline because the optimized policy has not been accepted.

The pinned upstream `components/memory_pressure/system_memory_pressure_evaluator.cc`
returns nullptr for this generic Linux build. `content/browser/browser_main_loop.cc`
creates the monitor but supplies no Linux replacement. The production embedder
does not integrate Chrome's separate desktop/system service here. Thus the
ordinary configuration has no MemAvailable-based system-pressure voter in this
path, not merely a different warning threshold. JS/V8 GC and other upstream
memory mechanisms still exist; this is not a claim that all reclamation is off.

The preceding manual session reached86.34MiB MemAvailable and family+GPU-owner
PSS+SwapPss610.64MiB. That makes the missing platform feedback important, but
does not prove it caused each stall. Fix by separating essential system-pressure
integration from unaccepted source-compression/compiler experiments. Do not
blindly enable the full balanced bundle or repeated critical GC.

### P2: Same-document navigation performs full-session work without coalescing

`Window::DidFinishNavigation()` in `chromium/embedder/pen_window.cc` calls
`Persist("navigation_committed")`, RecordVisit, toolbar/permission/layout work
and extension notifications for every committed primary same-document event.
`Persist()` copies the full logical-tab snapshot into an IO task;
`BrowserStore::SaveSession()` deletes/reinserts that Profile's tabs and navigation
rows. Only title changes use the300ms save coalescer.

The extracted production method, with the existing fake Content/Views boundary,
receives1000 same-document commits and schedules1000 session saves plus1000
visit jobs and1000 UI/extension refreshes. This is not a SQLite throughput
benchmark and does not prove Poki emits that event stream. It establishes an
unbounded work-production path for SPA history/hash updates, amplified by
unlimited logical tabs and retained navigation stacks.

Fix by retaining navigation/session semantics but coalescing latest session
snapshots, updating/replacing the appropriate history record and suppressing
unchanged UI work. Distinguish new history entries from replace/hash-only cases;
do not simply discard all same-document navigation or lose back/forward state.

### P2: GBM fallback FD caching leaks on capacity and concurrent misses

`chromium/gpu/mali-gbm-compat.c` has eight fixed device slots. A full table
silently declines `remember_device_fd()`, while `gbm_device_get_fd()` still
returns a newly duplicated vendor descriptor with no retained cleanup owner.
Concurrent cache misses also perform vendor calls outside the lock, then
overwrite the same owned slot without closing the superseded duplicate.
Several device function pointers use unsynchronized lazy initialization too.

The real shim linked against a descriptor-duplicating fake vendor reproduces:

- Ninth live device, three reads, then all destroys:3 leaked FDs.
- Sixteen concurrent first reads of one uncached device, then destroy:15 leaked FDs.

The audit fixture closes every leaked host FD after recording the result.
ASan/UBSan report no memory error, which does not disprove an FD leak or replace
TSan. Existing native GBM resolution tests pass because they do not exercise
these capacity/cache-miss ownership cases. This is not evidence of such growth
in the preceding Y02 trial, whose owned cleanup passed.

Fix by serializing fallback creation/publication, making capacity failure
explicit and ensuring every duplicate has exactly one owner. Preserve borrowed
FD ABI and native g29 entry-point preference; do not close caller-owned FDs.

### P2: Keyboard activation is not bound to the tapped web target

`NativeKeyboard::TryOpen()` in `chromium/embedder/pen_native_keyboard.cc` checks
recent physical activation and the currently focused editable client. It checks
tap position for the address field only. Web constraints bind frame/node identity
but contain no hit/focus-transition evidence associating this tap with that node.

When a page retains an old input's focus, for example by preventing the default
action on an outside touch, an unrelated tap can reuse that old editable client
and open the keyboard. The actual Editable/Numeric/TryOpen bodies reproduce one
OpenLocal for an outside tap with retained native focus; Content/Views boundaries
are fakes. Existing touch-contact tests stop at a fake TryOpen and cannot detect
this target-binding error. This audit did not reproduce it on a physical website.

Fix with native target/focus-generation and hit-test evidence, including iframe
coordinate routing and custom input wrappers. A plain DOM bounding-box check
would regress hidden OTP inputs and is not a sufficient general repair.

### P2: Previous-run diagnostics lose the evidence they expect to collect

`jsapi/src/jsapi_browser/BrowserSpawn.cpp` opens the live log with O_TRUNC.
`JSBrowser.cpp::startBrowser()` unlinks browser-exit.json before the new process
starts. No production writer was found for chromium.previous.log,
weston.previous.log or browser.previous-exit.json, but
`CollectDeviceDiagnostics(previous_run_only=true)` reads exactly those names
and intentionally skips current chromium.log.

Separately, the device diagnostics collector has no production call site or
consent/feedback menu integration in this tree. `UpdateController::Storage::NextReport()`
selects only `server_issue`; it does not upload consented device reports. Device
serialization/queue tests alone therefore do not establish automatic error
reporting. Server-anomaly upload is a different, implemented path and must keep
its device-free whitelist.

Fix bounded private previous-run capture before truncation/status retirement,
then wire the explicit global consent, guest exclusion, queue and device uploader.
Do not enable device reporting by default or reuse server-anomaly authority.

### P2: Page lifecycle regression test is broken

`node scripts/test_page_lifecycle.mjs` fails with
`ReferenceError: browserSessionDataPath is not defined`. The VM fixture strips
the frame imports but only supplies the retired browserDataPath stub. The real
Vue module imports browserSessionDataPath correctly; this failure is a test
fixture defect, not proof that the installed page throws the same exception.

Fix the fixture using the actual resolver's current contract and add ordinary
versus diagnostic data-directory assertions. Do not change product path logic
to satisfy an obsolete mock or report the full source suite as passed.

### Delivery risk: committed dev is not the tested working tree

At audit start there are533 tracked-path changes and347 untracked files.
Examples of production files absent from the index include
`chromium/embedder/pen_local_keyboard_view.cc`,
`chromium/embedder/pen_update_controller.cc` and
`chromium/generated_code_cache_policy.py`. The committed BUILD.gn still lists
the older source set, while local assembly correctly fingerprints working-tree
inputs. Thus an installed content-bound package and a dev commit name describe
different source inventories; a clean checkout cannot reproduce all current
features merely by checking out the last gameplay/driver commit.

These changes predate this audit and were not discarded or mass-staged. Reconcile
them by responsibility with source-only exports and independent commits before
a release. Do not commit binaries, credentials or inherited unknown files with
`git add -A`, and do not claim current manifests certify missing Git content.

## Remaining performance questions, not proven defects

- The manual sample's game and KMS rates track closely. CPU/renderer production
  stalls remain a higher-priority investigation than pretending a driver switch
  solved every pause. This does not rule out GPU waits inside renderer work.
- MiniApp host CPU averaged46.6% of one core during that sample. The100ms scene
  heartbeat repeatedly performs UI observation, verified ABI/symbol lookups and
  an atomic scene-file publication. The heartbeat is required for control-center
  and Home authority. Its actual share of host CPU is not measured; do not remove
  it, weaken the500ms expiry or attribute the entire host cost to these calls.
- Script code caching is still an explicit diagnostic policy; ordinary baseline
  disables it in BrowserClient::GetGeneratedCodeCacheSettings(). Shader caching
  is separate and enabled. Investigate cold/warm cache behavior without silently
  promoting an unaccepted optimization or claiming the GPU cache is absent.
- Major faults can also page in file-backed code/assets. The observed increase
  and swap growth do not by themselves prove a native leak, JS leak or GC cause.

## Focused validation

Passed existing tests, not a full suite:

- `node scripts/test_browser_lifecycle.mjs`.
- `node scripts/test_display_resolver.mjs`.
- `python3 chromium/tests/test_pen_memory_policy.py` (ASan/UBSan).
- `python3 chromium/tests/test_gbm_native_api.py` (normal and ASan/UBSan variants).
- `python3 chromium/tests/test_local_keyboard_contacts.py` (actual contact methods).
- `python3 chromium/tests/test_address_edit_navigation.py` (actual navigation method).

Failed: `node scripts/test_page_lifecycle.mjs`, at the missing resolver binding.
Audit probes intentionally assert the currently reproduced bad behavior; their
successful exit means reproduction succeeded, not that the product is fixed.
They compile actual production method bodies/shim with ASan/UBSan and explicit
fake boundaries. Private source/reports reside under
`/srv/chromium-build/chromium-pen/acceptance/source-audit-20261108/` and are not
committed as device or performance acceptance artifacts.

## Suggested repair order

1. Fix/extend test boundaries for the reproduced navigation, FD and activation
   defects; repair the broken lifecycle fixture. Keep each behavior change scoped.
2. Separate basic Linux system-pressure integration from experimental policies;
   correlate a bounded native/page-in/main-thread trace before tuning reclamation.
3. Coalesce session/history work and remove redundant layout/serialization.
4. Repair FD ownership and native keyboard activation binding independently.
5. Complete bounded previous-run evidence and consented device diagnostics.
6. Reconcile inherited production source into dev in independent audited commits.

Only ask for/rebuild focused device artifacts when those changes require them.
Keep normal g29, main and other devices unchanged; full tests, release and push
remain reserved for the user's explicit release instruction.
