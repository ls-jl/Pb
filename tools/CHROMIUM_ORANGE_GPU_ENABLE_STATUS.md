# Orange Temporary GPU Enablement

2026-10-21, explicit user request to load the KO on Orange rather than restrict
the machine to CPU fallback. This is a bounded legacy-module experiment, **not**
promotion of automatic module loading or acceptance of the managed replacement.
No production source, engine input, runtime, startup service or WPE data changes.

## Device And Module Identity

Only `MEB0400008900794` is operated: actual DT compatible
`rockchip,rk3562-orange-v10`, AArch64 stock Linux5.10.160/#5,960x266,
framework/touch270, configured hyn_ts. Boot identity is bound in the private
receipt. Xiaomi Mi6 `93542fd2` receives no command. Y07 is disconnected.

Initial state: modules enabled, GPU DT node `gpu@ff320000` disabled, no platform
device, Mali module or `/dev/mali0`, taint0. This is an enablement requirement,
not evidence that the hardware lacks a GPU.

Use the **original** previously exercised modules, not the incompatible
`5.10.160-pen-managed` build:

| Module | SHA256 |
| --- | --- |
| `x7_gpu_dt_enable.ko` | `07c6e10025fa7e6e14b61a1d259c04d4b18236db485def4d6280da946934a938` |
| `bifrost_kbase.ko` | `a06aeccd04f13038b4473c30dfb3073e4126354a03945a99509954cbe7e5607f` |

Both have `5.10.160 SMP mod_unload aarch64` vermagic. Release equality alone is
not ABI proof; this exact original pair has prior same-device load evidence.
After boot/identity/input-hash checks, normal `insmod` loads the DT enabler with
the current boot's verified `of_update_property` address, then G17 kbase.
There is no force flag, module binary patch, flash, persistent DT change or
substitution of Android modules. Device-side SHA256 is checked before loading.

## Actual Probe And Browser Result

- `/dev/mali0` is created. The pinned licensed userspace replacement reports
  `egl_vendor=ARM gl_vendor=ARM renderer=Mali-G52`, EGL1.4/GLES3.2. Shader/readback,
  linear DMA-BUF export/map and DRM framebuffer import checks return success.
  The probe creates/removes its own FB, but does not submit it for scanout.
- One independent ordinary8450 install uses retained engine8577019d, AMR
  `4bdbfbc1e13432f6ba642045b3b8f45de7e0093ad2ebd4c40f9ec405fe628eab`.
  It reports actual `gpu`, with a fresh presented-ready session at2.704s.
  Weston logs `GL renderer: Mali-G52`. Actual PID/birth-checked maps confine
  Mali to GPU and Weston; Browser, Renderer, Zygote and utility do not load it.
- This archive uses the explicit worker-v1 visibility experiment, not promotion
  of the default direct path. The pending43-patch engine is **not** tested here.
- The one-off collector calls its session a blank-page test, but its preserved
  log proves the ordinary default `https://m.baidu.com/` loaded. That label is
  inaccurate and explicitly corrected in the final audit. No deterministic
  blank-page benchmark, sustained FPS or new WebGL pixel result is inferred.
- Home produces `host_stop`, session-matched orderly shutdown and completed
  storage callbacks. MiniApp3045/birth is unchanged. Test8450/data and the owned
  archive directory are removed; no browser/Weston/supervisor/copy process or
  browser plane remains. WPE8449 and existing user data are unchanged.

## Intentional Retention And Power Boundary

The earlier [legacy teardown failure](CHROMIUM_GPU_PM_LIFECYCLE_STATUS.md)
remains unresolved. **Do not unload this original kbase/helper pair to pretend
this batch has clean module-cycle acceptance.** They intentionally remain loaded
for this boot, with zero module users, GPU utilisation0 and runtime-PM suspended.
No GPU clock, voltage, system swap or refresh setting is changed.

Shared-rail use is4 before/after; open handles rise4->6 because the loaded driver
retains two consumers, each with enable-use0. This is not proof that all physical
GPU power is off. Kernel taint changes0->4096 from the out-of-tree DT helper;
it is recorded, not cleared or mistaken for a clean taint0 run. No new recognized
underflow/BUG/Oops/GPU-fault/call-trace is seen. The driver still logs its missing
`power-off-delay-ms` configuration warning; this is not a warning-free claim.

About44MB of probe libraries/executable plus both staged KO copies are removed.
Only `/tmp/pen-orange-gpu-20261021-a/module-ownership.json` remains, mode0600,
466bytes, binding owner, boot and module hashes. The modules are **diagnostic
owner-loaded**, not stock modules, despite the browser's generic existing-node
message. Browser shutdown must preserve them. A normal reboot clears this
temporary enablement; no boot autoload is installed and no reboot is done here.

Future Orange trials can now use the existing-node GPU path, after rechecking
the same boot, node, ownership and PM state. After reboot, do not silently replay
this experiment or mistake the managed KO's missing stock APIs for a solved
problem. Repeated load/unload, matched replacement, performance, physical tearing,
source/license and public-security acceptance remain separate open gates.

## Evidence

Private root: `/srv/wpe-build/chromium-pen/diagnostics/orange-gpu-load-20261021-a`.
Receipts retain the exact diagnostic scripts, input hashes, status sentinels,
kernel/regulator snapshots and browser logs; no media or user input is captured.

| Receipt | SHA256 |
| --- | --- |
| `receipt.json` | `58b48e112dcb3e54999d597f86de3a7376c668f18726c790abd73363edf0b41e` |
| `browser-receipt.json` | `b27205f138fab77234b87f2310b65b531a09b29e1f5328ad151966b9a09c340f` |
| `browser-scope.json` | `fb93abe5c9244318d2a2bb074d09ad69ceba247d546878e8a4b39003b90da5f5` |
| `final-audit.json` | `dbdc448cc791fec4082f8b74e639d725c6d3340818ed0a5357d129615cb984fe` |
| `module-ownership.json` | `d4be1deded83c4c39a5de7b871fbc2c8f7a825c63bce2ed78bb4a4df36745e06` |

The actual diagnostic programs exit0; final audit separately verifies process,
MiniApp, plane, temporary-file, regulator and PM observations. This is a device
experiment/documentation-only batch, not a fresh engine build or full npm test.

## Current45 Ordinary GPU UI, 2026-10-21

The new ordinary test admission reuses `RetainedGpuTrial`; it does not duplicate
module loading or change production GPU policy. `--retained-gpu-ownership` is an
explicit Orange/GPU-only option. The archive must be existing-device-only and
contain no KO. The shared guard binds local ownership, current boot, measured DT,
Mali node/driver, kernel module version/srcversion, idle state and zero module
users. Unknown modules are still rejected by default. At exit, the same guard
requires unchanged module rows/refcounts, boot, taint and suspended/zero GPU,
and rejects new recognized kernel faults. Preserving pre-existing modules is
not acceptance of a load/unload cycle (`module_cycle_accepted=false`).

The current ordinary AMR is exactly the one independently tested in all four
Y07 startup directions in `CHROMIUM_ORDINARY_FRAME_CAPTURE_STATUS.md`:

- Engine `a50f90d9b4c1`,45-patch inputs, source-bound `a592bef` platform, native
  supervisor and default direct visibility (not worker-v1).
- `packages/miniapp-8xh2x4yt/8001779591038450.1_0_0.amr`, SHA256
  `7dfb85b9517d33c8c3313f526e110e331bf4b8b027a2e75e526a27c5c94352bf`.
- No new native/runtime/AMR build for this collector-only batch. No WPE import,
  CDP, browser capture lease, fixture server, diagnostic lifetime or test URL.

Only `MEB0400008900794` receives installs/input. Two ordinary native-direction
sessions keep MiniApp3045/birth1391209 running. The helper seeds only fresh8450
with an offline `about:blank` home; existing installations/data are refused.

| Round | First native presentation | Actual renderer | Natural keyboard terminal | Power cleanup |
| --- | ---: | --- | --- | ---: |
|0|2.781s|GPU/Mali-G52|global confirmed|0.961s|
|1|1.807s|GPU/Mali-G52|global cancelled|0.965s|

Each round physically opens Tabs, overflow, settings and About; reads native
hardware renderer state; checks PID/birth-bound scoped Mali maps; opens the
address editor; waits for real global callback evidence and scene restoration;
then exits with the native power button. The second session uses the learned
global backend. UUID receipt alone is not accepted as successful IME input.
Address text remains unchanged: this is **not** new character-input, Chinese,
selection or composition acceptance. The power exit is code74/user_shutdown,
with completed storage callbacks. Its supervisor `shutdown=not_requested` means
the browser exited itself, not an externally requested host-stop transaction.
Launcher label and button pixels are restored rather than left busy.

Independent final reads find no browser/Weston/supervisor/copy process, an
unbound plane75, unchanged active MiniApp primary/CRTC, GPU suspended/utilisation0,
module users0, taint4096 and crash counter0 unchanged. The same two nonmaster DRM
entries with exited original opener2110 remain, as do MiniApp's three card0 FDs;
no extra client is observed and no framework FD is closed. Exact original FD
provenance remains unproven. Test8450 and its temporary directory are removed;
WPE8449 and user data are preserved. There is no new recognized kernel fault,
KMS failure or teardown assertion in these two bounded runs. This does not
identify the earlier intermittent Y07 EBUSY trigger or prove physical tearing,
performance, long-running media or repeated module-cycle correctness.

Private evidence root: `diagnostics/current45-orange-ordinary-gpu-20261021-a`.
`receipt.json` SHA256:
`bc36c250aa756855e82d7e4ff8703b88651bd1e2360c3b3f009b60a40e5354c6`.
The receipt binds collector/helper hashes, scope samples, keyboard request IDs,
distinct browser sessions, actual exit receipts and the preserved module guard.
Input hashes are independently rechecked after the run; earlier8577019d results
above are retained as historical evidence, not relabeled as current45.

The18 ordinary collector tests and7 retained-module guard tests pass. Additional
refusal tests cover a foreign/CPU invocation, an autoload-capable archive and a
packaged KO before any device access. Full frozen-source `npm test` exits0 with
`check_repo: all checks passed`; log
`logs/ordinary-retained-gpu-host-tests-20261021-a.log` SHA256:
`4db06206d140526470cc60d9da159e0445616d576382936b5a03e7af1f83e20c`.
`npm run check` exits0 with the existing optional cnpm recommendation and Node
deprecation, not a warning-free result. Six disposable Chromium host-test ELFs
are removed after the test process finishes; source and delivered ELFs remain.
The sealed AMR and canonical runtime are reused; no new expanded package cache
is created. GPU licensing is unchanged: the diagnostic variant string is not a
blanket private-only restriction, and matched-kernel/public/security acceptance
must still be satisfied separately.

## Current Backend Screening, 2026-10-22

At the user's renewed Orange-test authorization, only measured AArch64 Orange
`MEB0400008900794` receives installs/input. Y07 is inspected read-only. No
kernel, boot, DTB, module load/unload, WPE8449 or existing user data changes.
The same-boot ownership receipt above is revalidated, not fabricated or renewed.
Normal framework HOME releases PenChat's plane before each fresh8450 trial;
the foreign app is not killed and its plane is never forcibly reclaimed.

Two bounded runs use the same d7ec engine and JSAPI269ee3, but are **not a clean
worker performance A/B**: the worker package contains the68444f0 backend and a
120s development lease, whereas the direct control contains the b8c3319 backend
and a600s lease. Neither run completes its requested four-direction matrix.

| Trial / receipt SHA256 | Observed scope | Result |
| --- | --- | --- |
| `admission-source-orange-worker-20261022-a` / `6b93127ef68d30225d3fa730b3bbc24292ea8e5e4495895788319790e2216157` | Native960x266, page960x222, four trusted corner clicks, multitouch/cancel,98x98 retained circle, advancing Mali WebGL and scoped maps | Failed before completing native menus: host no longer admits the session |
| `admission-source-orange-direct-control-20261022-a` / `0d66bd04bd8ba8712907d3f064f2744a5c3f4267219b2915e9f44d7e32b24e4e` | Native landscape lists, dark/light and en/zh controls, overflow motion; rotate90 panel266x960 and80px toolbar, eight logical tabs and partial switch/close checks | Failed in portrait: no subsequent Tabs-positioning event after host hide |

The worker AMR remains `miniapp-qxmxi_di` / SHA256
`d58d443295967b9a72abdd68ba13f95529312a596dc86b7fb03a24facb3afd50`.
The control is `miniapp-k139cmpt` / SHA256
`190be5ef7b3cd42564c3e72bedbb376672eecac1b4fdcef482215a999dea5523`.
Both packages are reused sealed artifacts, not newly rebuilt engines. Private
evidence directories above are under `/srv/wpe-build/chromium-pen/diagnostics`.

Framework logs show `onHide` and transition from8450 to HOME before the KMS
ownership errors. The worker run records orderly browser shutdown at
00:11:44.157 and present/ownership failure at00:11:44.866. The direct run loses
host admission at00:15:25.946 and records disable/ownership failure during
shutdown at00:15:26.492. PenChat is subsequently foreground again. The initiator
of HOME is not established; do not label these as GPU crashes, a proved worker
regression, successful matrix acceptance, or authorization to steal the plane.
The unresolved non-existent-mailbox errors also remain visible during tab
navigation; partial menu success does not establish their harmlessness.

An independent read finds no `/dev/dma_heap` on this Orange boot. Worker-v1's
private cached/probe allocation requires those heap nodes; its final counter is
`copied=0 failed=1 retiring=0`, without a passed self-test. This supports keeping
that experiment unpromoted on Orange, **not** increasing timeouts or changing the
kernel. It does not explain the framework's HOME transition. Default direct
visibility remains the supported control, with its own unfinished regression.

Focused host tests pass:7 retained-GPU admission cases and49 rotation/collector
cases. Full `npm test` and a fresh engine build are not rerun for this
device/documentation-only batch;68444f0's prior source-frozen test evidence
remains separately identified.

Both failed receipts report restored cleanup and verified module preservation:
MiniApp3045/birth1391209 and boot unchanged, crash counter0 and existing taint4096
unchanged, no new recognized kernel faults, original kbase/helper refs0 and GPU
suspended/utilisation0. Independent final reads find no live owned browser,
Weston, supervisor, copy worker or fixture;8450, both transfer directories and
ADB forwards are absent. The foreign `rk_vcodec` module is unchanged. PenChat's
live plane75 and the two inherited nonmaster2110 DRM entries are preserved,
not misreported as a browser leak or forcibly cleared. Y07 remains MiniApp273,
its original boot/taint0 and suspended GPU. No sustained performance, media,
natural IME, physical tearing or complete second-SKU acceptance is claimed.
