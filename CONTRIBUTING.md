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
# Contributing to Pb · 参与 Pb 开发

[许可说明](LICENSING.zh-CN.md) · [Licensing](LICENSING.md) · [CLA](CLA.md) · [AGENTS.md](AGENTS.md)

## 提交前先确定来源

欢迎报告问题、提交测试、文档和代码。公开讨论请从 [项目联系入口](https://github.com/ls-jl)
开始。请写明影响的版本、复现步骤、预期和实际结果。不要公开个人资料、签名、设备标识、
密钥、未脱敏日志或私人协议。

1. **标明来源。** 区分自己的新增内容和复制、移植、生成或改写的内容。对后者列出上游链接、
   版本或提交、原路径、适用许可、声明和改动范围。保留原始署名、许可和来源记录。
2. **确认权限。** 如雇主、客户、学校或共同作者拥有相关权利，先取得必要授权。无法确认时，
   请先说明缺口；不要替他人签字、覆盖原文件头或自行补上双许可标识。
3. **约定贡献路径。** 希望将今后的原创贡献纳入 Pb 双许可部分时，先阅读并自愿签署
   [贡献者许可协议](CLA.md)。通过公开入口询问私下签署方式，确认版本、生效时间和范围后，
   再提交并标明涵盖哪些新改动。公开评审只需说明授权状态，不要附上已签文件。
4. **提交小而完整的变更。** 说明目的、涉及的文件、验证方法、通过的测试和未验证部分。
   按 [仓库指南](AGENTS.md) 运行相关源码检查。源码测试不能代替真机验证或二进制分发审查。

**Mali 例外。** CLA 1.2 要求明确授权维护方为涵盖的未来贡献授予
[Mali 链接例外 1.0](LICENSES/Pb-Mali-Linking-Exception-1.0.txt)。请核对附件全文和哈希。
旧版签署、仅按 AGPL 提交或保留原有文件头不表示同意。维护者须逐项记录授权依据；
无授权的修改不得标为例外覆盖。不要改写第三方许可。

**合并条件。** 核心代码、构建脚本、运行时和集成补丁等原创贡献须在提交前有已生效且
涵盖该范围的 CLA，并逐项明确标注。仅限可独立分离、不进入产品或构建逻辑的测试和文档，
可在提交前明确选择仅按 AGPL-3.0-only 提交。请分文件、分提交，保留单一许可标识。
维护者核实来源、独立性及授权后在[登记表](docs/licensing/contribution-register.json)
记录路径、范围、提交、凭据编号及状态；仅 AGPL 或未核实部分不得进入单独授权草案。
任何路径均不自动批准。沉默、提交、签署提交记录或合并不代表同意 CLA，也不追溯旧贡献。

**不签 CLA 也可以**提问、报告问题、参与讨论或按 AGPL 自行维护分支。
第三方材料、内核文件和外部扩展按各自规则处理。

## Before you submit

For bug reports, give the affected version, steps, expected result and actual
result. Start at the [public contact](https://github.com/ls-jl). Keep personal
data, signatures, device identifiers, credentials, raw logs and private
agreements out of public submissions.

1. **Identify origins.** Separate your own additions from copied, ported,
   generated or adapted material. For each outside input, list its upstream
   URL, revision, original path, applicable terms, notices and your changes.
   Preserve attribution, license texts and provenance.
2. **Check authority.** Clear employer, client, school and co-author rights
   as needed. Flag gaps first. Do not sign for others, overwrite upstream
   headers or assume the dual-license expression applies.
3. **Agree on scope.** To offer future original contributions for dual
   licensing, review the opt-in [CLA](CLA.md) first. Use the public contact
   to arrange private signing. Do not post completed documents.
   Confirm the version, effective date and scope before submitting. Identify
   the new changes covered; report status, not signatures, in public review.
4. **Keep the change focused.** Explain purpose, affected files, verification
   steps, results and limits. Follow the [repository guidelines](AGENTS.md)
   for relevant source checks. They do not establish device behavior or
   permission to distribute a binary.

**Mali exception.** CLA 1.2 expressly authorizes the Steward to grant the
[Mali Linking Exception 1.0](LICENSES/Pb-Mali-Linking-Exception-1.0.txt) for
covered future contributions. Check the attachment and hash. A prior CLA,
an AGPL-only submission or an inherited header is not assent. Record the
basis for each grant; do not extend it to unapproved changes or third parties.

**Merge policy.** Original core code, build scripts, runtime and integration
patches require an effective, in-scope CLA before submission and explicit
identification of each covered change. Only independent tests and documentation
separable from product and build logic may optionally be offered under
AGPL-3.0-only alone. Declare this before submitting; use separate files and
commits and preserve the single-license notice. Maintainers check provenance,
independence and authority and [record](docs/licensing/contribution-register.json)
path, scope, commit, evidence ID and status. Exclude AGPL-only and unverified
material from separate licensing drafts. Neither route gives automatic approval.
Silence, a pull request, a commit sign-off or a merge does not constitute CLA acceptance.

**No CLA is needed** to ask questions, report issues, discuss changes or
maintain an AGPL fork.
Earlier work is not covered retroactively. Third-party material, kernel files
and external add-ons follow their own rules.
