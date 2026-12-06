# Ordinary entry startup, 2026-12-06

## Failure and correction

The five installed ordinary packages had no live browser processes when the
failure was reported. On ordinary Y02, the default `index` entry remained black
at both one and six seconds. Starting the existing `browser` page and pressing
its real launch button instead produced a GPU-presented browser frame. This
separated an entry-page failure from native GPU startup.

The old PageIndex waited for asynchronous startup preferences in `onShow`
before calling Falcon's `setRootComponent`. Its native root must be created
synchronously in `onLoad`. Commit `d1bc768` adds a lightweight, immediately
mounted entry root; it either mounts the periodic-table child or routes to the
browser. It does not replace the native root after an asynchronous callback.

The optional preference request now has a one-second bound. Missing, malformed,
failed or late preference results leave the offline periodic table available;
they never authorize direct browser entry. Hide/unload cancels the pending
decision, and reopening creates a new guard. Periodic-table destruction also
cleans its pending paint, measurement and gesture work.

The preceding diagnostic-profile acceptance did not exercise this ordinary
default entry after restoring the normal package. It is not evidence that the
old ordinary entry worked. This run closes that specific acceptance gap.

## Build and scope

- Branch: `dev`; application version: `1.1.3`; App ID unchanged.
- Source: `d1bc76882939be591a0c0de0475e1e84ff90461d`.
- Build: `/srv/Pb-build/Pb/builds/startup-entry-20261206.TF8KRh`.
- AMR: `packages/miniapp-r364r7tw/8001237796221269.1_1_3.amr`.
- AMR SHA256: `ed78ef03414c1eb2dea1e4de3fd7f2660201c6b11bb370e79b15fd9cc9082e16`.
- Ordinary configuration: no CDP, diagnostic capture, test URL or timed exit.
- The linked engine also contains the already committed page-zoom button work.
- No GPU/KO admission, touch authorization, data schema or system files changed.

The ARM64 engine, platform and JSAPI were rebuilt. Patch replay (98 engine
patches and two patches each for ANGLE/WebRTC), the production dependency gate,
firmware ABI/provider closure, runtime licenses, JSAPI provenance and the final
archive's current-source launch contract passed.

Focused host checks passed: browser entry, real Falcon entry bundle compilation,
periodic table, application launch and 35 hidden-return cases. This was not a
release regression or a new sandbox/public-distribution acceptance.

## Five-device ordinary-package acceptance

The same AMR was installed while preserving application data. Critical browser
database, Cookie, CookieKey and Local Storage hashes were unchanged by each
installation. Installed payloads were checked against the archive. Where
Falcon rewrote the JSAPI SONAME/RUNPATH, the existing measured ELF verifier
checked every code/data/symbol section and the exact permitted loader changes;
a renamed filename alone was not accepted.

| Device | Default table | Cr x5 and real Start | Native GPU frame | Address keyboard | Home and warm entry |
| --- | --- | --- | --- | --- | --- |
| Orange / Y01 | Pass | Pass | Pass | Pass | Pass |
| Y02 | Pass | Pass | Pass | Pass | Pass |
| Y02-1 | Pass | Pass | Pass | Pass | Pass |
| Y07 | Pass | Pass | Pass | Pass | Pass |
| CHERRY | Pass | Pass | Pass | Pass | Pass |

Readiness was joined to a fresh session, generation, live browser/supervisor
PID births and the installed executable paths. Actual frames were read from
the browser's published, Weston-owned plane. CHERRY required the existing
legacy GETFB capture option after independently confirming its owned XR24
linear buffer; this was a read-only test-tool adjustment, not a display change.
Keyboard opening was checked in actual DRM images, including a deferred
CHERRY capture after its animation settled.

This run used each device's existing startup preference and active page.
Direct-entry preference variants and Pb's five-tap alternative have host
coverage; the on-device sequence above used Cr. No WebGL, game, audio, OTA or
continuous-performance acceptance is implied by these startup results.

## Cleanup and retained evidence

All five ended with orderly `host_stop`, no owned browser processes, released
output planes and removed session IPC. Shared MiniApp PID and device boot ID
were unchanged. Only this run's helper/screen directories were removed, and
each original screen timeout was restored. User data was not cleared.

Private screenshots, receipts, scripts and exact state records remain under:
`/srv/Pb-build/Pb/observations/startup-five-20261206.9VRMBC`.
They are not repository payloads. The previous current and rollback ordinary
AMRs remain intact. Only verified duplicate build payloads and superseded
trial packages were retired for build space, with hashes and symbol indexes
retained in the new build directory. Nothing was pushed or published.
