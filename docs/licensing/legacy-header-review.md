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
# 旧浏览器来源与授权复核

基线为 Pb 6b6372c7；旧项目固定 f6d34dd2 的已提交树和历史，不读旧工作区的修改作为证据。
旧目录对比时存在845个同路径文件、665个相同文件；固定Git树实际是839个同路径、
660个相同、179个不同。没有将6个仅在旧工作区存在的文件视为已入库。
旧项目根许可及既有授权不撤销，引用、内核、SDK、第三方组件不因迁入而重新授权。

## 业务文件判定

| 当前处置 | 文件 | 依据与边界 |
|---|---|---|
| 项目声明 | src/utils/navigation.js | 旧项目 c18be6b 的启动网址、搜索和协议策略，文件完全一致 |
| 项目声明 | chromium/build_media.sh、chromium/runtime/gpu-launcher.sh | 旧项目 556fd21、894c0c0 的媒体构建入口、GPU进程启动策略，GPU保留例外说明 |
| 仅新增贡献 | src/pages/browser/browser.vue、src/pages/frame/frame.vue、src/pages/index/index.vue | 启动与诊断、输入及会话、周期表展示；不覆盖框架模板、数据和图形资源 |
| 仅新增贡献 | src/base-page.js、jsapi/src/jsapi_browser/JSBrowser.cpp | 生命周期追踪、会话校验、显示及键盘桥；不覆盖SDK和框架注册 |
| 仅新增贡献 | chromium/runtime/pen-shell.c | 旋转事务、表面布局和呈现跟踪；不扩展至Weston本身 |
| 不改 | src/app.js、三个页面注册JS、三个api-mock文件、JSBrowserModule.cpp | 通用脚手架、模块注册或极短模拟，未单独确认原创范围 |
| 不改 | chromium/runtime/pen-kernel-sync-features.inc | 内核来源生成片段，保留原始来源 |

## 其余文件及复验

[逐文件清单](legacy-review.json)只对应基线的1226项。记录原文件摘要、旧项目的Git对象、
首次同路径提交、修订数量和决定。目录或Git作者不单独决定授权。新增声明只标明原有项目
权利人的可授权贡献；测试逻辑、断言与其读取的外部源段、素材、输入和工具输出分开。
混合文件没有写入会被扫描器解释成整份文件授权的 SPDX，且不生成整文件REUSE注解。
[历史说明文字许可映射](historical-prose.json)绑定原文哈希，只覆盖原创叙述，
不覆盖日志、外部材料、代码引用、截图及相关权利。原文不变，未确认项继续留在原审查清单。

从Pb完整Git仓库执行：

```sh
python3 -B scripts/verify_legacy_review.py
python3 -B scripts/verify_legacy_review.py --legacy-repo /path/to/old-repository
python3 -B scripts/license_headers.py --check
```

第一条从Pb基线还原原始正文并验证精确变化，第二条可选地从旧提交重查路径、对象和引入记录，
日常构建不需要旧工程。后续正文变化须另行审查并登记新版本，不能将旧审核外推。
