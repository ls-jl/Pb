# Audit repair tests: 2026-11-08

## Scope

The user authorized testing after the source-only repair batch and requested
that the parent fix failures without subagents. No subagent was used in this
testing batch. Work stays on `dev`; `main`, application version, devices and
published packages are unchanged. No release, push, upload or installation ran.

Source fixes are committed as `8415e47`, `bd60daa`, `3888ce6`, `27b6d00` and
the umask-independent fixture correction `cd0be9e`.
The final complete-script run fixes production and test sources at `cd0be9e`;
only this follow-up documentation is added while it runs.

## Environment

- Standalone work root: `/srv/chromium-build`.
- Pinned Chromium checkout: `research/chromium/chromium-150` under that root.
- Existing project Python environment and pinned Node20.15.1 were selected.
  A standalone invocation with the system Python lacks `pyelftools`; no test
  assertion was disabled to hide that environment error.
- `TMPDIR=/srv/chromium-build/t` avoids the already-full RAM-backed `/tmp` and
  keeps test Unix socket paths below the platform limit. The earlier, longer
  acceptance-directory scratch path caused an AF_UNIX length refusal.
- `PEN_GPU_NORMAL_SOURCE_KIT` explicitly selects
  `chromium-pen/build/directory-separation-gpu-20261104/source-delivery/source-kit`
  under the work root. Its manifest SHA256 is
  `4bbc3233a40d8aa6ed23976e1231d2c12fd59d8cd758f6c21f1cfd00de17930c`,
  matching current normal-profile pins. No retired-kit fallback was used.

## Results

| Check | Result and boundary |
| --- | --- |
| Final complete `npm test` | Passed, exit0, with the original full script and `check_repo: all checks passed` footer |
| Memory policy and Linux-pressure wiring | Production methods under ASan/UBSan passed |
| Navigation persistence and visit ownership | Production methods under ASan/UBSan passed; Content/Views/IO boundaries mocked |
| GBM APIs and FD ownership | Real shim linked/executed against vendor boundaries; ordinary and ASan/UBSan scenarios passed |
| Keyboard activation/contact gate | Production methods under ASan/UBSan and MiniApp lifecycle fixtures passed |
| Update/diagnostics controller |85/85 passed using real base callbacks, timers and queue; transport/installer boundaries adapted |
| Diagnostics queue |29/29 real C++ tests passed with pinned host base archives |
| Native supervisor | Host ASan/UBSan generation, cleanup, restart, fault and ownership cases passed; children/platform mocked |
| ARM64 embedder syntax | Window, menus, update UI, browser store, native keyboard and main parts passed pinned Chromium flags/plugins |
| ARM64 JSAPI spawn syntax | Existing Buildroot GCC accepted BrowserSpawn and shared evidence code with warnings-as-errors |
| ARM64 Blink producer syntax | Input-method controller, frame widget, Document, Element and SimTest translation unit passed; SimTests were not executed |
| Patch replay |67 Chromium,2 ANGLE and2 WebRTC patches replayed against pinned revisions in private indexes/object stores |
| Shell/shared native/source policy | Shell syntax, DMA-BUF/session/gesture ASan/UBSan passed; source scan2472 files,0 errors |

The keyboard producer check derives its sources/headers from the authoritative
patch series, not a manually maintained mirror. It leaves the upstream working
tree, normal index and object database unchanged. The repeatable entry point is
`python3 chromium/tests/check_keyboard_blink_syntax.py`.

## Failures Repaired

- Added sufficient context to three0190 hunks so normal pinned replay works;
  renamed a native-hit local variable rejected by Chromium's shadow warning.
- Moved complex NavigationVisit construction/destruction out of the header,
  preserving production compiler checks and actual-method fixture extraction.
- Made prior-receipt identity consistently SHA256/64 uppercase hex characters;
  device/server fingerprint formats remain unchanged. Deduplication survives
  successful upload, local clear and consent epoch changes in queue tests.
- Fixed typed callback binding and explicit byte casts in regression code;
  did not weaken the actual Chromium warning or callback rules.
- Updated the older keyboard-trigger boundary to the real timestamp interface
  and limited the initial-supervisor assertion to the initial fixture session.
- Shared the PM actor's exact declared input list with its producer. Heap/Mali
  headers used only by supervisor remain in the supervisor include closure;
  a separate test proves those hashes are still required.
- Added current g29 profile/marker bindings to isolated synthetic GPU archives.
  Updated diagnostic packaging tests for both explicit scope flags, including
  the combined case; production admission was not relaxed.
- Preserved historical notice-profile bytes and their recorded GN hash. Added
  refusal coverage for changed GN rather than relabelling an old profile.
- Executed rotation-fixture scripts in the same VM lexical realm, including
  the actual final-motion branch, instead of faking a missing global.
- Set the runtime-cache fixture's baseline executable mode explicitly. In a
  private077 umask a freshly built executable was already0700, making a later
  chmod0700 a no-op. The corrected17-case suite passes under both022 and077;
  the production cache's file-mode binding remains unchanged.

Early full runs stopped on failures. Suffix runs helped localize later failures;
a pipe-fed suffix was discarded after a child consumed script stdin. Final
acceptance requires running the original complete script from its file with
stdin closed, not relying on suffix coverage or its final success message.

A direct terminal full run later received SIGTERM (143) near the extension
checks, without a recorded test assertion at that point. That interrupted run
is not a pass and its termination cause is not established here. The final
complete invocation uses the transient user unit
`chromium-audit-tests-qualified-20261108.service`, with a90-minute ceiling and
a separate `npm-test-qualified-exit` receipt. The preceding service's exit1
exposed the umask-dependent fixture and is retained, not relabelled as success.
Active/running state is never success evidence; require
both the final exit code and the complete-script footer. No recurring job or
boot-enabled service is created.

The qualified invocation completed with `npm-test-qualified-exit` equal to0
and the complete-script success footer. The transient unit has been collected
(`LoadState=not-found`, inactive/dead); no fixture process remains under either
scratch root. The earlier failed unit's failure state was reset after its log
and exit1 receipt were retained. Host logs total approximately1.4MiB and are in
the private acceptance directory, not Git. The source-policy result is a source
scan, not a syscall trace (no traced-open input was supplied).

Qualified full log SHA256:
`1869e28f89b2944f8c0e71a208b45e2b61692d9470a4b6f3d6a9a004b08ba407`.
The interrupted direct run's generated Guest-retirement source and compiler
assembly scratch were removed after confirming no fixture process remained.
The empty private short scratch root is retained for reproducible test runs.

## Not Accepted By These Tests

No new engine link, regenerated full Mojo build, binary ABI/dependency audit,
runtime manifest, AMR or current-source device-launch receipt was produced.
Real UI pixels, OOPIF/Shadow DOM focus routing, IME, driver/kernel behavior,
WebRTC, media and game/scroll performance remain unaccepted for these repairs.
Cross-widget parent-to-OOPIF activation remains the documented compatibility
boundary. Existing optional kernel-source checks keep their explicit skips when
their additional source roots are not configured; this is not hardware coverage.

Detailed host logs are private local artifacts under
`/srv/chromium-build/chromium-pen/acceptance/audit-repairs-20261108-tests/`.
No old artifact manifest or hardware receipt was rewritten to claim a rebuild.
