# Chromium ARM64 试编记录

## 当前状态

后续设备更新（2026-10-08）：已独立部署并完成首轮短测，未替换 WPE。
见[设备对照与存储处理](CHROMIUM_DEVICE_COMPARISON_20261008.md)。下述内容是
此前试编结束时的记录，不代表后续设备测试状态。

截至 2026-10-08，Linux ARM64 `content_shell` 已编译、链接并完成离线 ELF 检查。
不替换 WPE、不构建或安装新的 MiniApp，也不修改设备 Profile、Cookie 或 GPU 模块。

- 固定版本依赖及 148 个实际 Git HEAD 核对通过。
- 递归依赖 sync、hooks 通过；最终 GN 生成 31,693 个目标。
- 最后一轮 Ninja 完成 `39713/39713 LINK ./content_shell`，退出码 `0`。
- 原始程序和独立 strip 副本均为 AArch64 PIE；10 个自编译 ELF 的架构和 ABI 上限检查通过。
- 原始产物保留在输出目录，SDK 及资源未覆盖 WPE。
- 尚未运行或安装到设备；没有网页流畅度、GPU、MPP 或 DRM/hole 验收结论。

## 产物与验证

| 产物 | 大小 / SHA256 |
| --- | --- |
| `out/dictpen-arm64/content_shell` | `490279656` bytes，约 `468 MiB` |
| 原始 SHA256 | `b5210967f0aedf9974cd2459240c1a9a528a4621c155888a7bcefde53e01ca1a` |
| `/srv/wpe-build/chromium-build/artifacts/content_shell-arm64.stripped` | `301009688` bytes，约 `287 MiB` |
| strip SHA256 | `ab31af1a726e90bc0586464a03a6f5cec6f0aa4eb525ced8ae9326f387a6addc` |

`artifacts/build-manifest.json` 由 `verify_build.py` 生成，记录实际源码、工具链、
参数、依赖清单和 ELF/资源 SHA256。strip 副本保留相同的 DT_NEEDED 和版本要求。
`content_shell.pak`、`icudtl.dat`、`snapshot_blob.bin` 等仍在原始输出目录，
strip 文件本身不是完整安装包。

主程序非弱 GLIBC 要求为 `2.17`，另有弱 `2.18/2.25` 引用，没有 GLIBCXX 依赖。
自编译 ELF 均未超出 `GLIBC_2.36 / GLIBCXX_3.4.29 / CXXABI_1.3.13` 上限。
SwiftShader 对 `libgcc_s.so.1` 的 `GLIBC_2.0` 名称是该库的符号命名空间，
不是对 ARM64 `libc.so.6` 的 GLIBC 2.0 要求。

自编译产物和目标 SDK 链接桩的 DT_NEEDED 图共解析 59 个 ELF，未解析名称为 0。
**这不是设备运行库闭包验证**。Chromium sysroot 创建脚本会移除部分 `.so` 的代码段，
只能用于链接，不能复制上机；真实 GLib/GIO/GObject、NSS/NSPR、ATK/AT-SPI、
D-Bus、GBM、xkbcommon、udev、ALSA、glibc/libgcc 等运行库仍需独立打包和验证。
SDK 桩的版本符号打印可能报 section/relocation 警告，已保留诊断记录，不修改桩冒充运行库。
文件体积也不是运行时 RSS；目前没有与 WPE 的设备性能对照。

## 路径与版本

| 项目 | 值 |
| --- | --- |
| 主源码 | `/srv/wpe-build/research/chromium/chromium-150` |
| gclient 工作区 | `/srv/wpe-build/research/chromium`，`src` 指向主源码 |
| Chromium | `150.0.7871.256` |
| 源码提交 | `d3091a1912a6669eb7bf4afac17352c9c314b04d` |
| 构建 depot_tools | `f4fadaf6a5ba1bced9d3d9021060667b563bf583`，来自 DEPS |
| Clang | `llvmorg-23-init-10931-g20b6ec66-11` |
| GN | `3357c4f51b1a9e676378c695dd9c7e9911c35ee6` |
| SDK | Chromium 固定版本的 Bullseye ARM64/amd64 sysroot、Rust 和 libc++ |
| 环境与构建入口 | `/srv/wpe-build/chromium-build` |
| 输出 | `chromium-150/out/dictpen-arm64` |
| 日志和阶段状态 | `/srv/wpe-build/chromium-build/logs` |

缓存、下载和输出均放在 `/srv/wpe-build`，不使用快满的 `/home` 分区。
原 WPE SDK、runtime 和 Git 分支保持不变。

## 本轮配置边界

- ARM64 Linux，Ozone Wayland/headless；不伪装 ChromeOS，不删除 DRM 平台断言。
- 静态 release 构建，关闭调试符号、LTO、PGO、remoteexec 和 Siso。
- 关闭 `use_v8_context_snapshot`，避免 Linux 交叉构建再次编译宿主 Blink。
  这是预生成上下文的启动优化；普通 V8 snapshot、JavaScript/JIT 和媒体保留。
  正式性能包需单独评估恢复此优化，不能混淆启动成本与滚动性能。
- 默认 6 个编译任务、1 个链接任务，构建保留至少 20 GiB 磁盘余量。
- 本轮在监测到构建 RSS 约 1.8 GiB、主机可用内存约 16 GiB 后，用
  `JOBS=10` 临时续编；未修改默认并发或系统内存策略。
- 保留音视频、WebRTC 和 WebGL 默认能力，不应用 Rockchip 硬解补丁。
- Linux GRIT 要求 Views，故保留 Views；关闭 GTK、Qt5 和 Qt6 集成。
- 这是构建链试验，不是最终精简 embedder，不能作为性能对照产物。
- Wayland/headless 不等于 DRM + MiniApp hole；后者尚需独立平台适配。

## 准备阶段经验

1. 不并行扩展 sparse checkout 与同步依赖。Git 可能删除范围外的忽略文件，
   导致正在写入的工具包消失。先补全源码，再 sync，再 runhooks。
2. 不仅看 `gclient sync` 退出码或清单中的声明版本。本次发现四个中断后留下的
   空子仓库；`audit_deps.py` 检查实际 HEAD，构建入口已强制调用。
3. 修复空递归子仓库后重新 sync 和 runhooks，否则会漏掉其 DEPS 和部署步骤。
   本次具体表现为缺少 esbuild，以及 Rollup 的 Linux 原生模块。
4. 使用源码 DEPS 锁定的 depot_tools。最新工具的 Python Artifact Registry 下载
   多次超时；配套版本的 vpython/CIPD 环境安装成功。没有修改系统 Python。
5. 不按 Rollup 的通用报错删除 lockfile 或执行无版本 npm install；使用
   `scripts/deps/sync_rollup_libs.py` 部署已锁定的 `4.60.4` 平台库。
6. GN 会解析部分测试构建定义，即使目标只有 content_shell。保留 Chrome 测试
   源码和 DevTools 测试代码，只排除大的 Blink 网页测试数据、DevTools goldens；
   实际规则见 `source-patterns.txt`、`devtools-patterns.txt`。
7. DevTools 可从官方 GitHub 镜像按相同提交取 blob；本次未修改 upstream remote，
   未更换提交。大批对象请求需要合理超时，不能反复取消后重新全量下载。
8. ResultDB 的 `generate_location_tags=false` 只关闭 CI 元数据生成，不关闭浏览器功能。

## 续编

```sh
source /srv/wpe-build/chromium-build/env.sh
cd /srv/wpe-build/research/chromium
gclient sync --no-history --nohooks --noprehooks --jobs 6
gclient runhooks
python3 /srv/wpe-build/chromium-build/audit_deps.py
bash /srv/wpe-build/chromium-build/build_content.sh
```

先确认没有另一份 Ninja 正在使用相同输出目录。不要删除输出目录，已有对象可以
增量复用。`logs/*.json` 表示阶段状态；日志保留历史失败和带时间戳的新阶段，
不要把旧报错误认为当前失败。

## 完成后的验收

离线 ELF、ABI、SDK 名称解析、资源和 SHA256 已检查。下一步需要真实运行库、
独立显示原型、sandbox 和设备验收。没有设备出屏、输入、媒体及资源占用证据前，不宣称
比 WPE 更快或抖音可以流畅运行；不直接覆盖现有 WPE 包。
