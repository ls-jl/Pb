# Idle Input-Gate Optimization, 2026-10-20

This follows the measured event-loop stalls in
[pacing evidence](CHROMIUM_Y07_PACING_STATUS.md). It removes redundant idle
framebuffer reads, not every source of slow presentation. WPE and user data are
unchanged; only fresh app8450 on AArch64 Y07 is installed. No phone, cloud game,
Douyin, system module or firmware configuration is modified.

## Policy And Actual-Code Tests

`pen-input.c::gate_idle()` requires a valid configured FD, already allowed
input, no admission events, no held raw contact and no pending gesture deadline.
Only that state skips the timer's full read and gesture tick. The timer remains
at250ms; uncertain/active states use the existing50ms path. Every real evdev
callback and gesture expiry still performs the complete permission, scene and
current primary-pixel check before dispatch/replay/toggle. No FB-ID cache or
permanent input permission is introduced. Idle cached status is not fresh
authority; the next dispatch must reacquire authority.

The real seat/timer/receive implementation is executed under ASan/UBSan with
real private gate/scene files and nonblocking pipe events. Tests cover eight
idle ticks without visibility IO, either held slot, pending/admission/deadline
states, blocked authority and a first complete DOWN/UP sequence after authority
changes during idle. No DOWN/UP reaches Weston when that authority is revoked.
Gesture expiry refreshes visibility as well. An isolated original41c14bc
source control fails the new idle assertion. Its first host-only setup attempt
lacked the shared-header symlink; the corrected control fails the intended
assertion, not compilation, and never accesses a device.

The intermediate optimization initially misses the disconnected-FD condition.
A new actual timer test reproduces its stale `allowed` state; the final condition
rejects FD<0 and immediately takes the old full-check path. Intermediate
hardware evidence is retained separately, not promoted to the final artifact.

Explicit diagnostics count idle skips without timestamps/IO per skipped tick.
Zero checks require complete matching trace metadata plus positive explicit
idle-skip evidence; missing, truncated, overflowed or malformed evidence cannot
become zero overhead. The analyzer revalidates saved records, returns null
duration rather than invented zero samples, and supports older positive-check
traces without fabricating a skip count. Output teardown now stops input and
frame tracing together; actual capture callbacks test interrupted-window close.

## Frozen Inputs And Device Comparison

Engine remains `be677e78310f...`, packaged engine `6deb7283e2c5c...`, JSAPI
`d143554fbc8e...`; Mali, MPP, supervisor, driver policy and other payloads are
unchanged. Between baseline and final runtime only `modules/pen-backend.so`
and generated manifest/ELF reports differ. Source/patch/overlay checks and84
AArch64 ELF ABI/dependency checks pass. The final runtime is
`pen-m150-be677e78310f-5af0c4eb`, manifest SHA256
`2915482baf9cfb936c2bed2a573408937f88bf22bfebad38540cdeed134da932`;
backend SHA256
`a33b4e26400cb4f68498bf079d7fb7b20ca2792a854345f390c18847dd0ea39a`.

Both use three20-second dense native568x1210 windows, scoped Mali verified,
edge-only memory sampling and bounded frame tracing. Baseline, intermediate
and final run in that fixed order, with host tests overlapping part of the
measurements. This is not randomized/untraced performance promotion, physical
input latency or peak memory evidence.

| Window | Baseline Full Checks / P95 Cost | Final Full Checks / Explicit Skips | Baseline / Final KMS FPS | Baseline / Final Interval P95 |
| --- | --- | --- | --- | --- |
|1|70 /16.748ms|0 /93|29.031 /29.400|67.583 /67.491ms|
|2|70 /17.417ms|0 /93|29.315 /29.422|67.546 /67.530ms|
|3|70 /16.780ms|0 /92|29.104 /29.184|67.532 /67.516ms|

Skip counts cover the whole trace, including preparation; check counts are
for the measured KMS window. Final whole traces also have zero full checks,
zero dropped records and zero clock errors. Fifty-four final stopped-image
samples match exactly after reopening PNGs. Gate/frame/KMS summaries are
independently recomputed. Finite four-direction geometry, physical fixture
touch, Mali/WebGL and orderly Home checks pass after each native comparison;
they are not four-direction pacing or physical no-tearing evidence.

**Idle loop blocking is removed; the50ms absolute pacing gate still fails.**
The small FPS difference is not claimed as a general speed gain. Ordinary
swipes still require fresh visibility reads. New-backend sustained, CPU/rotated behavior,
true game/physical latency and second-SKU acceptance remain separate.

## Foreground And Media Regression

The final runtime passes native local H.264 and local receive-only H.264/Opus/
DataChannel with actual direct MPP DMA-BUF output, scoped Mali and retained
color/letterbox checks. These are local controlled media, not an independent
host sender, cloud game, acoustic or sustained-media acceptance.

During actual playback, system control-center gestures publish blocked then
clear host scenes and effective input0 then1. GUI volume changes
`134,134 ->109,109 ->134,134`, with no emergency mixer write. The same live
AudioService remains active, video callbacks increase141/195/207/242 and audio
packets473/647/673/797 while webpage input count stays5. System touches do not
leak into the page. The system panel closes and original volume is restored.

## Reproduction And Evidence

All following paths are relative to `/srv/wpe-build/chromium-pen/`.

| Case Under `diagnostics/` | Receipt SHA256 |
| --- | --- |
|`current-be-y07-idle-gate-baseline-20261020-a/receipt.json`|`624b3a6b7871fb86d52705d0443795594b194d3955f8c1953de81fe22b6db3e9`|
|Intermediate `current-be-y07-idle-gate-candidate-20261020-a/receipt.json`|`a5f3f9bcbf2e9cb0b4a13e0cfe72d3e2b7f5198c9172a6775787bb519095bc42`|
|Final `current-be-y07-idle-gate-candidate-20261020-b/receipt.json`|`4e480dc4675886679cd400d332144647b4c4f8e47791d53d9ed9a35f7cb271db`|
|Final `current-be-y07-idle-gate-volume-20261020-b/receipt.json`|`3866f5cf9b731d1651b829fc4e3dd8538f106c8abb00871c94827ff4e6053ba2`|

The final three archives are:

- Performance `packages/miniapp-x34rhbwn`, SHA256
  `a0b1c5d5fab2e5ac18795c75841e6e66b8072ec6f80c1ae27d8b6cde28831282`.
- Media/control center `packages/miniapp-5rm84ce7`, SHA256
  `032680e6c93f771eced23b56da9bfba4e8dc12a9910e3e6d266d9a2cf8f54021`.
- Ordinary `packages/miniapp-xerf484u`, SHA256
  `806e88e8fca0ec20c6083dfc933ab12bb90e429c43332163df7edc49cbfc4834`.

Both diagnostic packages have an explicit600s lease and separate fixture
deployment; the ordinary archive has no CDP/capture endpoint/test URL/deadline.
The final frozen-source full `npm test` exits0 in286.20s, with all input hashes
unchanged. Receipt `diagnostics/current-be-y07-idle-gate-host-tests-20261020-b.json`
SHA256 `2fdd518c842ce5555c5fe2ac3b62bd933205dd6d0c834c564a86b8d98eb51077`;
log `logs/current-be-y07-idle-gate-npm-20261020-b.log` SHA256
`699f02d2fe7fb24e3c7e48b9ef64d8f2aec3b7e31fb396af7d3bb5c51e7c049c`.
Includes actual-source native ASan/UBSan, ABI/runtime/license and patch/overlay
checks, not a fully sanitized Chromium rebuild. `npm run check` exits0 with
the existing cnpm recommendation/Node warnings. Earlier intermediate passing
tests and the failed disconnected-FD red test retain their narrower scope.

Six package staging areas (twelve expanded runtime trees) are verified and
pruned:4944 files,3444631668 logical bytes. All sealed AMRs,
canonical runtimes, source, SDK, rollback and evidence remain. One prune is
refused while assembly owns the build lock; its incomplete receipt is retained
and a later separately recorded retry succeeds, without bypassing the lock.
This is neither a net physical-disk savings claim nor full adaptation/public
release approval.

## Ordinary Package And Final Cleanup

Two final ordinary-package rounds use physical launcher/menu actions without
CDP or a browser capture socket. Native renderer status reports actual GPU,
and maps confine Mali to GPU and Weston. Presented-ready is2.061/1.930s;
power exit is0.724/0.745s and returns to the real launcher with the correct
status. Request-specific textarea opens once; owned MiniApp Done then Cancel
with unchanged `about:blank` each return input to the browser. These are not
natural IME terminals, character/composition/selection or OOPIF acceptance.
Ordinary receipt `diagnostics/current-be-y07-idle-gate-ordinary-20261020-b/receipt.json`
SHA256 `f545be0d4ffec66c86c38907462348b6b54b08651a518b9aa7706bfb4f4bcd53`.

After all runs, independent checked-ADB inspection confirms MiniApp273/birth89
is still live and sole DRM master. Primary54 remains live on its own FB127;
planes75/89/103 are disabled. No owned browser/Weston/supervisor, test app/data,
run/transfer directory or forwarding remains. Stock Mali is untouched, no
browser modules remain, taint0 and crash counter still absent. Card1 capture
is closed/MIC OFF, MPP sessions empty, and system volume is134/134. Whole
retained kernel-log error-pattern matches are0, not exhaustive fault proof.
WPE is not running, replaced or migrated; this is still an independent test
app, not permanent engine cutover.
Independent audit `diagnostics/current-be-y07-idle-gate-final-audit-20261020-b.json`
SHA256 `7cc8d005832bc2d04275a64d3abf17ab178580e6637008f0707c27498553ddbf`.
