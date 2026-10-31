# 最新 Chromium / WPE 同机对照

## 范围与产物

2026-10-09，在 ARM64 X7-794（RK3562、Mali-G52、约 1GiB RAM、512MiB swap）
比较当前保留的 Chromium M150 release 和当前 WPE。未重编引擎、未替换安装包，
没有读取或修改用户标签、Cookie、Profile 和登录状态。

设备执行文件已核对 SHA256：

| 产物 | SHA256 |
| --- | --- |
| Chromium content_shell | `920f0c1a86a492e7da01df19cbc2d870a660a5049b3c5ee4cc5a275184aa46b6` |
| WPE WebKit | `c21f52147ec9ae082da3fa719e8f1cd5e5646eec855c01d04db1f4698de98811` |
| WPE launcher | `f87ba999fd8f23847a163c908c454135671c00928c77cc31f9b43b6157f8c89d` |

Chromium 实际报告 `gpu_compositing=enabled`，不是早期仅 WebGL 可用、页面软件合成
的版本。两端 GPU 路径均保留软件图块绘制，Mali 负责合成；WPE 使用 RGA 旋转。
WPE CPU 路径为 Skia raster SHM，不是 softpipe 模拟 GL。

## 固定滚动负载：每路径三轮

同一个本地 HTTP 页面：240 张文字卡片、固定顶栏、transform 圆点、往返滚动。
相同移动 UA、`960x266`、DPR 1。预热 3 秒，活动 20 秒；页面最多请求约 30 次
更新/秒，不降低任何引擎的配置刷新率。每两秒采样，CPU 仅统计活动阶段内完整
采样区间（约 17 秒），100% 表示一核；新生/极短命进程的完整 CPU 未覆盖。

各轮使用新的独立数据目录。第二轮反转执行顺序；不清系统 page cache、不强制
GC、不启用 Network 正文采集。MiniApp 两端均暂时暂停并在结束后按身份恢复。
Chromium 的 PSS/CPU 包含 Weston，WPE 为 Direct DRM；双方均不含 MiniApp。

下表为三轮结果的中位数；峰值列是每轮采样峰值的中位数，不是连续追踪最大值。

| 当前路径 | 活动 PSS 中位数 | 采样峰值 PSS | 活动 CPU | 页面更新/秒 | 更新间隔 P95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chromium Mali + Weston GL | 277.1MiB | 281.9MiB | 72.7% | 30.04 | 34.4ms |
| WPE CPU tile + Mali/RGA/DRM | 173.8MiB | 175.1MiB | 44.2% | 30.05 | 34.0ms |
| WPE Skia CPU + SHM/DRM | 124.5MiB | 126.0MiB | 49.9% | 30.05 | 34.0ms |

三组采样的进程 SwapPss 均为 0。Chromium 此负载下比 WPE Mali 多约 59% 活动 PSS，
多约 64% CPU；WPE Mali 比 WPE CPU 多约 49MiB PSS，但少约 11% CPU。
这些比例只描述当前构建、当前负载和当前出屏架构，不是整个引擎的普遍排名。

计时修正：最初的 fixture 在 WPE 整数毫秒 RAF 与 30Hz 门槛间发生节拍错位，
产生测试页自身的跳过更新。该试验作废，保留原始记录；修正 1ms 容差并增加
真实 fixture 的 30Hz/60Hz 时钟测试后，完整重跑三轮。未修改 WPE 来迎合结果。

## 抖音首页补充

单轮、100 秒，仅导航 `https://www.douyin.com/jingxuan`，不点击、不滚动、
不调用 `play()`。页面自行出现的登录框、媒体探测和自动行为不属于人工操作。
匹配桌面 UA；WPE 使用当前 desktop viewport 脚本，Chromium 设置 `1280x355`
CSS viewport、0.75 显示比例。实时响应和系统缓存不完全一致，不作为严格性能排名。

| 当前路径 | 采样峰值 PSS | 采样峰值 SwapPss | 结果 |
| --- | ---: | ---: | --- |
| Chromium Mali + MPP auto + Weston GL | 619.0MiB | 121.7MiB | 完成 100 秒试验；末尾 DOM complete，精选页及自动登录框可见 |
| WPE CPU tile + Mali/RGA/DRM | 567.7MiB | 113.8MiB | 约 57 秒时低于整机内存保护线，测试脚本停止 |
| WPE Skia CPU + SHM/DRM | 639.5MiB | 107.1MiB | 约 78 秒时低于整机内存保护线，测试脚本停止 |

这里的保护线是**测试脚本**的 `MemAvailable<80MiB`，不是在断言 WPE 自身的
memory-limit 或 OOM killer 导致退出。两个 WPE 样本的最低采样可用内存分别约
47.1/55.2MiB；触线后立即清理，未继续用尽整机内存。不能将结束后的低占用
当作正常首页稳态。两条 WPE 路径均读取 balanced/512MB 启动预算，未人为修改。

Chromium 末段六个样本的 PSS 中位数约 540.9MiB、SwapPss 中位数约 86.1MiB；
末尾仍是 `1280x355` 桌面精选首页，Mali 页面合成 enabled。它完成了更长的
观察窗，但不是低内存浏览器：本次进程换页明显。PSS 与 SwapPss 的各自峰值
可能发生在不同时刻，不能直接相加称作内存峰值；同一时刻两者之和最高约
696.1MiB，也不等于包含内核/GPU 的整机总内存。

WPE 没有完成同长度观察，因此不提供三者稳态 CPU 或内存排名。Chromium 的
完整观察窗平均 CPU 约为一核的 151%，不应与截短的 WPE 窗口直接作优劣比较。
网站的实时内容、能力探测、登录弹层和页面自身重载也可能不同；这只是单次补充。
MPP auto 日志证明插件参与能力探测，不证明抖音实际视频硬解，本轮没有播放验收。

WPE 测试种子必须使用 `[settings]` 组，不能用 `[chrome]`；错误 UA 的先前 WPE
样本排除。此前 Chromium MPP off 的数据单独保留，不混作同一配置。

## 当前结论

最新 Chromium 的 Mali 页面合成已打通，不能再引用旧软件合成版的低帧率来评价
它。在固定滚动负载下，三者均达到目标更新率，但 WPE 的 CPU/PSS 更低；当前
Chromium 没有资源占用优势。重页中 Chromium 本次完成观察，而 WPE 触发测试
保护线，但双方均有很高内存与 swap 压力，不能把此结果归纳成全面效率胜负。
保留 WPE，继续 Chromium 的内存/平台优化，比未经验证直接替换更合理。

## 重现与证据边界

- 入口：`chromium/tests/compare_latest.py`，命令与参数见 `chromium/README.md`。
- 有效本地报告：`/srv/wpe-build/chromium-pen/logs/latest-scroll-v2-20261009/`。
- 有效 Chromium 重页报告：`/srv/wpe-build/chromium-pen/logs/latest-douyin-mpp-20261009/`。
- 有效 WPE 重页报告：`/srv/wpe-build/chromium-pen/logs/latest-douyin-matched-20261009/`。
- 原始报告、进程采样、日志和截图保存在 `/srv/wpe-build`，不提交设备私有日志。
- 页面 RAF/更新间隔不是物理呈现 FPS，也没有测量原生触摸到出屏延迟。
- 本地 workload 不含视频，Chromium MPP 为 off；它不评价解码、WebRTC 或 WebGL 游戏。
- Chromium 仍是无沙箱、独立 Weston 诊断壳；MiniApp hole、IME、Views 产品 UI
  尚未迁移。WPE 工具栏关闭，以匹配隐藏工具栏的 Content Shell。
- PSS 不包含全部内核/GPU/DRM 分配，不能只凭 PSS 宣称整机总占用。
- 只有一台 SKU；没有消耗云游戏时长，不代表完整发布验收。
- 所有试验结束后确认 MiniApp 原 PID/启动身份恢复、浏览器/Weston/WPE 子进程
  均退出、本次 Mali 模块和 `/dev/video-dec0` 描述文件已清理、ADB 转发已移除。
