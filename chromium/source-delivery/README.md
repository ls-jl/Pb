# 对应源码与内核模块

这里是 Pb 的源码交付入口。源文件继续在原有目录维护，不再复制一份驱动源码树。
本页区分当前交付和历史实验；日期较早的 companion、补丁说明不能替代当前包的对应源码。

## 本地模块交付 v2

针对哈希以 `3c1a49d7` 开头的 1.2.1 普通包，使用[新补充记录](../../docs/licensing/linked-source-3c1a49d7.md)
与[对应的 Mali 组合审查](../../docs/licensing/mali-combination-3c1a49d7.md)。
两个同版本包的交付索引、库及链接对象不可互换。应用、模块与本地补充材料需分别核验。

针对哈希以 `87d057a5` 开头的 1.2.1 普通包，另见
[FFmpeg 重链接及动态库补充](../../docs/licensing/linked-source.md)。
补充记录单独绑定原 AMR 和原 v2 索引，不修改历史包或原清单中的验收状态。

适用于已有普通包及其原始构建材料。使用 Python 3.11+，从项目根目录执行。
[打包器](../scripts/package_source_delivery.py) 不构建、不联网、不访问设备，不修改回执。
以目标 AMR 内的 AppId、版本、启动契约和运行时清单为准，不能传入另一个版本号覆盖。
[索引结构](source-index-v2.schema.json) 只描述格式；核对必须使用实际 AMR 和各项文件。

| AMR 中的实际模块 | 必需的匹配材料 |
| --- | --- |
| `gpu/modules/5.10.160/{bifrost_kbase,pen_gpu_platform,pen_gpu_power}.ko` | 固定 stock GPU 源码包、AMR 内同一份 manifest、内核 Git 对象、配置、补丁、链接材料和 helper |
| `gpu/modules/5.10.160/pen_system_heap.ko` | `share/licenses/pen-system-heap/` 下的源码包、回执、声明，以及 GPU 包内的内核、原始配置和参考 symvers |
| 仅五模块包：`gpu/modules/4.19.161/pen_system_heap419.ko` | `share/licenses/pen-system-heap419/` 下的源码包、回执、三个许可文件、内核说明和参考配置，另加精确的 4.19 上游快照 |

表内 AMR 相对路径均在 `assets/browser-runtime/` 下。4.19 的 [源码说明](../kernel-experiments/dma-heap/legacy419/README.md)
与 ABI 补丁在其 `SOURCE.tar.gz` 的 `legacy419/` 子目录，共享头文件在包根。
`reference.config` 是参考配置，不是原厂固件配置。`KERNEL-SOURCE.json` 或下载 URL 不能代替快照。
快照为 Rockchip Linux `076b562457a3a81131ae780ad8b8bf95c568af4c` 的原始 tar.gz，
SHA256 `2c145b92f4ffa3050f0801c4534757d4e680dac0955c29ccc94d381b57a31e51`。

### 生产方输入

- `AMR`：普通 AMR，旁边放配套的 `package-receipt.json`，或用 `--package-receipt` 指定。
- `KIT`：已验证的 `source-kit/` 目录，父目录中须有原始 `stock-gpu-source.tar.gz`。目录和压缩包都要核对。
- `HEAPS`：JSON 文件，形如 `{"510":"/abs/heap-stage","419":"/abs/heap419-stage"}`。
  每个构建目录须保留原始 `receipt.json`、`kernel-abi.json`、`kernel-out/.config`、
  `module/` 中的 KO、Makefile、实际编译的 C 和头文件及隐藏的 `.pen_system_heap[419].o.cmd`。
  4.19 还须保留 `kernel-out/include/generated/{autoconf.h,utsrelease.h}` 以及构建目录顶层的
  三个共享头文件、`reference.config`、`COPYING`、`GPL-2.0` 和 `Linux-syscall-note`。
- `KERNEL419`：上面的原始快照。四模块包必须同时去掉 `419` 目录映射和 `--kernel419-source` 参数。
- `OUT`：已存在父目录下的**新目录**。输入均用实际路径，不用软链接。不要把输出放进项目、源码包或构建目录。

为下面的变量设置本地路径后执行；可选参数必须在生成索引时一并传入：

```sh
python3 -B chromium/scripts/package_source_delivery.py \
  --amr "$AMR" --stock-kit "$KIT" --heap-inputs "$HEAPS" \
  --kernel419-source "$KERNEL419" --output-dir "$OUT"

python3 -B chromium/scripts/verify_source_delivery.py \
  --index "$OUT/source-index.json" --amr "$AMR" --check-current
```

打包器核对实际编译输入、审计及当前模块 pin；不按回执内的旧路径打开文件。
输出目录包含新索引、GPU 包、五模块时的内核快照和 `module-controls.tar.gz`。
后者按启动契约中的哈希打包模块源码、编译、检查、组装和装载控制文件，保留项目相对路径；
不是完整应用或 SDK。分配器的原始回执、源码、声明仍按索引在 AMR 内。AMR 本身、私有构建目录和
诊断材料不复制到输出目录。索引最后写入，不覆盖已有目录；保留打包器输出的索引 SHA256 供独立比对。

### 可选附件

| 参数 | 校验范围 |
| --- | --- |
| `--app-source /abs/project.tar.gz` | 必须包含该 AMR 启动契约 `source_inputs` 的全部路径和精确字节，允许一层项目目录前缀及额外普通文件。拒绝链接、重复路径、缺件或混用前缀。额外文件不作源码对应认定。 |
| `--sbom /abs/app.spdx.json` | SPDX 2.x JSON，`packages[]` 或 `files[]` 的 `checksums[]` 中必须有目标 AMR 的 `SHA256`。只检查绑定，不认证 SPDX 合规或依赖覆盖率。 |
| `--third-party-source /abs/component.tar.gz` | 可重复。只记录并复核实际附件的文件名、长度和 SHA256；不据此断言覆盖了某项第三方依赖的对应源码。 |

附件须为非空文件，文件名不可重复，不用 URL、私有路径清单或空占位文件代替源码。未提供的附件不写入索引。
应用源码、SBOM、第三方来源与模块核对分开报告。旧 AMR 的启动契约可能绑定了旧的脚本、许可证或本文；
应提供构建当时的应用源码，不能修改回执来使当前目录通过。

### 收件人核对

将索引和全部已列附件放在同一目录，另提供原始 AMR：

```sh
python3 -B chromium/scripts/verify_source_delivery.py --index "$OUT/source-index.json" --amr "$AMR"
```

v2 缺 AMR、缺文件、额外 KO、内核目录错误、哈希或回执不匹配均失败。收件人不需要生产方的构建目录。
`--check-current` 另核对当前工作区的模块源码、装载控制、构建脚本与 pin，不代表当前工作区的整个应用与 AMR 相同。
没有独立可信的索引或哈希时，内容比对不能认证发布者。上述检查不重建、不证明 ABI、设备行为、
整包对应源码齐备或可公开发布，也不替代启动准入。

### 本地应用源码与 SPDX 清单

在已提交的工作树中用同一份普通包、回执和独立构建材料执行。除上面的依赖外需要 Git 和 zstd。
四模块包省略 `--kernel419-source`。输出根须在项目外，已有同哈希目录不会被覆盖。

```sh
python3 -B chromium/scripts/build_source_companion.py \
  --amr "$AMR" --stock-kit "$STOCK_KIT" --heap-inputs "$HEAP_INPUTS" \
  --kernel419-source "$KERNEL419_SOURCE" --output-root "$PRIVATE_OUTPUT_ROOT"
```

结果按 AMR SHA256 存放。`pb-source.tar.zst` 包含启动契约绑定的实际源码、构建脚本、
补丁和选定的说明文件。按每一份 series 决定应用顺序，不把补丁目录中的所有历史文件都打上。
另有补丁归档、Chromium、第三方与内核索引、SPDX 2.3 JSON、构建说明和 `SHA256SUMS`。
SBOM 按实际 ZIP 成员计算 SHA1、SHA256；整包许可为 NOASSERTION，Pb 双许可仅标在符合条件的原创部分。
生成后按上节复核 `source-index.json`，并在输出目录运行 `sha256sum -c SHA256SUMS`。

这些材料用于私下核对，不等于可公开下载的完整对应源码。源归档保留实际使用的 SDK 输入；
其再分发、专有库组合、编解码器与 LGPL 所需替换或重链接材料，以及外部源码仍须单独核实。
请勿将整个目录、私有回执、日志或凭据直接上传。仓库的
[文件级来源清单](../../docs/licensing/copyright-scope.json)列出待核范围；
修改并跟踪文件后执行 `python3 -B scripts/generate_copyright_scope.py --write`，
审查差异后用 `--check` 核对，不能把生成结果当作新授权。

## 1.1.3 已公开材料

| 材料 | 入口 |
| --- | --- |
| 本版本源码索引 | [仓库副本](releases/1.1.3.json) / [与 AMR 同站公开的索引](https://cdn.ls-jl.cn/chromium-test/1.1.3/source-index.json) |
| 完整 GPU 对应源码包 | [stock-gpu-source.tar.gz](https://cdn.ls-jl.cn/chromium-source/1.1.3/stock-gpu-source.tar.gz)，253,391,074 字节 |
| 本版本 AMR | [8001237796221269.1_1_3.amr](https://cdn.ls-jl.cn/chromium-test/1.1.3/8001237796221269.1_1_3.amr) / [SHA256](https://cdn.ls-jl.cn/chromium-test/1.1.3/8001237796221269.1_1_3.amr.sha256) |
| 分配器源码与原始声明 | AMR 内 `assets/browser-runtime/share/licenses/pen-system-heap/`，包含 `SOURCE.tar.gz`、`BUILD-RECEIPT.json`、`COPYING`、`GPL-2.0` |
| 本版浏览器／安装控制源码 | [固定 Git 快照 59bba8d](https://github.com/ls-jl/Pb/tree/59bba8dd5f98b289b20b5ab918c77b083997e4b5)，包含分配器构建脚本和 `chromium/runtime/` 的装载、所有权与清理实现 |

源码包 SHA256：`5de13b4a842d132fd2a1ab32ab6f2f52cb466213eaed6df2c4738a7489309281`。
源码索引 SHA256：`1d5854ba593c738aa068018110814279261111cdb0c6bf8e27f1bf7670da472b`。
仓库内的版本索引是已公开文件的原样副本；新增版本另建索引，不修改旧文件冒充新构建。
这些 SHA256 用于内容对应，不是独立发布签名。

### 1.1.3 实际分发的四个 KO

四个模块都位于 AMR 的 `assets/browser-runtime/gpu/modules/5.10.160/`。
源码可直接取得，不要求连接词典笔或授权上传诊断数据。

| 模块 | 可编辑源码与补丁 | 匹配版本的完整材料 |
| --- | --- | --- |
| `bifrost_kbase.ko` | [driver-patches](../driver-patches/)、[driver-overlays](../driver-overlays/)、[Kbuild](../driver-module/Kbuild) | 完整 GPU 源码包；实际目标 `g17-reset-refs`，顺序以包内 `SOURCE-MANIFEST.json` 的 `patch_order` 为准 |
| `pen_gpu_power.ko` | [kernel-compat](../kernel-compat/)，由其中的 Makefile 组合供电、PM、OPP 等 helper | 同一 GPU 源码包；不要把 helper 单个 C 文件误认为完整模块源码 |
| `pen_gpu_platform.ko` | 同一 [kernel-compat](../kernel-compat/) 及 [构建控制器](../scripts/compile_g17_candidate.py) | 同一 GPU 源码包中的配置、接口和 helper 构建输入 |
| `pen_system_heap.ko` | [dma-heap](../kernel-experiments/dma-heap/)，含 Makefile、C、头文件和上游声明；[构建控制器](../scripts/build_system_heap.py) | AMR 内的精确源码和构建回执，加 GPU 源码包的内核基线、配置及参考符号材料 |

本版本没有另附 MPP、Panfrost 或通用 DMA-heap core KO。MPP 用户态库不等于分发 MPP 内核模块。
运行时借用的固件内置驱动不由本 AMR 携带，也不列成“本项目已公开的驱动”。
Mali 用户态 `libmali.so.1` 是单独的闭源授权组件，不是上述 GPL 源码包的一部分；
当前 pin 为 g29p1，见 [Mali 来源与 EULA](../../licenses/mali/README.md)。

### 1.1.3 的 GPU 完整源码包

- `reference.git`：非 Android Rockchip 内核固定提交的完整对象闭包，可离线 clone，
  不依赖旧 WPE 仓库、远端补对象或本机绝对路径。
- `chromium/driver-patches/`、`driver-overlays/`、`driver-module/`、`kernel-compat/`：
  这组三个模块的实际修改源码和构建定义。
- `config/original.config`、`mali.config`、`helper.config`：实际配置输入与生成配置。
- `build-inputs/reference.symvers`、`selected.symvers`：参考链接输入；不伪称原厂完整 ABI 证明。
- `chromium/scripts/`：对应版本的编译、链接、导出和检查控制器。
- `notices/`、`SOURCE-MANIFEST.json`、`README.md`：上游许可、逐文件清单、哈希、补丁顺序和实际构建步骤。

固定内核 revision 为 `acdf68dc443a7c9a68be769abc6cf4d85617f283`，
tree 为 `b43acf827e54177453b8097668356a9ae4fa2c03`。
工具链是 Arm GNU 10.3.1；来源、精确 archive SHA256 和依赖工具在源码包 README 中。
重建发布版本时使用包内已封存脚本，而不是假定未来仓库 HEAD 仍等于该版本。

### 1.1.3 核对与提取

本地已下载 AMR 和源码包后，用 Python 3.11+ 执行只读核对；不编译、不装载模块，
不自动访问网络，也不把大包复制进仓库：

```sh
python3 -B chromium/scripts/verify_source_delivery.py \
  --index chromium/source-delivery/releases/1.1.3.json \
  --amr /absolute/path/8001237796221269.1_1_3.amr \
  --stock-source /absolute/path/stock-gpu-source.tar.gz
```

v1 只接受已公开的原始索引字节；旧源码文件清单也只按原始分配器源码包 SHA256 选择。
单独检查索引或 GPU 包时，未提供的材料在结果中为 `false`。上述完整命令覆盖 AMR 本体、全部 KO 清单与哈希、源码包和内部 manifest、分配器源码与构建回执，
以及 GPL 文本。需要额外核对当前工作区的模块 pin、源码包 pin、分配器源码及构建脚本时加 `--check-current`；
检查历史发布材料时无需要求新工作区维持旧源码。
这不是完整 ABI、独立重建或整机合规验收。

从 ZIP 格式的 AMR 中提取分配器材料即可看到源码，不必安装应用：

```sh
mkdir allocator-source
unzip -j /absolute/path/8001237796221269.1_1_3.amr \
  'assets/browser-runtime/share/licenses/pen-system-heap/*' -d allocator-source
tar -tzf allocator-source/SOURCE.tar.gz
```

完整 GPU 包解开后，按它自己的 README 执行
`python3 -B chromium/scripts/export_g17_stock_source.py verify "$KIT"` 和重建命令。
模板 [G17_STOCK_SOURCE.md](G17_STOCK_SOURCE.md) 中的 `@...@` 由导出器替换；
不要直接把未渲染模板当成可执行命令。
分配器的通用 make 步骤在其源码 README；精确编译命令和编译器身份在 AMR 内构建回执。
固件 Image、设备导出证据不是源代码，未随源码包发布；最终原厂 ABI 校验与装载仍需
匹配设备的独立证据，不通过修改 vermagic、CRC 或系统固件来凑匹配。

## 仓库维护地图

| 范围 | 唯一维护位置 |
| --- | --- |
| Chromium 壳 / 引擎修改 | [embedder](../embedder/)、[patches](../patches/)、[sources.json](../sources.json) |
| 出屏、触摸与进程生命周期 | [platform](../platform/)、[runtime](../runtime/)、[jsapi](../../jsapi/) |
| Mali 用户态 facade / shim | [gpu](../gpu/)，当前项目自有代码采用根目录双授权；不改变厂商库许可 |
| 可选 RGA 用户态源码／头文件 | [third_party/librga](../third_party/librga/)，52 个锁定文件，包括 `im2d_api/im2d.h` 及其完整依赖；保留上游 Apache-2.0 和 DRM 头文件声明 |
| Mali KO 修改与 helper、分配器 | 上表的源码目录及 [4.19 分配器](../kernel-experiments/dma-heap/legacy419/)；不另建源码镜像 |
| 其他内核研究补丁 | [kernel-patches](../kernel-patches/)、[MPP driver patches](../mpp-driver-patches/)；其历史实验不自动进入普通包 |
| 用户态媒体及第三方来源 | [第三方许可总表](../../THIRD_PARTY_LICENSES.md)、[构建清单](../sources.json)、`licenses/` |
| 历史来源与验收记录 | `tools/`；保留原始范围和结论，不全仓替换旧日期／路径 |

`G17_SOURCE_COMPANION.md` 和早期 managed-kernel companion 是历史材料，
不是 1.1.3 原厂内核目标三个 KO 的替代交付。Panfrost 研究分支也不是本版依赖。

## 许可与后续版本

这些模块的源码按各文件保留的 GPLv2、上游版权和例外发布，不能用根目录项目许可覆盖。
`Linux-syscall-note` 仅适用于上游实际声明它的文件；`MODULE_LICENSE` 字段不能代替源码许可。
GPLv2 第 3 节要求分发目标代码时提供匹配源码的相应获取方式，源码范围包括接口和编译／安装控制脚本；
不只是放一个 `.patch` 或一个上游网址。参见 [内核携带的 GPLv2 原文](https://raw.githubusercontent.com/torvalds/linux/master/LICENSES/preferred/GPL-2.0)
和 [Linux 内核许可规则](https://www.kernel.org/doc/html/latest/process/license-rules.html)。

后续每次分发新 AMR：按实际包扫描所有 KO，保留原始许可，生成并验证新的版本索引，
将匹配源码、配置、构建与安装控制脚本随发布入口一起提供。源码链接应与二进制同样可访问，
不能退回“到开发电脑找文件”或只给内测用户取得。若新增模块，先补齐它的对应源码再分发。
本索引核对源码对应关系，不把沙箱、安全、专利或全产品许可检查写成已经通过。
