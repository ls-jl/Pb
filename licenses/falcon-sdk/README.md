# Falcon / HaasUI JSAPI: sources and scope

未找到覆盖整个 Falcon SDK 的许可。原文件随源码保留，不属于 Pb 的 AGPL-3.0-only
或作者单独书面授权范围。各文件原有许可与署名不变，未注明许可不表示可以任意使用。
项目对此作信息披露，不把整体许可缺失单独作为发布拦截项；来源和完整性校验仍保留。

**No blanket SDK grant has been verified.** The SDK is not Pb original code.
Individual upstream terms remain in force. No platform linking exception is
granted. See [the file lock](source-lock.json) and the [full inventory](../../docs/licensing/copyright-scope.json).
The offline bundle keeps the original copyright blocks; an offline notice
is not evidence of permission for unrelated vendor changes.

## 来源核验（2026-12-13）

[JSAPI 编译说明](https://www.yuque.com/wcye0k/haasui/gm0wiumtquwynnmn)
的公开摘要指向 `jqutil-example-v6.zip.pdf`。本地恢复的 ZIP 和另一项目保留的 ZIP
均为 146,260 字节，SHA256 为
`6c765f1db0801b10b8d85224a70bec8c923a1720f79210c0cc5edf8ec9115e47`。
对照压缩包 `jqutil-example/jsapi/iot-miniapp-sdk/`，Pb 的 78 个文件路径和字节全部相同。
ZIP 中没有顶层许可文件；示例的 `ui/package.json` 没有 license 字段。
这是历史样本的内容比对，不是发布者签名，也没有凭此认定原站附件的全部授权范围。

在本仓库用 Python 3.11+ 复核，不必解压、联网或运行附件中的程序：

```sh
python3 -B scripts/generate_copyright_scope.py --check --sdk-archive /path/to/jqutil-example-v6.zip
```

正常源码检查不依赖外部 ZIP。文件增删或内容变化后，需重新检查其出处和对应条款；
刷新总清单不会自动接受新的 SDK。仓库不附该 ZIP。下表按**文件声明**及混合部分区分，
不把上游许可推及厂商代码或固件里的 libfalcon.so。

| 范围 | 仓库 | ARM64 样本 | 证据及处理 |
| --- | ---: | ---: | --- |
| QuickJS | 1 | 1 | MIT；阿里仓库中的同一文件，含 Falcon 声明 |
| AOSP，单一 Apache 声明 | 9 | 2 | Apache-2.0；保留原声明、许可及修改记录 |
| AOSP，单一 BSD 声明 | 2 | 0 | BSD-2-Clause；保留两项条件及免责声明 |
| AOSP 与 Alibaba 双署名 | 9 | 7 | AOSP 部分 Apache-2.0，新增部分未单独确认 |
| Apple 与 Alibaba 双署名 | 1 | 1 | Apple 部分 BSD-2-Clause，新增部分未单独确认 |
| jqbson | 2 | 2 | Dropbox json11 部分 MIT；JQuick 改写部分单列 |
| 只有 Alibaba 版权文字 | 20 | 11 | 未见明确授权条款 |
| 仅提示来源的 JQSignal.h | 1 | 1 | 参考资料有明确来源，不推断整个实现的许可 |
| 无文件级许可提示的 JQ 工具代码 | 33 | 33 | 19 个头文件、14 个实现文件，需向权利人核实 |
| 合计 | 78 | 58 | 12 个单一许可声明、12 个有混合来源、54 个无明确整体许可声明 |

样本对应 [source-lock.json](source-lock.json) 中的 1.2.1 AMR 及 JSAPI 哈希。
按构建目录中 jsapi_browser 目标的 28 份 CMake 编译依赖文件和链接命令核对，
命中 43 个 SDK 头文件及 15 个实现文件；15 个对象均列入链接命令。
这不等同于所有函数都进入最终机器码或在设备上执行。未命中的 20 个头文件仍在源码树内。
其他架构、编译参数及版本须重新统计。构建入口：[CMakeLists.txt](../../jsapi/CMakeLists.txt)。

## 已核对的上游声明

- [QuickJS](../quickjs/LICENSE)：完整头文件 SHA256
  `34f40021c79fe0ec3834137c46686fc772679adcf88195f5de68aa1949382cae`，
  与阿里 [AliOS-Things 同一头文件](https://github.com/alibaba/AliOS-Things/blob/a99f20706f9c666903a12a205edce13263b1fadb/components/amp/engine/quickjs_engine/quickjs/quickjs.h)
  字节一致，同目录 [LICENSE](https://github.com/alibaba/AliOS-Things/blob/a99f20706f9c666903a12a205edce13263b1fadb/components/amp/engine/quickjs_engine/quickjs/LICENSE)
  为 MIT。与 [Bellard 2020-07-05](https://bellard.org/quickjs/quickjs-2020-07-05.tar.xz)
  对照仅多第 777–779 行 JS_EvalObject 声明。保留文件内原作者和年份。
- AOSP：对照 Android 5.1.1_r1 的
  [cutils](https://android.googlesource.com/platform/system/core/+/android-5.1.1_r1/include/cutils/)、[utils](https://android.googlesource.com/platform/system/core/+/android-5.1.1_r1/include/utils/)
  与 [UniquePtr](https://android.googlesource.com/platform/libnativehelper/+/android-5.1.1_r1/include/nativehelper/UniquePtr.h)。
  8 个 atomic 头和 UniquePtr.h 的首段声明与参考文件相同；JenkinsHash.h、Mutex.h
  的许可文字一致，版权年份不同，保留 SDK 原文。正文有命名和实现差异，不宣称是同一上游版本。
  atomic-arm64.h 与 atomic-x86_64.h 是 [BSD 两条款](https://spdx.org/licenses/BSD-2-Clause.html)，
  不是 Apache。另 9 个双署名文件为 looper 下 5 个 AOSP 头与 Condition.h、REF.h、StrongPtr.h、
  atomic-std.h。[Apache-2.0 原文](../../chromium/input-method/licenses/PenChat-LICENSE)。
- [Functional.h](../../jsapi/iot-miniapp-sdk/include/utils/Functional.h) 的 Apple 两条款声明和
  其后的 Alibaba 版权块均须保留。[jqbson 两个文件](../../jsapi/iot-miniapp-sdk/src/jqutil_v2/jqbson.cpp)
  均保留了 [Dropbox MIT 原文](../json11/LICENSE)，但使用了 JQuick::sp、REF_BASE 等改写，
  不能直接按[上游 json11](https://github.com/dropbox/json11)未改动副本处理。

## 未决来源和下一步

- [JQSignal.h](../../jsapi/iot-miniapp-sdk/include/jqutil_v2/JQSignal.h) 明示参考 Simon Schneegans 的
  [教程](https://schneegans.github.io/tutorials/2015/09/20/signal-slot)（页面标注 public domain）
  和 [sigslot](https://github.com/palacaze/sigslot) 的锁实现（上游 MIT）。
  没有把参考链接当作整份异步分发、任务和弱引用代码的授权。
- `include/port/jquick_mutex.h` 与阿里 [linux_jquick_mutex.h](https://github.com/alibaba/AliOS-Things/blob/a99f20706f9c666903a12a205edce13263b1fadb/components/amp/engine/quickjs_engine/quickjs/linux_jquick_mutex.h)
  的声明区相同，文件头和 include guard 不同。可作为替换候选；没有替换或重标当前文件。
- 两个 npm 原包 [aiot-vue-cli 1.0.32](https://registry.npmjs.org/aiot-vue-cli/1.0.32)
  与 [falcon-ui 2.0.2](https://registry.npmjs.org/falcon-ui/2.0.2) 的 SHA512 与锁文件一致；
  各自 package.json 声明 MIT，未找到各自根目录的完整 MIT 文本。
  打包器的内嵌 template.zip 也不含该 SDK。
  [VS Code 插件](https://marketplace.visualstudio.com/items?itemName=haas-ui.haasui-tools)
  haas-ui.haasui-tools 1.3.8 附有 Alibaba 署名 MIT 声明；VSIX 无 SDK 匹配文件。
- [SDK 镜像一](https://github.com/Mr-Python-in-China/iot-miniapp-sdk/tree/9bf0d004ed0684c63cea2314ab472980a2f99df3)
  匹配 76 份文件；[镜像二](https://github.com/xu-haozhe/iot_miniapp_sdk_mirror/tree/2b5ed90cb0ceeab736fd8d217fa857af36c8957f)
  匹配 40 份，均未见可覆盖其余文件的顶层授权。
  [另一模板](https://github.com/Magniswan/haasui-falcon-app/blob/77a829420698042e3e8a083e03beed3784a89740/LICENSE.md)
  匹配 76 份，且明确将第三方 SDK 排除在项目默认许可之外。
