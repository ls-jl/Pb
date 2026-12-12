# Pb 1.2.1：第三方源码与重链接记录

仅针对 `07dbb437` 的 **87d057a5…961ccc25** 普通本地包。完整标识和校验值见
[配套记录](linked-source.json)。这是对原 v2 模块与应用源码交付的补充，不覆盖另一份同版本包。
[源材料总表](../../THIRD_PARTY_LICENSES.md)和[内核索引说明](../../chromium/source-delivery/README.md)
仍然适用。两套材料均未发布；不得把本地核对当作向收件人交付或公开分发审批。

## 目录

- `debian/`：55 个共享库对应 40 份精确版本的源码包。见 [Debian 来源与签名复核](debian-source.md)。
- `linked/`：Weston 10.0.1、MPP、V4L 源码原件、对应修改和构建脚本。
  3 个 Weston 库（另核对 weston 与两个模块）、3 个 MPP 库及 2 个 V4L 库按 AMR 字节核对。
  其中 Weston 基础库由 Bullseye 构建回执绑定，监督进程改动由单独的补丁与回执绑定；
  MPP 按原编译输出重做 strip 再与 AMR 比较。与 Debian 清单合计覆盖
  `assets/browser-runtime/lib/` 的 63 个普通文件，不包括 `gpu/mali/`。
  `build-controls` 相对于匹配的 Pb 源码树使用；不能用这些片段取代整个工程。
- `linked/chromium-lgpl-inputs.tar.zst`：同一次应用 108 个补丁的 Chromium 检出中，保留 Blink
  renderer、public、common、工具和其余可用文件、Speech Dispatcher 导入的头文件及 Wayland
  协议（含固定 GTK、KDE 和 wayland-protocols 三个子仓库）。排除稀疏检出未包含的
  web_tests 测试文件和一个非程序文档别名；不是 Chromium 全量检出。提供原 BUILD.gn、模板及
  接口文件，不把协议声明误认作打包了 GTK 或整个 Speech Dispatcher 程序。
- `engine/ffmpeg-ad41607c6189.tar.zst`：Chromium 固定的 FFmpeg 仓库全部 10,808 个跟踪文件。
  它是 Chromium 分支，不是同名的 ffmpeg.org 发行包。该目录保留 COPYING、CREDITS、
  BUILD.gn、Chromium 配置与源文件。选用 Chrome/linux/arm64；GPL、NONFREE、VERSION3 为 0。
  未编入 ELF 的上游可选文件仍按各自许可处理。
- `engine/ffmpeg-kit.tar.zst`：上述 FFmpeg 源码加 GN 实际命令、配置、用到的系统和 Opus 头、
  其余应用对象、归档、链接所需的 sysroot 文件、响应文件和替换工具。原 FFmpeg 静态库和
  283 个现成成员均**不在**套件中，必须由源码重建。此包含非 FFmpeg 二进制对象，
  不属于纯源码，单独核实其再分发条件。不要把整个目录直接上传。

## 独立替换验证

在可信 Linux x86-64 主机上，用 Python 3.11+、zstd、GNU tar 和固定 Chromium LLVM
`llvmorg-23-init-10931-g20b6ec66-11`（带 Clang 插件和资源头）。从同一 Chromium
revision 的 [tools/clang/scripts/update.py](https://chromium.googlesource.com/chromium/src/+/d3091a1912a6669eb7bf4afac17352c9c314b04d/tools/clang/scripts/update.py)
准备；本地无需复制整个 SDK 或在目标设备编译。工具目录至少包含 clang、ld.lld、llvm-ar、
llvm-strip，需保留工具链的相邻资源目录。按 relink.json 中的 SHA256 校验，宿主工具不随套件发布。
这不是运行匿名下载脚本的许可：先以可信渠道核对来源、补充包哈希和 AMR 哈希。

```sh
python3 -B scripts/verify_license_supplement.py --root "$SUPPLEMENT" --amr "$AMR" --companion "$COMPANION"
mkdir relink-check
tar --zstd -xf "$SUPPLEMENT/engine/ffmpeg-kit.tar.zst" -C relink-check
python3 -B relink-check/ffmpeg-kit/relink_ffmpeg.py --llvm-bin "$LLVM_BIN" --output "$PWD/stock"
```

完整性模式先逐个验证工具和输入，再重编每个 FFmpeg 对象，按原顺序构建替换库，
用原来其余的对象和库链接、strip。原版 283 个对象、未剥离程序和剥离后产物均匹配。
Clang 依赖 GCC 10 的 crtbegin.o 识别 ARM64 outline atomics，已一并收录，而不仅收录
PIE 链接所用的 crtbeginS.o。

另在**解开的副本**中改动 `source/third_party/ffmpeg/`，例如只在 libavutil/error.c 的
一条报错前加 `PB-LGPL-RELINK-CHECK: `，然后运行：

```sh
python3 -B relink-check/ffmpeg-kit/relink_ffmpeg.py --llvm-bin "$LLVM_BIN" --modified --output "$PWD/changed"
```

本次实测改动后的 ELF 含上述标记，原 ELF 没有，且两者哈希不同。此模式允许改动 FFmpeg
源码，不跳过其余已列输入校验。新添编译单元、变更依赖或替换其他库时需相应修改构建配方。
脚本只写新目录，不安装、不更改设备或旧 AMR。未做替换版实机运行或最终重打包。
生成套件的脚本见 [collect_engine_relink.py](../../chromium/scripts/collect_engine_relink.py)、
[collect_linked_sources.py](../../chromium/scripts/collect_linked_sources.py)，在可信原构建目录
用各自 `--help` 查看输入。Debian 以外的原始构建文件不从公开网络自动补齐。

## 未覆盖的义务

[LGPL 2.1 第 4、6 条](https://spdx.org/licenses/LGPL-2.1-only.html)分别涉及库本身和链接作品。
[LGPL 2.0](https://spdx.org/licenses/LGPL-2.0-only.html)与其他许可须另按具体文件判断。
FFmpeg 按静态链接处理，不以动态库搜索路径替代重链接。交付时还要检查许可原文和声明、
修改及调试条件、匹配源码的实际获取方式、对象及工具的分发权。
共享库文件来源齐备不等于用户已经能在固件上替换后运行；仍需逐项核对加载、校验、
安装和替换条件，尤其是启动完整性校验。Blink 的混合许可与生成输入仍需逐项处理，
尚未验证修改后完整重编 Blink。未证实全产品对应源码或安装信息完整性。
[Mali 组合](mali-combination.md)、[Falcon SDK](../../licenses/falcon-sdk/README.md)
和[原署名核查](chromium-attribution.md)均独立保留，不授予新的平台例外。
