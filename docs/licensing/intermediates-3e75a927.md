# 1.2.1 引擎链接输入与独立重建

仅适用于 3e75a9279b2f9be755ef9782a174eacc7baebe905d985883d52d55a0f55fd748，
Pb 5ebe169716feb478b215b5537de70956fa1f6cb2，Chromium d3091a1912a6669eb7bf4afac17352c9c314b04d。
以下是本包构建输入与实际许可依据的索引，并非新增的许可授权。先核对
[原包补充材料](review-3e75a927.md)。不要用另一份同名 AMR 的清单或替换历史归档。

## 对象图

`intermediates/objects.json` SHA256 为
`ce80fef4693b580b47e69eb547c7ff1547880fea6249dcf7d3f92e7b8c954b74`。
这是 ARM64 pen_browser 链接输入，不包括只在构建机执行的工具、测试目标和非链接资源。

- rows 的键为 out/dictpen-arm64 相对路径；记录 12,068 个直接对象、20,560 个薄归档成员、
  283 个由 FFmpeg 源码重编的对象，以及 1,640 个薄归档和 150 个 Rust 归档。
  两个空归档不虚构来源。Rust 按 crate 追踪，成员名不代表独立源文件。
- source 是 GN 规则的编译入口，source_sha256 为直接来源文件哈希；生成源码由 generator
  关联 generators 中的规则与输入，包含隐式输入，不把构建顺序依赖当成源文件。
  7,703 个生成单元对应 1,238 组规则；生成规则记录不等于每个生成文件均由同一作者创作。
- notices 为 components 的零基索引；原文在同组 portable/original-notices 下。
  additional、nested 和 retained_source 对应 upstream/ 下的相对路径。
  目录级证据不取代文件头。chromium_header、spdx_header 保留可识别的文件声明。
  project_file 对应归档中的 Pb 源文件。attribution 继承该提交的版权清单，包括尚待作者确认的 BSD 来源；
  不因本次映射改变许可。没有只凭未命中搜索就重标为 Pb 原创。
- Rust 的 Cargo.toml、独立许可与工具链分开处理。编译器固定为
  [4c420516](https://github.com/rust-lang/rust/tree/4c4205163abcbd08948b3efab796c543ba1ea687)。
  notices/rust 中保留该提交的 COPYRIGHT、LICENSE-MIT、LICENSE-APACHE 与 license-metadata.json。
  test 和 profiler_builtins 未单列 Cargo license，入口按该元数据根目录声明查阅，
  两个归档均没有被提取。依赖与例外仍看各自文件，不套用根许可。
- external 标明 39 个动态链接输入及 9 个静态工具链输入。Debian 对应包网址是
  Chromium 固定 sysroot 软件包清单中的候选，不用来证明字节一致。
  external-static.json 另列本地比对；libc6-dev 的 deb11u5 和 deb11u11 不是同一包，
  这里只确认列出的输入文件哈希相同。实际 AMR 的 DSO 清单见 supplement/。
- archives.tsv 和 link-trace.txt 记录链接器提取 16,884 个薄归档成员、621 个 Rust 成员和
  231 个 FFmpeg 成员；why-extract.tsv 给出引用依据。提取不等于每个段都进入最终 ELF。
  libdrm.a 的四份源码及声明均保留，虽然上游 README.chromium 标为不随包提供，
  xf86drm.o、xf86drmHash.o、xf86drmRandom.o 实际被提取。

## 新版原生组件替换

保持原始 ffmpeg-kit 不变。用 lgpl-objects-v2.tar.zst **代替**旧的 lgpl-objects，
在新的空目录解压，勿与旧目录合并。新版共 9,143 个可重建对象，新增 V8 内的
glibc 数学实现（README.v8 固定 4e21c2075193e406a92c0d1cb091a7c804fda4d9）。
三份原文件保留 LGPL 2.1 或后续版本的声明。另保留 5 份带 Mozilla 声明的网络代码及相邻头文件。
两个 network 下的 Blink 文件与三个 Blink Rust 入口均有 Chromium BSD 头，
完整来源已在 linked/chromium-lgpl-inputs.tar.zst 中核对。

```sh
tar --zstd -xf "$DELIVERY/supplement/engine/ffmpeg-kit.tar.zst"
tar --zstd -xf "$DELIVERY/intermediates/lgpl-objects-v2.tar.zst"
python3 -B lgpl-objects/relink_lgpl.py --kit ffmpeg-kit --llvm-bin "$LLVM_BIN" \
  --object obj/v8/libm/branred.o --object obj/v8/libm/s_sin.o \
  --object obj/v8/libm/sincostab.o --output replay
```

原样重编三项和全部 283 个 FFmpeg 对象后的哈希匹配。源码修改试验仅在解压副本中做，
加 --modified 并另选输出。原始 V1 工具不适用于 V2 清单。

## 全量编译核对

源代码按交付包的 pb-source.tar.zst 解开，依赖采用固定 checkout、DEPS 清单和工具链。
用独立可写源码层根据 Git 原始索引和归档的 patch series 重放，使用新的 pen_browser、
out、宿主 home/tmp/cache 和 CHROMIUM_PEN_ROOT。执行归档内 scripts/build_chromium_pen.sh，
CHROMIUM_ENGINE=pen_browser，JOBS=6，LINK_JOBS=1。不能将重链接包当作空目录编译的输入。
完成后在当前工具仓库执行：

```sh
python3 -B chromium/scripts/compare_clean_engine.py \
  --index "$DELIVERY/intermediates/objects.json" --binding "$DELIVERY/binding.json" \
  --out "$OUT" --logs "$PEN_ROOT/logs" --report "$REPORT"
```

本命令要求新建报告，检查构建回执、Ninja 日志与对象字节。不将覆盖率等同于法律结论，
也不将编译验证当作设备、沙箱或产品发布验收。

## 实际结果（2026-12-13）

从校验过的归档取 Pb 源码，独立源码层以 Chromium 及依赖的原始 Git 索引重新应用补丁。
复用固定工具链、上游源码及 DEPS 版本记录，不复用旧 out、编译对象、宿主缓存或重链接包。
重链接试验另在独立目录进行。主构建六编译一链接，耗时 13,281 秒，45,828 步全部完成。
GN、Ninja 回执和压缩的原始日志在 build-evidence/。实际构建引擎而非重新制作整个 AMR。

- clean-build.json：34,701 项全部存在、记录为本轮生成且哈希匹配，包含全部 9,143 个替换目标；
  另记录 7,703 份生成源的本次摘要。报告 SHA256：
  `4dd4074d407cf15caf92e22737b8f92bd0e24e7bcf3b1a0ef081a8f6eafb02b5`。
- amr-comparison.json：pen_browser、pen_state、pen-update-verify 未剥离时匹配原构建回执；
  用固定 llvm-strip --strip-all 剥离后，与原 AMR 内三份 ELF 逐字节相同。报告 SHA256：
  `b7e381859ecf1cff1c484f4d2540c2c655c8c30bbbd39716f3fb6f3065dc7874`。
- lgpl-objects-v2.tar.zst SHA256：
  `7ba2e1f8278be33775683e34eb1bd85a73d15a08820a110750d442435ad4b8c1`。
  此次是独立 Ninja 编译全部替换目标，并非对 V2 工具包运行 --all。
  本次未重新编译 Falcon、KO、Weston 或其他独立系统组件。
