# Y07 Ordinary Package Lifecycle, 2026-10-17

The [current47 follow-up](CHROMIUM_CURRENT47_ORDINARY_STATUS.md) adds ten new Y07
GPU lifecycle sessions and independent archive/source/cleanup checks. It does
not renew Orange acceptance for that newer engine; Orange results below remain
bound to their actual older artifacts.

## Renewed Orange Admission, 2026-10-22

After the user explicitly confirms Orange is also available for testing, the
unchanged ordinary direct-default AMR below completes another ten GPU starts
and registered-Home exits. This is a low-cost offline lifecycle screen, not a
repeat of the failed camera attempt. The original same-boot modules stay loaded;
no reboot, load/unload, foreign process termination or memory reclamation occurs.

Receipt `ordinary-orange-renewed-20261022-c/receipt.json`, under the diagnostics
root, has SHA256
`2bd67b4cdbb080f73b98ae273593f8563374a46dac34a1e6fa7637faeca312f7`.
All ten real sessions use scoped Mali, present successfully and save the seeded
eight-tab/two-Profile data before orderly Home/143 exit. Readiness is
2.258-3.741s; Home cleanup 1.073-1.456s. Minimum sampled MemAvailable is133952KiB;
post-warm-up whole-host PSS+SwapPss growth4387KiB and FD growth0. Its summary and
actual collector-source hashes are independently rechecked. This does not
certify heavy-page performance or physical launcher/keyboard/media interaction.

Final reads preserve MiniApp3045/birth1391209, original boot/taint4096 and both
legacy module refcounts. Owned plane75 is disabled, GPU suspended/utilisation0,
PCM closed, test app absent and no owned browser/Weston/supervisor remains.
MemAvailable returns to255304KiB but SwapFree stays0. High parent residency and
the failed capture headroom gate remain unresolved; do not promote this bounded
blank-page pass into Orange camera, sustained media or module-cycle acceptance.

## Direct-Default Renewal On Y07 And Orange, 2026-10-22

The fresh ordinary app-8450 AMR is
`2dea47d5da7a3c8df91855afe7a268cec057067c1482dfb7562dfaf4f63870d1`, retained at
`/home/ls-jl/dictpen/chromium-artifact-archives/ordinary-direct-current-20261022-b/`.
It binds engine `d7ec285a10cc02bf0b46f1a287317983bf2345688fbf3ea735dd5865dc559abf`
and backend `3bdab524ae1634d125af063f367e659960ba40edf45210207cbcb547b440acf7`.
GPU mode is runtime-default auto, visibility reading remains direct, and module
policy is existing-device-only. There is no packaged KO, visibility worker,
startup test URL, CDP, capture endpoint or diagnostic deadline. WPE is unchanged;
the development sandbox exception is not public-release acceptance.

Each device completes ten CLI frame/registered-Home cycles in one installation.
All twenty sessions reach presentation, use actual scoped Mali mappings, exit
with host_stop/143 and orderly storage callbacks, and preserve the seeded eight
tabs, navigation stacks, two Profiles, history, bookmark and settings. Passive
10+20-second post-stop observations find no stale restart.

| Bounded Observation | Y07 | Orange |
| --- | --- | --- |
| CLI start to presentation, seconds | 1.322-1.796 | 2.168-3.147 |
| Home to owned-child exit, seconds | 0.631-0.670 | 1.013-1.215 |
| Whole host PSS range, KiB | 246274-246613 | 381042-386562 |
| Whole host FDs | 70 | 144-145 |
| Post-two-cycle-warm-up PSS+SwapPss growth, KiB | 20 | 5272 |
| Post-warm-up FD growth | 0 | 1 |
| Minimum sampled MemAvailable, KiB | 522832 | 135272 |

Host/resource accounting already existed; this batch reuses it. The collector
adds strict headroom observations (192MiB before each start, 80MiB during the
sampled active window) and the shared same-boot retained-module guard. Only
explicit Orange GPU admission accepts its existing ownership receipt; no
module is loaded, replaced or unloaded. Both GPU modes reject autoload policy
and packaged KOs before device access; every mode checks unchanged kernel taint.
Unknown or malformed headroom data is an error, not zero or a passing sample.

Y07 additionally completes two ordinary physical launcher/menu/power rounds:
Tabs, history, bookmarks, Profiles, privacy, settings and About work; the
request-specific textarea opens and learned backend survives reentry. Keyboard
completion uses owned MiniApp Done/Dismiss with **unchanged address text**; it
does not renew natural IME terminal, Chinese text, selection or composition
acceptance. Power exits with user_shutdown/74 in 0.968/0.976 seconds and restores
the nonbusy launcher. Primary-plane snapshots cover static MiniApp UI, not
browser pixels or physical tearing.

Raw evidence under `/srv/wpe-build/chromium-pen/diagnostics/`:

| Receipt directory | receipt.json SHA256 |
| --- | --- |
| ordinary-direct-ten-y07-20261022-b | 3448952d9b7b57ffdbebab1799c492ba6216f7a85daae366cb57852c0fe8e0f0 |
| ordinary-direct-ten-orange-20261022-b | 0064051ae8c0429314ce5ec06255e6c6e8f9b8c9e1609d9d1118907f1efc7ece |
| ordinary-direct-ui-y07-20261022-c | 0b8be877c9781e687af1418d7a9b760b9f787473bcfeac13d8f1ab74a5f3d1ef |

The ten-cycle receipts pin collector source `ef02b980...`; subsequent universal
GPU-package/taint admission tightening is host-tested, not relabeled as another
hardware execution. `ordinary-direct-renewal-20261022-b/verification.json`
recomputes actual data/resource/scope checks and records that distinction
(SHA256 `48e7708386b960a330fb89fdc79dfb1e2089edc6d252f2bbdde15b376d519a41`).
The final full `npm test` passes; log
`ordinary-direct-lifecycle-host-tests-20261022-c.log` has SHA256
`d117b542aee3490a2481fe5bef011bf6f70644523702d1fff50813ee737d81fe`.
`npm run check` exits zero with existing optional cnpm/Node advisories.

Final independent checks preserve both MiniApp PID/birth identities, boots and
taints, find no owned browser/Weston/worker or ADB forward, and confirm suspended
GPU/utilisation zero. Orange's original modules remain, with no module-cycle
acceptance. Its high initial parent PSS+SwapPss and exhausted Swap remain open;
bounded blank-page lifecycle growth does not explain or fix them. Heavy-page
pacing, sustained media and full input/security/public gates remain separate.
Archive-verified temporary staging duplicates remove 601465280 logical bytes;
the sealed AMR, source/SDK, canonical runtime and raw receipts are preserved.

## Identity

Fresh Y07 receipts, not inherited first-SKU/diagnostic acceptance. Engine:
`9996b05a161cd693f3f9b41d50336834f0f258d4f12326991c7fef89e7dda0d1`.
JSAPI: `a0e243d31a82775bc27dcf72843face8cb2296b6dd33f8a6151291a6aa54dcd4`.
No engine, driver, frontend, memory policy or media protocol changed.

| Variant | Package | AMR SHA256 |
| --- | --- | --- |
| CPU-clean | `miniapp-4kq_9ckz` | `458b82890a296656274902d9054a211d8ce7760df97698cc0057eb922cdf881d` |
| Private Mali | `miniapp-ndk54bew` | `11eabd424297b8d1679bfd3ce78744c5d1cfeef801fdab4b053eb4048b3a4152` |

Both are ordinary app-8450 packages: configured touch, auto keyboard, native
spawn/supervisor, no WPE import, startup URL, CDP, capture or diagnostic deadline.
The archive gate checks sealed ordinary flags and the actual archived JSAPI hash.
Development no-sandbox remains authorized; these are not public releases.

## Actual Same-Install Results

`y07-ordinary-{cpu,gpu}-ten-20261017-a` each completes ten CLI frame starts and
registered-Home exits in **one installation**. No reinstall, reboot, trim, GC,
fixture server, forward, evdev injector or screenshot client is used between
rounds. These are not physical launcher-button, hardware Home-key or menu-power
tests. The real production `BrowserStore` explicitly seeds fresh owned data:
eight logical tabs, active ID four, 32 navigation entries, two Profiles, one
bookmark, one history entry and selected settings. Content is offline
`about:blank`; `.invalid` history/bookmark URLs are data, never requested.
None of this seed is built into the delivered AMR.

Every cycle requires a distinct session and successful-presentation marker,
live PID/birth/runtime identity, expected CPU-off/GPU profile and actual mapping
scope. CPU fallback cannot count as Mali. No ordinary process has debugging or
diagnostic switches, TCP 9222 is absent and no capture endpoint exists. CPU's
blank workload need not start a VPU process solely for a probe.

All twenty exits complete native database/storage callbacks and report
`host_stop`, code 143, `shutdown=orderly`. Read-only SQLite audits after every
exit verify quick-check, permission 0600 and exact tab URLs/order/active ID,
navigation stacks, Profiles, selected settings, history and bookmark data.
Another 10+20-second passive observation per path finds no new browser process
or changed session marker.

| Bounded Observation | CPU | Mali |
| --- | --- | --- |
| Bridge objects before / after installation | 45 / 46 | 46 / 47 |
| Same identities after all ten exits/waits | yes | yes |
| Named bridge PSS, KiB | 2244, constant | 2556, constant |
| Whole MiniApp PSS range, KiB | 222243-222331 | 221495-221503 |
| Whole MiniApp FDs | 70, constant | 70, constant |
| Post-warm-up PSS+SwapPss maximum growth, KiB | 4 | 0 |
| CLI-to-first-presentation, seconds | 0.747-1.046 | 1.448-1.847 |
| Home-to-owned-child-exit, seconds | 0.397-0.582 | 0.564-0.619 |

Two warm-up cycles and +8 FD/+32MiB limits are fixed in advance; bridge backing
identities must already stay identical after the first Home. Timing is functional
observation, not a matched cold-start/performance comparison. Named bridge PSS
excludes anonymous allocations; whole host memory includes firmware caches and
stock services. Do not multiply ELF disk size by mapping count.

These two installations add one retained code object each; ten reentries do not
multiply them. This does not explain every older object, certify all callbacks
quiescent, make dlclose safe or prove prolonged leak freedom. No forced dlclose
or framework restart is performed.

## Tests And Remaining Scope

Native ASan/UBSan executes the actual fixture/store, including empty UI setup,
explicit lifecycle seeding and existing-data refusal. Host tests execute real
collector install-timeout cleanup without certifying a late install; real data/
resource validators reject lost tabs/stacks/metadata, reused sessions, unorderly
exits, extra bridge objects, FD and SwapPss growth. No fake device result is used
as hardware acceptance.

Actors restore MiniApp 3037/birth 2040343, remove owned app/processes/temporary
directories and retain taint zero. WPE and user data are not modified. Complete
ordinary UI/IME, Cookie/Guest/import, four directions, heavy/game performance,
media and acoustic output remain separate. GPU mapping/profile here is not a
new WebGL/compositor-feature probe. Native range/composition and the prior
framework Skia fault remain open; full adaptation is still active.

`y07-ordinary-lifecycle-final-cleanup-20261017.json` separately verifies all twenty
session IPC roots absent, plane75 disabled, MiniApp primary/CRTC preserved, no
owned processes/modules/forwards, original volume/WLAN and crash counter one.
It rechecks collector/helper source hashes and binds the helper's store source
and header to the production runtime overlay. Raw receipt SHA256 values are CPU
`cf004cfe1a4aa93a8c01ea2c297cc64c98ec61e79567f5e17e064c8ea917e22b`
and Mali `3dc47a99ed430b3f803fc9318128741ea4360ee43f6566198a73e14116ae0749`.

Full `npm test` passes (`y07-ordinary-lifecycle-final-npm-20261017.log`), including
native module ASan/UBSan. `npm run check` exits zero with existing optional
cnpm/Node warnings. Assembly verifies ARM64 ABI, dependency closure, manifests
and one-engine archive inventory; this is not a sanitized full Chromium build.

Ordinary private delivery is retained under
`/srv/wpe-build/chromium-pen/deliveries/ordinary-y07-20261017-native-ten/`, with
`cpu-clean/` and `gpu-private/` AMRs and a source/artifact/observation manifest.
Archives are hard-linked, not duplicated. The delivery does not grant broader
input/performance/security/license acceptance or install itself over WPE.

The delivery manifest pins collector commit `ed7cd49`. A later **host-only**
counter hardening removes `ls | wc -l`, which could turn failed enumeration into
a false zero. The sampler now requires explicit successful shell status and a
nonempty, unique decimal FD listing. Five sampler tests (including the actual
shell protocol with partial failing output), three collector tests and seven
archive tests pass. Existing hardware receipts retain their original source
hashes; they are not relabeled as runs of that later collector change.

Eight archive-verified duplicate assets/libs trees are removed after checking
every byte against the retained AMRs: 1096933020 logical bytes, zero mismatches
(`y07-ordinary-lifecycle-stage-prune-20261017.json`). Canonical runtime, SDK,
sources, sealed archives, hard-linked delivery and all raw evidence remain.
