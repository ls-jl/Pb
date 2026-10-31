# Pen Browser migration status

## Baseline and boundaries

- Baseline: `59f1002`, Chromium `d3091a1912a6669eb7bf4afac17352c9c314b04d`.
- WPE remains the installed browser; its runtime and user data are not changed.
- Native Views UI, MiniApp cooperative overlay/IME and full data migration are
  staged after the independent target builds and passes dependency checks.
- Development no-sandbox exception does not certify public redistribution or
  production security. The disputed media plugin stays private.

## Current batch

- Added independent `chromium/embedder` source and explicit overlay mapping.
  Staging checks content ownership, rejects symlink escapes and refuses to
  overwrite changes outside the declared inputs.
- Minimal target implements Content entry/client/context and an independent
  desktop Views delegate. It does not inherit or link any Shell implementation.
- Production resources exclude Shell/test resources. Basic navigation and
  persistent context are initial bring-up, not complete feature parity.
- Added production GN graph gate. Inspection found a transitive WebXR test
  service in upstream Content; `0150` gates only test wiring, preserving XR
  runtime provider and diagnostic defaults. NetworkService links WebRTC's
  SimulatedNetwork in its production throttling interceptor; a link trial
  proved removing it breaks real symbols. The two non-testonly library targets
  are exact documented exceptions, not a general test-directory exemption.
- Added explicit global/scoped Mali loader switch and GPU-only exec wrapper.
  Shared GBM remains neutral. Default is global; scoped is not accepted yet.

## Verified bring-up (2026-10-09)

- Implementation commit: `894c0c0` (independent target, shared memory support,
  encrypted persistent cookie provider and explicit scoped GPU launcher).
- Native target and 17 engine patches compile on ARM64; the production GN
  graph has 11020 dependencies and no Shell/web-test/test-support/test IPC.
  Diagnostic Content Shell and focused native tests also rebuild successfully.
- `0160` moves the existing activity observer and startup policy to shared
  components. Parking, compiler and pressure behavior are not separately
  reimplemented in the new embedder. Auto remains baseline.
- Current private runtime:
  `/srv/wpe-build/chromium-pen/runtimes/pen-m150-00e13c1f6878-7c8bd2ba`;
  device: `/userdisk/pen-browser-00e13c1f6878-7c8bd2ba`.
  81 ELF/ABI/dependency checks pass; stripped engine SHA256:
  `3e433c302e829a0684cb322f2824370a772df0e7f4ad889aef279d7c261d9499`.
- Three scoped scroll trials: stable PSS median 260.43MiB, about 30.04 page
  updates/s, P95 34.4ms, zero SwapPss. Same-engine global trials: 260.72MiB,
  effectively equal performance. Loader isolation is not a large memory win.
- Actual mappings confirm Mali only in GPU/Weston, absent from browser,
  renderers, zygotes and utility processes. GPU composition and WebGL are
  enabled; tiles remain software-rasterized, matching the retained baseline.
- Three WebGL trials pass pixel validation, about 30.045 updates/s and P95
  34.2ms. Three H264 trials report V4L2VideoDecoder/platform=true plus RKMPP
  activity, 349-353 video frame callbacks in 15s. The four-second loop contains
  seek/flush pauses; this is not uninterrupted 30fps acceptance.
- Owned cold/warm storage fixture passes: Cookie and LocalStorage survive
  process restart, fresh Profile has neither. Cookie SQLite contains empty
  plaintext value and 73 encrypted bytes for the synthetic fixture cookie.
  AES256-GCM uses a per-Profile random key file with mode 0600, not a static
  fallback key. This is not hardware-backed protection or protection from root.
- Real key-file logic passes ASan/UBSan: creation/reuse, bad permissions,
  malformed key, symlink and hardlink rejection. Existing bad keys never get
  silently replaced. npm test passes.

### Fixed bring-up failures

The initial window lacked the production LayoutProvider previously supplied by
test Views delegates. GPU launcher was initially bypassed through the GPU
zygote; the explicitly unsafe development runner now requests direct GPU exec
with disable-gpu-sandbox, without disabling renderer zygotes/site isolation.
Production sandbox integration must revisit this path; the development result
is not sandbox acceptance.

Persistent NetworkContext initially omitted M150's required cookie encryption
provider and hit NOTREACHED. The provider is now bound to OSCryptAsync rather
than disabling encrypted cookies. A mapping probe also hit non-UTF8 kernel VMA
names; collection now preserves those bytes with surrogateescape. Failed runs
are retained and excluded from performance evidence.

Private reports: `pen-scoped-scroll-3x-20261009`, `pen-global-scroll-3x-20261009`,
`pen-scoped-webgl-3x-20261009`, `pen-scoped-mpp-3x-20261009`,
`pen-scoped-storage-cold-warm-20261009`, under the local logs directory.
These lab runs explicitly pause MiniApp; they do not certify cooperative hole,
physical scanout FPS, real touch/IME, full UI or second-SKU compatibility.

## Required gates before replacing WPE

### Douyin responsiveness regression (2026-10-09)

Three fresh-Profile, 100s read-only Douyin home trials used the same private
Pen Browser binary, scoped Mali, baseline memory policy/4-2 compiler and MPP
auto. Desktop UA/1280x355 CSS viewport matches the earlier diagnostic condition.
No click, scroll or explicit play was dispatched; site-initiated probes may run.

| Trial | Peak PSS MiB | Peak SwapPss MiB | Same-time PSS+SwapPss peak MiB | CPU, one-core % | Outcome |
| --- | ---: | ---: | ---: | ---: | --- |
| 1 | 497.0 | 0.05 | 497.1 | 179.9 | Final Runtime.evaluate timed out |
| 2 | 515.9 | 14.1 | 516.0 | 180.2 | Final Runtime.evaluate timed out |
| 3 | 493.5 | 26.7 | 508.9 | 173.5 | Final Runtime.evaluate timed out |

All three completed sampling but failed the final page-state query, before
screenshot capture. GPU composition/WebGL are enabled and live mappings pass
scoped isolation. No test memory-guard exit, FATAL, GPU crash or NetworkService
restart was found. A late thread snapshot showed the main renderer thread R
with high cumulative CPU; this is not a stack diagnosis or proof of the cause.
Do not count these as valid successful-page steady states, claim a memory win,
or infer video playback/physical responsiveness. Earlier successful Content
Shell observations do not transfer to the new embedder.

Private evidence: `/srv/wpe-build/chromium-pen/logs/pen-scoped-douyin-3x-20261009`.
Suite host identity is restored=true; independent audit confirms MiniApp
1821/birth 2900556 resumed, no owned browser/compositor/keeper, GPU modules,
video-dec0 or ADB forwards remain. No WPE/user data or engine code changed.

Next investigation must distinguish main-thread JS/compile work, scheduler
starvation, missing embedder service and DevTools response starvation, using
bounded profiles and a capture independent of DOM evaluation. Do not simply
extend the timeout and declare the regression fixed.

1. Independent target and synthetic storage pass. Real HTTPS/error handling,
   sustained/heavy-page and broader capability checks are still required.
2. Single-SKU scoped A/B passes basic maps/composition/WebGL/MPP; startup and
   heavy-page gates and second SKU remain unaccepted. Default remains global.
3. Common memory/activity services and complete native toolbar/menu/settings,
   Profile/tab/history/bookmark model, migration and lifecycle handling.
4. Cooperative Weston plane-only output without MiniApp pause or modeset;
   configured touch, rotation and native TextInputClient keyboard integration.
5. Full tests, dependency/ABI/manifest and two-SKU performance/cleanup gates.

Do not describe the initial window as a complete production browser. Do not
install an incomplete AMR over WPE or mark scoped accepted from command lines
alone. Each completed batch needs a separate commit and measured evidence.
