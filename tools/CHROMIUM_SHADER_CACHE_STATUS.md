# Profile-Scoped GPU Shader Cache Integration

2026-10-21. Production embedder repair following the
[GPU tile-flush diagnosis](CHROMIUM_GPU_ACK_STATUS.md), not a driver change or
proof that shader compilation caused every long frame.

## Production Change

Pinned Chromium150 revision `d3091a1912a6669eb7bf4afac17352c9c314b04d`
retains all45 engine patches. The independent BrowserClient now implements
all four Content GPU cache-directory methods. Successfully loaded persistent
ProfileN receives four separate private directories under
`$work/chromium/profiles/pN/gpu-cache/`: ShaderCache, GrShaderCache,
GraphiteDawnCache and GPUPersistentCache. Guest publishes empty paths and
does not prepare a persistent cache directory.

The existing sequenced BrowserStore load, migration and deletion-intent checks
run once in `PostCreateThreads`, before Content initializes GPU cache factories.
No second SQLite reader guesses the active Profile. The immutable result is
published under a lock; IO getters do not dereference UI WeakPtrs. Load/path
failure prevents WebContents creation, rather than sharing a fallback cache.
Directories are owned0700, conflicts and symlinks are refused and FDs are
closed on failure. Existing contents are retained on ordinary restart.

Only diagnostic `Browser.getHistograms` imports child-process histogram deltas
before forwarding to Content's normal handler. Content otherwise reads only
its Browser-local recorder, so an empty query was not evidence of zero GPU
cache hits. The command parser uses actual crdtp/CBOR; asynchronous forwarding
owns its request bytes and retains the session-weak callback. This is disabled
without `--pen-diagnostics` and creates no production polling.

## Frozen Build

| Item | SHA256 / identity |
| --- | --- |
|Previous engine|`6a26b0902a968c6831ccd83d542e217bb4f24ae76f097e7206180257aa212ba3`|
|New unstripped engine|`a50f90d9b4c1daa2d300625a79b4d07d8a3ad30d4718773d4bc3cb3d7b1df843`|
|Embedder input receipt|`69f6a142a65b3406cefab627b5836d980adc8c35d44d045ba79f3e938c592aa7`|
|GPU test8450 AMR|`1242daa891b7316e2f10d13c4f75c182157bbb6abd703d8e8ead94d3cd174f2f`|
|CPU launch test8450 AMR|`c55b3c9ecb1d5dd55d99b4b27055ecf8985a7709305d0a79e85a36b97af59e49`|

Runtime: `/srv/wpe-build/chromium-pen/runtimes/pen-m150-a50f90d9b4c1-b224d859`.
Build uses6 jobs/link1; dependency graph11027 excludes Shell/web_test/test
support. All86 runtime ELFs pass AArch64, ABI and static dependency checks.
GN-derived notices discover274 components/282 original files. The overlay BUILD
metadata pin is updated; original authorization/notices are not edited.
Compared with the previous runtime, only pen_browser and generated notice/input
metadata change. Backend, Mali, MPP, JSAPI, fonts and ordinary7ms repaint remain
unchanged. Both preceding engines and sealed AMRs are retained for rollback.

## Functional Validation

The real BrowserStore/cache helper runs under ASan/UBSan: repeated opens,
Profile separation, Guest no-IO, invalid paths, seven symlink positions,
file conflicts, permissions and repeated-failure FD accounting. The actual
production histogram selector is compiled with pinned crdtp under ASan/UBSan,
including malformed/truncated commands. Fixtures refuse missing GPU metrics;
an empty sample cannot be accepted as a zero-hit observation.

Initial hardware trialA passed all four GPU directions, private cache creation
and scoped Mali, then failed the collector during a legitimate Profile restart
gap: ready-file absence was not retried. It was restored and remains **failed**.
Its empty Browser-local histograms do not establish cache reuse. The collector
now retries absence only; symlink, type and IO errors still fail. A separate
compile failure from mismatched span types is preserved, not counted as a build.

The final frozen `npm test` and `npm run check` pass. Existing conditional skips
and CLI advisories remain; they are not hardware acceptance. A legacy sampler
fault test was separately repaired in `a58d17a`: its copied register fixture now
reaches the intended unreadable-frame path even when stopped in a syscall.
Production stack sampling is unchanged.

Y07 `7G12000010905426` trialB passes all four actual GPU directions, native
touch, WebGL progress, pixel geometry and scoped Mali. Four distinct browser
sessions show actual Ganesh disk-load hits0/12/12/13 for native/90/180/270;
the first fresh Profile's48 loads are misses with cache availability true,
not an empty histogram accepted as zero. No missing disk-cache result occurs
in those persistent sessions.

After returning to native, actual menu selections restart Profile2, Guest,
Profile1, Guest and Profile1. Profile1/Profile2 have distinct directory inodes,
four owned0700 families and eight cache files each. Profile2's first52 loads
miss, demonstrating it did not read Profile1's persisted programs. Both Guest
Browsers have64 loads with no-disk result, zero disk hits and no persistent
Guest cache root. Both returns to Profile1 have13 real disk hits. Every restart
has a different Browser DevTools UUID and a newly initialized Profile root.
This proves functionality/isolation, not a cold/warm latency A/B or isolation
of every type of site storage.

CPU launch regression also passes all four directions using the same engine
and explicit GPU-off preference. Portrait checks exercise eight logical tabs,
first/middle/last selection, active/inactive close, ninth-tab refusal, menu/Tabs
exclusion and outside dismissal; landscape checks reach off-screen Settings
children. Both orientations verify private-data clear cancellation, dark/light
themes and English/Chinese menu/page language. This does not reaccept every
setting, camera/IME/video, CPU-clean distribution or performance workload.

Independent final audit verifies MiniApp273/birth89/master unchanged, test8450
and forwarding absent, no browser/Weston/supervisor/copy/WPE processes, plane75
FB0/no CRTC, stock GPU suspended/utilisation0, capture PCM closed/MIC OFF and
taint0. No browser-loaded module is left. Orange is offline and receives no
commands. No improvement to the79.518ms flush, physical tearing, input P95,
second-SKU or full-adaptation acceptance is claimed.

Follow-up: [the matched performance screen](CHROMIUM_SHADER_CACHE_PERFORMANCE_STATUS.md)
completes twelve20s windows. Layout medians pass relative checks, but all six
candidate KMS P95 windows miss50ms and one individual webpage tail regresses.
The performance gate remains failed; cache functionality is not a smoothness
or shader-cause acceptance.

## Evidence And Open Gates

Private evidence root: `/srv/wpe-build/chromium-pen/diagnostics/`.
Failed trial: `shader-cache-y07-20261021-a`; failed compile:
`shader-cache-compile-failure-20261021-a`; current notices:
`shader-cache-engine-notices-20261021-b`. Logs retain each build/test attempt
instead of overwriting failures. Package cleanup verifies bytes against sealed
AMRs before deleting expanded duplicates:1,805,891,418 logical bytes removed
from three stages; SDK, source and rollback are retained.

| Receipt | SHA256 |
| --- | --- |
|`shader-cache-y07-20261021-a/receipt.json` (failed)|`c358acd0cbbdd7692467eb88f7398039bad08628d11f5e1d28f80b3f9adc6056`|
|`shader-cache-y07-20261021-b/receipt.json`|`073c3b82325e527b3aee2b75f0db34e71665527582ab1ad44fc07ac028e36ad0`|
|`shader-cache-cpu-y07-20261021-a/receipt.json`|`1df0f91afe2484ed43fed978553ed8f07e7a2c05088af3e64d91bd7bb4262c5d`|
|`shader-cache-final-audit-20261021-a.json`|`a10c57e79e20b7abfc6b9681aca35fdf05997bb1aad76911cae4fe56fafda157`|
|`shader-cache-engine-notices-20261021-b/audit.json`|`ddfe792b649242f251a7bbf268965a73183218f617a4979cf6210acc3ba3eccf`|
|`shader-cache-staging-cleanup-20261021-a.json`|`53c36b78676ddec962b9ef1bb0b64e7e33b412ce7508231c3e2d450e62285dce`|
|`../logs/shader-cache-host-tests-20261021-d.log`|`e22edda092088934b4e9329fa8f0b3f5e63d52344a30b0cb9807ffb7da913b82`|

No WPE/user data, refresh, clock, module-loading policy, fence, release, memory
budget or runtime fallback policy changes. Orange KO ownership and its unsafe
legacy teardown remain governed by
[the explicit enablement record](CHROMIUM_ORANGE_GPU_ENABLE_STATUS.md).
Source/redistribution, sandbox/security, default-direct visibility, broader
performance and other-SKU gates remain independent and open.
