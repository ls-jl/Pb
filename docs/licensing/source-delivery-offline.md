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
# 离线源码自动交付索引

`scripts/source_delivery.py` 组合现有 `chromium/scripts/build_source_companion.py`、
`package_source_delivery.py` 和 `verify_source_delivery.py`，不修改其准入规则。
它只处理本地已有 AMR 和材料，不下载、发布、安装、访问设备或代为确认权利。
需要 Python 3.11+，不得使用 `-O`。以下命令从项目根目录运行。

## 自动构建与复验

先准备与目标 AMR 配套的原始回执、stock source-kit 和 heap 构建目录，详见
[现有交付说明](../../chromium/source-delivery/README.md)。自动路径额外需要 Git 和 zstd，
并保留既有 builder 的已提交源码检查；共享工作树有未提交的 tracked 修改时会拒绝，
不要为通过检查自行提交、清除或覆盖其他人的改动。

`AMR_SHA256` 必须是独立可信记录中的完整 64 位小写 SHA256，不按版本号选择材料。
变量中的路径均指本机实际材料，以下没有提供或暗示公开下载地址。

```sh
python3 -B scripts/source_delivery.py build \
  --amr "$AMR" --expected-amr-sha256 "$AMR_SHA256" \
  --package-receipt "$RECEIPT" \
  --stock-kit "$STOCK_KIT" --heap-inputs "$HEAP_INPUTS" \
  --kernel419-source "$KERNEL419_SOURCE" --output-root "$PRIVATE_OUTPUT_ROOT"
```

四模块包省略 `--kernel419-source`，heap JSON 也只能包含 `510`。
省略 `--package-receipt` 时使用 AMR 同目录的 `package-receipt.json`。
输出仍在原 builder 的 `$PRIVATE_OUTPUT_ROOT/$AMR_SHA256/` 下，不覆盖已有同哈希目录。
流程依次执行：原始 companion 实际打包校验、目录完整性核对、源码/AMR 再绑定、
写入 `offline-source-index.json`、从磁盘重新读取并完整复验。
只有全部成功才以退出码 0 返回，并报告 `post_build_verified: true`。
这不是仅创建哈希命名目录，也不会绕过当前源码、回执或 pin 检查。

## 正式项目快照与完整材料集

完整项目快照不用裸 `git archive`，也不修改仓库全局导出规则。用有完整历史的仓库、
同一普通 AMR 和对应的 40 位 Git 提交，在新的本地材料目录中执行：

```sh
python3 -B scripts/verify_source_material_set.py --root "$SET" --amr "$AMR" --export-project "$REVISION"
```

交付 `project-<短提交>.tar.zst` 和 `project-selection.json`。后者记录 AMR、提交、
保留与排除项的 SHA256、导出文件数和目录摘要。只排除 [来源清单](project-scope.json)
中 17 份非构建材料，不是删除整个测试目录。保留平台实际编译的
`tools/diagnostics/drm_fb_dump.c`。该工具已[复核为项目原创实现](project-scope.md#drm_fb_dumpc)，
以对应版本的平台清单核对原文或加头版本，不能跨版本替换。精简 companion 也包含平台输入。
现有依赖发生冲突或待排除文件变化时，重新审查，不能直接修改数量放行。
完整开发回归（例如 OTA 主机模拟、扩展夹具和设备测试）仍使用仓库，不属于独立构建步骤。

仅项目快照不等于完整对应源码。收齐相同 AMR 的 Debian、平台、模块、引擎源码、生成物、
重链接材料与回放证据，附上当前 `scripts/verify_source_material_set.py` 和
`scripts/verify_browser_source_closure.py` 到 `tooling/` 后，再封装 v2：

```sh
python3 -B scripts/verify_source_material_set.py --root "$SET" --amr "$AMR" --seal
python3 -B "$SET/tooling/verify_source_material_set.py" --root "$SET" --amr "$AMR" --expected-index-sha256 "$INDEX_SHA256"
```

独立记录第一条命令输出的索引摘要。只从旧交付集读取历史 v1，不改写旧包或旧索引。
通过材料校验不等于完成整个 Chromium 冷编译，也不表示许可或发布已经获批。

## 已有交付目录

已有 v2 模块交付或 companion 可单独封存。这也是可接在现有打包流程成功之后的可选命令，
无需修改 `build_miniapp`，不自动打包 AMR，不修改 AMR、回执、原 v2 索引或原 `SHA256SUMS`。

```sh
python3 -B scripts/source_delivery.py seal \
  --directory "$DELIVERY" --amr "$AMR" --expected-amr-sha256 "$AMR_SHA256"
```

封存前复用既有检查：AMR 实际哈希、模块清单、启动契约/运行时绑定、stock archive 的
内部 payload、allocator 源码/回执、module controls，以及存在时的应用 launch 输入和
SPDX AMR checksum。第三方附件仍只作文件完整性核对。历史 v1 不能封存成新 v2。
`seal` 与 `verify` 默认不要求当前工作树匹配历史材料；可加 `--check-current` 检查当前
模块源码和 pin，但不是整个应用的当前源码验收。自动 `build` 总是执行当前检查。

## 收件人离线核对

把全部封存文件放在同一目录，另提供原始 AMR 和可运行这些脚本的项目源码。
原模块交付本身不一定包含完整校验工具链，不应假称该目录可脱离工具独立运行。
生产方应通过独立可信渠道保存/传递成功输出的 `index_sha256`，收件人用其设置
`OFFLINE_INDEX_SHA256`；不能从待验证索引自身读取一个哈希再当成发布者认证。

```sh
python3 -B scripts/source_delivery.py verify \
  --directory "$DELIVERY" --amr "$AMR" \
  --expected-amr-sha256 "$AMR_SHA256" \
  --expected-index-sha256 "$OFFLINE_INDEX_SHA256"
```

退出码 0 表示声明范围的完整性和实际绑定检查通过；1 为校验失败，2 为参数错误。
`verify` 只读，不解压落盘、不重新构建；zstd 源归档的既有检查可能使用临时解码文件。
缺少可信哈希时只能比对内容，不能认证来源。SHA256 不是签名。

## 格式与缺项

`offline-source-index.json` 使用 `pb-offline-source-delivery-v1` 格式，包含：

| 字段 | 含义 |
| --- | --- |
| `amr_sha256`、`appid`、`version` | 从实际验证的 v2 索引和 AMR 重建，版本号不能替代 SHA256 |
| `source_index` | 固定为 `source-index.json`，其精确字节也列入 `files` |
| `files` | 除封套自身外，目录中所有文件的名称、字节数和 SHA256，包括存在时的 `SHA256SUMS` |
| `components` | 分别报告模块证据、应用 launch 输入、SBOM AMR checksum 及未完成部分 |
| `delivery_status` | 始终为 `incomplete`，不存在自动升级为 complete 的路径 |
| `limits` | 整包源码、第三方完整对应、权利、公开发布、重建及设备验证均为 false |

模块证据的 `verified` 只表示原模块校验器覆盖的范围；应用项的 `verified` 只表示
包含每个 launch-contract 输入；SPDX 项只表示含有目标 AMR checksum。
未提供应用源码或 SBOM 时，对应项为 `incomplete`，输出 `incomplete_components` 明列缺项。
即使两者齐全，第三方完整对应、外部构建和重链接材料、权利审查、整包对应源码仍为
`incomplete`。附件数量或哈希通过不能将这些项目自动认定为已完成。

这是平铺目录封套：拒绝目录、软链接、硬链接、特殊文件、危险名称和封套自引用。
缺件、额外文件或任一文件改变均失败。存在原 companion 的 `SHA256SUMS` 时，还要求其
精确覆盖原目录所有文件；封套自身不写入旧 sums，避免循环依赖和改写历史字节。
封套整体由外部可信 `index_sha256` 绑定。重新计算文件哈希和封套也不能绕过 AMR 或源码校验。

不要在检查期间并发修改交付目录或 AMR；封套不提供敌对并发写入下的文件系统快照保证。
封存不覆盖已有封套；需要修订时使用新目录并重新审查/传递新哈希。
失败不得视为交付成功；自动 builder 已生成目录而后续封存/复验失败时，可能保留待调查目录，
不会自动删除它，也不会覆盖后重试。日志输出的旧 companion 成功信息不能替代本命令最终成功退出。

## 定向测试

```sh
python3 -B scripts/test_source_delivery.py
python3 -B chromium/tests/test_source_delivery_index.py
python3 -B chromium/tests/test_source_companion.py
```

测试使用本地小型 AMR/源码 fixture，自动组合路径用 stub 替代真实 companion 构建，
但后续封存、磁盘复验及 AMR/源码检查真实执行。不访问网络或设备，不运行全仓检查。
这些测试不确认贡献权利、SDK 再分发许可、Mali 授权、整包对应源码齐备或公开发布条件。
