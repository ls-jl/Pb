# Chromium 低内存实验结果

## 验证边界

当前为 X7-794 单台 ARM64、Mali 私有诊断 runtime。WPE、用户数据和显示/媒体协议
未修改。所有 memory-policy manifest 仍 `accepted=false`，auto 默认 baseline。
本文件区分生产实现测试、受控负载与真实网页；不把其中一种替代其它验收。

## 源码压缩

使用 20 个 2MiB classic script 的确定性源码压力页。每组 cold/warm Profile
各三次；warm 是本次已退出测试 Profile 的复制，不清 OS page cache，不做强制 GC。
源码读取/重新执行在采样后进行，避免其重新解压污染稳态数据。

| Profile | baseline 活动 PSS 中位数 | balanced 活动 PSS 中位数 | 降幅 |
| --- | ---: | ---: | ---: |
| Cold | 325.9MiB | 282.4MiB | 13.3% |
| Warm | 324.7MiB | 282.2MiB | 13.1% |

所有样本 SwapPss=0、源码恢复正确。加载峰值没有相同幅度的下降；不能把这个
结果宣传成抖音或所有网页降低 13%。原始报告在：

- `/srv/wpe-build/chromium-pen/logs/parking-source-baseline-3x-20261009`
- `/srv/wpe-build/chromium-pen/logs/parking-source-balanced-3x-20261009`

跨站 OOPIF 单独使用 capped MemoryInfra dump 验证：主 frame 动画活跃时，另一
Renderer 中 40MiB 源码保持未压缩；停止后未压缩部分降至 6MiB，随后源码恢复正确。
原生 iframe target 已确认。该诊断有 trace 开销，不纳入性能门槛。

## 生产实现测试

- 从 patch series 重建实际生产策略头，执行 ASan/UBSan，不复制模拟实现。
- ARM64 聚焦 Blink 测试 159 项通过，含三算法的 9 项新增 parking 测试；3 项
  上游 disabled，平台不支持的 death checks 不计作已覆盖。
- ARM64 压力 evaluator 4 项测试通过：迟滞与不重复 critical、缺样/过期回复、
  单次 worker 与析构后回复、移除自己 vote 不影响其它来源。
- keeper 验证 PID birth、父进程退出/zombie、无孤儿循环；WebGL 像素检查在
  测量结束后重画再读取，避免把默认 drawing buffer 清空误报为黑屏。

## 电源条件与无效样本

发现试验壳未保持设备活跃，长时间无输入后 CPU 降到 userspace governor 的
408MHz。stock `hal-screen on/keep` 恢复 1416MHz；未写 cpufreq、未锁频或超频。
修复后 baseline 滚动回到约 30 更新/s、P95 34.4ms、单核 CPU 72.5%。

`compiler-matrix-20261009` 因低频中止，不晋升配置。有效重测为
`compiler-matrix-awake-20261009`，每次记录频率。大型初版编译负载在部分样本中
长时间停留解释器阶段，亦不作为低帧率换内存的收益；当前固定负载确保正常 JIT
升阶，V8 参数从真实 Renderer 进程标题提取，兼容 Zygote 展开格式。

## 编译并发与普通负载

36 次保持唤醒的三负载/三次矩阵已经完成，实际 Renderer 参数与频率均已核对。

| 配置 | 编译负载采样峰值 PSS 中位数 | 页面更新/秒 | P95 |
| --- | ---: | ---: | ---: |
| baseline 4/2 | 289.9MiB | 30.046 | 34.3ms |
| balanced 4/2 | 289.6MiB | 30.038 | 34.3ms |
| balanced 2/1 | 288.7MiB | 30.045 | 34.2ms |
| balanced 1/1 | 287.9MiB | 30.046 | 34.2ms |

降低并发的内存差异小于 3%，速度差异不显著，因此保留 4/2，未把低线程数直接
设为默认。三组均通过当前单 SKU 的 FPS、P95、脚本 ready 延迟、内存门槛；
ready 只是受控回调代理，不代表尚未迁移的原生触摸。源码页收益不来自关闭 JIT。
选择报告：`/srv/wpe-build/chromium-pen/logs/compiler-matrix-awake-20261009/selection.json`。

完整压力版的 GPU 滚动三次约 30.038 更新/s、P95 34.4ms，WebGL 三次约 30.044
更新/s、P95 34.2ms。CPU fallback 三次 baseline 与 balanced/on 均约 30.029
更新/s、P95 34.8ms；PSS 约 234MiB，没有新增 SwapPss。正常内存下 sampler
每 2s 读取，日志压力级别 0、notifications=0，未无故 GC。

## 真实抖音与晋升结论

每配置三次新建 Profile，只打开首页、不点视频，采样最多 100s，不收集响应正文。
baseline 第二次因 MemAvailable 低于 80MiB 保护性停止；balanced 第二次 CDP
超时。这两次不是有效稳态样本，不得使用退出后的低内存作为优化收益。

| 有效样本 | 峰值 PSS | 同时刻 PSS+SwapPss 峰值 | 末尾六次 PSS 中位数 | 末尾六次 SwapPss 中位数 |
| --- | ---: | ---: | ---: | ---: |
| baseline 1 | 594.3MiB | 716.2MiB | 410.0MiB | 144.0MiB |
| baseline 3 | 607.2MiB | 763.2MiB | 513.1MiB | 129.7MiB |
| balanced 1 | 595.1MiB | 725.3MiB | 443.0MiB | 113.5MiB |
| balanced 3 | 607.3MiB | 715.3MiB | 492.2MiB | 129.1MiB |

实时网页响应有变化，有效样本不足三次且没有稳定的 10% 收益。不得把两个独立
峰值相加，也不能只看换出后的 PSS。balanced 的原生压力日志确认进入 warning，
达到恢复条件后返回 normal，未重复触发 critical；主页面持续渲染时仍保护源码，
没有为追求数字绕过动画/视频门控。原始目录为 `lowmem-douyin-*-3x-20261009`。

**不晋升 balanced**：所有 manifest 保持 `accepted=false`，`auto` 继续 baseline。
显式 balanced 仅用于实验；编译并发选择保持 4/2。需要后续在可比重页中证明
收益，不能因源码压力页的 13% 结果宣告通用内存目标完成。

## 媒体回归

- 合成 WebRTC 环回三次：双方 connected，8 条 DataChannel 消息全部收到并回传，
  15s 内远端视频 229/229/230 帧。仅使用自绘 canvas，不请求设备或屏幕采集。
  这不是外部 ICE、远端音频、MPP WebRTC 或云游戏平台验收。
- 本地 H.264 三次：1280x720，15s 内 video frame callback 为 313/300/322，
  无 video.error；CDP 显示 `V4L2VideoDecoder` 和 platform decoder=true，日志
  确认 RKMPP 初始化和实际解码。PSS 约 332.5MiB，SwapPss=0。
- 样片仅 4s，循环 seek/flush 有暂停；本测试证明实际持续出帧和基本回归，不宣称
  无间断 30fps。当前私有包仍使用待替换的争议插件，不能进入公开交付。
- 报告目录分别为 `pressure-webrtc-20261009`、`pressure-local-h264-20261009`。

## 清理与剩余验收

最终 `npm test` 全部通过，交付补丁 15 项重放、82 ELF 的 ABI/依赖闭包及 manifest
检查通过。构建未覆盖 WPE 或用户数据，未生成替换 WPE 的 AMR。

最终审计：MiniApp PID 1821、birth 2900556 与原会话一致且已恢复；无本次
content_shell/Weston、keeper、转发、Mali 模块或临时 video-dec0 节点。
WPE WebKit 与 launcher SHA256 与基线一致。WebGL suite 的最终恢复收据曾因
下一组测试提前进入而为 false；各轮清理通过，最终独立审计通过，该收据保留原样。

第二 SKU 未上线。页面更新/RAF 不是物理呈现 FPS，原生输入/生产壳尚未迁移。
本次没有执行真实系统内存耗尽测试、外部云游戏、15 分钟 Poki 或双机型完整验收；
不把单机自动化通过视为这些项目完成。
