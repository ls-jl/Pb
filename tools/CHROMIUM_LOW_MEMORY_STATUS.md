# Chromium 低内存优化续作记录

## 边界与基线

- 当前基线 `d303f6f`；引擎 revision 仍为 `d3091a1912a6669eb7bf4afac17352c9c314b04d`。
- WPE、用户数据、显示/媒体协议不变。源码与产物仅在本机 `/srv/wpe-build`。
- 无沙箱仅用于明确授权的私有开发；`auto` 在 manifest 未验收时回到 baseline。
- 旧私有 runtime `m150-a4eb94769368` 保留；原始未 strip 二进制备份在
  `/srv/wpe-build/chromium-pen/rollback/d303f6f/content_shell.unstripped`。

## 已实施与验证（2026-10-09）

- `0110-pen-memory-policy.patch`：策略解析、真实物理内存与 manifest 验收门禁，
  在 Browser 启动时解析，Renderer 启动前传递 resolved policy。
- `0120-pen-idle-source-parking.patch`：10s 首次等待、2s 老化、原生忙闲门控、
  每 Renderer 单任务，critical 不绕过预算，前台不新增落盘。
- 核心策略从交付补丁提取，真实生产头文件通过 ASan/UBSan；没有复制模型。
- 增加独立 `pen_memory_unittests` target，避免编译全套 Blink 测试。
  ARM64 设备已运行 159 项测试并通过；有 3 项上游 disabled，death tests
  在该平台不支持，不计为已覆盖。新增 9 项覆盖三压缩算法、锁、恢复、渲染暂停。
- 首份私有实验包：`/srv/wpe-build/chromium-pen/runtimes/m150-afff21ff8354`，
  设备目录 `/userdisk/chromium-memory-afff21ff8354`。82 ELF/ABI/闭包校验通过。
  strip 后 Content SHA256：`23794709e770639f55695b7e000d69c2b5ac3dd3fe517a974ed995a48bc90c36`。
- 40MiB 源码压力 smoke：baseline 活动 PSS 中位数 324.7MiB，balanced 281.8MiB，
  两者 SwapPss=0，源代码重新读取/执行正确。这只是 smoke，不是完整验收。
- 对照脚本增加 source workload、策略/编译配置参数及 cold/warm Profile 配对。
  warm 指复制本次已退出的测试 Profile；不触碰用户数据、不清 OS page cache。

## 单机验收结果与当前默认值

- 三轮 cold/warm baseline 已完成：
  `/srv/wpe-build/chromium-pen/logs/parking-source-baseline-3x-20261009`。
- 三轮 cold/warm balanced 已完成：
  `/srv/wpe-build/chromium-pen/logs/parking-source-balanced-3x-20261009`。
- 跨 iframe 的渲染活动汇总已构建并实测：通过现有 WebCache Mojo 增加渲染忙/闲边沿
  报告，一进程一个 receiver，按进程销毁移除旧 receiver，不逐帧发送 IPC。
  此增强已导出到 0120。OOPIF 原生 MemoryInfra dump：动画活跃时另一进程
  40MiB 源码未压缩，停止后未压缩部分降到 6MiB，重新读取/执行正确。
  该 trace 独立于性能采样，不能拿其 CPU/FPS 作性能门槛。
- 源码压力页三轮冷 Profile：325.9 -> 282.4MiB；暖 Profile：324.7 -> 282.2MiB，
  稳定 PSS 下降约 13%，所有样本 SwapPss=0、源码恢复正确。不是抖音实测降幅。
  滚动、编译/WebGL 分项回归已完成；真实重页未证明通用收益。
- 当前实验 manifest 始终 `accepted=false`。没有选择或发布优化默认值。
- 已完成 `0130` 编译预算接口与 `0140` 系统压力实现及 ARM64 构建，并分批提交。
  `baseline` 强制上游 4/2；显式 balanced 可 A/B 2/1、1/1，Renderer 实际参数会核对。
  压力 evaluator 由现有 monitor 所有，最多一次采样在途、忽略过期回复，恢复缺样
  不算连续安全时间；4 项原生压力集成测试和生产状态机 ASan/UBSan 已通过。
- 发现设备无输入后降到 408MHz，而 WPE 有 `hal-screen keep`；Chromium 试验壳原先缺失。
  已补 session/PID-birth 所有权 keeper，不写 cpufreq。保持唤醒后恢复 1416MHz，
  baseline 滚动 CPU 72.5%、约 30 更新/s，与原基线一致；低频矩阵不晋升。
- 有效矩阵：`/srv/wpe-build/chromium-pen/logs/compiler-matrix-awake-20261009`，
  四配置 × 三负载 × 三次已完成，使用 `--analyze-only` 核对频率与门槛。
  编译峰值差异不足 3%，保留上游 4/2。第一轮低频矩阵不作为晋升依据。
- 新实验包按引擎 hash 与 launcher hash 共同命名，保留旧目录，避免同引擎下 helper
  更新被误复用。完整压力+keeper包：`m150-b945ed249b3b-faed67ea`，已部署到独立
  `/userdisk/chromium-memory-b945ed249b3b-faed67ea` 并完成有限时长测试。
- 压力版 GPU 滚动/WebGL 约 30 更新/s，P95 34.4/34.2ms；CPU baseline 与
  balanced/on 均约 30 更新/s、P95 34.8ms。PSS 未明显增长，正常状态不误报压力。
- 抖音各三次只读首页测试有两次无效样本（保护性停止、CDP 超时），其余样本没有
  稳定 10% 收益。manifest 保持 `accepted=false`，auto 仍 baseline，不宣告目标完成。
- 本地 WebRTC 环回三次通过 DataChannel 与合成远端视频；H.264 三次确认实际
  V4L2/RKMPP 解码并出帧。没有调用摄像头/麦克风或消耗云游戏时长。
- 最终 npm test、15 项补丁重放、82 ELF/ABI/闭包检查通过；设备 MiniApp 身份恢复，
  无浏览器、keeper、转发、本次模块残留，WPE 哈希未变。
- 批次提交：`2deaa21` 源码压缩、`d0cdb76` session 电源保活、`dc4ae4a` 编译实验、
  `d6c827a` 压力治理。详细数据和验收限制见 `CHROMIUM_LOW_MEMORY_RESULTS_20261009.md`。

## 后续顺序

1. 保留显式 balanced 实验入口与 baseline 回滚，不把未达标配置加入 auto。
2. 第二 SKU、真实 Poki、原生输入到物理呈现延迟、外部媒体与长时压力仍待验收。
3. 若继续调优，先归因持续渲染页面的活对象/缓存和源码门控，不能绕过活动保护、
   关闭 JIT/隔离或增加 swap。新的策略需要独立三次 A/B 后才重新考虑晋升。
4. 下一产品批次仍为最小生产 Content embedder、合作式 MiniApp 输出、Views/IME/数据
   及官方 MPP；本批不提前移除 WPE，也不把诊断 runtime 当作正式包。

## 构建注意

- `CHROMIUM_NATIVE_TESTS=1 bash scripts/build_chromium_pen.sh` 同时构建 Content 与聚焦测试。
- `export_patch.py --refresh-last` 只能刷新最后一项，使用独立 Git index，旧补丁不重写。
- 收窄接口后，两个已恢复上游原样的宽引用头经 `git diff --exit-code` 逐字节检查，
  才恢复到基线源码时间戳，以免 Ninja 把内容相同的头误判为 5700 项重建。
  有意修改的文件没有跳过编译；构建输入由补丁哈希重放校验。
- 测试期间仅一个浏览器会话；完成后核对 MiniApp 原 PID/启动身份、子进程、
  本次 Mali 模块、MPP 描述文件和 ADB forward 均恢复/清理。不消耗云游戏时长。
