# Chromium 词典笔研究基线

2026-10-08 更新：已完成 ARM64 `content_shell` 交叉编译、独立设备部署和首轮短测。
产物、构建配置和限制见[试编记录](CHROMIUM_BUILD_ATTEMPT_20261007.md)，
实测与未完成的 GPU/输入适配见[设备对照](CHROMIUM_DEVICE_COMPARISON_20261008.md)。
未替换 WPE。下文保留最初研究阶段的证据。

## 结论与边界

选择 **Chromium 150.0.7871.256，M150 ChromeOS LTS 源码线**，作为词典笔
Linux Content embedder 的研究起点；参考 Rockchip 对应 M150 的适配补丁。

这是基于平台匹配、维护来源和源码审查的选择，**不是已经测得最快的版本**。
最初研究阶段未编译或安装；随后试编未替换当前 WPE，也没有修改设备。最终是否优于 WPE 必须上机
比较延迟、帧完整性、内存和硬解，不能用版本新旧代替测试。

Google 在 2026-10-06 将 ChromeOS LTS 从 M144 更新到 M150，公布版本为
150.0.7871.256。这里复用其 Chromium 源码，不安装 ChromeOS，不通过伪造
`target_os=chromeos` 绕过 Linux 平台适配。ChromeOS 的 LTS 维护也不等于
Google 为自定义 Buildroot 浏览器提供安全或驱动支持。

参考：[官方发布记录](https://chromereleases.googleblog.com/2026/10/)、
[Chromium 源码标签](https://chromium.googlesource.com/chromium/src/+/150.0.7871.256)。

## 本地源码与版本

所有新增仓库位于 `/srv/wpe-build/research/chromium`，不占用 `/home` 的构建空间。

| 目录 | 用途 | 固定 revision |
| --- | --- | --- |
| `chromium-150` | Chromium 主仓、Content/Ozone/WebView 研究 | `d3091a1912a6669eb7bf4afac17352c9c314b04d` |
| `meta-rockchip` | Rockchip M150 的 18 个补丁、V4L2/MPP 配方 | `ca142a3082e0275546bf8a60924a0fccd74e9f9e` |
| `meta-browser` | 嵌入式构建与优化参考；其当前配方是 M152 | `ab90ca9ff16fdc44883e2b4b3d63ac5ab518a555` |
| `libv4l-rkmpp` | V4L2 到 Rockchip MPP 的桥；按配方固定 | `131d22430dc1a058977c2e24e6f4709576de3e3e` |
| `cld3` | 核对独立依赖补丁；按 Chromium DEPS 固定 | `b48dc46512566f5a2d41118c8c1116c4f96dc661` |

Chromium 本地分支为 `dictpen/content-m150-lts`，未修改源码。`origin` 是官方
GitHub 镜像，`upstream` 是 Googlesource。首次 Googlesource Git 连接等待较长，
因此改用镜像并验证标签 SHA；不是使用第三方改包。

主仓采用浅克隆、`blob:none` 和 sparse checkout。已检出 Content、Android
WebView、Ozone、Aura/IME、Viz、GPU、媒体、网络、沙箱、内存策略、编译配置、
Blink 的公共接口/图形/WebRTC 适配等目录。没有运行 `gclient sync`，V8、Skia、
ANGLE、WebRTC 和工具链等独立 DEPS 未全量下载；**当前不是可直接构建的完整树**。

研究清单：`research-manifest.json`。补丁结果：`rockchip-m150-audit.json` 和
`rockchip-m150-audit.diffstat`，均在上述独立目录中。

## 候选比较

| 候选 | 判断 |
| --- | --- |
| 最新 Stable M155.0.8059.39 | 2026-10-06 已发布；网页与安全更新较新，但未找到同版本的现成 Rockchip 衔接补丁；保留为后续安全/性能对照 |
| meta-browser 的 M152.0.7977.82 | 配方与 Rockchip 补丁能对应，但当前不是最新 Stable，不能仅因适配方便就当成长期发布基线 |
| M150 LTS + 对应 Rockchip 补丁参考 | 当前研究首选；源码维护线和硬件接入参考同时存在 |
| 更旧 BSP Chromium | 不因旧版体积小就选；现代网页、WebRTC 和安全维护代价需要单独评估 |
| 完整桌面 Chrome/Electron/Qt 外壳 | 不符合当前只需要极简 Content 宿主的目标；不据此断言这些框架一定更慢 |

效率优先意味着优先验证正确的 GPU 合成、低拷贝出屏和 VPU 解码，而不是
一味缩小缓存、关闭安全隔离、选择最老版本，或删除仍需要的媒体能力。

## 已核实的低内存与嵌入接口

以下路径相对于 `chromium-150`。

### 低内存识别

- `base/features.cc:65`：非 Android/iOS 默认低内存识别阈值为 2048MiB；
  1GB Linux 设备本身会进入基础低内存识别路径。
- `base/system/sys_info.cc:37`：强制 `enable-low-end-device-mode` 还会将报告的
  总物理内存限制为最多 512MiB，不能当作无副作用的通用提速开关。
- Android/ChromeOS 的部分低内存机制受平台条件限制；基础识别相同不代表
  Linux 已继承 Android WebView 的所有内存策略。
- `gpu/config/gpu_preferences.h`：非 Android shader program cache 默认 6MiB；
  Android 默认 2MiB，并有更小的低端预算。不要照搬小预算导致重复编译 shader。

### 服务布局

- `content/public/browser/network_service_util.h:24` 提供公开的
  `ForceInProcessNetworkService()`，不必借助 `single-process` 合并 renderer。
- `android_webview/lib/aw_main_delegate.cc:247` 实际调用了此接口。
- 同文件也设置 GPU in-process 策略。Linux Content 中存在对应路径，但需要
  独立验证内存收益、驱动崩溃影响和线程行为，不直接复制整个 Android delegate。
- 建议保留独立的浏览器宿主进程与 sandboxed renderer；所谓 in-process
  服务是放进浏览器宿主，**不是加载到 MiniApp 进程里**。
- 单活动 WebContents，非活动标签只保存 URL，复用现有标签模型。进程数量限制
  不能作为破坏站点隔离的理由，也不能把软上限误认为绝对内存上限。

### 原生键盘

- `content/public/browser/render_widget_host_view.h:136` 暴露
  `GetTextInputClient()`；Aura view 实现 `ui::TextInputClient`。
- `ui/base/ime/text_input_client.h` 是系统键盘适配的重要入口。
- 内部 `RenderWidgetHostImpl` 有 composition/commit IPC，但不应让产品外壳
  直接依赖内部类型；通过公开 view、InputMethod/TextInputClient 接入。
- 这为正常 IME、焦点 frame 和受控输入框提供了比反复 DOM 写值更正规的路径。
  MiniApp 的 textarea/global 键盘入口仍需保留，文本、选择区与终态仍需适配。

## 显示路径：仍需自己完成的部分

`ui/ozone/platform/drm/BUILD.gn:14` 明确要求 ChromeOS。Rockchip 当前补丁
主要适配 Wayland/X11，并没有提供 MiniApp 共用 DRM 的现成后端。

推荐产品目标：

```text
MiniApp 生命周期壳 + 全屏 hole
  -> 独立 Content embedder / WebContents
  -> Aura / Viz
  -> 自定义词典笔 Ozone 平台
  -> EGL/GLES + NativePixmap，或 Skia software canvas
  -> 必要时 RGA 旋转
  -> 指定 DRM overlay plane / page-flip
```

- `ui/ozone/public/surface_factory_ozone.h` 同时支持 GL 和 Skia software 输出。
- `surface_ozone_canvas.h` 有软件 surface、呈现、vsync 和 swap callback 接口。
- 原生与旋转两套业务布局、四方向输出、触摸校准规则可以复用现有解析器。
- 显示后端仍要解决 DRM 资源共存、plane/zpos、传输坐标与业务坐标分离、
  fence、缓冲复用和 Home 退出，不允许只删除 ChromeOS assert 就宣称完成。
- Wayland 可做短期兼容对照；只有验证 direct scanout/复制成本后才能决定是否
  产品化。Wayland 不必然慢，但不能无意恢复额外全帧合成。
- 包内 Mali GBM 不是 minigbm。Chromium 有不同的 GBM 编译路径，需核对 API、
  plane FD 和 borrowed FD 语义；现有 WPE shim 不等于 Chromium 已适配。

## MPP 与 WebRTC

Rockchip 的 M150 补丁提供 Linux V4L2 stateful decoder 和 libv4l2 plugin 接入。
候选链路是：

```text
Chromium media decoder
  -> 定制 libv4l2
  -> libv4l-rkmpp
  -> MPP
  -> NV12 DMA-BUF
  -> Viz / overlay 输出
```

- 配方还需要 `v4l-utils` 的 mmap/munmap 插件扩展，不是只补一个 Chromium flag。
- 插件实际调用 `mpp_create()`，引用 MPP buffer 并导出 FD，有低拷贝接入依据；
  这不能证明整个呈现链已经零拷贝。
- 上游补丁说明测试目标是 RK3588 EVB；RK3562、5.10.160 和当前固件 MPP ABI
  都需要重验，不能宣称已支持当前词典笔。
- `third_party/blink/renderer/platform/peerconnection/rtc_video_decoder_adapter.cc`
  会通过 GPU decoder factories 创建媒体解码器，存在接入硬解的架构路径；
  HTML video 成功不等于 WebRTC H.264 已走 MPP，必须分别验收。
- Chromium Codec/FFmpeg 配置、H.264/AAC 支持和相应许可要单独确认。
- 旧 GStreamer WebKit quirk 不能直接使用。底层 RGA/DRM 经验、释放纪律可以
  参考，不把当前 socket 协议误当成 Chromium 自带媒体接口。

## Rockchip 补丁检查与风险

使用独立 `GIT_INDEX_FILE` 顺序检查并应用到临时 index：17 个主仓补丁通过。
第 7 个修改 CLD3 独立依赖；下载 DEPS 固定的 `b48dc465...` 后，`-p4` 的
干运行检查通过。主仓与依赖工作树均未应用补丁，也没有编译验证。

必须重审的行为：

- bbappend 默认 `--no-sandbox`、`--ignore-gpu-blocklist`，不能作为产品默认。
- decoder 补丁把 eventfd 读写失败当成功，可能造成取消/等待失效。
- fence 补丁使用 `EGL_FOREVER_KHR`，没有明确失败/超时处理，不能视为稳定性证明。
- 关闭 implicit external sync、无条件禁用 modifier 都是供应商 HACK，需按
  实际 DDK 能力收敛，不能扩大到全部设备。
- libv4l2 路径写死 `/usr/lib64/libv4l2.so`；需改为包内可配置路径并验证依赖闭包。
- fake `/dev/video-dec0`、plugin 搜索路径和 MPP 节点访问涉及 sandbox/broker；
  不能靠全局 0666 权限或关闭 sandbox 解决。
- 摄像头/编码器补丁不是当前接收端需求，不盲目启用本地采集。

## 构建前置条件

该分支固定 Clang 23 revision `llvmorg-23-init-10931-g20b6ec66-11`，还固定 Rust
及 libc++ 依赖。当前 WPE 的 LLVM 18/Buildroot GCC SDK 不能直接当成完成的
Chromium 工具链；不修改或卸载它，另建 Chromium SDK。

`build/linux/sysroot_scripts/sysroots.json` 有 Bullseye ARM64 sysroot 描述。
实际链接仍要验证目标 glibc 上限、Mali/MPP ABI、所有 DT_NEEDED 和 runtime
自包含性；现有 WPE 的 libstdc++ 规则不能机械套给 Chromium 的 libc++。

还需拉取固定 DEPS、准备 GN/工具链/资源，再生成最小 Content embedder 配置。
没有因为源码路径存在就声称可编译，也没有在本轮下载全部工具链和历史。

## 下一阶段准入测试

1. 独立 CPU output 原型，确认无软件 OpenGL 绕路，普通网页/触摸/IME 可用。
2. GPU EGL/GLES、SharedImage、linear DMA-BUF、旋转和 hole 共存逐项验证。
3. 标准与网络服务 in-process 对照；GPU service 分离/合并单独对照，不关闭 renderer sandbox。
4. 同设备、同页面、同 UA/zoom，对比 WPE：PSS、SwapPSS、GPU/DMABUF 内存、输入延迟、活动帧间隔和功耗。
5. 本地 HTML video 与受控 WebRTC H.264 分别验证 MPP、NV12 释放和音频。
6. 原生/四方向、多点触摸、Home 重进、Cookie/Profile 隔离通过后才讨论替换主线。

Poki、GitHub 等真实页面与确定性色带/触摸 fixture 都需要验证。不能仅凭
平均 FPS、页面能打开、源码补丁能应用或 WebGL renderer 字符串判断成功。

## WPE 对照与抖音测试准备状态

2026-10-07 再次检查：ADB 测试设备 `X7-794` 在线、AArch64、物理内存约 1GB。
设备没有 `chromium/content_shell/weston` 可执行程序，研究目录也没有构建产物。
当前 WPE 已停止；此时 MemAvailable 不是 WPE 的运行内存数据。宿主电脑虽然
有 Chrome，但其结果不能当作 ARM64 词典笔的引擎性能对照。

因此目前没有 Chromium 对 WPE 的帧率提升比例，也没有抖音流畅播放的验收结果。
兼容性、进程布局和硬解接入的源码依据不能代替这些结果。

对照需分清两类结论：当前 WPE 稳定配置与 Chromium 最佳稳定配置的产品收益；
相同 raster/合成策略下的引擎差异。两者都要记录实际 GPU/raster/decoder，
不能把启用硬解或不同帧率上限的收益全部归因于引擎。

统一 panel、旋转、UA/zoom、测试账号状态、网络和 30fps 上限；另测 60fps
能力时单独记录。页面包括确定性长页/动画、GitHub、抖音和 Bilibili。
视频应先用受控 H.264 720p30/1080p30 文件验证，再测站点协商出的实际格式。
记录视频 decoded/dropped frames、首帧/换视频等待、音画同步、CPU、PSS、
SwapPSS、DMA-BUF 内存、输入延迟与呈现帧间隔。播放按钮能点击不等于播放流畅。

原型显示路线待确认：临时 Wayland 更快验证网页/媒体，但其合成成本不能直接
代表最终 DRM 后端；直接 DRM + hole 更贴近产品，却需要先完成平台实现。
两条路线均保留原 WPE 和用户数据，不直接替换主线。
