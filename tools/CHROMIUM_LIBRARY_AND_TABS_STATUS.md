# Native Library Lists And Logical Tabs

## Reproduced Defect And Repair

The instrumented old behavior in `native-library-baseline-20261015-a` fails the
actual Views test: returning from Delete/Cancel restores History to 230px, then
the asynchronous data callback rebuilds the list at 0px. This is not a simulated
scroll model. Native diagnostic geometry and owned-plane captures preserve the
before/after evidence; the failed test cleans up its independent installation.

- RebuildPanel now saves the current actual ScrollView offset before replacing
  its contents and restores/clamps it after layout. New panels and page turns
  explicitly start at zero; returning uses the parent's recorded offset.
- History/Bookmarks use the production BrowserStore::ReadPageWindow: read one
  lookahead item, expose at most seven, and enable Next only when more exist.
  An empty obsolete offset is clamped using a count query, not an unbounded
  page-by-page loop. Exactly seven items no longer lead to an empty next page.
- Page loads carry a monotonically increasing query sequence in addition to
  panel/epoch identity. Older or exiting-window callbacks cannot replace the
  latest list. Entering a different library clears the previous library's rows
  before loading, so old History rows cannot temporarily become Bookmarks.
- Geometry logs are emitted only under explicit pen-diagnostics and only on
  rebuild/return, not each scroll frame. They contain counts/offsets, not URLs
  or titles. No WebContents resize, rendering/refresh policy or SQLite schema
  changes are part of this batch.

## First-SKU Actual UI, 2026-10-15

`native-library-fixed-20261015-a/receipt.json` under the private log root records
the CPU/native 960x266/270-degree first SKU. All menu, delete, confirm/cancel,
scroll and Tab operations use configured physical evdev input. CDP only observes
the local fixture or navigates among its controlled URLs; SQLite inspection is
read-only.

1. Seven native bookmark additions and local committed history entries appear
   in the real database. History Delete/Cancel leaves its count unchanged and
   restores 230px both immediately and after asynchronous rebuild.
2. History Next and Previous load the actual pages and reset scroll to zero.
   Confirmed deletion removes one history entry. Seven bookmarks leave Next
   disabled; the retained capture shows the disabled control at the list end.
3. Clicking a bookmark opens the expected local page. Cancelled deletion keeps
   seven bookmarks; confirmed deletion leaves six. Native add/remove toggling
   adds then removes the current page.
4. Clear History cancellation preserves entries; confirmation empties history
   without deleting the six bookmarks. This is a single-Profile assertion, not
   new evidence for other-Profile isolation.
5. Native New Tab creates eight logical tabs. Clicking the disabled ninth-tab
   action does not change them. Only one active page WebContents exists.
6. After real Home exit/re-entry, all eight IDs, URLs, titles, ordering and the
   active ID match the saved snapshot. Closing an inactive tab retains both the
   active ID and the page's performance.timeOrigin, rather than reloading it.
7. Active closes choose the neighbor and clamp the list. Closing the last tab
   creates a new logical ID and the configured local Home; only one WebContents
   remains. No hidden live pages implement the logical tabs.

The test seeds **only a fresh local Home setting** through the production store
before first launch. It seeds no tabs/history/bookmarks, imports no WPE data and
passes no explicit startup URL. Seed data is not UI persistence evidence; the
subsequent native-created eight tabs and real Home re-entry are. The fixture is
served from an owned one-file LAN server, never packaged in the browser AMR.

## Build, Artifact And Cleanup

Fixed runtime `pen-m150-37e112d52738-c9916d58`, built locally with six jobs and
one link job from the fixed Chromium revision and explicit embedder overlay.
The 18-patch replay and production dependency gate pass; the target does not
link Content Shell/web_test/test_support. Runtime validation checks 85 AArch64
ELFs, ABI ceilings and static closure; packaging verifies each archived hash.

- Unstripped engine:
  `37e112d52738981e74a3f68ad0bf115e9ff908e4041d34f58adeccf2d367cbe9`.
- Stripped engine:
  `4f8e4da92f76536662e179609b94e51450eebd1d5e2a4a07d046c95d5399f428`.
- JSAPI unchanged from session isolation:
  `1f7fccd9c9eb578809c587f1804abb9d374451b8abfe267a5bcb825df1d191bc`.
- Private AMR `miniapp-l6endaaq/8001779591038450.1_0_0.amr`:
  `e812aec995992e5fca1a90b47282b74f52706c56db2f7ac31195a6ad9eeb8a58`.

Presentation is 0.850/0.903s; orderly Home cleanup is 0.568/0.558s. These are
functional samples, not performance acceptance. Stock MiniApp PID1831/birth1310
stays running/unpaused. Both sessions exit normally; children, owned plane,
package, forward, HTTP server and transfer files are cleaned up. No Mali module
is loaded, kernel taint remains zero and WPE package/user data are untouched.

ASan/UBSan executes the actual BrowserStore pagination method: seven/eight-item
boundaries, a deleted final page, huge stale offsets, empty/Guest lists and
invalid limits. The real fresh-Home initializer is also sanitizer-tested and
refuses an existing database. Collector tests reject the old lost-offset trace;
the actual CLI preflight rejects existing test data before install/start/delete.
Full npm test, Python syntax and diff checks pass. This does not claim host
ASan coverage of Chromium Views; its behavior is checked on the device.

```sh
/srv/wpe-build/chromium-build/venv/bin/python chromium/tests/miniapp_session_trial.py \
  --serial <verified-first-SKU> --archive <matching-private-AMR> --output <fresh-directory> \
  --touch-actions --library-actions --rounds 2 --require-orderly-stop \
  --library-fixture-url http://<LAN-IP>:49153/library-seat.html \
  --media-fixture-directory "$PWD/chromium/tests/fixtures"
```

GPU/portrait/second-SKU regression, long-run performance, injected out-of-order
Views callbacks and rename/eight-Profile boundaries remain separate gates.
Development no-sandbox/private-media licensing restrictions and the full
adaptation objective remain unchanged; this is not a public-release approval.
