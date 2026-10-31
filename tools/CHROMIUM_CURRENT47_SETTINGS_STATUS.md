# Current47 Y07 Actual Settings Regression, 2026-10-22

## Changes And Evidence Boundary

This batch extends test infrastructure, not the production engine or driver.
`SettingsControls` reuses measured portrait/landscape geometry rather than X7
coordinates. Short lists scroll enough to reach their bounded bottom before
clicking hidden rows. Unknown panels/choices fail before emitting input.
The real loopback fixture now serves the existing settings page and echoes only
bounded, JSON-escaped UA/Accept-Language; duplicate, overlong and control-byte
headers fail. Cookie and Authorization are never reflected. Actual server
routes execute under host ASan/UBSan; this is not whole-engine sanitization.

The new explicit `--settings-actions` uses a fresh owned app8450 and real
configured-seat touches. CDP observes the fixture and navigates owned cases;
it does not click controls, edit browser preferences or impersonate trusted
popup input. Only after orderly shutdown does the test deliberately seed a
legacy zoom string and conflicting GPU mirror in its own database.

No WPE/user data, kernel, module or existing user preference is changed. No media
capture, Douyin or cloud-game test runs. Engine/JSAPI remain the versions
identified in [the preceding batch](CHROMIUM_CURRENT47_PROFILE_CHROME_STATUS.md).
This diagnostic package includes capture/CDP, fixture startup URL and600s
deadline; it is not ordinary-package or public-release acceptance. The internal
`gpu-private` test variant name does not prohibit lawful Mali redistribution.

## Actual Y07 Results

Directory under `/srv/wpe-build/chromium-pen/diagnostics/`:
`current47-settings-y07-20261022-a`. Outcome:
`native_settings_gpu_then_cpu_reentry_passed`, restored=true.
Receipt SHA256:
`92a330d3b11dcf0304b8cdc52c1ef2c8c3d16e9601daf01efa39f2dfb87b85f9`.
AMR SHA256:
`221e5fc32dc0bd301e4522014da1b0744d5835d6323dc459bbfdf64139d44b58`.

- The first session requires actual hardware GPU compositing and scoped Mali
  process mappings, not just an enabled switch. This page does not test WebGL.
- Native language changes reach navigator and actual HTTP requests:
  `zh-CN,zh,en-US,en` then `en-US,en`; navigator languages become `en-US,en`.
- Native90% zoom produces DPR0.899999976; default font is20px. Desktop mode
  changes both request/navigator UA and CSS width631 to1088; mobile restores631.
- JavaScript OFF prevents page scripts; ON restores execution. Gesture-required
  autoplay returns `NotAllowedError`; permitted autoplay resolves successfully.
  The owned unmuted test audio is silent PCM, not an acoustic-quality check.
- Automatic popup blocking keeps one logical tab. Disabling it permits the
  second; real trusted clicks permit the third with blocking reenabled.
  A trusted fullscreen popup creates the fourth and leaves one live WebContents
  with unchanged Browser PID/birth. Content expands to1209.60 physical pixels
  and restores1129.50, within2px of1210/1130 with the80px portrait toolbar.
- Two distinct sessions finish orderly Home/storage shutdown. Recorded round
  cleanup/audit times are0.790/0.808s. Theme, language, font, site mode and zoom
  persist, including reading `0.90000000000000002` on reentry.
- The second session explicitly requires `cpu-off`: the seeded database GPU
  preference replaces a stale `auto` mirror. It is CPU acceptance, not another
  GPU round or a physical GPU-toggle73 acceptance. Its native screenshot visibly
  reports `SKIA CPU / GPU OFF` consistently with the disabled switch.

## Independent Verification And Cleanup

All collector/fixture hashes still match; the raw Web settings observations
pass their validator using1210/80 geometry. Both exit records match their
session and orderly host-stop status. All694 manifest-listed sealed runtime
files rehash correctly with no extra/missing payloads. The sealed package,
receipt and runtime-source binding are byte-verified into home archive
`current47-settings-20261022-a`.

Live audit `current47-settings-final-audit-20261022-a.json`, SHA256
`672391458699152467f1ca70754f022666a7a44f4c775c94d316bcfd122bb757`,
confirms unchanged boot/MiniApp273/birth89/taint0, no browser/compositor/
supervisor/fixture/injector or ADB forwards, app8450 absent, GPU suspended/0,
PCM closed/MIC OFF and unchanged960x720 NV12 camera format. Owned plane75 is
disabled; MiniApp remains sole DRM master. No original module is operated.
Verified staging pruning removes602016520 logical duplicate bytes and preserves
the sealed AMR, canonical runtime, SDK, source, rollback and evidence.

## Remaining Acceptance

The full host suite and focused fixture/control tests pass separately from
hardware. `npm run check` exits0 with the existing optional cnpm advisory, not
a clean cnpm environment claim. The final frozen host log is named
`current47-y07-settings-tests-20261022-b.log`, SHA256
`d52993fae0f8bb891803466cbad376f0088a7326900038cf6e91a15b4b239d42`.
Orange is still offline. Actual search/custom-template/home editing, smooth
scroll behavior, physical GPU-toggle restart, natural IME terminal/ranges/
composition, matched performance and public/security gates remain separate.
This result does not complete the full adaptation goal or permanently replace WPE.

The later [native GPU-toggle regression](CHROMIUM_CURRENT47_GPU_RESTART_STATUS.md)
separately accepts physical OFF/ON and73 restart/data preservation on Y07. The
database-seeded CPU reentry above remains its own narrower test.
