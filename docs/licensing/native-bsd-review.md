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
# Chromium 样式文件头复核：Pb 独立实现

仅适用于 [逐文件记录](native-bsd-review.json) 中的精确版本。保留旧 BSD 授权及冻结审计，
不把历史副本改成双授权，不改第三方代码、依赖或商标的权利。根 LICENSE 中的作者单独授权仍须另行书面取得。

从 646dd846 的 209 份 chromium-bsd-review 文件中排除旧快照、明确上游来源和已知拆分复用等，
深入检查 21 份。对照实际引入差异、配套协议、测试及修订，复查固定 Chromium d3091a19 的
12423 份源码、旧项目 f6d34dd2 中的 993 份源码及引入前一版的本地实现。
使用 audit_chromium_attribution.py 的词序规则，将比较窗口降至 11 词，追加 components/download、
components/permissions、chrome/browser/ui/views/location_bar、sql、net/http、net/base 和 base/files。
旧项目与父提交对照目录为 chromium/embedder、chromium/tests、jsapi/src、chromium/runtime
（父提交用 chromium/shared 代替 jsapi/src）。扫描仅为线索，未命中或提交作者相同不等于原创证明。

| 组 | 依据及处置 |
|---|---|
| 公告 7 份 | 8ab6408a 同时引入 Pb 专用 JSON、排序与容量限制、首帧触发、三次尝试、窗口互斥及模型测试。与 navigation_controller_impl.cc:2978 重合的是普通遍历，旧 Catalog 构造和窗口延迟回调均为调用惯例。未扩大到复用更新夹具的 announcements_test.cc、announcement_boundaries.h。 |
| 商店 2 份 | 416a8be0 同时定义 Pb 商店 schema、资源根目录和版本/包绑定。与本地 pen_extensions.cc 的共同检查是扩展 ID 的 32 位 a-p 约束，不是移植 Chromium 的 XML 更新实现。网络、安装、权限与第三方扩展均不在内。 |
| 启动 2 份 | 453fd87b、3beefb2b、447fc277 针对 Pb 的 direct_browser、只读 WAL 及启动返回值。与旧 supervisor 测试相同的是 Pb 自身 meta 建表语句；不包括 SQLite 实现。 |
| 代理 2 份 | 355d6bbd 的三协议单端点、默认端口、回环及警告文案测试，使用 GLib API 而非 Chromium 代理解析实现。不包含系统代理和连接测试实现。 |
| 画布 2 份 | 4d459e5d 引入可拖画布，后续独立实现比例、圆角让位、列宽、倍率与更新频率及笔屏尺寸测试。不含 PenChat 安全区实现及既有窗口拆分文件。 |
| 下载 4 份 | dc673a8b 引入 Pb-Downloads 目录约束、专用私有 SQLite 任务库及访客隔离。早期本地共同片段是常规文件属性检查、任务编号字符集与目录操作，不是 Chromium DownloadManager 实现。 |

另两份 pen_download_policy.h 和 pen_internal_scheme.h 为通用 HTTP 校验与少量常量，未单凭项目命名更改。
其余 190 份本组文件不作改署名决定。明确第三方派生文件、原 BSD 条件/免责声明和测试提取段均保持原样。
历史 12 项是冻结记录：胶囊 2 项在先前完成，另 10 项在本批处理。当前来源复核不是独占权利证明，
不是第三方对作者另行授权的承诺，亦不自动变更已发布二进制的许可。
