# CHERRY glibc 2.29 and Native Focus Investigation

Date: 2026-12-04. Development only; application version stays 1.1.3.
No firmware/library/kernel/boot/device-tree replacement, new GPU/KO
admission, main merge, push or release was performed.

Latest physical-display result: see "Independent Window Follow-Up" below.
Earlier owned-framebuffer snapshots alone did not prove physical scanout;
the user subsequently reported that those packages still displayed black.

## Compatibility Build And Installation

The target identifies as an AArch64 Rockchip RK3566 CHERRY board, kernel
4.19.161, glibc 2.29, 4 KiB pages. No commercial model is inferred.

- Rebuilt NSPR 4.29 and systemd 247 libraries from pinned Debian source,
  retaining upstream gettid syscall fallbacks instead of requiring the
  GLIBC_2.30 wrapper. No libc shim or symbol-version spoofing is used.
- Installed only the selected libraries into a new private runtime. Meson's
  normal RPATH cleanup removes development search paths. Actual exports,
  version definitions and target firmware symbol providers are checked.
- New runtime passed 87-ELF validation, Chromium/ANGLE/WebRTC patch replay,
  JSAPI provenance and actual glibc 2.29 dependency closure. The target's
  own dynamic loader resolved the browser after installation.
- The configured touchscreen path is absent. The new missing-only selector
  validated the unique integrated Type-B touchscreen actually open in the
  active DRM compositor. It does not scan for the first event node or
  admit a device by controller/model name. Existing valid configuration
  remains first choice; unreadable or unusable configuration is not bypassed.
- Preserving-data installation switched to the inactive package slot;
  hashes matched the new AMR and the 32 pre-existing data files remained.

Build source: `03db46e`. Ordinary candidate AMR SHA256:

`3b2998d549cdeef59a2af5ef52578d0f1284f393b7a2e7da1ada847eaa49c930`

Private build/evidence roots:

- `/srv/Pb-build/Pb/builds/cherry-compat-20261204.emwBRq/`
- `/srv/Pb-build/Pb/observations/cherry-compat-20261204.y5snAY/`

## Actual Startup Result

Chromium and the packaged Weston started, using CPU fallback after the
system-Mali GBM probe failed. The allocator KO was not admitted. This is
not GPU acceptance and no 4.19 module whitelist was added.

The current production focus provider has no `$am.hasWindowFocus()` on
this old Falcon. Touch/display leases consequently report focus-unknown
(reason 14); the browser was not physically presented. The renderer/status
file alone is not proof of scanout. GETFB2 also returns EINVAL, but KMS
selected an upper-overlay candidate; this is not the sole current blocker.

Thus glibc loading and touch discovery passed, but ordinary browser pixels,
WebContents touch, keyboard, media and GPU remain unaccepted on this board.

## Non-Fingerprint Focus Alternative

The user requested a new method rather than a Falcon fingerprint whitelist.
The standalone experiment in `tools/diagnostics/native-focus-root/`
compares the current native page element's root with the focused native
window's decor root. It uses exported functions, module identity and
standard C++ RTTI, not private object offsets, function byte hashes or a
commercial-model allowlist. It does not issue browser input/display leases.

| Device | Existing JS focus API | Native root in foreground | Control panel open | Home | Return |
| --- | --- | --- | --- | --- | --- |
| CHERRY | absent/unknown | matches | mismatches; panel=1 | mismatches; top=false | matches after reattachment |
| ordinary Y02 | available/true in foreground | matches | mismatches; panel=1 | mismatches; top=false | matches |
| Y07 | available/true in foreground | matches | mismatches; panel=1 | mismatches; top=false | matches |

The tested probe archive SHA256 is
`13142084421d55b3334e851cb045a7bf9b16cba73ec81d79ffd673c79d2f4aee`.
Exact sources, commands, SDK-object hashes, snapshots and scalar transitions
are retained with the private experiment receipt.

One CHERRY return observation was still unbound at the initial 600 ms
sample. It became a verified match within the bounded three-second window
(the recorded run settled in about 1.68 seconds including CLI/capture time).
That is not an input-latency measurement. Early experiments exposed stale
element observations; page/target/instance generations were then added.
The final native state, not an early screenshot, determines the return result.

## Interpretation And Remaining Work

This is evidence of broader compatibility, not proof of universally higher
reliability. The new method verifies concrete element/window identity and
works when the JS wrapper is absent, but relies on more native ABI exports
and RTTI than the current JS call. Missing capabilities must remain unknown.

Before production integration, bind observations to the browser's existing
session/page generation and 300 ms lease, remove diagnostic disk I/O, and
verify official IME, floating windows, UI stalls, repeated lifecycle changes,
actual browser menu/page touch and control-panel non-transmission. Keep
panel, power and IME arbitration independent; never OR two contradictory
focus answers. No production policy was replaced by this experiment.

All browser-owned processes/planes exited after Home on CHERRY; system
Weston, MiniApp birth identity, boot ID and module set were preserved.
Y02 and Y07 comparison applications were removed after their trials.
No claim is made for Orange, which was not in the online comparison set.

## Production Integration Follow-Up

The sections above describe the earlier investigation and its then-current
blocker. The following results supersede its production-touch pending items;
they do not change the earlier receipts or claim new GPU support.

Production implementation commits:

- `c67dc11544c6d43950798d3ace06075b718da9ab`: integrate the native element-root
  provider with the existing platform touch/display leases.
- `5828ee7f1451216d4f95d602ba68927e4fefadb3`: report the selected provider and
  stop redundant JS focus polling on native-capable sessions.

The frame passes its mounted native element to the platform adapter. A single
UI-looper observation can be pending; its result is fenced by browser session,
page, element identity and generation. Publication returns to the caller
looper and verifies the current on-disk owner, stop marker and monotonic age.
Hidden pages and official IME revoke permission immediately. Native false or
unknown results cannot be overridden by the old JS answer. No model, firmware
hash, function-byte fingerprint or private object-field offset was added.

The native root is the primary source, not a fallback after the JS API fails.
`legacy-am` remains only when the required native ABI is unavailable. The
three tested devices all reported `native-root:focused`; their normal touch
path does not depend on the old full-scene fingerprint or per-touch DRM pixel
inspection. Strict scene observations still have independent capture/official
IME consumers and were not deleted as if they were unused touch code.

### Final Ordinary Package

Version/appId remain 1.1.3 / 8001237796221269. The same preserving-data AMR
was installed on the three targets. No release, push or main merge occurred.

```
/srv/Pb-build/Pb/builds/native-root-integration-20261204.dC1LFv/packages/miniapp-xy9_t1nu/8001237796221269.1_1_3.amr
SHA256 f688a9995b204b3383afc0999194cbeecabe0fbc14a1728ace9c85d10a7bf8bb
```

The package was built from `5828ee7` with a newly compiled JSAPI and the
fingerprint-validated glibc-2.29-compatible engine/runtime. Normal launch
contract, AArch64, ELF/provider closure and package-source checks passed.
This was not a diagnostic timeout/remote-debugging package. Existing
development sandbox limitations were not changed.

| Target | Actual scanout | Native web input | Built-in keyboard | System panel |
| --- | --- | --- | --- | --- |
| CHERRY | CPU fallback, real owned-plane DRM frame | click, two contacts, scroll passed | address entry, web confirm, clear-to-empty, cancel passed | no page events under cover; first new tap passed; same browser/supervisor |
| ordinary Y02 | GPU, real owned-plane DRM frame | click, two contacts, scroll passed | address entry, web confirm, clear-to-empty, cancel passed | no page events under cover; first new tap passed; same browser/supervisor |
| Y07 | GPU, real owned-plane DRM frame | click, two contacts, visual-viewport scroll passed | address entry and live web editing/clear passed; cancel closes without undoing live text | three clean open/close cycles passed, including white-bar close and blank-area dismissal |

CHERRY's final package was independently rerun after the earlier `c67dc11`
integration candidate had passed. Its CPU fallback is a distinct, remaining
GPU issue, not a failure of the new focus or touchscreen path.

### Observation Corrections And Outstanding Fault

- An initial idle keeper used `hal-screen keep`, which synthesizes touches on
  this firmware. It was stopped, its mixed samples retained separately, and
  clean acceptance runs used only a temporary idle timeout. It was not part
  of the production implementation.
- The HTML fixture now observes the visual viewport as well as `scrollY`.
  It disables HTTP caching and uses a fresh document identifier/sequence so
  a cached reload cannot make old counters appear newer than the current run.
  These are fixture corrections, not browser scrolling fixes.
- Native capture can return before PNG writing completes. Host screenshots
  are validated after writing; actual browser frames use a bounded DRM
  capture of the owned plane. No synthetic screenshot counts as acceptance.
- Y07 dismisses its panel when the blank area is tapped. Sending another
  close swipe after that dismissal legitimately reaches the page. Separating
  these actions yielded three rounds with unchanged page contact/click counts
  during cover and an effective first fresh tap after return. Long bottom
  swipes can also trigger system Home; those interrupted runs were excluded.
- One Y07 shared-host crash occurred during the earlier panel/capture trial.
  Its private minidump reports SIGSEGV in Falcon `SkBlitter::Choose`, through
  `SkCanvas::drawPath`, rounded-rectangle drawing and DRM window traversal.
  The observed stack does not contain the new focus adapter, but this alone
  does not prove causation or absolve it. The host restarted under firmware
  control; no intentional host restart was issued. Three later controlled
  panel cycles kept the same new host and browser identities, with no new
  dump. This fault remains unassigned and is not reported as fixed.

### Focused Checks And Cleanup

Passed production-focused checks:

```
bash scripts/test_browser_element_focus.sh
node scripts/test_browser_lifecycle.mjs
node scripts/test_frame_hidden_return.mjs
python3 chromium/tests/test_platform_startup.py
```

The actual focus queue and RTTI walker passed ASan/UBSan checks for ordering,
one pending task, failed posting, stale page/target/session, destruction and
public/multiple/ambiguous inheritance. The hidden-return suite passed 35
cases. This is not a release, four-direction, official-keyboard, media or
input-to-presentation performance acceptance.

Private evidence root:
`/srv/Pb-build/Pb/observations/native-root-20261204.amwb2o/`.
Final CHERRY records use `final-*`; Y02/Y07 have their own subdirectories.
Raw firmware libraries and the crash minidump remain outside Git and are
not diagnostic upload payloads.

The local fixture and temporary helpers were stopped/removed. Test tabs were
closed; existing profiles, cookies and other tabs were not cleared. Owned
browser runtime mappings, overlay planes and temporary GPU modules were
released on all targets. Original module sets and boot IDs matched. CHERRY
and ordinary Y02 retained the original host identities; Y07's earlier host
crash is the explicit exception. Idle timeouts were restored to 60, 600 and
7200 seconds respectively; Y02's saved `rotate90` preference was restored.
No original firmware libraries, kernel, boot or device tree were modified.

## Display-Off Failure Follow-Up, 2026-12-05

The user reported that CHERRY still failed. A live ordinary session using
the previous final AMR had valid native-root input permission and a presented
CPU first frame, then exited with code 93 when the stock 60-second idle
policy disabled the host CRTC. The inactive CRTC has no valid mode; the old
ownership check classified this as an unexpected mode change (ESTALE/116).
The earlier extended-idle tests did not cover this ordinary usage scenario.
Their basic input results do not constitute display sleep/wake acceptance.

Implementation `27545a45795250ed301c458fcaef1727564ed51e` distinguishes a host
powered-off CRTC from a changed active mode. During display-off it revokes
input and withdraws only the browser-owned plane. Fresh zero FB/CRTC values
also prove host retirement without another commit. Withdrawal still rejects
foreign ownership, missing properties and failed readback. It never changes
the CRTC, connector or primary plane. Wake requires the original active mode,
an unoccupied owned plane and valid primary/order checks before presenting;
a temporarily absent host primary is retried by the existing display timer.
The present-versus-power-off race follows the same withdrawal path. Unexpected
active mode changes and ownership conflicts still fail rather than being
silently ignored.

Production KMS and extracted backend callbacks passed focused ASan/UBSan
tests, including inactive CRTC, host-retired plane, host-primary restoration,
foreign takeover, the present race, failed withdrawal and stale completion.
Only the affected platform and JSAPI were rebuilt; the Chromium engine was
revalidated and reused. ABI/provider, dependency, provenance and normal AMR
checks passed for the glibc 2.29 runtime.

Same-version preserving-data CHERRY installation:

```
/srv/Pb-build/Pb/builds/cherry-dpms-20261204.V3OxyN/packages/miniapp-s0j5ydgl/8001237796221269.1_1_3.amr
SHA256 cddc357675deb38c328b81cab25bd241e1d307ecceb12dc1c70a392c8cdfa4d7
```

Actual CHERRY checks, with the original idle timeout unchanged at 60 seconds:

- Natural idle disabled the CRTC; browser, supervisor and MiniApp remained
  alive. Wake restored real DRM scanout in the same browser session.
- Two additional `hal-screen off/on` cycles restored scanout without process
  replacement or code 93. These use the device power API, not direct modesets.
- After wake, native touch expanded the capsule and opened the address
  keyboard; cancel worked. DRM frames are retained before idle, after natural
  wake, after three wakes and with the post-wake keyboard visible.
- Normal Home shutdown then completed with `host_stop`, code 143 and orderly
  storage shutdown. Owned runtime mappings, overlay plane and helper files
  were released; module set, host birth identity and boot ID matched.

Private evidence:
`/srv/Pb-build/Pb/observations/cherry-black-20261204.PACrig/`.
The prior failure receipt is retained separately from the new pass samples.
No GPU support was added: CHERRY still uses its existing CPU fallback. This
follow-up was installed/tested only on CHERRY, not the other devices, and is
not a release, long-duration soak, legacy-vblank-backend or full media test.

## Independent Window Follow-Up, 2026-12-05

The user reported black again, then clarified that the MiniApp launcher was
visible and only the browser was black. The new live session had valid input
permission, an active CRTC and a submitted browser FB, without error 93. Thus
the display-off fix addressed a real, separate failure but was not sufficient
to fix this black screen. Previous framebuffer-only scanout conclusions are
withdrawn as physical-display acceptance.

### Actual Failure And Bounded Comparisons

- The selected Cluster0 window accepted linear XRGB buffers and atomic tests,
  but the VOP reported a sustained `POST_BUF_EMPTY` storm. Removing the owned
  browser window stopped the new underflows.
- The local Rockchip RK356x driver sources document Cluster's AFBC-only
  limitation and RK3566's mirrored second window set. Old DRM exports did not
  express these restrictions adequately. A Smart1 test was accepted and
  reported ACTIVE, yet the user still saw black. Read-only register observations
  also disagreed with its cached buffer address, consistent with mirror use.
- The unbound, independent Smart0 window is labelled PRIMARY by this firmware,
  advertises the active CRTC in its mask, and supports linear RGB. A bounded
  native test used only this unused window; the active Esmart0 system primary
  remained unchanged. The user confirmed seeing its RGB bars and white border.
  The test then withdrew its FB and restored the window's original order.
- Hardware writeback's test-only request returned EINVAL; no capture or
  modeset was submitted. Its connector FB/CRTC were reread as zero. This failed
  route is not hardware-composite proof.
- Old primary-plane CPU readback also appeared black. Adding proper DMA-BUF
  CPU READ synchronization produced the real system UI from the same output.
  This was a diagnostic observation error, not evidence that the system UI
  itself was black. The private capture tools are outside the delivered AMR.

### Production Window Selection

Implementation `e4f2962f87cfbc1abc9003141b885daee1aa83cb` adds a small platform
capability policy. It matches the Rockchip DRM driver and exact generic SoC
compatible (`rockchip,rk3566` / `rockchip,rk3568`), not a commercial board name,
firmware hash or function fingerprint. The exported immutable window NAME
identifies hardware blocks. RK356x Cluster linear scanout is rejected; RK3566
mirror windows and unidentified windows are rejected. Ordinary overlay
candidates remain preferred within the existing placement/submission order.

If no suitable overlay remains on RK3566, an independent Smart0/Esmart0
labelled PRIMARY may be selected only when unbound (FB=0, CRTC=0), compatible
with the active CRTC, and accepted by the normal test-only submission. The
currently occupied system primary, occupied windows and cursors are never
candidates. Existing present/resume/withdrawal ownership checks still apply.
No CRTC, connector, system-primary state or DRM-master ownership is changed.
This is a SoC hardware restriction adapter, not a new GPU/KO allowlist.

Production KMS source tests, ASan/UBSan and backend callback tests cover mirror
and AFBC rejection, board-name-only non-matches, inactive-primary selection,
occupied-primary refusal, generic-policy refusal of primary fallback, mode
changes, sleep/wake, stale events and failed withdrawal. The actual source is
compiled into these tests, not copied into a test-only reimplementation.

### Final Browser Package And Physical Feedback

Version/appId remain 1.1.3 / 8001237796221269. Same-version preserving-data
installation was performed only on CHERRY:

```
/srv/Pb-build/Pb/builds/cherry-window-20261205.KL237c/packages/miniapp-_9om1p39/8001237796221269.1_1_3.amr
SHA256 33ca5c1f6b2074c8110aa392ff92649d3da791693f168ee52ad43887ede24011
```

The final package passed AArch64, actual glibc 2.29 provider/dependency,
license, source binding and ordinary launch-contract checks. The affected
platform and JSAPI were rebuilt; the qualified engine was revalidated and
reused, without another Ninja. It automatically selected Smart0/plane 66,
while Esmart0/plane 51 remained the system primary. CHERRY still uses CPU
fallback; no Mali/allocator/KO admission or GPU-support claim was added.

The user confirmed the actual browser webpage and capsule were visible, then
confirmed that the keyboard remained visible after the scrolling check.
There were no new `POST_BUF_EMPTY` lines after the corrected browser start;
old kernel errors were retained rather than cleared.

A subsequent fresh browser session was exercised without any browser-FB
readback: keyboard draft edit/cancel, control-panel withdrawal/restoration and
one display-off/on cycle completed with the same browser/supervisor identity.
The original 60-second idle setting was restored. Physical confirmation of
that final no-readback round was requested separately; software state alone
is not counted as its physical confirmation.

Private evidence and diagnostic sources:
`/srv/Pb-build/Pb/observations/cherry-scanout-20261205.rdkEGW/`.
The `browser/` subdirectory contains final-package receipts, scanout metadata,
images and the no-readback trial. Other devices were not reinstalled or
functionally accepted for this window-selection change.

### Final Cleanup

Normal Home shutdown of the final session completed with `host_stop`, code
143, `shutdown=orderly` and `everReady=true`. Runtime mappings and the owned
window were released; the occupied system primary was untouched. The original
module set, MiniApp host birth identity and boot ID matched the pre-install
record. The idle timeout was confirmed at 60 seconds. Both temporary native
probe directories were removed and their absence was independently reread.
The installed package and user data were retained. No other device was
installed or operated in this display-window investigation.

## Subsequent GPU Investigation

The later [CHERRY GPU investigation](CHROMIUM_CHERRY_GPU_STATUS.md) adds an
explicitly approved measured r25 userspace fallback and output-fence support.
It records actual ordinary GPU first presentation and an isolated Chromium
WebGL2/scanout sample. The earlier CPU-only receipts above keep their original
scope. The follow-up also records a normal-profile memory-pressure/host-exit
problem that remains unresolved; it is not full CHERRY stability acceptance.
