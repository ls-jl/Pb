# Chromium Startup And Search Settings

## Reproduced And Fixed

First-use Custom Search opened the template editor, but confirmation only saved
`custom_search_template`; it never selected `search_engine=custom`. Confirmed
Home/template edits also stayed on the editor instead of returning to their
parent. `native-startup-settings-20261015-a` reproduced the first defect against
the previous `ca4b0fb66d5e...` runtime: the only saved row was the template.

- BeginEdit now records whether it came from first-use Custom Search selection.
  Direct template editing does not unexpectedly change another selected engine.
- BrowserStore::SetSettings atomically commits template plus engine. Guest skips
  disk writes, as before; the window updates its in-memory preferences only after
  success. No SQLite schema change is required.
- Successful text preference edits return to the original parent only when its
  panel epoch/kind still matches. Late replies do not navigate an unrelated panel.
- Production-store ASan/UBSan tests inject failure on the second setting insert:
  both previous values survive rollback. Guest writes leave persistent settings
  unchanged. The ordinary single-setting/global GPU path is retained.

## Actual First-SKU Acceptance, 2026-10-15

Final receipt: `/srv/wpe-build/chromium-pen/logs/native-startup-settings-20261015-c/receipt.json`.

- The package has no explicit test startup URL. A separate test-only executable
  seeds an empty 8450 directory through the production BrowserStore with two
  logical tabs and a local Home. Initial startup restores active tab 2. This seed
  is a precondition, not evidence that the UI created those original tabs.
- Physical menu selection opens Custom Search; its confirmed template and engine
  are both saved, the native chooser returns, and the address controller uses the
  newly selected template immediately, without a restart.
- Native choices for Baidu, Bing, Google and Custom generate the expected UTF-8
  URL encoding for the synthetic query `中文 & words`. Each actual main-document
  request is paused at Fetch's Request stage and explicitly failed before network
  dispatch; committed original URLs and loading failures are checked. No search
  result body is collected, and this is not live search/TLS connectivity proof.
- Home editing returns to Startup. New Tab loads the changed local Home. Turning
  Restore Tabs off then exiting/re-entering starts one Home tab, rather than
  restoring the three previous logical tabs. The package supplies no URL override
  that could mask this behavior.
- Both Home receipts are orderly; cleanup takes 0.761s and 0.604s. Stock MiniApp
  PID 1831/birth 1311 remains running. App 8450, owned processes/plane, temporary
  transfer files and forwarding are removed; no owned modules and kernel taint 0.

### Input Scope

The real global keyboard opens for every editor. Complete text is supplied by a
labelled native mailbox test peer, not by CDP/JS value setters or direct settings
SQL. A physical cancel key dismisses the system keyboard when it has not returned
foreground; the host input gate is never forced. Seven terminals are verified,
with no active request or immediate reopen after each return. This validates
native controller/file-protocol handling, **not** physical typing, textarea or a
fix for firmware external closeTextEdit dismissal. The latter remains tracked in
`CHROMIUM_IME_EXTERNAL_CLOSE_STATUS.md`.

### Failed Diagnostic Assumption

Trial b passed Custom activation but failed its additional network-block proof.
Renderer Network.setBlockedURLs did not establish the required browser-initiated
main-navigation interception; it must not be counted as pre-network blocking.
Trial c uses Fetch.requestPaused/failRequest and records all five confirmed
pre-network failures. Diagnostic capture is opt-in, bounded and metadata-only;
unknown URLs, headers and request bodies are not retained.

## Reproducibility And Limits

Runtime: `pen-m150-940d82e4a52c-31a99fd6`.
Unstripped engine: `940d82e4a52c34ac2f5b7c5913d61db93447ae18783084a8aea6e1406b37526e`.
Packaged engine: `bb35e155b2d8962edfa187913c61dfd0ab8a393c0f9b36f574f3334a38f0a065`.
Private package: `miniapp-bhjs3ntg/8001779591038450.1_0_0.amr` under the packages root.
AMR: `ed66581c47e2f9324de33a5e9d7ff64699325d5eac81af9280ce92086e235cec`.

Jobs 6/link 1, patch replay/overlay/dependency checks, 85 AArch64 ELF ABI/closure,
runtime/archive hashes and host regression tests pass. The initializer refuses
existing databases, and the actual collector's read-only preflight refuses
occupied test data before install/seed/start. WPE and user data are unchanged.
Native browser-spawn/supervisor remain the startup path; no run.sh is used.

This CPU first-SKU batch does not accept other orientations/SKU, every startup
failure, natural system-IME text entry, performance, public licensing/sandbox or
live search providers. No Douyin or cloud game is opened. The full adaptation
goal remains active.
