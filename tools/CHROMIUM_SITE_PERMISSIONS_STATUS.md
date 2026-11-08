# Site Permission Consistency (2026-11-04)

## Scope And Root Causes

This change covers physical camera/microphone permission requests, not automatic
approval of capture or support for every Chromium permission type.

The previous delegate required both Content's transient-activation flag and a
separate five-second, single-use pen tap token. Delayed calls, keyboard-initiated
requests and consecutive microphone/camera requests could therefore fail before
showing consent. Renderer preflight also rejected every second pending request
in a frame. Both gates are now covered by executable negative controls.

## Current Behavior

- Eligible foreground requests reach native consent without an additional tap
  deadline. Camera and microphone requests are queued, not silently discarded
  merely because another confirmation is open. Matching queued requests reuse
  the document's completed grant. Renderer/browser queues remain bounded.
- Allow applies only to the requesting document and device mask. Explicit Block
  lasts for that document; closing or timing out a prompt does not create a
  persistent site ban. Reload, tab replacement or foreground-authority revocation
  clears grants. No permanent origin grants, database schema changes or shared
  Profile permission store are introduced.
- Secure-context, active-document, origin, iframe Permissions Policy, native
  consent, capability and host-authority checks remain. Worker, screen-capture,
  unsupported descriptors and privileged embedded-requester APIs do not gain
  new permission. A page's iframe policy cannot be overridden by the native UI.
- The address-bar permission control opens the same live panel as Settings /
  Privacy & cookies / Site permissions. It shows the top-level origin,
  the last requesting frame when applicable, device-specific status and the
  last native decision. Controls block/reset a permission or reset the page and
  its descendants. Controls hold weak document/Window identities, not stale RFH
  pointers. Long origins/reasons wrap and contribute their actual list height.
- Navbar status distinguishes requesting, starting, actually capturing, allowed
  but idle, blocked, dismissed and device failure. Recent states are kept per
  live document and resource (bounded to 32), including requesting iframes.
  The panel shows canonical origins without truncating their stored identity.
  Mixed active/denied states show both counts; full details remain available in
  the panel and accessibility text. The narrow navbar may elide text.
  Coalesced in-process notifications refresh the control and an open panel;
  display queries do not consume authority or poll files.
- Logs contain fixed reason IDs and masks, not URLs, device IDs, input, or media.
  Camera-only and joint capture indicators no longer say microphone-only.
- Audio-route failure after valid consent is `TRACK_START_FAILURE_AUDIO`
  (`NotReadableError`), not `PERMISSION_DENIED`. Authority loss still takes
  precedence. Missing and busy devices keep distinct results and UI reasons.

Content/Blink can reject requests before the embedder for insecure contexts or
iframe policy. A generic `NotAllowedError` is not proof the user pressed Block;
the permission panel describes the current checks without claiming an unseen
request reached the native delegate.

## Evidence And Delivery

Actual delegate methods/header APIs, grant/reset state, notifications and Renderer
patch fragments pass ASan/UBSan with mocked Content/Mojo/UI boundaries. Tests
cover async/no-activation requests, independent/duplicate requests, refusal,
dismissal, reset, policy/origin/host failures, queue limits, navigation/epochs,
cross-frame/context isolation, callback reentry/destruction and stale replies.
The real capture-session Request/AudioReady/Retire methods additionally verify
hardware-versus-authority failures. These are not physical capture acceptance.

Real ARM64 Chromium flags/headers/code generation pass for the changed delegate,
prompt, sessions, Window, menu and strings. Patch `0630` follows the unchanged
preflight patch and replays with the complete pinned production series.
The consent fixture now expects native confirmation for an automatic foreground
request; explicit refusal is reset by a new document before retrying.

## Application 1.0.4 Delivery

The engine build, production dependency gate (12,255 targets), complete
65-patch/dependency replay, 280-component/288-file original notice discovery,
ARM64 ABI and static runtime closure checks passed. Driver, media, platform and
JSAPI inputs were not changed. Build concurrency was explicitly limited to two
jobs on the memory-constrained host; repository defaults remain unchanged.

- Final engine SHA256: `bed6a0515f980c3347cc9306241e44161588ef5fcaf23ccfea670aaca38cd241`.
- Final runtime: `/srv/wpe-build/chromium-pen/runtimes/pen-m150-bed6a0515f98-9f4b7d4bbf986291`.
- Final ordinary AMR: `/srv/wpe-build/chromium-pen/packages/permissions-final-ordinary-1.0.4-20261104/miniapp-n1w9xbjy/8001779591038450.1_0_4.amr`.
- Final AMR SHA256: `c532cd0236cba604a40e6a91a5db54ef584d33eae4115594f11e118a419e1dbb`.

Both online devices were confirmed AArch64 and installed through the current
content-bound source/archive gate, preserving existing data. Orange is with the
user and received no further operations.

- Y02: old owned browser exited via normal Home before installation. The first
  touch smoke incorrectly assumed native orientation and failed without changing
  the saved `rotate90` mode. The corrected collector reads the verified live
  browser CLI plus supervisor environment, validates the measured template and
  direction, and tests actual panel coordinates. Its 14 host admission/geometry
  cases pass, including all four modes and duplicate/mismatched field rejection.
  The exact installed 1.0.4 then passed GPU presentation, physical address edit,
  keyboard Cancel and orderly Home exit with panel 280x936/touch rotation 0.
  The user's direction was not changed. Report:
  `/srv/wpe-build/chromium-pen/permissions-final-1.0.4-y02/result.json`.
- Y07: installation/data preservation passed, but the actual launcher remains
  obscured by the pre-existing rounded dark overlay. No launch point was assumed
  and no unrelated app/framework was terminated. Startup, permission UI and
  physical capture acceptance remain pending. Report:
  `/srv/wpe-build/chromium-pen/permissions-final-1.0.4-y07/result.json`.

Both final checks found no named browser/supervisor/Weston/copy-helper process.
Y02's existing taint 4096 and Y07's taint 0 remained unchanged. These ordinary
startup/input trials do not certify the new permission panel's rendered pixels,
the user's particular website or real camera/microphone capture. No capture,
cloud game or media transmission was started during this delivery.

## Application 1.0.5 Navbar Delivery

The navbar and live per-frame/resource panel are built into the production
Views shell. The new control preserves the existing 44/80px toolbar and content
inset, reserves URL space, and refreshes an open permission panel without a
timer or filesystem polling. Source-qualified geometry logs contain counts and
rectangles only, not origins. No GPU, bridge, media, database schema or system
driver inputs were changed for this batch.

- Build engine SHA256: `03435d6bd32b04b69349293804b21021bcb8a7593bb8a1e1a6e57df3ceb13259`.
- Packaged, stripped engine SHA256: `2f81a8f785ce18e243e8d9c9dbf6758840975fb1b22efda21fa916095efed913`.
- Runtime: `/srv/wpe-build/chromium-pen/runtimes/pen-m150-03435d6bd32b-d030178f63603d53`.
- Ordinary AMR: `/srv/wpe-build/chromium-pen/packages/permissions-navbar-final-ordinary-1.0.5-20261104/miniapp-9_9sisse/8001779591038450.1_0_5.amr`.
- AMR SHA256: `abbc2c18621899c6bdef1c69318f177013d1416d9f7b2d970a4c4ceb0e2fae82`.

The earlier `f270059b...` / `d4f3f760...` navbar build is intermediate, not the
final artifact above. A later review reproduced two missing cases before fixing
them: a live-but-inactive BFCache document remained in the event snapshot, and
committed navigation did not refresh the navbar. Actual `Events()` now filters
active/live frames; actual `DidFinishNavigation()` refreshes permission UI for
both main-frame and iframe commits without rewriting address edits. Both new
executable regressions failed on the preceding source and pass after the fix.
The initial full-repository run was intentionally terminated before changing
production source; its partial result is not claimed as final acceptance.

Engine compilation, the production dependency gate, complete patch/dependency
replay, source-bound original notices, runtime ABI/closure and content-bound AMR
checks pass. The actual status/notification/lease methods pass ASan/UBSan with
mocked Content/Views boundaries, including mixed active/denied states, multiple
frames, stale documents, theme/language and panel refresh. The launcher helper's
17 host cases pass, including admission before device access and strict native
button/address geometry. These do not certify rendering pixels or hardware.
The frozen final-source `npm test` exits0, ending with `check_repo: all checks
passed`; standalone source policy checks 2,335 files with zero errors. Log:
`/srv/wpe-build/chromium-pen/logs/permissions-navbar-final-1.0.5-npm-test-20261104.log`.
This includes the new permission/navigation methods and actual-state sanitizer
fixtures, not whole-engine ASan or physical capture certification. Optional
kernel-checkout suites retain their explicitly reported environment-dependent
scope. The native UI detector reports regex-only checks for C++ files; it is not
a pixel, contrast or real-device visual acceptance result.

- Y02: during the intermediate trial an already reopened, identity-verified
  1.0.4 browser was stopped through normal system Home; the initial collector
  correctly refused to overwrite mapped libraries. The final trial installs
  the exact 1.0.5 artifact above,
  preserves existing data and the current native 936x280/touch270 configuration,
  presents with GPU, opens/cancels the real address keyboard, physically opens
  the permission panel from its actual navbar bounds, then exits via Home.
  Report: `/srv/wpe-build/chromium-pen/permissions-navbar-final-1.0.5-y02/result.json`.
- Y07: installation and data preservation pass. Twelve bounded real primary
  snapshots still show the pre-existing rounded dark overlay covering the
  launcher. No hidden coordinate, unrelated process termination or framework
  restart is used. New navbar/startup/physical capture remain unaccepted.
  Report: `/srv/wpe-build/chromium-pen/permissions-navbar-final-1.0.5-y07/result.json`.

Both collectors finish with no named browser/supervisor/Weston/copy process.
A subsequent explicit read-only census verifies both boots, MiniApp PID/birth
and taint unchanged, with plane75 disabled and framebuffer0. Y02's successful
collector also verifies the module set returned; Y07 never starts a browser or
loads a browser module in this trial. Orange receives no operations. This
delivery does not establish actual camera/microphone capture,
all permission types, the user's particular website, visual/optical correctness
or public release approval. The collectors do not request a capture, recording
or media-sending workload. The final read-only census also matches the installed
stripped engine to the content-bound AMR manifest on both devices; comparing to
the unstripped build hash would be an invalid test. Receipt:
`/srv/wpe-build/chromium-pen/permissions-navbar-final-1.0.5-health.json`.
