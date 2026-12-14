<!--
Copyright (c) 2026 ls-jl.
SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

本文件是 Pb 项目的一部分。
可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。

This file is part of Pb.
Choose GNU AGPL version 3 only, or separate written authorization
from the applicable rightsholder(s), limited to the rights expressly granted.

第三方材料仍适用其原有许可。
Third-party materials remain under their respective licenses.
-->
# Pb

面向 **Linux / AArch64 HaasUI 词典笔**的 Chromium 浏览器适配工程，安装后显示为
**元素周期表**。默认直接进入全屏离线 Falcon 元素周期表，支持双指缩放与平移；
连续点击同一个 **Cr 或 Pb 五次**进入浏览器启动页，再点击启动浏览器。
元素周期表本身不启动 Chromium 引擎。现有 appId、浏览数据和更新协议路径保持兼容。

[English](README.en.md)

## 安装前请阅读

**当前浏览器没有启用 Chromium 沙箱。** 恶意页面可能读取本机数据或影响设备。
请只在受控环境中访问可信内容，不要用于日常上网、登录敏感账号或输入支付信息。
首次启动浏览器时才显示《Pb 浏览器用户条款与风险告知》，直接启动和 OTA 自动重开同样适用。
全文一屏可见时可直接同意，否则须先滑到底部。选择「不同意」返回周期表，不改变启动偏好。
旧版的「我已了解」不算同意。记录保存在本机，与诊断上传授权独立；保存失败仅本次有效。
保存成功后只在条款版本或重要风险范围变化时重新询问，普通升级不重复弹出。
项目发布与安全验收分开记录；发布不代表沙箱已启用或通过安全验收。

**带驱动的 AMR 仅适用于采用 Arm 授权 Mali GPU 的设备**，当前目标是配备
Mali-G52 的 Rockchip 词典笔。随包保留未修改的 g29p1 用户态驱动和
[原厂许可](licenses/mali/END_USER_LICENCE_AGREEMENT.txt)。选择 CPU 或 GPU 初始化失败后
回退 CPU，不会移除驱动，也不改变安装包的适用范围。非 Mali 平台请使用不含该驱动的构建。
此范围针对含专有驱动的二进制，不限制按 Pb 许可证使用或移植源码。

## 历史下载：1.1.3 公开测试版

- [下载 AMR](https://cdn.ls-jl.cn/chromium-test/1.1.3/8001237796221269.1_1_3.amr)
  · [SHA256](https://cdn.ls-jl.cn/chromium-test/1.1.3/8001237796221269.1_1_3.amr.sha256)
  · [更新说明](https://cdn.ls-jl.cn/chromium-test/1.1.3/release_note.md)
- 安装包为 AArch64，appId 为 `8001237796221269`，约 137 MB。
- 本版主要修复文本菜单点按穿透、选区误退出及相关短暂停顿，并完善按屏幕比例选择的
  键盘默认布局和窄竖屏按键宽度。已有手动选择保留。
- 本批在普通 Y02、Y07 验证四方向、CPU/GPU、键盘、重复复制粘贴、媒体与退出清理。
  其他机型的历史结果和本批范围分别记录，见 [1.1.3 验证记录](tools/KEYBOARD_113_STATUS.md)。

> 本包仍是**开发期无沙箱测试版**，不是正式安全版本。请避免用于敏感账号或不受信任的页面。
> 公开测试通道与正式通道独立，测试通道默认关闭；进入“设置 → 关于 → 更新”可主动开启。

## 浏览器能力

- **原生浏览界面**：Views/Skia 胶囊地址栏、圆形导航按钮、Tabs、菜单、中英文与主题。
- **标签和数据**：标签无固定数量上限，只保留一个活动网页；支持 Profile、历史、书签和独立站点数据。
  实际标签数量受设备资源限制，Profile 数量限制保持不变。
- **输入**：原生多点触摸、四方向映射、26 键／九宫格拼音、英文、Unicode 表情、选区和剪贴板。
  细长屏与宽屏按几何选择键盘布局，不按产品名称硬套。
- **网页工具**：临时缩放、虚拟画布比例与拖动窗口、地址栏显隐、静音和输出设备选择。
- **媒体和权限**：Mali 合成、MPP 视频适配、WebRTC 及摄像头／麦克风授权与状态管理。
  实际硬件能力取决于固件和驱动，不承诺所有 AArch64 设备均可硬件加速。
- **扩展**：原生 MV3 运行与管理、本地安装入口；不承诺任意 Chrome／Edge 扩展或厂商商店功能兼容。
- **更新与反馈**：正式／测试双通道、原生安装交接、默认关闭的诊断上传及启动页手动反馈。

## 实现与边界

dev 新增的按 Profile 代理设置与适用范围见 [代理支持](tools/PROXY_SUPPORT.md)。
旧公开包不因源码更新自动获得此能力。

当前独立化改动与验证边界见 [独立化状态](tools/CHROMIUM_STANDALONE_STATUS.md)。
设备测试工具只启动带有 `chromium-standalone-v3` 内容绑定合同的新包；合同核对
完整生产源码、引擎完成收据、JSAPI 构建收据及实际归档载荷。旧包
仍可离线查看，但不能补写标记后冒充新构建。关键源码、JSAPI 或 runtime
变更后需重新构建匹配的安装包。

浏览器使用独立 `pen_browser` Content/Views 壳、HaasUI MiniApp 全屏 `<hole>`
和合作式 Weston，保留 `evdev → Weston → Wayland → Chromium` 原生多点链路。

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
- `chromium/input-method/`：Pb 独立拼音解码器、Rime 词典、学习记录适配及来源锁。
- `chromium/tests/`：纯逻辑、原生 sanitizer、页面 fixture 和显式设备试验。
- `src/`、`jsapi/`：MiniApp 生命周期壳、键盘桥及 native JSAPI。
- `scripts/`、`tools/`：构建入口、设备矩阵及按版本记录的验收证据。
- `licenses/`、`chromium/licenses/`：上游许可原文、驱动来源和引擎许可输入。

生产启动只使用原生 `browser-supervisor`，没有 shell 启动回退。
Content Shell 仅保留为显式诊断目标，不进入 MiniApp 包。

内置键盘与候选由 Chromium Views/Skia 绘制，不引入 LVGL，不通过 Falcon 转发网页触摸坐标。
输入通过原生 `TextInputClient` 写入真实编辑目标，包括跨域 iframe；用户主动切换到官方输入法时，
沿用系统键盘桥。MiniApp 承担 hole、宿主生命周期及原生更新安装交接。
实现与验证边界见 [本地键盘说明](tools/CHROMIUM_LOCAL_KEYBOARD_STATUS.md)。

**独立扩展**：Pb Bilibili 和 Pb Douyin 已移出本仓库。两款扩展的自有代码采用
Apache-2.0，不适用 Pb 双授权；第三方依赖和图标保留各自许可。浏览器构建无需插件源码。

扩展的原生管理接口、能力查询及运行时接入边界见
[Chromium 扩展](tools/CHROMIUM_EXTENSIONS.md)。源码已接入原生 MV3 运行链路，
提供启用、禁用、重载、权限及移除管理。当前源码还提供本地目录、ZIP／CRX 包的选择和权限确认流程；
这些入口不等于 Chrome Web Store／Edge 商店集成，也不包含账号同步或扩展自动更新。
最新本地安装与安全边界见 [生产化进度](tools/PRODUCTION_SECURITY_EXTENSIONS.md)，
不将源码测试视为任意 Chrome 扩展兼容性认证。

开发源码的地址栏已迁移为原生半透明浮动胶囊：左侧菜单、右侧刷新／停止，
外侧为后退／前进及 Tabs 圆按钮；小胶囊只显示完整域名。菜单从左侧展开，
不再显示标题和上箭头行。详细交互及验证边界见
[胶囊地址栏迁移](tools/CHROMIUM_CAPSULE_TOOLBAR.md)。胶囊界面已经进入安装包；
最新包的实机结果以对应版本的验证记录为准，不用历史迁移说明代替。

菜单提供网站权限入口及状态提示点，可查看网站及摄像头/麦克风的请求、
使用、拒绝或设备错误状态，停止并阻止使用，或重置后重新请求。
也可从“菜单 → 设置 → 隐私与 Cookie → 网站权限”进入。
合法的前台请求通过原生确认框授权，不依赖额外的短时点击凭证；允许和拒绝
仅对当前文档有效，可在该页面阻止或重置。界面分别显示权限、系统前台状态
及设备错误；HTTPS、iframe 权限策略和系统输入接管限制不会被绕过。
实现和实机验证边界见 [网站权限状态](tools/CHROMIUM_SITE_PERMISSIONS_STATUS.md)。

更新入口为“菜单 → 设置 → 关于 → 更新”。应用版本来自
`package.json`，与 Chromium 内核版本分开显示。更新从
`https://cdn.ls-jl.cn/chromium/` 的三段版本目录读取；主动开启测试通道后，改从
`https://cdn.ls-jl.cn/chromium-test/` 检查。累计展示纯文本更新说明，
多 AMR 版本跳过；说明缺失不妨碍选择有效安装包。下载可取消，使用有界渐增
并发及校验后的同文件多源，随后验证包内容与 ARM64 架构。
原生安装桥按当前 Falcon 接口、实例、应用身份和验证程序的实际能力判断，
不使用机型名或固件 SHA256 白名单放行。可安装时，下载和校验后保存数据、退出 Chromium
并释放资源，由启动页交给 Falcon 安装，再回读版本和安装结果后重开。
只更新本应用；接口缺失、拒绝、释放失败或结果未知时显示原因并保留已验证包，不冒充安装成功。
当前实现与实机边界见 [原生更新桥](tools/CHROMIUM_UPDATE_BRIDGE_STATUS.md)；
诊断协议见 [更新与诊断状态](tools/CHROMIUM_UPDATE_DIAGNOSTICS_STATUS.md)。

## 构建与测试

仓库仅包含源码、补丁、配置和许可材料，不提交 AMR、ELF、KO、完整交叉 SDK、
完整 Chromium 源码或本地日志。依赖版本固定在 `package-lock.json` 和
`chromium/sources.json`；宿主工具及独立 ARM64 SDK 仍需另外准备。

```sh
npm ci
python3 -B chromium/runtime_assets.py fetch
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
自定义输出根时也要准备并校验固定版 MPP、Weston 等依赖源码；输出目录存在不代表依赖齐备。
1.1.3 的 glibc 2.31 结论来自目标 sysroot 和实际符号提供者校验，不来自构建电脑的 glibc 版本；
它也不等于已在所有 glibc 2.31 固件上实测。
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
取得。仅显式执行上述 fetch 才下载锁定的 Noto Sans SC 字体，组装时离线校验
[字体与 CA 证书](licenses/runtime-assets/NOTICES.txt)，不使用机器本地证书目录。
另见[前端来源核对](docs/licensing/frontend.md)。源码迁移不代表已重建或设备通过，
见 [源码边界](tools/REPOSITORY_SNAPSHOT.md)。

## 设备与许可

内核模块源码、补丁、配置、构建方法和逐版本对应关系统一见
[对应源码交付入口](chromium/source-delivery/README.md)。其中列出了 1.1.3 实际分发的
四个 KO、完整 GPU 源码下载及 AMR 内分配器源码的提取和核对方法。

每次用 `adb -s <serial>` 明确设备，按 [设备矩阵](tools/ADB_DEVICE_MATRIX.md)
核对架构和 SKU；不得向手机或 ARMv7 安装 ARM64 产物。测试使用独立数据
目录，结束清理本次进程、plane、转发和模块，不清用户数据。

权利明确的 Pb 原创部分可任选 **AGPL-3.0-only** 或**另行取得书面授权**。
后者仅限明确授予的范围，不是自动授权，也不限制 AGPL 路径。
仅 AGPL 路径下的受覆盖 Pb 代码享有[可移除的 Mali 链接例外 1.0](LICENSES/Pb-Mali-Linking-Exception-1.0.txt)。
该例外不授予驱动权利，不更改第三方许可，也不代表整包获准分发。
见 [LICENSE](LICENSE)、[许可说明](LICENSING.zh-CN.md)、[贡献指南](CONTRIBUTING.md)。
启动页许可入口和 `pb://licenses/` 均可离线查阅。新构建的对应源码按 AMR SHA256
而非版本号匹配，参见[交付说明](chromium/source-delivery/README.md)。
仓库内含 [Falcon SDK 部分源文件](licenses/falcon-sdk/README.md)，尚未确认完整的再分发权限。
Chromium、第三方依赖、内核及驱动代码分别遵守其上游许可，详见
[第三方许可](THIRD_PARTY_LICENSES.md) 和 `licenses/`。
1.1.3 的 [GPU 对应源码与构建材料](https://cdn.ls-jl.cn/chromium-source/1.1.3/stock-gpu-source.tar.gz)
已经公开；[源码绑定索引](https://cdn.ls-jl.cn/chromium-test/1.1.3/source-index.json)
将实际 AMR、模块和源码哈希对应起来。独立分配器的源码、构建回执和许可同时内嵌在 AMR 的
`assets/browser-runtime/share/licenses/pen-system-heap/` 中。
这些材料不取代整个产品的安全、专利、许可范围或跨机型验收，也不改写既有发布门禁。

日常开发在 `dev`，经确认的版本合入 `main`。合并源码与公开测试包不代表已创建正式 GitHub Release；
交叉编译工具链、产物和用户日志始终留在仓库外。
