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
# Chromium BSD 文件审查收口

基准 28355582。范围为 [第二批](bsd-followup.json) 中非快照的 57 项、[快照](bsd-snapshots.json)
中未进入扩展及夹具批次的 15 项和[上批保留](bsd-extensions.json)的 12 项。
[逐文件清单](bsd-closeout.json)记录处理前摘要、引入提交及处理依据。旧授权和已交付版本不追溯变更。

## 方法

以冻结调查中的 Chromium d3091a19 为准，按上批类型前缀归一化规则对当前文件、导入版及可查旧库版本
进行 10 词窗口比对，覆盖 21858 份文件。增加了 ui/shell_dialogs、ui/base/resource、components/zoom、
components/file_access、components/page_load_metrics、chrome/browser/ui/webui/downloads 和 settings 等。
另按 11 词窗口同首次引入前的本地实现比较。匹配长度只用于找候选，不单凭命名、提交人或未命中决定归属。

## 处理结果

- **10 份 files**：d2aaf7d8 的本地扩展包临时目录与校验结果契约；4bc5cd29 的键盘文本快照；
  008a7421 的项目表情索引和分类选择（不含字体、Unicode 标准或字形）；
  47c59426 引入的 AMR 校验结果、更新状态、下载调度声明，结合 2a647aff 的安装流程和已复核的
  更新模型、续传与多源测试；0b52cf89 的下载和商店界面；2a647aff 的安装票据准备；
  355d6bbd 的 Profile 代理回归断言。仅替换模板头。
- **35 份 mixed**：原 BSD 头逐字保留。只标明下载租约和断点、商店与包准备、目录选择、内部行更新、
  离线页安全区、键盘状态、代理与门户策略、安装回读、窗口及测试代码内的 Pb 原创部分。
  symbols 对应定义或具体断言，行号、行摘要和 git blame 均对应改前版本，不代表整段方法均为 Pb 原创。
  测试输入、提取的生产方法、上游分类器及接口签名不在范围内。
- **32 份 chromium-bsd-interface**：保留既有声明。其中 28 份为接口声明，4 份为 Content 转发、
  同步存储适配、目录解析适配和代理测试边界。不因为遵循上游接口就声称全部由上游编写。
- **7 份 chromium-bsd-preserved**：保留既有条款，不新增授权。离线资源构建脚本涉及上游游戏资源；
  HTTP 校验和内部地址常量不足以改署名；剪贴板规则对应 PenChat editor.hpp 的 EditorClipboard，
  字素回删有旧键盘实现来源；ICU 边界和 renderer 键盘夹具已有 BSD-3-Clause 标识。保留各自原文，
  不消除可能适用的其他来源声明。

4d03737f 的六份窗口文件不是新创作：在原窗口或菜单中可追溯 183 至 576 词的连续匹配。
仅对可定位的 Pb 操作、路由或状态标注增量。公告夹具也沿用了更新测试的网络边界和定时器代码，
仅标注公告专有行为。REUSE 整文件映射仅纳入 files，mixed 使用独立范围记录。

本次决定绑定具体文件内容，不是对未知权利的保证。未来新增 BSD 文件仍进入 chromium-bsd-review；
已保留文件变化时需要重新复核，不能仅凭旧路径沿用结论。
