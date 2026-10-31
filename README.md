# Chromium YDP

[English](README.en.md)

面向 ARM64 词典笔的 Chromium 浏览器适配工程：独立 `pen_browser`
Content/Views 壳、HaasUI MiniApp 全屏 `<hole>`、合作式 Weston、系统键盘、
多机型旋转，以及 Mali/MPP 适配。

本仓库以当前 Chromium 工作文件建立全新历史，不包含旧 WPE 仓库提交。
它是独立开发仓库，不会替换原 WPE 包或迁移用户 Cookie。
当前验收范围和未完成事项见 [适配门禁](tools/CHROMIUM_ADAPTATION_GATES.md)，
不能把历史测试记录当成当前所有设备均已通过。

## 目录

- `chromium/embedder/`：生产 Content/Views 壳的唯一可编辑源码。
- `chromium/patches/`、`dependency-patches/`：固定 Chromium 及依赖版本的补丁。
- `chromium/platform/`、`runtime/`：合作式出屏、输入和原生 supervisor。
- `chromium/tests/`：纯逻辑、原生 sanitizer、页面 fixture 和显式设备试验。
- `src/`、`jsapi/`：MiniApp 生命周期壳、键盘桥及 native JSAPI。
- `scripts/`、`tools/`：构建入口、设备矩阵及按版本记录的验收证据。
- `wpe-drm/`：暂保留的共享模块和旧实现源码；部分 Chromium 输入、GPU
  组装和回归测试仍使用它。保留源码不代表打包 WPE 引擎。

## 构建与测试

仓库仅包含源码、补丁、配置和许可材料，不提交 AMR、ELF、KO、SDK、
完整 Chromium 源码或本地日志。依赖版本固定在 `package-lock.json` 和
`chromium/sources.json`；宿主工具及独立 ARM64 SDK 仍需另外准备。

```sh
npm ci
npm test
npm run build:engine
npm run build:platform
```

默认构建根为 `/srv/wpe-build`，并发 6、链接并发 1。
可设置 `CHROMIUM_SOURCE`、`CHROMIUM_PEN_ROOT` 和 `JOBS`；新构建应使用
独立 worktree/输出目录，不覆盖原项目的已验收产物或修改旧 manifest。
宿主辅助脚本已纳入 `chromium/build-support/`。`CHROMIUM_BUILD_ROOT` 指向
独立工具和缓存目录，`CHROMIUM_DEPS_MANIFEST` 指向 gclient 同步时生成的
实际依赖 revision 清单；这些外部 SDK/checkout 输入不随仓库提交。
完整步骤及所需输入见 [Chromium 构建与组装说明](chromium/README.md)。

```sh
npm run assemble:runtime -- --variant cpu-clean
npm run verify:runtime -- /absolute/path/to/assembled-runtime
npm run build -- --runtime /absolute/path/to/assembled-runtime \
  --jsapi /absolute/path/to/libjsapi_browser.so \
  --package-root /absolute/path/to/package-output
```

组装和打包仍强制校验真实二进制、ABI、依赖及输入指纹；`npm test` 是源码
回归，不代表已构建或通过设备验收。测试 appId 为 `8001779591038450`，
不要覆盖旧 WPE appId `8001779591038449`。GPU 组装需显式提供合格输入，
不会因为仓库私有就绕过驱动、源码绑定或发布门禁。

## 设备与许可

每次用 `adb -s <serial>` 明确设备，按 [设备矩阵](tools/ADB_DEVICE_MATRIX.md)
核对架构和 SKU；不得向手机或 ARMv7 安装 ARM64 产物。测试使用独立数据
目录，结束清理本次进程、plane、转发和模块，不清用户数据。

原有许可原文和 notices 保留。项目原创代码见 [LICENSE](LICENSE)，
Chromium、WebKit、内核及驱动代码分别遵守其上游许可，详见
[第三方许可](THIRD_PARTY_LICENSES.md) 和 `licenses/`。
私有仓库不等于公开发布批准，也不改变开发期沙箱例外和 GPU 包的现有门禁。
