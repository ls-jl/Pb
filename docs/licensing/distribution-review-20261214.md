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
# Pb 分发核验：GPU、来源与权利边界

本记录对应本地 GPU AMR 6154353ab8ca89c7d617c4399022516014a932d6046ec305c9a7b86ed973eacf，
项目 e4ee671b679074a64b7110491747329bcfb74961，不是后续文件头和通知更新后的 AMR。
[材料清单与旧包位置说明](source-materials-6154353a.md)。未发布、未更新线上目录，未编译无驱动包。

## GPU 及对应源码

- 重新获取 [Rockchip 镜像中的原始 EULA](https://raw.githubusercontent.com/JeffyCN/mirrors/bf621d15f009509557d6b28f81427651695cac20/END_USER_LICENCE_AGREEMENT.txt)，
  摘要与 licenses/mali/source.json 一致。按 Applications 定义及 1.1、1.2，仅考虑获 Arm 授权的
  Mali 产品；保留原厂声明及 EULA，不以 Arm 或许可人名称、商标宣传。CPU 回退不改变分发范围。
- 本次校验直接检查原厂驱动和来源清单、通知、应用目标、Mali 例外、前端通知、direct MPP，
  拒绝争议插件；未把 Pb 例外当作其他贡献者的授权。**具体 OEM/产品许可证据与该组合条件仍需外部确认**。
  请向供应商书面确认：目标 SoC/产品是否属于许可产品；该镜像版本及通知是否齐全；以仅面向这些产品的
  AMR 分发未修改驱动且允许 CPU 回退是否满足其条款。保留产品范围、交付渠道和答复，不上传受限材料。
- 原始材料清单校验：90 ELF、40 组 Debian 源码、34701 项链接图、25358 个直接编译输入、7703 个生成入口。
  新建临时目录从 thin 包恢复 9108 个输入。重编 283 个 FFmpeg 对象和一个 Blink 对象，原版输出
  00961aa3430b8b9a6af99f12243de3ba590b952a560f161e511803117cd83059；
  修改临时 FFmpeg 错误字符串后输出 d1118898db5f73f5ae70f0e5985ba1d1f6dd3c56be22bbf60700ee967f70fb51。
  工具包源自 3e75a927，浏览器与 6154353a 内完全相同。不是新引擎冷编或替换版本的设备验证。
- 在当前仓库使用 python3 -B scripts/verify_source_material_set.py，参数同旧记录。v1 按完整 Git
  提交及归档内 PAX comment 复核。新引擎必须另审对象图及其二进制绑定，不得沿用旧摘要。
  新包需重新核对用户取得对应源码、构建说明和重链接材料的实际路径，本地校验不等于对外提供。

## 前端与单独授权

核对 npm 的两个 tarball 与锁文件 SHA512；vue-template-es2015-compiler 1.9.1 的 index.js、
README.md、package.json 与 [发布提交](https://github.com/vuejs/vue-template-es2015-compiler/tree/2d4fbd7bce59c3cedb56e061898b9500a86b421d)
一致。其 Buble 子模块固定到 [f5996c9c 的 MIT 许可](https://github.com/yyx990803/buble/blob/f5996c9cdb2e61cb7dddf0f6c6f25d0f3f600055/LICENSE.md)；
署名已加入新通知。gitlink 不等于重新构建 npm 中的 buble.js。
aiot-vue-cli 1.0.32 的 npm 元数据声明 MIT，author 为空，无仓库字段。保留 gitHead 和三个
子组件的独立署名，不推定子组件作者是整个 CLI 的作者。仍缺 CLI 顶层权利人信息。

单独授权时生成[合同模板](alternative-license-template.md)第 2 节的未签附件草案，例如：

```sh
python3 -B scripts/audit_contributor_rights.py --draft-path chromium/embedder/pen_window.cc
```

逐项重复 --draft-path。仅列已提交且本地字节未变的自有代码或精确范围，不接受目录、
未定位的混合代码或第三方路径。输出不包含授权行为。需逐项补充真实权利人、权利凭证、使用范围并签署。

## 18 项外部来源边界

以 [project-scope.json](project-scope.json) 的 external 项为准；对旧库 f6d34dd2 用 git log --follow
跨越 1396ab1 的搬迁追溯。15 项有旧库记录，13 项与旧库末版一致，2 项后续有改动：

- dc4ae4a：webgl-scene.js；0f40089：privacy_http.c（后续修改）。
- 65e71c5：benchmark、raf-test、timer-test、timer-title-test、vpu-test 五个旧测试页。
- 1d4473d：DRM、evdev、uinput、UDP 三个工具和 WebRTC 探针；evdev 后续修改。
- d7eda46：Y07 启动测试脚本。仅记录来源，不在设备执行。
- Pb 首次出现：82ff1134 的 extension_fixture_http.c（注明参考 privacy_http.c）和
  pen_update_archive_host_support.h；1ff01ab3 的 badging-worker.js。

6154353a 的启动输入与 AMR 内无上述路径或原样文件。公开包检查拒绝这些直接输入和改名副本，
不能检测转写、内联或编译后的片段。旧项目源码归档仍含全部 18 项，**不能将 AMR 检查结果外推至源码归档**。
未核实前保留原始文件及证据，不做新增许可声明，也不擅自从对应源码里删除文件。
