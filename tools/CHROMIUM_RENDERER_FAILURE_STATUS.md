# Native Renderer Failure Recovery

## Verified Baseline

`renderer-failure-baseline-20261016-c` reproduces the missing recovery surface
on the retained fbb CPU engine. The collector verifies the runtime executable,
renderer role and PID birth, then sends SIGKILL only to that owned renderer.
The native toolbar survives but the content region is black, with no native
Retry/Home controls. The failed receipt and retained DRM capture remain failed.

The old keyboard already ends as superseded/frame_deleted in this observation.
This is not evidence of a reproduced late-input write or keyboard leak. The
new liveness checks below cover the documented case where a RenderFrameHost
survives process death; the first SKU happens to delete it in these trials.

Earlier diagnostics never reached process termination: the loopback fixture
was not routed, then an untrimmed readlink result failed its ownership guard.
Both are retained as harness failures, not renderer-crash evidence. The final
collector uses the declared LAN fixture and keeps the ownership checks.

## Production Behavior

- A native Views recovery surface appears inside the existing WebView. It
  offers Retry and Open home, with Chinese/English and light/dark text/colors.
  No renderer HTML, JavaScript input setter, framebuffer readback or new UI
  dependency is used. Neither process death nor the recovery surface reloads
  automatically; navigation requires an explicit native action.
- The current recovery surface is a sibling native Views layer above WebView,
  below menus/dialogs, using the same content geometry. A pending recovery hides
  webpage input until a new primary document commits. Chromium clearing its
  crash status when Retry starts is not enough to dismiss the surface. Stopping
  that navigation preserves Retry/Home; creating another logical tab clears
  the old recovery state. No framebuffer copy is involved.
- Primary-process loss invalidates pending tab operations/document callbacks,
  clears chrome touch/scroll state, cancels web dialogs and restores toolbar
  access. The current committed tab snapshot is retained; no internal error URL
  is written into history or used to overwrite the session with one tab.
- NativeKeyboard explicitly invalidates web requests on primary-process loss.
  Both opening and current-target checks reject non-live focused frames, even
  if their frame/node IDs remain cached. Native address/settings editors are
  not treated as dead webpage targets. Existing UUID/session/sequence guards
  and cancellation/preview policy remain unchanged.
- Tabs can leave crashed contents without dispatching unload to a dead
  renderer. Native error controls use the existing geometry/theme system;
  toolbar, menus and Profile data are not replaced by a separate browser.

## Actual CPU And Mali Trials

`renderer-failure-cpu-20261016-a` and `renderer-failure-gpu-20261016-a` each pass
three controlled renderer terminations on the first aarch64 SKU, native 960x266:

1. Create three logical tabs using native UI and open the real global system
   keyboard. Terminate the owned renderer while editing; its request ends as
   superseded. Naturally dismiss the old IME and physically click native Retry.
2. A fresh physical input opens a different request. An explicit negative peer
   publishes the old ID with the valid current session; it does not edit or
   replace the new request. Natural Q/confirm produces exactly one trusted
   native input. Terminate again and physically select the configured local Home.
3. Arm before-unload through a trusted fixture button and start native New.
   Terminate while its leave dialog is pending. Readonly SQL still has the
   original three IDs/active flag. After Retry, one explicit New produces only
   the fourth tab; the unaccepted pending operation is never committed.

Browser, Weston and GPU/Viz PID/birth cohorts remain unchanged through all
three recoveries per path. Only renderer identities change. At every observed
stage there is one active page target, not hidden WebContents. Real browser
Cookie/LocalStorage markers survive recovery and Home; these are synthetic
same-origin markers, not a claim about all authentication/HttpOnly scenarios.
Mali composition/WebGL progress and scoped maps pass before/after the GPU case.
No paid game, Douyin or user Profile/Cookie is involved.

The collector observes a one-second no-commit window before manual recovery;
this is not proof that arbitrary site scripts never refresh. It waits for the
actual input gate after natural Cancel, never forces foreground permissions or
uses the broken external-close API as a rescue. Screenshots and control clicks
verify that the native surface is rendered and functional, not just a log line.

## Aborted Retry Regression

`recovery-abort-baseline-20261016-b` reproduces a separate defect in the 5cd
build: physically select native Retry, intercept only the owned fixture's main
document before network delivery, then physically select toolbar Stop. The
document fails with ERR_ABORTED and never commits, but WebView hides the crash
overlay and leaves a black content region. The next native recovery-button tap
does nothing. Its failed receipt and screenshot are retained. The earlier `-a`
trial failed to enable a renderer-dependent CDP domain after process death;
that is a harness timeout, not an additional browser defect.

The collector now enables interception before renderer loss, without enabling
the Page dialog handler. `recovery-abort-cpu-20261016-a` and
`recovery-abort-gpu-20261016-a` both pass on the first SKU/native geometry:

- Stop before commit preserves the visible native recovery surface; a second
  physical Retry recovers the fixture and genuine keyboard input.
- All three controlled renderer terminations still preserve Browser/Weston/GPU
  identities, logical-tab IDs, synthetic Cookie/LocalStorage, old-response
  rejection, Home recovery and pending-tab cancellation.
- Home ends both sessions orderly, with cleanup measured at 0.729s CPU and
  0.941s Mali. These are individual observations, not performance acceptance.
- Mali composition/WebGL and scoped process mappings are checked before and
  after fault recovery. No cloud game, live Douyin or user data is used.

Current unstripped engine SHA256:
`276cb069530fce100166659f947cef0b54311c23ef2f1ebb59964d023f685318`.
Stripped SHA256:
`a0f5a4cab51b69a08f20872906ae1ec2b0e854a171ff8985d4c8ae65507c72b7`.
CPU AMR: `4c042c8d25a41695178eee4a0df966382875e665a07d64a09c4905ac860bb108`.
Mali AMR: `0469bd87541c4c47631787f61b68b58a806a116e6090a00b19edfdd9fec10960`.
The local six-job/one-link build, source/overlay, production dependencies, ABI,
closure and archive checks pass. `recovery-abort-npm-20261016.log` records the
full passing test suite, including production helper ASan/UBSan and CPU/Mali
abort-collector refusal of existing data. `npm run check` exits zero but retains
the existing optional-cnpm/deprecated-Node warnings; it is not warning-free.
This does not inherit the earlier engine's rotation/media/performance matrix.
The unchanged 276 engine subsequently passes OOPIF-only crash and native-focus
recovery in `CHROMIUM_CHILD_RENDERER_STATUS.md`; that separate batch does not
extend these primary-renderer fault receipts to other geometry or firmware.

## Previous 5cd Build And Boundaries

Unstripped engine SHA256:
`5cd72e063a1ca297bc5aaf3aa660aeccfe9976c9e2416436dd5269fdc5ed7f98`.
Stripped SHA256:
`0dc9a013da4f8cb7ad6261568818c61d448728437fcaa1d390e4e6001ca1c542`.
CPU AMR: `0104c284585ea258e1447f6c44eb308338fd0eab907a2993f848d64667a37bfa`.
GPU AMR: `741ffecd19732f2d7aff625d6124d87cefbb48be11c78921376d5175ad8a28d6`.
The six-job/one-link local build replays 26 patches, verifies 148 inputs and
11,023 production dependencies; ABI, closure, archive and manifest gates pass.
No Shell/test-support dependency or library is added. Startup remains the
native spawn/supervisor ELF chain, not run.sh. WPE/default data remain intact.

`renderer-failure-npm-20261016.log` records full passing host tests, including
the actual production geometry/store/keyboard helpers under ASan/UBSan.
New fixture/preflight tests exercise the actual controllers and fresh-data
refusal; this is not a full Chromium/Views sanitizer build. The safe prototype
fixture must create zero tabs and cannot modify an existing store.

This accepts first-SKU native CPU/Mali recovery from controlled SIGKILL, not
actual OOM, GPU-process/decoder failure, unresponsive renderers, isolated-child
process failure, interrupted Profile/GPU restart, every direction/theme/locale,
performance, textarea firmware, composition/selection or another SKU. Those
remain separate gates. The complete adaptation and public-release goals are
not marked finished by this batch.

`renderer-failure-gpu-recovery-20261016.json` verifies all owned children,
modules, plane75 framebuffer, IPC, forwards and test installation are gone
before normal device recovery. Stock MiniApp and taint zero are verified
afterward. Staging cleanup checks exact content against retained AMRs before
removing sixteen duplicate trees (2099055664 logical bytes, zero mismatches).
Source, SDK, canonical runtimes, rollback AMRs and raw failed/passing evidence
remain available. No firmware configuration or user WPE data is changed.

The subsequent cache cleanup removes about 0.9GiB of disposable host npm/pnpm/uv
cache, without deleting the SDK, firmware dumps, source or rollback artifacts.
`recovery-abort-stage-prune-20261016.json` records eight exact AMR duplicate
staging trees removed (1093918868 logical bytes, zero mismatches). The sealed
AMRs, canonical runtimes and raw failed/passing evidence remain available.
`recovery-abort-gpu-cleanup-20261016.json` verifies owned processes, modules,
plane75, IPC, forwarding and test installation are gone before normal recovery;
stock MiniApp is running and kernel taint is zero afterward.
