# Pb 1.2.1 · 3c1a49d7 私有源码与重链接补充

2026-12-13。只适用于 `8001237796221269.1_2_1.amr`，
SHA256 `3c1a49d7712557e803c3f8166bfd371db79dbeedf0eb84c6a9c2e8f6561fa051`。
打包提交 `4dcf1138`，应用源码交付提交 `b7c09e4f`，配套 `source-index.json` 的
SHA256 为 `405f88c3103da541e7a3519438cb0f79c6956812c4dceed8eefeb0c037c13308`。
不能用同版本 `87d057a5` 包的旧索引或 FFmpeg 套件替代。旧记录保留。

**仅供内部复核。** 本目录含目标文件、sysroot 文件和工具输入，尚未核实它们能否单独再分发。
先通过可信途径核对两个材料目录和 AMR 的来源及哈希，再解包、运行任何构建命令。
SHA256 不是发布签名。不要直接上传整个目录。以下均不改原 AMR，不安装目标程序。

## 先验证

从含本次工具及记录的 Pb 工程运行。`AMR` 指向普通包；`COMPANION` 指完整 v2 目录；
`SUPPLEMENT` 指本目录。三者均使用绝对路径。旧包和新包都必须分别验证。

```sh
python3 -B scripts/verify_license_supplement.py --root "$SUPPLEMENT" --amr "$AMR" --companion "$COMPANION"
python3 -B chromium/scripts/verify_source_delivery.py --index "$COMPANION/source-index.json" --amr "$AMR" --check-current
```

第一条核对固定记录、校验和清单、AMR 中的实际文件、FFmpeg 源码、重链接输入与原生对象清单；
第二条核对应用源码、模块和 SBOM。两者不代替重编译。详细机器记录在仓库
`docs/licensing/linked-source-3c1a49d7.json`。重新构建 AMR 后要重新生成证据，不可更新旧包回执。

## FFmpeg

- Chromium `d3091a1912a6669eb7bf4afac17352c9c314b04d` 的 [FFmpeg 分支](https://chromium.googlesource.com/chromium/third_party/ffmpeg/+/ad41607c61898cf7150e0fb20fe4bbabd44922a3/)
  固定在 `ad41607c61898cf7150e0fb20fe4bbabd44922a3`；独立归档
  `engine/ffmpeg-ad41607c6189.tar.zst` 含全部 10,808 个跟踪文件、声明、配置和构建文件。
  编译配置为 Chrome/linux/arm64，GPL、NONFREE、VERSION3 配置值均为 0。**这不是逐文件许可结论**。
- `engine/ffmpeg-kit.tar.zst` 含相同源码、真实 283 条编译命令和原始对象哈希、LLD 响应文件、
  非 FFmpeg 对象、输入库和头文件。没有原始 FFmpeg 静态库或预编译 FFmpeg 对象。编译器、归档器、
  链接器和 strip 需要 Chromium 对应的 LLVM `llvmorg-23-init-10931-g20b6ec66-11`，保留同套
  Clang 插件和资源头。参考[固定版工具清单](https://chromium.googlesource.com/chromium/src/+/d3091a1912a6669eb7bf4afac17352c9c314b04d/tools/clang/scripts/update.py)。
- 在 Linux x86-64 上准备 GNU tar、zstd、Python 3.12；`LLVM_BIN` 为该工具链 bin 绝对路径。
  用空的 `WORK` 目录，每次使用未存在的输出目录。建议解包和试验留至少 8 GiB。
  默认最多六个编译、一个链接。重链接不依赖原 Chromium 构建目录或随包 Mali 二进制。

```sh
tar --zstd -xf "$SUPPLEMENT/engine/ffmpeg-kit.tar.zst" -C "$WORK"
python3 -B "$WORK/ffmpeg-kit/relink_ffmpeg.py" --llvm-bin "$LLVM_BIN" --output "$WORK/stock"
```

本次 283 个对象、未剥离及剥离后的程序全部复现，后者 SHA256
`f81d75e7e6e06cd1c21cb6d71da795bbc1278b31c5817d6291a331f690b02ca3`。
在另一份干净解包副本的 `source/third_party/ffmpeg/libavutil/error.c` 将
`Generic error in an external library` 前加 `PB-3C1A49D7-LGPL-RELINK: `，
再用 `--modified` 和另一输出目录。验证标记只在改动版出现。此模式只放开 FFmpeg 目录内的改动，
不替换命令集，改动编译单元集合需修改配方。见 `review/stock-relink.json` 和 `review/modified-relink.json`。

## 其他 Chromium 输入

`linked/chromium-lgpl-inputs.tar.zst` 含同一补丁检出的 Blink、Speech Dispatcher 接口及 Wayland
协议原始材料，28,841 个文件，含 3 个固定子仓库，108 个 Chromium 补丁已经核对。
不含稀疏检出的 web_tests 和一个文档别名；不是整个 Chromium 源码。
`engine/lgpl-objects.tar.zst` 另附 Ninja 记录的原生依赖、实际生成的源文件/头文件、目标头、
编译参数、模块定义和替换工具。覆盖 FFmpeg 套件内 Blink 9,102、Wayland 协议 37、
Speech Dispatcher 加载器 1，共 9,140 个 C/C++ 对象，不表示每个对象都适用 LGPL。
Clang 系统模块由匹配工具链的资源头重建。输入不足、原版对象或最终程序不同应停止核对。

```sh
tar --zstd -xf "$SUPPLEMENT/engine/lgpl-objects.tar.zst" -C "$WORK"
python3 -B "$WORK/lgpl-objects/relink_lgpl.py" --kit "$WORK/ffmpeg-kit" \
  --llvm-bin "$LLVM_BIN" --output "$WORK/other-stock" \
  --object obj/third_party/blink/renderer/core/core/html_div_element.o \
  --object obj/third_party/speech-dispatcher/speech-dispatcher/libspeechd.o \
  --object obj/third_party/wayland-protocols/gtk_primary_selection_protocol/gtk-primary-selection-protocol.o \
  --object obj/third_party/wayland-protocols/org_kde_kwin_appmenu/appmenu-protocol.o \
  --object obj/third_party/wayland-protocols/xdg_shell_protocol/xdg-shell-protocol.o
```

本次五个对象和最终程序与原版一致。独立副本中修改 `lgpl-objects/source/third_party/blink/renderer/core/html/html_div_element.cc`
的 `"middle"` 为 `"pb3c1a49d7-lgpl-middle"`；用 `--modified`、新输出路径和
`review/blink-modified.json` 的 `selected` 列表逐项传 `--object`。39 个对象中
37 个协议对象和加载器保持一致，仅该 Blink 对象发生变化，标记随之进入新程序。
原生重链接仍从源码重编并校验 FFmpeg；不允许改原生对象或其他未授权输入。
对头文件、生成器或 ABI 的更改应更新生成物并重编所有受影响单元，不能仅替换一个文件。
`--all` 可请求全量 C/C++ 重建，本次未执行；没有验证 Rust、全部生成器和任意 Chromium 修改可重建。
如需要重新采集，使用仓库中的 `chromium/scripts/collect_{engine_relink,linked_sources,lgpl_objects}.py`，
以及 `collect_debian_sources.py`。`review/` 中的采集程序仅为构建记录，需要对应工程依赖。

## 共享库和 MPP

- 重新核对普通 `lib/` 的 63 个文件：50 个来自 42 个锁定的 Debian arm64 二进制包，
  5 个来自源码兼容构建。经 Bullseye 签名索引与 .dsc 核对的 40 份源码包位于 `debian/`；
  按 `manifest.json` 的 `libraries → origin.source` 查找精确版本和源文件。无联网回退。
  提供原件、Debian 修改及 2.29 兼容补丁，不对每个二进制都声称独立重编通过。
- 其余 8 个为 Weston 3、MPP 3、V4L 2。`linked/` 含原始归档、Pb 修改和匹配构建输入，
  另核对 weston 及两个 Weston 模块。新包的 weston 与 libexec_weston 不沿用历史哈希。
  不包含专有 Mali 用户态库的源码。`build-controls` 片段需配合应用源码。
- 以下命令从 `mpp-original.tar.gz` 重新构建 MPP 和两个适配器。还需 Debian 11 ARM64 sysroot、
  Buildroot GCC 2018.11-1、Clang/LLD 18、CMake、Ninja、Git 与支持非特权用户命名空间的 bubblewrap。
  `SYSROOT`、`GCC_ROOT` 分别为上述 sysroot 和交叉 GCC 工具链根目录；strip 使用第一节固定 LLVM。
  使用临时隔离目录复现 `__FILE__` 和 CMake 库搜索路径长度，不读取宿主原构建路径。

```sh
python3 -B "$SUPPLEMENT/review/rebuild_linked_mpp.py" --linked "$SUPPLEMENT/linked" \
  --sysroot "$SYSROOT" --gcc "$GCC_ROOT" --llvm-strip "$LLVM_BIN/llvm-strip" --output "$WORK/mpp"
```

三库原样重建一致。再用新目录和 `--patch "$SUPPLEMENT/review/test-mpp-message.patch"`，
仅 librockchip_mpp.so.1 改变，测试文案进入目标库，两个适配器不变。原始 AMR 不被修改。
这些主机检查没有将替换库装入正式包、在设备启动或验证用户有无需额外授权的替换途径。
设备加载、完整性检查、修改调试权利、实际可用的工具链和交付机制仍需单独审查，不能靠删除校验解决。

## 不能略过的许可差异

1. 原包 `libavutil/aarch64/crc.S` 与[旧上游文件](https://raw.githubusercontent.com/FFmpeg/FFmpeg/5085432f8b8ad73b77f137cffe67566d95293fba/libavutil/aarch64/crc.S)
   字节一致，头部写 GPL-2.0-or-later。选中了 crc.o，原未剥离文件中三项 CRC 符号及和包内相同的
   .text 已核对。[上游更正](https://github.com/FFmpeg/FFmpeg/commit/2f2d6f21eb194ff127344c3b0d038f5069182cfa)
   说明旧文件头有误。更正版还含实现变化。`review/upstream-crc-2f2d6f2.S` 在独立副本替换后重编通过，
   哈希不同；它不是当前 AMR 的源码。须确认对旧版本、全体相关权利人的适用性或采用经审查的修正版本重建。
2. [Rockchip 上游更正](https://github.com/rockchip-linux/mpp/commit/0367f64d7711dff826b39768cc6b82846bf15f75)
   给 12 个解码文件恢复 FFmpeg 署名和 LGPL-2.1-or-later。原包固定 b29e4b79 更早，6 个 C 文件在编译清单中。
   原样源码、后续补丁与逐文件哈希分列；不能把更正补丁直接套用到旧版本并假定全部适用。
   需核对同源范围及应补的署名和条款，不能仅看 MPP 根目录的 Apache/MIT。
3. Blink 按文件核对。其 [base64.cc](https://raw.githubusercontent.com/chromium/chromium/d3091a1912a6669eb7bf4afac17352c9c314b04d/third_party/blink/renderer/platform/wtf/text/base64.cc)
   写明版本 2，不推定可直接升级为 LGPLv3。[LGPL 2.0](https://spdx.org/licenses/LGPL-2.0-only.html)
   和 [LGPL 2.1](https://spdx.org/licenses/LGPL-2.1-only.html) 的 §6 条件需分别核对。
   `review/` 含许可证、GCC 运行库例外、出处、上游补丁和复测记录，不对任何旧副本重新授权。
   材料核对不等于全部第三方源码、再分发条件、专利、签署或安装信息已获确认。
