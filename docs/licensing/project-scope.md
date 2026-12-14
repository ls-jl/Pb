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
# Pb 补充许可映射 / Supplemental scope

基准 6f0b0df1。以 [逐文件清单](project-scope.json) 为准，范围是 legacy-review.json 的 414 个 hold
和 chromium-attribution.json 中 6 个 Pen Browser contributors BSD 文件。旧台账作为历史证据保存。
This supplement covers only the identified original Pb contributions. No previous grant is withdrawn.

## 读法 / Interpretation

- full (42)：独立实现，文件头声明适用。Original code, see the bilingual header.
- part (196)：仅限文件头列出的 Pb 增量。Only the identified Pb parts, never the whole file.
- map (127)：原文件不改。仅清单中对应 scope 的原创部分适用下述选项。Only the mapped parts are covered.
- sidecar (1)：使用 generate_periodic_chart.py.license。The adjacent notice remains authoritative.
- preserve (54)：原样保留，不新增授权，不表示已查明第三方许可。No new grant or clearance.

对 map 项，按文件路径查询 files，再以 scope 查 scopes 中的中英文限制。before 为原始 SHA256。
map entries use the bilingual scopes keyed by files[path].scope and apply only at the recorded SHA256.

Pb-specific modifications only: Copyright (c) 2026 ls-jl.
仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
或取得相关权利人的单独书面授权，仅限明确授予的范围。
框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
Separate written authorization is limited to expressly granted rights.
Framework templates, third-party material and test inputs retain their own terms.
See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

第三方示例、生成的内核特征、字体轮廓、元素数据、协议及商标本身、引用、实测数据、网页素材、测试输入、
从生产源码或上游提取的代码、SDK 和模拟接口不因本表获得新的授权。
No new terms apply to upstream excerpts, examples, generated kernel data, glyphs, scientific facts, legal terms,
marks, evidence, assets, test inputs, SDK templates, mocked interfaces or extracted production methods.

## 审查依据

对照 legacy-review 的旧库来源和原 hold 理由；检查固定版本 Chromium 23009 份代码，按原有归一化规则使用
13 词窗口。Service Worker、WebGL 初始化和扩展接口命中不作为原创证据。独立测试编排与混合夹具分开；
需要原始 HTML、脚本表达式、固定摘要或历史引用的文件不写头。CLA、产品模板和商标政策按原文处理。
外部范例边界不能确认的采集工具、通用安装片段、极简桩和内核特征按 preserve 保留，不推定权利。

旧 BSD 文件保留文件头及所有既有 BSD 许可。旧库 e92da92 的 CookieKey 发布、e0f9160 的缓存及测试、
9d195fa 的 Skia 断言、Pb acc11954 的 Profile 路径处理只映射清单所列原创增量，不含 CRDTP、Skia、
生成片段和接口。行号和提交用于定位，不是对独占权的证明。原 BSD 使用者的许可选择不受影响。
Existing BSD grants continue unchanged; the alternative applies only to the identified original contributions.

## drm_fb_dump.c

2026-12-14 复核：原项目维护者确认委托 Agent 编写此调试工具。私有开发记录中的
首次新增补丁还原为 4,285 字节，SHA256 为
`627de23d2d09c02e9b810a5435db71d9f7868e2b9bcbd80248189994d33a721c`。
旧库 `1d4473d:tools/drm_fb_dump.c`、`1396ab1` 的原样迁移与 Pb `964eaccc`
均为 Git blob `ac3cb7e1ac927aab3d6d4b632b351f5af1fbc55c`。同期调试文档记录了
系统截图遗漏 WPE 图层的问题。未发现直接引入外部截图器的证据。原 hold 作为历史记录保留。

本次仅增加文件头，正文不变。将工具实现归入 Pb 原创范围，不覆盖 Linux DRM 接口、
libdrm、系统头文件或其他第三方权利；既有许可继续有效，不代表已经单独签发授权。
其余 17 份 external 材料不变。原始对话和设备记录不随源码分发。

The original creation patch matches the historical Git blob byte for byte. The new
notice covers only the project implementation, not Linux DRM, libdrm, system headers
or third-party rights. Prior grants remain unaffected. No separate grant is issued.
