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
# Chromium BSD 文件复核第二批

基准 1cff8bc1。[逐文件结果](bsd-followup.json) 分别列出 files（30）、derived（4）和 held（156）。
依据是项目实现与来源记录，不代表已取得外部授权。冻结调查、已分发版本与第三方条款不变。

使用 scripts/audit_chromium_attribution.py 的 tokens 和 scan 对照 Chromium d3091a19 的 12687 份文件。
在既有 AREAS 外补充 sql、base/files、extensions/shell、components/value_store 和 chrome/browser/ui/views
下 location_bar、page_info、web_apps、omnibox、file_system_access、web_dialogs。取 11 词窗口，
大写字母前的 Pen、Shell、Chrome、Test、Mock、Pb 前缀归一化，仅用于寻找线索。
另查旧仓库 f6d34dd2 的 993 份源码及候选文件引入前的实现。未命中不单独作为改署名理由。

## 保留 Chromium BSD 的对应段落

| 文件 | 对应上游位置（固定修订） | 判据 |
|---|---|---|
| BUILD.gn | content/shell/BUILD.gn:546 | Shell 的 Mojo、net、Blink 和权限资源打包序列，含本地增减。 |
| pen_badging.cc | chrome/browser/badging/badge_manager.cc:112 | fenced frame 判断、错误字符串与立即返回一致。 |
| pen_main_delegate.cc | content/shell/app/shell_main_delegate.cc:442 | 进程类型读取、内存分派器初始化及采样器参数组合。 |
| pen_web_sensor_provider.cc | services/device/generic_sensor/platform_sensor_provider_linux.cc:64 | 创建传感器时先分流融合传感器并移动回调，再进入自有采样实现。 |

单列的是含上游实现的文件，不代表整份文件都来自上游。上游位置、匹配词数和两侧摘要见 derived。
不改写上述文件或 Chromium LICENSE。

## 仅更正 Pb 实现的模板声明

| 组 | 引入与业务依据 |
|---|---|
| catalog 4 | 0b52cf89 的 Pb 商店来源选择、图片队列、目录包流式写入和下载租约，不含通用网络层。 |
| upload 3 | ff0a2987 的词典笔目录选择、文件身份和递归预算及测试。与旧私有状态实现重合为 openat 目录打开标志。 |
| edge 3 | ee19511e、d5b63943 的键盘边缘触点归属和 ef9024a0 的项目输入阶段计数。 |
| ipc 1 | 2a647aff 引入的 pen.mojom 编辑操作和后续内部页行协议，不含生成代码。 |
| proxy 3 | 1ac2dd47 的手动代理测试、出口判定和结果测试。与目录请求相同的是网络请求参数设置。 |
| keyboard 7 | 649c7f6、15fdda8、1d88fc3 的键盘私有信箱、终态覆盖、会话及编辑投影测试。与旧 CookieKey 的共同片段为排他创建文件及失败检查。 |
| grant 2 | e0797dc 的文档采集授权代次及撤销测试。 |
| renderer 3 | 606e78a、8cacc32 的 Pb 合成状态位、崩溃代次及呈现回执。 |
| tabs 2 | 1677e4f、bd18fb4 的逻辑标签离开请求及文档代次仲裁。 |
| restore 2 | 1d92812 的恢复选项、历史栈有效性及对应测试，后续 bb78309c 扩展地址规则。 |

后五组从旧 WPE 仓库追到新增提交，legacy_blob 与 Pb 快照引入时的 Git blob 一致。
核查了旧库新增前的重合及 Pb 快照后的变更。正文哈希不含头部；before、after 为整文件 SHA256。

## 继续保留原声明

按主要原因互斥归类：snapshot 99 份（快照来源链未闭合），interface-or-idiom 7 份（签名或惯用写法），
resource-or-fixture 7 份（资源、提取夹具或独立 SPDX），split 6 份（旧窗口拆分），insufficient 37 份
（其他证据不足）。例如 pen_overflow_paging.h 的偏移计算可追到旧窗口菜单，不能按新增文件直接更正。
