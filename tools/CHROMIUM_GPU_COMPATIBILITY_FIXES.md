# Chromium GPU 兼容修复说明

更新日期：2026-11-01。

本文汇总当前 Chromium 词典笔工程的 GPU 修复内容、触发条件、源码位置和验收边界。
它是实现索引，不是所有机型、网站或驱动故障已经通过的声明。

## 1. 路径、版本与状态约定

当前仓库根目录：

```text
/home/ls-jl/dictpen/miniapp-projects/chromium_ydp
```

下文表格中的 `chromium/...`、`tools/...`、`src/...` 均相对该根目录。
例如 `chromium/platform/pen-fence.h` 的完整路径为：

```text
/home/ls-jl/dictpen/miniapp-projects/chromium_ydp/chromium/platform/pen-fence.h
```

上游补丁目标另用 `<CHROMIUM>` 和 `<ANGLE>` 表示，避免与本仓库 `src/` 混淆：

```text
<CHROMIUM> = /srv/wpe-build/research/chromium/chromium-150
<ANGLE> = /srv/wpe-build/research/chromium/chromium-150/third_party/angle
```

上述为外部固定上游 worktree；修改仍以本仓库 patch/overlay 为权威，不能直接改上游树后遗漏回仓库。

- 仓库 HEAD 为 `619ee07`，但当前工作树包含尚未提交的独立化、键盘等改动，不能只用 HEAD 代表全部源码。
- 固定 Chromium revision：`d3091a1912a6669eb7bf4afac17352c9c314b04d`，版本 `150.0.7871.256`。
- 固定 ANGLE revision：`bad2d7da013177e1ef19675ea123f26e0041db3a`。
- 引擎及依赖补丁分别以 `chromium/patches/series`、`chromium/dependency-patches/angle/series` 为准。
- 项目自有实现以 embedder/platform/runtime 源码和 overlay 清单为准，不同时维护上游文件副本。

本文采用四种状态：

| 状态 | 含义 |
| --- | --- |
| 当前普通包启用 | 当前 runtime 默认路径或满足检测条件后实际启用的修复 |
| 按条件启用 | 需要匹配 GPU、驱动、设备身份或特定故障后才执行 |
| 显式实验 | 源码存在，但需要专门构建/参数；不能当作普通包已启用 |
| 源码候选 | 尚未纳入当前设备运行内核/普通驱动，不代表已经上机 |

### 当前交付快照

```text
Runtime:
/srv/wpe-build/chromium-pen/runtimes/pen-m150-8d7bad0fc385-4ddbbbdaf574ee93

Runtime manifest:
/srv/wpe-build/chromium-pen/runtimes/pen-m150-8d7bad0fc385-4ddbbbdaf574ee93/runtime-manifest.json

最新启动修复 AMR:
/srv/wpe-build/chromium-pen/packages/engine-navigation-release-20261101/miniapp-uarpeq88/8001779591038450.1_0_0.amr

AMR SHA256:
8bb09a96476142e297a6a666908f6bb915be425a2212be1f7d58ce4dc65db2f0
```

该 AMR 使用独立 appId `8001779591038450`。本次启动参数修复没有更换 GPU 驱动或 ANGLE。

| 当前 manifest 字段 | 实际值及解释 |
| --- | --- |
| `engine` | `pen_browser`，不是 Content Shell |
| `gpu_kernel_policy` | `stock-owned-development-v1`，限定已匹配的原厂内核模块路线 |
| `gpu_library_scope.default` | `scoped`，驱动局部加载 |
| `gpu_library_scope.scoped_accepted` | `false`，仍保留独立的批准边界，不能手工改成通过 |
| `wayland_sync_file` | `false`，未开启旧版显式同步实验 |
| `rga_output` / `tile_raster_trial` / `visibility_gpu` | 均为 `null`，未声明启用这些实验路径 |
| `mpp_hevc` | `false`，历史 HEVC 验证不能解释为当前这份包启用了 HEVC |
| `distribution_variant` | `gpu-private`，当前构建/交付分类仍是 GPU 私有开发包 |
| `stock_gpu_inputs.hardware_fault_paths_accepted` | `false`，不表示所有硬件故障路径已验收 |
| `stock_gpu_inputs.public_release_accepted` | `false`，不表示已达到公开发行条件 |

## 2. 当前 GPU 运行链路

```text
MiniApp frame 全屏 hole
  -> JSAPI / 原生启动辅助程序
  -> browser-supervisor
     -> pen-gpu-owner：借用系统驱动，或校验后加载自有 KO、运行探针
     -> 合作式 Weston / pen-backend：仅使用自己拥有的 DRM overlay
     -> pen_browser：Content / Views / Skia
        -> GPU 子进程：gpu-launcher.sh 设置局部 Mali 环境
        -> Renderer / Browser / 网络服务：普通 runtime 环境
```

生产入口是原生 `browser-supervisor`，不是 `run.sh`。
`chromium/runtime/gpu-launcher.sh` 仍是 GPU 子进程的环境包装器，不是恢复旧 shell supervisor。
WebGL 使用 ANGLE 的 native GLES 后端和 Mali；MPP 负责视频编解码，不等于 Mali GPU 视频解码。

主要入口文件：

| 文件 | 职责 |
| --- | --- |
| `src/pages/frame/frame.vue` | hole、宿主前后台和浏览器生命周期编排 |
| `src/utils/display-resolver.js` | 多机型显示模板、panel/viewport、绝对输出和触摸方向 |
| `src/utils/browser-lifecycle.js` | 启动、ready、watchdog、旋转重启和退出 |
| `jsapi/src/jsapi_browser/JSBrowser.cpp` | 保留 browserPlayer 接口，将参数交给原生运行时 |
| `chromium/runtime/pen-supervisor.cc` | GPU/CPU profile、子进程、重启和有序回收 |
| `chromium/runtime/pen-gpu-owner.cc` | GPU 模块准入、探针、所有权日志和逆序卸载 |
| `chromium/platform/pen-backend.c` | Weston 渲染、fence、提交和 framebuffer 生命周期 |

## 3. 原厂内核与 GPU KO 兼容

### 3.1 从“版本号相同”改为明确身份准入

**原问题：** 相同的 `uname -r=5.10.160` 不保证内核导出、结构布局、设备树、原驻模块和电源接口一致。

**修复内容：**

- 已存在 `/dev/mali0` 时走系统驱动借用路线；不将其登记为浏览器自有模块。
- 需要加载时核对 ARM64、已记录设备 compatible、匹配内核身份、平台形状及原始状态。
- 固定三份模块的内容哈希、GNU note 和对应源码绑定；不通过篡改 vermagic/CRC 强行加载。
- 拒绝已有外来同名模块、未知状态、错误载荷及错误来源组合。
- 准入、加载、探测、移除分别记账，失败或超时不能等价为“资源已经返回”。

**范围：** Orange/Y02 的已测原厂内核；Y07 借用既有系统驱动。不是通用 5.10.160 自动适配。

| 文件 | 具体职责 |
| --- | --- |
| `chromium/runtime/pen-gpu-stock-profile.h` | 普通包的设备/内核身份、三个 KO 和源码哈希 pin |
| `chromium/runtime/pen-gpu-owner.cc` | `Existing()`、`Admit()`、加载/移除 syscall 和探针进程 |
| `chromium/runtime/pen-gpu-owner-state.h` | `Idle/Admitting/Loading/Probing/Ready/Removing/Retained/Complete` 状态和所有权 |
| `chromium/gpu_owner_inputs.py` | owner 构建输入和模块组合校验 |
| `chromium/scripts/inspect_gpu_module.py` | 模块元数据检查 |
| `chromium/scripts/inspect_stock_kernel_exports.py` | 原厂内核导出证据检查 |
| `chromium/scripts/inspect_stock_platform_abi.py` | 平台 ABI 证据检查 |
| `chromium/scripts/link_g17_stock_module.py` | 从已验证源码/对象进行原厂目标模块链接 |

`pen-gpu-stock-profile.h` 中设备记录的 `enabled` 是准入所核对的原始设备状态之一，不能只看布尔值就判断某机型 GPU 被关闭。

### 3.2 模块组成与加载顺序

普通包固定顺序为：

```text
pen_gpu_power.ko -> pen_gpu_platform.ko -> bifrost_kbase.ko
```

退出时在确认进程、GPU 上下文、作业、PM 和引用已返回后逆序卸载。借来的系统驱动不卸载。

| 模块 | 当前 SHA256 | 项目源码位置 |
| --- | --- | --- |
| `pen_gpu_power.ko` | `fca8cae862dc1992a3b9e9dd4102f6210bc87283ef71ddd63b8157d22f8fdd31` | `chromium/kernel-compat/` 电源/OPP/domain/thermal/devfreq helper |
| `pen_gpu_platform.ko` | `f0b1d53bb1fffc14ba80dc3e8c860f8a84ead7ee2bbc5a2c94d39387e0d7562a` | `chromium/kernel-compat/pen_gpu_platform.c`、`chromium/kernel-compat/Makefile` |
| `bifrost_kbase.ko` | `f7c960b7c201be3b7c84389dc63e3e16d40f8db50a765521d164c2400d169670` | 固定上游 Mali 源码 + `chromium/driver-patches/` + `chromium/driver-overlays/` |

当前对应源码根：

```text
/srv/wpe-build/research/mali-g17/normal-retired-off-source-kit-20261030-a/source-kit
```

原始非 Android 内核参考：

```text
/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0
revision acdf68dc443a7c9a68be769abc6cf4d85617f283
```

这些路径是当前机器上的外部源码/构建材料，不是启动时访问兄弟浏览器工程的 fallback。
没有刷写系统内核、boot、recovery 或永久设备树。

### 3.3 驱动生命周期修复分组

当前普通 cohort 为 `g17-reset-refs`，精确清单是 **0001-0010 加 0012-0038，共 37 个补丁，不包含 0011**。
可核对当前 runtime 的 `share/licenses/pen-gpu-kernel/SOURCE-MANIFEST.json` 中的 `patch_order`，以及
`chromium/scripts/compile_g17_candidate.py` 的 `TARGET_PATCHES`。
普通 cohort、诊断 cohort 和源码候选必须分别看待，不能把目录中全部 40 项都写成当前已加载。
这些是累积修复层，后续自有 PM/thermal 路由会替代部分早期路径，不代表所有历史实现同时独立执行。

| 问题及修复 | 具体源码/补丁路径 | 边界 |
| --- | --- | --- |
| OPP/helper、regulator、clock 获取失败后回滚，防止引用泄漏或重复 disable | `chromium/driver-patches/0001-g17-balance-opp-helper-reference.patch` 至 `0010-g17-retain-opp-rollback-outside-kbdev.patch`；`chromium/driver-overlays/pen_mali_resources.c` | 错误资源不能凭超时猜测已释放 |
| 原厂平台交接、先准备自有电源再注册、nonce 绑定、runtime PM domain | `chromium/driver-patches/0012-g17-guard-stock-platform-handoff.patch` 至 `0016-g17-borrow-only-observer-clock-references.patch`；`chromium/kernel-compat/pen_gpu_platform.c`、`pen_gpu_domain.c` | 不夺取系统/其他消费者持有的资源 |
| 热管理订阅及异步回调退出 | `chromium/driver-patches/0017-g17-use-owned-thermal-subscription.patch`；`chromium/kernel-compat/pen_gpu_thermal.c` | notifier/work 必须停止并 join 后再释放 |
| 电源失败后禁止 MMIO、检查作业 PM 引用、reset 成败与退休等待分离 | `chromium/driver-patches/0018-g17-guard-register-access-after-power-failure.patch` 至 `0022-g17-quiesce-failed-runtime-before-draining.patch`；`chromium/driver-overlays/pen_mali_pm.c` | 失败 reset 不得假装硬件已停止 |
| ring/context 排空、取消后拒绝新提交、context close 引用平衡 | `chromium/driver-patches/0023-g17-retire-quiesced-rings-and-wait-for-context-drain.patch` 至 `0025-g17-balance-context-close-after-fatal-quiescence.patch`；`chromium/driver-overlays/pen_mali_context.c`、`pen_mali_context_drain.c` | 不是所有硬件 fault 都能保持原会话继续运行 |
| 性能计数器关闭 ACK 和 DMA 生命周期 | `chromium/driver-patches/0026-g17-bound-reset-counter-disable-and-drain-after-off.patch` 至 `0028-g17-return-failed-counter-disable-without-restarting.patch`；`chromium/driver-overlays/pen_mali_counter.c` | 无完成证据时不得归还仍可能访问的 DMA |
| 导出 fence 的 RCU 生命周期 | `chromium/driver-patches/0029-g17-pin-exported-fences-through-rcu-release.patch`；`chromium/driver-overlays/pen_mali_fence.c`、`pen_mali_fence_release.S` | job 结束不等于 fence 的所有外部引用已消失 |
| context/privileged owner、采样适配器停止、PM 错误传播与 worker join | `chromium/driver-patches/0030-g17-track-contexts-through-job-and-close-retirement.patch` 至 `0033-g17-propagate-fatal-pm-errors-and-join-workers.patch`；`chromium/driver-overlays/pen_mali_privileged.c`、`pen_mali_instrumentation.c`、`pen_mali_pm_drain.c` | 活对象或未知引用仍阻止卸载 |
| devfreq 队列先初始化再发布、独立 profile owner、suspend 账本、init/term/drain 串行 | `chromium/driver-patches/0034-g17-publish-initialized-devfreq-work-and-honor-resume-errors.patch` 至 `0037-g17-serialize-devfreq-init-term-and-fatal-drain.patch`；`chromium/kernel-compat/pen_gpu_devfreq.c`、`pen_gpu_devfreq_release.S` | 不让延迟回调引用已释放的 Mali device/profile |
| reset worker 完整 drain 后才归还它持有的 PM/module 引用 | `chromium/driver-patches/0038-g17-return-reset-references-after-complete-fatal-drain.patch` | drain 不完整时保留，不强制 rmmod |

以下补丁不能混作普通包功能：

- `chromium/driver-patches/0011-g17-use-core-owned-opp-registration.patch`：`g17-managed` 配套重建内核路线，当前普通 stock cohort 不采用。
- `chromium/driver-patches/0039-g17-expose-readonly-reset-retirement-status.patch`：只读诊断状态候选，状态不是卸载授权。
- `chromium/driver-patches/0040-g17-add-one-shot-diagnostic-init-failure.patch`：显式故障注入 cohort，普通浏览器包不应混入。

共享电源 helper 还修正了“客户端已失败”和“供电提供者失败”的混淆：取消操作不再错误污染 OPP/thermal 状态；真实 sensor、QoS、电压及未知 provider 错误仍然保留失败。
对应 `chromium/kernel-compat/pen_gpu_domain.c`、`pen_gpu_opps.c`、`pen_gpu_thermal.c` 和 `tools/CHROMIUM_GPU_THERMAL_CLIENT_FAILURE_STATUS.md`。

补丁编号也不能完整代表当前修复版本：`chromium/driver-overlays/pen_mali_pm.c::pen_mali_pm_power_off_locked()` 另有 retired power-off 修复，
仅在 FAILED、退休、真实断电及 PM/引用条件均满足时执行真实 domain cleanup；不清除失败锁存、不吞 provider 错误。
该实现由当前源码包哈希绑定，证据见 `tools/CHROMIUM_GPU_RETIRED_POWER_OFF_STATUS.md`。
`chromium/kernel-compat/pen_gpu_probe.c`、`pen_gpu_pmu_probe.c`、`pen_gpu_bootstrap.c` 为可选探针材料，不是当前另行加载的三个额外模块。

### 3.4 未应用到设备内核的补丁

`chromium/kernel-patches/` 是另一条需要重建系统内核的源码候选路线：

| 文件 | 内容 |
| --- | --- |
| `chromium/kernel-patches/0001-opp-quarantine-failed-exclusive-regulator-release.patch` | OPP 独占供电失败释放的隔离和检查接口 |
| `chromium/kernel-patches/0002-opp-manage-registration-ownership-before-io.patch` | 在 IO 之前明确 OPP 注册和释放所有权 |
| `chromium/kernel-patches/0003-rockchip-release-opp-initialization-references.patch` | Rockchip OPP 初始化引用回收 |
| `chromium/kernel-patches/0004-rockchip-bound-calibration-snapshots-and-error-lookups.patch` | 校准快照和错误查找边界 |

**当前普通 runtime 不替换设备运行内核，也没有把这些新导出伪装成原厂内核能力。**
详见 `chromium/kernel-patches/README.md`，不能把源码测试通过写成已经在原厂系统生效。

### 3.5 当前普通驱动完整补丁清单

以下 37 项顺序直接核对当前绑定源码包的 `patch_order`。这些是补丁文件路径，不是需要手工加载的模块列表。

```text
chromium/driver-patches/0001-g17-balance-opp-helper-reference.patch
chromium/driver-patches/0002-g17-unwind-platform-power-on-failures.patch
chromium/driver-patches/0003-g17-own-opp-regulator-enables.patch
chromium/driver-patches/0004-g17-unwind-prepared-clock-references.patch
chromium/driver-patches/0005-g17-drain-platform-power-before-detach.patch
chromium/driver-patches/0006-g17-track-runtime-pm-and-drain-suspend-work.patch
chromium/driver-patches/0007-g17-drain-and-unregister-per-device-monitor.patch
chromium/driver-patches/0008-g17-account-platform-regulator-enables.patch
chromium/driver-patches/0009-g17-retain-failed-platform-regulator-returns.patch
chromium/driver-patches/0010-g17-retain-opp-rollback-outside-kbdev.patch
chromium/driver-patches/0012-g17-guard-stock-platform-handoff.patch
chromium/driver-patches/0013-g17-prepare-owned-power-before-platform-register.patch
chromium/driver-patches/0014-g17-hold-nonce-binding-through-owned-teardown.patch
chromium/driver-patches/0015-g17-route-runtime-pm-through-owned-domain.patch
chromium/driver-patches/0016-g17-borrow-only-observer-clock-references.patch
chromium/driver-patches/0017-g17-use-owned-thermal-subscription.patch
chromium/driver-patches/0018-g17-guard-register-access-after-power-failure.patch
chromium/driver-patches/0019-g17-check-job-pm-reference-acquisition.patch
chromium/driver-patches/0020-g17-retire-jobs-only-after-successful-reset.patch
chromium/driver-patches/0021-g17-separate-reset-result-from-retirement-wait.patch
chromium/driver-patches/0022-g17-quiesce-failed-runtime-before-draining.patch
chromium/driver-patches/0023-g17-retire-quiesced-rings-and-wait-for-context-drain.patch
chromium/driver-patches/0024-g17-cancel-live-contexts-and-gate-failed-submission.patch
chromium/driver-patches/0025-g17-balance-context-close-after-fatal-quiescence.patch
chromium/driver-patches/0026-g17-bound-reset-counter-disable-and-drain-after-off.patch
chromium/driver-patches/0027-g17-retain-counter-dma-until-disable-ack.patch
chromium/driver-patches/0028-g17-return-failed-counter-disable-without-restarting.patch
chromium/driver-patches/0029-g17-pin-exported-fences-through-rcu-release.patch
chromium/driver-patches/0030-g17-track-contexts-through-job-and-close-retirement.patch
chromium/driver-patches/0031-g17-own-privileged-context-retirement.patch
chromium/driver-patches/0032-g17-stop-sampling-adaptors-after-fatal-counter-drain.patch
chromium/driver-patches/0033-g17-propagate-fatal-pm-errors-and-join-workers.patch
chromium/driver-patches/0034-g17-publish-initialized-devfreq-work-and-honor-resume-errors.patch
chromium/driver-patches/0035-g17-detach-devfreq-through-independent-profile-owner.patch
chromium/driver-patches/0036-g17-seal-devfreq-work-and-return-owned-suspend.patch
chromium/driver-patches/0037-g17-serialize-devfreq-init-term-and-fatal-drain.patch
chromium/driver-patches/0038-g17-return-reset-references-after-complete-fatal-drain.patch
```

## 4. Mali 用户态与 GBM 兼容

### 4.1 固定用户态来源，提供中性 ABI 包装

当前用户态仍是 Mali-G52 `g13p0`；没有将实验 g24 驱动晋升为普通包默认。

| 文件 | 修复/作用 |
| --- | --- |
| `licenses/mali/source.json` | 固定用户态上游 revision、路径、内容 SHA256 和 notice 哈希 |
| `chromium/gpu/mali-api-wrapper.c` | EGL/GLES/GBM ABI 名称 facade，保留对 libmali 的依赖；不复制厂商 hook 实现 |
| `chromium/gpu/mali-gbm-compat.c` | GBM API 名称差异和 FD 所有权适配 |
| `scripts/stage_gpu_runtime.sh` | GPU stage 构建入口 |
| `scripts/build_gpu_helpers.sh` | helper 构建入口 |
| `chromium/mali_inputs.py` | GPU 输入、来源、兼容组件和指纹检查 |

用户态固定来源信息：

```text
repository: https://github.com/JeffyCN/mirrors
revision: 34f626298b0e8f884545365b66bb47678266e8d7
path: lib/aarch64-linux-gnu/libmali-bifrost-g52-g13p0-dummy-gbm.so
SHA256: 123514cc2e91c52fdb3bf0ac544b0bd2ad2052d359e642ab2e88f5fda2415991
```

### 4.2 GBM API、FD 和分配失败修复

- `gbm_bo_create_with_modifiers2()` 适配到旧驱动提供的 `gbm_bo_create_with_modifiers()`。
- `gbm_bo_get_fd_for_plane()` 适配旧驱动的 `gbm_bo_get_fd_per_plane()`。
- 记录 `gbm_create_device()` 的原始 FD，按 borrowed-FD 语义返回；必要的 fallback FD 由 wrapper 自己持有并在 destroy 时关闭，避免重复查询不断复制 FD。
- Chromium 收到包含多个 modifier 的候选列表、驱动拒绝且列表明确允许 LINEAR 时，单独用 LINEAR 重试；导入验证和最终分配使用同一候选。
- 拒绝非法 plane 数或无效 plane FD。不把不能导入的格式当作成功，也不强制所有 buffer 使用 LINEAR。

旧 modifier API 无法表达的新接口 `flags` 当前被 shim 忽略，因此它是受限 ABI 适配，不是完整的现代 GBM 语义实现。

相关引擎补丁：`chromium/patches/0480-retry-allowed-linear-gbm-allocation.patch`。
上游落点：`ui/gfx/linux/gbm_wrapper.cc`。

回归入口：`chromium/tests/test_gbm_linear_fallback.py`、`test_gbm_link_scope.py`、`test_gpu_stage.py`。

### 4.3 Mali 局部加载与探针

- GPU 子进程使用 `chromium/runtime/gpu-launcher.sh`；脚本核对目标程序和唯一的 `--type=gpu-process`，然后 `exec`。
- 原生 supervisor 分别设置 Weston/GPU 环境，不把 Mali preload 和目录全局传给 Browser、Renderer、Zygote、网络/存储进程。
- 清除外来 preload/driver 搜索覆盖项，限制 GBM/Mesa/GLVND 搜索，避免串用固件里的另一套图形库。
- `chromium/runtime/pen-gpu-probe.c` 检查 EGL、ARM/Mali renderer、真实 shader/readback、GBM/DMA-BUF 及 LINEAR ARGB8888 相关能力；探针成功不等于浏览器/WebGL/实屏已验收。
- 探针子进程和进程组必须真实退出；D-state 或未知成员不能按“等待超时”当作退出，不能紧接着卸载它仍可能使用的驱动。

核心文件：`chromium/runtime/pen-supervisor.cc`、`gpu-launcher.sh`、`pen-gpu-owner.cc`、`pen-gpu-probe.c`，以及 `chromium/platform/pen-gpu-loader.h`。
实际进程 maps 的验收工具为 `chromium/tests/collect_gpu_scope.py`，不能仅凭命令行证明隔离成功。
这里的 scoped 是进程范围隔离，不表示所有 vendor 符号均用 `RTLD_LOCAL`；shim 的 `RTLD_NEXT` 解析仍需要正确的进程内符号关系。

## 5. Poki 黑色/浅蓝色闪烁与 WebGL barrier

### 根因证据

Y02 的 Talking Tom Gold Run 进入真实 3D 渲染后出现 `TRANSLATION_FAULT`、`JOB_READ_FAULT`，但 WebGL context 不一定报告 lost。
仅能看到加载图、进度条或未丢 context 都不能算渲染成功。

对照结果支持旧图形栈的**帧内 GPU 绘制顺序/缓存可见性兼容缺陷**，不能据此断言专有驱动内唯一哪一个函数有错。
“帧尾 flush”未解决，而 draw 后的 GPU memory barrier 能消除该已复现故障。

### 实现范围

| 文件 | 修改 |
| --- | --- |
| `chromium/dependency-patches/angle/series` | 唯一 ANGLE 补丁顺序 |
| `chromium/dependency-patches/angle/0001-webgl-draw-memory-barrier-legacy-mali.patch` | 加入 `webglDrawMemoryBarrier`，覆盖 19 个 native draw 落点 |
| `chromium/tests/test_legacy_mali_barrier.py` | 编译真实 policy/helper/draw 代码，正常和 sanitizer 回归 |
| `chromium/tests/test_webgl_vertex_bindings.mjs` | VAO、索引/顶点偏移、storage replacement、像素和释放 |
| `chromium/tests/test_webgl_resource_streaming.mjs` | UBO、浮点纹理、instanced/普通 draw、资源生命周期 |
| `tools/CHROMIUM_POKI_RENDER_STATUS.md` | 失败对照、实际游戏、DRM 截图及性能边界 |

上游补丁落点为 `<ANGLE>/src/libANGLE/renderer/gl/ContextGL.cpp`、`<ANGLE>/src/libANGLE/renderer/gl/ContextGL.h`、
`<ANGLE>/src/libANGLE/renderer/gl/renderergl_utils.cpp` 和 feature 配置/生成文件。

自动启用条件：Linux、native GLES >= 3.1、barrier 函数可用、匹配 ARM/Mali-G52 和带边界的专有 `g13p0` 版本标记。
只影响 WebGL context；Mesa、CPU、其他 GPU 和较新 Mali 默认不启用。
普通浏览器/compositor context 不跟着每个 draw 加 barrier，MultiDraw 包装层不重复添加。

没有把以下诊断方法作为生产修复：每 draw `glFinish`、CPU readback、每 draw `getError`、shader 改写、屏蔽 draw 或降低刷新率。
回滚使用 ANGLE 原有覆盖项 `--disable-angle-features=webglDrawMemoryBarrier`，不新增普通用户设置。

当前 runtime 的 `libGLESv2.so` SHA256 仍为：

```text
689ae829a2440a56d762aa714b2969ddda78e4d0c4fea8bf495120305b3d3f3e
```

Y02、Y07 的已记录游戏分别观察 56,580 / 50,499 次 draw、零对应 fault、正确实际 3D 场景。
这些是 draw 计数，不是 FPS；本地 30fps 混合负载约 30fps 的回归结果也不能推广成所有 Poki 游戏 30/60fps。

## 6. Fence、damage、DRM 与菜单/滚动完整性

### 6.1 不再把 fence 可读当作 GPU 成功

**原问题：** Linux `sync_file` 在 fence 失败时也可能返回 `POLLIN`。只检查可读会让未成功完成的 buffer 进入读取/提交/释放路径。

**修复：** `chromium/platform/pen-fence.h::pen_fence_state()` 在非阻塞就绪后查询 `SYNC_IOC_FILE_INFO`。
只有成功状态 `1` 允许使用；`0` 继续等待；负状态、无效 FD、POLLERR/HUP/NVAL 和查询错误失败关闭。
EINTR 不做主循环内无限重试，不用 eventfd 假装真实 GPU 成功。

使用者：`chromium/platform/pen-backend.c`、`pen-alpha-gpu.c` 及显式 RGA 实验。
后端出现无法安全继续的呈现错误时保留未知资源，进入受控错误退出；不是静默跳到 CPU，也不是先释放 buffer 再继续绘制。

当前后端还在 GL repaint 前复制所有可能被采样 surface 的已有 acquire FD，最多 64 个；输出 fence 与这些源 fence 均通过才呈现。
等待对象切换不延长原有两秒 deadline，防止轮流等待 fence 变成无界停顿。
对应 `chromium/platform/pen-acquire-fences.h` 和 `tools/CHROMIUM_ACQUIRE_FENCE_STATUS.md`。
这不能验证客户端根本没有提供的源 fence，也不能据此声称默认关闭的旧版显式同步协议已经启用。

相关测试/记录：`chromium/tests/pen-fence-test.c`、`test_cooperative_kms.sh`、`test_alpha_gpu.py`、`tools/CHROMIUM_GPU_FENCE_STATUS.md`。
普通包没有因为共享 helper 被修复而自动启用 alpha reader/RGA 实验。

### 6.2 修正 damage 的消费时机

**原问题：** 旧 `present()` 在 fence 和 atomic 提交后清掉整个 output damage，可能误删准备该帧之后才到达的新 damage，留下旧区域或漏绘。

**修复：** `chromium/platform/pen-backend.c` 在 `repaint()` 准备阶段只消费该次已准备的快照；`present()` 不再修改后来的 compositor damage。
准备失败保留 damage，不持有借来的区域指针跨异步回调。

后续受限区域优化已经进入当前 GPU 路径，不能照抄早期报告“GPU 始终全帧”的历史描述：

- `chromium/runtime/pen-shell.c::committed()` 在尺寸、位置和几何不变时保留客户端 damage；首次映射、移动、resize 等仍强制完整 surface damage。
- `chromium/platform/pen-backend.c::paint_gl_frame()` 仅在 damage 不超过 16 个矩形且面积不超过半屏时，将裁剪后的私有区域交给 GL renderer。
- 首帧、空/不可信区域、较大滚动、碎片过多等退回完整输出；EGL buffer-age/history 的补绘仍由 Weston 管理。
- CPU 路径仍全帧。这不是局部 DRM 像素复制，也没有提前释放 buffer。

测试：`chromium/tests/test_damage_ownership.py`。
后续区域测试为 `chromium/tests/test_gl_damage_handoff.py`、`test_pen_shell.sh`。
证据：`tools/CHROMIUM_DAMAGE_OWNERSHIP_STATUS.md`、`CHROMIUM_NATIVE_REGION_STATUS.md`。
它们不证明所有白块/撕裂只有这一个原因，也未证明重页面获得显著提速。

### 6.3 framebuffer、合作式 plane 与提交

| 文件 | 作用 |
| --- | --- |
| `chromium/platform/pen-kms.c`、`pen-kms.h` | 校验活动 CRTC、空闲 plane、格式/尺寸/属性；只提交和关闭自有 overlay |
| `chromium/platform/pen-backend.c` | GL/CPU frame、渲染 fence、成功提交后的旧 buffer 回收和受控失败 |
| `chromium/platform/pen-acquire-fences.h` | 多个 acquire fence 的检查和等待所有权 |
| `chromium/platform/pen-presentation.h` | 呈现时间来源校验及无效/旧样本处理 |
| `chromium/shared/DMABufCPUAccess.h` | CPU 访问 DMA-BUF 的共享同步封装；不能代替 GPU fence 和扫描生命周期 |

GPU 后端在已完成阻塞 KMS 提交后才归还此前保留的 GBM scanout buffer；失败不能把未知正在使用的对象当作空闲。
不 modeset、不接管 MiniApp primary/cursor；hole 和系统控制中心仍属于框架。
已测设备的浏览器 plane 为 75、框架 primary 为 54，但生产准入不能把测试编号当作所有设备通用常量。
每次提交/禁用会复查 framebuffer、CRTC 和 mode；这不是排他的 DRM lease，不能消除所有外部参与者抢占 plane 的竞态。

回归入口：`chromium/tests/test_backend_acquire_fences.py`、`test_cooperative_kms.sh`、`pen-kms-test.c`。

### 6.4 减少 GPU 合成排队

原生 supervisor 仅给加速 profile 加入 `--double-buffer-compositing`，CPU 和 CPU startup fallback 不接收该参数。
历史实际 trace 验证 pending-swap cap 从 2 降为 1，部分滚动延迟改善；不是降低刷新率或保证所有输入小于 100ms。

文件：`chromium/runtime/pen-supervisor.cc`。
测试：`chromium/tests/test_native_supervisor.py`。
证据：`tools/CHROMIUM_GPU_SWAP_QUEUE_STATUS.md`。

## 7. GPU 视频颜色、MPP 与进程丢失恢复

这些属于与 GPU 合成相交的媒体修复，不应混称为“GPU 本身完成 H.264/H.265 编解码”。

| 问题 | 修复及具体路径 | 范围 |
| --- | --- | --- |
| RTC GPU YUV readback 的 matrix/range 不匹配 | `chromium/patches/0170-pen-rtc-yuv-readback-color.patch`；`chromium/runtime/pen-supervisor.cc` 的 `WebRTCColorAccuracy` 参数 | Pen runtime 使用 BT.601 limited readback，保留 sRGB primaries/transfer，不是对像素做颜色补偿 |
| BT.709 视频被按 BT.601 导入 RGB，颜色偏差 | `chromium/patches/0420-honor-pen-dmabuf-color-matrix.patch`；上游 `ui/ozone/common/native_pixmap_egl_binding.cc` | Pen embedder/Linux/Wayland 的 GPU 视频导入；不全局改变其他 Chromium 目标 |
| MPP 旧上下文断开后普通媒体无法恢复 | `chromium/patches/0490-recover-pen-mpp-context-disconnect.patch`；`chromium/embedder/pen_mpp_video_decoder.cc` | 运行中、非 suspended/非 streaming 的匹配媒体，走 suspend/resume，并设 30 秒冷却；不是直播/MSE/RTC 通用恢复，也不是任意网络失败自动 reload |
| WebRTC 解码仍引用已经失效的 GPU factory/context | `chromium/patches/0500-recover-pen-rtc-mpp-gpu-loss.patch` | 已真实输出 SharedImage 的 MPP RTC decoder；跨正确线程重取 factory，epoch 隔离、请求关键帧，5 秒期限/30 秒冷却 |
| WebRTC 编码的 GPU/context 丢失 | `chromium/patches/0510-recover-pen-rtc-mpp-encoder-gpu-loss.patch` | 已有实际 PenMppVideoEncoder 输出、I420 共享内存输入、Mojo disconnect 的窄路径；保留旧 mapping 生命周期，等待时丢帧而非无界扩队列 |

媒体记录：`tools/CHROMIUM_VIDEO_COLOR_STATUS.md`、`CHROMIUM_RTC_COLOR_STATUS.md`、`CHROMIUM_GPU_RTC_RECOVERY_STATUS.md`、`CHROMIUM_STOCK_GPU_MEDIA_STATUS.md`。
主要测试：`chromium/tests/test_rtc_mpp_recovery.py`、`test_rtc_mpp_encoder_recovery.py`、`test_native_stock_gpu_loss.py`。
这些受限恢复不等于 GPU hang、内核 hard fault 或无限重试恢复；也不代表当前 `mpp_hevc=false` 的包启用了 H.265。

## 8. 启动回退、GPU 设置与退出后的发热

### 启动和用户设置

- `chromium/build_miniapp.py`：GPU 开发包默认 `auto`，CPU clean 包默认 `off`，显式参数保持原值。
- `chromium/embedder/pen_window_menus.cc`：GPU 偏好保存到全局状态并镜像 `gpu-mode`；通过退出码 `73` 受控重启。
- `chromium/runtime/pen-supervisor.cc`：区分 `gpu`、`cpu-off`、`cpu-fallback`、`cpu-unavailable`；只有满足既有启动条件时允许一次 CPU fallback。
- GPU 已完成呈现后，不因单帧慢、页面卡顿或主观白屏自动切换 CPU。
- `chromium/embedder/pen_renderer_status.h`、`pen_renderer_evidence.cc` 和 `src/utils/browser-lifecycle.js`：实际渲染器观察与开关偏好分开，校验 session/generation/presentation epoch，不把 PID 存在当作 GPU ready。

### 退出与进程组回收

退出后发热不能只看窗口是否关闭。修复覆盖 GPU probe、Browser、GPU 子进程、Weston、模块 owner 及异步回调的生命周期。
`chromium/runtime/pen-supervisor.cc` 与 `pen-gpu-owner.cc` 修正进程组扫描：已退出的无关任务不再污染空组结论，真正不确定/错误的成员仍阻止资源释放。
不强制卸载仍有活引用的模块，不将 D-state、超时或未知状态伪装成返回成功。

相关文件和记录：

- `chromium/runtime/pen-gpu-owner-state.h`：所有权状态、probe/stop 和保留策略。
- `chromium/tests/test_gpu_probe_ownership.py`、`test_gpu_owner_probe.py`：探针退出与子进程所有权。
- `chromium/tests/test_supervisor_finish.py`、`test_native_gpu_owner.py`、`test_gpu_owner_removal_io.py`：正常/异常退出、IO 错误和卸载边界。
- `tools/CHROMIUM_GPU_PROCESS_GROUP_STATUS.md`：真实缺陷、保留失败记录及修复后的机型验收。
- `tools/CHROMIUM_STOCK_GPU_LIFECYCLE_STATUS.md`：停止中重新进入、显示关闭和延迟启动竞态。

## 9. 明确未默认启用或未完成的项目

| 项目 | 源码/记录位置 | 当前边界 |
| --- | --- | --- |
| 旧版 Wayland 显式 sync-file 协议 | `chromium/patches/0260-pen-wayland-sync-file.patch`；`tools/CHROMIUM_SYNC_FILE_STATUS.md` | 需要显式 `--pen-wayland-sync-file`/专门组装；当前 manifest 为 false。它不同于普通包已经使用的 `pen-fence.h` 成功状态检查 |
| RGA output/直接复制路线 | `chromium/platform/pen-backend.c` 的 `PEN_RGA_OUTPUT_TRIAL` 分支；`tools/CHROMIUM_SOURCE_SYNC_STATUS.md`、`CHROMIUM_GBM_COPY_STATUS.md` | 组件和试验不等于当前输出路径；当前 `rga_output=null` |
| alpha/visibility GPU worker | `chromium/platform/pen-alpha-gpu.c`；`tools/CHROMIUM_GPU_ALPHA_STATUS.md` | 非普通默认路线；不能套用它的性能到当前包 |
| 调整 tile raster、frame-clock 等实验 | 对应构建 manifest 和专项记录 | 当前未声明启用；不能仅凭源码存在声称已生效 |
| 新版 Mali g24 | `tools/CHROMIUM_POKI_RENDER_STATUS.md` | 探针/浏览器仍有 context loss/fault，未晋升 |
| 0011 managed、0039/0040 故障诊断 cohort | `chromium/driver-patches/` 对应文件 | 不与普通 g17-reset-refs 驱动混装 |
| OPP/Rockchip 系统内核修复 | `chromium/kernel-patches/` | 源码候选，未刷入设备 |
| 任意 5.10.160 内核或任意 Mali 芯片通用 KO | `chromium/runtime/pen-gpu-stock-profile.h` | 不支持按版本号泛化，不使用 force/vermagic/CRC 绕过 |

## 10. 实测范围与未覆盖事项

下表是分批、具体产物的证据索引，不是所有测试均由最新 AMR 重新跑过。

| 日期/设备 | 已记录结果 | 不能推出的结论 | 记录 |
| --- | --- | --- | --- |
| 2026-10-30 Orange、Y02 | 原厂匹配 KO 冷启动、实际 scoped Mali/WebGL、四方向、休眠/Home、GPU 子进程恢复、部分 retained-context PM/normal reset | 不是任意 kernel ABI、所有硬 fault 或所有媒体的恢复证明 | `tools/CHROMIUM_NORMAL_GPU_REQUALIFICATION_STATUS.md`、`CHROMIUM_STOCK_GPU_LOAD_STATUS.md` |
| 2026-10-30 Orange、Y02 | 各 900 秒本地 WebGL 负载；完成 KMS 约 29.7-30.0fps；核心进程身份稳定，记录范围内无 FD/命名 DMA 描述符增长 | 不是全系统所有内核分配零泄漏，也不是所有游戏 30/60fps | `tools/CHROMIUM_STOCK_GPU_LOAD_STATUS.md` |
| 2026-10-30 Orange、Y02 | 各 12 次可信 evdev 短滑动，停止后像素/四方向和退出返回通过 | 不是光学 input-to-photon 或每条扫描线绝对无撕裂 | 同上 |
| 2026-10-30 Y02、Y07 | Talking Tom Gold Run 的黑色/浅蓝色闪烁对照和修复后真实 3D 场景；WebGL 顶点和 streaming fixture | 不包括 Orange 同游戏、所有游戏、长时间热/功耗验收 | `tools/CHROMIUM_POKI_RENDER_STATUS.md` |
| 2026-11-01 Y07、Y02 | 最新 AMR 真实点击启动按钮，首帧观察 2.232s / 3.336s；GPU profile、活动 overlay；Home orderly 退出，进程/模块/plane 返回 | 仅本次启动修复 smoke，不是重新跑完 GPU/游戏/键盘全部矩阵 | `tools/CHROMIUM_KEYBOARD_SUBMIT_STATUS.md` |

11 月 1 日的本地证据目录：

```text
/srv/wpe-build/chromium-pen/acceptance/launcher-engine-y07-20261101
/srv/wpe-build/chromium-pen/acceptance/launcher-engine-y02-20261101-e
```

对应采集器为 `chromium/tests/installed_launcher_smoke.py`。
Y02 安装器会重写 native 库 SONAME/RUNPATH；`chromium/tests/installed_jsapi_binding.py` 对比实际 ELF 代码、数据、重定位、符号与限定的 loader 元数据变化，而不是忽略哈希差异。
源码回归、构建成功、探针通过、浏览器首帧、实际游戏、持续运行、物理撕裂和公开发布是不同层次，必须分别记录。

仍需持续验证：重型网页快速反向滑动、不同 WebGL 引擎、transform feedback/context loss、长时间发热、更多固件/SKU、全部媒体异常恢复。
已有 shader/link、队列和输入尾延迟调查不代表所有卡顿已根治。

## 11. 对应源码、许可与公开交付边界

### 用户态

- `licenses/mali/END_USER_LICENCE_AGREEMENT.txt`、`upstream-copyright`：保留的原始许可文本。
- `licenses/mali/source.json`：固定来源和 notice 校验值。
- `chromium/mali_inputs.py`、`chromium/verify_runtime.py`：校验条件分发材料和实际载荷。
- `THIRD_PARTY_LICENSES.md`：项目与第三方材料的整体索引。

当前用户态标记是 `conditional-redistribution`，不是开源 Mali 实现，也不是无条件公开发行许可。
本文不替代许可条款或对整包作法律批准。

### 内核驱动

- `chromium/driver-patches/`：对固定 Mali 源码的补丁。
- `chromium/driver-overlays/`：自维护的资源、context、counter、fence、PM 等首选源码。
- `chromium/kernel-compat/`：GPL helper 首选源码。
- `chromium/driver-module/Kbuild`：模块构建定义。
- `chromium/scripts/compile_g17_candidate.py`、`link_g17_stock_module.py`：编译、核对和链接控制器。
- `chromium/scripts/export_g17_stock_source.py`：校验并导出匹配源码，不将固件 dump/日志/KO 塞进源码包。
- `chromium/source-delivery/G17_STOCK_SOURCE.md`：独立源码包验证和重建步骤。
- `chromium/driver-patches/LICENSES/`：配套许可材料；上游文件自身 notices 不被项目许可证覆盖。

当前 runtime 绑定的源码 manifest SHA256：

```text
ed7490d1ec047da89258fbefe42e0bcfdc84774e2b91056a967fd077cf129b7c
```

源码归档 SHA256：

```text
1b089e57ffa96d6b5064dbdc0aecdeb6e847540ec448f356c85fb5bc4d8df2ae
```

“仓库已有补丁”“本地能重建”“对应源码已经公开送达接收者”“整包许可/安全门禁通过”不是同一件事。
当前 manifest 的公开发行和全部硬件故障验收标志仍为 false，不能因有源码 patch 就修改旧 manifest 冒充批准。

## 12. 维护、复查与安全回滚

### 源码/组件回归入口

从仓库根运行，使用准备好的 Node/Python/SDK 环境：

```sh
npm test
python3 chromium/tests/test_legacy_mali_barrier.py
python3 chromium/tests/test_gbm_linear_fallback.py
python3 chromium/tests/test_damage_ownership.py
bash chromium/tests/test_cooperative_kms.sh
python3 chromium/tests/test_native_gpu_owner.py
python3 chromium/tests/test_supervisor_finish.py
```

依赖真实内核源码、封存候选或硬件的测试应按各脚本参数显式提供输入；跳过不能算通过。
本说明文档生成时没有重新执行整套构建/硬件矩阵。

### 只读核对当前 manifest

```sh
python3 - <<'PY'
import json
from pathlib import Path
root = Path('/srv/wpe-build/chromium-pen/runtimes/pen-m150-8d7bad0fc385-4ddbbbdaf574ee93')
m = json.loads((root / 'runtime-manifest.json').read_text())
for key in ('engine', 'gpu_kernel_policy', 'gpu_library_scope', 'wayland_sync_file',
            'rga_output', 'tile_raster_trial', 'distribution_variant'):
    print(key, m.get(key))
print('modules', m['stock_gpu_inputs']['modules'])
print('source_delivery', m['stock_gpu_inputs']['source_delivery'])
PY
```

`npm run verify:runtime -- /absolute/runtime` 用于实际 runtime 校验；路径与摘要必须来自该产物，不能从历史记录手填。

### 设备检查原则

- 先按 `tools/ADB_DEVICE_MATRIX.md` 明确 serial、AArch64、固件、显示和触摸配置。
- 使用 `adb -s <serial>`，安装/启动前通过 `chromium/package_launch.py` 的当前源码内容绑定门禁。
- 不覆盖原有其他浏览器包，不清用户标签、Cookie 或 Profile；安装 a/b 槽位要动态查证。
- GPU 问题需要核对实际进程 maps、session/generation、GPU profile、DRM plane、内核 fault 和对应产物哈希，不能只看设置开关。
- 回滚优先使用封存且匹配来源的安装包，或通过现有 GPU 设置切换后受控重启；诊断参数不能伪装成普通包默认。
- 不手工强制卸载正在被引用的模块，不修改系统内核/boot，不用清数据、降刷新率或强制 glFinish 掩盖兼容问题。

本文件只新增文档和索引，不改变 GPU、媒体、触摸、内存或渲染策略。
