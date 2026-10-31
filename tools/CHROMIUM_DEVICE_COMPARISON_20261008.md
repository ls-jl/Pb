# Chromium / WPE 首轮词典笔对照

## 结论

2026-10-08 已把 Chromium 150 ARM64 `content_shell` 独立部署到
`/userdisk/chromium-trial`，并通过 Wayland + Weston pixman + DRM 输出测试页。
没有替换 WPE 或安装新 MiniApp；现有标签、Cookie 和站点数据没有迁移或清空。

**当前原型没有表现出效率优势，不能据此替换 WPE。** Chromium 的 Mali
WebGL 已可用，但页面合成仍为 `disabled_software`；这不是完整的 Mali GPU
Chromium 对比。Weston Mali GL renderer 的后续尝试在 EGL 初始化阶段失败。

## 存储处理

- 电脑 `/home` 起初仅余约 6.5GiB。将项目 `.rollback` 的约 8.4GiB 实体数据
  迁到 `/srv/wpe-build/rollback/web-browser-20261008`，保留原路径软链接。
  迁移前后执行 `rsync -aHnci` 内容/元数据校验；回滚版本未删除。
  `/home` 现余约 15GiB，`/srv` 约 83GiB。这是分区间迁移，不是减少全机总数据量。
- 设备删除 25 个不再使用的浏览器诊断日志，共 `692731839` bytes，约 661MiB。
  先压缩备份、核对传输 SHA256，再逐文件核对归档内容 SHA256 后删除。
  当前 `wpe-drm.log`、数据库、Profile、字体和运行时均保留。
- 备份和逐文件清单在
  `/srv/wpe-build/device-backups/<ADB_SERIAL>/20261008-storage`。
- 旧 rootfs tar 的拉取因空间提醒而中止，电脑半成品已删除，设备原件保留。
  系统分区镜像、boot 备份、其他应用及用户文件均未清理。
- Chromium 试验包约 371MiB；部署后设备 `/userdisk` 最终余约 6.3GiB。
  大日志归档不要放设备 `/tmp`：它是占物理内存的 tmpfs，不是额外磁盘。

## 环境与方法

测试设备 `X7-794`，RK3562 / Mali-G52，AArch64，内核 `5.10.160`，
约 1GiB RAM、512MiB swap、4 CPU。独立小程序核实 `_SC_CLK_TCK=100`。
系统 libc 为 glibc 2.36，Chromium 使用实际 Debian ARM64 运行库，不使用
Chromium sysroot 内的链接桩，不修改系统 `/usr/lib`。

- 同一 HTTP 本地页：240 个圆角文字卡片、固定顶栏、往返自动滚动。
- 两端业务 viewport 都为 `960x266`、DPR 1；3 秒预热、20 秒活动负载。
  工作负载目标每秒更新 30 次，不是无条件刷新整屏。
- Chromium：Ozone Wayland，Weston CPU 合成/旋转，测试 shell 将页面放入
  DRM `480x960` 传输区域中的实际可视带。不是生产 Direct DRM/hole 后端。
- WPE：安装包内原 launcher/runtime，270 度、Direct DRM overlay，独立
  `$WPE_VAR_DIR`，禁用 chrome 和物理触摸输入，不读取用户 Profile。
- 最终对照期间暂停 MiniApp 绘制，避免与 Weston 争写 primary plane；
  设置自动恢复保护，测试后显式恢复。最初混入人工触摸的 WPE 样本无效。
- 每 2 秒采 `/proc/<pid>/stat` 与 `smaps_rollup`；Chromium 合计含 Weston，
  两端均不含 MiniApp。PSS 避免重复计算共享库；RSS 相加不能当作整机独占内存。

## 实测

| 路径 | 有效更新/秒 | 更新间隔 P95 | 平均 CPU，100%=一核 | 合计峰值 PSS |
| --- | ---: | ---: | ---: | ---: |
| Chromium CPU + Weston pixman | 11.3 | 102.2ms | 109.8% | 326.7MiB |
| WPE Skia CPU + SHM + DRM | 27.5 | 66ms | 38.7% | 124.7MiB |
| WPE CPU tile + Mali 合成 + RGA + DRM | 30.0 | 34ms | 35.7% | 174.3MiB |
| Chromium Mali WebGL，但页面仍软件合成 | 11.2 | 102.1ms | 110.6% | 357.9MiB |

原始结果和逐次采样在 `/srv/wpe-build/chromium-build/device-results`：
`chromium-cpu-isolated-scroll.json`、`wpe-off-scroll.json`、
`wpe-auto-scroll.json`、`chromium-mali-isolated-scroll.json`。

限制必须保留：

- 这是每条路径一次有效的短时试验，不是多轮长期验收。
- 更新数与间隔来自网页 JS/rAF，不等于物理屏幕实际呈现 FPS。
  CPU 数字为约 28 秒采样窗口均值，包含启动/预热和尾部空闲。
- 两端出屏架构、进程布局、编译优化及 UA 不同；本地固定页面不按 UA 分流，
  但这个结论不能外推至所有网站、Android WebView 或最终优化的 Chromium。
- Chromium 试编未启用 LTO/PGO/预生成 V8 context snapshot；WPE 已有长期调优。
- 没有测 Douyin、GitHub 实际滑动、MPP 视频硬解、WebRTC 或长期内存增长；
  没有消耗云原神游戏时间。

## GPU 与出屏证据

`SystemInfo.getInfo` 和网页 WebGL 同时确认：

```text
ANGLE (ARM, Mali-G52, OpenGL ES 3.2)
displayType=ANGLE_OPENGLES
skiaBackendType=GaneshGL
gpu_compositing=disabled_software
webgl=enabled_readback
video_decode=disabled_software
```

所以不能仅看 `Mali-G52` renderer 字符串就宣称网页硬件合成已完成。
初始 Wayland 节点选择还误选 `rknpu`；显式 GBM 节点试验没有解决 Weston 的
`failed to initialize egl`。没有伪造扩展或删除检查来绕过失败。

CPU 出屏时 DRM state 确认 primary FB 由 Weston 分配。暂停 Weston 并保留
当前静态 FB 后抓取 `480x960` 扫描缓冲，确认存在完整 `960x266` 页面区域，
中文可见。原始 PPM、旋转检查 PNG 与 CDP 页面截图都在结果目录。
这证明缓冲里有图像，不是物理扫描过程无撕裂的证明。

## 文件与重现边界

- Chromium 二进制 SHA256：
  `ab31af1a726e90bc0586464a03a6f5cec6f0aa4eb525ced8ae9326f387a6addc`。
- 安装的 WPE WebKit SHA256 保持：
  `c21f52147ec9ae082da3fa719e8f1cd5e5646eec855c01d04db1f4698de98811`。
- 安装的 WPE launcher SHA256 保持：
  `f87ba999fd8f23847a163c908c454135671c00928c77cc31f9b43b6157f8c89d`。
- staging、HTTP fixture、资源采样、Weston 测试 shell 和构建记录位于
  `/srv/wpe-build/chromium-build`；只有文档进入项目工作树。
- CPU 试验使用 `run-chromium.sh`、`weston.ini` 和 `dictpen-test-shell.so`。
  shell 目前按本机 `960x266 / offset=107` 校准，不是多机型适配实现。
  fixture server 的 `192.168.100.121:18765` 是本次实验地址。
- GPU 试验只读借用已安装 WPE 包中的已校验 Mali/KO/探针；没有把专有驱动
  再提交仓库，也没有把这个失败的 GL 配置标成可交付 GPU runtime。
- `content_shell` 以 root、`--no-sandbox` 调试，DevTools 仅绑定回环。
  **这不是安全的日常浏览器安装包**。触摸、系统键盘、MiniApp hole 生命周期
  与 MPP 尚未移植，不应替换用户正在使用的 WPE。

测试结束已关闭 Chromium、Weston、WPE/WebProcess/NetworkProcess，卸载本次
加载的 Mali 模块，恢复 MiniApp。下一阶段应先打通实际 GPU 页面合成与低拷贝
出屏，再做同路径、多轮、真实网站性能比较，不能用当前软件原型否定整个内核。

## 后续抖音试验

同日按用户要求打开 `https://www.douyin.com/`，仍为 Chromium CPU 页面合成
+ Weston pixman 原型，不是完整 GPU/MPP 浏览器。

- 正常导航到 `/jingxuan`，首页、中文菜单和视频卡片可展示，没有跳往 App
  下载页。初次网络和脚本加载较慢；未隔离网络耗时，不报告精确启动性能。
- 首页尚未打开播放器时，合计 PSS 采样约 `425.6 / 507.1 / 512.4MiB`。
  这些是分时采样值，不是持续追踪所得的内存峰值。
- 页面报告 H.264 `canPlayType=probably`，但这只是能力声明，不是实际解码证据。
- 点击可见第一张视频卡片后，网页脚本检查超过 20 秒无响应；随后观察到
  `SwapFree=0`。没有拿到可靠的播放进度、解码帧数或播放器错误码，不能声称
  视频可流畅播放，也不能仅据此判断是解码器故障。
- 音频日志另有确定性依赖缺失：
  `libasound_module_pcm_rockaa.so` 未在试验包路径找到，默认 PCM 打开失败，
  Chromium 转入 fake audio output。没有改系统音量或绕过系统音频配置。
- 网站验证码 SDK 有初始化 timeout 日志，但首页最终可见；没有绕过验证码、
  登录或访问限制，也没有导入 WPE Cookie。

本轮结论：**首页可展示，视频播放未通过验证，当前原型不能作为抖音可用版本**。
调试材料在 `/srv/wpe-build/chromium-build/device-results/douyin`，不进入 Git。
调试进程、Weston 和 ADB 端口转发已关闭，MiniApp 已恢复并重新占有 primary
framebuffer，无新增 GPU 模块；WPE 和用户数据未修改。

## 零交互抖音首页内存对照

后续按用户要求重新测量：**仅打开首页，未点击任何视频，不滚动，不调用
`play()`**。两端均打开 `https://www.douyin.com/jingxuan`，使用新的隔离
Profile、同一 Linux aarch64 Chrome 120 桌面 UA、中文首选语言。
业务屏幕保持 `960x266`；WPE 生产桌面脚本固定 1280 CSS px，Chromium 显式
设为 `1280x355` 并以 0.75 显示比例对齐该桌面布局。未修改生产源码/运行库。

每 5 秒采集一次，持续约 100 秒。统计全部浏览器进程的 PSS，Chromium
包含 Weston，双方均不含 MiniApp；不把共享库重复计入 RSS 总和。

| 实际路径 | 加载期采样峰值 PSS | 结束前情况 | 采样最低整机 MemAvailable |
| --- | ---: | --- | ---: |
| WPE：Skia CPU raster + SHM + DRM | 506.7MiB | 内存保护终止，进入错误页，无正常首页稳态值 | 201.2MiB |
| 当前 WPE：CPU tile + Mali 合成 + RGA/DRM | 485.3MiB | 内存保护终止，进入错误页，无正常首页稳态值 | 203.6MiB |
| Chromium：CPU 页面合成 + Weston pixman | 534.2MiB | 首页 complete；后段中位数约 527.0MiB，结束采样 526.8MiB | 236.7MiB |

- WPE 约 35 秒的最高采样：launcher PSS 27.5MiB、WebProcess 364.2MiB、
  NetworkProcess 93.6MiB；随后日志明确出现 `reason=memory-limit(1)`、
  `auto_reload=0` 和 `uri=about:blank`。错误页约 218MiB **不算有效首页占用**。
- 后续软件合成补测同样采用新 Profile、100 秒/5 秒采样和零交互。
  日志确认 `profile=cpu gpu_mode=off compositor=1`、
  `compositor_path=skia_raster_shm shm_readback=disabled`，没有 Mali 模块。
  最高采样在约 30 秒：launcher PSS 31.7MiB、WebProcess 341.4MiB、
  NetworkProcess 133.5MiB，合计 506.7MiB；约 40 秒后同样报告
  `reason=memory-limit(1)` 并进入内部错误页。错误页约 161MiB 也排除。
  CPU 与 GPU 是分次访问动态网站，不能将约 21MiB 的峰值差直接归因于合成器。
- 因测试前 swap 已不足，WPE 选择 conservative Profile：WebProcess 预算
  448MiB、kill 水位 80%。这是单个 WebProcess 的策略，不能把全浏览器
  485MiB 与该预算直接相减。此轮没有放宽限制或修改系统 swap 配置。
- Chromium 结束时 DOM 为正常精选首页，`readyState=complete`、CSS viewport
  `1280x355`，`videos=[]`，截图显示三列视频卡片而非播放器。
- 两组浏览器进程的采样 SwapPss 均为 0，但整机 swap 起初已经接近满，运行中
  可用量进一步耗尽。不能将整机 swap 用量全部归给本轮浏览器。
- PSS 不覆盖全部内核/GPU/DRM 分配；整机可用内存、动态网站内容、冷缓存及
  不同出屏路径也有差异。这是当前配置的单次观测，不是纯内核内存排名。

结论：**仅打开首页，Chromium 也约需 527MiB PSS；WPE 软件合成约 507MiB、
Mali 合成约 485MiB 的加载峰值后，均被保护机制停止，无法完成正常首页稳态
对照。** 软件合成仍复现，不能把本轮内存失败归为 GPU 专有问题；也不能用
WPE 错误页的低占用证明其更节省，或将之前的高占用全部归因于点击视频。

原始 JSON、逐进程采样、日志与 Chromium 截图位于
`/srv/wpe-build/chromium-build/device-results/home-memory-01`。
所有测试进程及浏览器加载的 Mali 模块已退出，MiniApp 已恢复；原用户标签、
Cookie、Profile 和登录状态未改动。
