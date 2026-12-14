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
# Pb 文件头与逐项复核

代码许可选项仍以根 LICENSE 为准。只给有权授权的自有贡献添加双语声明。
除确有相应授权外，不将上游源码、旧 BSD 文件、SDK、内核模块、外部素材或第三方代码纳入。
本次以 ddcb54e4 为基线，项目已有的原创与迁入记录优先。脚本、测试、文档的审查理由
分别在 scripts/header-review/ 下。审批记录是本项目的来源判断，不是第三方权利证明。

## 日常检查

在完整工作树运行下列三个入口。检查和审查只读；写入仅处理已审核的精确内容，不会自动添加 Git 文件。

```sh
python3 -B scripts/license_headers.py --audit
python3 -B scripts/license_headers.py --write
python3 -B scripts/license_headers.py --check
```

docs/licensing/header-review.json 中，files 的 group 是审核前的来源类别，before 与 after
分别是补头前后文件摘要，body 是排除声明但保留原始解释器行、编码和剩余注释的正文摘要。
excluded 中的 hold 给出具体原因，其他类别见 copyright-scope.json。JSON、锁文件、证据
及资源不强写注释；按来源记录其许可，不能给未知权属补猜 SPDX。周期表图表生成器为保留
既有来源哈希使用相邻 .license 文件。工具不覆盖第三方 LICENSE、历史记录或生成结果。

新增文件先 git add，在审查表登记具体来源和理由；在核实前仅 hold。核实后可用
license_headers.convert(name, raw, group) 在本地计算候选字节和正文哈希，按审核结果更新
files 或 excluded/held_sha256，再执行 --write。不要在 CI 自动批准。改正文也需复核摘要；
若文件已带头，旧版的 before 不能冒充修改后的原文。胶囊与 PenChat 还要分别更新专项证据。
2026 为本次项目来源年份，未来不同年份或其他作者请另审模板，不得套用到新权利人。

审核表及新文件先纳入 Git，再运行 scripts/generate_copyright_scope.py --write 和 --check。
生产 overlay 的输入变化须创建新版本的引擎元数据配置，不更改历史 pin。再次构建时按实际
源码重建并生成新交付材料，不能将现存 AMR 直接重标。
