# Stock Mali Chromium Browser Follow-Up

2026-10-28. Orange and Y02 now pass actual Chromium cooperative output, configured
touch and Mali WebGL in all four directions using the stock-target driver. This
is stronger than node creation or an EGL probe, but not a long-run, suspend/fault,
performance, production-autoload or public-release approval.

## Inputs And Ownership

- Source baseline: `74591ea`; the native Mali KO remains
  `ea8470d911f7f0e9dd8fd589e6174b13fa9a810b020d236b9669b854eaa1eade`.
  Platform v4 and the matched power helper remain exactly the
  [bind/DMA-return batch](CHROMIUM_MALI_STOCK_BIND_STATUS.md) artifacts.
- Runtime: `/srv/wpe-build/chromium-pen/runtimes/pen-m150-e6fc82ad5800-a64e60f0fc21541f`.
  Its actual packaged `pen_browser` ELF SHA256 is
  `0d7f7892ade189b271c5a7e74c7176524bbc19c2697a640a384ea32bd11b4643`;
  a directory/build-content identity is not the ELF hash.
- Default JSAPI staging is stale and fails source provenance. A real independent
  build under `build/jsapi-stock-mali-browser-20261028` produces JSAPI SHA256
  `b9da169323d76fbcb9ae90e4553f202c79870a7c85e6ba2e69f46faa43990569`.
  Its source manifest and AArch64/ABI checks pass; no old manifest is rewritten
  and no rollback library is replaced.
- Package: `packages/miniapp-2vgvj6cd/8001779591038450.1_0_0.amr` under
  `/srv/wpe-build/chromium-pen`, SHA256
  `e2bc195d879367cc7313f4a6f8eed0879692ed9c3d7e8ce575d741a57bf7e69c`.
  It has one Chromium engine, no KO/WPE/disputed decoder, independent data,
  no WPE import, scoped Mali, explicit private diagnostics and a600-second
  per-session deadline. Existing-device-only policy is preserved.

The outer `stock_mali_trial.py` alone owns load/unload. Its explicit browser mode
starts `miniapp_rotation_trial.py` as a bounded child. The child uses the new
read-only `StockGpuBrowserGuard`, checking live parent PID/birth, receipt/input
hashes, boot, nonce, platform inode, module build notes/inodes and actual binding.
It cannot load/remove modules. Legacy retained-driver and Y07 stock-driver
admission are not weakened. Pending child work or remaining native browser
processes prevent outer module removal.

## Device Results

Local evidence directories are under `/srv/wpe-build/research/mali-g17/`.
Raw private logs/images are not committed or placed in runtime.

| Device | Case | Result |
| --- | --- | --- |
| Orange `MEB0400008900794` | `stock-mali-orange-browser-20261028-b` | Four directions verified; child and outer cleanup pass. |
| Y02 `MEA2300009007113` | `stock-mali-y02-browser-20261028-a` | Four directions verified; child and outer cleanup pass. |
| Y07 `7G12000010905426` | `stock-mali-y07-browser-control-20261028-a.log` | Refused before install: an existing8450 app resumes after wake. Its package/data and stock driver are preserved; fresh-package regression remains pending. |

Each successful orientation checks retained scanout markers, aspect ratio,
trusted corner input and WebGL progress after releasing the capture lease.
Renderer is `ANGLE (ARM, Mali-G52, OpenGL ES 3.2)`; composition, GPU raster,
WebGL and Canvas features are actually enabled. Mapping snapshots of live
owned processes admit Mali only in GPU/Weston, not Browser/Renderer/services.
They do not prove every transient startup mapping or sustained performance.

Orange panels are960x266 and266x960; presented/input-ready observations are
2.200-2.907 seconds. WebGL advances60-61 frames across each approximately
one-second observation. Y02 panels are936x280 and280x936, with observations
2.139-2.404 seconds. These are functional diagnostic observations, not a
three-run cold/warm performance comparison or physical tearing certification.

Both browser children return to Home, stop their processes/HTTP fixture,
remove their forward and uninstall only their fresh test app. Module notes,
inodes and reference counts match the pre-browser baseline; idle observations
return to suspended/0 without new kernel/GPU faults. The outer actor then
normally removes its three modules and nonce files. MiniApp/boot stay unchanged.
No user data, stock module, kernel, boot or persistent DT is replaced.

## Preserved Failures And Display Wake

Orange case `stock-mali-orange-browser-20261028-a` fails at the legitimate
display-off gate before Chromium starts; both cleanup layers pass. No input or
display gate is disabled. The harness now builds the existing verified
`evdev_wake_key.c`, requests one short native power-key wake just before launch,
validates press/release and actual backlight state, and records source/ELF hashes.
It never writes backlight sysfs or changes power settings. Both successful pens
exercise this path. The first failed receipt is not overwritten.

For Y07, manual diagnostic wake restores its previously installed8450 frame,
so fresh-install preflight correctly refuses. Normal system Home then stops the
resumed browser while preserving its package/data and MiniApp identity. No
signal/force removal or replacement GPU module is used. Do not call this a
successful new-package test or a driver failure.

## Checks And Remaining Work

Tests cover parent replacement, stale/failed load receipts, changed inputs,
module/nonce identity, reference leaks, kernel warnings, Y07/legacy mixing,
pending-child cleanup and exact native wake replies. They test the real guard
and removal decisions with explicit read mocks, not whole-kernel safety.
The actual hardware results above remain separate evidence.

Final `npm test` exits0 with all checks passed, including applicable native
ASan/UBSan fixtures; log `stock-mali-browser-final-npm-20261028.log` under
`/srv/wpe-build/chromium-pen/logs`. `npm run check` exits0 with the existing cnpm
recommendation. `stock-mali-browser-final-audit-20261028.json` binds both successful
parent/child receipts and all eight actual renderer/map observations. The outer
`browser_gpu_trial_accepted=true` is explicitly scoped; broad browser/driver and
release acceptance remain false.

The verified staging cleanup receipt `stock-mali-browser-staging-cleanup-20261028.json`
records removal of602740660 logical duplicate bytes, after matching every file
against the sealed AMR. Only this batch's expanded runtime/native-library copies
are removed; the package drops from707MiB to126MiB. The same AMR hash, portable
source binding, native build, runtime, SDK, rollback and device evidence remain.

Next integrate a native, per-SKU owned GPU startup/teardown worker rather than
requiring manual module setup. Retain normal-failure cleanup, physical/IRQ/fence
and context ownership gates; exercise sleep/resume, fault/close, repeated
sessions and sustained loads. Continue full UI/IME/media/MPP/public-source and
license/security acceptance. Development no-sandbox permission and the runtime's
legacy `gpu-private` label do not settle public GPU redistribution conditions.
