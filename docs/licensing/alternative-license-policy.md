# Separate authorization policy · 单独书面授权政策

[许可说明](../../LICENSING.zh-CN.md) · [Licensing](../../LICENSING.md) · [申请 / Request](authorization-request.md) · [模板 / Template](alternative-license-template.md)

**政策说明，不是授权书。** 本页解释根目录 [LICENSE](../../LICENSE) 中的
[LicenseRef-Pb-Alternative](../../LICENSES/LicenseRef-Pb-Alternative.txt)。
它不是公开商业许可、自动生效的附加许可或平台链接例外。

## 先判断是否需要申请

按 AGPL-3.0-only 使用符合条件的 Pb 原创代码，包括合规的商业分发、收费支持或自行托管，
无须申请本选项。例如，销售设备本身不触发向 Pb 购买授权的义务。随设备分发受 AGPL
覆盖的二进制时，应核对[第 6 条](../../LICENSES/AGPL-3.0-only.txt)关于对应源码和安装信息的要求。

如希望在不同条件下提供指定版本，例如为特定型号闭源预装特定原创部分，可提出申请。
申请可被拒绝、缩小或要求补充权属材料。未获授权时，不能依赖本选项，但仍可独立选择
AGPL 并遵守其条款。申请、费用、期限和下列限制均不适用于 AGPL 路径。

## 权利人如何核对

1. **锁定版本。** 以仓库、提交或快照哈希、路径和具体改动界定范围。列出发行物、依赖、
   上游来源和排除项。目录名、文件头或合并记录不能单独证明有权另行授权。
2. **逐项查权属。** 核实每部分的权利人、授权链及可再许可范围。仅将确有权授权的 Pb
   原创部分列入协议。外部贡献须有可核实的依据，例如生效后明确覆盖该提交的
   [CLA](../../CLA.md) 或权利人的独立书面许可。不推定旧贡献、共同作者或雇主已同意。
   核对[贡献登记表](contribution-register.json)，仅 AGPL 或未核实的改动所在文件
   不进入自动生成的草案。登记不等于授权。缺少依据时应排除、另行取得权利或停止申请。
3. **分开查外部材料。** [第三方代码与素材](../../THIRD_PARTY_LICENSES.md)、Chromium 上游、
   内核和驱动各依原许可。独立的 Apache-2.0 扩展 `pb-bilibili` 和 `pb-douyin` 不在授权范围；
   仓库内扩展引擎须区分上游与原创部分。不得据此认定 Falcon/HaasUI、专有 Mali 或整包组合
   可以分发。[Mali 链接例外](../../LICENSES/Pb-Mali-Linking-Exception-1.0.txt)
   仅适用于 AGPL 路径下的受覆盖代码，不自动纳入单独书面授权。

## 哪些行为得到授权？

只有相关权利人与列名被许可人另行签署并生效的书面协议才授权。授权**非独占、不可转让、
不得再许可**，仅限协议逐项列明的代码、行为、产品、地域、数量、渠道、接收者及期限。
空白、含糊或遗漏的项目不得推定为许可。签约前写明生效条件、到期时间、费用（包括明确
免费）、付款节点、到期或终止后的处理方式。

| 事项 | 单独书面授权的边界 |
| --- | --- |
| 商用、复制、修改、闭源交付、OEM 预装、再分发或运营托管版本 | 不自动包含。逐项列明行为及限制；允许修改不等于允许分发，允许分发不等于允许再许可。 |
| 关联公司、代工厂、承包商、经销商及终端用户 | 不随签约方自动获权。独立实施受控行为须有自己的权利依据。 |
| 新版本、补丁、型号、渠道、扩容、续期 | 不自动覆盖。超出范围前须另行取得书面授权。 |
| 商标、项目托管、更新、诊断和支持 | 不随代码授权提供。分别查阅[品牌](../../TRADEMARKS.md)和[服务](../../SERVICES.md)政策。 |

公开联系、下载、提交表单、报价、开票、付款或收到草稿都不等于授权。独立协议不撤销
既有 AGPL、历史 MIT 或第三方许可。签约前请根据实际权利和适用法律独立审查。

## When to apply

**This policy grants nothing.** [LicenseRef-Pb-Alternative](../../LICENSES/LicenseRef-Pb-Alternative.txt)
in the [root LICENSE](../../LICENSE) is not a public commercial license,
automatic additional permission or platform-linking exception.

No application is needed to follow AGPL-3.0-only for eligible original Pb
code, including compliant commercial distribution, paid support and
self-hosting. Selling a device does not by itself require buying a Pb
license. For covered binaries shipped with devices, check [section 6](../../LICENSES/AGPL-3.0-only.txt)
on Corresponding Source and Installation Information.

Apply for different terms, for example to preinstall particular original
portions in closed-source form on a specified model. Requests may be
declined, narrowed or returned for evidence. Without a grant you cannot
rely on this route. The AGPL remains independently available on its terms;
the application, fees, duration and limits below do not apply to it.

## Rights review

1. **Pin the material.** Record repository, commit or snapshot digest,
   paths and changes. Inventory deliverables, dependencies, upstream
   sources and exclusions. A directory, header or merge alone is not proof
   of relicensing authority.
2. **Verify each grant.** Check holders, chain of authority and scope of
   any sublicensing rights. Include only eligible original Pb portions.
   For outside contributions require evidence, such as an effective
   [CLA](../../CLA.md) expressly covering the later submission or separate
   written permission. Never presume consent of prior contributors, joint
   authors or employers. Check the [contribution register](contribution-register.json).
   Omit files containing AGPL-only or unverified changes from generated drafts.
   Registration grants nothing. Exclude unresolved parts, obtain the missing rights
   separately or stop.
3. **Review external material separately.** [Third-party material](../../THIRD_PARTY_LICENSES.md),
   upstream Chromium, kernels and drivers keep their terms. Independent
   Apache-2.0 add-ons `pb-bilibili` and `pb-douyin` are outside scope.
   Distinguish upstream engine code from original integration in this repo.
   This review cannot clear a Falcon/HaasUI, proprietary Mali or whole-package
   combination. The [Mali permission](../../LICENSES/Pb-Mali-Linking-Exception-1.0.txt)
   applies only under the AGPL option, not automatically under a written grant.

## What a grant covers

Only an effective, separately signed written agreement between the relevant
holders and named licensee grants rights. It is **nonexclusive,
nontransferable and without sublicensing**, confined to listed code, acts,
products, territories, quantities, channels, recipients and term. Blanks,
ambiguity and omissions imply no permission. Specify activation conditions,
expiry, fees (including an explicit zero), payment milestones and treatment
on expiry or termination before signing.

| Subject | Boundary of the separate agreement |
| --- | --- |
| Commercial use, copying, modification, closed-source delivery, OEM preinstallation, redistribution or operating a hosted version | None is automatic. List each act and limit. Modification does not imply distribution; distribution does not imply sublicensing. |
| Affiliates, manufacturers, contractors, resellers and end users | No automatic coverage. Each needs its own basis for independently exercising controlled rights. |
| New versions, patches, models, channels, volume increases or renewal | No automatic extension. Obtain written authority before exceeding scope. |
| Marks, project hosting, updates, diagnostics and support | Not included. See [Trademarks](../../TRADEMARKS.md) and [Services](../../SERVICES.md). |

Contact, downloads, forms, quotes, invoices, payments and drafts are not
authorization. A separate agreement does not revoke existing AGPL,
historical MIT or third-party grants. Review the actual rights and
applicable law independently before signing.
