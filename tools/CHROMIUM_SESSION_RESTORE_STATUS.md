# Chromium Session Restoration Guard

## Scope

Baseline: `refactor/gpu-render-cleanup@6337711`. This batch protects saved
sessions when navigation restoration fails; it does not change the database
schema, site-data directories, GPU policy, input or media protocols. WPE8449 and
all installed user data remain unchanged.

Evidence directory:
`/home/ls-jl/dictpen/chromium-artifact-archives/session-restore-guard-20261025-cu/`.

## Reproduced Defect And Fix

`Window::Persist()` already refused writes after failed restoration, but
`Window::Exit()` did not. The actual old exit method plus real BrowserStore and
SQLite reproduces `INVALID_RESTORATION_OVERWRITTEN exit=0`: a replacement URL
overwrites the stored URL and navigation after invalid restoration.
`baseline-confirmed.json` retains the exact method/source hashes and failure.
Earlier fixture setup failures are retained separately, not counted as evidence
of the product defect.

The new shared `pen_session_restore.h` uses Chromium GURL to check every saved
tab and both navigation stacks before constructing a WebView. It preserves the
existing HTTP/HTTPS/file/about restore policy. Ordinary Home startup explicitly
discards the old session as before; controlled `--pen-resume-session` restarts
must validate/restore it even when the saved preference is Home.

Startup validates immediately after loading, before normalizing session mode,
processing deletion intent or preparing shader cache. Invalid navigation retains
the original database instead of creating a default session. Unavailable startup
state exits76 (data/config failure), not2; the existing supervisor excludes76
from its GPU-before-first-presentation CPU retry. A failed restoration is also
latched into the final exit save: no CaptureTab, no SaveSession, and a bounded
failure result rather than a false successful flush. Normal exit and controlled
72/73/74/75 transitions keep their existing save/flush behavior.

## Verification

- Actual `Window::Exit()` and BrowserStore execute together under ASan/UBSan in
  20 valid/invalid restoration, exit-code and storage-partition cases. Content,
  Views, timers, CaptureTab and task scheduling are explicit mocked boundaries;
  this is not whole-engine sanitizer or race coverage.
- The same policy/store fixture executes127 checks using real GURL in the ARM64
  `pen_session_restore_test` diagnostic target. It covers active/inactive URLs,
  back/forward entries, malformed/disallowed schemes, Home versus forced resume,
  empty new sessions, data retention and private file permissions.
- Orange `MEB0400008900794` and Y02 `MEA2300009007113` pass those127 checks.
  Their MiniApp PID/birth/boot/taint remain unchanged. Each temporary test
  directory is removed after helper exit; no touch, plane or driver is used.
- Y02 additionally runs the full packaged engine headlessly against the helper's
  isolated invalid inactive-tab forward stack. It exits76 with the expected
  validation error, no session-loaded/WebView construction, unchanged full SQL
  dump and no surviving pen_browser. Content did launch a GPU service during
  startup; this does not prove GPU acceleration or its absence. The direct
  headless invocation logs a Fontconfig warning, so it is not font/UI acceptance.
  `y02-full-engine/receipt.json` and `engine.log` retain the observations.
- ARM64 build uses6 jobs/link1, source/patch/overlay replay and the production
  dependency gate. The test-only target is not a dependency of pen_browser and
  is not shipped in the runtime. ABI checks stay within GLIBC2.36/GLIBCXX3.4.29.
- A new derived license metadata profile binds the changed local BUILD.gn.
  Historical profiles remain unchanged. Fresh discovery checks274 components
  and282 notice files; no third-party license terms are changed by this fix.
- Full `npm test` passes after updating the old top-level-only overlay inventory
  test to cover nested diagnostic sources. Its earlier inventory failure is
  retained in `npm-test-before-nested-coverage.log`. `npm run check` exits0 with
  the existing optional cnpm recommendation. Read-only runtime verification and
  the sealed AMR single-engine/no-test-ELF/exported-manifest checks pass.

## Artifacts And Limits

Raw engine SHA256:
`e76c48d8e0110620037f03b13b6646afe460206b38026e9c1202438642a7e5d5`.
Stripped packaged engine:
`d63a89a251ab2916ffae4dfdbc3adc30966f4d54bb9c5775df0071125137f2d8`.

Runtime:
`/srv/wpe-build/chromium-pen/runtimes/pen-m150-e76c48d8e011-a0d940c3c4bc849a`.
GPU-auto test AMR:
`gpu-packages/miniapp-mdblwx_g/8001779591038450.1_0_0.amr` under the evidence
directory, SHA256
`f1db0054e197e7a1b1382fb269197966346b1ae19e05f75c8c4b607defa74e3f`.

This AMR is built, not installed or accepted for fresh GPU/UI/device regression.
It retains the existing development package classification and no-sandbox
exception; this batch neither declares all GPU packages private nor clears
public distribution/security gates. Y07 is offline. Its GPU sustained rendering,
previous interrupted-session cleanup, native IME capability gaps, Guest hard
restart isolation and full multi-SKU acceptance remain open.

Archive-verified pruning removes602740248 logical bytes of duplicated expanded
AMR/native-library staging. The sealed AMR, receipt, notices, final runtime,
diagnostic ELF, baseline evidence, source, SDK and rollback artifacts are retained.
