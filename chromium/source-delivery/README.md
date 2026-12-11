# 对应源码与内核模块

这里是 Pb 的源码交付入口。源文件继续在原有目录维护，不再复制一份驱动源码树。
本页区分当前交付和历史实验；日期较早的 companion、补丁说明不能替代当前包的对应源码。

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

## 四个实际分发的 KO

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

## 完整源码包里有什么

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

## 核对与提取

本地已下载 AMR 和源码包后，用 Python 3.11+ 执行只读核对；不编译、不装载模块，
不自动访问网络，也不把大包复制进仓库：

```sh
python3 -B chromium/scripts/verify_source_delivery.py \
  --index chromium/source-delivery/releases/1.1.3.json \
  --amr /absolute/path/8001237796221269.1_1_3.amr \
  --stock-source /absolute/path/stock-gpu-source.tar.gz
```

核对覆盖 AMR 本体、全部 KO 清单与哈希、源码包和内部 manifest、分配器源码与构建回执，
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
| Mali KO 修改与 helper | 上表四个模块的源码目录；不另建源码镜像 |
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
