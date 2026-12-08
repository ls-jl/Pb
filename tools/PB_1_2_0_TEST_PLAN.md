# Pb 1.2.0 Release-Candidate Test Plan

## Scope Amendment, 2026-12-09

The subsequent user request adds Y07 to the device matrix and authorizes a
1.2.0 release and main integration after repairs and acceptance. Ordinary Y02
remains excluded while it is used for another operating-system test. Previous
two-device evidence retains its original source/package bindings; it does not
certify a later rebuilt candidate or an untested Y07 case. The existing
security, licensing and source-delivery checks remain separate from functional
device acceptance. Long-text preview stalls found during this run require
repair and remeasurement before claiming that performance acceptance passed.

## Scope And Baseline

- Requested on 2026-12-08, Asia/Shanghai. Execute after preparing this plan.
- Functional baseline: `dev@3dc9ec6`; candidate version: `1.2.0`.
- Application ID: `8001237796221269`. Preserve existing user data and firmware.
- Device scope: Orange/Y01 and Y02-1 only. Do not test or wake Y02, Y07 or CHERRY.
- Use the same admitted ordinary AMR on both devices. Private instrumented
  packages may measure internals but do not replace final ordinary-package tests.
- Work on `dev`. No main merge, push, release or public OTA publication during
  this test run. Publication is a separate decision after reviewing results.
- Keep per-attempt failures, package hashes, source and toolchain bindings.
  Missing physical observations, equipment or interfaces remain unverified.

## Execution Order

1. Record device identity, installed payload/data and recoverable original AMR.
2. Run the complete source suite, sanitizers and production package checks.
3. Record same-device baseline performance before installing the candidate.
4. Execute Orange then Y02-1; never inject touches into two devices concurrently.
5. Repair demonstrated defects, rerun affected tests and repeat final smoke on
   both devices using one final ordinary-package hash.
6. Restore data, orientation, sensor/idle policy and owned resources; deliver
   the candidate, receipts, failure list and per-device acceptance matrix.

Raw evidence belongs outside Git under
`/srv/Pb-build/Pb/acceptance/release-1.2.0-20261208/`.
Builds belong under `/srv/Pb-build/Pb/builds/release-1.2.0-20261208/`.
Only sanitized summaries and test sources belong in Git.

## Host And Package Gates

| ID | Coverage | Required result |
| --- | --- | --- |
| H01 | Clean/frozen source, pinned Chromium, all engine/dependency patches, overlay | Exact inputs; no modified historical receipt or old-project fallback |
| H02 | `npm test`, `npm run test:sanitizers`, additional existing discovery suites | Complete exit-zero runs; timeout and unavailable ASan dependencies are not passes |
| H03 | Native controller, ownership, filesystem, update, IME and late-callback tests | Actual production logic; negative cases remain enforced |
| H04 | AArch64, actual glibc 2.29/2.31 provider resolution, dependency closure | No bundled replacement glibc/loader; neither device result certifies an old-glibc firmware |
| H05 | GN/link dependencies, notices, driver/source delivery, archive contents | No Content Shell/test runtime; licenses and corresponding source bound to payload |
| H06 | Version, appId, normal native touch, native launcher, source-bound launch contract | `1.2.0` consistently; no debug port, test URL, capture flag or exit timer |
| H07 | Ordinary process UID/caps, isolation, temporary swap and cleanup | Record actual isolation; do not equate UID drop/no_new_privs with sandbox |
| H08 | No credentials/logs/ELF/KO/AMR in Git; archive and evidence hashes | Secrets remain external; source delivery does not include private captures |

Use six compiler jobs and one linker, one Ninja per output directory, and the
existing disk reserve. Retire only verified unused generated duplicates; keep
source, current inputs, original/rollback packages and test evidence.

## Two-Device Functional Matrix

Every row has independent Orange and Y02-1 results. Run both landscape modes
and both portrait modes where the feature is orientation-sensitive.

| ID | Cases | Evidence / oracle |
| --- | --- | --- |
| F01 | Cold launch, warm launch, periodical table before browser, Cr/Pb five taps, return/Home | Actual MiniApp flow, first presented frame, no skipped entry or fatal startup error |
| F02 | Table light/dark, zoom/pinch/drag, controls hiding, all 118 elements | Native captures plus data/vector regressions; no simulated mockup |
| F03 | Capsule sizes/circular buttons, portrait fixed navigation, landscape clearance/new pull, horizontal collapse | Real touch and shared draw/hit geometry; no accidental editor/menu action |
| F04 | Tabs/plus/menu/progress, long URLs, 8/50/100 logical tabs, background child-mode inheritance | One active ordinary WebContents, preserved stacks, no default-session overwrite |
| F05 | Every `pb://` route, direct entry, internal back/forward/left-edge return, settings persistence | No ordinary-tab replacement, no same-page reload or scroll-position jump |
| F06 | Native single/multitouch, drag/fling, left-back/right-tools, system edge, panel takeover/return | Trusted page counters; zero covered-scene page clicks; fresh first contact works |
| F07 | All keyboard layouts/preferences, Chinese/English/9-key/candidates/Shift/hold-delete | Exact expected text, no stale candidate or lost/reordered key |
| F08 | Address/page/textarea/contenteditable/OOPIF, input during stalled navigation, maxlength/password | Actual native focus/IME target; stale sessions cannot edit a new document |
| F09 | 4K/16K/32K UTF-16, 10/20 chars/s, paste, emoji/ZWJ, multiline preview scroll | Length/count/timing only; no input body retained; correct grapheme deletion |
| F10 | Caret/magnifier/two handles/crossing, menu hit testing, copy/cut/paste/select all/undo | Menu wins hits, no click-through or drag-end command; real clipboard round-trip |
| F11 | Clipboard content-page replacement, history dedup/limits/Profile isolation/password | Hidden regions neither draw nor receive input; select once, restore composition |
| F12 | Official IME open/update/empty/confirm/cancel, keyboard rotation inhibition | No browser exit on submit; native and official keyboard never coexist |
| F13 | Manual arrows, four hot rotations/20 cycles, 180-degree same-size, lock/automatic | Same browser/Weston/document/GL context, epoch-specific presentation; no black/half frame |
| F14 | Sensor missing/busy/calibration/cancel, queued touch/keyboard poses, web sensor permission | Missing sensor disables automatic; physical pose result only with real observation |
| F15 | Tools clipping/fade/audio row/zoom, all canvas ratios and complete-display toggle | Real viewport/reflow; slider moves visible window without per-frame resize; aligned hits |
| F16 | GPU auto, explicit CPU, owned/borrowed driver/heap, cold GPU return | Actual presented renderer plus process maps; CPU does not load Mali; system modules untouched |
| F17 | WebGL1/2 known pixels, resource streaming/UBO/instancing/delete/recreate/context recovery | Native scanout and renderer agree; no GPU/MMU fault, mixed frames or black/blue flashing |
| F18 | MP4 H.264/AAC, MSE/segmented stream, play/pause/seek/resize/fullscreen/rotation | Continuous browser frames, actual decoder selection, no AUDIO_RENDERER_ERROR |
| F19 | Speaker/system volume/gain/mute, route selection/disconnect/reconnect/protection mute | Actual ALSA/route state; hearing and physical loudness are separate observations |
| F20 | Local WebRTC A/V/DataChannel; camera/mic grant/deny/revoke/navigation/Home | Authorized local capture, real device/codec evidence, independent release, no media upload |
| F21 | Downloads consent/cancel, Cookie redirect/POST/blob/data, unknown size/collision, two-transfer queue | Hash/length exact, no body file before consent; progress does not reload UI |
| F22 | Pause/resume/ETag change/drop/Home/Profile/Guest, disk error and cancel | No mixed entities/POST replay; manual resume; failures cannot appear as tiny completed files |
| F23 | Download deletion/upload file+folder, Unicode/empty tree, links/traversal/root replacement | Favorite-only picker; fd-confined downloads; no deletion outside Pb-Downloads |
| F24 | Local extension ZIP/CRX3/folder, permissions, enable/disable/update/uninstall/popup/options | Real MV3 content script/worker/storage/scripting/DNR; bad signature/ID/hash rejected |
| F25 | Store default/custom HTTP/HTTPS, source editing/removal, artwork, search/update/source conflict | Cookieless fetch, stable UI, original-source binding, added permissions reconfirmed |
| F26 | Proxy HTTP/HTTPS/SOCKS5, hostname/IP/loopback, test button/egress, disable/restart/Profile | Observe requests at proxy/origin; distinguish connect failure from unchanged egress |
| F27 | Captive portal/no network/DNS/TLS failures, `pb://dino/` | Clear recovery, strict certificates, dino works offline, no fake online state |
| F28 | Profile/Guest, bookmarks/history/tabs/Cookies/site storage, clear-cache boundaries | Separate stores; cache clear never changes CookieKey, another Profile or user files |
| F29 | Diagnostics default off/consent/revoke/manual startup upload/crash evidence/queue | Bounded recent log, whitelist payload, no persistent identifiers/text/URLs or secret |
| F30 | Update stable/test channels/check/notes/multiple AMRs/resume/cancel/capability UI | Same-page updates, correct version ordering, token and download network separation |
| F31 | Real OTA save/exit71/release/Falcon install/readback/reopen/data preservation | Browser downloads target; ADB target install is not OTA; public-CDN result only if actually tested |
| F32 | Renderer/service failure, startup GPU failure, stale replies/Home mid-operation | Contained error, first failure retained, no restart after Home or unknown install replay |

Network/parser/filesystem failure combinations use isolated fixtures. Do not
upload test extensions or releases to a public source merely to exercise them.
Do not send diagnostic fixtures to production logging. One real minimal report
requires actual configured upload credentials and the existing consent flow.
If the public OTA source has no higher admitted target, record that dependency
instead of claiming an ADB or local-transport run proves public OTA.

## Performance And Endurance

| ID | Workload | Measurement / pass criterion |
| --- | --- | --- |
| P01 | Three same-device runs each: idle, dense-page scroll, keyboard, WebGL2 | Match page/stage/backend/direction; separate capture/tracing from clean windows |
| P02 | Startup and ordinary scrolling vs installed 1.1.4 baseline | Startup no worse than 10%; active-frame P95 and FPS no worse than 5% |
| P03 | Simultaneous owned PSS + SwapPss, CPU, major faults, GPU frequency/faults | No more than 5% same-state memory growth; missing metrics remain unknown |
| P04 | Fast typing and hold/delete/long paste | Correct text; local input-update P95 target <=50ms; no repeated keyboard-owned >=100ms stalls |
| P05 | Poki Tom Gold Run: loading, play, crash/menu/revival separately | Three comparable windows/stage; menu degradation and audio fluctuations explicitly checked |
| P06 | Ten start/Home cycles, thirty keyboard open/close, twenty hot rotations | No growing unowned resources, stale touches, FD/process/plane/heap/module/swap leak |
| P07 | One-hour mixed run/device: scroll/media/WebGL/input/download/Profile | No unexpected session loss, kernel fault, host/system restart or unexplained persistent growth |
| P08 | Bounded app-owned memory pressure and recovery | Reclaim before exit; do not fill global RAM/swap, kill host, change system swap or reboot |

Do not count game loading/death as gameplay. Automated games that cannot reach
a representative stage are unverified; a deterministic WebGL fixture is useful
but is not a substitute for that game's measured performance. No paid cloud
gaming or Douyin run is needed.

## Results And Release Decision

For every case record pass/fail/unverified/unsupported, device, direction,
package SHA256, actual backend, session/PID birth and evidence references.
Failures keep their first evidence; reruns link to the repair and do not erase it.

Release-blocking functional defects include data loss, system touch leak,
unusable ordinary startup, device/host restart, repeatable crash/hang, GPU fault,
wrong file boundaries, broken installation or a stale callback editing/installing
into the wrong session. Unsupported hardware is reported explicitly, not silently
counted as passing.

Current ordinary runtime retains `development_no_sandbox=true`. Diagnostic UID
isolation is not production sandbox support. The final report must keep
functional acceptance, security/publication checks, source/license delivery and
untested devices separate; do not rewrite admission flags to make release pass.

At cleanup, prove owned processes/planes/swap/modules and temporary forwards are
gone, borrowed modules/system swap remain, host/boot identity is unchanged, and
original user data is preserved. Keep the tested 1.2.0 ordinary candidate only
after its final smoke passes; otherwise restore the verified original AMR.
