# Chromium Native Session Lifetime

## Scope

The native MiniApp chain remains `posix_spawn -> browser-spawn ->
browser-supervisor -> Weston + pen_browser`. No runtime `run.sh` is introduced.
WPE, browser data, graphics pacing, memory policies and media protocols are unchanged.

The former JSAPI always supplied `CHROMIUM_TEST_TIMEOUT=600`. On expiry the
supervisor set the generic stop flag and published `143/host_stop`, masking the
diagnostic deadline and, potentially, cleanup failures. This also prevented a
single ordinary session from exceeding ten minutes.

## Policy

`BrowserSessionPolicy.h` is shared by JSAPI and the native supervisor:

- Ordinary sessions have no lifetime deadline (`0`).
- Explicit capture/CDP packages default to 600 seconds.
- `diagnosticTimeoutSeconds` accepts numeric integer `0` or `15..3600`.
  Positive values require capture or diagnostics; strings, null, fractions,
  infinities and out-of-range values are rejected before spawning.
- Native standalone bounded diagnostics retain `CHROMIUM_TEST_TIMEOUT`.
  Absent or zero means untimed, and requires the real helper's
  `PR_SET_PDEATHSIG=SIGTERM` guard. Direct untimed standalone launches fail closed.
- A diagnostic deadline spans GPU/Profile restarts and uses a monotonic clock.
  Expiry requests orderly browser save/flush/exit, then compositor/module/IPC cleanup.
  It reports `124/diagnostic_timeout`; cleanup and storage errors take precedence.
- GPU startup, first presentation and shutdown retain their independent timeouts.

The packager exposes `--diagnostic-timeout-seconds`. Runtime manifests bind the
policy header, supervisor and helper; `session-policy=lifetime-v1` prevents a new
JSAPI from silently running an obsolete supervisor. Rebuild both together.
Old rollback AMRs retain their matching old bridge/runtime pair.

## Verification

- The original real-supervisor regression returned 143 instead of 124.
- ASan/UBSan tests exercise real 15-second expiry across exits 73/75, untimed
  sessions via the helper, actual parent death, flush failure 76, unknown IPC
  retention and cleanup failure 93. Only UI child programs are fixtures.
- The shared production policy is tested with injected monotonic times beyond
  600 seconds; this is not a substitute for device-duration evidence.
- Actual frame configuration and display option forwarding preserve explicit
  zero and missing values. Exit parsing distinguishes diagnostic completion.
- Package preflight rejects invalid deadlines before runtime/device access.
  Runtime negative tests reject a mismatched policy marker.

Private evidence is under `/srv/wpe-build/chromium-pen/logs/session-lifetime-*`.
`session-lifetime-build-20261016.json` binds CPU/GPU AMRs and runtimes. The engine,
platform backend, driver and direct MPP adapter are unchanged. Full hardware
results and remaining gates are recorded below after each completed trial.

## Cache Hygiene

Before this batch, 73 old runtime expansions were matched byte-for-byte to retained
sealed AMRs. File/directory modes and restoration indexes were saved; actual CPU
and GPU restoration was exercised. Removing those copies recovered 20,249,284,608
filesystem bytes (about 18.9GiB). All archives, receipts, source, SDK and rollback
packages remain. Four latest/prior CPU/GPU canonical runtimes were protected;
15 nonmatching old directories were skipped, not guessed disposable.

Evidence: `cache-cleanup-20261016.json` and `cache-cleanup-index-20261016/`.
New package staging is similarly checked against sealed AMRs before deletion;
`session-lifetime-stage-prune-20261016.json` records 16 trees and 2,099,042,792
logical bytes. This is generated staging, not user browsing data or system cache.

## First-SKU Device Results

The ordinary CPU package ran for 620.000 seconds with the same native session,
live supervisor identity, MiniApp identity and owned plane 75. Capture and CDP
were disabled, and the actual supervisor environment contained timeout `0`.
Twenty-one observations recorded aggregate browser/Weston/supervisor PSS of
194294--196145KiB, with no swap reported. Home then produced
`143/host_stop/shutdown=orderly`, with database/storage callbacks completed.
The test app, owned processes and plane were released; MiniApp remained running,
with no GPU modules or kernel taint. This is a static local fixture lifetime test,
not heavy-page memory/performance acceptance or a fifteen-minute game test.

The explicit 15-second diagnostic package presented in 1.105 seconds and exited
in 15.549 seconds with `124/diagnostic_timeout/shutdown=orderly`. Its MiniApp
watchdog returned to the launcher with the diagnostic-completion message.
The first test script incorrectly checked that message before the watchdog's
next poll, then immediately invoked Home in cleanup. That failed observation is
retained in `session-lifetime-device-20261016*`; the retry waits for actual UI
return without changing product code or the package. Successful evidence is in
`session-lifetime-device-retry-20261016.json` and its native logs.

Two full `npm test` runs passed, including the final parent-death and frame-option
fixtures. `npm run check` exits zero but still recommends optional global `cnpm`;
it is not a clean-warning result. Both private runtime variants pass ARM64 ABI,
dependency closure, engine-count, policy-marker rejection and archive validation.
New JSAPI SHA256: `e61a7abe4edf9b7dcf67fbc570b6f8c9168a81cce7fa94cd33fc45f293aa5396`.

The matching private GPU package passed two native lifecycle rounds: ready in
2.011/1.598 seconds and Home cleanup in 0.971/0.795 seconds, both orderly.
Actual WebGL kept producing frames; process maps placed Mali only in GPU and
Weston, not Browser/Renderer/Zygote/services. Configured touch, scrolling,
multitouch, control-center blocking/recovery, fullscreen/triple-pair toolbar and
natural global-keyboard input passed. This is regression coverage, not renewed
video/MPP or frame-pacing acceptance. Evidence:
`session-lifetime-gpu-private-device-20261016/receipt.json`.

The GPU harness first verified no browser children, owned GPU modules, app 8450,
forward or IPC namespace remained, and plane 75 was disabled. Normal recovery
then reboots only to clear the proprietary-module taint; it must not be used to
hide failed resource cleanup. The recovery receipt records both sides.

Another ARM64 SKU/textarea firmware, heavy pages, physical input-to-pixel latency,
the strict CPU frame tail and full release/security gates remain unaccepted.
The global adaptation goal is not complete. WPE remains the default browser.
