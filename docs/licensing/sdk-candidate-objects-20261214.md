# SDK 三对象裁剪对照（2026-12-14）

## 结论与范围

**裁剪不保持完整 JSAPI 的导出 ABI；保留全 SDK，不批准生产裁剪。**
本轮仅做 SDK 链接对象对照，不做一般机型回归，无设备操作、安装、打包、提交或发布。
已读取项目 AGENTS.md；未修改生产 CMake、系统库、上游源码、SDK source-lock、
主父版权/许可索引或历史 manifest。仅新增审计脚本、对应测试和本文。

完整构建成功后，候选只从同一条链接命令排除：

- `CMakeFiles/jsapi_browser.dir/iot-miniapp-sdk/src/jqutil_v2/JQIterObject.cpp.o`
- `CMakeFiles/jsapi_browser.dir/iot-miniapp-sdk/src/jqutil_v2/JQPublishObject.cpp.o`
- `CMakeFiles/jsapi_browser.dir/iot-miniapp-sdk/src/jqutil_v2/JQTypes.cpp.o`

除此之外仅修改 `-o` 的输出路径。其他对象的顺序、内容、库及链接选项均不变，
没有用 stub、隐藏导出、宿主替代实现、删除源文件或修改默认选项来消除差异。
保留原有 `-Wl,-unresolved-symbols=ignore-all`，所以链接成功不是 ABI 通过。

## 实际构建

源项目：`/srv/Pb-build/Pb/builds/cherry-compat-20261204.emwBRq/project`。
源提交：`a97cf3f823737aa173e225c28c96baacb5d6b8c0`。
新增审计脚本/测试尚未提交，其实际字节另存于源快照并绑定哈希，不能只按提交号复现。

使用现有生产 JSAPI 构建脚本所选的 Buildroot GCC 7.3.0 工具链：
`/srv/Pb-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1`，
目标 `aarch64-buildroot-linux-gnu`，sysroot 使用此工具链自带目录。
未使用 Chromium 的 Clang/Debian toolchain 替代 JSAPI 默认工具链。

实际入口（在上述源项目执行）：

```sh
env PYTHONDONTWRITEBYTECODE=1 /srv/Pb-build/host/venv/bin/python \
  scripts/audit_sdk_candidate_objects.py \
  --output-parent /srv/Pb-build/Pb/observations
```

新建项目外目录 `sdk-candidate-q0kl2038/build`，CMake 使用 `Unix Makefiles`、
`CMAKE_BUILD_TYPE=Release`、`CMAKE_SYSTEM_NAME=Linux`、
`CMAKE_SYSTEM_PROCESSOR=aarch64` 和工具链中的 gcc/g++，开启 compile_commands。
只构建 `jsapi_browser`，六个编译任务、一个库链接，无第二个构建进程共享此目录。
全量 28 个对象中有 15 个 SDK 对象，逐项匹配现有 SDK source-lock 的全部 cpp；
Release 的实际参数包含 `-Wall -Werror=return-type -Os -g -O3 -DNDEBUG`，
没有将其改成手写的“等效 Release”。候选复用相同对象，不重新编译。

## 符号与初始化差分

| 指标 | 完整 SDK | 排除三对象 |
| --- | ---: | ---: |
| 动态导出 | 812 | 706 |
| 动态 undefined | 330 | 325 |
| 相对完整版本新增 undefined | 不适用 | 0 |
| `.init_array` 项数 / 字节 | 16 / 128 | 14 / 112 |
| `.fini_array` 项数 / 字节 | 16 / 128 | 14 / 112 |
| 未 strip ELF 字节 | 13,190,912 | 12,419,248 |

完整保留的 706 个导出，其类型、绑定、可见性、大小未发生变化；新增导出为 0。
其中 25 个在被排除对象中也有定义、但由其他对象继续提供，不能把对象导出数直接相加。
所有原始符号表、提供者清单及版本信息均保存，版本后缀没有被抹去后混同比较。

**明确失败位置是 106 个动态导出消失：41 GLOBAL、65 WEAK；76 FUNC、30 OBJECT。**
按原对象提供者分组：Iterator 独占 38 个，Publisher 独占 47 个，Types 独占 19 个，
Publisher/Types 共同提供但裁剪后均无提供者的 2 个。实例包括：

- `jqutil_dist::JQIterObject::SetIterator`、`SetIterMethod`、`CreateTpl`、GC 方法、构造/析构，以及 JQIterObject / JQIterNextInterf 的 RTTI 和 vtable。
- `jqutil_dist::JQPublishObject::publish`、`publishJSON`、两种 `InitTpl`、订阅/退订和回调实现，以及其 RTTI 和 vtable。
- `jqutil_dist::JQValue::getTypeof`、`JQArrayBufferView` 构造/析构、`JQObject` 的取值/提取/析构方法，以及 JQObject 的 RTTI 和 vtable。

例如 `_ZN11jqutil_dist7JQValue9getTypeofEv`、`_ZTVN11jqutil_dist12JQIterObjectE`、
`_ZTVN11jqutil_dist15JQPublishObjectE`、`_ZTVN11jqutil_dist8JQObjectE`
均不再由候选 ELF 导出。`comparison.json` 保存完整名字和对象提供者，不用宿主是否
当前请求这些名字来豁免库本身的导出收缩。此结论不等于已观察到某台宿主崩溃。

减少的 5 个 undefined 是 `JS_GetOwnProperty`、`JS_GetTypedArrayBuffer`、
`JS_ResetUncatchableError`、`JS_SetPropertyFunctionList` 和
`_ZTVN10__cxxabiv121__vmi_class_type_infoE@CXXABI_1.3`；没有新增 undefined，
只说明保留对象没有引入新的动态未定义请求，不证明 dlsym、RTTI、vtable 或回调 ABI 安全。

按 `R_AARCH64_RELATIVE` 重定位解析初始化数组目标，而非仅比较移动后的地址。
`_GLOBAL__sub_I_JQIterObject.cpp` / `_GLOBAL__sub_I_JQPublishObject.cpp` 及对应
`_GLOBAL__sub_D_*` 两组入口消失；反汇编显示分别跳转到
`std::ios_base::Init::Init()` / `std::ios_base::Init::~Init()`。
JQTypes 本次没有独立的初始化/终止数组入口。没有据此宣称消失的初始化副作用无害。

保留导出中有 474 个函数的原始机器码哈希不同，地址/PC 相对寻址随链接布局变化；
该数值不是语义回归判定，也不是等价证明。已保留两份完整反汇编、三个候选对象的
反汇编，以及反汇编/重定位/段表 unified diff，供后续逐项分析。

两份 ELF 的 SONAME 均为 `libjsapi_browser.so`，DT_NEEDED 顺序相同：
libdl、libpthread、libstdc++、libm、libgcc_s、libc；均无 RPATH/RUNPATH。
入口 `custom_init_jsapis` 均保留为 GLOBAL DEFAULT FUNC，大小 20 字节。
这些条件仅用于准备后续宿主对照，不覆盖上述导出 ABI 失败。

## 产物与回执

最终证据目录：`/srv/Pb-build/Pb/observations/sdk-candidate-q0kl2038/`（136 MiB）。

| 用途 | 目录内路径 | SHA256 |
| --- | --- | --- |
| 完整 SDK ELF | `full/libjsapi_browser.so` | `7a2d4d3a13fa765d5218abdb20b7a960a71d12c4ba1fc8e7846f268f699abb58` |
| 裁剪实验 ELF | `candidate/libjsapi_browser.so` | `ea05efe2046ee69d88a6bf9ab2fa51d0530ac3d95c291e6f861d5ed3b3cebcd7` |
| 实验回执 | `receipt.json` | `71329ae75207e80e3fa07d0d1119c191d72dcd3c012f45a3e1ac37003731c14a` |
| 357 份证据文件校验表 | `SHA256SUMS` | `735d95c5111cfe61fbeb314ab2fdc97a362fbd7ef198f4a9b072fd07439bd24e` |

`source/` 和 `source-hashes.json` 保存实际源/审计输入；`dependencies.json` 绑定
真实 depfile 输入（含工具链头文件）；`toolchain-hashes.json` 绑定整个工具链文件和
符号链接目标；另记录 Python、pyelftools、CMake、Make、编译器/ELF 工具版本及哈希。
源树、工具链、depfile 输入和所有 28 个对象在实验前后/重链接前后均核对未变。

`commands.json` 保存逐条 argv、cwd、受控环境、返回码和日志名；
`build/compile_commands.json`、`build/CMakeCache.txt` 和原始 `link.txt` 保留。
`link-comparison.json` 给出原始/候选完整链接 argv，`full-driver-plan.log` 是单独
`-###` 诊断而非执行过的第二次全量链接。`comparison.json` 和 `elf-inspection.json`
保存实测差分及初始化段原始字节哈希、目标、重定位和函数机器码哈希。

首次探索目录 `sdk-candidate-3obcr7w5` 保持原样，最终分析器补全自身依赖/测试快照后
重新在上述新目录全量构建；不修改旧回执冒充新运行。不同输出目录进入 DWARF，
故两次构建 SHA256 不同不能单独视为代码行为差异。

这是实验回执，不是生产 build-manifest、AMR manifest、许可证授权认证或完整源码交付。
没有修改历史产物标记。两个未 strip ELF 和原对象均保留，候选只可作为后续显式批准的
真实宿主试验输入；本轮 `host_test_executed=false`，不批准安装或替换生产库。

## 定向验证

```sh
env PYTHONDONTWRITEBYTECODE=1 \
  SDK_CANDIDATE_EVIDENCE=/srv/Pb-build/Pb/observations/sdk-candidate-q0kl2038 \
  /srv/Pb-build/host/venv/bin/python scripts/test_sdk_candidate_objects.py
```

实际 9 项全部通过，含真实链接命令仅三对象差异、ELF 哈希、源快照、对象未变、
全部 SHA256SUMS 回读和符号差集重算。构建前只运行 8 项单元测试，需已完成证据的
1 项在当时明确跳过；最终以上命令补测，未跳过。

分别对两个 ELF 执行 `node scripts/verify_elf_abi.mjs <ELF> --closure`，均通过现有
AArch64 / GLIBC<=2.36 / GLIBCXX<=3.4.29 / DT_NEEDED 门禁。
此门禁不解析 Falcon/QuickJS 宿主注入的全部 undefined，不能记为真实宿主加载成功。
未运行全套测试；未运行设备、页面或异步回调测试，也未借用旧正常包的机型测试结果。
