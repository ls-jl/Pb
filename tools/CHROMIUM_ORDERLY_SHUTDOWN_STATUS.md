# Chromium Orderly Shutdown

## Root Cause And Changes

The previous native supervisor sent SIGTERM to the complete browser group on
Home. This bypassed Content shutdown and killed NetworkService while persistent
Cookie/DOM storage still had delayed writes (LocalStorage default delay: 5s).

- Each browser generation now receives a private nonblocking pipe through
  posix_spawn. The 41-byte stop frame validates version, session and generation.
  The high handoff FD is duplicated CLOEXEC and closed before launching children.
  A UI FileDescriptorWatcher uses the existing Content IO runner: no additional
  thread or idle polling. Old/malformed frames and duplicates do not stop a new
  session; owner EOF requests orderly shutdown.
- Home asks the browser to stop and waits up to 3s before escalating owned-group
  termination. Compositor and GPU ownership cleanup stays supervisor-owned.
- Window stops/freeze-requests page activity, saves its final tab snapshot on the
  sequenced BrowserStore worker, dispatches StoragePartition Flush, waits for
  local-storage usage and CookieStore callbacks, then quits normal Content.
  The pinned in-process DOM database workers use BLOCK_SHUTDOWN.
- The local-storage usage callback is a queued DB-read barrier, not a dedicated
  durability ACK for arbitrary pending renderer writes. Do not describe it as
  proof of durability under power loss or all cold/pressure states.
- Controlled exits use a 2s deadline. Failed save or missing storage callback
  exits 76, not a successful 72/73/74/75 restart. Late callbacks cannot finish
  twice. GPU startup fallback excludes this data-error code.
- Home receipts distinguish orderly, timeout, channel_error and error exit.
  Normal power still returns 74. A low-frequency metadata-only receipt is logged
  after successful atomic publication, so tests can verify it after the MiniApp
  watchdog consumes the file. No Cookie/input/URL body is logged.

## Actual First-SKU Evidence, 2026-10-15

Private logs remain under `/srv/wpe-build/chromium-pen/logs`.

- `storage-home-baseline-20261015-a`: physical write, Home at 0.757s, then re-entry
  lost Cookie and LocalStorage (null); the completed IndexedDB value remained.
- `storage-home-final-20261015-a`: final package passed 10 startup/Home cycles,
  9 distinct physical writes and 9 re-entry verifications. The last cycle is
  read-only: no last unverified write. All three stores retained each marker.
  Write-to-Home range 0.750–0.779s; Home cleanup 0.575–0.781s; all 10 receipts
  report orderly, not termination fallback. Only controlled local URLs were used.
- `storage-power-bounded-20261015-c`: real overflow power returns 74; re-entry
  retains the immediately written marker. Reversibly pausing only the owned
  NetworkService during the second power exit triggers the 2s failure path and
  code 76, rather than reporting successful flush. The exact paused PID/birth is
  resumed or already gone; all owned children/plane are then released.
- MiniApp PID 1831/birth 1316 stayed running. Temporary app 8450, forwarding and
  HTTP server were removed; no owned modules, taint 0. Original WPE data/package
  remain unchanged. Fault/collector intermediate trials are retained separately.

These are lifecycle and selected persistence results, not full performance or
power-failure acceptance. `home_cleanup_seconds` includes power taps in that mode.

The later `CHROMIUM_PRIVACY_PROFILE_STATUS.md` records native Profile/Guest
switching and site-data isolation with this shutdown implementation. It does not
replace the remaining fault, GPU/rotation restart or second-SKU acceptance below.

## Reproducibility

Engine SHA256:
`b6d8fc3b0946cf2393d8f4945ec3a4a7c21b880131d0b89df2fe2281ea3c15b4`.
Stripped engine:
`ba5d4c9f7aa4b6f485ece9e72db1ce904e2fdc35ec055d13223dc5572faa2c24`.
Runtime `pen-m150-b6d8fc3b0946-31a99fd6`; private package `miniapp-8ullj2yk` SHA256
`a6ac1de4c42bd02e3102f2a12ad15cd4d10fc9e3a3e9a02402411cdf6e470658`.
Supervisor SHA256:
`869038b2bb2f9b9cd3ed4794aaa8de680275fb34b4664f923aef231827e154c9`.

Jobs 6/link 1; explicit embedder overlay and control header/implementation inputs
are fingerprinted. 18 engine patches, production-dependency graph, 85 ARM64 ELF
ABI/closure and AMR hashes validate. Production decoder and supervisor execute
under ASan/UBSan; fixture services check that group termination follows drain,
unresponsive control escalates in bounded time, and 76 does not trigger GPU retry.
Storage collector/preflight fixtures reject existing data and verify loss before
any subsequent write. No new UI library, run.sh, refresh throttling or JIT change.

## Remaining Acceptance

The later `CHROMIUM_GPU_MEDIA_SHUTDOWN_STATUS.md` records first-SKU native GPU
H264/WebRTC orderly Home, scoped Mali/MPP and system-volume route/control tests.
It narrows the media-active gap without accepting other directions/SKU or every
controlled restart and durability failure scenario below.

GPU/media-active shutdown, controlled rotation/GPU/Profile restart hardware
regression, Guest, second SKU, cold/pressure pending DOM loads, service crash,
disk errors/full disk and power loss still need separate coverage. The full
adaptation goal remains active. This no-sandbox/private-media runtime is not a
public security/license release and no cloud-game or Douyin time was used.

## 2026-10-21 Live Compositor Loss And View Ownership

This source-bound follow-up fixes the layer warning seen beside the earlier
ordinary Y07 EBUSY failure. It does **not** establish the cause of that EBUSY.
Pinned libweston-desktop's `weston_desktop_destroy()` removes protocol globals,
not shell-owned root views. The old shell finalized a nonempty layer and left
surface user-data pointing to destroyed views after ordinary removal.

The shell now tracks its own mapped and unmapped root views. Removal clears
user-data/list ownership before callbacks, unlinks libweston-desktop's recursive
child views once, then destroys the root. Shutdown drains that ownership list
before destroying the desktop/layer. It does not free DRM/GBM scanout buffers or
replace the backend's retained-storage policy from `a592bef`. Missing geometry
is rejected before initialization: the old960x266/107px defaults are removed;
the supervisor supplies explicit panel dimensions and zero content offsets.

Production C callbacks are included directly in an ASan/UBSan harness. The new
test first fails on the pinned core's nonempty-layer condition with old code;
the fix passes mapped/unmapped/multiple roots, recursive child unlink, duplicate
removal, late commit, allocation failure, failed initialization and absent
geometry cases. Weston/protocol functions are instrumented boundaries, not a
claim that a host mock proves hardware safety by itself.

The production supervisor also fixes a demonstrated classification bug: code93
after a presented frame used to say `start_failed`. Presentation state now
belongs to the current attempt and resets before every controlled restart;
post-presentation platform errors report `crash`, while pre-presentation errors
remain startup failures. Actual supervisor/fixture-child ASan tests reproduce
the old wrong label and preserve one startup-only CPU retry, no runtime retry,
and72/73/74/75 behavior.

### Same-Package Hardware Checks

Current engine `a50f90d9b4c1`/45 patches is unchanged; no engine Ninja, driver,
media protocol, refresh or memory-policy change is made. One ordinary8450 AMR
contains the rebuilt cooperative shell/supervisor, implicit GPU auto and scoped
Mali. No CDP, browser capture lease, test URL, fixture server or browser lifetime
deadline is enabled. Existing WPE/data are not imported or overwritten.

| Trial | Sessions | Result |
| --- | ---: | --- |
|Y07 explicit compositor loss|2|Already-presented GPU, menu/About and scoped maps verified; only PID/birth/parent/exe-checked child Weston receives SIGTERM; all owned processes exit in0.373/0.378s, receipt is crash93, no CPU retry or layer/head assertion; normal launcher and a new session work|
|Y07 normal UI/keyboard/power|2|Textarea request-specific display and owned Done/Dismiss with unchanged text; power74 cleanup0.961/0.745s|
|Orange normal UI/keyboard/power|2|Natural global confirm/cancel and remembered backend, unchanged text; power74 cleanup0.794/0.778s|

The loss helper rechecks identities in the same shell command immediately before
signalling one PID, not a process group; it is not a pidfd/public broker security
acceptance. A one-second post-loss observation rejects an immediate restart;
it is not a general long-delay timer proof. Failure return logs say abnormal
exit/error93, and static primary snapshots verify that the launcher button is
not stuck busy. Snapshots are MiniApp controls, not browser-pixel/tearing proof.
Normal Y07 retains a combined Weston log/final Chromium log; its first normal
exit is parsed in the receipt rather than preserved as a separate raw log.

Independent final reads bind the six distinct sessions, collector/helper/runtime
sources and every manifest payload. Both original MiniApp PIDs/births remain;
all browser/Weston/supervisor/copy processes and planes75/89/103 are released,
and both GPUs are suspended. Y07 retains taint0 and only its framework DRM
client. Orange's explicitly retained legacy modules, taint4096 and pre-existing
two nonmaster exited-opener entries remain unchanged; no unsafe unload or
framework FD closure is attempted. Test8450 and owned temporary files are removed.

Private root `/srv/wpe-build/chromium-pen/`:

- AMR `packages/miniapp-4q_cnrvx/8001779591038450.1_0_0.amr`, SHA256
  `ef7d9c51725aade2fe71a0a30a7c321e871880ed7729a755b8e02eab91a2459c`.
- Runtime `runtimes/pen-m150-a50f90d9b4c1-0efc5e36`, manifest SHA256
  `bf2f063c547af90d3d0f0cb591cfaa9bd7ae719265b66f2e5fde73f56c51c67e`.
- `modules/pen-shell.so` SHA256
  `1388027886a55b90b3efdd900592ff0d03e8f59eb5908bdbb17022a6ad76ce4a`;
  `browser-supervisor` SHA256
  `edce8c68cae5d3e19840dd76964babf50bf8d6560a0c7d25e707dae17ff99a47`.
- Receipts: `diagnostics/shell-lifecycle-y07-ordinary-loss-20261021-a`,
  `shell-lifecycle-y07-ordinary-ui-20261021-a`,
  `shell-lifecycle-orange-ordinary-20261021-a`.
- Final audit `diagnostics/shell-lifecycle-final-audit-20261021-a.json`, SHA256
  `6d0952991bed0a63f73fa6ba7c2ad9188fe662af1e3a63982456163b54312155`.

Frozen-source `npm test` exits0; `logs/shell-lifecycle-host-tests-20261021-a.log`
SHA256 `6cc916a382a176552ae92c89105a6b3c3644656ff528c3e492a6c9cca7678169`.
`npm run check` exits0 with the existing optional cnpm/Node warnings. ARM64 ABI,
dependency closure,45-patch replay and runtime manifests validate. Only the
601505180 logical bytes of archive-identical expanded staging are pruned;
sealed/canonical artifacts, source, SDK and evidence remain.

These are native-direction, non-media loss/normal regressions, not four-direction
or media-active fault acceptance. Natural Y07 selection/composition, physical
tearing/performance, original EBUSY attribution, safe legacy KO cycles and full
public license/security delivery remain open. The GPU diagnostic variant name
does not make all GPU packages private-only, and no whole-goal completion or
permanent WPE replacement is claimed.
