# Pb

安装名称为 **元素周期表**。默认首屏是全屏离线 Falcon 元素周期表，支持双指缩放
与平移；连续点击 Cr 或 Pb 中的同一个元素五次进入原浏览器启动页。首屏不启动 Chromium 引擎。
浏览器 appId、用户数据路径及正式／测试更新地址保持兼容。

当前独立化改动与验证边界见 [独立化状态](tools/CHROMIUM_STANDALONE_STATUS.md)。
设备测试工具只启动带有 `chromium-standalone-v3` 内容绑定合同的新包；合同核对
完整生产源码、引擎完成收据、JSAPI 构建收据及实际归档载荷。旧包
仍可离线查看，但不能补写标记后冒充新构建。关键源码、JSAPI 或 runtime
变更后需重新构建匹配的安装包。

[English](README.en.md)

面向 ARM64 词典笔的 Chromium 浏览器适配工程：独立 `pen_browser`
Content/Views 壳、HaasUI MiniApp 全屏 `<hole>`、合作式 Weston、原生本地键盘、
多机型旋转，以及 Mali/MPP 适配。

标签页不设固定数量上限；继续只保留一个活动网页，其余标签保存网址和导航栈。
实际可用数量取决于设备资源，Profile 数量限制保持不变。

本仓库以当前 Chromium 工作文件建立全新历史，不包含旧 WPE 仓库提交。
它是独立开发仓库，使用独立数据目录，不提供 WPE 用户数据导入。
当前验收范围和未完成事项见 [适配门禁](tools/CHROMIUM_ADAPTATION_GATES.md)，
不能把历史测试记录当成当前所有设备均已通过。
GPU 修复内容、具体源码路径、默认/实验功能及机型验收边界见
[GPU 兼容修复说明](tools/CHROMIUM_GPU_COMPATIBILITY_FIXES.md)。

## 目录

- `chromium/embedder/`：生产 Content/Views 壳的唯一可编辑源码。
- `chromium/patches/`、`chromium/dependency-patches/`：固定引擎及依赖版本的补丁。
- `chromium/platform/`、`runtime/`：合作式出屏、输入和原生 supervisor。
- `chromium/shared/`：DMA-BUF 等共享辅助代码；`chromium/gpu/`：Mali ABI 包装。
- `chromium/input-method/`：从 PenChat 迁入的独立拼音引擎、词典、来源锁与原始许可。
- `chromium/tests/`：纯逻辑、原生 sanitizer、页面 fixture 和显式设备试验。
- `src/`、`jsapi/`：MiniApp 生命周期壳、键盘桥及 native JSAPI。
- `scripts/`、`tools/`：构建入口、设备矩阵及按版本记录的验收证据。
- `licenses/`、`chromium/licenses/`：上游许可原文、驱动来源和引擎许可输入。

生产启动只使用原生 `browser-supervisor`，没有 shell 启动回退。
Content Shell 仅保留为显式诊断目标，不进入 MiniApp 包。

键盘与候选由 Chromium Views/Skia 绘制，不引入 LVGL，不使用 Falcon
textarea 或 Falcon 触摸映射。输入通过原生 `TextInputClient` 写入真实编辑目标，
包括跨域 iframe；MiniApp 只承担 hole 和宿主生命周期。
实现与验证边界见 [本地键盘说明](tools/CHROMIUM_LOCAL_KEYBOARD_STATUS.md)。

扩展的原生管理接口、能力查询及运行时接入边界见
[Chromium 扩展](tools/CHROMIUM_EXTENSIONS.md)。源码已接入原生 MV3 运行链路，
提供已加载扩展的管理入口；不包含安装界面。新引擎及实机验收状态单独记录，
不将源码测试视为任意 Chrome 扩展兼容性认证。

开发源码的地址栏已迁移为原生半透明浮动胶囊：左侧菜单、右侧刷新／停止，
外侧为后退／前进及 Tabs 圆按钮；小胶囊只显示完整域名。菜单从左侧展开，
不再显示标题和上箭头行。详细交互及验证边界见
[胶囊地址栏迁移](tools/CHROMIUM_CAPSULE_TOOLBAR.md)。本次尚未打包或实机验收。

菜单提供网站权限入口及状态提示点，可查看网站及摄像头/麦克风的请求、
使用、拒绝或设备错误状态，停止并阻止使用，或重置后重新请求。
也可从“菜单 → 设置 → 隐私与 Cookie → 网站权限”进入。
合法的前台请求通过原生确认框授权，不依赖额外的短时点击凭证；允许和拒绝
仅对当前文档有效，可在该页面阻止或重置。界面分别显示权限、系统前台状态
及设备错误；HTTPS、iframe 权限策略和系统输入接管限制不会被绕过。
实现和实机验证边界见 [网站权限状态](tools/CHROMIUM_SITE_PERMISSIONS_STATUS.md)。

更新入口为“菜单 → 设置 → 关于 → 检查更新”。应用版本来自
`package.json`，与 Chromium 内核版本分开显示。更新从
`https://cdn.ls-jl.cn/chromium/` 的三段版本目录读取，累计展示纯文本更新说明，
多 AMR 版本跳过；说明缺失不妨碍选择有效安装包。下载可取消，使用有界渐增
并发及校验后的同文件多源，随后验证包内容与 ARM64 架构。
本版尚未开放自动安装，须先通过固件安装/库映射安全门禁；当前明确提示并保留已验证包，
不会覆盖运行库或自动重启。实现、测试和实机边界见
[更新与诊断状态](tools/CHROMIUM_UPDATE_DIAGNOSTICS_STATUS.md)。

## 构建与测试

仓库仅包含源码、补丁、配置和许可材料，不提交 AMR、ELF、KO、SDK、
完整 Chromium 源码或本地日志。依赖版本固定在 `package-lock.json` 和
`chromium/sources.json`；宿主工具及独立 ARM64 SDK 仍需另外准备。

```sh
npm ci
npm run build:engine
npm run build:test-host
npm test
npm run test:updates
npm run build:platform
```

工作根为 `/srv/Pb-build`，外部 SDK 由 `CHROMIUM_SDK_ROOT` 指定，默认
`/srv/Pb-build/sdk`；`CHROMIUM_PEN_ROOT` 输出默认 `/srv/Pb-build/Pb`。
本地适配源码根由脚本所在仓库确定；终端若继承了其他项目的 `PROJECT_ROOT`，
先执行 `unset PROJECT_ROOT`，避免构建误用旧源码。SDK 与输出路径仍可独立配置。
并发 6、链接并发 1。可设置 `CHROMIUM_SOURCE` 和 `JOBS`；新构建应使用
独立 worktree/输出目录，不覆盖原项目的已验收产物或修改旧 manifest。
宿主辅助脚本已纳入 `chromium/build-support/`。`CHROMIUM_BUILD_ROOT` 指向
独立工具和缓存目录，`CHROMIUM_DEPS_MANIFEST` 指向 gclient 同步时生成的
实际依赖 revision 清单；这些外部 SDK/checkout 输入不随仓库提交。
首次运行完整回归前需构建宿主逻辑测试依赖；`build:test-host` 与引擎共用构建锁，
不会把这些宿主库放进 runtime，也不能与同目录 Ninja 同时运行。
完整步骤及所需输入见 [Chromium 构建与组装说明](chromium/README.md)。
本机目录迁移的完成状态、权限前提和待验收项见
[独立工作根迁移记录](tools/CHROMIUM_DIRECTORY_SEPARATION_STATUS.md)。

```sh
npm run assemble:runtime -- --variant cpu-clean
npm run verify:runtime -- /absolute/path/to/assembled-runtime
npm run build -- --runtime /absolute/path/to/assembled-runtime \
  --jsapi /absolute/path/to/libjsapi_browser.so \
  --package-root /absolute/path/to/package-output --without-log-upload
```

上面的命令明确生成离线包，不能用于收集诊断。可上报的包必须传入
`--log-upload-token-file /absolute/path/to/private-token`，凭据文件权限为 `0600`，不进 Git。
1.1.0 起设备诊断默认不上传，首次进入必须明确选择；启动页和浏览器设置共用授权。
旧 `--beta-auto-upload` 已停用。启动页可确认后单次上传最近 2 MiB 运行日志，不会开启自动上传。
分发前必须核对正式打包回执和最终 AMR，并在设备上确认服务器收到摘要及启动分段。

组装和打包仍强制校验真实二进制、ABI、依赖及输入指纹；`npm test` 是源码
回归，不代表已构建或通过设备验收。当前 appId 为 `8001237796221269`，
不要覆盖旧 WPE appId `8001779591038449`。GPU 组装需显式提供合格输入，
不会因为仓库私有就绕过驱动、源码绑定或发布门禁。
旧 Chromium appId 已退役；新 ID 是独立应用，不会自动迁移旧数据。旧安装包和
历史验收记录不能冒充新 ID 产物，详见 [appId 变更说明](tools/CHROMIUM_APP_ID_CHANGE.md)。
普通包没有会话时长限制，默认不开远程调试或诊断抓帧；父进程死亡、Home
和正常退出清理仍有效。显式诊断默认 600 秒，故障注入和实验包仍保留专门时限。
GPU 组装必须显式传入 `--gpu-stage /absolute/path/to/qualified-gpu-stage`；
兼容库和探针分别为 `libpen-mali-gbm-compat.so`、`pen-gpu-probe`。
Helper 必须通过 `scripts/build_gpu_helpers.sh` 在新的 `GPU_BUILD_SOURCE`
目录编译，再用 `scripts/stage_gpu_runtime.sh` 生成新的 `GPU_RUNTIME_DESTINATION`。
组装保留 `gpu/mali/helper-build.json` 与原始输出，校验源码、编译器、链接输入和
文件哈希；旧 stage 不补写凭据。SDK 路径和依赖规则见
[独立 SDK 输入](tools/CHROMIUM_SDK_INPUTS.md)。
构建不依赖旧引擎目录或其 runtime 资产。Mali 许可从 `licenses/mali/`
取得；可选证书资产位于 `assets/certs/`。源码迁移不代表已重建或设备通过，
见 [源码边界](tools/REPOSITORY_SNAPSHOT.md)。

## 设备与许可

每次用 `adb -s <serial>` 明确设备，按 [设备矩阵](tools/ADB_DEVICE_MATRIX.md)
核对架构和 SKU；不得向手机或 ARMv7 安装 ARM64 产物。测试使用独立数据
目录，结束清理本次进程、plane、转发和模块，不清用户数据。

原有许可原文和 notices 保留。项目原创代码见 [LICENSE](LICENSE)，
Chromium、第三方依赖、内核及驱动代码分别遵守其上游许可，详见
[第三方许可](THIRD_PARTY_LICENSES.md) 和 `licenses/`。
私有仓库不等于公开发布批准，也不改变开发期沙箱例外和 GPU 包的现有门禁。
