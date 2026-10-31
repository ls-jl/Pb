# Chromium Native Capture Consent

2026-10-19, following `CHROMIUM_NATIVE_CAPTURE_SMOKE_STATUS.md`. This is the
first consent infrastructure batch, **not enabled Chromium capture acceptance**.
The existing `pen-deny-local-capture` gates remain unchanged. WPE and its data
are untouched; only an isolated ARM64 MEB test application was installed and
removed. Xiaomi 6 was identified in ADB inventory but was not operated on.

## Implemented

- BrowserContext owns a native PermissionControllerDelegate. Only camera and
  microphone descriptors are eligible; screen, workers, unrelated permissions,
  unsupported descriptor extensions and camera PTZ are denied.
- Permission requests require a live active document, foreground WebContents,
  trustworthy requesting/top-level origins and native user activation. A
  supplied request origin cannot grant access for a different document.
- A document-owned grant stores only camera/microphone bits and a context
  epoch. Revocation is constant-time, retains no frames, and invalidates late
  permission callbacks. No permissions are persisted across Profile sessions.
- A separate Views consent surface displays complete, wrapped/scrollable
  requesting and top-level origins. It does not use JS dialogs or DOM UI.
  Webpage JavaScriptDialogManager handlers cannot accept it. Deny is initially
  focused; Escape, 30-second expiry, document navigation/deletion, visibility
  loss, renderer loss, restart and window shutdown cancel pending consent.
- Window layout, keyboard blocking and gesture handling include this surface.
  Ordinary menus and webpage dialogs cannot operate over an active prompt.

The authoritative sources are `chromium/embedder/pen_capture_*`, declared in
the existing overlay manifest; there is no second engine patch implementation.

## Build And Regression Evidence

The frozen source passed `npm test`, including ASan/UBSan tests of the actual
document-grant lease and detach-before-close completion helper. Those tests do
not instantiate Chromium RenderFrameHost/Views and do **not** certify real
document destruction, native prompt interaction or device-track shutdown.
`npm run check` exits 0 with the existing cnpm recommendation and Node warnings.

The ARM64 build uses the pinned Chromium revision and six compilation jobs.
Production dependency admission passes with 11026 targets, excluding Content
Shell and test support. New controller/prompt translation units compile and link.

Private build evidence under `/srv/wpe-build/chromium-pen/`:

- Engine SHA256:
  `5cacf6af48707a749bc281dcb1c22c3e3aa05459b2ce406f6d7d150a69eb28a5`.
- Runtime: `runtimes/pen-cpu-m150-5cacf6af4870-223481de`.
  Manifest SHA256:
  `133ca4a5476f9e3bc4c44b7fbfcc8e87abfa4dbb49dc4cb9d95e7a9968c8947a`.
  Static AArch64 ABI/dependency verification covers 77 ELFs; dynamic capture
  hardware/plugins and public sandbox/licensing remain separate gates.
- Diagnostic AMR: `packages/miniapp-zpq5zpjy/8001779591038450.1_0_0.amr`.
  SHA256: `ead59bca703cddb222bc46c208d4e263def2a87fa43c074d1d64831febbf6990`.
  This is not an ordinary release: CDP, owned-plane capture and a bounded local
  fixture/deadline are explicitly present. DRM capture is not camera capture.
- Full test log: `logs/capture-consent-npm-20261019.log`, SHA256
  `7c7af7172fcafcd343de8cf7436ecad2eacc38797e4913950b41deadac38c1ca`.

Assembly initially rejected the stale default platform receipt; it was not
edited or bypassed. The successful assembly explicitly selects the already
source-matched `platform-system-edges` backend. Original receipts are retained.
The first device-test invocation also refused an AMR lacking the required DRM
capture lease before touching ADB; a new correctly configured AMR was built.

## MEB Hardware Regression

`diagnostics/capture-consent-default-denial-20261019/receipt.json` SHA256:
`400f1250039453f2436b61e4a4b3ee00ee55ce6dbbf2cbdd25576b04a94e47b9`.

On MEB0400008900794, a real loopback secure-context page receives three physical
touch activations. Microphone, camera and screen APIs each return
`NotAllowedError`; exactly three native denial records are observed. No fake
devices or permission override are used and no capture sample is retained.
The newly implemented **allow prompt is not exercised by this denial test**.

Native readiness is 1.496s and Home cleanup is 0.525s in this single sample,
not a performance comparison. The host reports orderly shutdown. MiniApp
2752/birth5863221 remains alive; both capture PCMs are independently observed
closed and taint remains 0. The fixture, test app/data, owned browser/Weston/
supervisor processes and test forwarding are removed. The pre-existing
tcp19317 forward remains intact. No kernel module is loaded or unloaded.

## Required Next Steps

Do not remove the default capture-denial gates simply because this build passes.

1. The follow-on private probe below routes getUserMedia through PermissionService
   before UserMediaProcessor capability discovery. Promote it only together
   with the browser-side device/foreground/active-track owner; the later media
   delegate alone is not that first gate.
2. Add selected-device response and active MediaStreamUI ownership/indicator.
   Stop tracks on hide, navigation, revocation and host foreground loss;
   WebContents visibility alone does not prove control-center arbitration.
3. Implement the verified V4L2 multi-planar/stepwise-size path and ALSA PDM route/
   mono policy. Do not apply vendor plugins that silently enumerate system paths.
4. Then test native Allow/Deny, iframe/top-level origins, late callbacks,
   navigation/hide/timeout, actual frames/audio and complete shutdown on both
   ARM64 SKUs. Capture success, encoding and WebRTC sending are separate tests.

The full Chromium adaptation, GPU/driver repair, H.264/H.265 encoding/decoding,
permission subscriptions, public licensing and sandbox acceptance remain open.

## Workspace Maintenance

Only generated `assets` and `.falcon_/assets` copies byte-checked against their
preserved CRC-valid AMRs were removed: 55 directories, 13813584271 file bytes.
No AMR, receipt, canonical runtime, SDK, source or rollback was deleted.
The private cleanup receipt is
`diagnostics/capture-consent-staging-cleanup-20261019.json`, SHA256
`95b0c55aa4b3059a6ad03abcfd07d7c53cd2c926d14d0cd106237b860e0b5596`.

## Pre-enumeration Probe Follow-On

Parent commit `e0797dc`; 2026-10-19. Patch
`chromium/patches/0270-pen-capture-consent-preflight.patch` routes a physical
getUserMedia request through the existing PermissionService before enqueueing
UserMediaProcessor. Display/tab capture is not admitted. Only one permission
request can wait in each client; cancelled requests, destroyed contexts,
disconnected services and late callbacks cannot enqueue the old request.
The patch is the only maintained engine implementation and replays with the
other 28 production patches; no second source mirror was added.

Ordinary launches still append `pen-deny-local-capture`. The supervisor admits
`pen-capture-consent-probe` only with a positive diagnostic deadline, explicit
diagnostics and an owner-matched, regular, non-symlink mode0600 workdir file
`capture-consent-probe` containing exactly `consent-only\n`. MainDelegate also
requires its native runtime/session/workdir and rejects a conflicting deny
switch. The renderer receives only the internal preflight switch. The media
delegate **always rejects physical access**, even after native consent; this
temporary diagnostic entry is not a new capture-on setting or a release path.

The real supervisor's ASan/UBSan tests check absent/wrong markers, wrong
permissions and a leftover marker without diagnostics. Node fixture tests check
trusted controls, iframe message origin/source isolation and immediate stopping
of every unexpected track. Completion-validator tests reject missing, repeated
or accepted final Home replies. Full `npm test`, `npm run check`, patch replay,
11026-target production dependency admission, ARM64 compilation and 77-ELF
static runtime ABI/dependency verification pass. Initial compilation found a
missing complete Mojo status type; the explicit header was added to the patch
before rebuilding. No stale build receipt was edited.

### Actual MEB Results

`miniapp_session_trial.py --capture-consent-actions --require-orderly-stop`
installs only the fresh owned8450 app. The loopback fixture invokes real
getUserMedia and configured evdev drives native controls, without fake devices,
certificate overrides or a CDP Page-domain permission/dialog handler:

- Autoload without activation is denied without opening a prompt.
- Physical microphone Deny produces no preflight admission. A JS dialog-handler
  call cannot resolve the pending native permission.
- Physical microphone Allow produces one successful preflight, then the
  independent native media delegate returns NotAllowedError. The log explicitly
  confirms the active-track owner is not enabled; this is **not** a claim that
  audio was captured or a claim based only on a missing input device.
- An actual isolated localhost iframe does not inherit the top document's
  permission. Its microphone refusal returns to that iframe; removing its
  pending camera frame cancels the prompt.
- Navigation cancels the old camera prompt and the replacement document does
  not inherit the microphone grant.
- A new native microphone prompt expires after approximately30s and returns
  NotAllowedError. Home cancels the seventh pending prompt exactly once.

Owned-plane screenshots were inspected: the native camera card identifies
`http://localhost:49153` as requester and `http://127.0.0.1:49153` as top-level
origin. This confirms the rendered source distinction for this short fixture,
not arbitrarily long-origin clipping or every rotation/theme.

Single-sample readiness is1.191s and Home cleanup0.741s. No performance
comparison is inferred. The receipt requires orderly shutdown; all test app
data, browser/Weston/supervisor, fixture and test forwarding are removed.
MiniApp2752/birth5863221, firmware CaptureFrame2729/rkaiq424 and taint0 remain
unchanged. Independent post-read finds both capture PCMs closed. The pre-existing
tcp19317 forward remains; the Xiaomi6 is not operated on. WPE/default data and
kernel modules are untouched.

### Private Artifact Pins

All paths below are relative to `/srv/wpe-build/chromium-pen/`:

- Engine SHA256:
  `332e58989c1ce2279374e161a875e4e8fa4f2f4a0d85a6908018abbc2db263ef`.
- Runtime `runtimes/pen-cpu-m150-332e58989c1c-cc066cd3`, manifest SHA256
  `2c21787b84f0526e64326a59cc46c940aa9beb024d697b738c4b81d7d6be1ea0`.
- AMR `packages/miniapp-ishhvopm/8001779591038450.1_0_0.amr`, SHA256
  `a1ab0ed2f381816dcdce95989f7e359e3758dead295bdcd4d596aba60df14b0f`.
- Test log `logs/capture-preflight-npm-fixed-20261019.log`, SHA256
  `33c7ab89217461d3416cc370e6bb274fdbdd8bec7ff079b134490891b15d26c3`.
- Receipt `diagnostics/capture-preflight-native-20261019/receipt.json`, SHA256
  `8feef2f7867b26d83c01086f3b1dd80838629b6565a62a180312d6682e8b32db`.
- Patch0270 SHA256:
  `f579b6d75ca52f9ad111f71f18d36955343c7843a533d9e983dc6a0e288c7c10`.

Update2026-10-19: the next owner/audio prototype and actual MEB results are
recorded in [CHROMIUM_CAPTURE_AUDIO_STATUS.md](CHROMIUM_CAPTURE_AUDIO_STATUS.md).
The consent-only diagnostic described above remains available, while ordinary
packages still deny local capture. The following was the prior continuation
boundary, not a claim that all capture work is now complete.

Next implementation was selected-device response, active capture indicator and
MediaStreamUI stop ownership, tied to fresh MiniApp scene/session evidence.
Browser-side enforcement must complement renderer preflight. Do not mistake
WebContents visibility for control-center foreground authority. Refine broad
navigation revocation for independent subframe documents before enabling real
streams. Consume a native webpage activation (or an equivalent document-bound
admission token) when prompting: the existing transient-activation Boolean alone
does not prove a second API call after Deny came from a new physical click.
V4L2 multi-planar capture, PDM route/mono negotiation, actual frames/
audio, MediaRecorder/WebRTC sending, codecs and second-SKU acceptance remain
required; the full goal is still active.
