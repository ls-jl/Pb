# Chromium BSD 署名核查

**保留全部 221 份现有文件头；12 份优先向权利人核实，0 份已证实可改署名或改许可。** 本次仅审源码，未核验 AMR、二进制或随包通知。结论不扩展 Pb 双授权范围，不引入平台例外。

[逐文件证据](chromium-attribution.json)固定于 `6c520c6d`。从该提交与 `07dbb437` 的 `copyright-scope.json` 分别抽取三组，路径、分组、SHA-256 和实际文件字节均相同。仅含 `chromium-bsd-review` 211、`pb-bsd-review` 6、`chromium-bsd-retained` 4，不含 SDK 或其他混合组。

现行[文件清单](copyright-scope.json)的 `bsd_notice` 指向保留的 BSD 文本；`bsd_survey`
仅在路径和哈希都相同的情况下沿用本次判断。41 个测试文件的裸 `LICENSE` 引用按
[第三方清单](../../THIRD_PARTY_LICENSES.md)关联，不改文件头。

## 优先问谁、问什么

下列五组均有同步提交的项目契约或测试，且在本轮上游样本中没有达到阈值的连续片段。表中对照是相近功能，**不是**认定的来源。请原作者或权利人逐文件确认是否套用了模板、有无移植或生成输入，并给出最初草稿、来源和授权范围。署名纠错与许可变更分开处理。

| 首次入库 | 文件（省略目录） | 项目证据与上游差别 |
|---|---|---|
| `8ab6408a` | `pen_announcement_model.h/.cc`、`pen_announcement_feed.cc`、`announcement_model_test.cc` | [公告契约](../../tools/announcement-source-v1.md)规定专用路径、字段和排序；代码校验 v1、按时间和 ID 排序。Chrome 的 AnnouncementNotificationService 从实验参数取 URL。不要扩大到复用了旧测试代码的传输夹具。 |
| `453fd87b` | `pen_startup_preference.h`、`startup_preference_test.cc` | [启动测试](../../chromium/tests/test_startup_preference.py)与 SQLite 夹具区分全局 meta 和 profile 设置；Chrome SessionStartupPref 走 Profile/PrefService。再核 `3beefb2b`、`447fc277` 的初始化及锁修改。 |
| `416a8be0` | `pen_extension_catalog.h/.cc` | [扩展源 v1](../extension-source/source-format-v1.md)的 JSON 索引、详情与包摘要，不同于 Chrome 更新清单的 XML app 节点；需另核字段验证代码。 |
| `ea2b8a00` | `pen_capsule.h`、`capsule_test.cc` | [工具栏设计](../../tools/CHROMIUM_CAPSULE_TOOLBAR.md)与顶部下拉、横滑状态测试成套；Chrome ToolbarView 是 Views 布局。追问文档提及的 HTML 设计参考及后续手势修订。 |
| `355d6bbd` | `pen_proxy_endpoint.h`、`proxy_endpoint_test.cc` | [单端点规则](../../tools/PROXY_SUPPORT.md)使用 GLib 解析、限制三种协议和默认端口；Chromium ProxyUriToProxyServer 接受调用方默认协议。需核测试向量来源。 |

## 必须保留的线索

- **旧署名 4 份**均在 `47c59426` 收录。上游均取 [Chromium 150 固定提交](https://chromium.googlesource.com/chromium/src/+/d3091a1912a6669eb7bf4afac17352c9c314b04d/)，路径和行号见 JSON 的 `cases`。
  - `pen_extension_management_delegate.cc:82` 实现 2014 年 ManagementAPIDelegate 的 GetLaunchType 等接口；Chrome 对应实现标 2025 年，不能据此替换 2014/2026 两行，也不能断言整段复制。
  - `pen_extensions_api.cc:5` 明示权限和 action 语义来源；可对照 2012 年 permissions_api、helpers 的 usbDevices 特例与 extension_action_api 的 SetBadgeText。保留 2012/2026。
  - `pen_extensions_clients.cc:149` 明示改编自 2017 年 tabs_hooks_delegate，连接调用见本地 217 行、上游 192 行。保留 2017/2026。
  - `pen_extensions_content.cc:82` 明示适配 2014 年 ChromeContentBrowserClientExtensionsPart 及 bindings；后者在该版另标 2023 年。保留原 2014 行，另核绑定片段，勿自行补年。
- **显式 Pb BSD 6 份**：`pen_profile_path.h` 在 `acc11954` 与 Falcon 路径测试同增，可向作者核对 BSD 意图，未误署 Chromium。其余 cookie key、shader cache 及其测试、GPU histogram 和 Skia trace 测试均始于根快照；保留 Pen Browser contributors 原文。**仅 SPDX 2 份**：`keyboard_icu_boundary.cc`、`renderer_keyboard_edit_fixture.h` 只有 BSD-3-Clause，不能补猜作者；后者测试时另引入从 `pen_main_delegate.cc` 提取的方法。
- **上游关联 11 份**：`pen_badging.cc:23` 与 BadgeManager:112 的 fenced-frame 判断和报错一致，优先复核 2018 年来源。Shell 启动及资源列表、传感器接口/融合分支有相似处。离线页生成器内联 neterror.html；[门户测试](../../chromium/tests/test_portal.py)指定上游时抽取真实分类器。资源、生成单元和胶水代码需分开判断。
- **未定 186 份**：保留。例：`4d03737f` 的六个窗口拆分文件可追到父提交的 `pen_window.cc`、`pen_window_menus.cc`；公告边界和计时测试与更新测试共享片段。`pen_keyboard_grapheme.h:35` 与 `5ddfaf15^1` 的 `pen_native_keyboard_local.cc:854` 有连续 47 词相同，后者另有 PenChat 说明，须核到片段，不推定整份适用 Apache。

## 证据边界与复验

共核对 859 条路径修订记录，11 种通知文本，未见通知变更。130 份首次出现于根快照 `964eaccc`（65）、生产补录 `47c59426`（52）或测试补录 `82ff1134`（13）。首次入库不等于创作日期。JSON 的 `marker/line` 定位本地内容，`previous` 为 16 处另核的首次入库版本与第一父提交片段，不是完整移动史。

从固定 Git 对象选取 Shell、扩展、网络、Views 等 12,115 个上游输入；目录和后缀见 `comparison`。略过常见注释行和预处理行、截断行内双斜杠后按 ASCII 单词字符比较，连续至少 14 词命中 13 份，每份仅记首个最长命中。接口签名、惯用写法也会命中；会漏掉改名、重排、字符串、中文及其他版本或依赖。`null` 不是原创证明。

[本地 BSD 文本](../../chromium/embedder/LICENSE)与固定上游 LICENSE 逐字节一致（Git blob `2249a28657f86c645f8978b75babc1bd52aca318`）。[Chromium 官方原文](https://chromium.googlesource.com/chromium/src/+/main/LICENSE)要求源码再分发保留版权、条件和免责声明，二进制再分发在文档等材料中复现，未经事先书面许可不得借相关名称背书。另有 41 份 `chromium/tests/` 文件只写裸 `LICENSE`，该目录及 `chromium/` 无同名文件；建议总清单明确关联 BSD 文本，不把根 Pb 许可当作替代。

```sh
python3 -B scripts/audit_chromium_attribution.py --chromium /srv/Pb-build/research/chromium/chromium-150 --check
```

去掉 `--check` 仅向标准输出生成 JSON。需要两仓固定对象及 Pb 历史；只复验上述快照，不覆盖随后工作树变更。
