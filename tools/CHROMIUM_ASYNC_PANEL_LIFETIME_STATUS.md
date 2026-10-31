# Async Panel Reply Ownership, 2026-10-22

This batch fixes native UI completion ownership on top of `5853408`. It does
not change keyboard backends, renderer policy, drivers, database schema or
the MiniApp hole architecture. WPE8449 and existing user data remain untouched.

## Reproduced Problems And Repair

- A delayed bookmark completion rebuilt whichever panel was currently open.
  Rebuilding a newer native editor clears its keyboard. Completions now bind
  the dispatch panel epoch and reject closing, exiting or restarting windows.
- A preference write could complete while rotation, GPU or Profile restart
  was pending, reloading the old WebContents and rebuilding its UI. Successful
  writes still update committed preference state, but effects are coalesced
  until restart cancellation. Cancellation applies them once; successful
  restart loads the committed settings in the new window.
- Clear-data completion could reload a subsequently navigated page or rebuild
  another panel. It always detaches its observer, but presentation requires
  the originating panel and reload additionally requires unchanged navigation.

Related list, name-edit, Profile and rotation callbacks now check their owning
panel or restart before changing UI. GPU completion requires its pending73;
Profile completion requires pending75; rotation requires pending72. This is not
a general rewrite of all asynchronous Chromium or MiniApp operations.

## Regression Scope

Tests compile the actual production callback/method bodies under ASan/UBSan,
with narrow mocked Content, Views and WeakPtr boundaries:

- 64 bookmark normal/error/stale/close/exit/restart cases.
- 390 preference lifecycle, editor, coalescing, cancellation and owner cases.
- 32 clear-data lifecycle/navigation/observer cases.
- Real `PreferenceEffects` accumulation and reset are also tested.

The frozen historical callbacks fail the new expectations: stale panel rebuild,
reload during restart, and reload after a new navigation. Corrected callbacks
pass. The small immutable historical fixture binds commit `5853408` and original
menu source SHA256 `b46cdf36d132623236c7903849362fabe1064da371853f386c635a906d6b7d37`;
tests do not require a deep Git checkout or maintain another production source.

Final focused receipt: `diagnostics/async-panel-replies-source-20261022-c.json`
under `/srv/wpe-build/chromium-pen`. It binds ten actual source/test inputs.
Its SHA256 is
`a2d0062f343f395a0b9a5d29416b688b028c726d56322bbe72386a114ab9bcae`;
all ten inputs are rechecked unchanged after the full regression. Full
`npm test` exits0 with `check_repo: all checks passed`, log
`logs/async-panel-host-tests-20261022-a.log` SHA256
`73762cd9dc75e53956188d0d21700b2ecbf43fed33dd5fc49b9eb87f129f7492`.
`npm run check` exits0, retaining the existing optional cnpm advisory and Node
deprecation warning, not a warning-free environment claim.
These host tests do not constitute a sanitized full engine or physical race
reproduction. Device fault-injection acceptance remains separate.

## Build And Device Boundary

Native ARM64 build succeeds with six compile jobs, one link, exact47 engine
patches and one WebRTC dependency patch. Production dependency checks cover
11061 targets. Engine SHA256:
`03f1c8d8fd6f6afc3728921afa9a90ed7934b0271f44daeca377955239c5d52d`.
The initial attempt to execute the non-executable build script fails before
building; invoking its existing Bash entry succeeds without permission churn.

The fresh source/build-bound notice bundle contains274 components and282
original notices. Direct-visibility runtime:
`runtimes/pen-m150-03f1c8d8fd6f-f78b4f1ad8c61796`.
No worker experiment is promoted. This is not public-release/security approval.

At device admission, only `7G12000010905426` is online; its measured DT is
`rockchip,rk3562-y07-v10`, not the misleading ADB Nexus model. Orange testing is
authorized but serial `MEB0400008900794` remains offline. Recheck DT, boot,
memory and prior module ownership before any Orange trial; do not unload its
unsafe legacy kbase/helper pair or alter system kernel/boot/DT/firmware.

## Actual Y07 Settings Regression And Cleanup

Fresh8450 package SHA256:
`2b569d7190ae79e7b918ed0e1a806761261c5a1eb82e594e3f863df545d78dd1`.
Its695 runtime entries and native library are checked against the sealed ZIP.
The engine, source-bound notices, direct backend and unchanged JSAPI are bound
in the package receipts; no WPE runtime, KO or run.sh is included.

The first device attempt stops before browser startup: an old diagnostic
injector lacks the current read-only `info` operation. Receipt-a records failed
admission and restored cleanup, not an engine failure. Rebuilding the unchanged
current injector source produces the previously verified hash
`4ab36443233ddca2e02fb8769c98fc887195c76646f6ec5c42693ef7797e7e93`.

Receipt-b passes two native Y07 rounds, initially Mali GPU with scoped maps,
then CPU-off reentry. Physical controls verify theme, language/request headers,
zoom, font and desktop/mobile viewport changes. JavaScript, autoplay, blocked
and trusted popups, logical tabs and Fullscreen exit affect actual Chromium
behavior. The fixture retains one live WebContents. Settings persist across
Home. Only the fresh test database is seeded after shutdown with legacy zoom
serialization and an explicit GPU-off preference; this is not a new physical
GPU73 toggle or migration of user data.

Orderly Home exits take0.825/0.873s. Evidence root:
`diagnostics/async-panel-y07-settings-20261022-b`; receipt SHA256:
`21f15bc7da03c82108ae33a946f9c1ca0bea7fe7685149e1267a598c6e17c342`.
The receipt's collector hashes and sealed archive are independently rechecked.
Failed receipt-a remains alongside it, SHA256
`13634172be5db79079950aa98187839af77e8eee4fdc7bcc5c1625027355e538`.

Final independent reads find unchanged boot, MiniApp273/birth89 and taint0,
no owned executable paths,8450 installation or ADB forwards, plane75 disabled,
MiniApp as sole DRM master, GPU suspended/utilisation0 and all PCM streams
closed. Crash counters remain absent. No system module is loaded or unloaded.

The AMR and both package/source receipts are copied, hash-checked and fsynced
under `/home/ls-jl/dictpen/chromium-artifact-archives/async-panel-settings-20261022-a`.
Verified staging cleanup removes602,017,236 logical duplicate bytes; canonical
runtime, sealed package, source, SDK and rollback remain. Root stays above the
20GiB reserve.

Do not infer physical stale-callback fault injection, Orange, four-direction,
WebGL/media, performance or remaining IME acceptance from this ordinary settings
regression. Those gates and the full adaptation objective remain open.

## Physical Delayed-Write Subtrial

The explicit `second_sku_platform_trial.py --gpu-actions --settings-actions
--async-panel-actions` subtrial now delays writes to only its fresh8450 database.
The existing writer helper is shared without invoking its Profile seed action.
It holds a real `BEGIN IMMEDIATE`, binds executable/PID/birth and rolls back by
normal exit. Store busy timeout stays2s and the collector's lock budget stays
below1.5s; neither production timeouts nor input admission are relaxed.

While bookmark or JavaScript-preference save is pending, physical native UI
opens the home editor. Its real textarea request must exist before unlocking.
After SQL commit the request stays unchanged, no editor rebuild is observed,
and an explicit owned Dismiss cancels exactly once without changing home URL.
This tests a new panel's actual IME, not DOM assignment or protocol-injected
confirmation. JavaScript is restored before the ordinary settings regression.

The final measured Y07 GPU trial-e uses the same03f1 engine and sealed AMR as
above; no Ninja/runtime/driver rebuild or rendering-policy change occurs.

| Delayed write | Lock-to-editor | Post-commit observation | Editor rebuilds |
| --- | ---: | ---: | ---: |
| Bookmark |0.947s|1.051s|0|
| Preference |0.899s|1.049s|0|

Both real writer helpers exit0. The19 short native tap operations use the
already-tested guarded injector with zero displacement: on-device session,
private admission-file, coordinate and active-contact checks, then a60ms
contact. Unlike the legacy `admit-tap` diagnostic, this never writes the gate.
The menu action itself opens the editor; a redundant second tap is removed.

Pending/terminal native logs and request-filtered MiniApp logs are retained
before Home can replace the browser log. Independent readback binds collector,
helper/source/header, archive and per-phase hashes. Each request has one native
open, one observed textarea backend and one owned cancellation; no global
request or intermediate superseded completion appears. SQL/lock observations
come from the source-bound live actor, not an independent transaction trace.

Evidence root: `diagnostics/async-panel-y07-delayed-writes-20261022-e`.
Receipt SHA256:
`576d82617e65b6fedcc3242ba30e0a2dc284afdf5d17afafc53a1325de744649`.
Independent audit: `diagnostics/async-panel-delayed-write-audit-20261022-a.json`,
SHA256 `bb36beb6076f02642e5693291ea9ccad522aa93367dc3fdd555707a12bca2c1e`.
Subsequent ordinary settings/CPU-off reentry passes with orderly Home exits
of0.837/0.844s. Same MiniApp273/birth89/boot/taint0, sole MiniApp DRM master,
disabled browser plane, suspended/zero GPU, closed PCMs, no owned processes,
test8450 or forwards are independently rechecked. No extra package expansion
or user-data/kernel/module changes occur.

Keep earlier results separate: trial-a exceeds the lock budget at2.201s;
trial-b stops at a missing screenshot suffix after its first partial check;
trial-c passes live checks but lacks separately retained GPU-phase logs;
trial-d correctly refuses a redundant tap after the keyboard owns input.
All preserve cleanup, and none substitutes for final trial-e. A host preflight
also exposes Pillow import before invalid-flag rejection; the new subtrial
contract is now rejected before that optional dependency or ADB. Focused tests
cover observation rejection, capture filename and invalid-parent admission.

Final full host run-d exits0 with `check_repo: all checks passed`; log
`logs/async-panel-trial-host-tests-20261022-d.log` SHA256
`b58ed98d5c344877c2673ef240b53771fd47598e4ec92c1938285b32a7560b04`.
Five final changed source/test inputs remain unchanged, bound by
`diagnostics/async-panel-trial-inputs-20261022-d.json`, SHA256
`dfafee21ff73b5721b48b168e50feb310b138f3306e626ee3468aab8cd7b889b`.
Earlier failed, stopped and intermediate host runs do not replace this result.
`npm run check` exits0 with its existing tool advisories. The independently
retained final device read is
`diagnostics/async-panel-delayed-write-final-device-20261022-a.txt`, SHA256
`dfbd74bca843760be17eee16619ab54d230c3747f50dc58a89b98668c9291493`.

This does not close forced callback delivery during72/73/75, clear-data
navigation race, natural Y07 terminal/range/composition, Orange, rotated or
performance/public-release gates. The full adaptation goal stays active.
