# Chromium Web Settings And Logical Popups

## Reproduced Failure

`native-web-settings-20261015-a` used native Views settings and a controlled
local page, not JS preference injection. JavaScript OFF prevented the page
script from running; ON restored it. Requiring a gesture rejected unmuted
autoplay with `NotAllowedError`; allowing autoplay resolved `play()`.

Disabling popup blocking exposed a browser SIGSEGV. Symbolizing the exact
unstripped baseline (`b6d8fc3b0946...`) placed the fault at `WidgetProxy::WasShown`,
through `RenderWidgetHostImpl::WasShown` and `WebContentsImpl::CreateNewWindow`.
Content was showing a not-yet-initialized popup widget before our adoption path.
The old delegate also assumed a non-null blocked-result pointer, although
Content's ShowCreatedWindow can pass nullptr.

## Production Fix

- Use the public IsWebContentsCreationOverridden/CreateCustomWebContents hooks,
  rather than adopting Content-created popup WebContents. The existing
  CanCreateWindow policy still checks schemes and user gesture/popup preference.
- Queue a logical tab on the UI task runner, after the initiating Content stack
  unwinds. Preserve initiator origin/frame/process/SiteInstance for navigation.
  Logical tabs intentionally expose no live JS opener and use an empty referrer.
- Bound queued reservations together with existing tabs to eight. Weak window
  and source references, navigation epoch, and closing checks reject stale work.
  The old popup-adoption branch and optional CreateContents adoption argument
  are removed; only the active WebContents is constructed.
- Reset inherited browser fullscreen state when replacing active WebContents,
  so a new tab does not inherit the previous page's hidden toolbar/content area.

## Actual First-SKU Evidence

Private logs live under `/srv/wpe-build/chromium-pen/logs`.

`native-web-settings-20261015-b` passed with runtime
`pen-m150-b7b7e6164c8d-31a99fd6` before the fullscreen follow-up:

- JavaScript OFF/ON and autoplay gesture/allow behavior matched the native choice.
- Automatic popup with blocking enabled kept one tab. With blocking disabled,
  the same fixture opened a second tab and reached the target page.
- Re-enabled blocking still allowed a physical trusted button to open a third
  tab. Browser PID 1246/birth 164170 remained identical throughout; one live page
  target was exposed, not a set of hidden active tabs.
- Dark theme, English navigator/request language, 90% page zoom, 20px font and
  desktop/mobile UA plus viewport behavior passed again. Home re-entry retained
  settings, including old WPE zoom serialization, and DB GPU OFF repaired an
  intentionally stale auto mirror without loading modules.
- Both Home exits were orderly, taking 1.003s and 1.009s. Stock MiniApp
  PID 1831/birth 1311 remained running, taint stayed 0, and the test app, forwards,
  fixture server and owned processes were removed.

AMR SHA256 for this intermediate trial:
`2d3fbab72975ada71e52dc5cc6b5bf9c0279349a9b8b789448e782158f4a0417`.

`native-web-settings-20261015-c` passed the final fullscreen follow-up with runtime
`pen-m150-ca4b0fb66d5e-31a99fd6`, and repeated all the preceding behavior checks:

- A physical button entered the Fullscreen API and expanded content to 265.50px
  (rounding at 90% zoom). A second physical button opened a fourth logical tab;
  fullscreen became false and content returned to 221.40px, matching the 222px
  reserved-content geometry rather than retaining a hidden toolbar.
- Browser PID 3097/birth 211305 was unchanged; one live WebContents remained.
- Both Home receipts were orderly, with cleanup 1.024s and 1.039s. Settings
  re-entry, old zoom representation and DB GPU OFF/stale mirror checks passed.
  Follow-up inspection confirmed stock MiniApp 1831/birth 1311, taint 0, no test
  app or owned browser processes/modules/forwarding.

Final private AMR: `miniapp-5xkxmuvd/8001779591038450.1_0_0.amr` under the packages
directory. SHA256: `c0620d9b4ed21e27ac3027b249b56b986c161dd8249a660aab91c076ce05e858`.
Unstripped engine: `ca4b0fb66d5ea9e40c2e0a50461d12adfd02df3ae4d047422af232fbf0adb09f`.
Packaged engine: `294e903c28af793e8bc874ba76e11e5fc4ebeb88d21118212734c95d8b6c4a8c`.
Served fixture: `cd88db39570879a10c7af3f17df6a253b78980901942ccb8d00faaa5978414af`.

## Test And Delivery Boundaries

The collector refuses occupied 8450 data before install, drives native toggles,
and uses CDP only for owned fixture navigation/observation. Its evidence validator
rejects unchanged script behavior, unsupported audio, missing/extra tabs, fake
trusted-popup evidence, browser PID/birth changes and a hidden fullscreen toolbar.

Build uses jobs 6/link 1; patch replay, overlay input hashes and production GN
dependency checks pass. Runtime verification checks 85 AArch64 ELF dependencies
and ABI bounds GLIBC 2.36/GLIBCXX 3.4.29. No engine feature, Mali driver, memory
policy or media protocol was changed. The native supervisor remains the launcher,
with no run.sh. `npm test` passes; `npm run check` exits 0 but aiot-cli still
reports its optional global cnpm recommendation, not an unconditional clean check.

An intermediate configuration attempt was stopped before GN/Ninja by the 20GiB
free-space guard. Only verified generated assets/Falcon staging from this batch
were removed; their hashed AMRs and receipts were retained. The final build ran
after restoring sufficient space, without overriding the guard.

This does not accept popup workflows requiring a live opener/scriptable separate
window, all settings/search flows, every fullscreen/tab combination, GPU or another
orientation/SKU, performance or public security/licensing. No Douyin or cloud
game was opened; WPE package and user data remain unchanged.
