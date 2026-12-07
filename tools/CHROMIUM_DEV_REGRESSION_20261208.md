# Dev regression after CHERRY heap integration

## Scope

- Baseline: local `dev@57f168a`, including qualified CHERRY 4.19 heap loading.
- Application: `8001237796221269`, version `1.1.4`, unchanged.
- No changes to `main`, no push, release, OTA upload or stock firmware changes.
- Tests use disposable diagnostic data; the ordinary browser Profile is retained.
- Status: completed within the tested scope; no new production-function regression
  was demonstrated. Repairs are committed on `dev`, not published.

## Repairs made during this audit

The defects found so far are in regression coverage and test infrastructure,
not demonstrated production browser defects. Production GPU/heap/input behavior
has not been changed to make a failing test pass.

1. Update, navigation, progress and toolbar fixtures now instantiate the current
   portal, proxy and capsule lifetime state. Restart/cancel and late callback
   assertions remain enabled and exercise the production methods.
2. Menu tests execute the current scrollable content and viewport layout rather
   than searching for a removed implementation. Portrait capture tests use valid
   toolbar geometry and keep the invalid-geometry rejection case.
3. Exit tests cover the current update/flush exit codes with real SQLite state.
   GBM and damage fixtures cover pitch, all three buffers, held parent leases,
   backpressure and subsequent reuse. Capture link stubs reject unintended calls.
4. Heap and parent-surface regressions are registered in the source test entry
   point; parent-surface coverage is also included in the sanitizer runner.
5. License tests distinguish immutable historical metadata from the active
   network114 source binding. Historical notices and metadata were not rewritten.
   The extension worker test retains its pre-import digest as provenance and pins
   the actual tracked original bytes separately.
6. The swap ownership sanitizer has its own bounded 2 GiB file-size allowance,
   since its real 1 GiB file cannot fit under the general 64 MiB test cap. All
   kernel swap calls remain mocked. The ordinary per-test cap is unchanged.
7. The native tabs sanitizer oracle uses the repository's non-PIE linking pattern;
   the same assertions and ASan/UBSan remain active, with the same timeout.

## Host validation

- `npm run test:sanitizers`: passed, 32 named runner groups.
- `npm test`: final integrated run passed, exit 0. Shell syntax, native shared
  tests and standalone policy passed; the latter checked 3250 files, with 0 errors.
  An earlier non-gating remainder sweep was used only to locate additional
  failures, not counted as a pass.
- Additional unittest discovery: all 34 suites passed in a fresh complete sweep.
  A repeatable PIE sanitizer executable timeout in the tabs oracle was repaired;
  its focused rerun also passes all 24 tests without increasing the timeout.
- Source patches, AArch64/ABI, dependency and source-bound launch checks remain
  required. Existing runtime/engine bytes are reused only through those checks.

## Device results

The core pass below includes actual native menu navigation, clipboard history
paste, four manual hot rotations with drag scrolling, continuous local H.264/AAC
video frame callbacks, real fullscreen entry/exit, and ordinary-package restore.
GPU evidence includes actual presentation and the pinned packaged g29 mappings
in GPU/Weston processes, not only the native probe result.

| Device | Core | Extended WebGL/download/backend checks |
| --- | --- | --- |
| CHERRY | Passed | WebGL/download passed, CPU-to-GPU passed in a separate session |
| Y02-1 | Passed | Passed |
| Orange | Passed | Passed |
| Y07 | Passed | Passed |
| Ordinary Y02 | Offline | Not tested in this run |

All four devices' WebGL2 retained their document and GL context across all four hot rotations,
continued advancing frames, reported Mali-G52, and matched all four expected RGBA
colors. Native download confirmation, exact 256 KiB hash verification, and native
delete confirmation passed without reloading the downloads document. Explicit CPU
did not map Mali or start an owned GPU/heap; re-enabling GPU presented with g29.
Y07's borrowed system driver and heap remained untouched throughout.

## Evidence and interpretation

Private evidence root:
`/srv/Pb-build/Pb/acceptance/dev-regression-20261208/`.

Build and runner root:
`/srv/Pb-build/Pb/builds/dev-regression-20261208/`.

Failed attempts are retained separately. In particular:

- Old ordinary packages correctly failed the current-source launch contract;
  an unchanged-runtime, newly bound ordinary package was then produced.
- An 800 px fixture was too short to scroll on Y07. The test now uses 3600 px;
  this is not evidence of a browser inertia defect.
- Download confirmation appeared correctly, but its layout coordinates are
  deliberately absent from privacy-filtered logs. The runner now executes the
  production dialog geometry, checks the visible button outline and uses native
  touch, rather than expecting private coordinates in retained logs.
- An ADB completion envelope was lost during a CHERRY process-exit census.
  Cleanup and data restoration passed. Only this read-only census has bounded
  retries; missing RPC completion is never accepted as proof of cleanup.

## Boundaries not certified by this run

- Physical speaker loudness/hearing, optical flicker and actual sensor poses.
- Hardware-decoder selection solely from video frame callbacks.
- Live public OTA installation, real camera/microphone capture, Bluetooth headset
  listening and full extension compatibility on arbitrary sites.
- Offline ordinary Y02 or any other firmware combination.
- A formal input-latency/frame-pacing or real-game performance comparison.

## Cleanup and package

Final read-only `postflight.json` passed for all four online devices:

- Same ordinary package contract installed, recorded Profile/Cookie/site-state
  hashes unchanged, prior
  diagnostic directory restored by inode, helper application removed.
- Browser, private Weston, GPU owner and own swap absent; no newly retained owned
  modules, no new matching kernel faults, unchanged shared host PID and boot ID.
- Original screen timeout and sensor sampling restored. No firmware was changed.
- Local fixture port and owned ADB forwards closed. This run created no reverse
  forwards; the old pen ADB daemon does not support querying reverse forwards.

Ordinary package (not a new release):
`/srv/Pb-build/Pb/builds/dev-regression-20261208/packages/normal/8001237796221269.1_1_4.amr`

SHA256: `1b16354ccd0d15379b338b42692e85eb497e3b80c58522b78c6e1c56abc8e4a7`.

The ordinary package and its receipt were archived byte-for-byte and passed the
current production-source launch gate again. The source snapshot is `a508d06`;
later commits change tests and documentation, not runtime production sources.
The engine was not needlessly rebuilt. The diagnostic package is private and was
removed from all devices; the ordinary package has no diagnostic port or timer.

No production diagnostic reports were uploaded. No cloud-gaming time was used.
Both packages deliberately omit the log upload token for this local test run.

The successful host logs, previous failure logs and sanitizer logs are archived
under `acceptance/dev-regression-20261208/host/`; the machine-readable summary is
`acceptance/dev-regression-20261208/validation-summary.json`. Raw logs and device
identities remain outside Git. A pre-existing EOF whitespace warning from patch
`0850` was retained as a warning; patch bytes and historical license pins were not
rewritten to silence it.
