# Y07 Native Profile And Privacy Acceptance

## Identity And Limits

2026-10-17, Y07 serial `7G12000010905426` only: ARM64, native panel `568x1210`,
framework/touch direction `180`, zero touch offsets and configured
`/dev/input/by-path/hyn_ts`. The other connected device, landscape serial
`MEB0400008900794`, received read-only identity/health checks only in this batch.
Do not merge the devices' keyboard coordinates or acceptance results.

Unchanged engine SHA256:
`9996b05a161cd693f3f9b41d50336834f0f258d4f12326991c7fef89e7dda0d1`.
Unchanged JSAPI:
`a0e243d31a82775bc27dcf72843face8cb2296b6dd33f8a6151291a6aa54dcd4`.
No production engine, frontend, driver, database schema or keyboard protocol is
changed. The two fresh app8450 packages explicitly enable auto keyboard,
configured touch, capture/CDP and a 600-second diagnostic deadline:

| Variant | Package | AMR SHA256 |
| --- | --- | --- |
| CPU | `miniapp-wty6wz9f` | `d93288d9e2c65e151120bc21fbfcb9d0fffaf7637bdb02722dcd54b202d1d5de` |
| Private Mali, auto | `miniapp-u4g2aeym` | `2a62620bbf2cf7812e847c2e4ebebfb08416efb0aac4691b528a79d732237042` |

These are not ordinary packages, public security approval, WPE migration or
four-direction Profile acceptance. Development no-sandbox remains explicit.

## Shared Data Assertions, Separate Physical Input

The first-SKU Profile helper now accepts an explicit `ProfileGeometry` and a
physical name-entry callback. The original default keeps landscape geometry;
Y07 supplies its portrait toolbar, 2x3 overflow grid and visible list rows.
There is no simulated scrolling when a complete list already fits. Browser
settings and fixture writes still use trusted physical native/page clicks.

The dedicated Y07 path:

- Requires an actual `new_profile` request in the current session and
  request-specific textarea display evidence; global must not also start.
- Checks the exact previously measured public keyboard-control pixels before
  typing. Physical pinyin/candidate keys enter `中`; the public language button
  restores the original English controls before the owned MiniApp Done action.
- Asserts the actual new SQLite name equals `中`, rather than trusting key
  positions or a screenshot label. Retained browser-plane images show its CJK
  glyph. Primary inspection is read-only/static; firmware capture is not used.
- Refuses stale requests, unknown keyboard layouts and incompatible screen or
  touch geometry. Host tests exercise these actual helpers and both actors'
  early wrong-SKU refusal, with serial-qualified ADB boundaries.

No private InputConnection SDK or IM_PANEL events are used. Owned Done is not
a natural Y07 system Confirm callback or noncollapsed/composition acceptance.

## Actual Data Results

CPU and Mali each complete two native-launch/Home rounds. In the first round:

1. DEFAULT and the new Chinese Profile independently persist Cookie,
   LocalStorage, IndexedDB, Service Worker and CacheStorage markers.
2. Native Cookie choices enforce third-party DOM and actual request blocking,
   including a physical rejected write. Restoring accept-all recovers the
   original cookie, not the rejected replacement. Accept-never blocks reads and
   writes without silently deleting that original cookie.
3. Native confirmed clear-site-data removes those five active-Profile site-data
   types. Browser history/bookmark and the other Profile's data survive.
4. Guest starts empty, temporarily accepts markers and is empty on reentry.
   Native management deletes only the suite-created Profile and returns DEFAULT.
5. Home from Guest stops the browser. The second launch restores DEFAULT and
   reads its original `base` markers without rewriting them.

Each variant has nine explicit Profile/Guest switch identity checks: supervisor
birth and host session are preserved. Each Home yields a matching
`host_stop/code=143/shutdown=orderly` receipt with storage callbacks completed.
Home-and-audit timings are CPU 0.851/0.820 seconds, Mali 1.139/1.123 seconds;
these are bounded functional observations, not matched performance measurements.

All four offline audits find one persistent DEFAULT/active ID 1, no deleted
Profile or Guest files/browser rows, `0600` database/key/Cookie files and 67
encrypted Cookie bytes with zero plaintext. The loopback fixture uses real
secure-context treatment, no certificate/origin override or injected Cookie
header. CDP only reads/navigates; it does not inject successful text/data/settings.

Mali checks in both launches additionally require enabled GPU composition,
progressing Mali WebGL and actual maps restricted to GPU/Weston. Browser,
renderers, zygotes and utility services have no Mali maps. This is not video,
heavy-page frame-pacing or all-switch memory-leak acceptance.

## Evidence, Failures And Cleanup

Private log directories `y07-current-profile-{cpu,gpu}-20261017-b` contain raw
receipts, retained images, exact actor/helper/fixture hashes and storage audits.
Receipt SHA256 values are CPU
`f6d6b11ee5f5c07a159e04db9c50438b292565f2623a0773dcad6edb3ff1bbfa`
and Mali
`0dd2b9e170f00aba1a1c8f8bb28842cd5cb6aaf67f7387ac110e0227234c6a33`.
Both receipts' source fingerprints were checked against the frozen final files.

CPU `-a` is retained as failed: the extended collector reused a destination
against the capture helper's exclusive-create safeguard. Unique destinations
fix the test actor; the safeguard itself is unchanged. GPU `-a` refused a
mistaken GPU-off private package before ADB access; that package is not GPU
acceptance. The successful `-b` runs use corrected inputs, not relabeled samples.

`y07-current-profile-cleanup-20261017.json` independently verifies all three
device-run cleanups: no session IPC, fixture, forward, app8450, owned process or
module remains; MiniApp `3037/birth2040343` stays sole master/primary owner and
overlay75 is disabled. Crash counter stays 1, taint 0, master volume 134/134,
amplifier 0. Landscape MiniApp remains `1804/birth1289`, counter 1/taint 0.
WPE and user data are not targeted by any write or uninstall.

Sixteen generated staging trees are removed only after every file matches its
preserved AMR (`y07-current-profile-staging-prune-20261017.json`): 2,193,866,040
logical bytes, not a claim about physical filesystem savings. Archives,
canonical runtimes, SDK/source, rollback packages and raw evidence remain.

Full frozen-source `npm test` passes, including native module ASan/UBSan, ABI,
runtime and patch-series checks (`y07-current-profile-npm-20261017.log`). No
fully sanitized Chromium rebuild is claimed. `npm run check` returns 0 with
the existing global-cnpm recommendation. Natural terminal/range/composition,
rotated data/IME, rename/eight-Profile UI limits, migration/upgrade, sustained
resources, complete ordinary-package parity and performance remain separate
gates; the full adaptation goal is not complete.

## Clear-Data Completion Repair, 2026-10-21

Following `6d9d94f`, source review finds that `OnBrowsingDataRemoverDone()`
unconditionally reloads the WebContents and rebuilds Views, even after Exit or
while a72/73/75 restart is pending. It also removes an observer on an inactive
duplicate completion. The repair refuses new removals during exit/restart,
acknowledges an active completion exactly once, then suppresses reload/status/
Views work if that Window is closing. Live success still reloads; failure still
shows failure without reload. Cookie policy and removal masks are unchanged.

The actual two production method bodies are compiled into the host fixture,
not replaced by a separate state model. Content/Views boundaries are mocked.
The unmodified code fails the exiting-window reload assertion. The fix passes
23 normal/failure/inactive-duplicate/exit/72/73/75 combinations under ASan/UBSan.
This is not whole-Chromium sanitization or a forced late callback on hardware.

The real six-job/one-link ARM64 build recompiles `pen_window_menus.cc` and links
Pen Browser. Only that embedder file differs from c05c91; eleven source/platform/
media/display/driver policy inputs remain equal. `pen_state` is byte-identical.
The old c05c91 unstripped engine and build receipts are saved under
`diagnostics/data-clear-lifecycle-20261021-a/` before relinking; old AMRs/runtimes
and user data are not overwritten.

New runtime `pen-m150-d7ec285a10cc-62b90499` has84 statically verified AArch64
ELFs, ABI/dependency checks and a fresh engine-bound274-component/282-original-
file notice bundle. It keeps46 engine patches, scoped Mali, direct MPP and
native supervision. No kernel/module operation or rendering-policy change is
introduced. Diagnostic AMR `miniapp-ssya2608` retains auto keyboard, configured
touch, capture/CDP and600s lifetime: not ordinary-package/public acceptance.

| Artifact under `/srv/wpe-build/chromium-pen/` | SHA256 |
| --- | --- |
| Unstripped engine | `d7ec285a10cc02bf0b46f1a287317983bf2345688fbf3ea735dd5865dc559abf` |
| Runtime manifest | `c1d2666bb0ba2de1f9e8743ee6214909da2caa35e35e0e89c21440d1ca269851` |
| AMR | `c1210488cda0818ac95f71e3d44aeaa1ecb73c28f473de23b7ff946dce7ee476` |
| `diagnostics/data-clear-y07-profiles-20261021-c/receipt.json` | `d903f506c68185a13765d654b38c8d4dc4a1f85aae345a07577dfdd754f29147` |
| `diagnostics/data-clear-lifecycle-20261021-a/final-device-audit.json` | `1c45b34dfa674b0f3392473e19609e585b9569aadd6001768ffc34cc4f532dcb` |

The new Y07/native/Mali run passes two real Profile/privacy rounds and nine
controlled Profile/Guest switches. Physical textarea/pinyin creates exact name
`中` with owned Done and restored keyboard language; natural terminals/range/
composition are not thereby accepted. Actual first/third-party DOM and request
Cookies follow all three policies. Clear-site removes Cookie/LocalStorage/IDB/
SW/CacheStorage only for the active Profile, preserving browser history/bookmark
and the other Profile. Guest reentry is empty; Home/reentry retains DEFAULT.
Orderly Home takes0.919/0.939s. Offline DB/key/Cookie permissions remain0600,
with encrypted Cookie bytes and no persistent Guest/deleted-Profile data.

Two old actor assumptions are corrected, not hidden by changing the device:
the initial preflight expects an always-present crash-counter file; retry b
then reads a transiently absent `browser-ready` during controlled restart.
The counter now uses the existing absence/present/error reader. Optional ready/
input reads distinguish an absent leaf from missing parent, link/special file,
IO error and oversized content. Readiness still requires the expected Profile,
same session, input1 and supervisor identity. Real-shell and actor-entry tests
cover these boundaries. Failed b remains failed/restored; no counter is created.

Final full `npm test` passes on1060 unchanged inputs, including the real-method
sanitizers and new actor/readiness cases. Log `data-clear-host-tests-20261021-c.log`
SHA256 `21ccfebd89e23e55cf8508214ef705ab919f3ab976bcf2ea9d775dd587de7d52`;
inventory `host-inputs-final-c.json` in the lifecycle evidence directory,
SHA256 `b2530bd49f202bddce212c5c223f38390f660a6b38d09e566f3db9e65b2d7be3`.
Earlier full runs remain separate; only c binds the final actor fixes.
`npm run check` retains the optional cnpm/Node advisories.

Independent final audit confirms unchanged boot/MiniApp273/birth89, absent
crash counter, taint0, sole MiniApp DRM client, released planes/processes/8450/
both trial directories/forwarding and suspended Mali/load0. Byte-checked stage
cleanup removes601505506 duplicated logical bytes, preserving AMR/canonical
runtime/source/SDK/rollback/evidence. This closes the identified callback bug
and native Y07 functional regression, not physical fault-injection, CPU/other-
SKU/rotation parity, performance, full IME or public-release requirements.
