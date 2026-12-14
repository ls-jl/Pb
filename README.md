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

**在有道词典笔上看元素周期表，也能用 Chromium 浏览网页。** Pb 面向运行 Linux 和 HaasUI 的 ARM64 词典笔。它不是 Android APK，也不是桌面 Chrome 的缩小版。

[快速上手](#快速上手) · [设备兼容性](#设备兼容性) · [功能](#功能) · [已知问题](#已知问题) · [从源码编译](#从源码编译) · [English](README.en.md)

> [!WARNING]
> **当前浏览器没有启用 Chromium 沙箱。** 恶意页面可能读取本机数据或影响设备。
> 请只在受控环境中访问可信内容，不要用于日常上网、登录敏感账号或输入支付信息。
> 源码公开、发布安装包和通过安全验收是三件不同的事。

## 快速上手

1. **选对包。** 先看下方机型表。用设备支持的 MiniApp 安装方式安装 `.amr`，桌面图标名为 **元素周期表**。更新前请备份重要数据，保留旧应用做覆盖更新，不要先卸载。
2. **打开周期表。** 单指拖动、双指缩放，缩放按钮旁可以切换深色模式。周期表离线可用，打开它不会启动 Chromium。
3. **进入浏览器。** 在同一个元素上连续点 **5 次**：铬 **Cr（24）** 或铅 **Pb（82）** 都可以。进入启动页后点击「启动浏览器」。常用浏览器的话，可以修改启动偏好，下次直接进入。
4. **首次进入阅读条款。** 全文一屏可见时可直接同意，否则须先滑到底部。选择「不同意」会返回周期表，保留启动偏好。直接启动和 OTA 重开也会检查条款。旧版的风险提示不能代替同意；保存失败仅本次有效，保存成功后仅在条款版本或重要风险变化时重新询问。诊断上传另行选择。

**去哪里下载？** [GitHub Releases](https://github.com/ls-jl/Pb/releases) 只列已发布版本。当前 [package.json](package.json) 为 **1.2.1**，不意味着已有同版本公开包。应用 ID 为 `8001237796221269`。GitHub 的 **Source code** 是源码，不能直接安装。

<details>
<summary>历史下载：1.1.3 公开测试版（不含后续新增功能）</summary>

[下载 AMR](https://cdn.ls-jl.cn/chromium-test/1.1.3/8001237796221269.1_1_3.amr) · [SHA256](https://cdn.ls-jl.cn/chromium-test/1.1.3/8001237796221269.1_1_3.amr.sha256) · [更新说明](https://cdn.ls-jl.cn/chromium-test/1.1.3/release_note.md) · [键盘及机型验证记录](tools/KEYBOARD_113_STATUS.md)

约 137 MB，开发期无沙箱测试版。旧版本不会因为仓库更新自动获得新功能。

</details>

## 设备兼容性

**带驱动的 AMR 仅适用于采用 Arm 授权 Mali GPU 的设备**。当前主要适配 Rockchip + Mali-G52，随包保留未修改的 g29p1 用户态驱动和[原厂许可](licenses/mali/END_USER_LICENCE_AGREEMENT.txt)。手动选择 CPU 或 GPU 不可用时回退 CPU，都不会移除包内驱动或扩大适用范围。这不限制按项目许可证移植源码。

| 设备 / 固件代号 | 已经验证到哪一步 | 使用时注意 |
| --- | --- | --- |
| X7 Pro 普通版（Y02） | 1.2.1 本地构建验证了启动、网页、键盘、WebGL2 和 H.264 视频 | 细长屏，竖屏时也可在设置里选键盘布局 |
| X7 Pro 长续航版（Y02-1） | 早期版本有独立的触摸、GPU 和网页实测；未参加上述 1.2.1 复测 | 与普通版的内核驱动和内存分配路径不同，不能套用普通版结果 |
| X7（Y01 / Orange） | 早期版本有网页、WebGL 和音频适配记录；未参加上述 1.2.1 复测 | 屏幕有裁剪和偏移，声音还要看固件输出路由 |
| SpaceX（Y07） | 1.2.1 本地构建验证了启动、网页、键盘、WebGL2 和 H.264 视频 | 横竖屏均使用停靠键盘，系统手势区留给系统 |
| X3S（CHERRY） | 1.2.1 本地构建验证了网页、键盘、g29、WebGL2 和 H.264 视频 | 没有确认可用的重力传感器接口，请手动旋转；仍需留意实屏闪烁 |

这里的“验证”只覆盖当时的机器、固件和测试场景。视频测试确认了解码出帧和全屏切换，不代表逐台听音通过。其他机型（如 P5、X6）和同名机器的其他批次暂不承诺兼容。仅有 AArch64 指令集还不够，仍需匹配 Falcon 宿主、系统库、显示和输入接口。**不要把这个包安装到手机或 ARMv7 设备上。**

[设备历史记录](tools/ADB_DEVICE_MATRIX.md) · [GPU 兼容性](tools/CHROMIUM_GPU_COMPATIBILITY_FIXES.md) · [长续航版内存调查](tools/Y02_1_GAME_MEMORY_INVESTIGATION.md)

## 功能

以下按当前源码介绍。功能名称和入口可能与历史包不同。

| 想做什么 | 怎么用 |
| --- | --- |
| 浏览和管理网页 | 胶囊地址栏、前进后退、标签、历史、书签、访客模式和独立 Profile。横屏小胶囊点一下先展开，再点地址区编辑；竖屏默认固定大胶囊。 |
| 看清被挤掉的按钮或二维码 | 从右侧短竖条向左滑，打开网页工具。可隐藏地址栏、切换手机／电脑模式、调节缩放，或切换 16:9、4:3、9:16 画布。画布过高时可拖滑轨，或打开「完整显示」。 |
| 输入和编辑 | [内置键盘](tools/CHROMIUM_LOCAL_KEYBOARD_STATUS.md)支持拼音 26 键、九宫格、英文、Unicode 表情、选区和剪贴板。也可临时切换官方输入法。 |
| 调整方向 | 可手动旋转、锁定方向；有可用传感器的机型可校准后自动旋转。弹出键盘时暂缓自动旋转。 |
| 看视频、通话 | 支持媒体播放、WebRTC、音量增益、静音和输出设备切换。通过[网站权限](tools/CHROMIUM_SITE_PERMISSIONS_STATUS.md)查看摄像头和麦克风的请求、使用与拒绝状态。硬解、采集和蓝牙取决于固件。 |
| 上传和下载 | 支持网页选择文件及文件夹。下载前确认，在 `pb://downloads/` 查看进度和文件。成品保存在 `/userdisk/Favorite/Pb-Downloads/`，退出后不在后台继续下载。 |
| 使用扩展 | 通过扩展管理页浏览扩展源，或从 `/userdisk/Favorite/` 下选择本地目录、ZIP、CRX，核对权限后安装。见 [MV3 支持范围](tools/CHROMIUM_EXTENSIONS.md)。 |
| 配置网络 | 「设置 → 网络与代理」支持系统、直连，以及手动 HTTP、HTTPS、SOCKS5 代理和连通性测试。代理按 Profile 保存，[适用范围](tools/PROXY_SUPPORT.md)不等同于整机代理。 |
| 检查更新 | 「菜单 → 设置 → 关于 → 更新」。测试通道默认关闭。正式源为 `/chromium/`，测试源为 `/chromium-test/`，均在 `cdn.ls-jl.cn`。只有当前固件支持[本应用安装桥](tools/CHROMIUM_UPDATE_BRIDGE_STATUS.md)时，才可完成安装并重开。 |

**隐私和反馈。** 设备诊断上传默认关闭，与使用条款独立。支持上传的构建可以从启动页确认后单次提交最近 2 MiB 运行记录，不会因此打开自动上传。公告、自动检查更新、更新服务器异常报告和强制门户检测是另外的网络功能，可分别关闭。详见[网络请求说明](docs/privacy/network-audit.md)。

## 已知问题

- **内存和性能。** 标签没有固定数量上限，但同一时间只保留一个活动网页。大型 WebGL 游戏、重型网站或长时间播放可能卡顿或被系统回收。浏览器能打开不等于 GPU 和硬解都已启用。
- **显示和输入。** X3S（CHERRY）曾出现肉眼可见的闪烁和整屏跳动，换用 g29 后对照测试有改善，但仅凭截图不能排除复发。部分旧固件可能缺少触摸焦点、方向或系统安装接口。
- **网站和扩展兼容性。** 不保证所有网站的登录、全屏、文件选择或受保护媒体都能工作。支持部分 MV3 扩展不等于支持 Chrome Web Store、Edge 商店、账号同步或所有扩展 API。
- **反馈问题时**，请在 [Issues](https://github.com/ls-jl/Pb/issues) 提供机型、固件、Pb 版本、横竖屏、是否开启 GPU、可公开的复现页面和操作步骤。截图先遮掉个人信息，不要提交账号、Cookie、设备序列号或完整日志。

## 源码与许可

`src/` 和 `jsapi/` 负责 MiniApp 入口和原生桥；`chromium/embedder/` 是浏览器界面和业务代码，`chromium/platform/` 与 `runtime/` 负责出屏、输入和进程管理。普通包由 `browser-supervisor` 启动，触摸走 `evdev → Weston → Wayland → Chromium`。不依赖旧 WPE 仓库，也不导入其用户数据。

**独立扩展**：Pb Bilibili 和 Pb Douyin 已移出本仓库。两款扩展的自有代码采用
Apache-2.0，不适用 Pb 双授权；第三方依赖和图标保留各自许可。浏览器构建无需插件源码。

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

## 从源码编译

**先选目标，别一开始就下载几百 GB。** 本仓库保存 Pb 自己的代码、补丁、配置和许可材料，不是 Chromium 源码镜像，也不附带整套设备 SDK、ELF 或 KO。

| 目标 | 做到哪一步 | 需要什么 |
| --- | --- | --- |
| 看代码、改启动页、跑键盘和显示逻辑测试 | 第 1 步 | Pb 仓库和主机工具，不接设备 |
| 交叉编译 ARM64 浏览器 `pen_browser` | 第 1–4 步 | 另取固定 Chromium、DEPS 依赖、上游编译工具和 sysroot |
| 做出可安装的带 g29 的 AMR | 第 1–7 步 | 还要设备 ABI 基准、交叉 SDK、Weston 资源、媒体和匹配的内核模块材料。**仅克隆公开仓库无法完成这一步** |

下文以 **x86-64 Linux、Bash、全新目录**为例。建议在同一终端按顺序执行，任何一步报错先停下。示例把所有输出放在仓库外的 `$HOME/Pb-build`；路径用绝对路径，避免空格和符号链接。脚本默认值是 `/srv/Pb-build`，不必为了编译取得 `/srv` 的写权限。

### 1. 准备主机和 Pb

推荐 Ubuntu 24.04、Python 3.11 以上、32 GiB 内存和 SSD。完整构建建议预留 250 GiB 以上，并给编译和链接留足内存。脚本的 **20 GiB 是构建期间必须留空的余量**，不是首次构建的总需求。宿主要求也可参考 [Chromium Linux 构建文档](https://chromium.googlesource.com/chromium/src/+/main/docs/linux/build_instructions.md)。

```bash
sudo apt-get update
sudo apt-get install -y git curl ca-certificates gnupg build-essential cmake ninja-build \
  clang-18 lld-18 llvm-18 meson pkg-config libglib2.0-dev libsqlite3-dev \
  python3 python3-venv python3-pip python3-pyelftools python3-pil \
  zip unzip xz-utils bzip2 file patch rsync libwayland-bin debian-archive-keyring

git clone https://github.com/ls-jl/Pb.git
cd Pb
export PB="$PWD"
git rev-parse HEAD
unset PROJECT_ROOT
export CHROMIUM_WORK_ROOT="$HOME/Pb-build"
export CHROMIUM_BUILD_ROOT="$CHROMIUM_WORK_ROOT/host"
export CHROMIUM_SOURCE="$CHROMIUM_WORK_ROOT/research/chromium/src"
export CHROMIUM_DEPS_MANIFEST="$CHROMIUM_BUILD_ROOT/logs/deps-revisions.json"
export JOBS=6 LINK_JOBS=1 THINLTO_JOBS=2
mkdir -p "$CHROMIUM_BUILD_ROOT"/{tools,logs} "$(dirname "$CHROMIUM_SOURCE")"
export CHROMIUM_NODE_ROOT="$CHROMIUM_BUILD_ROOT/bootstrap/host/node-v20.15.1-linux-x64"
CHROMIUM_SDK_ROOT="$CHROMIUM_BUILD_ROOT/bootstrap" bash scripts/prepare_host_tools.sh
source scripts/build-env.sh
node --version
npm ci
bash scripts/check_build_env.sh --host
npm run test:keyboard
npm run test:display
```

`prepare_host_tools.sh` 下载并校验 Node **20.15.1**，再由 `build-env.sh` 把它加入当前终端的 PATH。特意将 Node 放在 `host/bootstrap`，因为第 5 步的 `setup:sdk` 会拒绝覆盖已存在的 SDK 目录。不要用 `sudo npm`。保留 Pb 的 Git 历史，部分来源核对会用到旧提交。重新打开终端时，在 Pb 根目录重设上面的环境变量并重新 `source`，不用再次克隆。

### 2. 获取正确的 Chromium 源码

当前锁定 **Chromium 150.0.7871.256**，提交 [d3091a1912a6669eb7bf4afac17352c9c314b04d](https://github.com/chromium/chromium/tree/d3091a1912a6669eb7bf4afac17352c9c314b04d)。仓库地址、提交和 FFmpeg、ANGLE、WebRTC 的版本都从 [chromium/sources.json](chromium/sources.json) 读取。切换 Pb 版本后以该文件为准，**不要下载最新版 ZIP**：校验要读取每个 Git 仓库的 HEAD，单独下载主仓库也缺 [DEPS](https://github.com/chromium/chromium/blob/d3091a1912a6669eb7bf4afac17352c9c314b04d/DEPS) 中的依赖。

下面用 Chromium 的 [depot_tools](https://chromium.googlesource.com/chromium/tools/depot_tools.git) 管理依赖。在 `src` 的父目录创建 gclient 配置，把 Linux 的 x64 宿主工具和 ARM64 目标依赖一起拉下来。此步还需要能访问 Google 的 Git、CIPD 和工具下载服务，只能访问 GitHub 时不能同步完整。

```bash
cd "$PB"
UPSTREAM=$(node -p 'require("./chromium/sources.json").chromium.url')
REV=$(node -p 'require("./chromium/sources.json").chromium.revision')
git clone https://chromium.googlesource.com/chromium/tools/depot_tools.git \
  "$CHROMIUM_BUILD_ROOT/tools/depot_tools"
export PATH="$CHROMIUM_BUILD_ROOT/tools/depot_tools:$PATH"
(
  set -e
  cd "$(dirname "$CHROMIUM_SOURCE")"
  gclient config --spec="solutions = [{'name':'src','url':'$UPSTREAM','managed':False,'deps_file':'DEPS'}]
target_os = ['linux']
target_cpu = ['x64','arm64']"
  git init src
  git -C src remote add origin "$UPSTREAM"
  git -C src fetch --depth=1 origin "$REV"
  git -C src checkout --detach FETCH_HEAD
  test "$(git -C src rev-parse HEAD)" = "$REV"
  gclient sync --nohooks --no-history --revision "src@$REV" \
    --output-json="$CHROMIUM_DEPS_MANIFEST"
  src/build/install-build-deps.sh --arm
  gclient runhooks
)
```

安装主机依赖时请先查看上游脚本提示。`gclient sync` 中断后，在同一父目录重跑同步及后续命令即可，**不要重新初始化已有仓库**。如果依赖检查失败，先解决网络或版本问题；不要手写 `deps-revisions.json`。

```bash
cd "$PB"
python3 -B chromium/build-support/audit_deps.py \
  --source "$CHROMIUM_SOURCE" --manifest "$CHROMIUM_DEPS_MANIFEST"
cat "$CHROMIUM_SOURCE/chrome/VERSION"
mkdir -p "$CHROMIUM_BUILD_ROOT/tools/gn"
install -m 755 "$CHROMIUM_SOURCE/buildtools/linux64/gn" "$CHROMIUM_BUILD_ROOT/tools/gn/gn"
"$CHROMIUM_BUILD_ROOT/tools/gn/gn" --version
```

应看到 `checked` 大于 0、`failures` 为空。GN 使用刚才同步的版本，不要用发行版里不匹配的 GN。若 hooks 未装齐 ARM64 sysroot，在 `src` 内执行 `python3 build/linux/sysroot_scripts/install-sysroot.py --arch=arm64`。这里是 **Chromium 引擎**的 sysroot，不是下文原生组件使用的 Debian SDK。

### 3. 应用 Pb 的补丁

**只对干净的上游 checkout 执行一次。** 下面先核对所有版本，再按各自 `series` 的顺序打补丁。保留为未暂存修改，不在上游执行 `git add` 或提交。不要再手动叠加其他 Rockchip 补丁。

```bash
cd "$PB"
python3 - <<'PY'
import json, os, subprocess
from pathlib import Path

pb = Path.cwd() / "chromium"
src = Path(os.environ["CHROMIUM_SOURCE"])
spec = json.loads((pb / "sources.json").read_text())
repos = [(src / name, item["revision"], pb / item["patch_series"])
         for name, item in spec["patched_dependencies"].items()]
repos.append((src, spec["chromium"]["revision"], pb / "patches/series"))
for repo, rev, series in repos:
    head = subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip()
    if head != rev:
        raise SystemExit(f"{repo}: expected {rev}, got {head}")
    for args in ([], ["--cached"]):
        subprocess.run(["git", "-C", repo, "diff", "--quiet", "--ignore-submodules", *args], check=True)
for repo, rev, series in repos:
    for name in series.read_text().splitlines():
        subprocess.run(["git", "-C", repo, "apply", series.parent / name], check=True)
PY
python3 -B chromium/verify_source.py "$CHROMIUM_SOURCE"
```

最后应看到 `Patch replay matches` 和三个 `Dependency replay matches`。这个检查会在临时索引中重放补丁，不会替你修改源码。当前版本分别是 Chromium 108 个补丁、FFmpeg 1 个、ANGLE 和 WebRTC 各 2 个。依赖审计只比较 HEAD；即使全部通过，旧工作树也可能还留着另一版补丁。若校验失败，先用 `git -C "$CHROMIUM_SOURCE/third_party/ffmpeg" status --short` 等命令检查报错的仓库，保留自己的改动，换干净的源码树重试，不要反复叠加补丁。

日常修改浏览器界面请编辑本仓库的 `chromium/embedder/`，不要改生成的 `src/pen_browser/`。

### 4. 编译并确认引擎

```bash
cd "$PB"
df -h "$CHROMIUM_WORK_ROOT"
npm run build:engine
OUT="$CHROMIUM_SOURCE/out/dictpen-arm64"
file "$OUT/pen_browser" "$OUT/pen_state" "$OUT/pen-update-verify"
npm run build:test-host
```

`build:engine` 自动同步 Pb 的 overlay，使用 [args.gn](chromium/args.gn) 生成 Ninja 配置，构建生产目标，不需要执行上游的 `autoninja chrome`。三个程序应为 **ARM aarch64**。可查看 `$CHROMIUM_PEN_ROOT/logs/gn.log` 和 `ninja.log`；内存不足先降低 `JOBS`，不要在同一目录开第二个 Ninja。`build:test-host` 用于主机测试，不能与引擎并行构建。

到这里拿到的是 **浏览器引擎，不是能安装的 AMR**。如果只研究网页渲染、Views 或 Chromium 补丁，可以停在这里。

### 5. 准备词典笔 SDK 和平台资源

**先清点这些仓库外的输入。** 下表中的 `$INPUT` 是你自己整理的材料目录，不是另一个需要克隆的项目。缺少固件或模块材料时，仍可以完成前面的引擎开发；请不要用空目录、随意找来的系统库或改过的校验清单代替。

| 放在 `$INPUT/` 下面的名字 | 从哪里取、用来做什么 |
| --- | --- |
| `aarch64--glibc--stable-2018.11-1.tar.bz2` | [Bootlin AArch64 工具链归档](https://toolchains.bootlin.com/downloads/releases/toolchains/aarch64/tarballs/)，须解出同名目录和 `bin/aarch64-buildroot-linux-gnu-gcc`、`g++`、`patchelf`。核对来源和摘要后再解压。 |
| `libstdc++.so.6.0.29`、`firmware/` | 从有权使用的目标固件或配套 SDK 取得真实 ARM64 库；`firmware/` 是按固件目录结构组织的只读 ABI 基准，不是编译电脑的 `/usr/lib`。详见 [ABI 检查程序](chromium/check_firmware_abi.py)。 |
| `device-stage/` | 与当前平台匹配的基础资源：`fonts/`、`share/`、`etc/`、`licenses/` 和 `weston.ini`。由 [Weston 构建脚本](chromium/glibc231_weston.py) 读取，`setup:sdk` **不会生成**这批文件。 |
| `heap510/`、`heap419/` | 匹配内核的两套独立分配器构建目录，包含源码和构建回执。参见 [5.10 输入](chromium/system_heap_inputs.py)、[4.19 输入](chromium/legacy_heap_inputs.py) 和[内核对应源码](chromium/source-delivery/README.md)。 |
| `stock-link/`、`stock-helper/`、`stock-source/` | 同一批次的 Mali 链接回执、配套 helper 回执及源码套件（保留旁边的原始归档）。单独几个 KO 不够，不能混用 1.1.3 的材料和新包回执。 |
| `compat-src/`、`compat-dev/` | X3S（CHERRY）兼容库用的 NSPR、systemd 等源码和开发包。按 [glibc229_sources.json](chromium/glibc229_sources.json) 的文件名和 SHA256 从 [Debian 快照](https://snapshot.debian.org/) 核对。 |

先建立基础 SDK，再切换到本项目原生组件使用的 Bullseye 环境。不要在执行 `setup:sdk` 之前把 `DEB_SYSROOT` 指向 Bullseye，否则会把两套库混在一起。

```bash
cd "$PB"
export INPUT="$HOME/Pb-inputs"
export BR_TOOLCHAIN_ARCHIVE="$INPUT/aarch64--glibc--stable-2018.11-1.tar.bz2"
export DEVICE_CXX_SOURCE="$INPUT/libstdc++.so.6.0.29"
test -s "$BR_TOOLCHAIN_ARCHIVE" && test -s "$DEVICE_CXX_SOURCE"
npm run setup:sdk
bash scripts/prepare_glibc231_sdk.sh
export DEB_SYSROOT="$CHROMIUM_WORK_ROOT/glibc231/sysroot"
export FULL_PREFIX="$DEB_SYSROOT/usr"
export CHROMIUM_WESTON_RUNTIME="$INPUT/device-stage"
install -Dm755 "$(command -v wayland-scanner)" \
  "$CHROMIUM_SDK_ROOT/host/packages/usr/bin/wayland-scanner"
npm run check:build
python3 -B chromium/runtime_assets.py fetch
```

预检应显示 `Build environment preflight passed`。若提示缺少 Bullseye 密钥，确认 `/usr/share/keyrings/debian-archive-bullseye-automatic.gpg` 可读。不要关闭 APT 签名校验。`runtime_assets.py fetch` 获取锁定的字体资源，不负责下载交叉工具链。SDK 路径优先级见[独立 SDK 说明](tools/CHROMIUM_SDK_INPUTS.md)，旧记录中的目录名以当前 [build-env.sh](scripts/build-env.sh) 为准。

### 6. 编译 Weston、JSAPI、媒体与 GPU

从 Debian 源码池取 Weston 10.0.1 和 v4l-utils 1.22.1。MPP 用 `sources.json` 的固定分支和提交，而不是最新主线。以下步骤按首次构建编写，已有输出时请保留原件，另选空输出目录。

```bash
cd "$PB"
SRC="$CHROMIUM_PEN_ROOT/sources"
mkdir -p "$SRC"
(
  set -e
  cd "$SRC"
  curl -fLO https://deb.debian.org/debian/pool/main/w/weston/weston_10.0.1.orig.tar.gz
  curl -fLO https://deb.debian.org/debian/pool/main/v/v4l-utils/v4l-utils_1.22.1.orig.tar.bz2
  sha256sum -c - <<'SHA'
b1957a11a40ceee33c79f9a6f575283953c4d9d746d1c5e7a0ad2de8cd3415c8  weston_10.0.1.orig.tar.gz
65c6fbe830a44ca105c443b027182c1b2c9053a91d1e72ad849dfab388b94e31  v4l-utils_1.22.1.orig.tar.bz2
SHA
)
git clone --single-branch -b "$(node -p 'require("./chromium/sources.json").mpp.branch')" \
  "$(node -p 'require("./chromium/sources.json").mpp.url')" "$SRC/mpp"
git -C "$SRC/mpp" checkout --detach "$(node -p 'require("./chromium/sources.json").mpp.revision')"

W="$CHROMIUM_WORK_ROOT/glibc231"
python3 -B chromium/glibc231_weston.py "$W" --jobs "$JOBS"
export CHROMIUM_WESTON_RUNTIME="$W/weston/runtime"
export CHROMIUM_WESTON_HEADERS="$W/weston/headers"
export WESTON_SOURCE="$W/weston/source"
export CHROMIUM_PLATFORM_OUTPUT="$CHROMIUM_PEN_ROOT/platform-stage"
export JSAPI_STAGE="$CHROMIUM_PEN_ROOT/stage/jsapi/libjsapi_browser.so"
npm run build:platform
npm run build:jsapi
file "$JSAPI_STAGE"
```

编译视频和 GPU 组件。用 `tee` 留下各阶段实际输出路径，不需要猜测候选目录的随机后缀。

```bash
cd "$PB"
set -o pipefail
RUN=$(mktemp -d "$CHROMIUM_PEN_ROOT/assembly.XXXXXXXX")
python3 -B chromium/build_direct_mpp.py | tee "$RUN/decoder.log"
DEC=$(sed -n 's/^DIRECT_MPP_CANDIDATE=//p' "$RUN/decoder.log" | tail -1)
test -d "$DEC"
python3 -B chromium/build_mpp_encoder.py --decoder-candidate "$DEC" | tee "$RUN/encoder.log"
ENC=$(sed -n 's/^MPP_ENCODER_CANDIDATE=//p' "$RUN/encoder.log" | tail -1)
python3 -B chromium/prepare_media.py | tee "$RUN/media.log"
MEDIA=$(sed -n 's/^CHROMIUM_MEDIA_STAGE=//p' "$RUN/media.log" | tail -1)
test -d "$ENC" && test -d "$MEDIA"
export GPU_BUILD_SOURCE="$RUN/gpu-build"
export GPU_RUNTIME_DESTINATION="$RUN/gpu-stage"
npm run build:gpu-helpers
npm run stage:gpu
```

GPU 脚本根据 [Mali 来源锁](licenses/mali/source.json) 获取并校验 g29p1。它生成 `libpen-mali-gbm-compat.so` 和 `pen-gpu-probe`，**不生成**表中的内核模块。若 Debian 镜像已移走旧版本，按同名文件从快照取回并核对摘要，不要改成新版本绕过校验。

### 7. 组装、校验并打包

下例对应含 g29、两代分配器、直接 MPP 及旧固件兼容库的本地构建。旧版 systemd 需要 Meson **0.56.2**。独立安装到本次输出目录，`--meson` 指向包含 `mesonbuild/` 的目录，不是可执行文件。

```bash
cd "$PB"
python3 -m pip install --target "$RUN/meson056" "meson==0.56.2"
python3 -B chromium/glibc229_libraries.py --root "$RUN/compat" \
  --sources "$INPUT/compat-src" --development "$INPUT/compat-dev" \
  --sysroot "$DEB_SYSROOT" --meson "$RUN/meson056" --jobs "$JOBS"
python3 -B chromium/engine_license_audit.py --source "$CHROMIUM_SOURCE" \
  --root "$CHROMIUM_PEN_ROOT" --output "$RUN/notices" --report "$RUN/notices.json" \
  --metadata-profile "$PB/chromium/licenses/engine-metadata-d309-privacy.json"
```

组装使用 `pen_browser` 和合作式 Weston。`--private` 表示本地组装，不是发布许可。请逐步确认上一条命令成功再继续：

```bash
mkdir "$RUN/scratch"
npm run assemble:runtime -- --variant gpu-private \
  --gpu-stage "$GPU_RUNTIME_DESTINATION" \
  --native-system-heap "$INPUT/heap510" --native-system-heap419 "$INPUT/heap419" \
  --stock-gpu-link "$INPUT/stock-link" --stock-gpu-helper "$INPUT/stock-helper" \
  --stock-gpu-source "$INPUT/stock-source" \
  --direct-mpp "$DEC" --mpp-encoder "$ENC" --media-stage "$MEDIA" \
  --engine-notices "$RUN/notices" --staging-root "$RUN/scratch" \
  --glibc229-libraries "$RUN/compat/candidate" \
  --firmware-abi-sysroot "$INPUT/firmware" | tee "$RUN/assemble.log"
RUNTIME=$(tail -1 "$RUN/assemble.log")
test -d "$RUNTIME"
npm run verify:runtime -- "$RUNTIME"
python3 -B chromium/check_firmware_abi.py --runtime "$RUNTIME" \
  --sysroot "$INPUT/firmware" --jsapi "$JSAPI_STAGE"
npm run build -- --runtime "$RUNTIME" --jsapi "$JSAPI_STAGE" \
  --package-root "$RUN/packages" --without-log-upload
find "$RUN/packages" -type f -name '*.amr' -exec sha256sum {} \;
```

按当前版本，查找 `8001237796221269.1_2_1.amr`。`--without-log-upload` 明确禁用日志上传，不影响普通浏览。自行部署日志服务时才使用仓库外的 `--log-upload-token-file`（权限 `0600`），不要把凭据写进源码或命令行参数值。打包不会自动安装或发布。

### 遇到问题时

| 现象 | 先检查 |
| --- | --- |
| `PROJECT_ROOT belongs to another checkout` | 新开终端，回到正确的 Pb 目录，执行 `unset PROJECT_ROOT` 后重新配置第 1 步的变量。 |
| `Patch replay` 失败或 HEAD 不一致 | 对照 `sources.json`，主仓库和三个依赖都必须对上。确认没有在应用补丁后又同步或暂存上游文件。 |
| GN 找不到、依赖未同步 | 检查 `gclient runhooks` 是否成功、`CHROMIUM_SOURCE` 是否指向含 `DEPS` 的 `src` 本身，以及第 2 步 GN 安装路径。 |
| 预检缺少 `pyelftools` 或 `wayland-scanner` | 核对当前 `python3` 能否 `import elftools`，检查 `$CHROMIUM_SDK_ROOT/host/packages/usr/bin/wayland-scanner` 是可在宿主执行的程序。 |
| 运行时、ABI、许可或源码指纹校验失败 | 先看首个报错的输入，重新构建对应组件。不能用另一版的收据、库或修改旧 manifest 来代替。 |
| 想跑完整源码回归 | 完成主机测试依赖及相应 SDK 准备后执行 `npm test`；更新和原生内存检查另有 `npm run test:updates`、`npm run test:sanitizers`。主机通过不等于真机通过。 |

进一步阅读：[Chromium 工程说明](chromium/README.md) · [对应源码与离线重建](docs/licensing/source-delivery-offline.md) · [贡献指南](CONTRIBUTING.md)。日常开发在 `dev`，经确认的版本合入 `main`。
